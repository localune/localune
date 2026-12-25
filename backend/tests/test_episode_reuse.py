import asyncio
from types import SimpleNamespace as Record
from uuid import uuid4

from app.episode_catalog import Budget, Candidate
from app.episode_reuse import check_origin, matches_source
from app.episode_review import Match, Placement, Screen, review_options
from app.episode_scout import Scout, develop, fill_catalog
from app.studio_episodes import Episode, plan_part


def candidate():
    return Candidate(
        "Archive",
        "Survey 21 crew portrait",
        "Team surveys a railway",
        "page",
        "agency",
        "rights",
        False,
        ("url",),
    )


def prior():
    return dict(
        provider="Archive",
        title="Survey 21 crew portrait",
        creator="agency",
        rights="rights",
        page="page",
        source_url="url",
        frames=0,
        scene=1,
        part=2,
        options=[[2, 1]],
        source_sha256="hash",
    )


def test_reuse_keeps_rights_byte_identity_and_owner_binding():
    origin = Record(id="a", owner_id=2, status="succeeded", executor_type="episode_editor")
    session = Record(get=lambda *_: origin)
    artifact = Record(run_id="a", owner_id=2, metadata_json=dict(archive=prior()))
    editor = Record(id="b", owner_id=2)
    rebound = {**prior(), "scene": 2, "part": 0, "options": [[0, 2]], "prior_editor": "a"}
    assert matches_source(candidate(), rebound)
    assert not matches_source(candidate(), {**rebound, "rights": "different"})
    assert check_origin(session, artifact, editor, rebound)
    assert not check_origin(session, artifact, editor, {**rebound, "source_sha256": "tampered"})
    origin.owner_id = 3
    assert not check_origin(session, artifact, editor, rebound)


def test_second_search_uses_public_phrases_and_reuse_costs_no_download(monkeypatch):
    from app import episode_scout

    queries = []

    async def lookup(budget, provider, query):
        queries.append(query)
        return [candidate()]

    monkeypatch.setattr(episode_scout, "lookup", lookup)
    part = dict(beats=[dict(line="The Survey 21 crew began.", shot="private mission", label="Survey")])
    scout = Scout(Budget(), ["survey 21"], [], [])

    async def ask(prompt, packet, limit):
        return dict(subjects=["private mission", "survey 21 crew"], edits=[])

    async def check():
        pass

    async def fail(*a, **kw):
        raise AssertionError("Unexpected second transfer")

    state = {}

    async def save(stage, **data):
        state.update(data)

    asyncio.run(fill_catalog(scout, [part], [dict(text="The survey 21 crew.")], ask, check))
    assert queries and set(queries) == {"survey 21 crew"}
    monkeypatch.setattr(Budget, "get", fail)
    old = {**prior(), "artifact_id": "existing", "prior_editor": "first"}
    asyncio.run(develop(scout, [part], ask, save, check, fail, cache={"page": [old]}))
    assert state["archive_reused"] == 1
    assert state["archive"][0]["options"] == [[0, 0]] and state["archive"][0]["artifact_id"] == "existing"


def test_scene_covered_by_a_reel_or_group_never_generates_a_background():
    cfg = Episode(client_request_id=uuid4(), channel="Engineering", model="fake", archive_groups=True)
    part = dict(
        title="Field studies",
        vertical=False,
        beats=[
            dict(line="Surveying the region.", label="Team", shot="A team measuring the land")
            for i in range(5)
        ],
        archive_scenes=[0, 1, 2],
        archive_photos={2: uuid4()},
        archive_first=True,
    )
    assert [s.visual_kind for s in plan_part(cfg, part, 0).scenes[:3]] == ["graphics", "graphics", "library"]


def test_frame_placement_is_just_a_proposal_until_reviewed():
    part = dict(
        vertical=False,
        beats=[dict(line="Survey crew number " + str(i), shot="Team on railway") for i in range(5)],
    )
    seen = []

    def assess(_, prompt, schema):
        if schema is Screen:
            return schema(observation="Railway crew", classification="group", framing="wide")
        if schema is Placement:
            return schema(observation="Best context", classification="4", framing="wide")
        assert schema is Match
        seen.append(prompt)
        return Match(observation="Different team", classification="conflict", framing="wide")

    row = {**prior(), "options": [[0, i] for i in range(5)]}
    result = review_options(b"", row, [part], assess, set(), groups=True)
    assert "number 4" in seen[0] and not result["suitable"]


def test_recent_articles_keep_dates_and_exclude_prior_work_and_other_accounts():
    from app.db import utcnow
    from app.episode_reuse import previous_reporting

    public = dict(
        publisher="example.org",
        url="https://example.org/article",
        title="Weather",
        text="The station is on the coast of the island. " * 40,
        private_note="no",
    )
    parent = Record(
        task_id=4,
        owner_id=2,
        status="succeeded",
        executor_type="studio_episode",
        parameters={"episode": {"public_topic": "Weather"}},
        metadata_json={"editor": "a"},
    )
    old = Record(
        task_id=4,
        id="a",
        parent_run_id="p",
        created_at=utcnow(),
        metadata_json={"pages": [public, {**public, "previously_retrieved": "old"}]},
    )
    current = Record(owner_id=2)
    session = Record(scalars=lambda statement: [old], get=lambda *_: parent)
    result = previous_reporting(session, current, "Weather")
    assert len(result) == 1 and "private_note" not in result[0]
    assert result[0]["previously_retrieved"] == old.created_at.isoformat()
    assert not previous_reporting(session, current, "Unrelated")
    parent.owner_id = 3
    assert not previous_reporting(session, current, "Weather")
