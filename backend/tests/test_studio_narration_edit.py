"""Speech editing preserves visual intent and never relaxes publication validation."""

import json
from copy import deepcopy

import pytest
from app.studio_narration_edit import apply_edit, word_hints
from app.studio_schema import Storyboard
from app.studio_storyboard import fit_timing
from test_studio_materials import board


def plan():
    first = board()["scenes"][0]
    return Storyboard.model_validate(
        board(
            scenes=[
                {**first, "duration_frames": 120},
                {
                    **first,
                    "visual_kind": "image",
                    "duration_frames": 600,
                    "narration": "Another useful idea follows.",
                },
                {**first, "visual_kind": "reuse", "reuse_scene": 1, "duration_frames": 60, "narration": ""},
            ]
        )
    )


def test_indexed_edits_only_change_narration_and_keep_all_visual_and_audio_fields():
    original = plan()
    snapshot = original.model_dump(mode="json")
    # JSON order is not timeline authority; explicit original indices are.
    text = json.dumps(
        {
            "lines": [
                {"scene": 2, "text": ""},
                {"scene": 0, "text": "Light reveals a pattern."},
                {"scene": 1, "text": "Look closely to understand it."},
            ]
        }
    )
    edited = apply_edit(
        original, text, {"audio": "voice_music", "narration_words": {"minimum": 9, "maximum": 9}}
    )
    assert original.model_dump(mode="json") == snapshot
    expected = deepcopy(snapshot)
    expected["scenes"][0]["narration"] = "Light reveals a pattern."
    expected["scenes"][1]["narration"] = "Look closely to understand it."
    assert edited.model_dump(mode="json") == expected


@pytest.mark.parametrize(
    "lines",
    [
        [{"scene": 0, "text": "valid"}],
        [{"scene": 0, "text": "valid"}, {"scene": 0, "text": "again"}, {"scene": 2, "text": ""}],
        [{"scene": False, "text": "valid"}, {"scene": 1, "text": "valid"}, {"scene": 2, "text": ""}],
        [{"scene": 0, "text": ""}, {"scene": 1, "text": "valid"}, {"scene": 2, "text": ""}],
        [
            {"scene": 0, "text": "valid"},
            {"scene": 1, "text": "valid"},
            {"scene": 2, "text": "Invented speech"},
        ],
        [
            {"scene": 0, "text": "valid", "duration_frames": 60},
            {"scene": 1, "text": "valid"},
            {"scene": 2, "text": ""},
        ],
    ],
)
def test_missing_duplicate_coerced_indices_silence_changes_and_visual_edits_are_rejected(lines):
    with pytest.raises(ValueError):
        apply_edit(plan(), json.dumps({"lines": lines}), {"audio": "voice_music"})


def test_pacing_hints_retain_total_budget_and_leave_room_on_short_video_beats():
    fitted = fit_timing(plan(), 26)
    hints = word_hints(fitted, 60, {})
    assert set(hints) == {0, 1}
    assert sum(hints.values()) == 60
    assert hints[0] <= 7 and hints[1] > 50
    # Advice never changes or trims the original script or timeline.
    assert fitted == plan()


@pytest.mark.parametrize(
    "line,accepted",
    [
        ("Another useful idea follows!", True),
        ("Another useful idea follows 9.", False),
        ("An unrelated sales pitch.", False),
    ],
)
def test_proofreading_is_narrow_and_cannot_change_shot_timing(line, accepted):
    from app.studio_narration_edit import apply_proofreading

    draft = plan()
    proposal = json.dumps(
        {"lines": [dict(scene=i, text=line if i == 1 else s.narration) for i, s in enumerate(draft.scenes)]}
    )
    if not accepted:
        with pytest.raises(ValueError):
            apply_proofreading(draft, proposal, {})
        return
    edited = apply_proofreading(draft, proposal, {})
    assert edited.frames == draft.frames
    assert edited.scenes[1].narration == line
    assert edited.scenes[0] == draft.scenes[0]


@pytest.mark.asyncio
async def test_bad_optional_proofread_keeps_valid_plan_and_stop_still_propagates(monkeypatch):
    from types import SimpleNamespace

    from app.run_transactions import RunStopped
    from app.studio_narration_edit import proofread

    draft = plan()
    events = []
    monkeypatch.setattr("app.studio_narration_edit.append_event", lambda *a: events.append(a[-1]))

    async def db(action):
        return action()

    async def malformed(*args, **kwargs):
        return "{}"

    async def stopped(*args, **kwargs):
        raise RunStopped()

    assert await proofread(draft, {}, None, SimpleNamespace(id="fixture"), db, malformed) is draft
    assert events == [dict(outcome="rejected")]
    with pytest.raises(RunStopped):
        await proofread(draft, {}, None, None, db, stopped)


def test_casting_directs_the_anchor_without_changing_script_or_following_cues():
    from app.studio_narration_edit import cast_original_voice

    draft = plan()
    edited = cast_original_voice(draft, "warm adult presenter")
    assert edited.scenes[0].narration_segments[0].style == "warm adult presenter"
    assert edited.scenes[0].narration == draft.scenes[0].narration
    assert edited.scenes[1:] == draft.scenes[1:]
    draft.scenes[0].narration = "a" * 1000
    assert cast_original_voice(draft, "a warm expressive host") == draft


def test_speech_check_detects_dropped_opening_even_when_the_rest_matches():
    from app.studio_voice_review import discrepancy

    assert discrepancy("W świetle dnia.", "W ŚWIETLE DNIA!") == 0
    assert (
        discrepancy(
            "Good morning, let's talk about the history of the telescope.",
            "A day let's talk about the history of the telescope.",
        )
        > 0.45
    )
    assert discrepancy("Zobacz, jak działa światło.", "Zobacz jak działa światlo") < 0.45
    assert discrepancy("An original line", "") == 1


@pytest.mark.parametrize(
    "old,new,expected", [(0.66, 0.0, "retry"), (0.66, 0.9, "original"), (0.66, 0.66, "original")]
)
def test_local_speech_review_keeps_the_closer_take(monkeypatch, old, new, expected):
    from app import studio_voice_review as review

    monkeypatch.setattr(
        review,
        "read_take",
        lambda session, root, take, line: (take["speech"], old if take["speech"] == "original" else new),
    )
    monkeypatch.setattr(review, "append_event", lambda *a: None)
    from types import SimpleNamespace

    voices = {}
    pending = {
        "kind": "review",
        "scene": 0,
        "run_id": "transcript",
        "speech": "retry",
        "first": {"speech": "original", "transcript": "prior"},
    }
    assert not review.advance_review(
        None, SimpleNamespace(id="test"), None, plan(), None, voices, None, pending
    )
    assert voices == {"0": expected}


def test_selected_names_correct_only_unique_typos_in_new_copy():
    from app.studio_copy import ground_names, selected_names

    draft = plan()
    draft.scenes[1].narration = "Visit mirrorr.co.uk today."
    draft.scenes[1].title = "MIRROR.co.uk"
    draft.scenes[1].body = "minor.co.uk miror.net mirrow.co.uk"
    draft.scenes[1].points = ["miror.co.uk", "keep@miror.co.uk"]
    names = selected_names([{"url": "https://Mirror.co.uk/learn"}])
    new = ground_names(draft, {}, names, "Also compare mirrow.co.uk.")
    assert new.scenes[1].narration == "Visit Mirror.co.uk today."
    assert new.scenes[1].title == draft.scenes[1].title
    assert new.scenes[1].body == draft.scenes[1].body
    assert new.scenes[1].points == ["Mirror.co.uk", "keep@miror.co.uk"]
    names["minor.co.uk"] = "Minor.co.uk"
    assert ground_names(draft, {}, names, "").scenes[1].points == draft.scenes[1].points


def test_speech_check_does_not_spend_a_take_on_word_segmentation():
    from app.studio_voice_review import discrepancy

    assert discrepancy("OpenAI builds a new light house", "Open AI builds a new lighthouse") == 0
    assert (
        discrepancy(
            "Read the four reports. Check two numbers, no guesswork.",
            "Read the 4 reports. Check 2 numbers, no guess work.",
        )
        < 0.45
    )
    assert discrepancy("Chapter 10, page 27", "Chapter 15, page 28") > 0.45
