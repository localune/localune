from types import SimpleNamespace

import pytest
from app.assistant_controller_tools import TOOLS, available_tools
from app.creation_workflows import DEDICATED_TOOLS, PODCAST, REFERENCE, SHORT, WORKFLOWS, snapshot_adaptations
from app.executors import EXECUTORS
from test_account_private_api import accounts as accounts
from test_account_private_api import browser
from test_account_private_api import private_app as private_app


def test_discovery_only_publishes_entry_points_to_authenticated_users(private_app, accounts):
    path = "/api/creation/workflows"
    assert browser(private_app).get(path).status_code == 401
    expected = [
        {"id": "documentary-series", "entry": "studio"},
        {"id": "reference-spot", "entry": "chat"},
        {"id": "podcast-retelling", "entry": "chat"},
        {"id": "avatar-retelling", "entry": "chat"},
    ]
    for member in accounts:
        assert member.get(path).json() == expected
    assert {w.executor for w in WORKFLOWS} <= EXECUTORS.keys()
    assert {*DEDICATED_TOOLS, REFERENCE.tool} <= TOOLS.keys()


@pytest.mark.parametrize(
    "web,video,audio,portrait,source,eligible",
    [
        (False, False, False, False, False, ()),
        (True, False, False, False, False, (REFERENCE,)),
        (False, False, True, True, True, (PODCAST,)),
        (False, True, True, False, False, (REFERENCE, PODCAST)),
        (True, False, True, True, False, (REFERENCE, PODCAST, SHORT)),
    ],
)
def test_adaptation_snapshot(web, video, audio, portrait, source, eligible):
    body = SimpleNamespace(
        web_search=SimpleNamespace(enabled=web),
        source_video_id=video,
        audio_artifact_id=audio,
        source_podcast_id=source,
    )
    counts = {"image": int(portrait), "audio": int(audio)}
    assert snapshot_adaptations(body, counts, local=False) == {}
    params = snapshot_adaptations(body, counts, local=True)
    assert params == {item.flag: item.value for item in eligible}
    params.update(controller_provider={"location": "local"}, controller_studio_policy="studio-v1")
    tools = available_tools(params)
    assert "studio.produce" in tools
    for item in (PODCAST, SHORT):
        assert (item.tool in tools) == (item in eligible)
        assert item.tool not in available_tools(dict(params, controller_provider={"location": "external"}))
        assert not item.accepts(dict(params, mcp_capabilities=[]))
