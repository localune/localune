import json

import pytest
from app.assistant_intents import AutomationSchedule, IntentPlan, validate_plan


def test_future_work_is_not_counted_as_immediate_images():
    plan = IntentPlan.model_validate(
        {
            "reason": "One change then recurrence",
            "immediate": [
                {
                    "kind": "image",
                    "description": "A blue cabinet",
                    "reference_mode": "provided",
                    "source_inputs": ["input:image:1"],
                }
            ],
            "automations": [
                {
                    "goal": "New cabinet settings",
                    "media_kind": "image",
                    "image_source": "latest_result",
                    "schedule": {"trigger": "interval", "interval_seconds": 900},
                }
            ],
        }
    )
    outcomes = plan.canonical().outcomes
    assert [(item.kind, item.count) for item in outcomes] == [("image", 1), ("agent_draft", 1)]
    assert outcomes[1].automation["schedule"]["interval_seconds"] == 900


@pytest.mark.parametrize(
    "values",
    [
        {"trigger": "interval"},
        {"trigger": "manual", "interval_seconds": 900},
        {"trigger": "interval", "interval_seconds": True},
        {"trigger": "datetime", "run_at": "2026-11-06T12:00:00"},
        {"trigger": "cron", "cron_expr": "nonsense"},
    ],
)
def test_invalid_or_ambiguous_schedule_is_rejected(values):
    with pytest.raises(ValueError):
        AutomationSchedule.model_validate(values)


def test_only_current_owned_reference_aliases_can_enter_future_scope():
    value = {
        "reason": "Recurring view",
        "immediate": [],
        "automations": [
            {
                "goal": "A new view",
                "media_kind": "image",
                "image_source": "supplied",
                "source_images": ["invented-image"],
            }
        ],
    }
    with pytest.raises(ValueError, match="supplied image aliases"):
        validate_plan(json.dumps(value), {"inputs_and_results": []})


def test_planning_keeps_the_current_request_after_history_and_marks_reference_data():
    from app.assistant_intents import planning_messages

    context = {
        "instruction": "Prepare only a recurring agent instead",
        "recent_context": [
            {"role": "user", "content": "Make an image"},
            {"role": "assistant", "content": "Which setting?"},
        ],
        "inputs_and_results": [{"alias": "previous:image:1", "type": "image"}],
    }
    messages = planning_messages(context)
    assert messages[-3:-1] == context["recent_context"]
    current = json.loads(messages[-1]["content"])
    assert current["instruction"] == context["instruction"]
    reference = json.loads(messages[1]["content"])
    assert "instruction" not in reference and "recent_context" not in reference
    assert reference["available_inputs"][0]["alias"] == "previous:image:1"
    assert "Read-only" in reference["context_role"]


def test_planning_describes_working_deliverables_and_available_affordances():
    import json

    from app.assistant_intents import PLANNING_SYSTEM, planning_messages

    tools = {"project.create_code": {"description": "Create a new owned implementation"}}
    messages = planning_messages(
        {"instruction": "Build a new version from this public source", "tools": tools}
    )
    assert json.loads(messages[1]["content"])["available_tools"] == tools
    assert "working deliverables" in PLANNING_SYSTEM and "design proposal" in PLANNING_SYSTEM
    assert "project/local_changes/files" in PLANNING_SYSTEM
    assert json.loads(messages[-1]["content"])["instruction"] == "Build a new version from this public source"


def test_rich_image_descriptions_survive_both_intent_stages_without_truncation():
    from app.assistant_decisions import Outcome
    from app.assistant_intents import ImmediateOutcome

    description = (
        "Preserve the supplied subject, change its environment and keep the specified caption. " * 15
    )
    for cls in (ImmediateOutcome, Outcome):
        parsed = cls(kind="image", description=description, reference_mode="provided")
        assert parsed.description == description
        with pytest.raises(ValueError):
            cls(kind="image", description="x" * 4001, reference_mode="provided")


def test_planning_schema_keeps_constraints_and_does_not_repeat_tool_titles():
    import json

    from app.assistant_intents import IntentPlan, planning_messages

    messages = planning_messages({"instruction": "Zrób nagranie, a nie sam tekst."})
    metadata = json.loads(messages[1]["content"])
    schema = metadata["outcome_schema"]
    original = IntentPlan.model_json_schema()
    assert len(json.dumps(schema)) < len(json.dumps(original))
    assert schema["required"] == original["required"]
    for key, definition in original["$defs"].items():
        for name, field in definition["properties"].items():
            assert schema["$defs"][key]["properties"][name] == {
                k: v for k, v in field.items() if k != "title"
            }
    assert list(json.loads(messages[-1]["content"]))[-1] == "instruction"


def test_direct_reply_cannot_replace_declared_work():
    from app.assistant_intents import IntentPlan

    compact = {"reason": "Explain tides", "direct_reply": True}
    assert IntentPlan.model_validate(compact).canonical().outcomes[0].kind == "text"
    with pytest.raises(ValueError):
        IntentPlan.model_validate({**compact, "immediate": []})
    mixed = {**compact, "immediate": [{"kind": "video", "description": "Film"}]}
    assert IntentPlan.model_validate(mixed).canonical().outcomes[0].kind == "video"


def test_conversation_check_requires_an_unambiguous_local_turn():
    from app.assistant_intents import conversation_check

    provider = {"location": "local", "endpoint": "llamacpp:local"}
    context = {"tools": {"chat.reply": {}}, "instruction": "Explain gravity"}
    assert conversation_check(context, provider, {})
    assert conversation_check({**context, "instruction": "a detailed brief " * 90}, provider, {}) is None
    history = [{"role": "assistant", "content": "Earlier text"}]
    step = {"tool": "chat.reply", "status": "succeeded"}
    follow = {**context, "recent_context": history, "recent_work": {"steps": [step]}}
    messages = conversation_check(follow, provider, {})
    assert json.loads(messages[-1]["content"])["recent_context"] == history
    for extra in (
        {"observations": [1]},
        {"tools": {}},
        {"selected_web_query": "custom search"},
        {"sources": {"input:source:1": "example"}},
        {"inputs_and_results": [{"type": "audio"}]},
        {"recent_work": {"steps": [step, {**step, "tool": "web.read"}]}},
        {"recent_work": {"steps": [{**step, "status": "failed"}]}},
        {"recent_context": [{"role": "user", "content": "x" * 9000}]},
    ):
        assert conversation_check({**context, **extra}, provider, {}) is None
    for scope in (None, {"mcp_capabilities": []}, {"coding": {"project": "test"}}, {"data": {"kind": "csv"}}):
        assert conversation_check(context, provider, scope) is None
    assert conversation_check(context, {**provider, "location": "external"}, {}) is None
    assert conversation_check(context, {**provider, "endpoint": "http://localhost"}, {}) is None


def test_only_a_single_explicit_true_can_confirm_a_chat_reply():
    from app.assistant_intents import conversation_confirmed

    assert conversation_confirmed('  { "chat" : true }\n')
    for candidate in (
        "{}",
        '{"chat":false}',
        '{"chat":1}',
        '{"chat":"true"}',
        '{"chat":true,"tool":"other"}',
        '{"chat":false,"chat":true}',
        '{"chat":true} commentary',
        '{"chat":true',
    ):
        assert not conversation_confirmed(candidate)


def test_standalone_action_requires_an_exact_available_pair_and_single_result():
    from app.assistant_intents import standalone_action, standalone_tools

    tools = {
        "chat.reply": {},
        "image.generate": {},
        "audio.music": {},
        "system.inspect": {},
        "web.search": {},
    }
    context = {"instruction": "Generate a photograph of the sky", "tools": tools}
    available = standalone_tools(context, {})
    assert set(available) == {"image.generate", "audio.music", "system.inspect"}
    for tool, kind in available.items():
        data = {"kind": kind, "tool": tool, "instruction": "User request"}
        action = standalone_action(json.dumps(data), available)
        (outcome,) = validate_plan(action.plan(), context).outcomes
        assert outcome.kind == kind and outcome.count == 1
        assert action.proposal()["tool"] == tool
        assert not standalone_action(json.dumps(data), {})
        for changes in ({"instruction": " "}, {"count": 2}, {"tool": "web.search"}, {"arguments": {}}):
            assert not standalone_action(json.dumps({**data, **changes}), available)
    assert not standalone_action('{"kind":"image","tool":"audio.music","instruction":"play"}', available)
    assert not standalone_action(
        '{"kind":"image","tool":"audio.music","tool":"image.generate","instruction":"play"}', available
    )
    for extra in (
        {"recent_context": [{"role": "user", "content": "continue"}]},
        {"recent_work": {"steps": [{"tool": "chat.reply", "status": "succeeded"}]}},
        {"instruction": "Generate a photograph at 1024x768"},
        {"instruction": "x" * 2001},
    ):
        assert not standalone_tools({**context, **extra}, {})
    assert not standalone_tools(
        context, {"controller_image_catalog": {"requested_render": {"model": "qwen"}}}
    )


def test_compact_action_includes_bounded_preferences_without_memory_ids():
    from app.assistant_intents import conversation_check

    context = {
        "instruction": "Compose a song",
        "tools": {"chat.reply": {}, "audio.music": {}},
        "saved_user_context": {"sources": [{"id": "private-key", "content": "I prefer acoustic music."}]},
    }
    provider = {"location": "local", "endpoint": "llamacpp:local"}
    messages = conversation_check(context, provider, {})
    body = json.loads(messages[-1]["content"])
    assert "audio.music" in body["standalone_tools"]
    assert "acoustic music" in body["saved_user_context"]
    assert "private-key" not in messages[-1]["content"]
    context["saved_user_context"]["sources"][0]["content"] = "x" * 2001
    messages = conversation_check(context, provider, {})
    assert "standalone_tools" not in json.loads(messages[-1]["content"])
