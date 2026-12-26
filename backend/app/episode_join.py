"""Lossless chapter assembly for trusted 30 fps Studio exports only."""

import hashlib
import json
import os
import stat
import tempfile
from fractions import Fraction
from pathlib import Path
from uuid import uuid4

import av
from sqlalchemy import select

from app.artifacts import PendingArtifactFiles, adopt_existing, open_artifact_file, register_file
from app.config import get_settings
from app.db import utcnow
from app.events import append_event
from app.models import Artifact
from app.paths import artifact_relative, safe_join
from app.runs import transition
from app.state import RunStatus


def concatenate(sources, output, check):
    total = 0
    signature = None
    with av.open(output, "w", format="mp4") as dest:
        for source, frames in sources:
            check()
            with av.open(
                source, "r", format="mov", options={"enable_drefs": "0", "use_absolute_path": "0"}
            ) as clip:
                if len(clip.streams.video) != 1 or len(clip.streams.audio) != 1:
                    raise ValueError("Chapters require one picture and one soundtrack")
                v, a = clip.streams.video[0], clip.streams.audio[0]
                if (v.name, a.name, a.rate, v.average_rate) != (
                    "h264",
                    "aac",
                    48000,
                    30,
                ) or v.frames != frames:
                    raise ValueError("Unexpected chapter timing or codecs")
                layout = (v.width, v.height, v.codec_context.extradata, a.codec_context.extradata, a.channels)
                if signature is None:
                    signature = layout
                    video = dest.add_stream_from_template(v)
                    audio = dest.add_stream_from_template(a)
                if signature != layout:
                    raise ValueError("Chapter encoding settings changed")
                count = 0
                end = Fraction(0)
                offset = Fraction(total, 30)
                length = Fraction(frames, 30)
                for packet in clip.demux(v, a):
                    if packet.dts is None:
                        continue
                    if packet.pts is None:
                        raise ValueError("Missing presentation time")
                    if packet.stream.index == v.index:
                        if not count and not packet.is_keyframe:
                            raise ValueError("Chapter must open with a keyframe")
                        count += 1
                        if count % 120 == 0:
                            check()
                        stream = video
                    else:
                        stream = audio
                        # Drop subsequent AAC encoder pre-roll and trim packet padding.
                        start = packet.pts * packet.time_base
                        if (total and start < 0) or start >= length:
                            continue
                        packet.duration = min(packet.duration, round((length - start) / packet.time_base))
                        end = start + packet.duration * packet.time_base
                    packet.pts += round(offset / packet.time_base)
                    packet.dts += round(offset / packet.time_base)
                    packet.stream = stream
                    dest.mux(packet)
                if count != frames or abs(end - length) > Fraction(1, 30):
                    raise ValueError("Incomplete chapter")
                total += frames
    if not signature:
        raise ValueError("No chapters")
    return {
        "frames": total,
        "fps": 30,
        "width": signature[0],
        "height": signature[1],
        "duration_seconds": total / 30,
        "has_audio": True,
    }


def inputs(clips, root):
    for item in clips:
        path = safe_join(root, item["relative_path"])
        if path != root / item["relative_path"]:
            raise ValueError("Chapter path changed")
        with open_artifact_file(path) as f:
            info = os.fstat(f.fileno())
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_size != item["size_bytes"]
                or hashlib.file_digest(f, "sha256").hexdigest() != item["sha256"]
            ):
                raise ValueError("Chapter changed")
            f.seek(0)
            yield f, item["frames"]


def editorial_packet(editor, clips):
    meta = editor.metadata_json
    pitch = meta["pitch"]
    lead = meta["lead"]
    signal = next(s for s in meta["signals"] if s["id"] == lead["signal"])
    cues = []
    start = 0
    for part, clip in zip(meta["parts"], clips, strict=True):
        cues.append(
            {
                **part,
                "start_seconds": None if part["vertical"] else round(start / 30, 3),
                "duration_seconds": round(clip["frames"] / 30, 3),
            }
        )
        start += clip["frames"]
    return {
        "title": pitch["title"],
        "description": pitch.get("description"),
        "thumbnail_headline": pitch.get("cover"),
        "signal": signal,
        "why_now": lead.get("why"),
        "retrieved": editor.created_at.isoformat(),
        "sources": [
            {k: p[k] for k in ("id", "url", "title", "publisher", "previously_retrieved") if k in p}
            for p in meta["pages"]
        ],
        "review": "AI narration, generated music and illustrative reconstructions. Check sources, rights and platform disclosures before publishing.",
        "parts": cues,
    }


def organize(session, run_ids, output):
    for start in range(0, len(run_ids), 400):
        for item in session.scalars(
            select(Artifact)
            .where(
                Artifact.owner_id == output.owner_id,
                Artifact.run_id.in_(run_ids[start : start + 400]),
                Artifact.library_updated_at.is_(None),
                Artifact.trashed_at.is_(None),
                Artifact.purge_run_id.is_(None),
                Artifact.purged_at.is_(None),
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        ):
            meta = item.metadata_json
            if (
                item.notes
                or meta.get("library_role")
                or meta.get("internal_media")
                or meta.get("internal_data_output")
            ):
                continue
            item.metadata_json = {**meta, "library_role": "working"}
            item.library_updated_at = utcnow()
            append_event(
                session,
                item.run_id,
                "artifact.library_updated",
                {"artifact_id": item.id, "final_artifact_id": output.id},
            )


def assemble(session, run, editor, clips, run_ids, check):
    # Legacy frozen productions retain their original lossless join.
    if editor.metadata_json["parts"] and all(
        p.get("visual_edit") == 1 for p in editor.metadata_json["parts"]
    ):
        from app.episode_picture import finish

        return finish(session, run, run, editor, clips, run_ids, check)
    packet = editorial_packet(editor, clips)
    title = packet["title"]
    chapters = [clip for part, clip in zip(packet["parts"], clips, strict=True) if not part["vertical"]]
    root = get_settings().data_dir.resolve()
    identity = str(uuid4())
    relative = artifact_relative(identity, ".mp4")
    path = safe_join(root, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path != root / relative or path.resolve() != path:
        raise ValueError("Invalid output location")
    pending = PendingArtifactFiles()
    committed = False
    try:
        with pending.create(identity, path) as stream:
            report = concatenate(inputs(chapters, root), stream, check)
        check()
        movie = adopt_existing(
            session,
            artifact_id=identity,
            relative_path=relative,
            artifact_type="video",
            mime_type="video/mp4",
            original_filename="episode.mp4",
            run_id=run.id,
            metadata={**report, "library_role": "final"},
            parent_artifact_ids=[c["artifact_id"] for c in chapters],
        )
        movie.title = title
        outputs = [movie.id]
        for part, clip in zip(packet["parts"], clips, strict=True):
            if part["vertical"]:
                short = session.get(Artifact, clip["artifact_id"], populate_existing=True)
                if not short or short.owner_id != run.owner_id or short.trashed_at or short.purged_at:
                    raise ValueError("Vertical export unavailable")
                if not short.library_updated_at and not short.notes:
                    short.title = "Short · " + part["title"]
                    short.metadata_json = {**short.metadata_json, "library_role": "final"}
                    short.library_updated_at = utcnow()
                outputs.append(short.id)
        with tempfile.NamedTemporaryFile(suffix=".json") as f:
            f.write(json.dumps(packet, ensure_ascii=False, indent=2).encode())
            f.flush()
            notes = register_file(
                session,
                source=Path(f.name),
                artifact_type="json",
                mime_type="application/json",
                original_filename="editorial-notes.json",
                run_id=run.id,
                pending_files=pending,
                metadata={"library_role": "final"},
                parent_artifact_ids=outputs,
            )
            notes.title = "Sources & script · " + title
        session.flush()
        organize(session, run_ids, movie)
        run.metadata_json = {**run.metadata_json, "outputs": [*outputs, notes.id]}
        transition(session, run, RunStatus.SUCCEEDED, event_type="run.completed")
        session.commit()
        committed = True
    finally:
        if not committed:
            session.rollback()
            pending.discard_uncommitted(
                set(session.scalars(select(Artifact.id).where(Artifact.id.in_(pending.artifact_ids))))
            )
        pending.close()
