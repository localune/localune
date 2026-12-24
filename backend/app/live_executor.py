"""Live sessions use ordinary Run claims, resource locks and owned-process recovery."""

import json

from app.host_media_executor import HostMediaExecutor
from app.permissions import require
from app.resources import release_run_locks, reserve_gpu_bundle
from app.runner_client import RunnerClient, RunnerError
from app.runs import transition
from app.state import RunStatus

NAME = "live_identity"
RAM_MIB = 12288
CONVERSATION_RAM = 16384


class LiveRunnerClient(RunnerClient):
    endpoint = "live"
    executor = NAME

    def cancel_process(self, run_id):
        result = self.request("POST", f"/v1/{self.endpoint}/{run_id}/cancel")
        if (
            result.get("run_id") != str(run_id)
            or result.get("executor") != self.executor
            or type(result.get("alive")) is not bool
        ):
            raise RunnerError(502, "The native Live cancellation identity changed")
        return result


class LiveExecutor(HostMediaExecutor):
    name = NAME
    suffix = ".json"
    artifact_type = "json"
    mime_type = "application/json"

    def runner(self, run):
        return LiveRunnerClient()

    def reserve_devices_from_hardware(self, session, run, hardware):
        if (
            run.parameters.get("mode") == "conversation"
            and run.parameters.get("renderer") == "flashhead-lite"
        ):
            from app import avatar_devices

            return avatar_devices.reserve(session, run, hardware)
        eligible = run.parameters["eligible_gpu_indices"]
        indexes = [
            int(g["index"])
            for g in hardware.get("gpus", [])
            if int(g["index"]) in eligible and (g.get("memory_total_mib") or 0) >= 4096
        ]
        count = int(run.parameters.get("image") is not None) + int(run.parameters.get("voice") is not None)
        conversation = run.parameters.get("mode") == "conversation"
        if conversation:
            count = 1
        free = [
            int(g["index"])
            for g in hardware.get("gpus", [])
            if int(g["index"]) in indexes
            and (g.get("memory_total_mib", 0) - g.get("memory_used_mib", 0))
            >= (10000 if conversation else 3072)
        ]
        if len(indexes) >= count and len(free) < count:
            return None
        if run.parameters.get("mode") == "mic_avatar":
            from app.avatar_devices import reserve_camera

            return reserve_camera(session, run, hardware, free)
        return reserve_gpu_bundle(session, run, free, count)

    def validate_inputs(self, session, run):
        from app.live import reference

        if run.parameters.get("meeting_camera"):
            from app.models import User

            owner = session.get(User, run.owner_id, populate_existing=True)
            if not owner or not owner.enabled or not owner.is_admin:
                raise ValueError("Meeting device access ended")
        if run.parameters.get("avatar_id") or run.parameters.get("mode") == "conversation":
            from fastapi import HTTPException

            from app.avatar_conversation import active

            try:
                active(session, run)
            except HTTPException as exc:
                raise ValueError("The live avatar has changed") from exc
        for medium in ("image", "voice"):
            if run.parameters.get(medium) is not None:
                if (
                    reference(session, run.parameters[medium + "_artifact_id"], medium, run.owner_id)
                    != run.parameters[medium]
                ):
                    raise ValueError("The frozen Live reference was removed or changed")

    def _start(self, runner, run, allocated, output):
        for name in ("filesystem_read", "workspace_write"):
            require(run.effective_permissions, name)
        conversation = run.parameters.get("mode") == "conversation"
        memory = CONVERSATION_RAM if conversation else RAM_MIB
        if run.requested_resources.get("ram_mib") != memory:
            raise ValueError("Live requires its complete fixed RAM reservation")
        return runner.request(
            "POST",
            "/v1/runs/live",
            {
                "run_id": run.id,
                **({"mode": run.parameters["mode"]} if "mode" in run.parameters else {}),
                "managed_runtime": run.parameters["managed_runtime"],
                **(
                    {"meeting_camera": run.parameters["meeting_camera"]}
                    if run.parameters.get("meeting_camera")
                    else {}
                ),
                **({"renderer": run.parameters["renderer"]} if run.parameters.get("renderer") else {}),
                **({"recognizer": run.parameters["recognizer"]} if run.parameters.get("recognizer") else {}),
                **({"cpu_transcription": True} if run.allocated_resources.get("cpu_transcription") else {}),
                "image": run.parameters.get("image"),
                "voice": run.parameters.get("voice"),
                "gpus": [int(gpu) for gpu in run.allocated_resources["gpus"]],
                "ram_mib": memory,
                **(
                    {"speech_identity": run.parameters["speech_identity"]}
                    if conversation or run.parameters.get("mode") == "mic_avatar"
                    else {}
                ),
                "seed": run.parameters["seed"],
                "permissions": ["filesystem_read", "workspace_write"],
                **self.native_budget(run),
            },
        )

    def fence_missing_dispatch(self, runner, run):
        runner.cancel_process(run.id)

    def on_inspection(self, session, run, info):
        for line in info.get("stdout", "").splitlines():
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if value.get("live_ready") is True:
                run.metadata_json = {**run.metadata_json, "live_ready": True}
            if isinstance(value.get("live_statistics"), dict):
                run.metadata_json = {**run.metadata_json, "live_statistics": value["live_statistics"]}
            if isinstance(value.get("live_failure"), dict) and isinstance(
                value["live_failure"].get("reason"), str
            ):
                from app.events import append_event

                reason = value["live_failure"]["reason"][:80]
                if run.metadata_json.get("live_failure") != reason:
                    append_event(session, run.id, "live.stream.failed", {"reason": reason})
                run.metadata_json = {**run.metadata_json, "live_failure": reason}
        if (
            not info.get("alive")
            and not info.get("completion_pending")
            and info.get("exit_code") == 75
            and run.status != "cancel_requested"
        ):
            release_run_locks(session, run.id)
            run.metadata_json = {**run.metadata_json, "process_confirmed_gone": True, "live_ready": False}
            transition(
                session,
                run,
                RunStatus.INTERRUPTED,
                event_type="run.interrupted",
                payload={"reason": "Live connection closed; start a new session to resume capture"},
            )
