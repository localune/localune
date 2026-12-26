import asyncio
import json
from types import SimpleNamespace

import numpy as np
from app.episode_catalog import allowed
from app.episode_hooks import adopt, bookends, edges
from app.episode_reels import find_reels, reel
from app.episode_review import Match, Placement, Screen, place, review_options
from app.episode_scout import motion_board, terms
from app.episode_stock import best_window


def catalog():
    return dict(
        d1="dn601234.us.archive.org",
        d2="mirror.example",
        dir="/1/items/survey",
        metadata=dict(
            identifier="survey",
            collection=["nasa", "jsc-pao-video-collection"],
            mediatype="movies",
            title="Survey-21_Onboard.mov",
            creator="NASA",
        ),
        files=[dict(name="source.mp4", size="13000000", width=640, height=360)],
    )


def test_archive_reel_needs_an_institution_and_a_matching_bound_path():
    info = catalog()
    item = reel(info, "survey")
    (url,) = item.urls
    assert allowed(url) and item.title == "Survey 21 Onboard" and not allowed(url, True)
    for bad in (
        url + "?url=x",
        url.replace("dn601234", "other"),
        url.replace(".org/", ".org.example/"),
        url.replace("/survey/", "/../"),
        url.replace("source", "%2fother"),
    ):
        assert not allowed(bad)
    assert not reel(info, "something_else")
    for update in (
        dict(creator="visitor"),
        dict(collection=["opensource_movies"]),
        dict(description="Courtesy of a member"),
        dict(licenseurl="custom"),
        {"access-restricted-item": "true"},
    ):
        assert not reel(dict(info, metadata={**info["metadata"], **update}), "survey")
    assert not reel(dict(info, d1="dn601234.us.archive.org/1/items/attacker"), "survey")
    assert not allowed("https://archive.org/metadata/..", True)
    assert not allowed("https://archive.org/download/survey", True)


def test_no_further_requests_from_untrusted_index_identifiers():
    data = catalog()

    class Fake:
        requests = 83
        calls = []

        async def get(self, url, catalog):
            assert allowed(url, catalog)
            self.calls.append(url)
            if "/metadata/" in url:
                return json.dumps(data)
            return json.dumps(
                dict(
                    response=dict(
                        docs=[
                            dict(identifier=k, title="Survey")
                            for k in ["../bad", "bad?id", "survey", "survey"]
                        ]
                    )
                )
            )

    budget = Fake()
    assert not asyncio.run(find_reels(budget, "escape: operator"))
    assert not budget.calls
    assert len(asyncio.run(find_reels(budget, "survey 21"))) == 1 and len(budget.calls) == 2


def test_reel_title_does_not_limit_the_editor_to_one_shot():
    item = reel(catalog(), "survey")
    parts = [
        dict(vertical=v, beats=[dict(line=f"A sample at station {i}.", shot="Equipment") for i in range(18)])
        for v in (False, True)
    ]
    assert not motion_board(parts, [item], terms("Survey 22"))
    slots = motion_board(parts, [item], terms("Survey 21"))[item]
    row = dict(frames=301, title=item.title, options=[list(k) for _, k in slots], caption="Onboard")

    def check(content, prompt, schema):
        if schema is Screen:
            return Screen(observation="A sample", classification="clean", framing="center")
        if schema is Placement:
            return Placement(observation="A sample", classification="17", framing="center")
        assert schema is Match
        return Match(observation="Same sample", classification="direct", framing="center")

    choice = review_options(b"", row, parts, check, set())
    assert choice["placement"] == [0, 17] and choice["alternate"]["placement"] == [1, 17]


def test_continuous_cue_can_run_past_six_seconds_without_looping():
    rng = np.random.default_rng(42)
    noise = rng.integers(30, 195, (80, 128)).astype(np.float32)
    samples = [(i / 5, noise + i % 10 * 4) for i in range(75)]
    a, b, *_ = best_window(samples)
    assert 8 < b - a <= 11.21
    record = dict(part=0, scene=0, options=[[0, 0]], provider="Public", frames=305, position=0.5)
    for n, expected in [(285, 285), (345, 305), (310, 286)]:
        cue = SimpleNamespace(first=True, part=0, frames=n, presenter=False)
        (edit,) = place([[cue]], [record])
        assert edit["frames"] == expected and edit["start"] == 0


def test_publisher_can_only_select_proposed_titles_and_never_cut_a_sentence_in_half():
    parts = [dict(title="Old", vertical=v) for v in (False, True)]
    pitch = {"title": "Film"}
    offer = dict(
        pairs=[dict(title="How Did the River Change Course?", cover="No warning")],
        chapters=["Flood"],
        shorts=[["Who Opened the Gate?"]],
    )
    adopt(parts, pitch, offer, dict(main=True, chapters_accurate="yes", shorts=[-1]), [])
    assert pitch == {"title": "Film"} and parts[1]["title"] == "Old"
    adopt(parts, pitch, offer, dict(main=0, chapters_accurate=True, shorts=[0]), [])
    assert pitch["cover"] == "No warning" and pitch["title"] == offer["pairs"][0]["title"]
    assert [p["title"] for p in parts] == ["Flood", "Who Opened the Gate?"]
    assert edges([dict(line=t) for t in ["Who opened", "the gate?", "Look.", "The river", "turned."]]) == (
        2,
        3,
    )


def test_no_partial_edits_if_one_end_has_no_evidence(monkeypatch):
    from app import episode_hooks

    parts = [
        dict(
            vertical=True,
            beats=[
                dict(line=s, sources=[1]) for s in ["The gate opened.", "The river surged.", "It stopped."]
            ],
        )
    ]

    async def verify(_, lines, *args):
        return (lines, [[]]) if lines[0].line.endswith("?") else ([], [])

    monkeypatch.setattr(episode_hooks, "check_claims", verify)

    async def ask(*args):
        return dict(
            opening=dict(line="Who opened the gate?", sources=[1]),
            ending=dict(line="The river dried up.", sources=[1]),
        )

    assert not asyncio.run(
        bookends(ask, [], dict(core_sources=[1]), parts, [0], SimpleNamespace(remit="story"), "River")
    )
    assert parts[0]["beats"][0]["line"] == "The gate opened."


def test_relative_times_are_kept_with_the_event_or_omitted():
    from app.http_fetch import _article_excerpt

    body = " ".join(
        f"The gate opened at station {n}. A warning was sounded at position {n}. Five minutes later the boat arrived at position {n}."
        for n in range(120)
    )
    result = _article_excerpt(body)
    assert 4000 < len(result) <= 7800 and " […] " in result
    for part in result.split(" […] "):
        assert part in body
        assert not part.startswith("Five minutes later")


def test_final_read_cuts_a_repeat_without_losing_proof_or_outcome():
    from app.episode_continuity import final_read

    sentence = (
        "The river was starting to overflow its banks at the entrance to the eastern part of the valley."
    )
    lines = [
        sentence,
        "The river broke its banks at the valley's eastern entrance.",
        *[
            f"Engineers opened gate number {i} to let the river reach a new section of the floodplain."
            for i in range(6)
        ],
    ]
    beats = [
        dict(line=s, shot="Overhead shot", sources=[1, 2], passages=[dict(excerpt="A report")]) for s in lines
    ]
    parts = [dict(vertical=False, beats=beats)]
    result = {}

    async def save(stage, **values):
        result.update(values)

    async def ask(prompt, packet, limit):
        return dict(remove=[dict(id=i, category="repeat") for i in (0, 1, len(beats) - 1, True, -1, 50)])

    pages = [dict(id=i, text="", publisher=str(i)) for i in (1, 2)]
    asyncio.run(final_read(ask, parts, pages, save))
    assert result["final_trims"] == [(0, 1)]
    assert parts[0]["beats"] == beats[:1] + beats[2:]


def test_interrupted_reel_covers_the_story_and_skips_used_positions():
    from app.episode_stock import coverage_order

    windows = [(i, 0, 1) for i in range(9)]
    assert {row[0] for row in list(coverage_order(windows, ()))[:3]} == {0, 4, 8}
    assert next(coverage_order(windows, [0, 1, 2, 3]))[0] == 8
    assert list(coverage_order([], [])) == []


def test_independent_cut_review_rejects_spoilers_and_unbound_approvals():
    from app.episode_film_check import proposals, select

    detail = dict(suitable=True, visible="The finish line.", placement=[1, 0])
    editor = SimpleNamespace(
        metadata_json=dict(
            archive=[dict(frames=90, options=[[0, 0], [1, 0]], title="Race", artifact_id="clip")],
            parts=[
                dict(beats=[dict(line=line)])
                for line in ("The starting gun fired.", "They finished the race.")
            ],
        )
    )
    review = SimpleNamespace(
        metadata_json=dict(verdicts=dict(clip=dict(detail, placement=[0, 0], alternate=detail)))
    )
    cases = list(proposals(editor, review))

    async def ask(prompt, packet, limit):
        assert [x["observation"] for x in packet["items"]] == ["The finish line."] * 2
        ok = dict(seen="Finish", spoken="Finish", use=True)
        return dict(checks=[dict(ok, id=0, use=False), dict(ok, id=1), dict(ok, id=False), dict(ok, id=55)])

    assert asyncio.run(select(ask, "Race", cases)) == [["clip", 1, 0]]


def test_incomplete_or_incorrectly_bound_motion_check_never_permits_a_cut():
    import pytest
    from app.episode_film_check import accepted

    root = SimpleNamespace(
        id="root", owner_id=2, task_id=5, metadata_json=dict(film_check="job", archive_review="vision")
    )
    job = SimpleNamespace(
        owner_id=2,
        task_id=5,
        parent_run_id="root",
        executor_type="studio_film_check",
        parameters=dict(review="vision"),
        status="failed",
        metadata_json=dict(keep=[["a", 0, 1]]),
    )
    session = SimpleNamespace(get=lambda *_: job)
    assert accepted(session, root) == set()
    job.status = "succeeded"
    assert accepted(session, root) == {("a", 0, 1)}
    job.owner_id = 3
    with pytest.raises(ValueError):
        accepted(session, root)


def test_pillarboxed_film_leader_cannot_count_as_motion():
    import pytest

    samples = []
    for i in range(50):
        gray = np.zeros((80, 128), dtype=np.float32)
        gray[:, 16:-16] = 100 + i % 7 * 6
        samples.append((i / 5, gray))
    with pytest.raises(ValueError, match="motion"):
        best_window(samples)


def test_performance_pass_rechecks_claims_and_requires_an_independent_read(monkeypatch):
    import copy

    from app import episode_performance as performance

    lines = [
        "Why was the River Gate opened so late that night?",
        "Farmers near the estuary had already moved their cattle up the hill in anticipation of a significant flood.",
        "The engineers watched the water reach the red mark on the western wall of the old lock.",
        "The team had to wait for the tide to turn before they could open up the sluice gates.",
        "By midnight the current was finally running out to sea, carrying the flood water away from town.",
    ]
    source = [dict(text=t, sources=[1, 2]) for t in lines]
    pages = [dict(id=n, text="Report " + str(n), publisher=str(n)) for n in (1, 2)]
    parts = [dict(title="Crossing", beats=[dict(line="Old copy.")], vertical=True)]
    original = copy.deepcopy(parts)
    pitch = dict(chapters=[], shorts=["Gate"], core_sources=[1, 2])
    decisions = iter([False, False, False, True])
    checks = []

    async def verify(ask, beats, *args):
        checks.append(len(beats))
        return beats, [[dict(excerpt="proof")] for _ in beats]

    async def ask(prompt, packet, limit):
        if prompt == performance.TAKE:
            return dict(paragraphs=source)
        if prompt == performance.REVIEW:
            return dict(keep=next(decisions))
        return dict(
            shots=[dict(index=s["index"], picture=f"Sea wall {s['index']}") for s in packet["locked"]]
        )

    async def save(stage, **values):
        pass

    monkeypatch.setattr(performance, "check_claims", verify)
    for expected in [[], [0]]:
        assert (
            asyncio.run(
                performance.rehearse(
                    ask, parts, pages, pitch, SimpleNamespace(minutes=4, remit="film"), "River Gate", save
                )
            )
            == expected
        )
        if not expected:
            assert parts == original
    assert len(checks) == 4
    assert all(b["passages"] == [dict(excerpt="proof")] for b in parts[0]["beats"])


def test_reveal_veto_operates_on_shot_ids_and_resets_for_shorts():
    from app.episode_film_check import timeline

    parts = [
        dict(vertical=v, beats=[dict(line="The race begins."), dict(line="The team wins.")])
        for v in (False, True)
    ]
    keys = [("b", 0, 1), ("a", 0, 0), ("a", 1, 1)]
    items = [(k, {"reel": "The win", "observation": "Team on podium"}) for k in keys]

    async def check(prompt, packet, limit):
        assert len(packet["narration"]) == 2
        return dict(block=[dict(id=row["id"]) for row in packet["shots"] if row["line"] == 0])

    assert asyncio.run(timeline(check, "Race", parts, items, keys)) == [["b", 0, 1], ["a", 1, 1]]


def test_rehearsal_budget_is_bounded_and_only_applied_to_later_drafts():
    from app.episode_editor import draft_budget

    assert draft_budget(225, 182, 0) == 225
    assert draft_budget(225, 182, 1) == 225
    assert draft_budget(225, 182, 2) * 0.82 <= 182
    assert draft_budget(225, 110, 3) * 0.82 > 110
    assert draft_budget(85, 106, 2) * 1.16 < 106
    assert draft_budget(85, 102, 3) * 1.16 >= 102
    assert draft_budget(85, 85, 3) == 85


def test_rehearsal_extends_the_body_only_at_verified_sentence_boundaries(monkeypatch):
    from app import episode_performance as performance
    from app.episode_editor import Beat

    lines = [
        Beat(line=s, shot="Water gauge", sources=[1])
        for s in ("Why did the tide turn?", "Rain kept", "falling.", "It stopped at dawn.")
    ]
    proof = [[dict(start=i)] for i in range(len(lines))]
    packet = dict(subject="Tide", sources=[dict(id=1)])
    extra = "Water flowed back into the canal."

    async def ask(prompt, packet, limit):
        assert prompt == performance.FILL
        assert packet["allowed_after"] == [0, 2]
        return dict(paragraphs=[dict(after=i, text=extra, sources=[1]) for i in (False, 3, 1, 2, 2)])

    calls = []

    async def verify(_, beats, *args):
        calls.append(beats[0].line)
        return beats, [[dict(start=44)]]

    monkeypatch.setattr(performance, "check_claims", verify)
    edited, refs = asyncio.run(performance.expand(ask, lines, proof, packet, [], [1], 50))
    assert calls == [extra]
    assert [b.line for b in edited] == [b.line for b in lines[:-1]] + [extra, lines[-1].line]
    assert [p[0]["start"] for p in refs] == [0, 1, 2, 44, 3]
    assert len(lines) == len(proof) == 4


def test_rehearsal_can_recover_the_assigned_mystery_from_a_discarded_source():
    from app.episode_performance import reports

    pages = [
        dict(id=1, publisher="a", text="A story about a weir."),
        dict(id=2, publisher="b", text="The engineer repaired the broken lighthouse bulb."),
    ]
    draft = dict(beats=[dict(passages=[dict(page=1, start=0, excerpt="Weir")])])
    assert [p["id"] for p in reports(draft, pages, [1])] == [1]
    result = reports(draft, pages, [1], "Why was the lighthouse dark?")
    assert result[1]["text"] == pages[1]["text"]


def test_rewritten_fact_cannot_replace_the_hook_with_an_overview(monkeypatch):
    from app import episode_hooks

    parts = [
        dict(
            vertical=True,
            beats=[
                dict(line=s, sources=[1])
                for s in ("The sky was dark.", "The dam broke.", "The leaves floated away.")
            ],
        )
    ]

    async def verify(_, lines, *args):
        return [lines[0].model_copy(update={"line": "This is a story about a disaster."})], [[dict(start=1)]]

    monkeypatch.setattr(episode_hooks, "check_claims", verify)

    async def ask(*args):
        return dict(
            opening=dict(line="What went wrong by the river?", sources=[1]),
            ending=dict(line="The sky was still dark.", sources=[1]),
        )

    assert not asyncio.run(
        bookends(ask, [], dict(core_sources=[1]), parts, [0], SimpleNamespace(remit="story"), "River")
    )
    assert parts[0]["beats"][0]["line"] == "The sky was dark."


def test_duplicate_short_review_checks_solution_and_previous_index():
    from app.episode_performance import same_story

    results = iter(
        [
            dict(duplicate_of=True, solution="pump"),
            dict(duplicate_of=0),
            dict(duplicate_of=1, solution="gate"),
            dict(duplicate_of=0, solution="gate"),
        ]
    )

    async def ask(prompt, packet, limit):
        return next(results)

    assert asyncio.run(same_story(ask, ["pump"], "pump"))
    assert [asyncio.run(same_story(ask, ["pump"], "water")) for _ in range(4)] == [False, False, False, True]


def test_cold_open_discards_both_questions_and_recovers_unused_reports():
    parts = [
        dict(
            vertical=False,
            beats=[
                dict(line=line, sources=[1])
                for line in [
                    "What went wrong?",
                    "What really went wrong?",
                    "They stood on the jetty.",
                    "The ship was in trouble.",
                ]
            ],
        )
    ]

    async def ask(prompt, packet, limit):
        assert packet["script"] == [[dict(line="They stood on the jetty.", sources=[1])]]
        assert packet["reports"][1]["text"] == "The vessel reached shore."
        return {}

    pages = [dict(id=1, text="They waited."), dict(id=2, text="The vessel reached shore.")]
    assert not asyncio.run(
        bookends(ask, pages, dict(core_sources=[1]), parts, [0], SimpleNamespace(remit="story"), "River")
    )
    assert len(parts[0]["beats"]) == 4


def test_timeline_repair_needs_fresh_verification_and_cannot_change_a_question(monkeypatch):
    from app import episode_continuity as continuity

    lines = [
        "Did they make it home?",
        "They were at the port.",
        "It was raining inland.",
        "The ship left the harbor.",
    ]
    parts = [
        dict(
            title="Return",
            vertical=False,
            beats=[
                dict(
                    line=line,
                    shot="The harbor",
                    sources=[1, 2],
                    passages=[dict(excerpt="The ship left the harbor.")],
                )
                for line in lines
            ],
        )
    ]
    pages = [dict(id=i, publisher=str(i), text="Source " + str(i)) for i in (1, 2)]

    async def ask(prompt, packet, limit):
        if "remove" in packet:
            return dict(line="The crew was still at sea.")
        return dict(
            checks=[
                dict(index=i, place=p, proof="invented text")
                for i, p in enumerate(["it home", "at the port", "inland", "the harbor"])
            ]
        )

    calls = []

    async def verify(_, beats, *args):
        calls.append(beats[0].line)
        if len(calls) == 3:
            raise ValueError("unconfirmed")
        return beats, [[dict(page=2, start=3)]]

    async def direct(_, beats, options, passages):
        return [dict(**beats[0].model_dump(), passages=passages[0])]

    monkeypatch.setattr(continuity, "check_claims", verify)
    monkeypatch.setattr(continuity, "direct", direct)
    count = asyncio.run(
        continuity.reconcile(
            ask, parts, pages, dict(core_sources=[1]), SimpleNamespace(remit="return"), "River", [0]
        )
    )
    assert count == 1 and len(calls) == 3
    assert parts[0]["beats"][1]["passages"] == [dict(page=2, start=3)]
    assert [b["line"] for b in parts[0]["beats"]] == [lines[0], calls[1], *lines[2:]]


def test_retrieve_both_sides_of_a_spoken_contrast_without_transferring_units():
    from app.episode_research import anchors

    page = dict(
        id=1,
        text="The larger bridge is the subject of many different reports. A single lane at this crossing carries two buses and 3 bicycles.",
    )
    hits = anchors("How does the larger bridge handle 2 buses and three bicycles?", [page], quantities=True)
    assert hits[0]["excerpt"].startswith("A single lane")
    assert page["text"][hits[0]["start"] : hits[0]["end"]].strip() == hits[0]["excerpt"]


def test_vertical_writer_uses_its_own_scenes_and_cannot_fabricate_citations():
    from app.episode_editor import Beat
    from app.episode_performance import confirm_hook, scope_short, short_read

    report = "The harbor gate was opened using a cable."
    pages = [dict(id=4, text=report)]
    passage = dict(page=4, start=0, end=len(report), excerpt=report)
    beats = [dict(line=line, passages=[passage], sources=[4]) for line in ["Port", "Canal", "Tower"]]
    packet = dict(
        subject="Quay", assignment="Port", editorial_brief="phone", already_commissioned_shorts=["Tower"]
    )
    replies = iter([dict(scenes=[True, 0]), dict(scenes=[0, 1])])

    async def choose(*args):
        return next(replies)

    import pytest

    with pytest.raises(ValueError):
        asyncio.run(scope_short(choose, [dict(beats=beats)], packet))
    selected = asyncio.run(scope_short(choose, [dict(beats=beats)], packet))

    async def write(_, data, limit):
        assert data["facts"] == ["Port", "Canal"] and "Tower" not in str(data)
        return dict(
            hook="Who opened the gate?",
            obstacle="Two ships.",
            clue="An iron cable.",
            action="A tug moved.",
            answer="The tide had turned.",
        )

    draft = asyncio.run(short_read(write, packet, selected, pages))
    beat = Beat(line=draft[0]["text"], sources=[1], shot="A small gate")
    decisions = iter(
        [
            dict(verified=True, support=[True]),
            dict(verified=True, support=[2]),
            dict(verified=True, support=[1]),
        ]
    )

    async def verify(*args):
        return next(decisions)

    assert asyncio.run(confirm_hook(verify, beat, selected, [dict(id=4, text="Other")])) is None
    assert asyncio.run(confirm_hook(verify, beat, selected, pages)) is None
    assert asyncio.run(confirm_hook(verify, beat, selected, pages)) is None
    locked, proof = asyncio.run(confirm_hook(verify, beat, selected, pages))
    assert locked.sources == [4] and proof == [passage]


def test_vertical_excerpt_keeps_the_film_evidence_and_needs_an_answer(monkeypatch):
    from app import episode_performance as performance

    pages = [dict(id=i, publisher=str(i), text="Reference " + str(i)) for i in [1, 2]]
    lines = [
        "The small ferry lost power halfway through the crossing on Saturday morning.",
        "The captain knew that two fishing boats were leaving the inner harbor.",
        "The fishermen towed the ferry to the pier with their own ropes.",
    ]
    beats = [
        dict(line=line, sources=[1, 2], shot="The harbor", passages=[dict(page=1, start=i)])
        for i, line in enumerate(lines)
    ]
    packet = dict(subject="Ferry", already_commissioned_shorts=[], editorial_brief="")

    async def ask(prompt, packet, limit):
        if "script" in packet:
            return dict(
                options=[
                    dict(question="Which ferry?", lines=ids) for ids in ([0, 0, 1], [0, 2, 1], [False, 1, 2])
                ]
                + [dict(question="How did the ferry reach the pier?", lines=[0, 1, 2])]
            )
        assert packet["excerpt"] == lines and packet["question"].startswith("How")
        return {"answers": next(votes)}

    async def confirm(_, proposal, selected, pages):
        assert selected == beats
        return proposal, [dict(page=2, start=10)]

    async def direct(_, speech, directions, passages):
        return [dict(line=b.line, passages=p) for b, p in zip(speech, passages, strict=True)]

    monkeypatch.setattr(performance, "direct", direct)
    monkeypatch.setattr(performance, "confirm_hook", confirm)
    votes = iter([False, True])
    assert asyncio.run(performance.highlight(ask, [dict(beats=beats)], packet, pages)) is None
    result = asyncio.run(performance.highlight(ask, [dict(beats=beats)], packet, pages))
    assert [b["line"] for b in result[1:]] == lines
    assert [b["passages"] for b in result[1:]] == [b["passages"] for b in beats]


def test_outline_repair_cannot_override_trust_or_manufacture_missing_slots():
    from app.episode_editor import normalize_outline

    original = dict(usable=False, sources=[1], chapters=[{"premise": "A"}], shorts=["C"])
    replies = iter(
        [
            dict(chapters_1="A", shorts_1="C"),
            dict(chapters_1="A", chapters_2="B", shorts_1="C", usable=True, sources=[2]),
        ]
    )

    async def ask(prompt, packet, limit):
        assert packet["requested_keys"] == ["chapters_1", "chapters_2", "shorts_1"]
        return next(replies)

    assert asyncio.run(normalize_outline(ask, original, 2, 1)) == original
    assert asyncio.run(normalize_outline(ask, original, 2, 1)) == dict(original, chapters=["A", "B"])


def test_supplement_cannot_override_a_primary_record_or_add_unverified_end(monkeypatch):
    from app import episode_hooks as hooks
    from app.episode_continuity import challenge

    lines = [
        "Did they make it home?",
        "Two ships left the harbor.",
        "The ship was completely destroyed.",
        "The wind changed direction.",
        "They raised the sails.",
    ]
    body = [dict(line=line, shot="Sailing ship", sources=[1, 2], passages=[]) for line in lines]
    body[2].update(sources=[3], passages=[dict(page=3, excerpt="Could the ship have been destroyed?")])
    parts = [dict(beats=body, vertical=False)]
    pages = [dict(id=n, publisher=str(n), text=f"Report {n}") for n in (1, 2, 3)]

    async def compare(prompt, packet, limit):
        assert len(packet["central_reports"]) == 2 and packet["script"][2]["central"] is False
        return dict(omit=[dict(id=i, why="unsupported") for i in [True, 0, 4, 2]])

    assert asyncio.run(challenge(compare, parts, pages, [1, 2])) == [(0, 2)]
    votes = iter([False, True])

    async def ask(prompt, packet, limit):
        if "script" in packet:
            return dict(resolved=False, line="The ferry docked the next day.", sources=[1])
        return dict(accept=next(votes))

    async def verify(_, beats, *args):
        return beats, [[dict(excerpt="The ferry reached its destination.")]]

    async def direct(_, beats, options, passages):
        return [dict(**beats[0].model_dump(), passages=passages[0])]

    monkeypatch.setattr(hooks, "check_claims", verify)
    monkeypatch.setattr(hooks, "direct", direct)
    args = (ask, parts, pages, dict(core_sources=[1, 2]), SimpleNamespace(remit="story"), "Return", [0])
    assert not asyncio.run(hooks.resolution(*args))
    assert len(parts[0]["beats"]) == 4
    assert asyncio.run(hooks.resolution(*args))
    assert parts[0]["beats"][-1]["line"] == "The ferry docked the next day."


def test_non_question_cast_introduction_survives_and_ending_is_not_repeated():
    from app.episode_hooks import repeats_outcome

    parts = [
        dict(
            vertical=False,
            beats=[
                dict(line=line, sources=[1])
                for line in [
                    "Emma and Maya board the ferry.",
                    "The engines stop.",
                    "The boat begins to drift.",
                    "The tide turns.",
                ]
            ],
        )
    ]

    async def ask(prompt, packet, limit):
        assert packet["script"][0][0]["line"] == "Emma and Maya board the ferry."
        return {}

    assert not asyncio.run(
        bookends(ask, [], dict(core_sources=[1]), parts, [0], SimpleNamespace(remit="story"), "River")
    )
    assert repeats_outcome(
        "Then the cable snapped. The ferry drifted down the river.",
        "The ferry drifted down the river that night.",
    )
    assert not repeats_outcome("The ferry drifted down the river.", "The ferry returned to its home port.")


def test_whole_read_rejects_bad_evidence_ranges_and_keeps_proof_across_camera_cuts():
    import pytest
    from app.episode_long_take import bind, cut, source_book

    pages = [
        dict(id=i, text=("The river reached the ferry landing by sunrise. " * 22) + str(i)) for i in [3, 9]
    ]
    book = source_book(pages)
    assert len(book) > 2
    for hit in book.values():
        article = next(p["text"] for p in pages if p["id"] == hit["page"])
        assert hit["excerpt"] == article[hit["start"] : hit["end"]].strip()
    lines = [
        "Why was the river so high? The crossing had been dry for a decade.",
        "On Friday the tide overtook the road, and both ferries had to turn around.",
    ]
    proof = [dict(id=1, refs=[1]), dict(id=2, refs=[len(book)])]
    for invalid in [[], [True], [0], [len(book) + 1]]:
        with pytest.raises(ValueError):
            bind(dict(checks=[dict(id=1, refs=invalid), proof[1]]), lines, book)
    with pytest.raises(ValueError):
        bind(dict(checks=[proof[0], proof[0]]), lines, book)
    with pytest.raises(ValueError):
        bind(
            dict(checks=[proof[0], dict(proof[1], correction="The ferry speed rose by 88 percent.")]),
            lines,
            book,
        )
    spoken = cut(bind(dict(checks=proof), lines, book), True)
    assert " ".join(b.line for b, _ in spoken) == " ".join(lines)
    assert all(set(b.sources) == {h["page"] for h in hits} for b, hits in spoken)


def test_one_read_does_not_splice_unverified_voices_into_the_fallback():
    from app.episode_long_take import long_take

    calls = []

    async def ask(prompt, packet, limit):
        calls.append(packet["requested_fields"])
        return dict(opening="Only an opening?")

    async def save(stage, **values):
        assert stage == "revision"

    cfg = SimpleNamespace(minutes=4, shorts=1, remit="A story")
    assert asyncio.run(long_take(ask, cfg, dict(chapters=["A", "B"]), "Bridge", [], save)) is None
    assert len(calls) == 4 and "short_1" in calls[0] and "scene_2_4" in calls[0]


def test_final_reader_cannot_rewrite_or_invent_sentence_ids():
    import pytest
    from app.episode_long_take import screen_read

    checked = [
        (
            "Why was the river rising? The bridge was floating. Both boats made it home.",
            [dict(excerpt="The boats were safe.")],
        )
    ]
    votes = iter([[True], [0], [3], [1]])

    async def ask(prompt, packet, limit):
        return dict(remove=next(votes), rewrite="Do not copy this new sentence.")

    for _ in range(3):
        with pytest.raises(ValueError):
            asyncio.run(screen_read(ask, checked, ""))
    final = asyncio.run(screen_read(ask, checked, ""))
    assert final == [("Why was the river rising? Both boats made it home.", checked[0][1])]


def test_camera_slots_reset_on_stall_and_only_missing_directions_are_repaired():
    from app.episode_editor import Beat
    from app.episode_script import direct

    beats = [Beat(line=f"Event number {n}.", shot="Pending shot", sources=[1]) for n in range(9)]

    async def camera(prompt, packet, limit):
        if "locked" not in packet:
            assert packet["line"] == beats[7].line
            return dict(picture="A boat crosses the inlet.")
        if packet["locked"][0]["index"] != 0:
            return dict(shots=[])
        return dict(
            shots=[
                dict(index=m["index"], picture="A photo of " + m["line"])
                for m in packet["locked"]
                if m["line"] != beats[7].line
            ]
            + [dict(index=-1, picture="Invalid camera shot")]
        )

    result = asyncio.run(
        direct(camera, beats, dict(format="chapter", focus="A harbor"), passages=[[i] for i in range(9)])
    )
    assert [r["passages"] for r in result] == [[i] for i in range(9)]
    assert [r["shot"] for r in result] == [
        "A photo of " + b.line if i != 7 else "A boat crosses the inlet." for i, b in enumerate(beats)
    ]
