import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Sequence,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now
from app.modules.users.models import User

# Numbers the public profile IDs (prefix from settings, e.g. NM100001).
profile_number_seq = Sequence("profile_number_seq", start=100001)


class ProfileStatus(StrEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"


class MaritalStatus(StrEnum):
    NEVER_MARRIED = "never_married"
    DIVORCED = "divorced"
    WIDOWED = "widowed"
    AWAITING_DIVORCE = "awaiting_divorce"


class IncomeRange(StrEnum):
    """Annual income in Indian rupees."""

    BELOW_3_LAKH = "below_3_lakh"
    LAKH_3_TO_5 = "3_to_5_lakh"
    LAKH_5_TO_10 = "5_to_10_lakh"
    LAKH_10_TO_20 = "10_to_20_lakh"
    LAKH_20_TO_35 = "20_to_35_lakh"
    LAKH_35_TO_50 = "35_to_50_lakh"
    ABOVE_50_LAKH = "above_50_lakh"


class FamilyType(StrEnum):
    JOINT = "joint"
    NUCLEAR = "nuclear"


class FamilyValues(StrEnum):
    TRADITIONAL = "traditional"
    MODERATE = "moderate"
    LIBERAL = "liberal"


class Diet(StrEnum):
    VEGETARIAN = "vegetarian"
    EGGETARIAN = "eggetarian"
    NON_VEGETARIAN = "non_vegetarian"
    VEGAN = "vegan"


class Habit(StrEnum):
    NO = "no"
    OCCASIONALLY = "occasionally"
    YES = "yes"


class Audience(StrEnum):
    """Who may see a piece of information. Connections arrive in Sprint 6."""

    ALL_MEMBERS = "all_members"
    CONNECTIONS = "connections"
    NOBODY = "nobody"


class PhotoStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"


def _choice(column: str, enum: type[StrEnum]) -> CheckConstraint:
    values = ", ".join(f"'{member}'" for member in enum)
    return CheckConstraint(f"{column} IN ({values})", name=f"{column}_valid")


def _profile_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True)


class Profile(Base):
    """The matrimonial profile of one member account.

    Date of birth, gender and who created the profile were proven at
    registration and live on the user.
    """

    __tablename__ = "profiles"
    __table_args__ = (
        _choice("status", ProfileStatus),
        _choice("marital_status", MaritalStatus),
        CheckConstraint("height_cm BETWEEN 120 AND 230", name="height_cm_range"),
        # Discovery: newest first, and places compared without case.
        Index("ix_profiles_approved_at", "approved_at"),
        Index(
            "ix_profiles_place", text("lower(country)"), text("lower(state)"), text("lower(city)")
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    profile_number: Mapped[int] = mapped_column(
        profile_number_seq, server_default=profile_number_seq.next_value(), unique=True
    )
    status: Mapped[str] = mapped_column(String(24), default=ProfileStatus.DRAFT, index=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(500))

    full_name: Mapped[str | None] = mapped_column(String(80))
    marital_status: Mapped[str | None] = mapped_column(String(24))
    height_cm: Mapped[int | None] = mapped_column(SmallInteger)
    mother_tongue: Mapped[str | None] = mapped_column(String(60))
    religion: Mapped[str | None] = mapped_column(String(60))
    community: Mapped[str | None] = mapped_column(String(60))
    country: Mapped[str | None] = mapped_column(String(60))
    state: Mapped[str | None] = mapped_column(String(60))
    city: Mapped[str | None] = mapped_column(String(60))
    about_me: Mapped[str | None] = mapped_column(Text)

    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    user: Mapped[User] = relationship(lazy="joined", innerjoin=True)
    education: Mapped["EducationDetails"] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    profession: Mapped["ProfessionalDetails"] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    family: Mapped["FamilyDetails"] = relationship(cascade="all, delete-orphan", lazy="selectin")
    lifestyle: Mapped["LifestyleDetails"] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    preferences: Mapped["PartnerPreferences"] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    privacy: Mapped["PrivacySettings"] = relationship(cascade="all, delete-orphan", lazy="selectin")
    photos: Mapped[list["ProfilePhoto"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ProfilePhoto.position"
    )


class EducationDetails(Base):
    __tablename__ = "education_details"

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    degree: Mapped[str | None] = mapped_column(String(100))
    institution: Mapped[str | None] = mapped_column(String(120))


class ProfessionalDetails(Base):
    __tablename__ = "professional_details"
    __table_args__ = (_choice("income_range", IncomeRange),)

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    occupation: Mapped[str | None] = mapped_column(String(100))
    company: Mapped[str | None] = mapped_column(String(120))
    income_range: Mapped[str | None] = mapped_column(String(24))


class FamilyDetails(Base):
    __tablename__ = "family_details"
    __table_args__ = (
        _choice("family_type", FamilyType),
        _choice("family_values", FamilyValues),
        CheckConstraint("brothers BETWEEN 0 AND 20", name="brothers_range"),
        CheckConstraint("sisters BETWEEN 0 AND 20", name="sisters_range"),
    )

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    father_occupation: Mapped[str | None] = mapped_column(String(100))
    mother_occupation: Mapped[str | None] = mapped_column(String(100))
    brothers: Mapped[int | None] = mapped_column(SmallInteger)
    sisters: Mapped[int | None] = mapped_column(SmallInteger)
    family_type: Mapped[str | None] = mapped_column(String(16))
    family_values: Mapped[str | None] = mapped_column(String(16))


class LifestyleDetails(Base):
    __tablename__ = "lifestyle_details"
    __table_args__ = (
        _choice("diet", Diet),
        _choice("smoking", Habit),
        _choice("drinking", Habit),
    )

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    diet: Mapped[str | None] = mapped_column(String(16))
    smoking: Mapped[str | None] = mapped_column(String(16))
    drinking: Mapped[str | None] = mapped_column(String(16))
    hobbies: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list, server_default="{}")


class PartnerPreferences(Base):
    __tablename__ = "partner_preferences"
    __table_args__ = (
        CheckConstraint("age_min <= age_max", name="age_order"),
        CheckConstraint("height_min_cm <= height_max_cm", name="height_order"),
    )

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    age_min: Mapped[int | None] = mapped_column(SmallInteger)
    age_max: Mapped[int | None] = mapped_column(SmallInteger)
    height_min_cm: Mapped[int | None] = mapped_column(SmallInteger)
    height_max_cm: Mapped[int | None] = mapped_column(SmallInteger)
    marital_statuses: Mapped[list[str]] = mapped_column(
        ARRAY(String(24)), default=list, server_default="{}"
    )
    religions: Mapped[list[str]] = mapped_column(
        ARRAY(String(60)), default=list, server_default="{}"
    )
    mother_tongues: Mapped[list[str]] = mapped_column(
        ARRAY(String(60)), default=list, server_default="{}"
    )
    locations: Mapped[list[str]] = mapped_column(
        ARRAY(String(60)), default=list, server_default="{}"
    )
    diets: Mapped[list[str]] = mapped_column(ARRAY(String(16)), default=list, server_default="{}")
    # Words to find in a qualification or occupation, such as "MBA" or "nurse".
    educations: Mapped[list[str]] = mapped_column(
        ARRAY(String(100)), default=list, server_default="{}"
    )
    occupations: Mapped[list[str]] = mapped_column(
        ARRAY(String(100)), default=list, server_default="{}"
    )
    smoking: Mapped[list[str]] = mapped_column(ARRAY(String(16)), default=list, server_default="{}")
    drinking: Mapped[list[str]] = mapped_column(
        ARRAY(String(16)), default=list, server_default="{}"
    )
    about_partner: Mapped[str | None] = mapped_column(Text)


class PrivacySettings(Base):
    __tablename__ = "privacy_settings"
    __table_args__ = (
        _choice("photo_visibility", Audience),
        _choice("contact_visibility", Audience),
        _choice("income_visibility", Audience),
        CheckConstraint("photo_visibility <> 'nobody'", name="photos_shown_to_someone"),
        CheckConstraint("contact_visibility <> 'all_members'", name="contact_never_public"),
    )

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    photo_visibility: Mapped[str] = mapped_column(String(16), default=Audience.ALL_MEMBERS)
    contact_visibility: Mapped[str] = mapped_column(String(16), default=Audience.CONNECTIONS)
    income_visibility: Mapped[str] = mapped_column(String(16), default=Audience.CONNECTIONS)
    hide_profile: Mapped[bool] = mapped_column(default=False)
    # Whether others see when the member is online or was last active in chat.
    show_online_status: Mapped[bool] = mapped_column(default=True, server_default=text("true"))


class ProfilePhoto(Base):
    __tablename__ = "profile_photos"
    __table_args__ = (
        _choice("status", PhotoStatus),
        Index(
            "uq_profile_photos_primary",
            "profile_id",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(SmallInteger)
    is_primary: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(16), default=PhotoStatus.PENDING)
    width: Mapped[int] = mapped_column(SmallInteger)
    height: Mapped[int] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ProfileStatusHistory(Base):
    """Every moderation status change, with who made it."""

    __tablename__ = "profile_status_history"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(24))
    to_status: Mapped[str] = mapped_column(String(24))
    # Empty for automatic changes; kept when the staff account is removed.
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
