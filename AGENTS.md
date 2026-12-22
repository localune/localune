# AI Station contributor guidance

The 2026-10-25 product decision in `docs/plans/unified-assistant-chat.md` removes
the user-facing Chat/Work split. Deliver one conversation; the orchestrator chooses
direct replies versus applicable tools/workflows. Preserve scoped permissions,
approvals, history and legacy API compatibility; do not add new mode switches.

Product priorities follow `docs/plans/agent-first-product.md` (user decision, 2026-10-15): focus on useful persistent agents with local code execution; defer standalone IDE/Coding expansion and further Cursor/Codex integration work. Reuse and preserve existing coding services, projects and records.

Read `docs/architecture.md`, `docs/security-model.md`, and `README.md` before changing execution boundaries.

- Preserve the modular monolith: Docker control plane, native user-level Host Runner, typed HTTP over a private Unix socket.
- All workloads use Task → Run → Events → Artifacts. HTTP handlers enqueue; workers execute.
- HTTP database dependencies use `scope="function"` so slow response delivery cannot retain a SQLite writer. Preserve per-batch SSE authorization and worker session lifetimes.
- Keep app-owned paths relative to the data root. Validate canonical host paths and symlink boundaries.
- Never expose arbitrary commands, Docker control, or unrestricted host mounts. Never modify external runtimes, models, drivers, or `reference/photo_pipe.py` to make tests pass.
- New schema changes require Alembic migrations. Use temporary databases and fake executors in normal tests; expensive integrations must be explicitly opted in.
- Treat unfinished adapters as unavailable until their permissions, cancellation, and recovery contracts are tested. Do not report unexecuted smoke tests as successful.
- Work on feature/fix branches. PRs target `develop`; review the full diff and pass validation before squash merging. Hosted Actions are currently manual because the user has exhausted free credits and explicitly authorized local verification instead (2026-09-28). Run `./scripts/check-all.sh` or document equivalent successful local checks for the reviewed head; do not treat actual test failures as waived. Never push directly to `main` or `master`. Never merge to `main`. Only the delegated release procedure below permits an agent to merge to `master`.
- Run `./scripts/check.sh` for backend/runner changes; frontend changes also require lint, typecheck, and a production build. Validate Compose and the Docker image when deployment files change.
- The optional owner-dispatched `macos-native-checks` and separate `macos-native-inference` workflow operations are restricted to PUBLIC repositories and fixed standard free Mac labels. Only the latter opts into its pinned public CPU model fixture; ordinary checks run no real model. They do not re-enable automatic CI or paid/private/larger runners. Native test failures remain failures; hosted native evidence does not qualify Docker Desktop, Metal inference or the consumer installer.
- The separate `macos-desktop-transport` developer operation is restricted to a fresh standard free PUBLIC Intel VM in this repository. It refuses an existing Docker installation/configuration, installs only the hash-pinned Docker Desktop prerequisite using its documented administrator/license setup, and exercises the existing disposable socket/filesystem probe. This is not a consumer setup path or permission to change the development workstation; it runs no AI model and does not qualify the full Mac installer.
- The optional `macos-native-ui-checks` operation builds stock native source in a test app and drives its windows using Apple XCTest on a standard free PUBLIC Intel host. It runs no model or Docker and changes no OS/TCC permissions. Missing UI automation access remains a failed qualification, not a skipped/pass result. This component check alone does not qualify the full installed Mac package.
- Keep startup instructions and implementation status accurate. Preserve existing work and make focused changes.
- After verifying a finished user deliverable, give it a descriptive title and mark it Final in the Library. Move the task's remaining generated drafts to Working files. Preserve user uploads, edited files, prior approved versions and unrelated work. See `docs/library.md`.
- Cleanup is part of completing every task: stop owned test helpers and remove obsolete task-owned SDK/model copies, temporary fixtures, expanded packages and build images after preserving concise verification evidence. Retain at most one reusable Windows QA VM. Check live processes, canonical paths, symlinks/hardlinks and container/configuration references first; protect installed models, user data, active/shared environments and rollback inputs. Record retained exceptions and expiry. See `docs/development-cleanup.md`.
- Under the 2026-12-19 delegation from @jahu, Codex may use the owner’s local `gh` session to approve and merge verified internal bot release PRs only. Follow `docs/release-policy.md`, including full review, validation, provenance checks before approval and merge, explicit attribution to Codex and a pinned head. External, mixed or uncertain contributions require personal review and merge by @jahu. Never bypass protection.
- Prepare `develop` → `master` PRs as `github-actions[bot]` with `gh workflow run ci.yml --ref develop -f operation=release-pr`; do not create them with the owner's CLI identity, which cannot self-approve. Review and validation precede dispatch.
- External contributions require the separately signed commercial-relicensing permission described in `CONTRIBUTING.md` before merge. A PR or DCO sign-off alone is insufficient.
