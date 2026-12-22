"""Admin panel: banners, CMS pages, master data, platform settings, campaigns.

Also adds the `announcement` notice kind (with its wording) and a starter list of
master data that staff can extend or switch off in the admin panel.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-22 19:37:27.560196

"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_KINDS = (
    "interest_received",
    "interest_accepted",
    "message_received",
    "profile_viewed",
    "new_matches",
    "verification_approved",
    "verification_rejected",
    "payment_received",
    "subscription_expiring",
)
NEW_KINDS = (*OLD_KINDS, "announcement")
KIND_TABLES = ("notification_templates", "notification_preferences", "notifications")


def _kind_check(kinds: tuple[str, ...]) -> str:
    return "kind IN (" + ", ".join(f"'{kind}'" for kind in kinds) + ")"


def _set_kinds(kinds: tuple[str, ...]) -> None:
    for table in KIND_TABLES:
        name = op.f(f"ck_{table}_kind_valid")
        op.drop_constraint(name, table, type_="check")
        op.create_check_constraint(name, table, _kind_check(kinds))


MASTER_CATEGORIES = (
    "category IN ('education', 'profession', 'religion', 'mother_tongue', 'state', 'city')"
)
BANNER_AUDIENCES = "audience IN ('all', 'free', 'premium')"
CMS_SLUGS = "slug IN ('about', 'faq', 'terms', 'privacy', 'contact')"
CAMPAIGN_STATUSES = "status IN ('scheduled', 'sending', 'sent', 'cancelled')"
CAMPAIGNS_DUE = "status IN ('scheduled', 'sending')"

# A starting point only: staff add, rename, reorder or switch off items in the panel.
STARTER = {
    "religion": (
        "Christian",
        "Hindu",
        "Muslim",
        "Sikh",
        "Buddhist",
        "Jain",
        "Parsi",
        "Jewish",
        "No religion",
        "Other",
    ),
    "mother_tongue": (
        "Assamese",
        "Bengali",
        "English",
        "Gujarati",
        "Hindi",
        "Kannada",
        "Konkani",
        "Malayalam",
        "Marathi",
        "Odia",
        "Punjabi",
        "Tamil",
        "Telugu",
        "Urdu",
        "Other",
    ),
    "education": (
        "High school",
        "Diploma",
        "Bachelor's degree",
        "Master's degree",
        "Doctorate",
        "Professional degree",
        "Other",
    ),
    "profession": (
        "Business owner",
        "Doctor",
        "Engineer",
        "Government service",
        "Lawyer",
        "Nurse",
        "Pastor or ministry",
        "Software professional",
        "Teacher or lecturer",
        "Accountant",
        "Not working",
        "Other",
    ),
    "state": (
        "Andhra Pradesh",
        "Arunachal Pradesh",
        "Assam",
        "Bihar",
        "Chhattisgarh",
        "Delhi",
        "Goa",
        "Gujarat",
        "Haryana",
        "Himachal Pradesh",
        "Jammu and Kashmir",
        "Jharkhand",
        "Karnataka",
        "Kerala",
        "Madhya Pradesh",
        "Maharashtra",
        "Manipur",
        "Meghalaya",
        "Mizoram",
        "Nagaland",
        "Odisha",
        "Punjab",
        "Rajasthan",
        "Sikkim",
        "Tamil Nadu",
        "Telangana",
        "Tripura",
        "Uttar Pradesh",
        "Uttarakhand",
        "West Bengal",
    ),
}


def upgrade() -> None:
    op.create_table(
        "master_data",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=16), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(category = 'city') = (parent_id IS NOT NULL)",
            name=op.f("ck_master_data_city_has_state"),
        ),
        sa.CheckConstraint(MASTER_CATEGORIES, name=op.f("ck_master_data_category_valid")),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["master_data.id"],
            name=op.f("fk_master_data_parent_id_master_data"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_master_data")),
        sa.UniqueConstraint(
            "category",
            "parent_id",
            "label",
            name="uq_master_data_label",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index("ix_master_data_category", "master_data", ["category", "sort_order"])
    op.create_table(
        "banners",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=80), nullable=False),
        sa.Column("body", sa.String(length=240), nullable=False),
        sa.Column("link", sa.String(length=120), nullable=True),
        sa.Column("link_label", sa.String(length=30), nullable=True),
        sa.Column("placement", sa.String(length=16), nullable=False),
        sa.Column("audience", sa.String(length=16), nullable=False),
        sa.Column("tone", sa.String(length=16), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(BANNER_AUDIENCES, name=op.f("ck_banners_audience_valid")),
        sa.CheckConstraint("placement IN ('home')", name=op.f("ck_banners_placement_valid")),
        sa.CheckConstraint("tone IN ('info', 'promo')", name=op.f("ck_banners_tone_valid")),
        sa.CheckConstraint(
            "ends_at IS NULL OR ends_at > starts_at", name=op.f("ck_banners_dates_in_order")
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_banners_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_banners")),
    )
    op.create_table(
        "cms_pages",
        sa.Column("slug", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("is_published", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(CMS_SLUGS, name=op.f("ck_cms_pages_slug_valid")),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name=op.f("fk_cms_pages_updated_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("slug", name=op.f("pk_cms_pages")),
    )
    op.create_table(
        "notification_campaigns",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=80), nullable=False),
        sa.Column("body", sa.String(length=240), nullable=False),
        sa.Column("link", sa.String(length=120), nullable=False),
        sa.Column("segment", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cursor", sa.Uuid(), nullable=True),
        sa.Column("recipients", sa.Integer(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(CAMPAIGN_STATUSES, name=op.f("ck_notification_campaigns_status_valid")),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_notification_campaigns_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notification_campaigns")),
    )
    op.create_index(
        "ix_notification_campaigns_due",
        "notification_campaigns",
        ["scheduled_at"],
        postgresql_where=sa.text(CAMPAIGNS_DUE),
    )
    op.create_table(
        "platform_settings",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("value", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name=op.f("fk_platform_settings_updated_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_platform_settings")),
    )

    _set_kinds(NEW_KINDS)
    now = datetime.now(UTC)
    templates = sa.table(
        "notification_templates",
        sa.column("kind", sa.String),
        sa.column("title", sa.String),
        sa.column("body", sa.String),
        sa.column("deep_link", sa.String),
        sa.column("is_active", sa.Boolean),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        templates,
        [
            {
                "kind": "announcement",
                "title": "{title}",
                "body": "{body}",
                "deep_link": "{link}",
                "is_active": True,
                "updated_at": now,
            }
        ],
    )

    master = sa.table(
        "master_data",
        sa.column("id", sa.Uuid),
        sa.column("category", sa.String),
        sa.column("label", sa.String),
        sa.column("parent_id", sa.Uuid),
        sa.column("sort_order", sa.Integer),
        sa.column("is_active", sa.Boolean),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        master,
        [
            {
                "id": uuid.uuid4(),
                "category": category,
                "label": label,
                "parent_id": None,
                "sort_order": index,
                "is_active": True,
                "updated_at": now,
            }
            for category, labels in STARTER.items()
            for index, label in enumerate(labels)
        ],
    )


def downgrade() -> None:
    op.execute("DELETE FROM notifications WHERE kind = 'announcement'")
    op.execute("DELETE FROM notification_preferences WHERE kind = 'announcement'")
    op.execute("DELETE FROM notification_templates WHERE kind = 'announcement'")
    _set_kinds(OLD_KINDS)
    op.drop_table("platform_settings")
    op.drop_index("ix_notification_campaigns_due", table_name="notification_campaigns")
    op.drop_table("notification_campaigns")
    op.drop_table("cms_pages")
    op.drop_table("banners")
    op.drop_index("ix_master_data_category", table_name="master_data")
    op.drop_table("master_data")
