"""A local YouTube cover from the opening chapter before any graphics or archive inserts."""

import tempfile
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from sqlalchemy import select

from app.artifacts import PendingArtifactFiles, register_file
from app.avatar_adaptation import fence, start
from app.config import get_settings
from app.db import utcnow
from app.episode_captions import font
from app.episode_cut import FORMAT, verified_media
from app.episode_graphics import ACCENT, fitted
from app.models import Artifact, Run
from app.run_transactions import RunStopped, database_step_sync
from app.runs import create_run, create_task, transition
from app.state import TERMINAL, RunStatus
from app.studio_episodes import NAME, PERMS, writer
from app.studio_materials import source_snapshot
from app.task_control import lock_task

SIZE = (3840, 2160)


def enqueue(session, episode):
    lock_task(session, episode.task)
    session.refresh(episode)
    if episode.executor_type != NAME or episode.status != "succeeded":
        raise ValueError("A completed episode is required")
    old = episode.metadata_json.get("thumbnail_run")
    if old:
        prev = session.get(Run, old)
        if (
            not prev
            or prev.owner_id != episode.owner_id
            or prev.parameters.get("episode_id") != episode.id
            or prev.executor_type != Cover.name
        ):
            raise ValueError("Invalid thumbnail job")
        if prev.status not in TERMINAL or prev.status == "succeeded":
            return prev
    task = create_task(
        session,
        title="YouTube thumbnail · " + episode.metadata_json["title"],
        prompt="Design a private thumbnail for this episode.",
        capability=Cover.name,
    )
    job = create_run(
        session,
        task,
        run_type="image",
        executor_type=Cover.name,
        capability=Cover.name,
        execution_target="container",
        permissions=PERMS,
        parameters={
            "episode_id": episode.id,
            "execution_deadline_at": (utcnow() + timedelta(minutes=30)).isoformat(),
        },
    )
    episode.metadata_json = {**episode.metadata_json, "thumbnail_run": job.id}
    return job


def composition(image):
    """Reward crisp subjects opposite quieter space for lettering, avoiding clipped exposures."""
    rgb = np.asarray(image.resize((240, 135)), dtype=np.float32)
    y = rgb.mean(axis=2)
    edges = np.abs(np.diff(y, axis=1))
    score = float(y.std() + np.minimum(edges, 38).mean() * 2 - 90 * np.mean((y < 9) | (y > 247)))
    left, right = [float(np.minimum(side, 38).mean()) for side in (edges[:, :96], edges[:, -96:])]
    return score + abs(left - right) * 2, left <= right


def pick(handle, frames, check):
    best = None
    with av.open(handle, "r", format="mov", options=FORMAT) as movie:
        track = movie.streams.video[0]
        if (track.name, track.width, track.height, track.average_rate, track.frames) != (
            "h264",
            1920,
            1080,
            30,
            frames,
        ) or not 1 <= frames <= 18000:
            raise ValueError("Invalid chapter clock for thumbnail")
        track.thread_count = 3
        # Seek to actual keyframes and sample across the chapter. Limit repeated GOP decoding.
        for slot in range(14):
            check()
            at = round((slot + 0.5) * frames / 14)
            movie.seek(int(at / 30 / track.time_base), stream=track, backward=True)
            for i, frame in enumerate(movie.decode(track)):
                if i >= 120:
                    break
                if frame.pts is None or round(frame.pts * track.time_base * 30) < at:
                    continue
                image = frame.to_image()
                score, on_left = composition(image)
                if best is None or score > best[0]:
                    best = (score, image, on_left, round(frame.pts * track.time_base * 30))
                break
    if not best:
        raise ValueError("No readable poster frame")
    return best[1:]


def headline_rows(text):
    """Balance two or three lines by measured glyph width, keeping all the words."""
    words = text.upper().split()
    if not words or len(words) > 40:
        raise ValueError("No usable title")
    face = font(100)
    choices = []
    for i in range(1, len(words) + 1):
        for j in range(i + 1, len(words) + 2):
            rows = [" ".join(part) for part in (words[:i], words[i:j], words[j:]) if part]
            widths = [face.getlength(r) for r in rows]
            size = min(540, 1480 / len(rows), 183000 / max(max(widths), 1))
            choices.append((size * (0.78 + 0.22 * min(widths) / max(1, max(widths))), rows, int(size)))
    _, rows, size = max(choices)
    return rows, max(1, size)


def compose(image, on_left, title, channel):
    rows, size = headline_rows(title)
    canvas = ImageOps.fit(image.convert("RGB"), SIZE, method=Image.Resampling.LANCZOS)
    gradient = np.interp(np.linspace(0, 1, SIZE[0]), [0, 0.25, 0.46, 0.74, 1], [224, 204, 154, 12, 0]).astype(
        "uint8"
    )
    mask = Image.fromarray(gradient[None, :] if on_left else gradient[None, ::-1]).resize(SIZE)
    canvas.paste("#060b16", (0, 0, *SIZE), mask)
    d = ImageDraw.Draw(canvas)
    x = 172 if on_left else 1830
    y = (2160 - size * len(rows)) // 2 + 85
    d.rounded_rectangle((x, y - 205, x + 97, y - 111), radius=9, fill=ACCENT)
    d.polygon([(x + 35, y - 185), (x + 35, y - 132), (x + 74, y - 158)], fill="#101319")
    brand = " ".join(channel.upper().split())
    d.text((x + 143, y - 160), brand, font=fitted(brand, 100, 1500), fill="#fff8ed", anchor="lm")
    for i, row in enumerate(rows):
        d.text(
            (x, y + (i + 0.41) * size),
            row,
            font=font(size),
            anchor="lm",
            fill="#ffcc47" if i == len(rows) - 1 else "#fff8ed",
            stroke_width=5,
            stroke_fill="#12151b",
        )
    return canvas


def binding(session, run):
    episode = session.get(Run, run.parameters["episode_id"], populate_existing=True)
    if not (
        episode
        and episode.owner_id == run.owner_id
        and episode.executor_type == NAME
        and episode.status == "succeeded"
        and episode.metadata_json.get("thumbnail_run") == run.id
    ):
        raise ValueError("Invalid episode binding")
    clip = episode.metadata_json["clips"][0]
    ref = source_snapshot(session, clip["artifact_id"], complete=True)
    if (
        ref["kind"] != "video"
        or any(clip.get(k) != v for k, v in ref.items())
        or session.get(Artifact, clip["artifact_id"]).owner_id != run.owner_id
    ):
        raise ValueError("Chapter changed")
    return episode, clip


class Cover:
    name = "studio_episode_thumbnail"

    def execute(self, session, run):
        if not start(session, run):
            return
        episode, clip = binding(session, run)
        script = writer(session, episode).metadata_json
        title = (
            script.get("pitch", {}).get("cover")
            or script["parts"][0]["title"]
            or episode.metadata_json["title"]
        )
        channel = episode.parameters["episode"]["channel"]
        claim = run.worker_id, run.claimed_at
        deadline = datetime.fromisoformat(run.parameters["execution_deadline_at"])
        check = fence(session, run)
        session.commit()
        try:
            with verified_media(get_settings().data_dir.resolve(), clip) as source:
                image, on_left, at = pick(source, clip["frames"], check)
            cover = compose(image, on_left, title, channel)
            with tempfile.TemporaryDirectory() as folder, closing(PendingArtifactFiles()) as pending:
                path = Path(folder) / "youtube-thumbnail.jpg"
                cover.save(path, quality=94, optimize=True)

                def publish():
                    original, bound = binding(session, run)
                    if bound != clip:
                        raise ValueError("Thumbnail source changed")
                    item = register_file(
                        session,
                        source=path,
                        artifact_type="image",
                        mime_type="image/jpeg",
                        original_filename=path.name,
                        run_id=run.id,
                        parent_artifact_ids=[clip["artifact_id"]],
                        pending_files=pending,
                        metadata={
                            "width": SIZE[0],
                            "height": SIZE[1],
                            "frame": at,
                            "headline": title,
                            "library_role": "final",
                        },
                    )
                    item.title = ("YouTube thumbnail · " + original.metadata_json["title"])[:200]
                    original.metadata_json = {**original.metadata_json, "thumbnail": item.id}
                    run.metadata_json = {**run.metadata_json, "thumbnail": item.id}
                    transition(session, run, RunStatus.SUCCEEDED, event_type="run.completed")

                try:
                    database_step_sync(session, run, claim, deadline, publish)
                finally:
                    session.rollback()
                    pending.discard_uncommitted(
                        set(session.scalars(select(Artifact.id).where(Artifact.id.in_(pending.artifact_ids))))
                    )
        except RunStopped:
            session.rollback()
        return "done"
