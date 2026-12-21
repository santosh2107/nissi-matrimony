import re
import uuid
from datetime import date
from typing import Annotated, Literal

import phonenumbers
from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, Field, field_validator, model_validator

from app.core.config import get_settings
from app.modules.auth.models import OtpPurpose
from app.modules.users.models import Gender, ProfileCreator
from app.modules.users.schemas import UserRead


def normalize_identifier(value: str) -> str:
    """Return a lowercase email address or an E.164 phone number."""
    value = value.strip()
    if "@" in value:
        try:
            return validate_email(value, check_deliverability=False).normalized.lower()
        except EmailNotValidError as exc:
            raise ValueError("Enter a valid email address") from exc
    try:
        number = phonenumbers.parse(value, get_settings().default_phone_region)
    except phonenumbers.NumberParseException as exc:
        raise ValueError("Enter a valid phone number or email address") from exc
    if not phonenumbers.is_valid_number(number):
        raise ValueError("Enter a valid phone number or email address")
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def check_password_strength(value: str) -> str:
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValueError("Password must contain a letter and a number")
    return value


Identifier = Annotated[str, Field(max_length=254), AfterValidator(normalize_identifier)]
NewPassword = Annotated[
    str, Field(min_length=8, max_length=128), AfterValidator(check_password_strength)
]
Password = Annotated[str, Field(min_length=1, max_length=128)]
OtpCode = Annotated[str, Field(pattern=r"^\d{6}$")]


def _age_on(today: date, born: date) -> int:
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


class RegistrationDetails(BaseModel):
    """Eligibility and consent, needed for every new member account."""

    date_of_birth: date
    gender: Gender
    profile_created_by: ProfileCreator
    accept_terms: Literal[True]
    accept_privacy: Literal[True]

    @field_validator("date_of_birth")
    @classmethod
    def plausible_date(cls, value: date) -> date:
        if not 0 <= _age_on(date.today(), value) <= 100:
            raise ValueError("Enter a valid date of birth")
        return value

    @model_validator(mode="after")
    def old_enough(self) -> "RegistrationDetails":
        settings = get_settings()
        minimum = settings.min_age_male if self.gender == Gender.MALE else settings.min_age_female
        if _age_on(date.today(), self.date_of_birth) < minimum:
            raise ValueError(f"The person seeking a match must be at least {minimum} years old")
        return self


class RegisterRequest(RegistrationDetails):
    identifier: Identifier
    password: NewPassword | None = None

    @model_validator(mode="after")
    def email_needs_password(self) -> "RegisterRequest":
        if "@" in self.identifier and self.password is None:
            raise ValueError("Choose a password to register with email")
        return self


class SendOtpRequest(BaseModel):
    identifier: Identifier


class ResendOtpRequest(BaseModel):
    challenge_id: uuid.UUID


class VerifyOtpRequest(BaseModel):
    challenge_id: uuid.UUID
    code: OtpCode


class LoginRequest(BaseModel):
    identifier: Identifier
    password: Password


class GoogleLoginRequest(BaseModel):
    id_token: Annotated[str, Field(max_length=4096)]
    # Only for a first sign-in; the API answers REGISTRATION_REQUIRED when missing.
    registration: RegistrationDetails | None = None


class RefreshRequest(BaseModel):
    refresh_token: Annotated[str, Field(max_length=256)]


class ForgotPasswordRequest(BaseModel):
    identifier: Identifier


class ResetPasswordRequest(VerifyOtpRequest):
    new_password: NewPassword


class LogoutRequest(BaseModel):
    all_devices: bool = False


class OtpChallengeRead(BaseModel):
    challenge_id: uuid.UUID
    purpose: OtpPurpose
    expires_in: int
    resend_in: int


class AccessTokenRead(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserRead


class TokenPairRead(AccessTokenRead):
    refresh_token: str
