from datetime import date, timedelta

import pytest
from redis.exceptions import RedisError
from sqlalchemy import select

from app.cache.redis import get_sync_redis
from app.core.config import MATCH_MUST_HAVE_CHOICES, get_settings
from app.db.base import utc_now
from app.modules.matchmaking import cache
from app.modules.matchmaking.models import (
    MatchRecommendation,
    MatchScore,
    RecommendationKind,
)
from app.modules.matchmaking.scoring import (
    Factor,
    MustHave,
    Outcome,
    Person,
    RuleBasedRanker,
    Wants,
    passes_must_haves,
)
from app.modules.matchmaking.service import match_day
from app.modules.profiles.models import Profile
from tests.test_discovery import code, listed
from tests.test_profiles import headers_for, make_user

API = "/api/v1/matches"
WEIGHTS = {
    Factor.AGE: 15,
    Factor.BASICS: 10,
    Factor.LOCATION: 15,
    Factor.EDUCATION: 10,
    Factor.PROFESSION: 10,
    Factor.LIFESTYLE: 15,
    Factor.HOBBIES: 10,
    Factor.MUTUAL: 15,
}
RANKER = RuleBasedRanker(WEIGHTS, age_tolerance_years=2)

ME = Person(
    age=34,
    religion="Christian",
    state="Kerala",
    hobbies=("Reading", "Music"),
    wants=Wants(
        age_min=25,
        age_max=30,
        religions=("Christian",),
        locations=("Kerala",),
        educations=("nursing",),
        occupations=("nurse",),
        diets=("vegetarian",),
        smoking=("no",),
    ),
)
THEM = Person(
    age=27,
    religion="christian",
    city="Kochi",
    state="Kerala",
    education="B.Sc. Nursing",
    occupation="Staff nurse",
    diet="vegetarian",
    hobbies=("music", "Travel"),
    # The member is 34 and Christian: neither fits.
    wants=Wants(age_max=30, religions=("Hindu",)),
)


def outcomes(result) -> dict[Factor, Outcome]:
    return {factor.factor: factor.outcome for factor in result.factors}


# --- Scoring, without the database ----------------------------------------------------


def test_known_profiles_get_the_same_explained_score():
    result = RANKER.score(ME, THEM)
    # 15 + 10 + 15 + 10 + 10 + 15 (diet; smoking not given) + 5 (half the hobbies) + 0.
    assert result.score == 80
    assert RANKER.score(ME, THEM) == result
    assert outcomes(result) == {
        Factor.AGE: Outcome.MATCH,
        Factor.BASICS: Outcome.MATCH,
        Factor.LOCATION: Outcome.MATCH,
        Factor.EDUCATION: Outcome.MATCH,
        Factor.PROFESSION: Outcome.MATCH,
        Factor.LIFESTYLE: Outcome.MATCH,
        Factor.HOBBIES: Outcome.MATCH,
        Factor.MUTUAL: Outcome.NO_MATCH,
    }
    reasons = {factor.factor: factor.reason for factor in result.factors}
    assert reasons[Factor.AGE] == "Age 27 is in your preferred range"
    assert reasons[Factor.HOBBIES] == "You both enjoy music"
    assert reasons[Factor.BASICS] == "Fits your preferences for religion"
    # The other person's preferences are summarised, never listed.
    assert reasons[Factor.MUTUAL] == "You fit little of what they are looking for"
    assert result.highlights(2) == [
        "Age 27 is in your preferred range",
        "Lives in one of your preferred places",
    ]


def test_an_age_just_outside_the_range_counts_half_and_rounds_up():
    older = Person(**{**THEM.__dict__, "age": 32})
    result = RANKER.score(ME, older)
    assert outcomes(result)[Factor.AGE] == Outcome.PARTIAL
    assert result.score == 73  # 72.5 points out of 100
    much_older = Person(**{**THEM.__dict__, "age": 40})
    assert outcomes(RANKER.score(ME, much_older))[Factor.AGE] == Outcome.NO_MATCH


def test_missing_details_are_labelled_and_left_out_of_the_score():
    sparse = Person(**{**THEM.__dict__, "education": None, "occupation": None})
    result = RANKER.score(ME, sparse)
    assert outcomes(result)[Factor.EDUCATION] == Outcome.MISSING
    assert outcomes(result)[Factor.PROFESSION] == Outcome.MISSING
    # 60 points out of the 80 that could be compared.
    assert result.score == 75

    nothing_stated = RANKER.score(Person(), Person(age=30))
    assert nothing_stated.score is None
    assert set(outcomes(nothing_stated).values()) == {Outcome.NOT_STATED}


def test_must_haves_need_a_stated_preference_and_a_known_detail():
    wants = Wants(religions=("Christian",), must_have=frozenset({"religion", "diet"}))
    # Diet is a must-have, but no diet is preferred, so it does not apply.
    assert passes_must_haves(Person(religion="CHRISTIAN"), wants)
    assert not passes_must_haves(Person(religion="Hindu"), wants)
    assert not passes_must_haves(Person(), wants)


def test_must_have_choices_match_the_settings():
    assert {item.value for item in MustHave} == set(MATCH_MUST_HAVE_CHOICES)


def test_an_unknown_default_must_have_stops_startup(monkeypatch):
    from app.core.config import Settings

    monkeypatch.setenv("MATCH_DEFAULT_MUST_HAVE", "religion,caste")
    with pytest.raises(ValueError, match="caste"):
        Settings()


def test_recommendations_still_work_when_redis_is_down():
    class Broken:
        def exists(self, *_, **__):
            raise RedisError

        set = delete = exists

    assert cache.is_fresh(Broken(), "x") is False
    cache.mark_fresh(Broken(), "x", 60)
    cache.forget(Broken(), {"x"})


# --- Through the API ------------------------------------------------------------------


@pytest.fixture
def viewer(db_session):
    """A man in Kochi looking for a Christian woman in Kerala."""
    profile = listed(db_session, gender="male", born=date(1994, 1, 1), full_name="Joel Mathew")
    profile.preferences.religions = ["Christian"]
    profile.preferences.locations = ["Kerala"]
    db_session.commit()
    return profile, headers_for(db_session, profile.user)


def recommended(client, headers, **params) -> list[dict]:
    response = client.get(f"{API}/recommended", params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def ids(cards: list[dict]) -> list[str]:
    return [card["profile_id"] for card in cards]


def test_recommendations_apply_must_haves_both_ways_and_rank_by_score(client, db_session, viewer):
    _, headers = viewer
    best = listed(db_session, city="Kochi", state="Kerala")
    other_state = listed(db_session, city="Chennai", state="Tamil Nadu")
    other_religion = listed(db_session, religion="Hindu")
    wants_a_hindu = listed(db_session)
    wants_a_hindu.preferences.religions = ["Hindu"]
    hidden = listed(db_session, hide_profile=True)
    same_gender = listed(db_session, gender="male")
    db_session.commit()

    cards = recommended(client, headers)
    assert ids(cards) == [code(best), code(other_state)]
    assert cards[0]["score"] > cards[1]["score"]
    assert "Lives in one of your preferred places" in cards[0]["highlights"]
    for left_out in (other_religion, wants_a_hindu, hidden, same_gender):
        assert code(left_out) not in ids(cards)
    assert db_session.scalar(select(MatchScore.score).where(MatchScore.profile_id == best.id))


def test_their_must_haves_can_be_ignored_by_setting(client, db_session, viewer, monkeypatch):
    _, headers = viewer
    monkeypatch.setattr(get_settings(), "match_respect_their_must_have", False)
    wants_a_hindu = listed(db_session)
    wants_a_hindu.preferences.religions = ["Hindu"]
    db_session.commit()
    assert ids(recommended(client, headers)) == [code(wants_a_hindu)]


def test_hidden_profiles_drop_out_without_a_rebuild(client, db_session, viewer):
    own, headers = viewer
    first = listed(db_session, city="Kochi")
    second = listed(db_session, state="Tamil Nadu")
    assert ids(recommended(client, headers)) == [code(first), code(second)]
    assert cache.is_fresh(get_sync_redis(), own.id)

    first.privacy.hide_profile = True
    db_session.commit()
    assert cache.is_fresh(get_sync_redis(), own.id)  # The viewer's list was not rebuilt...
    assert ids(recommended(client, headers)) == [code(second)]  # ...yet the profile is gone.


def test_changing_preferences_rebuilds_the_list(client, db_session, viewer):
    own, headers = viewer
    kerala = listed(db_session, state="Kerala")
    tamil_nadu = listed(db_session, state="Tamil Nadu")
    assert ids(recommended(client, headers)) == [code(kerala), code(tamil_nadu)]

    response = client.patch(
        "/api/v1/profiles/me/preferences", json={"locations": ["Tamil Nadu"]}, headers=headers
    )
    assert response.status_code == 200
    assert not cache.is_fresh(get_sync_redis(), own.id)
    assert ids(recommended(client, headers)) == [code(tamil_nadu), code(kerala)]


def test_only_new_profiles(client, db_session, viewer):
    _, headers = viewer
    new = listed(db_session, approved_days_ago=2)
    listed(db_session, approved_days_ago=90)
    assert ids(recommended(client, headers, only_new=True)) == [code(new)]


def test_daily_matches_are_kept_for_the_day_and_avoid_recent_repeats(
    client, db_session, viewer, monkeypatch
):
    own, headers = viewer
    monkeypatch.setattr(get_settings(), "match_daily_count", 2)
    top = listed(db_session, city="Kochi", state="Kerala")
    second = listed(db_session, state="Kerala")
    third = listed(db_session, state="Tamil Nadu")
    today = match_day(utc_now(), get_settings())
    db_session.add(
        MatchRecommendation(
            user_id=own.user_id,
            profile_id=top.id,
            kind=RecommendationKind.DAILY,
            batch_date=today - timedelta(days=1),
            rank=1,
            score=90,
            highlights=[],
        )
    )
    db_session.commit()

    response = client.get(f"{API}/daily", headers=headers)
    assert response.status_code == 200
    assert response.json()["meta"]["day"] == today.isoformat()
    # Yesterday's match waits; the next two take its place.
    assert ids(response.json()["data"]) == [code(second), code(third)]

    fourth = listed(db_session, city="Kochi", state="Kerala")
    again = client.get(f"{API}/daily", headers=headers).json()["data"]
    assert ids(again) == [code(second), code(third)]
    assert code(fourth) not in ids(again)


def test_daily_matches_repeat_when_there_is_nothing_new(client, db_session, viewer):
    own, headers = viewer
    only = listed(db_session)
    yesterday = match_day(utc_now(), get_settings()) - timedelta(days=1)
    db_session.add(
        MatchRecommendation(
            user_id=own.user_id,
            profile_id=only.id,
            kind=RecommendationKind.DAILY,
            batch_date=yesterday,
            rank=1,
            score=None,
            highlights=[],
        )
    )
    db_session.commit()
    assert ids(client.get(f"{API}/daily", headers=headers).json()["data"]) == [code(only)]


def test_score_explains_each_factor(client, db_session, viewer):
    _, headers = viewer
    other = listed(db_session, religion="Hindu", state="Kerala")
    response = client.get(f"{API}/{other.id}/score", headers=headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["meets_your_must_haves"] is False
    assert "does not predict" in data["note"]
    factors = {factor["factor"]: factor for factor in data["factors"]}
    assert factors["location"]["outcome"] == "match"
    assert factors["basics"]["outcome"] == "no_match"
    assert factors["education"]["outcome"] == "not_stated"
    assert factors["age"]["label"] == "Age"
    assert data["score"] == 60  # location: 15 of the 25 points that could be compared


def test_score_is_only_for_profiles_the_member_may_see(client, db_session, viewer):
    own, headers = viewer
    hidden = listed(db_session, hide_profile=True)
    for profile_id in (hidden.id, own.id):
        response = client.get(f"{API}/{profile_id}/score", headers=headers)
        assert response.status_code == 404


def test_not_interested_removes_a_profile_until_taken_back(client, db_session, viewer):
    _, headers = viewer
    profile = listed(db_session)
    assert ids(recommended(client, headers)) == [code(profile)]

    def send(action):
        body = {"profile_id": str(profile.id), "action": action}
        return client.post(f"{API}/feedback", json=body, headers=headers)

    assert send("not_interested").status_code == 200
    assert recommended(client, headers) == []
    score = client.get(f"{API}/{profile.id}/score", headers=headers).json()["data"]
    assert score["feedback"] == "not_interested"
    assert send("clear").status_code == 200
    assert ids(recommended(client, headers)) == [code(profile)]
    assert send("good_match").status_code == 200
    assert send("love_it").status_code == 422


def test_feedback_needs_a_visible_profile(client, db_session, viewer):
    _, headers = viewer
    hidden = listed(db_session, hide_profile=True)
    body = {"profile_id": str(hidden.id), "action": "good_match"}
    assert client.post(f"{API}/feedback", json=body, headers=headers).status_code == 404


def test_members_choose_their_must_haves(client, db_session, viewer):
    own, headers = viewer
    assert client.get(f"{API}/preferences", headers=headers).json()["data"] == {
        "must_have": get_settings().match_default_must_have
    }
    other_religion = listed(db_session, religion="Hindu", state="Kerala")
    tamil_nadu = listed(db_session, state="Tamil Nadu")
    assert ids(recommended(client, headers)) == [code(tamil_nadu)]

    response = client.patch(
        f"{API}/preferences", json={"must_have": ["location", "location"]}, headers=headers
    )
    assert response.json()["data"] == {"must_have": ["location"]}
    # Religion no longer excludes; location now does.
    assert ids(recommended(client, headers)) == [code(other_religion)]

    bad = client.patch(f"{API}/preferences", json={"must_have": ["caste"]}, headers=headers)
    assert bad.status_code == 422
    assert db_session.get(Profile, own.id) is not None


def test_matches_are_for_members_only(client, db_session):
    assert client.get(f"{API}/recommended").status_code == 401
    staff = make_user(db_session, role="super_admin")
    assert (
        client.get(f"{API}/recommended", headers=headers_for(db_session, staff)).status_code == 403
    )


def test_preferences_take_education_occupation_and_habits(client, db_session, viewer):
    _, headers = viewer
    body = {
        "educations": ["MBA", "mba", "B.Tech"],
        "occupations": ["Engineer"],
        "smoking": ["no"],
        "drinking": ["no", "occasionally"],
    }
    response = client.patch("/api/v1/profiles/me/preferences", json=body, headers=headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["educations"] == ["MBA", "B.Tech"]  # repeats are dropped, ignoring case
    assert data["drinking"] == ["no", "occasionally"]
    cleared = client.patch(
        "/api/v1/profiles/me/preferences", json={"educations": None}, headers=headers
    )
    assert cleared.json()["data"]["educations"] == []
    bad = client.patch(
        "/api/v1/profiles/me/preferences", json={"smoking": ["sometimes"]}, headers=headers
    )
    assert bad.status_code == 422
