"""Private, one-shot documentary workflow. No public network or models in these tests."""

import asyncio
import json
from datetime import date
from uuid import uuid4

import pytest
from app.api import app
from app.db import session_factory
from app.engine import tick
from app.episode_editor import Beat, EpisodeEditor, line_check
from app.episode_research import headlines, pageviews, safe_queries
from app.models import Artifact, Run
from app.runs import transition
from app.state import RunStatus
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_account_private_api import accounts as accounts
from test_account_private_api import private_app as private_app
from test_studio_audio_production import generators as generators
from test_studio_production import movie as movie
from test_studio_production import ready as ready

URL = "/api/studio/episodes"


def body():
    return dict(client_request_id=str(uuid4()), channel="Desk", minutes=4, shorts=1, model="fake-local")


def test_time_window_and_untrusted_inputs():
    rss = "<item><title><![CDATA[A & B]]></title><pubDate>Tue, 22 Dec 2026 10:00:00 GMT</pubDate></item>"
    assert list(headlines(rss, date(2026, 12, 22)))[0]["title"] == "A & B"
    assert not list(headlines(rss, date(2027, 1, 1)))
    assert list(pageviews('{"articles":[{"article":"A_B","views":40},{"article":')) == [("A B", 40)]
    assert safe_queries(["https://example.com", "bad\nquery", "train invention", "train invention"]) == [
        "train invention"
    ]


def test_repetition_and_missing_evidence_block_recording():
    pages = [dict(id=i, publisher=str(i), text="sample page") for i in [1, 2]]
    beats = [
        Beat(line=f"Take number {i} and turn it around.", shot="a balanced scale", sources=[1, 2])
        for i in range(4)
    ]
    line_check(beats, pages, "", 28)
    with pytest.raises(ValueError, match="original wording"):
        line_check(beats, pages, " ".join(b.line for b in beats), 28)
    beats[0].sources = [99]
    with pytest.raises(ValueError, match="numbered source"):
        line_check(beats, pages, "", 28)


def test_failed_research_cannot_request_footage(monkeypatch):
    async def trends():
        return [{"id": 1, "title": "Tree"}]

    async def evidence(queries):
        return [{"publisher": "only.example", "text": "same text"}] * 4

    async def ask(*args):
        return {"leads": [{"headline": "Tree"}], "queries": ["a tree"]}

    async def save(*args, **kwargs):
        pass

    from app.episode_editor import Episode

    monkeypatch.setattr("app.episode_research.trends", trends)
    monkeypatch.setattr("app.episode_research.evidence", evidence)
    with pytest.raises(ValueError, match="three-publisher"):
        asyncio.run(EpisodeEditor().write_episode(ask, save, Episode(**body()), []))


def test_receipt_limits_and_stop():
    with TestClient(app) as api:
        config = body()
        for change in (
            {"minutes": 37},
            {"shorts": 4},
            {"publish": True},
            {"minutes": True},
            {"schedule": "now"},
        ):
            assert api.post(URL, json={**config, **change}).status_code == 422
        response = api.post(URL, json=config)
        assert response.status_code == 202, response.text
        row = response.json()
        assert api.get(URL).json() == [row]
        assert api.post(URL, json=config).json()["id"] == row["id"]
        assert api.post(URL, json={**config, "voice": "female"}).status_code == 409
        assert api.post(f"{URL}/{row['id']}/stop").is_success
        with session_factory()() as db:
            assert [r.status for r in db.scalars(select(Run).where(Run.task_id == row["task_id"]))] == [
                "canceled"
            ] * 2


class FakeWriter:
    def execute(self, session, run):
        transition(session, run, RunStatus.PREPARING, event_type="executor.preparing")
        transition(session, run, RunStatus.RUNNING, event_type="executor.started")
        beat = {
            "label": "",
            "shot": "Snow falls over a glass dome",
            "line": "Look at the dome.",
            "sources": [1, 2],
        }
        run.metadata_json = {
            "parts": [dict(title="Dome", vertical=short, beats=[beat]) for short in (False, False, True)],
            "signals": [{"id": 1}],
            "lead": {"signal": 1},
            "pages": [],
            "pitch": {"title": "The dome"},
        }
        transition(session, run, RunStatus.SUCCEEDED, event_type="run.completed")
        return "done"


def test_whole_episode_serializes_productions_and_organizes_only_its_work(movie, monkeypatch):
    monkeypatch.setattr("app.transcription.capabilities", lambda: {"available": False})

    def fake_join(sources, stream, check):
        lengths = [length for _, length in sources]
        assert len(lengths) == 2
        stream.write(b"simulated")
        return {"frames": sum(lengths)}

    monkeypatch.setattr("app.episode_join.concatenate", fake_join)
    with TestClient(app) as api:
        row = api.post(URL, json=body()).json()
        for _ in range(120):
            with session_factory()() as db:
                if not tick(db, "episode-test", executors={**movie, "episode_editor": FakeWriter()}):
                    break
        done = api.get(URL).json()[0]
        with session_factory()() as db:
            assert done["status"] == "succeeded", [
                (r.executor_type, r.status, r.error_message)
                for r in db.scalars(select(Run).where(Run.status != "succeeded"))
            ]
            root = db.get(Run, row["id"])
            assert len(root.metadata_json["productions"]) == 3
            assert len(done["outputs"]) == 3
            assert all(db.get(Artifact, i).metadata_json["library_role"] == "final" for i in done["outputs"])
            assert (
                len(
                    set(
                        db.get(Run, k).parameters["request"]["voice"]["reference_artifact_id"]
                        for k in root.metadata_json["productions"]
                    )
                )
                == 1
            )
            assert json.loads(json.dumps(done))["done"] == 3
        base = f"{URL}/{row['id']}/subtitles/"
        assert api.get(base + "0").text.count("Look at the dome.") == 2
        assert api.get(base + "1").text.count("Look at the dome.") == 1
        assert api.get(base + "2").status_code == 404


def test_match_measured_signal_by_headline_even_if_model_hallucinates_an_index():
    from app.episode_research import resolve_signal

    signals = [{"id": 1, "title": "Other story"}, {"id": 17, "title": "A missing clock!"}]
    assert resolve_signal(signals, {"signal": 1, "headline": "A missing clock"}) == signals[1]
    assert resolve_signal(signals, {"signal": 1, "headline": "An invented story"}) is None


def test_scheduling_after_review_is_opt_in_and_does_not_backfill_or_overlap(monkeypatch):
    from datetime import UTC, datetime, timedelta

    from app.episode_schedule import schedule_episodes

    now = datetime(2026, 12, 22, 18, tzinfo=UTC)
    monkeypatch.setattr("app.episode_schedule.utcnow", lambda: now)
    with TestClient(app) as api:
        pilot = api.post(URL, json=body()).json()
        path = f"{URL}/{pilot['id']}/schedule"
        config = {"every_days": 2, "timezone": "Europe/Warsaw", "hour": 21}
        assert api.put(path, json=config).status_code == 409
        with session_factory()() as db:
            root = db.get(Run, pilot["id"])
            root.status = "succeeded"
            root.metadata_json = {**root.metadata_json, "outputs": ["synthetic"]}
            db.get(Run, root.metadata_json["editor"]).status = "succeeded"
            db.commit()
            schedule_episodes(db)
            assert root.task.metadata_json.get("episode_schedule") is None
        assert api.put(path, json=config).json()["next"] == "2026-12-22T20:00:00+00:00"

        def advance_clock(delta):
            nonlocal now
            now += delta
            with session_factory()() as db:
                schedule_episodes(db)
                db.commit()
                return list(db.scalars(select(Run).where(Run.executor_type == "studio_episode")))

        assert len(advance_clock(timedelta(hours=3))) == 1
        assert len(advance_clock(timedelta(hours=47))) == 2
        assert len(advance_clock(timedelta(days=2))) == 2
        assert api.put(path, json={"every_days": 0}).json() == {}
        assert len(advance_clock(timedelta(days=2))) == 2


def test_episode_scope(accounts):
    _, alice, bob = accounts
    row = alice.post(URL, json=body()).json()
    assert row["id"]
    assert bob.get(URL).json() == []
    assert bob.post(f"{URL}/{row['id']}/stop").status_code == 404
    assert bob.put(f"{URL}/{row['id']}/schedule", json={"every_days": 1}).status_code == 404


def test_spoken_paragraphs_preserve_the_ending_and_sources_across_cuts():
    from app.episode_script import direct, segment, write_script

    draft = [{"text": f"Look closely at number {i}.", "sources": [1]} for i in range(5)]
    extra = "The counterweight on the left raises the right hand side."

    async def more(prompt, packet, limit):
        if "locked" in packet:
            return {
                "shots": [
                    {
                        "index": r["index"],
                        "picture": f"Overhead scale number {r['index']}",
                        "line": "tampered",
                    }
                    for r in packet["locked"]
                ]
            }
        if "draft" in packet:
            return {"paragraphs": [{"after": 0, "text": extra, "sources": [2]}]}
        return {"paragraphs": draft}

    data = {
        "pages": [{"id": i, "text": "The counterweight raises the right side."} for i in (1, 2)],
        "format": "vertical short",
        "focus": "balance",
    }
    title, paragraphs = asyncio.run(write_script(more, data, 35))
    assert title == "balance"
    lines = segment(paragraphs, True)
    result = asyncio.run(direct(more, [Beat(**r, shot="Pending direction") for r in lines], data))
    assert " ".join(r["line"] for r in result) == " ".join(
        [draft[0]["text"], extra, *[r["text"] for r in draft[1:]]]
    )
    assert 2 in next(r["sources"] for r in result if "counterweight" in r["line"])
    assert all(r["shot"].startswith("Overhead") for r in result)


def test_retrieved_support_is_traceable_to_an_actual_page_range():
    from app.episode_research import anchors, english_prose

    text = "The device was stationed by the lake. It was dismantled by technicians at the end of the field season."
    assert english_prose(text)
    assert not english_prose("Menu English. " + "La maison est ici. " * 20)
    hits = anchors("The device was dismantled by technicians.", [{"id": 7, "text": text}])
    assert hits[0]["page"] == 7
    assert "dismantled" in hits[0]["excerpt"]
    assert all(text[h["start"] : h["end"]].strip() == h["excerpt"] for h in hits)
    assert not anchors("A distant galaxy", [{"id": 8, "text": text}])


def test_repair_only_the_matching_spoken_span_even_across_a_cut():
    from app.episode_editor import edit_lines, repeated_lines

    beats = [
        Beat(line=text, shot="Overhead camera", sources=[1, 2])
        for text in (
            "Consider that experiment.",
            "We took the parcel to the distant",
            "outpost just before the sun came up.",
            "The seal was intact.",
        )
    ]
    pages = [
        {"id": 1, "publisher": "x", "text": beats[1].line + " " + beats[2].line},
        {"id": 2, "publisher": "y", "text": "other"},
    ]

    async def edit(prompt, data, limit):
        assert [x["index"] for x in data["lines"]] == [1, 2]
        return {
            "changes": [
                {"index": 1, "line": "Before sunrise, our team made the trip."},
                {"index": 2, "line": "The parcel arrived at a remote post."},
            ]
        }

    assert repeated_lines(beats, pages, "") == {1, 2}
    revised = asyncio.run(edit_lines(edit, beats, pages, "", 20))
    assert not repeated_lines(revised, pages, "")
    line_check(revised, pages, "", 20)


def test_focus_separates_early_evidence_from_the_payoff_without_changing_originals():
    from app.episode_research import focused_pages

    intro = "At dawn a faraway factory began assembling crates and shipping them by rail."
    payoff = "A label hidden inside the parcel identified the missing painting in 1951."
    pages = [{"id": i, "text": intro + " " + payoff} for i in [3, 7]]
    outline = ["The factory shipping crates by rail", "The missing painting and hidden label"]
    first = focused_pages(pages, outline, 0)
    assert [r["text"] for r in first] == [intro, intro]
    assert [r["id"] for r in first] == [3, 7]
    assert all(r["text"] == payoff for r in focused_pages(pages, outline, 1))
    assert pages[0]["text"] == intro + " " + payoff


def test_deeper_research_uses_only_public_terms_and_distinct_new_sources(monkeypatch):
    from app.episode_research import chapter_sources

    page = {
        "id": 7,
        "publisher": "museum.example",
        "text": "Pendulum clockmaker devised the first pocket watch",
        "url": "https://museum.example/",
    }

    async def proposal(*args):
        return {
            "queries": ["PrivateSecret Pendulum clockmaker first pocket watch", "PrivateSecret other text"]
        }

    async def results(queries):
        assert queries == ["Pendulum clockmaker first pocket watch"]
        new = {
            **page,
            "url": "https://second.example/",
            "text": "Who invented the first pendulum? The clockmaker was famous.",
            "publisher": "second.example",
        }
        return [
            page,
            new,
            new,
            {
                **new,
                "url": "https://third.example/",
                "text": "An irrelevant headline",
                "publisher": "third.example",
            },
        ]

    monkeypatch.setattr("app.episode_research.evidence", results)
    extra = asyncio.run(chapter_sources(proposal, "PrivateSecret", [page], [page]))
    assert [p["id"] for p in extra] == [8] and extra[0]["publisher"] == "second.example"


def test_outline_retries_incomplete_reviews_without_mutating_pitch():
    from app.episode_editor import review_outline

    original = {"chapters": ["a", "b"], "shorts": ["c"], "title": "lead", "description": "draft"}
    replies = [{"chapters": [{}, "two"]}, {"shorts": []}, {"chapters": ["one", "two"], "title": "reviewed"}]

    async def review(prompt, packet, limit):
        assert packet["chapter_count"] == 2 and packet["short_count"] == 1
        assert packet["pitch"]["title"] == "lead"
        return {**original, **replies.pop(0)}

    result = asyncio.run(review_outline(review, original, []))
    assert result["title"] == "reviewed" and original["chapters"] == ["a", "b"]


def test_context_edit_retries_unknown_page_and_preserves_episode_boundaries():
    from app.episode_script import radio_edit

    words = "The lid opened at noon. Where was the missing key?"
    replies = [99, 1]

    async def editor(prompt, data, limit):
        assert data["previous"] == "Arrive early."
        assert data["current"] == 2 and data["reserved_for_later"] == ["return"]
        return {"paragraphs": [{"text": words, "sources": [replies.pop(0)]}]}

    result = asyncio.run(
        radio_edit(
            editor,
            [],
            {"focus": "question", "pages": [{"id": 1}], "target_spoken_words": 10},
            ["intro", "question", "return"],
            1,
            "Arrive early.",
        )
    )
    assert result[0]["text"] == words and result[0]["sources"] == [1]


def test_sound_refresh_reuses_the_original_picture_and_cancel_is_atomic(movie, monkeypatch):
    import av
    from app.config import get_settings
    from app.episode_audio import enqueue
    from app.paths import artifact_relative
    from app.runs import request_cancel
    from app.voice_level_dsp import digest
    from test_episode_join import chapter

    if "libx264" not in av.codecs_available:
        pytest.skip("Synthetic h264 fixture encoder not installed")
    monkeypatch.setattr("app.transcription.capabilities", lambda: {"available": False})
    original = movie["motion_render"]

    class Codec:
        def execute(self, session, run):
            result = original.execute(session, run)
            item = session.scalar(select(Artifact).where(Artifact.run_id == run.id))
            path = get_settings().data_dir / item.relative_path
            path.write_bytes(chapter(item.metadata_json["frames"]).getvalue())
            item.sha256 = digest(path)
            item.size_bytes = path.stat().st_size
            session.commit()
            return result

    with TestClient(app) as api:
        row = api.post(URL, json=body()).json()
        for _ in range(120):
            with session_factory()() as db:
                if not tick(
                    db,
                    "series",
                    executors={**movie, "episode_editor": FakeWriter(), "motion_render": Codec()},
                ):
                    break
        with session_factory()() as db:
            episode = db.get(Run, row["id"])
            assert episode.status == "succeeded"
            first = episode.metadata_json["outputs"]
            for r in db.scalars(select(Run).where(Run.executor_type == "synthetic_speech")):
                item = db.scalar(select(Artifact).where(Artifact.run_id == r.id))
                r.executor_type = "chatterbox"
                base = get_settings().data_dir
                raw = base / artifact_relative(r.id, ".wav")
                raw.parent.mkdir(exist_ok=True, parents=True)
                raw.write_bytes((base / item.relative_path).read_bytes())
                item.metadata_json = {
                    **item.metadata_json,
                    "audio_leveling": {"profile": "speech-volume-v1", "source_sha256": digest(raw)},
                }
            db.commit()
            run = enqueue(db, episode)
            db.commit()
            assert enqueue(db, episode).id == run.id
            request_cancel(db, run)
            db.commit()
            assert db.get(Run, row["id"]).metadata_json["outputs"] == first
            second = enqueue(db, episode)
            db.commit()
            assert second.id != run.id
            tick(db, "series")
        with session_factory()() as db:
            done = db.get(Run, second.id)
            assert done.status == "succeeded", done.error_message
            result = db.get(Run, row["id"]).metadata_json
            assert result["original_cuts"] == first[:-1]
            assert result["outputs"][-1] == first[-1]
            for i, identity in enumerate(result["outputs"][:-1]):
                item = db.get(Artifact, identity)
                assert item.parent_artifact_ids == [first[i]]
                assert db.get(Artifact, first[i]).metadata_json["library_role"] == "working"
                assert item.metadata_json["library_role"] == "final"
                assert item.metadata_json["sound_revision"]["video_timestamps_preserved"]


def test_final_read_keeps_research_events_separate_and_rechecks_edits():
    from app.episode_evidence import verify_script

    pages = [
        {"id": 8, "title": "Field test", "text": "The river team tested glass from an earlier expedition."},
        {"id": 9, "title": "New expedition", "text": "The later team recovered tiny fragments of metal."},
    ]
    beats = [
        Beat(line="The later team tested glass.", shot="Close view.", sources=[8]),
        Beat(line="They recovered tiny fragments.", shot="Wide view.", sources=[9]),
    ]
    calls = []

    async def review(prompt, packet, limit):
        calls.append(packet)
        if len(calls) == 1:
            assert {s["page"] for s in packet["sources"]} == {8, 9}
            return {
                "checks": [
                    {
                        "index": 0,
                        "support": [],
                        "reason": "Different expedition",
                        "replacement": "The later team found metal.",
                    },
                    {"index": 1, "support": [1]},
                ]
            }
        assert len(packet["lines"]) == 1
        line = packet["lines"][0]
        assert line["voice"] == "The later team found metal."
        index = next(x["id"] for x in line["excerpts"] if x["page"] == 9)
        return {"checks": [{"index": 0, "support": [index], "excerpt": "invented"}]}

    corrected, excerpts = asyncio.run(verify_script(review, beats, pages, [9], "New expedition"))
    assert len(calls) == 2
    assert corrected[0].sources == [9] and beats[0].sources == [8]
    assert excerpts[0][0]["excerpt"] == pages[1]["text"]


@pytest.mark.parametrize("support", [None, [], [True], [0], [99], ["1"]])
def test_final_read_rejects_missing_or_invented_support(support):
    from app.episode_evidence import verify_script

    async def review(*args):
        return {"checks": [{"index": 0, "support": support}]}

    pages = [{"id": 1, "title": "A device", "text": "The team built a new device in the lab."}]
    beats = [Beat(line="A device was built.", shot="Overhead view", sources=[1])]
    with pytest.raises(ValueError, match="source review|Unsupported"):
        asyncio.run(verify_script(review, beats, pages, [1], "Device"))


@pytest.mark.parametrize("upgrade,stock", [(True, False), (False, False), (False, True)])
def test_directed_cuts_and_legacy_revision_publish_only_after_all_captions(
    movie, monkeypatch, upgrade, stock
):
    import numpy as np
    from app.episode_archive import gather_stock
    from app.episode_catalog import Budget, Candidate
    from app.episode_cover import Cover
    from app.episode_picture import enqueue
    from app.episode_review import Match, Screen
    from app.runs import request_cancel
    from PIL import Image
    from test_episode_archive import photo

    if stock:

        async def lookup(budget, k, q):
            return [Candidate("Example", "dome", "", "original", "", "CC0", False, ("one",))]

        async def get(self, url):
            return photo()

        def bind(db, job):
            job.parameters = {**job.parameters, "location": "local"}
            return job

        monkeypatch.setattr("app.episode_archive.lookup", lookup)
        monkeypatch.setattr(Budget, "get", get)
        monkeypatch.setattr("app.studio_reference.bind_vision", bind)
        monkeypatch.setattr("app.vision.vision_candidates", lambda db: ([1], []))
        monkeypatch.setattr(
            "app.episode_review.opinion",
            lambda *a: (
                Screen(observation="Glass dome", classification="clean", framing="center")
                if a[-1] is Screen
                else Match(observation="dome visible", classification="direct", framing="center")
            ),
        )

    class Writer(FakeWriter):
        def execute(self, session, run):
            result = super().execute(session, run)
            if not upgrade:
                run.metadata_json = {
                    **run.metadata_json,
                    "parts": [{**p, "visual_edit": 1} for p in run.metadata_json["parts"]],
                }
            if stock:
                run.metadata_json = {
                    **run.metadata_json,
                    "pages": [
                        dict(
                            text="The dome", id=1, url="https://example.test", title="Dome", publisher="Test"
                        )
                    ],
                }
                session.commit()

                async def ask(prompt, packet, limit):
                    return dict(subjects=["dome"], edits=[dict(scene=0, phrase="dome", choices=[0])])

                async def save(stage, **values):
                    run.metadata_json = {**run.metadata_json, **values}
                    session.commit()

                async def database(fn):
                    value = fn()
                    session.commit()
                    return value

                asyncio.run(gather_stock(session, run, database, ask, save))
            return result

    def select_frame(stream, frames, check):
        check()
        assert stream.read() and frames > 0
        return Image.new("RGB", (640, 360), "navy"), True, 0

    monkeypatch.setattr("app.episode_cover.pick", select_frame)
    seen = []

    def join(sources, stream, check):
        lengths = [length for _, length in sources]
        assert len(lengths) == 2
        stream.write(b"simulated")
        return {"frames": sum(lengths)}

    def picture(source, output, cues, check, *, short, **_):
        assert source.read()
        check()
        assert len(cues) == (1 if short else 2)
        assert all(bool(c.groups) == short for c in cues)
        if stock and not short:
            assert len(_["inserts"]) == 1 and _["inserts"][0]["inspection"]["suitable"]
        seen.append(short)
        output.write_bytes(b"final")
        return {
            "frames": sum(c.frames for c in cues),
            "caption_groups": sum(len(c.groups) for c in cues),
            "visual_edit": 1,
            "burned_captions": short,
        }

    monkeypatch.setattr("app.transcription.capabilities", lambda: {"available": False})
    monkeypatch.setattr("app.episode_join.concatenate", join)
    monkeypatch.setattr("app.episode_picture.concatenate", join)
    monkeypatch.setattr("app.episode_picture.render", picture)
    monkeypatch.setattr("app.episode_cut.envelope", lambda *_: np.ones(800) * 2000)
    with TestClient(app) as api:
        row = api.post(URL, json=body()).json()
        for _ in range(120):
            with session_factory()() as db:
                if not tick(
                    db, "test-edits", executors={**movie, "episode_editor": Writer(), Cover.name: Cover()}
                ):
                    break
        with session_factory()() as db:
            episode = db.get(Run, row["id"])
            assert episode.status == "succeeded", episode.error_message
            if upgrade:
                original = episode.metadata_json["outputs"]
                first = enqueue(db, episode)
                db.commit()
                assert enqueue(db, episode).id == first.id
                request_cancel(db, first)
                db.commit()
                assert episode.metadata_json["outputs"] == original
                job = enqueue(db, episode)
                db.commit()
                assert job.id != first.id
                tick(db, "series")
        with session_factory()() as db:
            episode = db.get(Run, row["id"])
            if upgrade:
                done = db.get(Run, job.id)
                assert done.status == "succeeded", done.error_message
                assert enqueue(db, episode).id == done.id
                assert episode.metadata_json["before_picture"] == original
            else:
                with pytest.raises(ValueError, match="twice"):
                    enqueue(db, episode)
            if not upgrade:
                thumb = db.get(Run, episode.metadata_json["thumbnail_run"])
                assert thumb.status == "succeeded", thumb.error_message
                cover = db.get(Artifact, episode.metadata_json["thumbnail"])
                assert (
                    cover.owner_id == episode.owner_id
                    and cover.metadata_json["width"] == 3840
                    and cover.mime_type == "image/jpeg"
                )
                receipt = thumb.id, cover.id
            if stock:
                assert episode.metadata_json["archive_used"] == 1
                assert db.get(Run, episode.metadata_json["archive_review"]).status == "succeeded"
            assert seen == [False, True]
            files = [db.get(Artifact, i) for i in episode.metadata_json["outputs"]]
            assert [a.metadata_json["burned_captions"] for a in files[:-1]] == seen
            assert len(files) == 3 and all(a.metadata_json["library_role"] == "final" for a in files)

        if not upgrade:
            assert api.post(f"{URL}/{row['id']}/thumbnail").json() == {"id": receipt[0]}
            assert api.get(URL).json()[0]["thumbnail"] == receipt[1]


def test_editor_retries_cutoff_json_in_isolation_and_never_uses_partial_evidence():
    from app.episode_editor import editorial_json
    from app.local_provider import CompletionLimitReached
    from app.providers import ProviderError

    attempts = []

    async def truncated(messages, budget):
        attempts.append(budget)
        assert len(messages) == 2 and "discarded" not in repr(messages)
        if len(attempts) == 1:
            raise CompletionLimitReached("discarded")
        return '{"sources":[2,1]}' if budget < 6400 else '{"sources":['

    assert asyncio.run(editorial_json(truncated, "choose", {}, 500)) == {"sources": [2, 1]}
    assert attempts == [500, 1200]
    with pytest.raises(ValueError, match="complete JSON"):
        asyncio.run(editorial_json(truncated, "choose", {}, 6400))
    assert attempts[2:] == [6400] * 3

    async def unavailable(*_):
        raise ProviderError("model unavailable")

    with pytest.raises(ProviderError, match="model unavailable"):
        asyncio.run(editorial_json(unavailable, "choose", {}, 500))


def test_short_sources_can_use_secondary_reporting_without_renumbering():
    from app.episode_research import short_sources

    pages = [
        dict(id=i, publisher="desk", title="Story", text="Details of the railway bridge construction.")
        for i in range(8)
    ]
    pages.append(
        dict(
            id=23,
            publisher="archive",
            title="Investigation",
            text="Earlier evidence. " * 280 + "They reconstructed the railway bridge using steel arches.",
            url="excluded",
        )
    )
    sources = short_sources("How was the railway bridge reconstructed?", pages)
    assert len(sources) == 7
    assert {s["publisher"] for s in sources[:2]} == {"archive", "desk"}
    new = next(row for row in sources if row["id"] == 23)
    assert "steel arches" in new["text"] and "url" not in new and len(new["text"]) <= 2600
    assert len(pages[-1]["text"]) > 4000


def test_claim_audit_checks_replacement_and_keeps_full_decimal_evidence():
    from app.episode_evidence import check_claims
    from app.episode_research import anchors

    text = "The reservoir level fell by 3.75 meters over the summer. The lake was last surveyed in June."
    pages = [dict(id=1, title="Reservoir", text=text)]
    assert "3.75 meters" in anchors("The reservoir fell", pages)[0]["excerpt"]
    beats = [Beat(line="The reservoir fell without any rain.", shot="Long shot.", sources=[1])]
    replacement = "The reservoir fell by three and three-quarter meters."
    visits = []

    async def ask(prompt, packet, limit):
        row = packet["lines"][0]
        if "excerpts" in row:
            visits.append(row["voice"])
            return {"checks": [{"index": 0, "support": [1]}]}
        assert "3.75 meters" in row["evidence"][0]
        if row["claim"] == replacement:
            return {"checks": [dict(index=0, weakest="level", status="supported")]}
        return {"checks": [dict(index=0, weakest="no rain", status="narrow", replacement=replacement)]}

    revised, evidence = asyncio.run(check_claims(ask, beats, pages, [1], "Water"))
    assert visits == [beats[0].line, replacement]
    assert revised[0].line == replacement and evidence[0][0]["page"] == 1

    async def incomplete(prompt, packet, limit):
        if "claim" in packet["lines"][0]:
            return {"checks": []}
        return await ask(prompt, packet, limit)

    with pytest.raises(ValueError, match="independent claim"):
        asyncio.run(check_claims(incomplete, beats, pages, [1], "Water"))


def test_unresolved_claim_is_cut_as_a_whole_sentence_with_its_evidence():
    from app.episode_evidence import check_claims

    pages = [
        dict(
            id=1,
            title="Evidence",
            text="A fishing boat entered the harbor. The fishing boat came to rest at the cargo dock.",
        )
    ]
    beats = [
        Beat(line=s, shot="Overhead view", sources=[1])
        for s in [
            "The fishing boat entered the harbor.",
            "The boat was carrying",
            "some stolen cargo.",
            "The boat came to rest.",
        ]
    ]

    async def ask(prompt, packet, limit):
        if "excerpts" in packet["lines"][0]:
            return {"checks": [dict(index=r["index"], support=[1]) for r in packet["lines"]]}
        return {
            "checks": [
                dict(
                    index=r["index"],
                    weakest="cargo",
                    status="narrow" if r["index"] == 2 else "supported",
                    replacement="some stolen cargo.",
                )
                for r in packet["lines"]
            ]
        }

    revised, proof = asyncio.run(check_claims(ask, beats, pages, [1], "Harbor"))
    assert [b.line for b in revised] == [beats[0].line, beats[3].line]
    assert len(proof) == 2


def test_speech_restart_repair_preserves_the_neighboring_line():
    from app.episode_editor import echoed_openings, edit_lines

    lines = [
        Beat(line=text, shot="Overhead view", sources=[1, 2])
        for text in (
            "By winter, the station had lost power.",
            "The station had lost power, and the radio went silent.",
        )
    ]

    async def editor(prompt, data, limit):
        assert [x["index"] for x in data["lines"]] == [1]
        assert data["lines"][0]["previous_line"] == lines[0].line
        return dict(changes=[dict(index=1, line="Soon the radio inside the station went silent too.")])

    assert echoed_openings(lines) == {1}
    revised = asyncio.run(edit_lines(editor, lines, [], "", 17))
    assert revised[0].line.startswith("By winter") and not echoed_openings(revised)


def test_correction_keeps_retrieval_scope_but_rejects_bad_explicit_ids():
    from app.episode_editor import proposed_correction

    original = Beat(line="The building was torn down.", shot="Long shot", sources=[4, 5])
    updated = proposed_correction(original, dict(line="The building was closed."))
    assert updated.sources == [4, 5] and updated.line != original.line
    with pytest.raises(ValueError):
        proposed_correction(original, dict(line=updated.line, sources=["4"]))
    with pytest.raises(ValueError):
        proposed_correction(original, dict(index=1))


def test_unsupported_story_is_replaced_without_contaminating_next_script():
    from app.episode_editor import select_producible_story
    from app.run_transactions import RunStopped

    state = {}

    async def save(stage, **fields):
        state.update(fields)

    async def write(ask, record, cfg, recent):
        if recent == ["old"]:
            await record("research", lead={"headline": "uncertain"})
            await record("written", parts=[1], pages=[2], pitch={"title": "discard"})
            raise ValueError("Editorial checks")
        assert recent == ["old", "uncertain"]
        assert not state["parts"] and not state["pages"] and not state["pitch"]
        await record("written", parts=[3], pages=[4])

    past = ["old"]
    asyncio.run(select_producible_story(write, None, save, None, past))
    assert state["parts"] == [3] and state["rejected_leads"] == ["uncertain"] and past == ["old"]

    async def stopped(ask, record, *args):
        await record("research", lead={"headline": "stop"})
        raise RunStopped()

    with pytest.raises(RunStopped):
        asyncio.run(select_producible_story(stopped, None, save, None, past))
