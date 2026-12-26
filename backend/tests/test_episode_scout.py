"""Public assignments, archive discovery, media fences and measured placement."""

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.episode_catalog import MIB, Budget, Candidate
from app.episode_editor import Episode, EpisodeEditor
from app.episode_exhibit import annotate, marks, print_frame
from app.episode_research import relevant
from app.episode_review import Match, Screen, place, review_options
from app.episode_scout import connections, inventory, terms
from app.episode_stock import Window
from app.studio_episodes import plan_part
from PIL import Image
from pydantic import ValidationError


def subject(topic):
    return Episode(
        channel="private",
        client_request_id=uuid4(),
        model="local",
        public_topic=topic,
        remit="private house story",
    )


def test_only_public_subject_leaves_the_station(monkeypatch):
    cfg = subject("Survey 21")
    for bad in ["https://example.com", "/tmp/test", "one\ntwo", "../home", " "]:
        with pytest.raises(ValidationError):
            subject(bad)
    queries = []

    async def evidence(values):
        queries.extend(values)
        return []

    async def ask(prompt, packet, limit):
        assert "private" not in repr(packet)
        return {"queries": ["history of mapping"]}

    async def save(stage, **data):
        pass

    monkeypatch.setattr("app.episode_research.evidence", evidence)
    monkeypatch.setattr("app.episode_research.trends", lambda: pytest.fail("Assigned story replaced"))
    with pytest.raises(ValueError, match="three-publisher"):
        asyncio.run(EpisodeEditor().write_episode(ask, save, cfg, []))
    assert queries and all(q.startswith("Survey 21") for q in queries)
    page = {"title": "Survey 21", "text": "A small satellite"}
    assert relevant(cfg.public_topic, [page, {**page, "title": "Survey 2"}]) == [page]


def test_catalog_is_diverse_and_respects_numbered_events():
    def row(id, title):
        return Candidate("Archive", title, "map", str(id), "office", "CC0", False, ())

    items = [row(i, "Survey 21 bridge") for i in range(9)]
    items += [row(10, "Survey 22 bridge"), row(11, "Survey 21 logo")]
    anchor = terms("Survey 21")
    board = inventory(items, anchor)
    assert len(board) == 4
    links = connections([{"beats": [dict(line="The bridge", shot="stone bridge")]}], board, anchor)
    assert len(links) == 3 and all(c.title == "Survey 21 bridge" for c in links)


def test_partial_download_checks_positions_and_object_identity(monkeypatch):
    from app import episode_stock

    async def guard(task):
        return await task

    class BudgetStub:
        remaining = 480 * MIB
        requests = 100

        async def get(self, url, span, headers_out):
            headers_out.update(total=80 * MIB, etag='"first"' if span[0] == 0 else '"changed"')
            return b"0000ftyp"

    monkeypatch.setattr(episode_stock, "probe", lambda *_: [(18, 8 * MIB, 4 * MIB)])
    monkeypatch.setattr(episode_stock, "motion", lambda *_a, **_k: pytest.fail("mixed objects"))
    assert not asyncio.run(episode_stock.sample_reel(BudgetStub(), "reel", guard))
    src = Window(b"first", b"last", 100, 104)
    assert src.read(12) == b"first" and src.read(1) == b""
    assert src.seek(-4, 2) == 100 and src.read(9) == b"last"
    with pytest.raises(OSError):
        src.seek(105)
    budget = Budget()
    url = "https://images-assets.nasa.gov/video/name/name~medium.mp4"
    for span in [(-1, 4), (2, 1), (0, 32 * MIB), (0, 9 * 1024 * MIB)]:
        assert not asyncio.run(budget.get(url, span=span))
    assert budget.requests == 110


def test_reassign_after_blind_review_and_use_the_measured_photo_duration():
    beat = dict(line="A bridge seen from above.", shot="Long bridge", label="Bridge", phrases=["bridge"])
    parts = [dict(title="Crossing", beats=[beat, beat], vertical=False)]
    answers = iter(["conflict", "direct"])

    def evaluate(content, prompt, schema):
        if schema is Screen:
            assert "bridge" not in prompt
            return Screen(observation="Stone bridge", classification="clean", framing="wide")
        return Match(observation="A bridge", classification=next(answers), framing="wide")

    row = dict(part=0, scene=0, options=[[0, 0], [0, 1]], title="A bridge", provider="Archive", frames=0)
    decision = review_options(b"", row, parts, evaluate, set())
    assert decision["placement"] == [0, 1] and decision["phrase"] == "bridge"
    cues = [SimpleNamespace(first=i == 0, part=0, frames=175, presenter=False) for i in range(2)]
    (cut,) = place([cues], [{**row, "inspection": decision}])
    assert cut["start"] == 175 and cut["frames"] == 175
    key = uuid4()
    board = plan_part(subject("Bridge"), {**parts[0], "archive_photos": {1: key}, "archive_scenes": [1]}, 0)
    assert board.scenes[1].source_artifact_id == key and board.scenes[1].visual_kind == "library"


def test_annotation_tracks_the_spoken_word_and_respects_wide_frames():
    pair = marks("Water, then steam. More water.", ["water", "steam", "water"], [1, 8, 18, 23, 54, 63])
    assert pair == ((1, "water"), (18, "steam"), (54, "water"))
    im = Image.new("RGB", (1080, 720), "orange")
    out = print_frame(im, (1920, 1080), 10, 60, wide=True, variant=0)
    cue = SimpleNamespace(marks=pair, mode="sequence", frames=120)
    annotate(out, cue, 20)
    assert out.size == (1920, 1080) and out.getpixel((960, 540)) == im.getpixel((0, 0))


def test_undersized_rewrite_cannot_displace_a_complete_draft():
    from app.episode_script import radio_edit

    original = [{"text": "Opening. " * 300, "sources": [1]}]

    async def compress(*args):
        return {"paragraphs": [{"text": "Details. " * 190, "sources": [1]}]}

    data = {"target_spoken_words": 300, "focus": "Cause", "pages": [{"id": 1}]}
    assert asyncio.run(radio_edit(compress, original, data, ["A", "B"], 0, "")) == original


def test_primary_material_beyond_navigation_keeps_one_vote(monkeypatch):
    from app.episode_research import counterpoints, follow_records
    from app.http_fetch import _excerpt

    origin = "https://example.org"
    link = origin + "/survey-21-record"
    body = (
        "<html><head><title>Start</title></head><nav>"
        + "x" * 9000
        + "</nav><main>Survey 21 <a href='/survey-21-record'>Record</a></main>"
    ).encode()
    assert "Record" not in _excerpt(origin, 200, "text/html", body, False)["text"]
    result = _excerpt(origin, 200, "text/html", body, False, article=True)
    assert result["links"] == [link]

    async def read(url, *, article):
        assert url == link and article
        return dict(
            text="Survey 21. The fracture began on Friday and the bridge closed for an inspection on Sunday. "
            * 24,
            url=url,
        )

    monkeypatch.setattr("app.episode_research.read", read)
    page = dict(
        id=4,
        publisher="example.org",
        url=origin,
        title="Survey 21",
        text=result["text"],
        article_links=[link, origin + "/survey-21-test?q=1", "https://else.test/survey-21-test"],
    )
    new = asyncio.run(follow_records("Survey 21", [page]))
    assert len(new) == 1 and new[0]["id"] == 4 and new[0]["url"] == link
    (point,) = counterpoints([SimpleNamespace(line="Bridge closed on Friday", sources=[3])], new, [4])
    assert "Sunday" in point["excerpt"]


def test_ranked_sources_reject_unknown_ids_and_preserve_distinct_publishers():
    from app.episode_research import shortlist

    pages = [
        dict(
            title=f"Survey 21 report {i}",
            text=str(i) * 800,
            url=f"https://source{i}.example/",
            publisher=f"source{i // 2}.example",
        )
        for i in range(6)
    ]

    async def rank(prompt, packet, limit):
        assert len(packet["documents"]) == 6
        return {"ranked": [True, 0, 9, 4, 3, 6, 2]}

    actual = asyncio.run(shortlist(rank, "Survey 21", pages[:4], pages[4:]))
    assert [page["title"] for page in actual] == [pages[i]["title"] for i in [3, 5, 1]]
    assert [p["id"] for p in actual] == [1, 2, 3]


def test_no_stranded_number_after_a_cut_and_recheck_continuity_fixes():
    from app.episode_editor import Beat
    from app.episode_evidence import complete_sentences
    from app.episode_script import finish_read, read_paragraphs

    assert (
        read_paragraphs([dict(text="Door No. 7 sticks.", sources=[1])], [{"id": 1}])[0]["text"]
        == "Door number 7 sticks."
    )
    rows = [
        Beat(line=s, shot="Overhead view", sources=[1])
        for s in ["The lock on door No.", "7 stuck.", "We waited."]
    ]
    assert complete_sentences(rows, {0}) == [2]
    attempts = []

    async def verify(beats):
        attempts.append(beats)
        return beats, ["reviewed"]

    async def edit(*args):
        return {"fixes": [dict(index=0, line="Why was the door stuck?")]}

    data = dict(assignment="Station", format="chapter 1", previous_end="")
    result, proof = asyncio.run(finish_read(edit, rows[1:], [[], []], data, verify))
    assert attempts == [result] and proof == ["reviewed"]


def test_percentages_need_direct_support_including_numbers_spoken_aloud():
    from app.episode_quantities import ungrounded

    source = [{"excerpt": "The lake dropped to 37 percent capacity. Temperature was 63 degrees."}]
    assert not ungrounded("Thirty-seven percent remained.", source)
    assert ungrounded("The remaining sixty three per cent.", source) == {63}
    assert ungrounded("A 3.75% change.", source) == {3.75}
    assert not ungrounded("At full capacity.", source)


def test_chronological_evidence_uses_only_original_text():
    from app.episode_evidence import event_record

    entry = "The crew arrived two days before the first rehearsal."

    async def lookup(*args):
        return {
            "events": [
                {"page": 2, "anchor": entry},
                {"page": 3, "anchor": "The crew arrived two days AFTER the first rehearsal."},
                {"page": 3, "anchor": "arrived two days before the first rehearsal"},
            ]
        }

    page = {"id": 3, "publisher": "town.example", "text": entry}
    assert asyncio.run(event_record(lookup, [page], {"chapters": ["Rehearsal"]})) == [
        dict(page=3, offset=9, excerpt=entry)
    ]


def test_narrator_can_cite_the_full_timeline_even_with_sparse_keyword_matches():
    from app.episode_research import contextualize, institutional_queries
    from app.episode_script import read_paragraphs

    pages = [dict(id=i, publisher=str(i), title="Example", text="Site ABC. " * 600) for i in (3, 7, 9)]
    record = [dict(page=9, excerpt="A crane arrived.")]
    result = contextualize([pages[0]], pages, [7], record)
    assert [r["id"] for r in result] == [3, 7, 9] and result[-1]["text"] == "A crane arrived."
    assert institutional_queries("Site", pages, "Private") == ["Site ABC"]
    assert read_paragraphs([dict(sources=["9", True, "100"], text="A crane arrived.")], result)[0][
        "sources"
    ] == [9]


def test_assigned_episode_reaches_camera_direction(monkeypatch):
    from app import episode_editor as editor
    from app import episode_research as research

    cfg = subject("Survey 21").model_copy(update={"minutes": 4, "shorts": 1})
    articles = [
        dict(
            id=i,
            publisher=f"journal{i}.example",
            url=f"https://journal{i}.example/",
            title="Survey 21",
            text=f"Survey 21 report {i} on a bridge. " * 80,
        )
        for i in [1, 2, 3]
    ]

    async def evidence(queries):
        return articles

    async def no_extra(*args):
        return []

    async def ask(prompt, packet, limit):
        if "documents" in packet:
            return dict(ranked=[1, 2, 3])
        if "chapter_count" in packet:
            assert packet["editorial_brief"] == cfg.remit
            if "pitch" not in packet and "correction" not in packet:
                return dict(usable=True, sources=[1, 2], core_sources=[1, 2])
            return dict(
                usable=True,
                sources=[1, 2, 3],
                core_sources=[1, 2],
                title="Bridge",
                description="Two stages",
                chapters=["building", "closing"],
                shorts=["inspection"],
            )
        if "locked" in packet:
            return dict(
                shots=[
                    dict(index=row["index"], picture=f"An image of bridge {row['line'].split()[0]}")
                    for row in packet["locked"]
                ]
            )
        return dict(queries=[], events=[], fixes=[])

    async def draft(ask, data, target):
        base = data["format"].split(" ")[1][:1]
        return "Part", [dict(text=" ".join(f"{base}word{i}." for i in range(target)), sources=[1, 2])]

    async def radio(ask, paragraphs, *a):
        return paragraphs

    async def verified(ask, beats, *a):
        return beats, [[dict(excerpt="A bridge")] for b in beats]

    report = {}

    async def save(stage, **data):
        report.update(data)

    monkeypatch.setattr(research, "evidence", evidence)
    monkeypatch.setattr(research, "chapter_sources", no_extra)
    monkeypatch.setattr(editor, "write_script", draft)
    monkeypatch.setattr(editor, "check_claims", verified)
    monkeypatch.setattr(editor, "radio_edit", radio)
    monkeypatch.setattr(editor, "finish_read", lambda a, b, c, d, e: e(b))
    asyncio.run(editor.EpisodeEditor().write_episode(ask, save, cfg, []))
    assert len(report["parts"]) == 3
    assert report["parts"][0]["beats"][0]["shot"].startswith("An image")


def test_continuous_rewrite_still_needs_evidence_and_never_orphans_a_phrase():
    from app.episode_editor import Beat
    from app.episode_script import complete_read, redraft

    def beat(s):
        return Beat(line=s, sources=[1], shot="A railway crossing")

    assert not complete_read([beat("The bridge closed."), beat("leaving a gap.")])
    draft = [beat(f"A bridge was built along the river on day {i}.") for i in range(8)]

    async def write(*args):
        return dict(paragraphs=[dict(text=b.line, sources=[1, 2]) for b in draft])

    checked = []

    async def verify(lines):
        checked.append(lines)
        return lines, ["checked"] * len(lines)

    data = dict(format="vertical short", focus="A bridge", pages=[dict(id=1), dict(id=2)])
    packet = dict(
        subject="Bridge",
        format=data["format"],
        previous="",
        reserved=[],
        chronology=[],
        issues_to_resolve=[],
        opening_to_resolve="",
    )
    result = asyncio.run(redraft(write, draft, packet, data, verify))
    assert checked and result and result[0] == checked[0] and result[1][0] == "checked"


def test_outline_retry_does_not_count_duplicates_or_lose_the_full_record():
    from app.episode_editor import PitchIssue, validate_pitch

    pages = [dict(id=i, publisher=p) for i, p in enumerate("aabc", 1)]
    pitch = dict(
        title="A tunnel", usable=True, chapters=["Dig"], shorts=[], sources=[1, 2, "3"], core_sources=[1, 2]
    )
    with pytest.raises(PitchIssue, match="three-publisher"):
        validate_pitch(pitch, pages, [], 1, 0)
    pitch["sources"].extend([True, "4"])
    with pytest.raises(PitchIssue, match="central event"):
        validate_pitch(pitch, pages, [], 1, 0)
    pitch["core_sources"] = ["2", "4"]
    with pytest.raises(PitchIssue, match="chapters"):
        validate_pitch(pitch, pages, [], 2, 0)
    assert validate_pitch(pitch, pages, [], 1, 0) == pages
    assert pitch["core_sources"] == [2, 4]


def test_published_transcripts_do_not_supply_ready_made_scripts():
    from app.episode_research import timed_program

    marks = "0:00 Start 0:27 Testing 1:15 Trouble 3:54 End"
    assert timed_program("Episode 7 Runtime 4:12 " + marks)
    assert not timed_program("Record of crew communications " + marks)
    assert not timed_program("Estimated running time 12:30. Gate opens 12:00.")


def test_reel_reader_uses_packet_index_for_variable_bitrate():
    from app.episode_stock import reel_window

    stream = SimpleNamespace(
        time_base=1, index_entries=[SimpleNamespace(timestamp=i, pos=(i + 1) * MIB) for i in range(50)]
    )
    # The second half of this 100 s reel is much larger. Linear interpolation misses the clip.
    assert reel_window(stream, 500 * MIB, 20, 100) == (15 * MIB, 19 * MIB)
    stream.index_entries = []
    start, width = reel_window(stream, 500 * MIB, 20, 100)
    assert width == 24 * MIB and 0 <= start <= 500 * MIB - width


def test_archive_reuse_requires_independent_vertical_verdict():
    from app.episode_review import approved, destination

    shot = dict(line="A bridge under construction.", shot="Long bridge")
    parts = [dict(beats=[shot], vertical=v) for v in [False, False, True]]
    row = dict(
        part=0, scene=0, options=[[2, 0], [0, 0], [1, 0]], title="A bridge", frames=88, artifact_id="clip"
    )
    answers = iter(["direct", "conflict", "direct", "direct"])

    def evaluate(content, prompt, schema):
        if schema is Screen:
            return Screen(observation="Stone bridge", classification="clean", framing="wide")
        return Match(observation="A bridge", classification=next(answers), framing="wide")

    first = review_options(b"", row, parts, evaluate, set())
    assert first["placement"] == [0, 0] and "alternate" not in first
    second = review_options(b"", row, parts, evaluate, set())
    root = SimpleNamespace(id="root", owner_id=2, task_id=1, metadata_json={"archive_review": "check"})
    editor = SimpleNamespace(metadata_json={"archive": [row], "parts": parts})
    job = SimpleNamespace(
        executor_type="studio_archive_review",
        owner_id=2,
        task_id=1,
        parent_run_id="root",
        status="succeeded",
        metadata_json={"verdicts": {"clip": second}},
    )
    session = SimpleNamespace(get=lambda *_: job)
    assert [destination(r) for r in approved(session, root, editor)] == [(0, 0), (2, 0)]
    second["alternate"]["placement"] = [1, 0]
    with pytest.raises(ValueError, match="secondary"):
        approved(session, root, editor)


def test_long_chapter_can_pay_for_a_shorter_ending_without_lowering_overall_floor():
    from app.episode_editor import chapter_budget

    assert chapter_budget(250, 170, 0, 0) == 225
    assert chapter_budget(250, 170, 1, 190) == 225
    assert chapter_budget(250, 170, 1, 260) == 188
    assert chapter_budget(250, 280, 1, 260) == 250
    for target in [150, 225, 300, 450]:
        for count in range(1, 10):
            for spoken in range(0, count * target + 20, 7):
                budget = chapter_budget(target, 1, count, spoken)
                if spoken >= count * round(target * 0.9) * 0.82:
                    assert spoken + budget * 0.82 + 1e-6 >= (count + 1) * round(target * 0.9) * 0.82
