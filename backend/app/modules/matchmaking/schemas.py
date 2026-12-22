import uuid
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.modules.discovery.schemas import ProfileCard
from app.modules.matchmaking.models import FeedbackAction
from app.modules.matchmaking.scoring import Factor, MustHave, Outcome

SCORE_NOTE = (
    "This score shows how well your stated preferences and theirs line up. "
    "It does not predict whether a marriage would succeed."
)


def _unique(values: list[MustHave]) -> list[MustHave]:
    return list(dict.fromkeys(values))


class MatchPage(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    # Only profiles approved in the last DISCOVERY_NEW_PROFILE_DAYS days.
    only_new: bool = False


class MatchCard(ProfileCard):
    # 0 to 100, or null when nothing could be compared.
    score: int | None
    highlights: list[str]


class FactorRead(BaseModel):
    factor: Factor
    label: str
    weight: int
    outcome: Outcome
    reason: str


class MatchScoreRead(BaseModel):
    profile_id: uuid.UUID
    score: int | None
    # False when the profile misses one of the member's must-haves.
    meets_your_must_haves: bool
    factors: list[FactorRead]
    feedback: FeedbackAction | None
    note: str = SCORE_NOTE


class FeedbackChoice(StrEnum):
    GOOD_MATCH = FeedbackAction.GOOD_MATCH.value
    NOT_INTERESTED = FeedbackAction.NOT_INTERESTED.value
    # Takes back earlier feedback.
    CLEAR = "clear"


class FeedbackWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: uuid.UUID
    action: FeedbackChoice


class MatchSettingsRead(BaseModel):
    must_have: list[MustHave]


class MatchSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    must_have: Annotated[list[MustHave], Field(max_length=len(MustHave)), AfterValidator(_unique)]
