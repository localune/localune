"""Opt-in local starts for an approved episode profile. No publication or backfill."""

import logging
from datetime import UTC, datetime, time, timedelta
from uuid import UUID, uuid5
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from pydantic import Field, StrictInt
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.creative_sessions import Fields
from app.data_access import DataScope, ScopedSession
from app.data_context import bind_data_scope
from app.db import utcnow
from app.episode_editor import Episode
from app.events import append_event
from app.models import Run, Task, User
from app.state import TERMINAL
from app.studio_episodes import NAME, router, start
from app.studio_materials import DB
from app.task_control import lock_task

KEY = "episode_schedule"


class Schedule(Fields):
    every_days: StrictInt = Field(ge=0, le=2)
    timezone: str = Field(default="UTC", min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_+/-]+$")
    hour: StrictInt = Field(default=21, ge=0, le=23)


def next_slot(body, now, previous=None):
    zone = ZoneInfo(body.timezone)
    day = (
        now.astimezone(zone).date()
        if previous is None
        else previous.astimezone(zone).date() + timedelta(days=body.every_days)
    )

    def slot(day):
        return datetime.combine(day, time(body.hour), zone).astimezone(UTC)

    if slot(day) <= now:
        if previous is None:
            day += timedelta(days=1)
        else:
            elapsed = (now.astimezone(zone).date() - day).days
            day += timedelta(days=max(0, elapsed // body.every_days) * body.every_days)
            if slot(day) <= now:
                day += timedelta(days=body.every_days)
    return slot(day)


def store(session, root, config):
    task = root.task
    task.metadata_json = {**task.metadata_json, KEY: config}
    append_event(session, root.id, "episode.schedule.changed", {"next": config.get("next")})


@router.put("/{identity}/schedule")
def schedule(identity: UUID, body: Schedule, session: DB):
    root = session.get(Run, str(identity))
    if not root or root.executor_type != NAME:
        raise HTTPException(404, "Unknown episode")
    lock_task(session, root.task)
    if root.status != "succeeded" or not root.metadata_json.get("outputs"):
        raise HTTPException(409, "Finish and review an episode before enabling production")
    if body.every_days:
        try:
            when = next_slot(body, utcnow())
        except (ValueError, ZoneInfoNotFoundError) as exc:
            raise HTTPException(422, "Choose an installed time zone") from exc
        conflict = session.scalar(
            select(Task.id)
            .where(
                Task.intent == NAME,
                Task.id != root.task_id,
                Task.metadata_json[KEY]["next"].as_string().is_not(None),
            )
            .limit(1)
        )
        if conflict:
            raise HTTPException(409, "Turn off the previous production schedule first")
        config = {**body.model_dump(), "next": when.isoformat(), "last": root.id}
    else:
        config = {}
    store(session, root, config)
    session.commit()
    return config


def advance(session, identity, now):
    task = session.get(Task, identity)
    if not task or task.intent != NAME:
        return
    lock_task(session, task)
    config = task.metadata_json.get(KEY, {})
    if not config.get("next") or config["next"] > now.isoformat():
        return
    root = session.get(Run, task.metadata_json["episode_root_id"])
    if not root or root.task_id != task.id or root.executor_type != NAME or root.owner_id != task.owner_id:
        raise ValueError("Invalid episode schedule owner")
    user = session.get(User, task.owner_id) if task.owner_id else None
    last = session.get(Run, config["last"])
    if (
        task.owner_id
        and (not user or not user.enabled or user.bootstrap_pending)
        or task.metadata_json.get("stop_requested_at")
        or root.status != "succeeded"
        or not last
        or last.owner_id != root.owner_id
        or last.executor_type != NAME
        or last.status in TERMINAL
        and last.status != "succeeded"
    ):
        store(session, root, {"reason": "stopped"})
        return
    due = datetime.fromisoformat(config["next"])
    body = Schedule(**{k: config[k] for k in Schedule.model_fields})
    config = {**config, "next": next_slot(body, now, due).isoformat()}
    busy = session.scalar(
        select(Run.id).where(Run.executor_type == NAME, Run.status.not_in(TERMINAL)).limit(1)
    )
    if not busy and now - due < timedelta(hours=1):
        try:
            with session.begin_nested():
                options = Episode.model_validate(
                    {
                        "archive": False,
                        **root.parameters["episode"],
                        "public_topic": None,
                        "archive_groups": False,
                        "client_request_id": uuid5(UUID(root.id), due.isoformat()),
                    }
                )
                created = start(session, options)
                created.triggered_by = "schedule"
                config["last"] = created.id
        except OperationalError:
            raise
        except Exception:
            logging.exception("Could not enqueue scheduled Studio episode")
            config = {"reason": "configuration"}
    store(session, root, config)


def schedule_episodes(session):
    from app.account_profile import accounts_enabled, waiting_for_first_admin

    if waiting_for_first_admin(session):
        return
    now = utcnow()
    due = session.execute(
        select(Task.id, Task.owner_id)
        .where(Task.intent == NAME, Task.metadata_json[KEY]["next"].as_string() <= now.isoformat())
        .limit(16)
    ).all()
    for identity, owner in due:
        try:
            if owner:
                scope = DataScope(owner, execution=True)
                with (
                    ScopedSession(
                        bind=session.connection(), scope=scope, join_transaction_mode="create_savepoint"
                    ) as owned,
                    bind_data_scope(scope),
                ):
                    advance(owned, identity, now)
                    owned.commit()
            elif not accounts_enabled():
                with session.begin_nested():
                    advance(session, identity, now)
        except OperationalError:
            raise
        except Exception:
            logging.exception("Unable to process a Studio schedule")
