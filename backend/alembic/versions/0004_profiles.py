"""Matrimonial profiles, photos, preferences, privacy and approval history

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-22 02:03:53.800766

"""

from collections.abc import Sequence

import sqlalchemy as sa  # noqa: F401
from sqlalchemy.dialects import postgresql

from alembic import op  # noqa: F401

# revision identifiers, used by Alembic.
revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(sa.schema.CreateSequence(sa.Sequence("profile_number_seq", start=100001)))
    op.create_table(
        "profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "profile_number",
            sa.Integer(),
            server_default=sa.text("nextval('profile_number_seq')"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("rejection_reason", sa.String(length=500), nullable=True),
        sa.Column("full_name", sa.String(length=80), nullable=True),
        sa.Column("marital_status", sa.String(length=24), nullable=True),
        sa.Column("height_cm", sa.SmallInteger(), nullable=True),
        sa.Column("mother_tongue", sa.String(length=60), nullable=True),
        sa.Column("religion", sa.String(length=60), nullable=True),
        sa.Column("community", sa.String(length=60), nullable=True),
        sa.Column("country", sa.String(length=60), nullable=True),
        sa.Column("state", sa.String(length=60), nullable=True),
        sa.Column("city", sa.String(length=60), nullable=True),
        sa.Column("about_me", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "marital_status IN ('never_married', 'divorced', 'widowed', 'awaiting_divorce')",
            name=op.f("ck_profiles_marital_status_valid"),
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'pending_approval', 'approved', 'rejected')",
            name=op.f("ck_profiles_status_valid"),
        ),
        sa.CheckConstraint(
            "height_cm BETWEEN 120 AND 230", name=op.f("ck_profiles_height_cm_range")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_profiles_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_profiles")),
        sa.UniqueConstraint("profile_number", name=op.f("uq_profiles_profile_number")),
        sa.UniqueConstraint("user_id", name=op.f("uq_profiles_user_id")),
    )
    op.create_index(op.f("ix_profiles_status"), "profiles", ["status"], unique=False)
    op.create_table(
        "education_details",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("degree", sa.String(length=100), nullable=True),
        sa.Column("institution", sa.String(length=120), nullable=True),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_education_details_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("profile_id", name=op.f("pk_education_details")),
    )
    op.create_table(
        "family_details",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("father_occupation", sa.String(length=100), nullable=True),
        sa.Column("mother_occupation", sa.String(length=100), nullable=True),
        sa.Column("brothers", sa.SmallInteger(), nullable=True),
        sa.Column("sisters", sa.SmallInteger(), nullable=True),
        sa.Column("family_type", sa.String(length=16), nullable=True),
        sa.Column("family_values", sa.String(length=16), nullable=True),
        sa.CheckConstraint(
            "family_type IN ('joint', 'nuclear')", name=op.f("ck_family_details_family_type_valid")
        ),
        sa.CheckConstraint(
            "family_values IN ('traditional', 'moderate', 'liberal')",
            name=op.f("ck_family_details_family_values_valid"),
        ),
        sa.CheckConstraint(
            "brothers BETWEEN 0 AND 20", name=op.f("ck_family_details_brothers_range")
        ),
        sa.CheckConstraint(
            "sisters BETWEEN 0 AND 20", name=op.f("ck_family_details_sisters_range")
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_family_details_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("profile_id", name=op.f("pk_family_details")),
    )
    op.create_table(
        "lifestyle_details",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("diet", sa.String(length=16), nullable=True),
        sa.Column("smoking", sa.String(length=16), nullable=True),
        sa.Column("drinking", sa.String(length=16), nullable=True),
        sa.Column(
            "hobbies", postgresql.ARRAY(sa.String(length=40)), server_default="{}", nullable=False
        ),
        sa.CheckConstraint(
            "diet IN ('vegetarian', 'eggetarian', 'non_vegetarian', 'vegan')",
            name=op.f("ck_lifestyle_details_diet_valid"),
        ),
        sa.CheckConstraint(
            "drinking IN ('no', 'occasionally', 'yes')",
            name=op.f("ck_lifestyle_details_drinking_valid"),
        ),
        sa.CheckConstraint(
            "smoking IN ('no', 'occasionally', 'yes')",
            name=op.f("ck_lifestyle_details_smoking_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_lifestyle_details_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("profile_id", name=op.f("pk_lifestyle_details")),
    )
    op.create_table(
        "partner_preferences",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("age_min", sa.SmallInteger(), nullable=True),
        sa.Column("age_max", sa.SmallInteger(), nullable=True),
        sa.Column("height_min_cm", sa.SmallInteger(), nullable=True),
        sa.Column("height_max_cm", sa.SmallInteger(), nullable=True),
        sa.Column(
            "marital_statuses",
            postgresql.ARRAY(sa.String(length=24)),
            server_default="{}",
            nullable=False,
        ),
        sa.Column(
            "religions", postgresql.ARRAY(sa.String(length=60)), server_default="{}", nullable=False
        ),
        sa.Column(
            "mother_tongues",
            postgresql.ARRAY(sa.String(length=60)),
            server_default="{}",
            nullable=False,
        ),
        sa.Column(
            "locations", postgresql.ARRAY(sa.String(length=60)), server_default="{}", nullable=False
        ),
        sa.Column(
            "diets", postgresql.ARRAY(sa.String(length=16)), server_default="{}", nullable=False
        ),
        sa.Column("about_partner", sa.Text(), nullable=True),
        sa.CheckConstraint("age_min <= age_max", name=op.f("ck_partner_preferences_age_order")),
        sa.CheckConstraint(
            "height_min_cm <= height_max_cm", name=op.f("ck_partner_preferences_height_order")
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_partner_preferences_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("profile_id", name=op.f("pk_partner_preferences")),
    )
    op.create_table(
        "privacy_settings",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("photo_visibility", sa.String(length=16), nullable=False),
        sa.Column("contact_visibility", sa.String(length=16), nullable=False),
        sa.Column("income_visibility", sa.String(length=16), nullable=False),
        sa.Column("hide_profile", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "contact_visibility <> 'all_members'",
            name=op.f("ck_privacy_settings_contact_never_public"),
        ),
        sa.CheckConstraint(
            "contact_visibility IN ('all_members', 'connections', 'nobody')",
            name=op.f("ck_privacy_settings_contact_visibility_valid"),
        ),
        sa.CheckConstraint(
            "income_visibility IN ('all_members', 'connections', 'nobody')",
            name=op.f("ck_privacy_settings_income_visibility_valid"),
        ),
        sa.CheckConstraint(
            "photo_visibility <> 'nobody'", name=op.f("ck_privacy_settings_photos_shown_to_someone")
        ),
        sa.CheckConstraint(
            "photo_visibility IN ('all_members', 'connections', 'nobody')",
            name=op.f("ck_privacy_settings_photo_visibility_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_privacy_settings_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("profile_id", name=op.f("pk_privacy_settings")),
    )
    op.create_table(
        "professional_details",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("occupation", sa.String(length=100), nullable=True),
        sa.Column("company", sa.String(length=120), nullable=True),
        sa.Column("income_range", sa.String(length=24), nullable=True),
        sa.CheckConstraint(
            "income_range IN ('below_3_lakh', '3_to_5_lakh', '5_to_10_lakh', '10_to_20_lakh', "
            "'20_to_35_lakh', '35_to_50_lakh', 'above_50_lakh')",
            name=op.f("ck_professional_details_income_range_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_professional_details_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("profile_id", name=op.f("pk_professional_details")),
    )
    op.create_table(
        "profile_photos",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("width", sa.SmallInteger(), nullable=False),
        sa.Column("height", sa.SmallInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'approved')", name=op.f("ck_profile_photos_status_valid")
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_profile_photos_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_profile_photos")),
    )
    op.create_index(
        op.f("ix_profile_photos_profile_id"), "profile_photos", ["profile_id"], unique=False
    )
    op.create_index(
        "uq_profile_photos_primary",
        "profile_photos",
        ["profile_id"],
        unique=True,
        postgresql_where=sa.text("is_primary"),
    )
    op.create_table(
        "profile_status_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("from_status", sa.String(length=24), nullable=True),
        sa.Column("to_status", sa.String(length=24), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_profile_status_history_actor_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_profile_status_history_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_profile_status_history")),
    )
    op.create_index(
        op.f("ix_profile_status_history_profile_id"),
        "profile_status_history",
        ["profile_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_profile_status_history_profile_id"), table_name="profile_status_history")
    op.drop_table("profile_status_history")
    op.drop_index(
        "uq_profile_photos_primary",
        table_name="profile_photos",
        postgresql_where=sa.text("is_primary"),
    )
    op.drop_index(op.f("ix_profile_photos_profile_id"), table_name="profile_photos")
    op.drop_table("profile_photos")
    op.drop_table("professional_details")
    op.drop_table("privacy_settings")
    op.drop_table("partner_preferences")
    op.drop_table("lifestyle_details")
    op.drop_table("family_details")
    op.drop_table("education_details")
    op.drop_index(op.f("ix_profiles_status"), table_name="profiles")
    op.drop_table("profiles")
    op.execute(sa.schema.DropSequence(sa.Sequence("profile_number_seq")))
