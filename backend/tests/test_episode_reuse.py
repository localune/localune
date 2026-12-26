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


def test_paper_edit_uses_context_and_checks_all_indices():
    from app.episode_paper_edit import arrange, bind

    good = candidate()
    different = Candidate(
        "Archive", "Survey 21 play", "A stage rehearsal", "stage", "agency", "rights", False, ()
    )
    parts = [dict(vertical=False, beats=[dict(line="The team had a plan."), dict(line="It worked.")])]
    slots = [(0, 0), (0, 1)]
    assert not bind(
        {"placements": [{"line": True, "media": [0]}, {"line": 1, "media": [True, -1, 2]}]}, [good], slots
    )

    async def direct(_, packet, limit):
        assert packet["catalog"][0]["caption"] == good.description
        assert packet["lines"][1]["speech"] == "It worked."
        assert "railway" in packet["reporting"][0]
        return dict(placements=[dict(line=0, media=[0]), dict(line=1, media=[0])])

    selected = asyncio.run(
        arrange(
            direct,
            "Survey 21",
            [dict(text="The crew studied a railway.")],
            parts,
            {good: [(1, (0, 0))], different: [(55, (0, 1))]},
        )
    )
    assert list(selected) == [good]
    assert [pair for score, pair in selected[good]] == slots


def test_caption_and_neighboring_speech_require_independent_review_for_illustrations():
    from app.episode_review import Recheck

    parts = [
        dict(
            vertical=False,
            beats=[
                dict(line="The rail line was new."),
                dict(line="They opened the line.", shot="Long line of people"),
            ],
        )
    ]
    row = {
        **prior(),
        "title": "Waiting in line",
        "options": [[0, 1]],
        "caption": "People in line at a bus stop.",
    }

    def assess(_, prompt, schema):
        if schema is Screen:
            return schema(observation="People standing in line", classification="group", framing="wide")
        assert "rail line" in prompt and row["caption"] in prompt
        assert "Long line of people" not in prompt
        if schema is Recheck:
            return schema(observation="A queue is not a railway", classification="different", framing="wide")
        return schema(observation="A line", classification="illustration", framing="wide")

    occupied = set()
    assert not review_options(b"", row, parts, assess, occupied, groups=True)["suitable"] and not occupied


def test_portrait_requires_group_verdict_and_is_kept_uncropped():
    parts = [dict(vertical=False, beats=[dict(line="The survey team set out.", shot="Bridge")])]
    row = {**prior(), "options": [[0, 0]], "caption": candidate().description}

    def assess(value, prompt, schema):
        if schema is Screen:
            return schema(observation="A team portrait", classification=value, framing="wide")
        return schema(observation="Correct team", classification="direct", framing="wide")

    for value, groups, ok in [
        ("clean", True, False),
        ("people", True, False),
        ("group", False, False),
        ("group", True, True),
    ]:
        assert review_options(value, row, parts, assess, set(), groups=groups)["suitable"] is ok


def test_search_pagination_is_bounded_and_reserved_for_supported_catalogs():
    import pytest
    from app.episode_catalog import lookup

    seen = []

    async def get(url, *, catalog):
        seen.append(url)
        return b"{}"

    for name, i in [("openverse", 2), ("stills", 5), ("stills", 2.0)]:
        with pytest.raises(ValueError):
            asyncio.run(lookup(Record(get=get), name, "water", page=i))
    asyncio.run(lookup(Record(get=get), "stills", "water", page=2))
    assert len(seen) == 1 and "page=2" in seen[0]


def test_group_print_keeps_all_edges_clear_of_titles_and_captions():
    from app.episode_exhibit import team_print
    from PIL import Image, ImageChops, ImageOps

    im = Image.new("RGB", (640, 410), "navy")
    im.paste("red", (0, 0, 40, 40))
    im.paste("yellow", (600, 370, 640, 410))
    cue = Record(
        channel="Series",
        title="The search",
        part=1,
        frames=120,
        groups=[(10, 110, [["A"], ["team"]], [10, 56])],
        typography=[(10, 110, [["A"], ["team"]], [10, 56])],
    )
    for w, h in [(1920, 1080), (1080, 1920)]:
        short = h > w
        x = round(w * 0.066)
        ref = ImageOps.contain(
            im,
            (w - 2 * x, round(0.367 * h)) if short else (round(0.565 * w), round(0.69 * h)),
            Image.Resampling.BICUBIC,
        )
        px = w - x - ref.width if not short else (w - ref.width) // 2
        py = round((0.358 if short else 0.54) * h) - ref.height // 2
        for t in (0, 25, 60, 96):
            render = team_print(im, (w, h), cue, t, "Archive")
            region = render.crop((px, py, px + ref.width, py + ref.height))
            assert not ImageChops.difference(region, ref).getbbox()


def test_group_introduction_compares_members_and_never_uses_unverified_labels():
    from dataclasses import replace

    from app.episode_paper_edit import introduce

    a = replace(candidate(), description="Crew of Harris and Shaw.")
    b = replace(candidate(), description="Crew of Harris and Wells.")
    parts = [dict(vertical=False, beats=[dict(line="Harris and Shaw left on a long journey.")])]

    async def choose(prompt, packet, limit):
        assert len(packet["portraits"]) == 2 and packet["opening"][0]["id"] == 0
        return dict(portrait=0, names=["Harris", "Shaw"], lines=[0, 5])

    def choose_from(items):
        return asyncio.run(introduce(choose, "Survey", items, ["Harris and Shaw."], parts))

    assert choose_from([a, b]) == (a, [(300, (0, 0))])
    assert not choose_from([b, a])


def test_read_through_rejects_out_of_scope_or_invalid_rewrites():
    from app.episode_continuity import parse_changes

    parts = {1: dict(beats=[dict(line="A river blocked their way.")])}
    good = dict(part=1, index=0, sources=[4], line="They crossed the ice.")
    for invalid in [
        dict(part=0),
        dict(index=1),
        dict(line=None),
        dict(part=True),
        dict(sources=[9]),
        dict(sources=[4, True]),
    ]:
        assert not parse_changes({"changes": [{**good, **invalid}]}, parts, [dict(id=4)])
    assert parse_changes({"changes": [good]}, parts, [dict(id=4)])[1][0]["line"] == good["line"]


def test_narrative_article_pass_keeps_outcome_without_splicing_search_phrases():
    from app.episode_archive import public_subjects
    from app.http_fetch import _excerpt

    body = (
        "The investigation started at the river."
        + "".join(f" A team explored section number {i} of the river." for i in range(225))
        + " They located the missing boat and brought everybody home."
    )
    url = "https://example.org/stories"
    data = ("<main>" + body + "</main>").encode()
    report = _excerpt(url, 200, "text/html", data, False, article=True)
    assert (
        len(report["text"]) <= 7800
        and report["text"].startswith("The investigation")
        and report["text"].endswith("everybody home.")
    )
    assert " […] " in report["text"]
    assert _excerpt(url, 200, "text/html", data, False)["text"] == body[:8000]
    assert public_subjects(["first second"], [dict(text="The first […] second step")]) == []


def test_matched_object_does_not_authorize_another_phase():
    from app.episode_paper_edit import check_events

    c = candidate()
    parts = [dict(beats=[dict(line="The survey team set out."), dict(line="The expedition came to an end.")])]

    async def veto(_, packet, limit):
        assert packet["pairs"][0]["voice_now"] == "The survey team set out."
        return dict(
            checks=[
                dict(id=0, same=False, spoken="departure", shown="arrival"),
                dict(id=1, same=True, spoken="return", shown="arrival"),
            ]
        )

    result = asyncio.run(check_events(veto, "Survey", parts, {c: [(9, (0, 0)), (2, (0, 1))]}))
    assert result == {c: [(2, (0, 1))]}


def test_retain_film_matching_specific_narrated_action_for_phase_check():
    from dataclasses import replace

    from app.episode_paper_edit import recover_choices

    film = replace(candidate(), title="Survey 21 Departure", description="The team leaves", video=True)
    still = candidate()
    parts = [
        dict(beats=[dict(line="Survey 21 began."), dict(line="The departure came sooner than expected.")])
    ]
    found = {still: [(15, (0, 0))]}
    recover_choices(found, [film, still], parts, "Survey 21")
    assert [slot for _, slot in found[film]] == [(0, 1)]


def test_protect_sentence_boundaries_before_and_after_a_continuity_change():
    from app.episode_continuity import parse_changes
    from app.episode_script import segment

    first = "An expedition with just enough food for one week set off in the early hours of a Sunday morning."
    second = "By the end of the first day they were hungry."
    original = segment([dict(text=first + " " + second, sources=[1])], False)
    assert [row["line"] for row in original] == [first, second]
    parts = {0: dict(beats=[dict(line="The expedition had"), dict(line="nowhere to go.")])}
    for i in [0, 1]:
        assert not parse_changes(
            dict(changes=[dict(part=0, index=i, line="They left.", sources=[1])]), parts, [dict(id=1)]
        )


def test_tighten_drops_only_whole_lines_and_preserves_a_complete_end():
    from app.episode_continuity import tighten

    lines = [
        "The crew left.",
        "The crew departed.",
        "The ship reached",
        "its destination.",
        "There was no food.",
        "All survived.",
    ]
    parts = [
        dict(vertical=False, beats=[dict(line=line, shot="Wide view", sources=[1, 2]) for line in lines])
    ]

    async def cuts(*args):
        return dict(cuts=[dict(part=0, index=i) for i in [0, 1, 2, 3, 5]])

    async def save(stage, **data):
        assert data["radio_cuts"] == [(0, 1)]

    pages = [dict(id=i, publisher=str(i), text="A source") for i in (1, 2)]
    asyncio.run(tighten(cuts, parts, pages, Record(minutes=0.1), save))
    assert [b["line"] for b in parts[0]["beats"]] == [lines[0], *lines[2:]]


def test_malformed_batch_restarts_as_single_checks_and_never_uses_an_unchecked_line():
    import pytest
    from app.episode_editor import Beat
    from app.episode_evidence import verify_script

    pages = [dict(id=1, title="Survey", text="The survey team set out in the morning and crossed the river.")]
    lines = [
        Beat(line=f"The survey team crossed river {i}.", shot="The river", sources=[1]) for i in range(5)
    ]

    async def review(_, packet, limit):
        if len(packet["lines"]) > 1 or "river 2" in packet["lines"][0]["voice"]:
            return dict(checks=[])
        return dict(checks=[dict(index=0, support=[1])])

    result, refs = asyncio.run(verify_script(review, lines, pages, [1], "Survey"))
    assert result == lines[:2] + lines[3:] and len(refs) == 4
    with pytest.raises(ValueError, match="Incomplete source review"):
        asyncio.run(verify_script(review, lines[:4], pages, [1], "Survey"))
