import asyncio
from types import SimpleNamespace as Record

import pytest
from app.episode_editor import Beat
from app.episode_exhibit import signal_plate
from app.episode_review import Match, Screen, review_options
from app.episode_screening import Observation, Verdict, apply, judge, samples
from app.episode_script import direct


def test_separate_team_review_is_opt_in_and_does_not_authorize_portraits():
    scene = dict(line="The engineers tested the bridge.", shot="Bridge test", phrases=["bridge"])
    parts = [dict(vertical=False, beats=[scene])]
    row = dict(part=0, scene=0, options=[[0, 0]], title="Bridge inspection", frames=0)

    def assess(content, prompt, schema):
        if schema is Screen:
            return Screen(observation="Team on a bridge", classification=content, framing="wide")
        return Match(observation="Inspecting bridge", classification="direct", framing="wide")

    for value, allowed, expected in [("group", False, False), ("group", True, True), ("people", True, False)]:
        response = review_options(value, row, parts, assess, set(), groups=allowed)
        assert response["suitable"] is expected


def test_rushes_are_checked_blind_and_bound_to_the_actual_export():
    def assess(content, prompt, schema):
        if schema is Observation:
            assert "tunnel" not in prompt
            return Observation(observation="A sailboat at sea", classification="visible", framing="wide")
        assert "tunnel" in prompt and "sailboat" in prompt
        return Verdict(observation="Wrong location", classification="conflict", framing="wide")

    part = dict(title="The dig", beats=[dict(line="They entered the tunnel.")])
    result = judge(b"picture", "Railway", part, 0, assess)
    assert result["decision"] == "conflict"
    assert judge(b"picture", "Railway", part, 0, lambda *_: None) == {"decision": "unknown"}
    ep = Record(
        id="episode", owner_id=2, task_id=1, metadata_json=dict(screening="id", clips=[dict(sha256="frozen")])
    )
    review = Record(
        owner_id=2,
        task_id=1,
        parent_run_id="episode",
        executor_type="studio_archive_review",
        parameters=dict(stage="screening", hashes=["frozen"]),
        status="succeeded",
        metadata_json={"screening": {"0/0": result}},
    )
    session = Record(get=lambda *_: review)
    packet = {"parts": [part]}
    apply(session, ep, packet)
    assert part["beats"][0]["screening"] == result
    review.parameters["hashes"] = ["wrong"]
    with pytest.raises(ValueError, match="exports"):
        apply(session, ep, packet)
    review.owner_id = 3
    with pytest.raises(ValueError, match="Unbound"):
        apply(session, ep, packet)
    with pytest.raises(ValueError, match="clock"):
        next(samples(None, [1], lambda: None))


def test_conflict_card_can_be_read_in_both_orientations():
    cue = Record(
        channel="Series", title="The dig", frames=100, groups=[(10, 95, [["Two", "engines"]], [10, 50])]
    )
    for size in [(1080, 1920), (1920, 1080)]:
        cue.typography = tuple(cue.groups)
        a = signal_plate(size, cue, 20)
        b = signal_plate(size, cue, 77)
        assert a.size == b.size == size and a.tobytes() != b.tobytes()


def test_direction_keeps_subject_and_context_in_each_batch():
    seen = []

    async def camera(prompt, packet, limit):
        assert packet["subject"] == "Railway" and len(packet["locked"]) <= 6
        items = packet["locked"]
        seen.append(items)
        return {
            "shots": [dict(index=b["index"], picture=f"A picture of crossing {b['index']}") for b in items]
        }

    beats = [Beat(line=f"Spoken line {i}.", shot="Pending shot", sources=[1]) for i in range(13)]
    result = asyncio.run(
        direct(camera, beats, dict(pages=[], assignment="Railway", format="chapter 1", focus="A tunnel"))
    )
    assert len(result) == 13 and len(seen) == 3
    assert seen[-1][0]["context_only"] == "Spoken line 10. Spoken line 11."


def test_rejected_library_still_is_not_reapplied_over_its_replacement():
    from app.episode_review import place

    original = dict(part=0, scene=0, frames=0, position=0.1, provider="Example", options=[[0, 0]])
    cue = Record(first=True, part=0, frames=110, presenter=False, replace=True, library=True)
    assert place([[cue]], [original]) == []
    cue.library = False
    assert len(place([[cue]], [original])) == 1
