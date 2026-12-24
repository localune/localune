"""Scheduler process. Creates runs and stores telemetry. It does not execute them."""

from __future__ import annotations

import logging
import time

from sqlalchemy.exc import OperationalError

from app.db import control_session_factory, migrate, sqlite_busy, utcnow
from app.episode_schedule import schedule_episodes
from app.inference_recovery import expire_residency
from app.inference_recovery import recover as recover_inference
from app.llama import reconcile
from app.models import Setting
from app.runner_client import RunnerClient, RunnerError, RunnerUnavailable
from app.schedule import scheduler_tick
from app.telemetry_store import record_sample


def main() -> None:
    migrate()
    from app.account_profile import prepare_profile

    with control_session_factory()() as session:
        prepare_profile(session)
        session.commit()
    factory = control_session_factory()
    runner = RunnerClient(timeout=8)
    while True:
        session = factory()
        try:
            scheduler_tick(session)
            schedule_episodes(session)
            session.commit()
            try:
                recover_inference(session)
                expire_residency(session)
                session.commit()
                reconcile(session, runner)
                # Reconcile may finish with a read transaction (even no models).
                # SQLite reserves its writer on BEGIN; never hold it over telemetry I/O.
                session.commit()
                sample = {"sampled_at": utcnow().isoformat(), **runner.hardware()}
                record_sample(session, sample)
            except (RunnerUnavailable, RunnerError):
                record_sample(session, {"available": False})
            session.merge(Setting(key="scheduler_heartbeat", value={"at": utcnow().isoformat()}))
            session.commit()
        except OperationalError as exc:
            session.rollback()
            if not sqlite_busy(exc):
                raise
            logging.warning("SQLite busy; scheduler will inspect durable state on its next tick")
        finally:
            session.close()
        time.sleep(15)


if __name__ == "__main__":
    main()
