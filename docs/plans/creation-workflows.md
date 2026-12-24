# Creation workflows and future distribution

## What ships in this change

Someone who wants an episode can start in **Workflows**. A returning editor can open the same episode in **Studio → Documentary series**. A link to an episode, a selected workflow card and a chat message never count as permission to publish. The documentary schedule remains opt-in.

| User intent | Entry | Responsibility |
| --- | --- | --- |
| Ask, research or give instructions | Chat | Conversation, Web, memory, attachments and tool choices |
| Find finished work | Library | Files, previews, export and lineage |
| Check station activity | Manage → Dashboard | Pending decisions, current work and hardware use. Old links to `/home` still work. |
| Make a single asset | Create | Images, Video, Audio including music, Avatars |
| Animate, talk, change the live camera or edit a recording | Avatars | Four views with the existing URLs and runtime checks |
| Start a multi-step production | Produce → Workflows | Pick a result and review a brief |
| Edit and reuse existing work | Produce → Studio | Materials for edits, Projects for shared identity, Documentary series for episodes |
| Repeat a task with explicit tools | Automate → Agents | Instructions, approvals, schedules and run history |
| Manage the station | Manage and Settings | Models, Runs, Memory, account and administrator controls |

Chat retains the desktop menu preference across navigation. Its history panel is independent. Narrow displays use a history drawer, and phones use a separate main menu. The station does not store a second copy of conversations. Existing deep links remain available and the command palette still reaches individual avatar modes.

## Contract today

The control plane owns the list in `backend/app/creation_workflows.py`. Authenticated discovery at `GET /api/creation/workflows` returns the built-in IDs and their entry surfaces. This describes installation only. A device may still need a model, hardware, a local provider, permissions or source files. The browser matches known pairs to reviewed UI and ignores unfamiliar pairs. The website demo uses the same cards with an inert data source. No remote code, license lookup, payments or new database state.

| Stable ID | Launch | Existing execution boundary |
| --- | --- | --- |
| `documentary-series` | Studio form at `/studio/series` | Episode submit, repeat and scheduler use `studio_episode` |
| `reference-spot` | Editable Chat brief | Only reference analysis in `studio.produce` uses `studio_reference` |
| `podcast-retelling` | Editable Chat brief | `podcast.adapt` → `podcast_adaptation` |
| `avatar-retelling` | Editable Chat brief | `avatar.adapt` → `avatar_adaptation` |

A shortcut carries an ID, never prompt contents, an arbitrary path or permission flags. Chat drafts and retry receipts are scoped per workflow and account. A regular unsent Chat draft survives a visit. Review inputs and enable Web yourself before using public links. A template does not force the planner to call a tool. The controller freezes the same input flags for typed and assisted requests. Dedicated adaptation tools still require local inference and exclude MCP. Reference films keep a separate binding check so an ordinary Studio production stays independent.

## Proposed separation, deferred

1. **Keep the primitives public.** Keep Chat, Web, memory, media generation, avatar animation, music, Studio editing and export, Library, scheduling infrastructure, generic agents, model management and hardware admission in the main repository. The public application must build, install, upgrade and run offline without any private artifact or account. The existing [license](../../LICENSE) and [commercial terms](../../COMMERCIAL.md) stay in effect. Free personal use, commercial permission and ownership of an optional workflow are separate decisions.
2. **Extract one coordinator first.** Pilot with podcast retelling. Move only source-to-script coordination, chapter review and assembly decisions. Keep reusable transcription, synthesis, model selection, files and safety checks in core. Extract shared code from avatar adaptation before splitting either package. Keep ordinary Studio generation independent from reference analysis. For episodes separate the editorial planner from the shared renderer and agent scheduler. Preserve executor keys, revisions and old run decoding.
3. **Define a versioned public contract.** Include a manifest with a stable ID, version, compatible core versions, entry surface, required capabilities, supported platforms, declared data access and artifact schema. Contract tests in core use a fake implementation. A future private repository tests against released core versions and builds signed, version-pinned packages. Keep private code out of the public tree, demo, build cache exports and source maps. Prior public versions remain in history.
4. **Install safely.** Start with first-party packages only. Verify signature, publisher, compatibility and integrity before activation. Run untrusted extension work out of process through a constrained job protocol. Never import arbitrary Python or JavaScript from a catalog. The control plane validates typed requests, owns Task → Run → Events → Artifacts and mediates model, network and file access. No extension gets host paths, Docker or a Host Runner socket. Test crashes, resource limits, cancellation, recovery, offline startup, upgrades, rollback and removal before advertising installation.
5. **Authorize at execution.** Resolve one server-side decision for the station, account and workflow at discovery and again at submission. Apply it to direct APIs, typed Chat, tool planning, retries, reruns, agents, MCP where supported and scheduled starts. Enforce existing permissions separately. Bind a version and decision to each admitted run. Reject new work when unavailable, keep the current cut recoverable, pause schedules with a reason, preserve existing media and allow export after uninstall. Removing the card alone provides no access control.
6. **Expose the store only after those checks pass.** Workflows becomes the installed view. A separate catalog on localune.dev can present examples, hardware requirements, network use, compatibility, publisher, price and the exact commercial rights included. Installation should open an administrator confirmation in the station. A purchase service would exchange an order for a locally verifiable entitlement. Do not send prompts, voice samples or Library files to the store. Define offline validity, refunds, device transfers and lost keys before collecting payments.

Before the first paid package, decide whether existing installations keep all four workflows, what qualifies as commercial use under the future offer, which party licenses the models and how a station shared by several users is billed. Test the public-only installation and the upgrade from the last bundled version with saved media, old links and a paused schedule. No current user loses a workflow in this refactor.
