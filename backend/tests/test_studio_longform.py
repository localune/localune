import asyncio
import json

import pytest
from app.studio_longform import eligible, generate, parse_outline


def test_longform_budget_retries_each_batch_and_keeps_visual_sources_closed():
    frozen = dict(
        options={"duration_seconds": 300, "audio": "voice"},
        original_narration=True,
        cutaways=True,
        timed_cast=True,
        presenter_pace="natural",
        narration_language="en",
        cinematic_insert="video",
    )
    assert eligible(frozen, {})
    assert not eligible(frozen, {"asset": {}})
    assert not eligible({**frozen, "options": {**frozen["options"], "narration_words": {"maximum": 50}}}, {})
    calls = []
    stages = []

    async def ask(messages, **kw):
        data = json.loads(messages[1]["content"])
        calls.append(data)
        if "batch" not in data:
            return json.dumps(
                dict(
                    title="Optics",
                    throughline="A beam and a prism",
                    beats=[
                        {
                            "kind": "image" if i == 3 else "video" if i == 9 else "graphics",
                            "label": "Optical waves",
                            "idea": f"Chapter {i}",
                        }
                        for i in range(27)
                    ],
                )
            )
        if not data.get("correction"):
            return "{}"
        value = {}
        for i, slot in data["batch"].items():
            page = {"narration": ("word " * slot["target_words"]).strip()}
            if slot["kind"] in {"image", "video"}:
                page["visual_brief"] = "A clear prism in sunlight"
            if slot["kind"] == "graphics":
                page.update(illustration="waveform")
            value[i] = page
        return json.dumps(value)

    async def progress(*args):
        stages.append(args)

    plan = asyncio.run(generate(frozen, ask, progress))
    assert len(calls) == 11 and stages[-1] == ("script", 27, 27)
    assert plan.frames == 9000 and plan.scenes[9].duration_frames <= 120
    assert plan.scenes[0].layout == "title" and plan.scenes[-1].layout == "closing"
    assert plan.scenes[4].title == "Optical waves"
    assert plan.scenes[3].visual_kind == "image" and plan.scenes[4].illustration == "waveform"
    assert 620 < sum(len(s.narration.split()) for s in plan.scenes) < 670
    assert all(not s.source_artifact_id for s in plan.scenes)


def test_outline_rejects_missing_footage_or_unknown_source():
    beats = [{"label": "An idea", "idea": "A question"} for i in range(10)]
    for extra in ({}, {"kind": "library", "source_artifact_id": "unknown"}):
        beats[2].update(extra)
        with pytest.raises(ValueError):
            parse_outline(json.dumps(dict(title="Light", throughline="A prism", beats=beats)), 10, "video")
