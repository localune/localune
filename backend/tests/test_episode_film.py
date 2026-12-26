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
