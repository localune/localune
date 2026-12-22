import asyncio
import json

import pytest
from app.studio_longform import Script, eligible, expand_short_script, generate, validate_script


@pytest.mark.parametrize("audio", ["voice", "voice_music"])
def test_script_and_visual_passes_are_separate_and_timed(audio):
    frozen = dict(
        options={"duration_seconds": 300, "audio": audio},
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
    continuity = "A green ray enters the glass."
    calls = []
    stages = []

    async def ask(messages, **kw):
        data = json.loads(messages[1]["content"])
        calls.append(data)
        if "transcript" in data:
            assert "continuity" not in data and "look" not in data
            return "{}"
        if len(calls) > 1:
            assert data["continuity"] == continuity
        if "original_brief" in data:
            return "{}"
        if "paragraphs" in data:
            assert "look" not in data
            if not data.get("correction"):
                return json.dumps({"2": (continuity + " Let us follow its path to the exit. ") * 2})
            assert "repeats passage" in data["correction"]
            return '{"2":"Here is a replacement sentence for this example."}'
        if "total_words" in data:
            return json.dumps({"narration": "word " * data["total_words"]})
        if "requirements" in data:
            assert "look" not in data and "spotlight" not in str(data)
            return json.dumps(
                dict(
                    title="Optics",
                    opening="Welcome to this demonstration",
                    closing="Now try it yourself",
                    sections=["Light", "Prism", "Spectrum", "Colors", "Exercise"],
                )
            )
        if "batch" not in data:
            return json.dumps(
                dict(
                    story="A ray of light through glass",
                    continuity=continuity,
                    look="A spotlight on the table",
                    images=4,
                    videos=1,
                    **({"music_brief": "Quiet piano"} if audio == "voice_music" else {}),
                )
            )
        if not data.get("correction"):
            return "{}"
        assert data["look"] == "A spotlight on the table"
        value = {}
        for i, slot in data["batch"].items():
            if slot["kind"] in {"image", "video"}:
                value[i] = {"visual_brief": "A clear prism in sunlight"}
            else:
                value[i] = dict(title="Optical waves", illustration="waveform")
        return json.dumps(value)

    async def progress(*args):
        stages.append(args)

    plan = asyncio.run(generate(frozen, ask, progress))
    assert plan.scenes[2].narration == "Here is a replacement sentence for this example."
    assert plan.audio == audio
    assert plan.music_brief == ("Quiet piano" if audio == "voice_music" else "")
    assert len(calls) == 21 and stages[-1] == ("design", 26, 27)
    assert plan.frames == 9000 and plan.scenes[13].duration_frames <= 120
    assert plan.scenes[0].layout == "title" and plan.scenes[-1].layout == "closing"
    assert plan.scenes[4].title == "Optical waves"
    assert plan.scenes[3].visual_kind == "image" and plan.scenes[4].illustration == "waveform"
    assert 660 < sum(len(s.narration.split()) for s in plan.scenes) < 710
    assert all(not s.source_artifact_id and "spotlight" not in s.narration for s in plan.scenes)


def test_script_rejects_missing_passages_and_overrides():
    for paragraphs in [{"1": "test", "3": "other"}, ["short"] * 3]:
        with pytest.raises(ValueError):
            validate_script(
                json.dumps(
                    dict(title="Light", opening="A prism", paragraphs=paragraphs, closing="See the result")
                ),
                ["graphics"] * 4,
                50,
                strict=True,
            )


@pytest.mark.parametrize("invented", ["An accuracy of 15.3%", "Width × depth = skill", "It takes 2012% more"])
def test_graphics_cannot_add_statistics_or_formulas(invented):
    from app.studio_longform import page

    with pytest.raises(ValueError, match="numbers"):
        page({"title": "In 2012", "body": invented}, "graphics", "In 2012 the results improved.", 1)
    assert (
        page(
            {"title": "2012", "body": "Better results"}, "graphics", "In 2012 the results improved.", 1
        ).title
        == "2012"
    )


def test_repeated_farewell_cannot_split_a_lesson():
    payload = dict(
        title="A lens",
        opening="Let's begin",
        paragraphs=[
            "A ray crosses the glass. See you next time.",
            "Follow the ray through the lens.",
            "Now try it at home.",
        ],
        closing="See you next time!",
    )
    with pytest.raises(ValueError, match="ending already appears"):
        validate_script(json.dumps(payload), ["graphics"] * 3, 26, strict=False)


def test_short_draft_expands_from_existing_text_and_keeps_fixed_footage():
    original = Script(
        title="Glass",
        opening="Come and see",
        paragraphs=["Light travels." for _ in range(6)],
        closing="Try it for yourself",
    )

    async def request(direction, data, read):
        assert all(t == "Light travels." for t in data["passages"].values())
        return read(
            json.dumps({k: "A ray of light travels through a glass plate." for k in data["passages"]}), 0
        )

    result = asyncio.run(expand_short_script(original, ["graphics"] * 5 + ["video"], 54, request))
    assert result.opening == original.opening and result.closing == original.closing
    assert result.paragraphs[-1] == original.paragraphs[-1] and result.paragraphs[0] != original.paragraphs[0]


def test_valid_addresses_are_not_rejected_for_exceeding_a_pacing_suggestion():
    opening = (
        "Welcome to a short course on colour. How many different colours can you see in a drop of water?"
    )
    data = dict(
        title="Colour",
        opening=opening,
        paragraphs=["A ray crosses the glass.", "Follow it through.", "Now try it at home."],
        closing="Thanks!",
    )
    script = validate_script(json.dumps(data), ["graphics"] * 3, 34, strict=False)
    assert script.opening == opening


def test_alignment_respects_short_footage_and_preserves_every_word():
    from app.studio_longform import align_passages

    source = [
        "A glass prism separates sunlight into a spectrum. Look carefully.",
        "The resulting colors have different wavelengths. Each one bends by a slightly different amount. Try turning the prism.",
        "",
    ]
    result = align_passages(source, ["graphics", "video", "image"])
    assert " ".join(result).split() == " ".join(source).split()
    assert 0 < len(result[1].split()) <= 12
    assert all(result)


def test_segmented_recovery_only_writes_the_current_section():
    from app.studio_longform import Treatment, draft_sections

    treatment = Treatment(
        story="How a prism works", continuity="One prism", look="Daylight", images=0, videos=0
    )

    async def request(direction, data, read):
        if "total_words" not in data:
            return read(
                json.dumps(
                    dict(
                        title="Optics",
                        opening="Come and see",
                        closing="Now try it",
                        sections=["Incoming ray", "Split beam"],
                    )
                ),
                0,
            )
        return read(json.dumps({"narration": (data["current"] + " ") * (data["total_words"] // 2)}), 0)

    script = asyncio.run(
        draft_sections(request, treatment, ["graphics"] * 7, {str(n + 1): 2 for n in range(7)}, "en", 20)
    )
    assert " ".join(script.paragraphs).split() == ("Incoming ray " * 5 + "Split beam " * 2).split()


def test_condense_rewrites_the_complete_sequence_instead_of_dropping_steps():
    from app.studio_longform import condense

    passage = "First turn the tap off. Second remove the old hose. Third fit a new hose."

    async def request(direction, data, read):
        assert data["passage"] == passage
        with pytest.raises(ValueError, match="Measured"):
            read('{"narration":"First and third."}', 0)
        return read('{"narration":"Stop the water, remove the hose, fit its replacement."}', 1)

    assert (
        asyncio.run(condense(passage, "Repair", 9, request))
        == "Stop the water, remove the hose, fit its replacement."
    )


def test_listener_check_uses_only_spoken_evidence_and_respects_video_budget():
    from app.studio_longform import check_listener_copy

    script = Script(
        title="An experiment",
        opening="Try this",
        closing="Now you know",
        paragraphs=["Do we know the temperature?", "Check the instrument.", "It was twenty degrees."],
    )

    async def request(direction, data, read):
        assert set(data) == {"request", "transcript", "opening", "closing"}
        with pytest.raises(ValueError, match="existing passage"):
            read('{"9":"extra"}', 0)
        with pytest.raises(ValueError, match="paragraph 2"):
            read(json.dumps({"1": "Start", "2": "look " * 13, "3": "Finish"}), 1)
        return read('{"3":"The reading is missing."}', 2)

    result = asyncio.run(
        check_listener_copy(script, ["graphics", "video", "graphics"], 18, request, "Experiment")
    )
    assert result.paragraphs == [*script.paragraphs[:2], "The reading is missing."]


def test_detect_runaway_list_before_synthesis():
    from app.studio_longform import check_cadence

    check_cadence("We bend the light. We change the angle. We see a spectrum.")
    with pytest.raises(ValueError, match="connected natural prose"):
        check_cadence("We walk. We stroll. We run. We race. We sprint. We stop.")


def test_numbered_outline_preserves_exact_source_per_section_only_when_unambiguous():
    from app.studio_longform import numbered_outline

    brief = "A short talk.\n\n1. Refraction in glass\n2. Explain Snell’s law.\n\nUse a dark palette."
    assert numbered_outline(brief, 2) == ["Refraction in glass", "Explain Snell’s law."]
    assert not numbered_outline(brief, 3)
    assert not numbered_outline(brief.replace("2.", "3."), 2)
    assert not numbered_outline(brief + "\n\n" + brief, 2)


def test_diagram_replaces_generated_image_but_cannot_change_script_or_clock():
    from app.studio_diagrams import apply_plots
    from app.studio_revision_reuse import storyboard_audio_contract
    from app.studio_schema import Shot, Storyboard

    photo = Shot(
        purpose="An array of coins",
        visual_kind="image",
        visual_brief="A close-up with coins",
        duration_frames=150,
        narration="Count them.",
    )
    board = Storyboard(
        title="Sorting",
        concept="Sort by color",
        hook="Look closely",
        audio="voice",
        scenes=[photo, photo, photo],
    )
    plot = {"plot": {"arrangement": "grid", "count": 8, "color": "orange"}, "title": "How many?"}
    updated = apply_plots(board, json.dumps({"2": plot}), {"2"})
    assert updated.scenes[1].illustration.count == 8
    assert updated.scenes[1].visual_kind == "graphics"
    assert board.scenes[1].visual_kind == "image"
    assert storyboard_audio_contract(board) == storyboard_audio_contract(updated)
    for bad in [
        {"1": plot},
        {"2": {**plot, "narration": "new"}},
        {"2": {**plot, "source_artifact_id": "id"}},
    ]:
        with pytest.raises(ValueError):
            apply_plots(board, json.dumps(bad), {"2"})


def test_repetition_check_crosses_different_scene_boundaries():
    from app.studio_longform import check_repetition

    phrases = [
        "Watch closely. First I place the key",
        "inside the box and turn the dial to the left.",
        "Here the camera follows the key.",
        "FIRST I place the key inside the box, and turn",
        "the dial to the left!",
    ]
    check_repetition(phrases[:-1])
    with pytest.raises(ValueError, match="Passage 4 repeats passage 1"):
        check_repetition(phrases)
    check_repetition(["Look closely at the key."] * 4)


def test_budget_does_not_accumulate_rounding_drift_or_expand_video_slots():
    from app.studio_longform import passage_targets

    slots = ["video", "graphics", "image", "graphics", "graphics"] * 5
    targets = passage_targets(slots, 696)
    assert sum(targets.values()) + 22 == 696
    for i, kind in enumerate(slots, 1):
        assert targets[str(i)] in ({8} if kind == "video" else {31, 32})


def test_repair_only_rewrites_later_occurrences_across_different_cuts():
    from app.studio_longform import repair_repetitions

    script = Script(
        title="Light",
        opening="Welcome!",
        paragraphs=[
            "If you look carefully at the white screen you can see three separate circles of light.",
            "The lenses are now further apart.",
            "If you look carefully at the white",
            "screen you can see three separate circles of light.",
            "Which spot moved?",
        ],
        closing="Try it now.",
    )
    slots = ["graphics", "image", "video", "graphics", "graphics"]
    target = len(" ".join([script.opening, *script.paragraphs, script.closing]).split())

    async def request(direction, data, read):
        assert data["rewrite_words"] == {"3": 7, "4": 9}
        assert data["continuity"] == "Three lights"
        with pytest.raises(ValueError, match="replacement keys"):
            read('{"1":"Change the source."}', 0)
        with pytest.raises(ValueError, match="repeats passage"):
            read(json.dumps({k: data["paragraphs"][k] for k in ("3", "4")}), 1)
        return read(
            json.dumps(
                {
                    "3": "Now focus on just the middle circle.",
                    "4": "Compare its position to the two spots around it.",
                }
            ),
            2,
        )

    result = asyncio.run(repair_repetitions(script, slots, target, request, "Three lights"))
    assert result.paragraphs[:2] == script.paragraphs[:2]
    assert result.paragraphs[2].startswith("Now focus")
    assert result.paragraphs[4] == script.paragraphs[4]
    assert asyncio.run(repair_repetitions(result, slots, target, None, "Three lights")) is result


@pytest.mark.parametrize("provider_error", [False, True])
def test_longform_only_closes_retries_for_exhausted_model_corrections(provider_error):
    from types import SimpleNamespace

    from app.studio_longform import write_program

    calls = []

    async def consume(*args, **kwargs):
        calls.append(args)
        if provider_error:
            raise ValueError("provider unavailable")
        return "{}"

    async def database(action):
        return action()

    frozen = dict(options=dict(duration_seconds=240, audio="voice"), narration_language="en")
    run = SimpleNamespace(parameters={"frozen": frozen}, metadata_json={"kept": True})
    with pytest.raises(ValueError, match="provider unavailable" if provider_error else "could not correct"):
        asyncio.run(write_program(SimpleNamespace(consume=consume), None, run, database))
    if provider_error:
        assert len(calls) == 1 and run.metadata_json == {"kept": True}
    else:
        assert len(calls) == 3 and run.metadata_json == {"kept": True, "studio_planning_exhausted": True}
        assert run.parameters["studio_last_proposal"] == "{}"


def test_output_limit_retries_only_the_current_stage_within_the_same_budget():
    from app.local_provider import CompletionLimitReached
    from app.studio_longform import CorrectionsExhausted

    messages_seen = []

    async def ask(messages, **kw):
        data = json.loads(messages[1]["content"])
        messages_seen.append(data)
        if "original_brief" in data:
            return "{}"
        if "requirements" in data:
            raise CompletionLimitReached("interrupted")
        return json.dumps(
            dict(story="Ray through glass", continuity="One prism", look="Daylight", images=1, videos=1)
        )

    async def progress(*args):
        pass

    frozen = dict(options=dict(duration_seconds=270, audio="voice"), narration_language="en")
    with pytest.raises(CorrectionsExhausted, match="output limit"):
        asyncio.run(generate(frozen, ask, progress))
    assert len(messages_seen) == 5
    for data in messages_seen[3:]:
        assert data["requirements"] == "Ray through glass"
        assert "compact JSON" in data["correction"] and "previous_attempt" not in data


def test_remove_exact_repeated_bridge_without_erasing_short_shot_or_distinct_claim():
    from app.studio_longform import join_narration_cuts

    example = ["Look at the exit. Notice the change.", "Notice the change. Now try turning the prism."]
    assert join_narration_cuts(example) == [example[0], "Now try turning the prism."]
    for continuation in ("Notice the change.", "Notice a change. Now compare.", "Does it change?"):
        assert join_narration_cuts([example[0], continuation]) == [example[0], continuation]


@pytest.mark.parametrize(
    "quote", ['"Separate the red and green beams."', "“Separate the red and green beams.”"]
)
def test_exact_spoken_example_replaces_description_on_same_card(quote):
    from app.studio_longform import page

    design = {"title": "Instructions", "body": "Try these instructions."}
    card = page(design, "graphics", f"Here is the instruction: {quote}", 1)
    assert card.body == quote
    for line in (
        'Two terms: "red" and "green".',
        'Start "here", then "separate the red and green beams".',
        'A long fragment "' + "example " * 22 + '"',
    ):
        assert page(design, "graphics", line, 1).body == design["body"]


def test_step_graphics_reveal_concrete_entries_without_new_claims():
    from app.studio_longform import page

    line = "Hold the glass steady. Trace the light. Move the lens."
    points = ["Hold the glass", "Trace the light", "Move the lens"]
    graphic = dict(title="Try this", points=points, illustration="orbit")
    card = page(graphic, "graphics", line, 7)
    assert card.layout == "steps" and card.points == points
    assert not card.illustration and not card.body and card.narration == line
    with pytest.raises(ValueError, match="numbers"):
        page({**graphic, "points": [*points, "Watch for 50 seconds"]}, "graphics", line, 7)
    with pytest.raises(ValueError, match="short points"):
        page({**graphic, "points": ["a", ""]}, "graphics", line, 7)
    spoken = page(graphic, "graphics", f'Say this: "{line}"', 7)
    assert spoken.layout == "quote" and spoken.body == f'"{line}"' and not spoken.points


def test_cadence_rejects_successive_slogans_even_with_different_first_words():
    from app.studio_longform import check_cadence

    with pytest.raises(ValueError, match="connected natural"):
        check_cadence("Try. Make it. Build more. Trust yourself. Right now. Never stop.")
    check_cadence("Wait. Look closer. The glass is not where it seemed to be. Why?")


def test_quote_continuation_does_not_invent_or_repeat_display_text():
    from app.studio_longform import page, split_quotations

    lines = [
        'Consider this. "Take the paper',
        "and hold it up",
        'against the light." What happens?',
        "The glass glows.",
    ]
    assert not split_quotations(['Here is "one example." See it?', 'Next is "another example."'])
    excerpts = split_quotations(lines)
    assert list(excerpts.values()) == ['"Take the paper', "and hold it up", 'against the light."']
    for i, words in excerpts.items():
        card = page(dict(title="Try this"), "graphics", lines[i - 1], i, excerpt=words)
        assert card.body == words and card.layout == "quote" and card.narration == lines[i - 1]
    assert not split_quotations(['"One small lens."', '"Another small lens."'])


def test_continuity_review_can_correct_facts_but_cannot_replace_the_production():
    from app.studio_longform import ScoredTreatment, review_continuity

    draft = ScoredTreatment(
        story="The vessel sails on Monday.",
        continuity="Monday?",
        look="Fog",
        images=2,
        videos=1,
        music_brief="Piano",
    )

    async def request(direction, data, read):
        assert data["original_brief"] == {"brief": "Explain what we know."}
        with pytest.raises(ValueError):
            read('{"music_brief":"New music"}', 0)
        return read('{"story":"The departure is uncertain.","continuity":"Monday is a suggestion."}', 1)

    result = asyncio.run(review_continuity(request, draft, {"brief": "Explain what we know."}))
    assert result.continuity == "Monday is a suggestion." and result.story == "The departure is uncertain."
    assert (
        result.music_brief == "Piano" and result.look == "Fog" and result.videos == 1 and result.images == 2
    )


def test_local_word_overrun_keeps_closest_complete_passage_and_rebalances_later_sections():
    from app.studio_longform import CorrectionsExhausted, Treatment, draft_sections

    targets = []

    async def request(direction, data, read):
        if "passage" in data:
            for i, size in enumerate([6, 12, 15]):
                with pytest.raises(ValueError):
                    read(json.dumps({"narration": "source " * size}), i)
            raise CorrectionsExhausted("Too long")
        if "total_words" in data:
            targets.append(data["total_words"])
            return read(json.dumps({"narration": "source " * 16 if len(targets) == 1 else "after " * 8}), 0)
        return read(
            json.dumps(
                dict(
                    title="Optics",
                    opening="Come and see",
                    closing="Now try it",
                    sections=["Incoming ray", "Split beam"],
                )
            ),
            0,
        )

    treatment = Treatment(
        story="How a prism works", continuity="One prism", look="Daylight", images=0, videos=0
    )
    script = asyncio.run(
        draft_sections(request, treatment, ["graphics"] * 10, {str(i + 1): 2 for i in range(10)}, "en", 26)
    )
    assert targets == [10, 8]
    assert " ".join(script.paragraphs).split() == ["source"] * 12 + ["after"] * 8


def test_rejected_listener_edits_cannot_break_a_valid_cut_or_admit_a_duplicate():
    from app.studio_longform import CorrectionsExhausted, check_listener_copy

    quote = "A single beam of light can split into many different colors in a prism."
    script = Script(
        title="Light",
        opening="Watch closely",
        closing="Now try",
        paragraphs=[
            "What happens when sunlight enters a transparent material at a slightly different angle?",
            quote,
            "Now move the glass and notice how the spectrum moves across the wall.",
        ],
    )

    async def request(direction, data, read):
        with pytest.raises(ValueError, match="repeats passage"):
            read(json.dumps({"1": quote}), 2)
        raise CorrectionsExhausted("repeated")

    def reviewed():
        return asyncio.run(check_listener_copy(script, ["graphics"] * 3, 45, request, "Experiment"))

    assert reviewed() == script
    script.paragraphs[0] = quote
    with pytest.raises(ValueError, match="repeats passage"):
        reviewed()


def test_tightening_preserves_the_video_window_and_does_not_change_other_chapters():
    from app.studio_longform import tighten_script

    script = Script(
        title="Light",
        opening="Watch closely",
        closing="Now try",
        paragraphs=["beam " * 12 for _ in range(5)] + ["angle " * 8 for _ in range(5)],
    )

    async def request(direction, data, read):
        assert data["word_budget"] == 50 and data["previous"] == ""
        with pytest.raises(ValueError, match="Measured"):
            read(json.dumps({"narration": "beam " * 60}), 0)
        return read(json.dumps({"narration": "beam " * 50}), 1)

    result = asyncio.run(
        tighten_script(script, ["graphics"] * 2 + ["video"] + ["graphics"] * 7, 94, request, "Sunlight")
    )
    assert result.paragraphs[5:] == script.paragraphs[5:]
    assert len(result.paragraphs[2].split()) <= 12
    assert len(" ".join(result.paragraphs).split()) == 90


def test_chapter_overlap_recognizes_rearranged_short_phrases():
    from app.studio_longform import chapter_overlap

    phrases = [
        "the light bends here",
        "glass splits the beam",
        "turn the crystal slowly",
        "compare the new angles",
        "try the other side",
        "look at the wall",
        "find the green light",
    ]
    assert chapter_overlap(phrases + list(reversed(phrases)), 7, 14)
    assert not chapter_overlap(phrases + phrases[:1], 7, 8)


def test_runaway_draft_keeps_a_continuous_passage_outside_quotations():
    from app.studio_longform import bounded_draft

    original = 'Try this now. Read "First turn. Then stop."'
    assert bounded_draft(original + " Extra production notes." * 15, 8) == original
    assert bounded_draft(original, 8) == original
    incomplete = 'Read "First turn. Then stop. ' + "still a quotation. " * 15
    assert bounded_draft(incomplete, 8) == incomplete


def test_early_signoff_in_a_draft_is_repaired_before_validation():
    from app.studio_longform import repair_repetitions

    slots = ["graphics"] * 3
    draft = validate_script(
        json.dumps(
            dict(
                title="Optics",
                opening="Watch closely",
                closing="See you next time!",
                paragraphs=["Here comes the light.", "See you next time.", "Where does it go?"],
            )
        ),
        slots,
        18,
        strict=False,
        draft=True,
    )

    async def request(direction, data, read):
        assert data["rewrite_words"] == {"2": 4}
        assert data["reserved_closing"] == draft.closing
        with pytest.raises(ValueError, match="ending already appears"):
            read('{"2":"See you next time."}', 0)
        return read('{"2":"The ray turns here."}', 1)

    result = asyncio.run(repair_repetitions(draft, slots, 18, request, "One ray"))
    assert result.paragraphs[1] == "The ray turns here."
    assert result.closing == draft.closing


def test_repeat_repair_can_retry_as_prose_without_exposing_other_paragraphs():
    from app.studio_longform import CorrectionsExhausted, repair_repetitions

    phrase = "Notice the first ray as it travels through the glass and into the air."
    script = Script(
        title="Light",
        opening="Watch closely",
        closing="Now try",
        paragraphs=[phrase, "What happened?", phrase, "Try another prism."],
    )

    async def request(direction, data, read):
        if "paragraphs" in data:
            raise CorrectionsExhausted("Incorrect numbering")
        assert "continuity" not in data and data["excerpt"] == phrase
        assert data["preceding"] == "What happened?"
        return read(
            json.dumps(
                {"narration": "Compare the two directions of travel on either side of the glass boundary."}
            ),
            0,
        )

    result = asyncio.run(repair_repetitions(script, ["graphics"] * 4, 37, request, "Sunlight"))
    assert result.paragraphs[:2] == script.paragraphs[:2]
    assert result.paragraphs[2].startswith("Compare")
    assert result.paragraphs[3:] == script.paragraphs[3:]


def test_runaway_cadence_is_checked_on_the_retained_chapter_only():
    from app.studio_longform import chapter_candidate

    source = "The ray bends slightly when it enters the water."
    runaway = "Go. Run. Start. Stop. Begin. Finish. Repeat."
    assert chapter_candidate(source + " " + runaway, 9) == source
    with pytest.raises(ValueError, match="connected natural prose"):
        chapter_candidate(runaway, 9)


def test_presenter_opening_is_not_spoken_again_on_the_first_card():
    opening = "What happens when the light reaches the surface?"
    source = dict(
        title="Optics",
        opening=opening,
        paragraphs=[opening + " Follow this ray.", "The surface is smooth.", "The beam changes direction."],
        closing="Try it.",
    )
    script = validate_script(json.dumps(source), ["graphics"] * 3, 21, strict=True)
    assert script.opening == opening
    assert script.paragraphs == ["Follow this ray.", *source["paragraphs"][1:]]


def test_distant_repetitions_do_not_block_each_others_repairs():
    from app.studio_longform import CorrectionsExhausted, repair_repetitions

    first = "Follow the narrow ray of light through the glass and into the air."
    second = "The shape of the shadow depends on the distance from the light source."
    script = Script(
        title="Light",
        opening="Watch closely",
        closing="Now try",
        paragraphs=[first, second, first, "Turn the lens.", second],
    )
    edits = [
        "What happens at the boundary between two materials with different optical properties?",
        "Compare your drawing with the outline you can see on the wall.",
    ]

    async def request(direction, data, read):
        if "paragraphs" in data:
            raise CorrectionsExhausted("Incorrect numbering")
        return read(json.dumps({"narration": edits.pop(0)}), 0)

    result = asyncio.run(repair_repetitions(script, ["graphics"] * 5, 59, request, "Sunlight"))
    assert not edits
    assert result.paragraphs[:2] == [first, second]
    assert result.paragraphs[2].startswith("What happens") and result.paragraphs[4].startswith("Compare")
    assert result.paragraphs[3] == "Turn the lens."
