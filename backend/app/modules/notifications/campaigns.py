"""Staff tools for notifications: announcements to a group of members (campaigns) and
the wording of every kind of notice.

A campaign is sent by the worker (`jobs.py campaigns`, also run by `deliver loop`)
in batches of CAMPAIGN_SEND_BATCH, through `NotificationService.notify`, so each
member's choices and the delivery log apply as for any notice. The dedupe key
`campaign:<id>` means a member never gets one campaign twice, even if two workers
reach the same batch.
"""

import string
import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictException, NotFoundException, ValidationException
from app.db.base import utc_now
from app.modules.moderation import audit
from app.modules.moderation.audit import AuditAction
from app.modules.notifications.models import (
    CampaignStatus,
    NotificationCampaign,
    NotificationKind,
    NotificationTemplate,
)
from app.modules.notifications.repository import CampaignRepository, TemplateRepository
from app.modules.notifications.schemas import (
    CampaignCreate,
    CampaignRead,
    Segment,
    TemplateRead,
    TemplateUpdate,
)
from app.modules.notifications.service import NotificationService
from app.modules.platform import service as platform
from app.modules.users.models import User

# The values each kind's wording may use. Ids and counts only, never member details.
PLACEHOLDERS: dict[str, frozenset[str]] = {
    NotificationKind.MESSAGE_RECEIVED: frozenset({"conversation_id"}),
    NotificationKind.SUBSCRIPTION_EXPIRING: frozenset({"days"}),
    NotificationKind.ANNOUNCEMENT: frozenset({"title", "body", "link"}),
}

# A campaign may be set this far in the past (a clock a little behind), not more.
_PAST_GRACE = timedelta(minutes=5)


def _names(text: str) -> set[str]:
    try:
        return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}
    except ValueError as exc:
        raise ValidationException("Check the braces around placeholders") from exc


def template_read(template: NotificationTemplate) -> TemplateRead:
    return TemplateRead(
        kind=template.kind,
        title=template.title,
        body=template.body,
        deep_link=template.deep_link,
        is_active=template.is_active,
        placeholders=sorted(PLACEHOLDERS.get(template.kind, frozenset())),
        updated_at=template.updated_at,
    )


class CampaignService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.campaigns = CampaignRepository(db)
        self.templates = TemplateRepository(db)

    # --- Campaigns ----------------------------------------------------------------------

    def listed(self, page: int, size: int) -> tuple[list[CampaignRead], int]:
        items, total = self.campaigns.listed((page - 1) * size, size)
        return [CampaignRead.model_validate(item) for item in items], total

    def audience(self, segment: Segment) -> int:
        return self.campaigns.audience_size(segment.model_dump(mode="json"), utc_now())

    def create(self, staff: User, data: CampaignCreate, ip: str | None) -> CampaignRead:
        now = utc_now()
        when = data.scheduled_at or now
        if when.tzinfo is None:
            raise ValidationException("Give the send time with a time zone")
        if when < now - _PAST_GRACE:
            raise ValidationException("The send time has passed")
        campaign = self.campaigns.add(
            NotificationCampaign(
                title=data.title,
                body=data.body,
                link=data.link,
                segment=data.segment.model_dump(mode="json"),
                scheduled_at=when,
                created_by_user_id=staff.id,
            )
        )
        audit.record(
            self.db,
            staff.id,
            AuditAction.CAMPAIGN_CREATED,
            "campaign",
            campaign.id,
            {"segment": campaign.segment, "scheduled_at": when.isoformat()},
            ip,
        )
        self.db.commit()
        return CampaignRead.model_validate(campaign)

    def cancel(self, staff: User, campaign_id: uuid.UUID, ip: str | None) -> CampaignRead:
        """Stops a campaign before its next batch; members already told keep the notice."""
        campaign = self.campaigns.get_for_update(campaign_id)
        if campaign is None:
            raise NotFoundException("Campaign not found")
        if campaign.status not in (CampaignStatus.SCHEDULED, CampaignStatus.SENDING):
            raise ConflictException("This campaign has already finished")
        campaign.status = CampaignStatus.CANCELLED
        campaign.finished_at = utc_now()
        audit.record(
            self.db,
            staff.id,
            AuditAction.CAMPAIGN_CANCELLED,
            "campaign",
            campaign.id,
            {"recipients": campaign.recipients},
            ip,
        )
        self.db.commit()
        return CampaignRead.model_validate(campaign)

    def send_due(self) -> int | None:
        """Sends one batch of the next due campaign and returns the notices added (a
        finished campaign adds 0). None when nothing is due, or campaigns are switched
        off in platform settings."""
        if not platform.effective(self.db)["campaigns_enabled"]:
            return None
        now = utc_now()
        campaign = self.campaigns.claim_due(now)
        if campaign is None:
            self.db.rollback()
            return None
        campaign_id, segment, after = campaign.id, dict(campaign.segment), campaign.cursor
        batch = self.campaigns.next_members(segment, now, after, get_settings().campaign_send_batch)
        if not batch:
            campaign.status = CampaignStatus.SENT
            campaign.finished_at = now
            campaign.started_at = campaign.started_at or now
            self.db.commit()
            return 0
        campaign.status = CampaignStatus.SENDING
        campaign.started_at = campaign.started_at or now
        values = {"title": campaign.title, "body": campaign.body, "link": campaign.link}
        # Release the lock while sending: notify commits per member.
        self.db.commit()

        notices = NotificationService(self.db)
        added = 0
        for user_id in batch:
            if notices.notify(
                user_id, NotificationKind.ANNOUNCEMENT, f"campaign:{campaign_id}", values=values
            ):
                added += 1

        campaign = self.campaigns.get_for_update(campaign_id)
        if campaign is not None and campaign.status == CampaignStatus.SENDING:
            if campaign.cursor is None or campaign.cursor < batch[-1]:
                campaign.cursor = batch[-1]
            campaign.recipients += added
        self.db.commit()
        return added

    # --- Wording ------------------------------------------------------------------------

    def template_list(self) -> list[TemplateRead]:
        rows = {template.kind: template for template in self.templates.all()}
        return [template_read(rows[kind]) for kind in NotificationKind if kind in rows]

    def update_template(
        self, staff: User, kind: NotificationKind, data: TemplateUpdate, ip: str | None
    ) -> TemplateRead:
        template = self.templates.get_for_update(str(kind))
        if template is None:
            raise NotFoundException("Template not found")
        changes = data.model_dump(exclude_none=True)
        if not changes:
            raise ValidationException("Nothing to change")
        allowed = PLACEHOLDERS.get(kind, frozenset())
        for field in ("title", "body", "deep_link"):
            if field in changes:
                unknown = _names(changes[field]) - allowed
                if unknown:
                    raise ValidationException(
                        f"Unknown placeholder in {field}: {', '.join(sorted(unknown))}"
                    )
        for field, value in changes.items():
            setattr(template, field, value)
        self.db.flush()
        audit.record(
            self.db,
            staff.id,
            AuditAction.TEMPLATE_UPDATED,
            "notification_template",
            str(kind),
            {"fields": sorted(changes)},
            ip,
        )
        self.db.commit()
        return template_read(template)
