"""Rule-based compatibility: explainable, deterministic and replaceable.

A score says how well two members' stated preferences line up, from 0 to 100. It
does not predict whether a marriage would succeed.

Everything here works on plain values, with no database, so a ranking model can
replace `RuleBasedRanker` later behind the same `Ranker` interface.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol


class Factor(StrEnum):
    AGE = "age"
    BASICS = "basics"
    LOCATION = "location"
    EDUCATION = "education"
    PROFESSION = "profession"
    LIFESTYLE = "lifestyle"
    HOBBIES = "hobbies"
    MUTUAL = "mutual"


FACTOR_LABELS = {
    Factor.AGE: "Age",
    Factor.BASICS: "Height, marital status, religion and mother tongue",
    Factor.LOCATION: "Location",
    Factor.EDUCATION: "Education",
    Factor.PROFESSION: "Profession",
    Factor.LIFESTYLE: "Lifestyle",
    Factor.HOBBIES: "Hobbies",
    Factor.MUTUAL: "What they are looking for",
}


class Outcome(StrEnum):
    MATCH = "match"
    PARTIAL = "partial"
    NO_MATCH = "no_match"
    # The member has not said what they want here, so it does not count.
    NOT_STATED = "not_stated"
    # The other profile does not have this detail, so it does not count.
    MISSING = "missing"


class MustHave(StrEnum):
    """Preferences a member can make strict: a profile that does not meet them is left out."""

    AGE = "age"
    HEIGHT = "height"
    MARITAL_STATUS = "marital_status"
    RELIGION = "religion"
    MOTHER_TONGUE = "mother_tongue"
    LOCATION = "location"
    DIET = "diet"


# Every preference a member can state, in the order they are explained.
PREFERENCES = (
    "age",
    "height",
    "marital_status",
    "religion",
    "mother_tongue",
    "location",
    "diet",
    "education",
    "occupation",
    "smoking",
    "drinking",
)
PREFERENCE_LABELS = {
    "age": "age",
    "height": "height",
    "marital_status": "marital status",
    "religion": "religion",
    "mother_tongue": "mother tongue",
    "location": "location",
    "diet": "diet",
    "education": "education",
    "occupation": "occupation",
    "smoking": "smoking",
    "drinking": "drinking",
}
_BASICS = ("height", "marital_status", "religion", "mother_tongue")
_LIFESTYLE = ("diet", "smoking", "drinking")


@dataclass(frozen=True)
class Wants:
    """A member's partner preferences. Empty values mean "any"."""

    age_min: int | None = None
    age_max: int | None = None
    height_min_cm: int | None = None
    height_max_cm: int | None = None
    marital_statuses: tuple[str, ...] = ()
    religions: tuple[str, ...] = ()
    mother_tongues: tuple[str, ...] = ()
    locations: tuple[str, ...] = ()
    diets: tuple[str, ...] = ()
    # Words to find in a qualification or occupation.
    educations: tuple[str, ...] = ()
    occupations: tuple[str, ...] = ()
    smoking: tuple[str, ...] = ()
    drinking: tuple[str, ...] = ()
    must_have: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Person:
    age: int | None = None
    height_cm: int | None = None
    marital_status: str | None = None
    religion: str | None = None
    mother_tongue: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    education: str | None = None
    occupation: str | None = None
    diet: str | None = None
    smoking: str | None = None
    drinking: str | None = None
    hobbies: tuple[str, ...] = ()
    wants: Wants = field(default_factory=Wants)


@dataclass(frozen=True)
class FactorResult:
    factor: Factor
    weight: int
    outcome: Outcome
    # From 0 to 1; None when the factor could not be compared.
    value: float | None
    reason: str


@dataclass(frozen=True)
class Compatibility:
    # None when nothing could be compared.
    score: int | None
    factors: tuple[FactorResult, ...]

    def highlights(self, limit: int = 3) -> list[str]:
        """Reasons for the strongest matching factors, heaviest first."""
        good = [f for f in self.factors if f.outcome == Outcome.MATCH and f.weight > 0]
        good.sort(key=lambda f: -f.weight)
        return [f.reason for f in good[:limit]]


# --- Single preferences ---------------------------------------------------------------


def _fold(value: str) -> str:
    return " ".join(value.split()).casefold()


def _one_of(value: str | None, options: Iterable[str]) -> bool | None:
    if value is None:
        return None
    return _fold(value) in {_fold(option) for option in options}


def _mentions(text: str | None, words: Iterable[str]) -> bool | None:
    if text is None:
        return None
    folded = _fold(text)
    return any(_fold(word) in folded for word in words)


def _within(value: int | None, low: int | None, high: int | None) -> bool | None:
    if value is None:
        return None
    return (low is None or value >= low) and (high is None or value <= high)


def stated(wants: Wants, preference: str) -> bool:
    if preference == "age":
        return wants.age_min is not None or wants.age_max is not None
    if preference == "height":
        return wants.height_min_cm is not None or wants.height_max_cm is not None
    return bool(_values(wants, preference))


def _values(wants: Wants, preference: str) -> tuple[str, ...]:
    return {
        "marital_status": wants.marital_statuses,
        "religion": wants.religions,
        "mother_tongue": wants.mother_tongues,
        "location": wants.locations,
        "diet": wants.diets,
        "education": wants.educations,
        "occupation": wants.occupations,
        "smoking": wants.smoking,
        "drinking": wants.drinking,
    }[preference]


def meets(person: Person, wants: Wants, preference: str) -> bool | None:
    """Whether `person` fits one stated preference; None when their detail is missing."""
    if preference == "age":
        return _within(person.age, wants.age_min, wants.age_max)
    if preference == "height":
        return _within(person.height_cm, wants.height_min_cm, wants.height_max_cm)
    if preference == "location":
        places = [place for place in (person.city, person.state, person.country) if place]
        if not places:
            return None
        return any(_one_of(place, wants.locations) for place in places)
    if preference in ("education", "occupation"):
        return _mentions(getattr(person, preference), _values(wants, preference))
    return _one_of(getattr(person, preference), _values(wants, preference))


def passes_must_haves(person: Person, wants: Wants) -> bool:
    """A missing detail does not pass: a must-have has to be shown to be met."""
    return all(
        meets(person, wants, preference) is True
        for preference in wants.must_have
        if stated(wants, preference)
    )


# --- Factors --------------------------------------------------------------------------


def _outcome(value: float) -> Outcome:
    if value >= 1:
        return Outcome.MATCH
    return Outcome.NO_MATCH if value <= 0 else Outcome.PARTIAL


def _labels(preferences: Sequence[str]) -> str:
    names = [PREFERENCE_LABELS[p] for p in preferences]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _group(
    factor: Factor, weight: int, them: Person, wants: Wants, preferences: Sequence[str]
) -> FactorResult:
    asked = [p for p in preferences if stated(wants, p)]
    if not asked:
        return FactorResult(factor, weight, Outcome.NOT_STATED, None, "No preference stated")
    results = {p: meets(them, wants, p) for p in asked}
    known = [p for p in asked if results[p] is not None]
    if not known:
        return FactorResult(factor, weight, Outcome.MISSING, None, "Not given in their profile")
    met = [p for p in known if results[p]]
    unmet = [p for p in known if not results[p]]
    value = len(met) / len(known)
    if not unmet:
        reason = f"Fits your preferences for {_labels(met)}"
    elif not met:
        reason = f"Does not fit your preferences for {_labels(unmet)}"
    else:
        reason = f"Fits your {_labels(met)} preferences, but not {_labels(unmet)}"
    return FactorResult(factor, weight, _outcome(value), value, reason)


def _age(weight: int, them: Person, wants: Wants, tolerance: int) -> FactorResult:
    if not stated(wants, "age"):
        return FactorResult(Factor.AGE, weight, Outcome.NOT_STATED, None, "No preference stated")
    if them.age is None:
        return FactorResult(Factor.AGE, weight, Outcome.MISSING, None, "Not given in their profile")
    if meets(them, wants, "age"):
        return FactorResult(
            Factor.AGE, weight, Outcome.MATCH, 1.0, f"Age {them.age} is in your preferred range"
        )
    low = None if wants.age_min is None else wants.age_min - tolerance
    high = None if wants.age_max is None else wants.age_max + tolerance
    if tolerance and _within(them.age, low, high):
        return FactorResult(
            Factor.AGE,
            weight,
            Outcome.PARTIAL,
            0.5,
            f"Age {them.age} is just outside your preferred range",
        )
    return FactorResult(
        Factor.AGE, weight, Outcome.NO_MATCH, 0.0, f"Age {them.age} is outside your preferred range"
    )


def _single(
    factor: Factor, weight: int, them: Person, wants: Wants, preference: str, yes: str, no: str
) -> FactorResult:
    if not stated(wants, preference):
        return FactorResult(factor, weight, Outcome.NOT_STATED, None, "No preference stated")
    result = meets(them, wants, preference)
    if result is None:
        return FactorResult(factor, weight, Outcome.MISSING, None, "Not given in their profile")
    if result:
        return FactorResult(factor, weight, Outcome.MATCH, 1.0, yes)
    return FactorResult(factor, weight, Outcome.NO_MATCH, 0.0, no)


def _hobbies(weight: int, me: Person, them: Person) -> FactorResult:
    if not me.hobbies:
        return FactorResult(
            Factor.HOBBIES, weight, Outcome.NOT_STATED, None, "You have not added hobbies"
        )
    if not them.hobbies:
        return FactorResult(
            Factor.HOBBIES, weight, Outcome.MISSING, None, "Not given in their profile"
        )
    mine = {_fold(hobby) for hobby in me.hobbies}
    shared = [hobby for hobby in them.hobbies if _fold(hobby) in mine]
    if not shared:
        return FactorResult(Factor.HOBBIES, weight, Outcome.NO_MATCH, 0.0, "No hobbies in common")
    value = min(1.0, len(shared) / min(len(mine), len(them.hobbies)))
    outcome = Outcome.MATCH if value >= 0.5 else Outcome.PARTIAL
    return FactorResult(
        Factor.HOBBIES, weight, outcome, value, f"You both enjoy {', '.join(shared[:3])}"
    )


def _mutual(weight: int, me: Person, them: Person) -> FactorResult:
    """How well the member fits the other person's preferences. Only a summary is
    given, so the other person's preferences are not revealed one by one."""
    asked = [p for p in PREFERENCES if stated(them.wants, p)]
    if not asked:
        return FactorResult(
            Factor.MUTUAL, weight, Outcome.NOT_STATED, None, "They have not stated preferences"
        )
    known = [r for r in (meets(me, them.wants, p) for p in asked) if r is not None]
    if not known:
        return FactorResult(
            Factor.MUTUAL,
            weight,
            Outcome.MISSING,
            None,
            "Your profile does not have the details they look for",
        )
    value = sum(known) / len(known)
    if value >= 0.75:
        outcome, reason = Outcome.MATCH, "You fit most of what they are looking for"
    elif value >= 0.4:
        outcome, reason = Outcome.PARTIAL, "You fit some of what they are looking for"
    else:
        outcome, reason = Outcome.NO_MATCH, "You fit little of what they are looking for"
    return FactorResult(Factor.MUTUAL, weight, outcome, value, reason)


# --- Ranking --------------------------------------------------------------------------


class Ranker(Protocol):
    def score(self, me: Person, them: Person) -> Compatibility: ...


class RuleBasedRanker:
    def __init__(self, weights: dict[Factor, int], age_tolerance_years: int) -> None:
        self.weights = {factor: weights.get(factor, 0) for factor in Factor}
        self.age_tolerance = age_tolerance_years

    def score(self, me: Person, them: Person) -> Compatibility:
        """How well `them` fits what `me` is looking for, and the other way round."""
        w, wants = self.weights, me.wants
        factors = (
            _age(w[Factor.AGE], them, wants, self.age_tolerance),
            _group(Factor.BASICS, w[Factor.BASICS], them, wants, _BASICS),
            _single(
                Factor.LOCATION,
                w[Factor.LOCATION],
                them,
                wants,
                "location",
                "Lives in one of your preferred places",
                "Lives outside your preferred places",
            ),
            _single(
                Factor.EDUCATION,
                w[Factor.EDUCATION],
                them,
                wants,
                "education",
                "Qualification matches what you are looking for",
                "Qualification differs from what you are looking for",
            ),
            _single(
                Factor.PROFESSION,
                w[Factor.PROFESSION],
                them,
                wants,
                "occupation",
                "Occupation matches what you are looking for",
                "Occupation differs from what you are looking for",
            ),
            _group(Factor.LIFESTYLE, w[Factor.LIFESTYLE], them, wants, _LIFESTYLE),
            _hobbies(w[Factor.HOBBIES], me, them),
            _mutual(w[Factor.MUTUAL], me, them),
        )
        counted = [f for f in factors if f.value is not None and f.weight > 0]
        total = sum(f.weight for f in counted)
        if not total:
            return Compatibility(None, factors)
        points = sum(f.weight * f.value for f in counted)
        # Round halves up, the way people expect a percentage to round.
        return Compatibility(int(100 * points / total + 0.5), factors)
