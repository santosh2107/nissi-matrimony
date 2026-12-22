"""Admin portal: role permissions, analytics, account search, staff, exports, settings,
banners, pages, master data and campaigns."""

import csv
import io
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.db.base import utc_now
from app.modules.admin.service import csv_cell
from app.modules.auth.security import verify_password
from app.modules.moderation.models import AuditLog
from app.modules.notifications.campaigns import CampaignService
from app.modules.notifications.models import Notification, NotificationKind
from app.modules.platform import service as platform
from app.modules.users.models import RoleName, User, UserStatus
from tests.test_billing import buy, created, make_plan
from tests.test_connections import fails, man, ok, woman
from tests.test_moderation import report
from tests.test_profiles import headers_for, make_user

API = "/api/v1"


def staff_headers(db, role: RoleName):
    user = make_user(db, role)
    return user, headers_for(db, user)


@pytest.fixture
def staff(db_session):
    """Headers for one account of every staff role, and a member."""
    return {
        role: staff_headers(db_session, role)
        for role in (
            RoleName.SUPER_ADMIN,
            RoleName.VERIFICATION_STAFF,
            RoleName.SUPPORT_STAFF,
            RoleName.FINANCE_STAFF,
        )
    }


def heads(staff, role):
    return staff[role][1]


def audited(db, action: str) -> list[AuditLog]:
    return list(db.scalars(select(AuditLog).where(AuditLog.action == action)))


# --- Permissions and the dashboard -------------------------------------------------------


def test_dashboard_sections_follow_the_role(client, db_session, staff):
    member = man(db_session)
    fails(client.get(f"{API}/admin/dashboard", headers=headers_for(db_session, member.user)), 403)
    fails(client.get(f"{API}/admin/dashboard"), 401)

    seen = {
        role: ok(client.get(f"{API}/admin/dashboard", headers=heads(staff, role))) for role in staff
    }
    assert seen[RoleName.SUPER_ADMIN]["revenue"] is not None
    assert seen[RoleName.SUPER_ADMIN]["open_reports"] is not None
    assert seen[RoleName.FINANCE_STAFF]["revenue"] is not None
    assert seen[RoleName.FINANCE_STAFF]["open_reports"] is None
    assert seen[RoleName.SUPPORT_STAFF]["revenue"] is None
    assert seen[RoleName.SUPPORT_STAFF]["open_reports"] is not None
    assert seen[RoleName.VERIFICATION_STAFF]["revenue"] is None
    assert seen[RoleName.VERIFICATION_STAFF]["pending_verifications"] is not None
    assert "staff.manage" in seen[RoleName.SUPER_ADMIN]["permissions"]
    assert "staff.manage" not in seen[RoleName.SUPPORT_STAFF]["permissions"]


def test_dashboard_figures_come_from_live_data(client, db_session, staff):
    admin = heads(staff, RoleName.SUPER_ADMIN)
    before = ok(client.get(f"{API}/admin/dashboard", headers=admin))

    him, her = man(db_session), woman(db_session)
    her.user.last_active_at = utc_now()
    plan = make_plan(client, heads(staff, RoleName.FINANCE_STAFF))
    buy(client, headers_for(db_session, him.user), plan)
    ok(report(client, headers_for(db_session, her.user), him))

    after = ok(client.get(f"{API}/admin/dashboard", headers=admin))
    assert after["members"]["total"] == before["members"]["total"] + 2
    assert after["members"]["new"] == before["members"]["new"] + 2
    assert after["members"]["premium"] == before["members"]["premium"] + 1
    assert after["profiles"]["approved"] == before["profiles"]["approved"] + 2
    assert after["open_reports"] == before["open_reports"] + 1
    assert after["revenue"]["total_paise"] == before["revenue"]["total_paise"] + 49_900
    assert after["revenue"]["recent_paise"] == before["revenue"]["recent_paise"] + 49_900


# --- Account search -----------------------------------------------------------------------


def test_staff_find_accounts_by_email_number_and_name(client, db_session, staff):
    him = man(db_session)
    viewer = heads(staff, RoleName.VERIFICATION_STAFF)
    prefix = get_settings().profile_id_prefix

    def search(**params):
        response = client.get(f"{API}/admin/users", params=params, headers=viewer)
        assert response.status_code == 200, response.text
        return response.json()

    by_email = search(q=him.user.email.split("@")[0])
    assert [item["id"] for item in by_email["data"]] == [str(him.user.id)]
    assert by_email["meta"]["total"] == 1
    by_number = search(q=f"{prefix}{him.profile_number}")["data"]
    assert by_number[0]["profile_id"] == f"{prefix}{him.profile_number}"
    assert search(q="Rahul Mathew", kind="member")["meta"]["total"] >= 1
    assert search(q="Rahul Mathew", kind="staff")["meta"]["total"] == 0
    assert search(q="100%_")["meta"]["total"] == 0  # wildcards are matched literally

    detail = ok(client.get(f"{API}/admin/users/{him.user.id}", headers=viewer))
    assert detail["premium"] is False and detail["open_reports_against"] == 0
    fails(client.get(f"{API}/admin/users/{uuid.uuid4()}", headers=viewer), 404)
    member_headers = headers_for(db_session, woman(db_session).user)
    fails(client.get(f"{API}/admin/users", headers=member_headers), 403)


# --- Staff accounts -----------------------------------------------------------------------


def test_super_admin_manages_staff_and_every_change_is_audited(client, db_session, staff):
    admin = heads(staff, RoleName.SUPER_ADMIN)
    response = client.post(
        f"{API}/admin/staff",
        json={
            "email": "New.Agent@Example.com",
            "password": "Welcome123",
            "roles": ["support_staff"],
        },
        headers=admin,
    )
    agent = created(response)
    assert agent["email"] == "new.agent@example.com"
    assert "password" not in response.text and "Welcome123" not in response.text
    fails(
        client.post(
            f"{API}/admin/staff",
            json={
                "email": "new.agent@example.com",
                "password": "Welcome123",
                "roles": ["support_staff"],
            },
            headers=admin,
        ),
        409,
    )

    changed = ok(
        client.put(
            f"{API}/admin/staff/{agent['id']}/roles",
            json={"roles": ["support_staff", "finance_staff"]},
            headers=admin,
        )
    )
    assert changed["roles"] == ["finance_staff", "support_staff"]
    fails(
        client.put(
            f"{API}/admin/staff/{agent['id']}/roles", json={"roles": ["member"]}, headers=admin
        ),
        422,
    )

    agent_user = db_session.get(User, uuid.UUID(agent["id"]))
    assert verify_password("Welcome123", agent_user.password_hash)
    agent_headers = headers_for(db_session, agent_user)
    ok(client.get(f"{API}/admin/dashboard", headers=agent_headers))
    reason = {"reason": "Left the company"}
    off = ok(client.post(f"{API}/admin/staff/{agent['id']}/deactivate", json=reason, headers=admin))
    assert off["status"] == UserStatus.SUSPENDED
    fails(client.get(f"{API}/admin/dashboard", headers=agent_headers), 401)
    fails(
        client.post(f"{API}/admin/staff/{agent['id']}/deactivate", json=reason, headers=admin), 409
    )
    on = ok(client.post(f"{API}/admin/staff/{agent['id']}/activate", json=reason, headers=admin))
    assert on["status"] == UserStatus.ACTIVE

    listed = ok(client.get(f"{API}/admin/staff", headers=admin))
    assert agent["id"] in {item["id"] for item in listed}
    for action in ("staff.created", "staff.roles_changed", "staff.deactivated", "staff.activated"):
        entries = [e for e in audited(db_session, action) if e.target_id == agent["id"]]
        assert len(entries) == 1, action
        assert "email" not in entries[0].details and "password" not in entries[0].details


def test_staff_rules_protect_accounts(client, db_session, staff):
    admin_user, admin = staff[RoleName.SUPER_ADMIN]
    member = man(db_session)
    fails(
        client.put(
            f"{API}/admin/staff/{admin_user.id}/roles",
            json={"roles": ["support_staff"]},
            headers=admin,
        ),
        403,
    )
    fails(
        client.post(
            f"{API}/admin/staff/{admin_user.id}/deactivate", json={"reason": "test"}, headers=admin
        ),
        403,
    )
    fails(
        client.put(
            f"{API}/admin/staff/{member.user.id}/roles",
            json={"roles": ["support_staff"]},
            headers=admin,
        ),
        404,
    )
    fails(
        client.post(
            f"{API}/admin/staff",
            json={"email": "weak@example.com", "password": "short", "roles": ["support_staff"]},
            headers=admin,
        ),
        422,
    )
    for role in (RoleName.SUPPORT_STAFF, RoleName.FINANCE_STAFF, RoleName.VERIFICATION_STAFF):
        fails(client.get(f"{API}/admin/staff", headers=heads(staff, role)), 403)


# --- Exports ------------------------------------------------------------------------------


def rows_of(response) -> list[list[str]]:
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    return list(csv.reader(io.StringIO(response.text)))


def test_exports_respect_each_roles_permission(client, db_session, staff):
    allowed = {
        RoleName.SUPER_ADMIN: {"members", "payments", "reports", "audit"},
        RoleName.SUPPORT_STAFF: {"members", "reports"},
        RoleName.FINANCE_STAFF: {"payments"},
        RoleName.VERIFICATION_STAFF: set(),
    }
    for role, kinds in allowed.items():
        for kind in ("members", "payments", "reports", "audit"):
            response = client.get(f"{API}/admin/exports/{kind}", headers=heads(staff, role))
            if kind in kinds:
                rows_of(response)
            else:
                fails(response, 403)
    member = man(db_session)
    fails(
        client.get(f"{API}/admin/exports/members", headers=headers_for(db_session, member.user)),
        403,
    )


def test_export_contents_are_safe_and_audited(client, db_session, staff, monkeypatch):
    admin = heads(staff, RoleName.SUPER_ADMIN)
    him = man(db_session)
    plan = make_plan(client, heads(staff, RoleName.FINANCE_STAFF))
    buy(client, headers_for(db_session, him.user), plan)

    members = rows_of(client.get(f"{API}/admin/exports/members", headers=admin))
    assert members[0][0] == "user_id"
    row = next(r for r in members if r[0] == str(him.user.id))
    assert row[6] == "yes"  # premium
    assert him.user.email not in client.get(f"{API}/admin/exports/members", headers=admin).text
    payments = rows_of(client.get(f"{API}/admin/exports/payments", headers=admin))
    assert any(r[2] == str(him.user.id) and r[6] == "49900" for r in payments[1:])

    tomorrow = (utc_now() + timedelta(days=1)).date().isoformat()
    future = rows_of(
        client.get(f"{API}/admin/exports/payments", params={"since": tomorrow}, headers=admin)
    )
    assert len(future) == 1  # the header only
    fails(
        client.get(
            f"{API}/admin/exports/payments",
            params={"since": tomorrow, "until": "2020-01-01"},
            headers=admin,
        ),
        422,
    )
    monkeypatch.setattr(get_settings(), "export_max_rows", 1)
    fails(client.get(f"{API}/admin/exports/audit", headers=admin), 422)

    entries = audited(db_session, "export.created")
    assert {entry.target_id for entry in entries} >= {"members", "payments"}
    assert all(set(entry.details) == {"since", "until", "rows"} for entry in entries)


def test_csv_cells_cannot_run_as_formulas():
    assert csv_cell("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert csv_cell("+91 98") == "'+91 98"
    assert csv_cell("@cmd") == "'@cmd"
    assert csv_cell("plain") == "plain"
    assert csv_cell(None) == "" and csv_cell(True) == "yes"


# --- Platform settings --------------------------------------------------------------------


def test_settings_change_matching_and_the_app_config(client, db_session, staff):
    admin = heads(staff, RoleName.SUPER_ADMIN)
    fails(client.get(f"{API}/admin/settings", headers=heads(staff, RoleName.SUPPORT_STAFF)), 403)
    listed = ok(client.get(f"{API}/admin/settings", headers=admin))
    daily = next(item for item in listed if item["key"] == "match_daily_count")
    assert daily["changed"] is False

    updated = ok(
        client.patch(
            f"{API}/admin/settings",
            json={"values": {"match_daily_count": 7, "maintenance_message": "Back at 6 pm"}},
            headers=admin,
        )
    )
    assert next(i for i in updated if i["key"] == "match_daily_count")["value"] == 7
    assert platform.with_overrides(db_session).match_daily_count == 7
    config = ok(client.get(f"{API}/app-config"))
    assert config["maintenance_message"] == "Back at 6 pm"
    assert "match_daily_count" not in config

    patch = lambda values: client.patch(  # noqa: E731
        f"{API}/admin/settings", json={"values": values}, headers=admin
    )
    fails(patch({"no_such_setting": 1}), 422)
    fails(patch({"match_daily_count": 500}), 422)
    fails(patch({"match_daily_count": "7"}), 422)
    weights = [i["key"] for i in listed if i["key"].startswith("match_weight_")]
    fails(patch(dict.fromkeys(weights, 0)), 422)
    entry = audited(db_session, "settings.updated")
    assert len(entry) == 1 and set(entry[0].details["changed"]) == {
        "match_daily_count",
        "maintenance_message",
    }


# --- Banners ------------------------------------------------------------------------------


def banner(client, headers, **fields):
    body = {
        "title": "Festive offer",
        "body": "Save on Gold this week",
        "starts_at": utc_now().isoformat(),
    }
    return client.post(f"{API}/admin/banners", json=body | fields, headers=headers)


def test_banners_follow_schedule_audience_and_switch(client, db_session, staff):
    support = heads(staff, RoleName.SUPPORT_STAFF)
    fails(banner(client, heads(staff, RoleName.FINANCE_STAFF)), 403)
    live = created(banner(client, support, link="premium", link_label="See plans"))
    later = (utc_now() + timedelta(days=2)).isoformat()
    created(banner(client, support, title="Coming soon", starts_at=later))
    created(banner(client, support, title="Members only", audience="premium"))
    fails(banner(client, support, link="https://evil.example"), 422)
    fails(banner(client, support, link="premium"), 422)  # a link needs its label
    fails(banner(client, support, ends_at=utc_now().isoformat(), starts_at=later), 422)

    member = headers_for(db_session, woman(db_session).user)
    shown = ok(client.get(f"{API}/banners", headers=member))
    assert [item["title"] for item in shown] == ["Festive offer"]
    states = {
        item["title"]: item["state"]
        for item in ok(client.get(f"{API}/admin/banners", headers=support))
    }
    assert states["Coming soon"] == "scheduled"

    ok(
        client.patch(
            f"{API}/admin/settings",
            json={"values": {"banners_enabled": False}},
            headers=heads(staff, RoleName.SUPER_ADMIN),
        )
    )
    assert ok(client.get(f"{API}/banners", headers=member)) == []

    deleted = client.delete(f"{API}/admin/banners/{live['id']}", headers=support)
    assert deleted.status_code == 200, deleted.text
    assert len(audited(db_session, "banner.created")) == 3
    assert len(audited(db_session, "banner.deleted")) == 1


# --- Pages --------------------------------------------------------------------------------


def test_pages_are_published_versioned_and_public(client, db_session, staff):
    support = heads(staff, RoleName.SUPPORT_STAFF)
    fails(client.get(f"{API}/pages/about"), 404)
    pages = ok(client.get(f"{API}/admin/pages", headers=support))
    assert {page["slug"] for page in pages} == {"about", "faq", "terms", "privacy", "contact"}

    draft = {"title": "About us", "body": "We help families meet.", "is_published": False}
    first = ok(client.put(f"{API}/admin/pages/about", json=draft, headers=support))
    assert first["version"] == 1
    fails(client.get(f"{API}/pages/about"), 404)
    second = ok(
        client.put(f"{API}/admin/pages/about", json=draft | {"is_published": True}, headers=support)
    )
    assert second["version"] == 2
    public = ok(client.get(f"{API}/pages/about"))
    assert public["body"] == "We help families meet." and "is_published" not in public
    fails(client.put(f"{API}/admin/pages/blog", json=draft, headers=support), 422)
    fails(
        client.put(
            f"{API}/admin/pages/about", json=draft, headers=heads(staff, RoleName.FINANCE_STAFF)
        ),
        403,
    )
    assert len(audited(db_session, "page.updated")) == 2


# --- Master data --------------------------------------------------------------------------


def test_master_data_lists_and_rules(client, db_session, staff):
    admin = heads(staff, RoleName.SUPER_ADMIN)
    religions = ok(client.get(f"{API}/master-data", params={"category": "religion"}))
    assert "Christian" in {item["label"] for item in religions}
    fails(
        client.post(
            f"{API}/admin/master-data",
            json={"category": "religion", "label": "Christian"},
            headers=admin,
        ),
        409,
    )
    fails(
        client.post(
            f"{API}/admin/master-data", json={"category": "city", "label": "Kochi"}, headers=admin
        ),
        422,
    )
    kerala = next(
        item
        for item in ok(client.get(f"{API}/master-data", params={"category": "state"}))
        if item["label"] == "Kerala"
    )
    kochi = created(
        client.post(
            f"{API}/admin/master-data",
            json={"category": "city", "label": "Kochi", "parent_id": kerala["id"]},
            headers=admin,
        )
    )
    cities = ok(
        client.get(f"{API}/master-data", params={"category": "city", "parent_id": kerala["id"]})
    )
    assert [item["label"] for item in cities] == ["Kochi"]
    ok(
        client.patch(
            f"{API}/admin/master-data/{kochi['id']}", json={"is_active": False}, headers=admin
        )
    )
    assert (
        ok(client.get(f"{API}/master-data", params={"category": "city", "parent_id": kerala["id"]}))
        == []
    )
    fails(
        client.post(
            f"{API}/admin/master-data",
            json={"category": "religion", "label": "New"},
            headers=heads(staff, RoleName.SUPPORT_STAFF),
        ),
        403,
    )


# --- Campaigns and wording ----------------------------------------------------------------


def campaign(client, headers, **fields):
    body = {
        "title": "Christmas meet",
        "body": "Join our online meet on Friday.",
        "link": "dashboard",
    }
    return client.post(f"{API}/admin/campaigns", json=body | fields, headers=headers)


def announcements(db, user_id):
    return list(
        db.scalars(
            select(Notification).where(
                Notification.user_id == user_id, Notification.kind == NotificationKind.ANNOUNCEMENT
            )
        )
    )


def test_campaign_reaches_only_its_segment_once(client, db_session, staff):
    support = heads(staff, RoleName.SUPPORT_STAFF)
    fails(campaign(client, heads(staff, RoleName.FINANCE_STAFF)), 403)
    him, her = man(db_session), woman(db_session, state="Goa")
    other = woman(db_session, state="Kerala")
    segment = {"gender": "female", "states": ["goa"]}
    size = ok(client.post(f"{API}/admin/campaigns/audience", json=segment, headers=support))
    assert size["members"] == 1

    sent = created(campaign(client, support, segment=segment))
    assert sent["status"] == "scheduled"
    service = CampaignService(db_session)
    while service.send_due() is not None:
        pass
    assert [n.title for n in announcements(db_session, her.user.id)] == ["Christmas meet"]
    assert announcements(db_session, him.user.id) == []
    assert announcements(db_session, other.user.id) == []
    listed = ok(client.get(f"{API}/admin/campaigns", headers=support))
    done = next(item for item in listed if item["id"] == sent["id"])
    assert done["status"] == "sent" and done["recipients"] == 1
    assert service.send_due() is None
    assert len(announcements(db_session, her.user.id)) == 1

    later = (utc_now() + timedelta(hours=3)).isoformat()
    waiting = created(campaign(client, support, scheduled_at=later))
    assert service.send_due() is None
    cancelled = ok(client.post(f"{API}/admin/campaigns/{waiting['id']}/cancel", headers=support))
    assert cancelled["status"] == "cancelled"
    fails(client.post(f"{API}/admin/campaigns/{waiting['id']}/cancel", headers=support), 409)
    fails(campaign(client, support, link="https://example.com"), 422)
    past = (utc_now() - timedelta(days=1)).isoformat()
    fails(campaign(client, support, scheduled_at=past), 422)
    assert len(audited(db_session, "campaign.created")) == 2
    assert len(audited(db_session, "campaign.cancelled")) == 1


def test_campaigns_switch_off_and_respect_member_choice(client, db_session, staff):
    support = heads(staff, RoleName.SUPPORT_STAFF)
    her = woman(db_session)
    member = headers_for(db_session, her.user)
    ok(
        client.put(
            f"{API}/notification-preferences",
            json={
                "preferences": [
                    {"kind": "announcement", "in_app": False, "push": False, "email": False}
                ]
            },
            headers=member,
        )
    )
    created(campaign(client, support))
    ok(
        client.patch(
            f"{API}/admin/settings",
            json={"values": {"campaigns_enabled": False}},
            headers=heads(staff, RoleName.SUPER_ADMIN),
        )
    )
    service = CampaignService(db_session)
    assert service.send_due() is None
    ok(
        client.patch(
            f"{API}/admin/settings",
            json={"values": {"campaigns_enabled": True}},
            headers=heads(staff, RoleName.SUPER_ADMIN),
        )
    )
    while service.send_due() is not None:
        pass
    assert announcements(db_session, her.user.id) == []


def test_staff_reword_notices_with_allowed_placeholders(client, db_session, staff):
    support = heads(staff, RoleName.SUPPORT_STAFF)
    templates = ok(client.get(f"{API}/admin/notification-templates", headers=support))
    expiring = next(item for item in templates if item["kind"] == "subscription_expiring")
    assert expiring["placeholders"] == ["days"]

    url = f"{API}/admin/notification-templates/subscription_expiring"
    fails(client.patch(url, json={"body": "Hi {full_name}"}, headers=support), 422)
    fails(client.patch(url, json={"body": "Broken {days"}, headers=support), 422)
    fails(client.patch(url, json={"deep_link": "https://x.example"}, headers=support), 422)
    fails(client.patch(url, json={}, headers=support), 422)
    changed = ok(client.patch(url, json={"body": "Only {days} day(s) left."}, headers=support))
    assert changed["body"] == "Only {days} day(s) left."
    fails(client.patch(url, json={"title": "x"}, headers=heads(staff, RoleName.FINANCE_STAFF)), 403)
    assert audited(db_session, "template.updated")[0].details == {"fields": ["body"]}
