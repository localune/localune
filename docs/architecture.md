Automatic local Chat uses the `podcast.adapt` tool for an [audio retelling](podcasts.md).
Its coordinator stores chapter, transcript, script and take IDs in the Task's
Run graph. It queues transcription before writing, then synthesis, so stages
can reuse the same local model. The controller reads the coordinator's
published MP3 only. This avoids counting intermediate transcripts and WAVs
against the ordinary tool inspection limit. The export validates ordered take
ownership and speech settings and decodes the final stream before publication.

Wan S2V, FlashHead Lite and Sonic share the typed whole-recording launcher, owned
process journal and cancellation path. The historical executor key is
`sonic_whole`. The frozen recipe selects the engine, timing and step count.
FlashHead reuses the Talk animator in a separate offline process. It carries
motion and audio history across 24-frame windows, encodes the requested frames
at 25 fps without the interactive JPEG transport and muxes the source audio.
Wan reads the managed SVI engine and two immutable store objects, retains
temporal VAE state and applies bounded exposure correction before encoding.
Quality uses scaled FP8 weights. The optional Q4_K profile shares the
speech encoder and uses a separate pinned GGUF. Dense layers stay packed
until the fixed Runner kernel expands one for the current operation. Both
profiles keep a single GPU through all continuation windows.

Automatic local Chat can declare an `avatar_adaptation` outcome. The
`avatar.adapt` coordinator publishes one stage at a time in the controller
Task. Source demux, Whisper, local writing, reference-conditioned Fish speech
and whole-recording animation use separate Runs. A multi-take script uses a saved
timeline for its complete MP4. Only that export or the verified single take
can satisfy the outcome. [Using source videos](avatars.md).

The [long-video quality investigation](plans/long-video-temporal-quality.md)
keeps existing 5B native-window configuration separate from recurrent-model
qualification. Only advertised fixed window sizes enter new frozen timelines; legacy publications,
avatar windows and native process ownership remain unchanged. A successful
decode is not a claim of temporal or subject consistency.

New image edits use one public operation and a durable `image_edit` coordinator.
Its `image_edit_reason` children inspect original pixels, plan closed criteria and
observe candidate pixels without the goal, compare explicitly labeled images,
and audit review consistency using the existing owned local vision runtime.
Edits also require a separate candidate/reference technical-quality assessment,
independent of generated change criteria. Material unrequested damage blocks
publication even when the requested semantic changes pass. Quality failure may
use the same bounded correction; uncertainty cannot publish a success.
Ordinary photo Runs retain native execution and file ownership; the coordinator points to
one accepted child artifact. At most two photo attempts run from the same frozen
references/model. New conversation controllers expose only `image.edit`; old
frozen controllers, API operations, URLs and definitions remain readable.
See [unified editing](plans/unified-image-editing.md).

The existing native photo integration honors an optional operator-configured
`AI_STATION_SD_CLI` through its owned import wrapper. The original script and
model files remain external resources; a client cannot choose an executable.
Unset configuration preserves the original engine and invalid explicit
configuration refuses rather than falling back. Ordinary Run/process ownership,
source/checkpoint validation, Stop and restart inspection remain authoritative.

The [model-aware action repair](plans/model-aware-orchestrator-actions.md) keeps
complete closed tool schemas and derives image controls from the frozen selected
model/mode. Bounded rejected proposals remain private to the decision Run; safe
validation events support diagnosis. Exhausted technical planning fails while
preserving completed artifacts. Genuine ambiguity uses the existing clarification
and follow-up flow; separate requested image results require separate production
Runs from the requested sources.
Reference-write schemas expose the frozen source aliases. An omitted reference
list can reuse only unambiguous frozen inputs, in order, with a persisted binding
event; explicit choices still pass the ordinary owned-catalog provenance checks.

The next-release [open model discovery contract](plans/open-model-discovery.md)
extends existing model setup rather than adding an execution system. A source
observation may retain one pinned supported language configuration for all file
variants. Local hardware advice and later context-specific plans reuse that
snapshot; they do not download weights or query a moving base once accepted.
Public source inspections/searches are private administrator-owned Tasks/Runs, with bounded HF
metadata, immutable source observations and hardware assessments. They download
no weights and cannot activate a runtime. New single-file GGUF plans freeze a
supported architecture's publisher configuration and file identities; the existing
download/adoption lifecycle rechecks native geometry before registering them for
Chat. Native model inspection also accepts one fixed image-checkpoint profile
for already verified app-owned GGUFs. The shared bounded GGUF reader checks the
complete tensor-name/dimension signature and storage layout against the exact
qualified runtime/reference recipe, without reading tensor payloads or loading a
GPU. This structural evidence is not runtime readiness or inference qualification.
Qwen Image 2.1 source plans now compose the existing model downloader with an
optional fixed image-engine prerequisite in the same Task. The native preparation
contract accepts that Task only through its exact licensed model manifest and
RunDependency. Shared image definitions freeze a verified owned checkpoint and
engine/companion binding; the managed image executor replaces only its diffusion
mount. Ordinary workspace and assistant/agent selection reuses those definitions.
Other media checkpoint families and complete cross-capability discovery remain
required delivery steps.

The finite Sonic avatar slot inspects the actual adapted `Sonic/unet.pth`, not
an unused base SVD weight. A bounded, non-executing decoder recognizes only its
closed tensor-data ZIP format and complete graph/module-version signatures.
It binds the existing SDK and all thirteen other model inputs. The native
catalog retains per-device VRAM, physical RAM, driver and complete disk checks;
matching descriptors do not install weights or grant inference readiness.
Publisher inspection shares only the two pure metadata-parser modules with the
control-plane image, without shipping the native Runner API or inference stack.
It fetches a bounded tail/directory and at most six metadata entries through the
existing pinned public HTTPS transport. Sparse reads cannot enter tensor storage;
full native local-layout/content checks remain required after actual installation.


The same typed metadata-only verifier now accepts a fixed Wan 2.2 5B diffusion
slot. Its bounded SafeTensors reader validates complete graph and byte layout,
without Torch or payload reads. The slot binds the complete existing native
video recipe; legacy language-model admission stays GGUF-only. This primitive
provides structural evidence, not new video installation or runtime selection.

Owned-model filesystem checks are shared through a standard-library module.
The Runner maps its errors to HTTP; the offline inference child imports the pure
checks directly and never needs FastAPI/Uvicorn or the Runner's setup router.
Engine qualification gates stay in native preparation and parent dispatch.

The video discovery candidate matches one immutable SafeTensors header against
that slot before weights transfer, then composes the existing downloader and
optional owned video-engine prerequisite. License/workload consent includes the
fixed CPU-offload profile. Shared video definitions freeze an owned diffusion
object and opaque native environment; workspace, film segments and reviewed
agent/conversation media settings reuse this binding. Opening a model from its
installation starts a fresh creative workspace and preserves the explicit choice.
Native execution changes
only the diffusion source and retains existing process ownership/recovery.
Qualification status is recorded in `docs/models.md`; other formats/families are
not silently admitted by this graph.

The speech preparation catalog also declares a structural Chatterbox multilingual
v3 T3 slot. It reuses the bounded SafeTensors reader and the same typed owned-model
verification operation, with a distinct finite profile. The slot fixes the F32
graph and complete existing runtime/tokenizer/voice-encoder/decoder/conditional
recipe. This is metadata inspection only; new speech installation, binding and
selection remain separate admission stages, not inherited from a matching header.

The optional [native Linux graphics setup](plans/linux-gpu-onboarding.md)
candidate extends the trusted desktop installer with a separate OS-authenticated
fixed action. It prepares pinned toolkit inputs and preserves Docker settings,
then asks the operator to restart the OS; it never restarts/reloads Docker or
stops other workloads. A normal-user CUDA query establishes actual readiness.
Private CPU/restart choices remain outside application storage; an optional
Runner readiness hint gates new container GPU activation without hiding physical
devices. It is not a Runner/agent tool and remains opt-in pending qualification.

The [guided CPU conversation profile](plans/guided-cpu-conversation.md) reuses
the same runtime preparation, verified model store and llama.cpp lifecycle.
Explicit CPU metadata freezes its image, 4096-token Q8 context and native GGUF
RAM budget. A durable reservation survives readiness; the owned container has
no GPU request, disabled GPU visibility and equal RAM/swap limits. Native restart
reattaches the same identity. Legacy GPU requests/catalog identities and existing
shared presets are preserved; there is no implicit CPU fallback.

The [managed expressive voice profile](plans/managed-fish-setup.md) extends
the existing preparation lifecycle with one fixed Fish/Whisper recipe and two
independent offline Python environments. Their protobuf requirements conflict;
they exchange only a verified transcript and canonical owned PCM artifact.
Shared models/engine readiness use opaque identities; setup history and voice
data remain private. Normal speech and transcription Runs freeze those identities,
while explicit existing configurations retain priority. The fixed Linux profile
passed fresh browser/worker setup and complete inference, Stop/recovery, privacy
and final package checks; other platforms and audible expression acceptance
remain separate gates.

Fish directions shape model delivery; its optional speaking pace applies fixed,
pitch-preserving rates to complete EOS-checked PCM inside the same owned child.
Natural bypasses that step. The native report retains original/final sample
counts and rate, while the ordinary worker publishes the same private artifact.

The Linux desktop packaging candidate bundles a relocatable real CPython,
native Runner and compiled Docker image around the existing supervisor. Its
private configuration selects a separate data root, Compose project and exact
application image; no second application API is introduced. Installed code is
copied into a retained version directory before supervision so OS package
replacement cannot remove running native code. [Desktop contract](plans/desktop-installation.md).

Linux/WSL desktop recovery reuses that supervisor and its exclusive launcher
lock. A private native receipt, outside the mounted data directory, binds its
previous Compose containers to exact IDs/configuration/mount fingerprints and
the persistent Docker/storage namespace. A later Start can reconcile only that
verified inventory after the old supervisor has gone. Managed model containers
and native processes keep their existing ownership/recovery contracts; ordinary
worker leases decide interrupted Run handling. Legacy or modified deployments
still require inspection. This does not extend the deferred Mac launcher.

The native Mac candidate keeps a private version receipt outside container-mounted
data, binding its verified package to the data directory identity, Compose
project, accounts profile and Runner socket coordinates. A separate same-user
control query returns only package metadata and native owner identity; existing
Status/Stop responses retain their format. The Mac candidate records readiness
only after its matching API instance is ready. Changed packages/storage require
an explicit verified upgrade. The consumer prerequisite gate remains closed
until the complete Mac installation and preserving-update path is qualified.

The internal desktop image-upgrade coordinator dispatches only the verified
application image's fixed offline SQLite transaction commands. It journals owned
container identity outside mounted data, checks the configured Compose project
has shut down, and fences startup before dispatch. Publication activates a
`starting` target version receipt before removing that fence; failed/uncertain
requests retain their records and original database. No ordinary workload gains
Docker authority, and the complete Mac installer remains gated.

The [Mac delivery contract](plans/macos-consumer-installation.md) retains the same
control plane and private native bridge. Native ownership, installed Python,
AppKit presentation and application-bundle entry have passed ARM/Intel component
checks. Read-only Docker Desktop discovery uses its fixed local context and
installed application CLI; the transport experiment can test the chosen data
filesystem with a separate disposable mount. Full Docker Desktop transport,
guided model setup, Metal, preserving updates/removal and signing acceptance remain
required before the launcher admits Mac consumer operation.

The actual Intel Docker Desktop experiment starts its Linux engine but rejects
the shared native Unix socket with `EOPNOTSUPP`. The
[Mac connection contract](plans/macos-runner-transport.md) preserves typed HTTP
and private Unix sockets at both ends through an authenticated local TLS leg and
an optional connection process in the same application image. This alternative
stays unavailable until actual transport, ownership, shutdown and full consumer
checks pass; Linux/WSL retain the existing direct socket.

Actual Intel qualification also finds missing SQLite writer exclusion on its
shared host folder, with the original writer verified live. The tested Mac
candidate therefore keeps native-shared artifacts/models but places the control
plane DB on project-owned local Docker storage at `/data/db`. The same stronger
WAL/locking/integrity/restart test passes there. Full admission still requires
the supervisor, preserving image upgrades, explicit consistent backup/export and
data-preserving removal to use the attested DB volume. Linux/WSL storage is
unchanged; copying only a Mac host folder must not be presented as a full backup.

The persistent native storage owner binds a private receipt to that installation
and Docker daemon, verifies exact local-volume identity and preserves it across
owner restarts. Its fixed image command initializes only a new empty volume;
ordinary-user inspection reads a root-owned binding marker without opening
SQLite. The host `db` path remains an empty owned mountpoint. This supplies the
storage lifecycle primitive. Fixed offline upgrade commands now mount the same
attested volume at `/data/db`; native activation compares a read-only image
fingerprint with the acknowledged publication or original abort state. It never
opens the VM database with native SQLite. Version namespaces now also bind the
private ready volume identity, including its daemon, without mutable reader
journals. First-version publication requires the fixed image to prove that the
volume contains only its binding marker. The native candidate imports the image,
qualifies its private authenticated connection/local-volume filesystem, and
prepares persistent storage before publishing that first version. Its child
rechecks the package, ready storage, version receipt and absence of foreign
volume references; Compose receives only the attested volume and exact image.
Consistent export/restore and actual complete consumer qualification remain required
before Mac consumer admission.

The fixed native database-export primitive mounts that VM volume read-only and
one new private installer output folder outside application data. It clones main
and committed WAL bytes before opening SQLite, then publishes an integrity-checked
standalone database and source/image/hash receipt. Native code hashes the exported
file but never opens the VM database with SQLite. Lost helper acknowledgements
resume the same owned operation; cancellation preserves partial output and never
replays that identity. This is the database component of the planned consistent
backup, not a completed files export/restore feature or an enabled consumer path.

The [native full-export coordinator](plans/desktop-snapshots.md) now binds that
database to retained files, private configuration and installation provenance.
It holds the existing desktop/launcher locks, checks native and container file
clients, and fences ordinary startup until completion or explicit cancellation.
Interrupted copies and database reader acknowledgements resume the same backup;
standalone verification does not need the original source. Restoring that full
backup and presenting the complete native consumer flow remain required before
Mac admission. Historical receipts never become target execution authority.

The fixed image-local restoration candidate reuses the existing pure offline
account recovery helpers. It stages/migrates a verified standalone backup and
retains raw current main/WAL bytes on the attested volume. Current account/MFA
authority survives; sessions and autonomous execution do not resume. An explicit
named administrator reset uses a separate private file when authority is
unreadable. Durable prepare/publish/abort/status receipts support interruption
without native SQL or a new HTTP/agent capability. Native fixed dispatch reuses
the storage owner's strict helper journal and inspection, caching completion
before removal. Stop covers only owned preparation and requires subsequent
inspection; publication is resumed instead of blindly rolled back. The native
full-restore coordinator now joins it to staged retained files, preserves originals
and newer MFA key files, and fences startup until files and DB agree.
Restore normalizes verified `models/store/<sha256>` objects back to owner-only
read access (and execute when recorded), so model and SDK integrity checks still
admit them. Their content hash must match the name. Export copies remain private
writable copies; ordinary restored documents remain writable. Existing snapshot
formats remain readable, with no new execution authority.
Credential conflicts require explicit review. Package/runtime/volume receipts are not
restored as execution authority. The native menu candidate now presents ordinary
backup/restore, progress, credential conflict review and interruption continuation
over those same coordinators. Exceptional administrator recovery now has secure
native fields and explicit MFA/account-reset consent, using the existing private
authority input and shared pure credential rules. Failed restarts can reach
recovery without a live web/control instance, retaining their unready receipt;
fresh unqualified installations cannot adopt that recovery authority. The actual
complete Mac consumer journey remains unfinished.

Native Darwin telemetry now has a read-only platform branch for public Mach CPU
counters, physical RAM and current swap. Available RAM estimates the disjoint
free and inactive page queues, with both components reported; speculative pages
are already part of free and are not counted twice. Compressed/purgeable counts
are not added. This is an estimate, not dedicated GPU memory or a hard allocation
limit. Missing values remain unknown. This supplies observations for the Mac
installer work; it does not enable that installer, Metal, native execution or
Linux-style memory enforcement. Linux telemetry remains unchanged.

Darwin hardware snapshots also expose a separate bounded Metal device inventory.
The native observer runs in a fixed isolated child; failed inspection stays
unavailable and optional unknown properties stay null. Registry identity and the
actual unified-memory flag distinguish devices without inventing dedicated VRAM.
Recommended working-set bytes are advisory, separate from RAM/free memory and
the CUDA GPU list. The b12032 native model loader additionally requires
SIMD-group reduction support via the Apple7 or Metal3 GPU family. A virtual
Metal device can accept all layers and keep nearly all weights on the CPU.
Unknown or unsupported families block Metal admission before dispatch.
This supplies facts for native model admission and grants no
Metal workload/readiness capability before actual runtime/platform qualification.

The Darwin process adapter subclasses the existing ProcessManager
at its boot, identity, liveness and launch boundaries. Journal publication,
idempotency, reaping, cancellation and deadline handling remain shared. A native
exec barrier keeps payload code stopped until ownership is durably recorded;
Darwin start identities have a distinct journal format. The normal Runner now
selects this adapter on Darwin and retains the original manager on Linux. An
application-wide dependency admits qualified Mac health, read-only hardware,
owned process inspection/Stop and fixed native SDK preparation operations.
The [managed native SDK flow](plans/macos-managed-llama.md) reuses runtime setup
Tasks/Runs, verified downloads and the owned environment controller, with opaque
shared environment references and private preparation receipts. The existing typed
llama.cpp routes also accept explicit native CPU model
coordinates and resolve the opaque SDK identity privately. They reuse the same
process owner, readiness/completion proxy, startup watchdog and durable Stop.
Native model sockets remain outside the container-mounted Runner socket; shared
model children outlive Runner replacement just as Linux model containers do.
Other typed operations, including later included routers, remain unavailable
before their own native qualification. Installed native CPU inference is qualified
on ARM and Intel; Linux media recipes and the consumer Mac launcher remain gated.
Native model inspection verifies only owned GGUF/context and the opaque SDK.
Existing model load/install Runs preserve that environment reference, freeze
startup deadlines and reserve RAM through readiness until confirmed Stop.
Member-initiated automatic model loads validate relative model source coordinates;
shared model readiness does not expose the initiating account's private history.

An internal native llama.cpp lifecycle candidate composes that manager with the
verified Mac SDK, owned GGUF/cache inspection and the existing completion proxy.
Its durable dispatch/Stop journal, startup watchdog, explicit CPU/single-unified-
Metal admission and private native inference socket preserve the shared execution
boundary. Admission reports estimated RAM without a hard/no-swap promise. Shared
model output is suppressed at process creation so loader-owned logs cannot retain
other users' conversation content. Existing executors retain normal log capture.
The public typed adapter uses this lifecycle for native CPU models. Metal remains
an internal candidate; [complete platform/package acceptance](plans/macos-consumer-installation.md)
is still required before consumer Mac startup.

Mac packaging now has a portable build-time Python layer with separately pinned
standalone interpreters and native wheels for ARM/Intel. It reuses immutable input
verification, safe extraction and the existing package file inventory; cross-target
installation stays offline and executes no target Mac code. Binary architecture/OS
checks and complete output receipts prepare dependencies for the future consumer
bundle. This helper is not selected by the application, Runner or agents and does
not enable an installer or qualify actual native imports/consumer operation.

The desktop owner can supervise in the background without keeping a window
open. A private same-OS-user control socket supports only status and
instance-bound Stop; the existing supervisor remains responsible for shutdown.
It is outside the HTTP application and its container data mount. This adds no
workload executor, native Runner endpoint or login/reboot service.

Guided local runtime preparation now reuses owned Tasks/Runs, a native immutable
operation journal and a bounded child over the local Docker Unix API. The child
streams only one reviewed image digest, records actual layer progress and verifies
its source/platform before a private receipt is published. Worker lease recovery
reattaches that operation; revoked-owner cleanup has separate trusted cancellation
coordination. [Setup contracts](plans/guided-model-installation.md).

Guided conversation-model setup uses the [reviewed installation catalog](plans/guided-model-installation.md), ordinary owned download Tasks/Runs and private JSON receipts. Migration 0042 adds an exclusive app-data-relative ModelFile coordinate alongside existing external host paths. Workers stream and hash pinned public weights; the native Runner inspects only fixed immutable references before the existing llama.cpp adapter loads them. Models remain shared infrastructure; download histories remain account scoped.

Reviewed [speech companion bundles](plans/managed-speech-setup.md) reuse that
immutable store and normal worker queue for multiple files. Whole-bundle
publication creates shared ModelFile observations and a private receipt only
after every object verifies. This file-preparation operation does not install
Python dependencies, activate a model definition or claim speech readiness.

The [managed video environment](plans/managed-video-setup.md) reuses verified
downloads, the shared offline preparation lifecycle and the existing headless Wan
executor. Each generation freezes an opaque shared environment identity; its
private native mapping is published before activation and never exposes another
account's setup Run. Image animation and whole-film continuation use the same
profile. CPU composition uses that exact environment and a separate four-GiB
reservation; explicit Resume retains verified segments. Existing external video
configuration, including incomplete settings, keeps priority. No ComfyUI server,
custom-node service or second execution engine is introduced.

The [managed music environment](plans/managed-music-setup.md) reuses verified
downloads, the owned offline preparation lifecycle and the existing ACE-Step
executor. A fixed recipe owns independent Python/SDK/dependencies and exact
immutable model links. Ordinary music Runs freeze that runtime observation,
eligible GPUs, deadline and CPU-offload RAM budget. Existing explicit music
settings keep priority. Models are shared; setup histories, lyrics and results
remain private. This qualifies one Linux NVIDIA profile, not other platforms.

The [managed speech environment](plans/managed-speech-setup.md#qualified-managed-speech-flow)
uses the existing runtime-preparation API/supervisor and a fixed typed native
journal. Its normal worker verifies the pinned SDK, dependency, interpreter and
model inputs before offline assembly in an owned memory scope. The guided card
restores private history/progress and supports Stop/Resume. Successful adoption
makes the exact prepared recipe available to ordinary Audio Runs; existing
explicit external speech settings retain priority. Each environment owns its
Python and stdlib independently of application versions. Model files are shared;
preparation receipts, voice recordings and generated speech remain account scoped.

The [managed image profile](plans/managed-image-setup.md#qualified-managed-image-flow)
uses the same runtime-preparation Tasks, verified downloads and native OCI
supervisor for five fixed model companions. Its guided card restores private
history/progress and supports Stop/Resume. Ordinary PhotoExecutor Runs freeze
sources, prompt, seed, resource bundle and deadline; a typed native controller
owns the exact container independently of the Runner process. Missing dispatch
requires a durable Stop fence before reservations are released. Generate, Edit,
one/multiple-reference Recompose, Upscale and restart/Stop passed real separate
API/worker/native qualification with compiled desktop/mobile UI. Existing explicit
photo configuration, including incomplete settings, retains priority. This fixed
Linux NVIDIA profile does not qualify other hardware or consumer installers.

Conversation film sound reuses the [synchronized-sound graph](plans/synchronized-sound.md#conversation-delivery): an owned existing-film selection or an explicitly
requested new Wan film feeds ordinary effects and preview/timeline Runs. A small
container coordinator waits for the verified final film before publishing sound;
no second native API or execution engine is added. The original film, WAV and
saved editable mix retain their ownership and immutable source lineage.

The [next-release contract](plans/next-release-0.1.md), owner direction
2026-10-29, plans private accounts and shared machine resources, persistent
creative sessions, local prompt/search preparation, expressive sound/editing and
guided cross-platform installation. It preserves the existing execution engine.

The optional [MMAudio effects adapter](plans/synchronized-sound.md) uses ordinary
audio.effects Runs and a separate owned CPU preview Run. It freezes an owned
video's timing/content and the pinned runtime observation, reserves one GPU and
load RAM, and publishes a separate WAV plus a source-linked film preview. A fixed
native wrapper samples the complete frame timeline into overlapping eight-second
contexts; exact absolute sample endpoints prevent cumulative drift. Audio's saved
Sound effects workspace reuses private creative history through preserving
migration 0040. It does not introduce another execution engine.

The [account services](accounts.md), qualified and deployed after PR #512, provide
private ownership, username/password/device sessions, optional TOTP, administrator
management/inspection and owner-bound workers and browser state. Shared physical
models/resources do not share user content. `AI_STATION_ACCESS_PROFILE=accounts`
is explicit and cannot revert to operator access after activation.

The creative-workspace candidate adds owner-scoped sessions and append-only turns
through migration 0039. One atomic submission uses the existing typed generator
builder, ordinary Task/Run and an idempotent receipt; no new executor is introduced.
Its generation/draft/history API and five workspace UIs reuse the existing typed
generators, including full-film and whole-recording MediaJobs. Drafts, variations,
Task-wide Stop and explicit administrator inspection share the existing private
account boundaries. See [workspace contracts](creative-workspaces.md). Production
rollout remains separate from qualification.

The [structural edit selector](plans/structural-image-edits.md) is an opt-in typed
model resolution before ordinary image enqueue. A read-only owner-scoped preview
uses bounded deterministic intent and personal defaults; no inference or native
I/O runs there. The selected checkpoint/profile and reason are frozen with the
Run. Retry never re-routes old work, explicit models remain authoritative, and
legacy request serialization is unchanged when Auto is absent.

Optional [speech delivery controls](plans/expressive-speech.md) use the inspected
configured CLI's existing expression, guidance and sampling arguments. A worker
freezes the supported CLI hash; native dispatch rechecks it and passes the same
bounded values to every chunk. Standard speech retains its original identity.

The optional Fish S2 Pro adapter uses the same speech pipeline, with an ordinary
offline transcription prerequisite for a voice reference. A checked same-owner
transcript may be reused; requested TTS words are never treated as recognized
speech. The frozen source/weight/wrapper observation, direction and pace follow
each Run. The worker reserves two compatible GPUs and load RAM; a fixed native
child owns the zero-swap scope, complete EOS-checked chunks and final WAV.
Audio and reviewed media agents share model/direction controls and private
creative history. No model service, new execution engine or schema is introduced.
An explicit Fish generated-voice request omits the recording/ASR prerequisite;
reference voice remains the legacy default. The choice is frozen in the same Run
and native receipt, with unchanged permissions, dual-GPU/RAM and Stop contracts.

The [optional prompt enhancement](plans/local-prompt-enhancement.md) extends the
existing local translation preparation/apply executors. Fixed generator/operation
templates, original/effective receipts, same-owner source bindings and normal
dependencies cover images, Wan, ACE-Step and Echo motion prompts. Deferred speech
and agent sources are frozen before preparation; narration/lyrics remain exact.
No additional execution engine, permission, native endpoint or migration is added.

The [common generation-progress implementation](plans/generation-progress.md) projects
measured sampler/chunk observations and owner-scoped comparable-job timing through
the existing Run DTO and MediaJob views. Counters cannot publish artifacts or
change execution state. Queue, preparation, generation and final checks remain
distinct; no new executor, permission or schema is introduced.

The [whole-recording avatar plan](plans/whole-recording-avatars.md) evaluates a
stable global-generation profile after the owner-reported Echo eye deformation.
The optional configured Sonic adapter uses one version-two media plan and one
whole-recording Run, with optional preceding speech preparation. It shares owned
process inspection, resource admission, cancellation, leases and explicit resume
with other workloads. The UI and reviewed agents freeze its recipe and sources;
progress reports real global diffusion windows. It stays disabled by default.
Production defaults and full-resolution long-recording qualification remain
separate rollout gates; a native experiment does not establish quality.

The [Echo portrait continuation candidate](plans/echo-continuation-quality.md)
freezes an appearance recipe and source/model observation in new full-avatar
plans and agent workflow snapshots. Old plans retain legacy behavior; a resumed
job never follows a new recommendation. The private typed Runner verifies the
observation before dispatch and model import. Qualification and rollout remain
separate gates.

[Complete long speech](plans/complete-long-speech.md) keeps bounded text chunks
inside one owned Chatterbox Run. A fixed native wrapper calls the configured
offline CLI sequentially and publishes only the complete PCM output; the original
installed runtime/script and short-text dispatch remain unchanged.

The [fixed Wan APG candidate](plans/wan-continuation-quality.md) binds a built-in
guidance recipe and installed-source observation to new continuation plans.
Native execution rechecks the snapshot; legacy plans retain their identities.
No caller-supplied node, graph, command or model path is introduced. Full-film
qualification and rollout remain separate gates.

Current conversation contract: one assistant interface, with no Chat/Work
selector or replacement execution-mode choice. The orchestrator routes each
prompt to a direct response, permitted tools or an applicable workflow. Routing
never grants permissions; sensitive actions retain their existing approvals.
Specialist workspaces remain available. This decision overrides older two-mode
descriptions below. See the [single-assistant plan](plans/unified-assistant-chat.md).

The [Wan continuation candidate](plans/wan-continuation-quality.md) freezes a
capability-selected conditioning strategy with each new video plan and its Runs.
Last-frame anchoring uses the existing owned clip, private typed Runner and
exact-duration composition. Legacy plans retain their original conditioning on
resume; historical records are not rewritten. Qualification and rollout remain
separate from implementation.

Data-agent notification criteria run as a separate durable, source-bound child after the verified Python result. Model/check failures leave analysis successful and never replay Python. Existing ordinary report checks retain their inline lifecycle. [Contracts](plans/data-result-alerts.md).

Ordinary research reports may carry a reviewed success criterion. A tools-free,
source-bound local check runs within the original report Run/deadline, comparing
the previous verified report with identical settings. Suppression retains the
report and gates both notices and separately reviewed email. Empty policy defaults
retain existing identities. [Contract and acceptance](plans/agent-report-alerts.md).

In Work, default Web availability no longer consumes action routing. Known
non-research actions omit that preference before enqueue; ambiguous instructions
use the existing selected-model planner. Explicit queries/rendering retain their
scope checks. Planner history uses plain saved user text, excluding expanded
attachments. [Routing contract](plans/work-default-web-routing.md).

Settings → Access → **Access from anywhere** provides explicit private-access
installation, Tailscale sign-in/HTTPS approval, an exact private address and owned
Disable. It uses ordinary Tasks/Runs and an isolated native userspace service;
account keys stay outside Docker and agent filesystem roots. Local qualification
is complete; actual account enrollment and phone-outside-LAN acceptance remain
operator steps. [Setup and evidence](plans/private-tailnet-access.md).

A completed analysis can expose **Use result file** and explicit follow-ups such
as “Sort this result file”. These use the complete inspected CSV/XLSX output;
ordinary input-file references retain their original source. See
[result continuation contracts](plans/data-result-file-continuations.md).

Natural data-file follow-ups can reuse the exact inspected files or offline
captures of a completed conversation-linked data agent. The new task has its own
workspace and budget; the agent is not rerun. See
[agent data continuations](plans/conversation-agent-data-actions.md).

Explicit image follow-ups can select a completed linked agent image. The source
is checked on Send and through the existing frozen-input dispatch guard; unfinished
or ambiguous results do not fall back to an older image.
[Agent image actions](plans/conversation-agent-image-actions.md).

Conversation follow-ups reuse saved data answers and coding reviews with verified
source bytes. Media references describe published metadata and explicitly do not
claim content inspection. No new execution or tools are granted.
[Result families](plans/conversation-agent-result-families.md).

Agent execution status follows actual generation stages, with email approval and
transport shown separately. Graph publication alone is not a successful result;
verified bounded repairs preserve their history. [Outcome contracts](plans/agent-workflow-outcomes.md).

Conversation **Run now** buttons queue a durable, exact-card agent action and
retain its execution in chat history. The pending composer and saved Chat mode
remain intact; retries reuse the receipt. Stop follows only the verified owned
background workflow. [Conversation buttons](plans/conversation-agent-run-button.md).

Follow-up Chat/Work replies can quote a completed conversation-linked agent
report with verified bytes, bounded context and visible source provenance.
Unfinished or unavailable reports are identified explicitly; reading a result
does not start another agent or grant tools.
See [agent report context](plans/conversation-agent-results.md).

Work can operate the last agent created in the conversation: **Run this agent**,
**Pause this agent** (future runs) and **Stop this agent** (current execution).
Existing review/enable, approvals, permissions and Task-wide Stop remain in force.
The background execution does not block further conversation.
See [conversation agent controls](plans/conversation-agent-control.md).

Saved HTTP connections can be explicitly attached to agents as **Connected API**.
The saved target revision, server-only credentials, bounded capture and normal
Stop/permission contracts reuse the existing worker. Local Python receives only
verified captured data. See [saved API sources](plans/agent-http-connectors.md).

[Agent result email](plans/agent-report-email.md) publishes a distinct ordinary
email.send child from a verified final agent result. It reuses SMTP connectors,
EmailDelivery, Task serialization and approvals; generation and delivery have
separate outcomes. Optional JSON policy preserves legacy definition identities
and does not add a schema column or a native execution boundary.

[Optional bounded avatar loading](plans/echo-memory-loading.md) reuses the
existing native ProcessManager, fixed private 11-GiB/zero-swap scope and ordinary
media Task graph. Complete existing weights retain full precision; no upstream
files or public command/memory controls are added. Default native arguments are unchanged; new Standard jobs reserve the observed
loader requirement before launch.

> Optional profile: [fixed Wan memory profiles](plans/wan-memory-profile.md) reuse the same native process manager, worker reservations and motion artifacts. The optional profile is disabled by default and requires local qualification; no new execution service is introduced.

[One bounded local-agent correction](plans/agent-validation-repair.md) reuses
the existing validation-repair engine when saved automatic project checks are
enabled. The original deadline, commands, source scope and failed history remain.

[Reviewed research before local agent code](plans/agent-research-coding.md)
reuses the existing source-bound context handoff, public tools and isolated
workspace. One reviewed definition and deadline bind every child.

[Persistent scene-video output](plans/agent-motion-generation.md) reuses the
existing long-media planner, segments and CPU composition on the agent Task.
Reviewed sources and one absolute deadline cover every stage. Only the final
verified film produces the ready notice.
[Whole-avatar agent output](plans/agent-motion-generation.md) additionally reuses
the existing speech/planner/window pipeline with reviewed portrait/audio sources.
Generated speech is bound to its actual owned Artifact before animation. No
additional agent execution engine or model download is introduced.

# Architecture

The experimental [Live identity workspace](plans/live-identity.md) uses
one owned session Run with browser capture, bounded bidirectional media and a
private native inference process. Engine qualification, authenticated transport,
resource ownership, cancellation and recovery gate availability. Ordinary SSE
and existing media workflows remain unchanged.

Live also exposes an explicit animated-reference-portrait mode. Its pinned
LivePortrait extension freezes a qualified base Live environment and adds only
its model/source objects, sharing the existing prepared Python and separate voice
child. It renders reference appearance from camera motion; webcam pixels are not
composited into its output. Mode and opaque runtime identity are frozen on each
ordinary session Run. The face-swap default and old saved requests remain valid.

The Video Swap workspace queues a private `video.swap` Task through
`/api/video-swap/runs`. A client request UUID identifies retries of the same
input set. The `video_swap` worker claims an ordinary video Run, revalidates
the owned inputs, reserves one eligible GPU and 12 GiB RAM and dispatches a
closed request through the private Host Runner socket. The native job runs
optional Seed-VC conversion and face replacement sequentially, with separate
engine processes. Four interleaved model passes fill a 256-pixel aligned patch.
PyAV uses source presentation times and muxes the result into H.264/AAC MP4.
The worker registers the checked output and marks it synthetic. Progress uses
Run metadata. A lost worker resumes process inspection with the original locks.
A missing dispatch is fenced before release, just like Live.

The [long-video investigation](plans/long-video-temporal-quality.md) now includes
qualified fixed SVI Pro context primitives, separate from the 5B adapter.
They preserve the original anchor and one preceding motion latent, validate the
16-channel checkpoint identity, and map the complete fixed Pro adapter against
logical GGUF weight geometry. Typed native dispatch and a shared-worker adapter
retain native qualification and readiness checks. The fixed `/v1/setup/svi` protocol and the existing
administrator-owned runtime preparation Tasks reuse verified downloads, offline
assembly, immutable process journals, Stop and lease recovery. Activation and new
installation use the same qualified native profile; no caller can
choose a graph, command, dependency or model path. Successful setup registers one
shared six-component model binding without a private setup Run identity; workload
consent is separate from license acceptance. CPU composition resolves the exact
SVI engine in parent and child. Actual owned preparation has passed in an
isolated qualification root. Model-aware public dispatch now shares the existing
short/long film services: 15-fps timelines retain complete 81-frame samples,
four-frame motion continuation within a scene and explicit resets at scene cuts.
Resume invalidates a dependent chain when its video or latent checkpoint is lost,
then binds new producers while reusing independent completed scenes. Translation
binds the original image and frozen recipe; a derived motion binding cannot
invalidate its approved text. Workspace/agent/Studio model selection preserves
the actual recipe and required anchor. Sound/editor contracts retain native
15-fps timing instead of silently changing it to 24 fps. Actual Linux inference,
multiple-seed portrait/nonhuman footage and complete local checks now qualify
this fixed profile, with documented model limits. Preserving production setup
and rollout are separate from that qualification. The common model-install Run can recheck the complete SVI metadata/engine
binding with claim fencing and Stop, without misclassifying its GGUF as an LLM.

Creative Studio development follows [the creative production contract](plans/creative-studio.md).
CreativeProject is an account-owned brand/editorial identity, separate from the
Git Project registry. Existing CreativeSessions may belong to it; historical
generation Tasks/Runs retain the exact project version as immutable context.
Saving identity or membership grants no execution, network or filesystem tools.
The initial registry does not itself render reels or apply editorial text to
legacy image/video prompts. Structured material planning and the qualified
Hyperframes executor are the subsequent delivery gates.

Entry-point revision (2026-10-25): one assistant conversation replaces
the user-facing Chat/Work switch. The orchestrator selects direct response or
existing capabilities while scoped permissions and approvals remain explicit.
Legacy history/API compatibility stays intact. [Plan](plans/unified-assistant-chat.md).

Video/music translation reuses the image preparation/apply executors and existing
local runtime lifecycle. Same-Task identical film prompts share preparation;
all preparations and reviews gate all segments. Ordinary Resume retains verified
effective text; explicit retranslation uses the frozen earlier policy.
[Contracts and qualification](plans/media-language-workflows.md).

Optional image prompt translation gates an ordinary media Run on local
preparation and optional reviewed-apply children. Shared model startup/eviction,
Run dependencies, approvals and verified Artifacts preserve the existing worker
and native boundaries. [Implementation and qualification](plans/media-prompt-translation-implementation.md).

Composer dictation reuses native CPU transcription and normal Library artifacts.
Direct submissions can carry an idempotent Task receipt; recording inserts only
editable draft text and never executes a conversation turn.
[Contracts](plans/prompt-translation-and-dictation.md#dictation-implementation-contract).

Managed semantic memory uses the existing container executor, not a new service.
A fixed ONNX CPU child owns one ordinary Run; app-owned pinned files, explicit
preparation consent, revision/content guards and parent-death/Stop contracts keep
inference offline and independent of native GPU models.
[Lifecycle](plans/memory-embeddings-readiness.md).

Permanent Library deletion uses an explicitly approved container-side
`artifact_purge` Run. It removes only app-owned bytes and preserves provenance
tombstones; native Host Runner authority is not expanded. The exact selection,
progress and recovery policy are documented in the
[Library deletion contract](plans/library-permanent-deletion.md).

The [Krea 2 image backend plan](plans/krea2-lustify-images.md) extends existing
host-media execution and the model registry. Pinned native runtime code stays
outside control-plane data mounts; fixed per-Run graphs preserve typed access,
resource ownership and artifact lineage. Per-operation model defaults and frozen
checkpoint snapshots reuse ModelDefinition/Settings and the existing photo/media
executor. Real GPU qualification is recorded in the plan; release gates and preview
deployment are tracked separately.

Instruction-only Edit/Recompose reuses the fixed native photo wrapper and the
existing Task/Run lifecycle. Profile names are typed; only constants in the owned
pipeline import change. No external script/model modifications or new execution
boundary. [Contracts](image-workflows.md#instruction-only-editing).

Generated data email attachments reuse the existing final-result/email Run graph,
approval hash and conservative SMTP journal. Frozen selected formats require actual
verified exports; original uploads and scripts are excluded. Empty selections
preserve legacy identity. See [data attachments](plans/agent-data-email-attachments.md).

Conversation file creation freezes bounded earlier plain text on the current
message and Run. Source ownership/hashes gate execution; quoted text grants no
tools, attachment reads or networking. See [creation context](plans/file-creation-conversation-context.md).

Explicit file creation reuses the existing local Python/data graph with zero
input files. Its frozen operation and ordinary output inspection bind later reuse.
See [local file creation](plans/local-file-creation.md).

Conversation Data analysis can explicitly select rendered public URLs. The same
Browser/source/Python graph runs without a persistent Agent, on the existing
conversation Task. See [direct rendered data](plans/conversation-rendered-data.md).

Rendered research reuses the native Browser Run before the existing local-agent
context handoff and isolated code/Python chain. No additional execution engine.
See [rendered research](plans/agent-rendered-research.md).

[Dependency-bound model restoration](plans/dependent-consumer-eviction.md) uses
an ordinary database-only preparation Run. Existing dependencies gate future
consumers across owned stop, media and normal model load, preserving the current
worker/Runner boundary and atomic claim semantics.

[Approved optional Python outputs](plans/python-optional-outputs.md) extend the
existing typed request with a frozen allowlist. Required files remain mandatory;
only present approved extras pass through the owned report and existing export
validation. Native/image feature negotiation and legacy request identity are
preserved. There is no new executor, permission or schema migration.

[Generated analysis files](plans/data-output-files.md) extend the existing
Python request's fixed expected-output list. The model declares only supported
optional names; controller and worker bind the declaration to its source Run.
The result worker checks all exports before creating usable Artifacts. No new
executor, filesystem grant or database schema is introduced.

Image follow-ups also resolve the exact uploaded input of a completed local Vision
inspection. Portable source snapshots bind the user message, orchestration, Vision
child and description artifact; source bytes are checked before reuse. The existing
media children execute the next command. See [image conversations](plans/conversation-images.md).

[Ordinary image attachments](plans/conversation-images.md) reuse stored image IDs,
local Vision and the existing PhotoPipe reference operations. Chat's image-to-Vision
fallback skips unused text-provider/model preparation; Work can retain its normal
selected-model planner. A shared conversation upload mutation preserves partial
batch success and errors across data/image control changes. No new execution engine.

[Conversation CSV/Excel analysis](plans/conversation-data.md) composes the existing
project factory, data workflow, local code generation and offline Python executor
on one conversation Task. A pure definition configures the shared pipeline without
creating a persistent Agent. Frozen user/file scope, private workspace ownership
and one absolute deadline bind every child. The results projection retains
verified repair history without exposing the internal project as a Coding action.

[Spoken agent output](plans/agent-speech-generation.md) reuses the existing
Chatterbox executor and reviewed Library voice references.
Shared scopes, prepared text and owned deadlines use the same media-agent chain;
editor and execution contracts are deployed and real goal-based Polish speech
is qualified; see the linked evidence.

[Persistent media agents](plans/agent-media-generation.md) compose reviewed research,
bounded creative preparation and existing image/music children on one Task.
Fixed descriptions skip text inference. Saved scopes, source hashes and native
owned deadlines remain inspectable; natural drafts stay disabled for review.
Release qualification is tracked separately in that plan.

[Local music](plans/local-music-generation.md) is being added through the shared
media Run/Host Runner boundary. A pinned, explicit model installer is separate
from inference; installing its weights alone does not enable the capability.
[Conversation dispatch](plans/conversational-music.md) reuses that same media
child on a Chat/Work Task without text inference or a second execution engine.

[Research source reading](agent-search-pages.md) composes existing public-search
and HTTP GET steps with a source-bound optional agent tool. The worker verifies
the same-workflow search artifact before selecting at most three public targets;
reporting, deadlines, Stop and artifacts reuse existing infrastructure.

[AI-assisted agent drafting](plans/assisted-agent-drafts.md) uses one local
preparation executor from Agents and as a Work child Run. The HTTP API only
enqueues; model admission, leases, Stop and artifacts reuse existing services.
A validated definition, its JSON artifact and terminal Run publish atomically,
always disabled. Existing quick drafting remains explicit and compatible.

[One-send visual website questions](plans/chat-website-design.md) compose a single
current user URL/design request and Web selection with the existing Browser and
local Vision actions. The advanced rendering option is unnecessary for this route.
Exact search queries and text-only overrides retain their authority. Page content,
quotes and Web alone without a visual request cannot grant Browser or model
management. The capture is bound to its successful orchestration origin before
pixel analysis. No initial text-model inference, new executor or network grant to
Vision is added.

[Rendered page reading in Chat](plans/chat-page-reading.md) composes the existing
native Browser child and queued Chat completion through RunDependency on one
Task. URL scope is an explicit one-turn Web option; source JSON/screenshots,
hash-checked follow-ups and targeted Stop reuse existing ownership and artifacts.
The text reader receives captured text. [Explicit screenshot design analysis](plans/page-screenshot-vision.md)
composes the existing local Vision action with a verified saved capture. Its
Markdown artifact binds the selected PNG and page JSON; follow-ups can reuse the
attributed pixel observation without a new browser or inference engine.

[Natural image continuations](plans/conversational-graphics.md) reuse verified
page observations in the existing image-brief/photo chain. Image references and
selected media actions treat ordinary Web as availability, while exact research
scope remains explicit. Request receipts and conversation preferences are preserved;
there is no new executor, schema or execution boundary.

[Deterministic price observations](agent-market-watch.md) and scoped SMTP alert
delivery are deployed (#340, #342, #343). Fixed public source reads, comparisons,
in-app notices, reports and mail use existing Tasks, workers, child Runs and
Artifacts. Explicit activation grants bind automatic mail; Task-wide Stop covers
all published submissions. There is no model-based pricing or new execution
service. [Stock data](plans/stock-price-agents.md) is an optional account-based
integration deployed in #344; no real account read has been verified. Ordinary
stock-research requests instead draft existing public search/page tools with the
selected local model. A saved public query or URL is reviewed before activation;
the full private goal is never automatically submitted to a search engine.

[Reviewed agent build preferences](agent-website-build-policy.md) extend the
existing owned-workspace setup with frozen dependency/check automation. The flags
apply only when creating a private Local agent project; an existing linked
project's saved policy remains authoritative. They add no execution boundary.

[Offline website preview](agent-site-preview.md) runs frozen successful static
builds in a CPU-only, network-disabled native-owned Chromium container. It uses
separate inspection Tasks and child action Runs, immutable PNG artifacts and
confirmed cleanup before releasing resource holds. The UI never executes generated
site JavaScript in the authenticated control-plane origin. Release qualification
is recorded separately from implementation.

Agent details separate a results-first [workspace](agent-workspace.md) from saved settings. Run now keeps progress and results on the agent; code-capable agents reuse the existing Task conversation for inline review and follow-ups. Legacy task URLs remain available.

[Isolated Python execution](agent-python-execution.md) adds a typed, explicitly
permissioned container executor behind the native Runner. It snapshots approved
worktree code and input artifacts, uses no host-writable mounts or networking,
and returns bounded verified output artifacts. Agent workflow/UI wiring remains
separate acceptance; this executor alone does not enable spreadsheet agents.

## Current product priority — agent-first

The user's [2026-10-15 decision](plans/agent-first-product.md) makes persistent
agents with local code execution the priority. Coding/Git/worktree services remain
shared infrastructure; a standalone IDE-like workspace and expanded external coding
CLI integrations are deferred. Next: isolated Python/data processing, agent results
and website-building UX, then typed price observations and scoped email delivery.
This is a priority change, not a claim that these workflows already work.

[Component validation environments](self-development-validation.md) extend the
existing frozen project preparation/dependency/check chain with development locks,
a nested Node component, owned Python source roots and bounded check deadlines.
No new host access or independent execution architecture is introduced.

[Reviewed-page coding](agent-page-coding.md) composes existing public HTTP context
Runs with Local Coding. A dependency-gated metadata stage verifies immutable
source artifacts and publishes the normal coding chain on the same Task, with a
shared deadline and existing approval, Stop and conservative recovery contracts.

## Planned conversation and long-media milestone — 2026-10-14

The [first-send increment](first-send.md) now adds transactional turn receipts and
mode enforcement to existing services, with no additional execution architecture.

[Create project & build](assistant-project-build.md) composes existing setup,
worktree, proposal and configured checks on the same Task. Only confirmed setup
completion publishes coding; failure preserves the created project and the failed
stage. The dispatcher performs deterministic routing without provider inference.

[First-use model loading](chat-model-selection.md) uses the existing owned runtime
load prerequisite. Merely selecting a GGUF creates no workload; explicit presets
or dynamically discovered devices configure its first consumer.

The [implementation brief](plans/2026-10-chat-work-media.md) and
[updated handoff](plans/implementation-handoff.md) distinguish delivered and planned
increments. Atomic first Send, server-enforced Chat/Work, selection-only local
autoload, the [shared conversation shell](conversation-shell.md), the
[unified model catalog](model-catalog.md) and distinct System/Settings are delivered.
[Qualified thinking](chat-thinking.md), session drafts and searchable history are also delivered.
[Automatic local coding routing](coding-auto-model.md) uses installed GGUF/context
observations and worker-owned runtime preparation. Auto requires 100k+ actual
context at coding dispatch, records the chosen model and never grants external AI.

[Contextual Work](contextual-work.md) reuses coding Tasks/worktrees with durable
Task Stop. [Long-media jobs](long-media.md) add durable segmented video/full-speech
avatar plans, existing RunDependency edges, owned native execution and a typed CPU
composition executor. Final job success requires a verified final artifact from
the selected revision. Task Stop/resume covers this bounded graph; resource
admission includes GPU and host RAM. Longer output hardware qualification is
recorded separately from normal fake-GPU/real-CPU integration tests. See
[the media execution design](plans/long-media-execution.md) for subsequent profiles.

[Explicit video scenes](video-storyboard.md) partition the same independent-shot
graph at scene boundaries. Per-stage prompts and scene identity, deterministic
seeds, ordered composition/lineage and existing Stop/resume/resource admission
stay within the media capability; the native API and database schema are unchanged.

[Named-project Work](named-project-work.md) resolves an explicit current-turn
project change instruction into the existing typed Local Coding Auto scope.
It freezes project identity/revision before enqueue, preserves explicit task
selection and receipt replay, and performs no model inference to select a project.

[Conversational media](conversational-media.md) exposes the same aggregate jobs
in Chat/Work, with final-only artifact projection and task-wide Stop. Deterministic
video/avatar actions do not require an LLM planner.

> Implementation status: this document includes the target architecture. The operational slice includes Docker startup, the React dashboard, run inspector/SSE, fake worker execution, private runner transport, process ownership, telemetry history, and diagnostics. The image workspace and photo executor are enabled with fake-pipeline integration coverage. Local chat is enabled with fake-provider integration coverage, including bounded text, PDF text extraction and stored image attachments and assistant pixel inspection through owned vision GGUF/projector pairs, plus a persisted provider registry with secret references. Project registration, policy editing, and read-only Git status are enabled with disposable-repository integration coverage. Owned worktree preparation, explicit confirmed removal are enabled through the worker and a managed native process. Scoped memory with pinned Chat context and managed model-file discovery are enabled. Local agents now have reviewed definitions, explicit activation, durable schedules, scoped context tools, GET of reviewed public pages, versioned Skills as instruction packs, optional durable approval before each Run, sequential or gated workflow steps, optional bounded registry tool calling during the report, saved retry policies and in-app notices. Named HTTP GET connectors with secret references are inspectable health Runs; public-page Browser is an optional agent workflow tool; account browser automation and other connector kinds stay unpublished. Bounded Cursor and Local AI file-edit proposals (complete rewrites or unique snippet replacements), review artifacts and separate validation Runs are operational. Declared Python dependency installation in owned worktrees is operational. Codex also uses the bounded proposal workflow; Claude Code remains inactive. The Platform assistant can review, commit and publish those coding Tasks through the same Git domain services, and can load or unload owned llama.cpp instances without granting extra permissions from a model plan. See README for runnable commands and limitations.


AI Station is a local-first AI workstation control plane. It is a modular monolith with one deliberate process boundary: a Dockerized control plane and a native Host Runner.

```text
User
  │
  ▼
Web UI ── HTTP/SSE ── FastAPI control plane
                         │  tasks, runs, events, artifacts
                         │  worker + scheduler
                         │  SQLite (WAL) under app data
                         ▼
                    Unix socket
                         │
                         ▼
                   Host Runner (typed API)
                         │
           ┌─────────────┼─────────────┐
           ▼             ▼             ▼
        Git/worktrees  photo_pipe   telemetry
        Codex/Cursor   processes    discovery
        Claude Code
```

Future remote machines register as additional runners. Capability code depends on an execution target, not on "this host".

## Processes

| Process | Where | Role |
| --- | --- | --- |
| `ai-station` | container | HTTP API, UI, SSE |
| `worker` | container | claims runs, dispatches executors |
| `scheduler` | container | creates runs from schedules; samples telemetry |
| Host Runner | host user session | typed host operations |

The three containers share one image and different commands. They do not receive `--privileged`, the Docker socket, or unrestricted host mounts.

## Persistence

Application data lives in one directory (`AI_STATION_DATA_HOST_PATH` on the host, `/data` in containers). The database stores AI Station-owned files as paths relative to that root (`artifacts/ab/cd/<uuid>.png`). External models and repositories are references, not copies.

Replacing containers does not drop the database, artifacts, memory, or run history because those files are on the host bind mount. The launcher's `compose down` never passes `--volumes`. `/data` is not a named volume.

## Execution

Coding providers share the [selected source removal](coding-file-removal.md)
contract alongside checked writes and snippet replacements. Removed paths retain
source hashes and reversible diff artifacts; follow-ups and reviewed commits use
the same task/worktree boundary.

Almost every action is a **Task** that produces one or more **Runs**. A Run is performed by an **Executor** on an **Execution Target** (`host` or `container`; `remote-node` is reserved). The worker is the only component that executes runs. HTTP handlers enqueue work and stream stored events.

The worker container supervises bounded independent process slots (three by
default, configurable with `AI_STATION_WORKER_SLOTS`). Slots share the durable
queue and resource reservations, not ORM sessions or executor instances. They
preserve the same claim, permission, cancellation and recovery contracts. See
[execution model](execution-model.md) for shutdown and restart behavior.

The Host Runner does not expose an arbitrary shell. Photo, Git, coding CLIs, cancellation, telemetry, and discovery are separate validated operations.

The launcher verifies the Runner's startup-captured native source identity before
reusing it. A healthy process with different or legacy source cannot silently
serve a newer control plane. See [local compatibility](runner-source-compatibility.md).

SQLite backups are explicit Task/Run copies (`VACUUM INTO` plus integrity check). A successful copy can be re-checked in place. The Host Runner can inspect `ai-station:local` versus running compose containers without building or retagging; restore and image rollout stay unpublished. See [operations](operations.md).

## Networking

Synchronous operator-session database checks run in the thread pool. SQLite lock waits must not block the HTTP event loop: response completion releases other request sessions, so blocking that loop can turn ordinary concurrent reads into database-lock failures.

The published UI/API port is `127.0.0.1:8765`. Inside the container the process listens on `0.0.0.0` so Docker's localhost publish mapping works. That internal bind is not host exposure. `AI_STATION_BIND_HOST` is the host publish policy; a non-loopback value aborts startup. An optional operator password can be stored as a PBKDF2 hash and then gates the loopback UI with a session cookie that idles out after 30 minutes and cannot outlive 12 hours. Optional private UI access uses an additional explicit IPv4 publish address and requires the stored operator password; it does not expose native Runner or model ports. See [private network access](private-network-access.md). See [nodes and operator access](nodes.md).

Loopback-only host model services are reached through the private Host Runner bridge. Optional direct container connections use `host.docker.internal` or another configured reachable endpoint; container `127.0.0.1` remains the container itself. The only networked node is this Host Runner over its Unix socket. Remote invitations and loopback token registration persist as `StationNode` rows; they do not add a LAN listener.

## Extension points

New behavior plugs in at:

- executor (`Executor` protocol)
- LLM provider (OpenAI-compatible client)
- tool (registry entry with permissions and a real implementation)
- connector (status and credential reference; no fake integrations)
- runtime / model discovery (host scan, no mutation) and explicit local installation (verify existing files/images, never pull)
- skill (versioned directory under `skills/`)

## Scoped memory integration

Agents may explicitly select `project_memory`, which grants only `project_memory_read` on their snapshotted linked project. Retrieval is an ordinary child Run with saved context and provenance. Linking a project alone grants no memory or repository access. See [memory](memory.md#explicit-project-memory).

The [Memory workspace](memory.md) exposes durable scoped entries with validated provenance and FTS retrieval. Optional embeddings use an explicit local OpenAI-compatible endpoint; they are not downloaded and fail closed without that setup. Chat snapshots only enabled pinned global and matching conversation entries into new Run parameters; changes never rewrite historical contexts. The editor reuses the shared list keyboard on pin and enabled flags with unique Memory names; Space or Enter selects the focused row and does not invent a Run.

## Model discovery

[Model discovery](models.md) runs as a managed native process through Task → Run → Events → Artifacts. Only host-configured roots are scanned, and only metadata is persisted. Known successful completion is required to update observations; unavailable roots and missing files remain distinguishable. No runtime ownership is inferred. Users may then save a curated definition with a load preset and explicitly install it; installation verifies the existing file and an already-present llama.cpp image, and never downloads GGUFs or pulls container images.

## Local agents

[Agent lifecycle](agents.md) uses the shared queue, local provider, Run events and Markdown artifacts. Explicit telemetry, own-scope memory, configured public search and GET of reviewed public pages gather bounded context as persisted child Runs before the report. Optional bounded tool calling during the report may request those same selected registry tools; invented tools, URLs and commands fail closed. Versioned [Skills](skills.md) inject reviewed instruction text; they do not grant tools or permissions. The definition editor reuses the shared list keyboard on installed Skills and tools with unique Skill/Tool names; Space or Enter selects the focused row and does not invent a Run. Approval, retry and notice policies reuse that sequence with unique Approval, Retry and Notice names; Space or Enter selects the focused row and does not invent a Run. Bounded tool calling and sequential or gated workflow mode reuse that sequence with unique Tool calling and Workflow names; Space or Enter selects the focused row and does not invent a Run. Linked project radios reuse that sequence with unique Linked project names; Space or Enter selects the focused row and does not invent a Run. Save definition persists it through `PUT /api/agents/{id}`; that tags Runs for filtering and does not grant coding access. The Agents list shows that project name and can filter through `GET /api/agents?project_id=`. Inspect project and View tagged Runs stay on that card and open the project and the tagged Runs filter without calling Enable. View tagged Runs stays on a saved agent even without a project. A saved definition link opens them the same way. The tagged Runs list and Run inspector open that agent and project without calling Enable. The inspector opens tagged Runs from a saved project_id even without an agent, and from a saved agent_id even without a project. Project details list those linked agents from that same query; Enter inspects the selected definition. View tagged Runs stays on that row. Project details also open tagged Runs through `/runs?project_id=`. View all linked agents opens the Agents filter. That list does not grant coding access or Enable or Run now. The Agents definition shows other agents on that same project and omits the current definition. The conversation shows that same list after agent.create. Definitions start disabled; the natural-language factory copies recognized schedules and policies into that disabled draft. Unsupported tools block activation. Enable stays disabled in the conversation and Agents until those tools are removed, a local model is selected, and web_search or http_fetch have their saved query or URLs. The conversation can remove an unavailable or unknown attached tool through `PUT /api/agents/{id}` without calling Enable. Add stays on an operational catalog tool through that same PUT; unpublished adapters cannot be added. The conversation can save the UTC schedule through that same PUT. The conversation can save approval, retry, notice, sequential or gated workflow and bounded tool calling policies through that same PUT. The conversation can save the goal and system prompt through that same PUT. The conversation can save the name, time limit and expected outcome through that same PUT. The conversation can save the description through that same PUT. The conversation can save a linked project through that same PUT; that tags Runs for filtering and does not grant coding access. An optional durable Approval can park the parent workflow before children are published. Gated mode parks the report after those children succeed. The conversation, Agents, Home and the Run inspector grant or deny that parked Run through the existing approval endpoint without starting tools from the UI. Conversation and Agents Stop an in-progress history Run through the existing cancel endpoint without opening the inspector. The latest ordinary agent report is shown inline from its stored markdown artifact. Independently recorded search sources, fetched pages and registry tool calls from that report stay next to it. Workflow steps of the last parent stay next to history from that parent's `workflow.steps`; Enter inspects the child Run. A saved observation opens Memory. The conversation can Inspect this agent's memory. Attached skills are listed from the installed catalog; Review instructions stays on the selected row and does not invent a Skill Run. Remove stays on a stored id missing from that catalog and saves the remaining list through `PUT /api/agents/{id}` without calling Enable. Add stays on an installed catalog skill through that same PUT. At most four. Saved in-app notice policy is shown on that definition. Attached remember-reports or remember-workflow tools show how observations are stored. An enabled idle definition can Run now from the conversation through the existing agent run endpoint without opening the inspector. Saved retry policies never auto-loop; manual retry starts a new Run from the snapshot. Saved notification policies write in-app notices. Scheduling is serialized, persistent and non-overlapping.

## Named connectors

[HTTP GET connectors](connectors.md) persist a reviewed public URL and optional secret reference. A user-requested health check is an ordinary Run with `network_read`, cancellation and a JSON artifact. Public-page Browser is a separately permissioned agent tool; GitHub repository snapshots also support reviewed read-only account access; email, calendar and social adapters remain unavailable.

## Runtime observations

The [external runtime registry](runtimes.md) records bounded native process observations and the configured local endpoint’s model-discovery health through an explicit worker Run. It grants no runtime management capability and preserves earlier observations after errors.

## Host loopback model access

Compose defaults to the [typed local-model bridge](local-model-bridge.md) over the existing private Runner socket. Model listing and bounded streamed completions target only the configured local endpoint, with no redirects or caller-selected URL. Canceling a Run closes the upstream response. Direct provider transport remains available for native development and explicitly configured container-reachable endpoints.


## Dashboard activity projection

The dashboard reads bounded summaries of persisted Runs, enabled agents, upcoming schedules, conversations, generated artifacts and runtime observations through `/api/dashboard`. Those agent summaries include a saved `project_id` when one exists. Home opens that project and the tagged Runs filter without calling Enable. View tagged Runs stays on a saved agent even without a project. The tagged Runs list and Run inspector open that agent and project without calling Enable. The inspector opens tagged Runs from a saved project_id even without an agent, and from a saved agent_id even without a project. Home attention notices include that saved agent and `project_id` and open them the same way. In-progress and waiting agent Runs include those same ids from `/api/dashboard` and open them the same way. In-progress coding and worktree Runs include `project_id` from that payload and open the project and the tagged Runs filter without starting a coding Run. Home unifies interrupted work, notices and in-progress Runs into one attention list. Arrow keys move between attention rows; Enter inspects; Stop, Retry as a new run, Mark inspected, Mark read, Approve and Deny remain on the selected row and include a short Run or notice id. That sequence reuses the shared list keyboard. Those actions call the existing cancel, image-retry, workflow-retry, interrupted-acknowledgement, notice-read and approval endpoints. Image retry stays on Home and does not open the inspector; Mark inspected still does not replay. A failed agent notice can Retry as a new workflow when `retry.allowed` is set; that does not call Run now. Audio and avatar retries stay unpublished. Granting a parked Run queues it for the worker and does not start tools or inference from Home. They do not restore backups or start discovery. Upcoming schedules, enabled agents, recent conversations, recent artifacts and runtime observations each reuse that list keyboard with unique Inspect names; runtime rows open System rather than inventing an observation Run. Activity sections, compute telemetry and the resource chart are labelled landmarks. Home GPU cards reuse the shared list keyboard with unique GPU names; live telemetry stays on Home and there is no inspectable GPU Run. Home CPU, memory, storage and in-progress Run cards reuse that sequence with unique Metric names; Enter inspects Runs from that card and does not invent a telemetry Run. GPU allocation checkboxes in Chat, Models and the assistant load form reuse that sequence with unique Allocate GPU names; Space or Enter selects the focused card and does not invent a Run. Explicit Coding file checkboxes reuse that sequence with unique Edit file names; Space or Enter removes the focused path and does not start a coding Run. Runtime observations retain their original age and source; overdue schedules remain visible without promising an execution time. Hardware and worker/scheduler health retain their separate live endpoints. Status also lists held run leases and expired-lease counts without recovering or replaying them. Ctrl+K opens the command palette, including Backup and upgrade readiness. After in-app navigation the workspace `#main` region is focused, the document title matches the destination, and a polite live region announces that workspace. Overlay pickers keep Radix titles, descriptions and focus traps. Command palette, Library, model and media search fields have accessible names. Sidebar chrome and placeholders use AA contrast tokens. The Runs table uses the same arrow-key selection; Enter inspects the selected row. Remaining keyboard workflows stay open.


Conversation summaries use a dedicated persisted coverage/provenance record and the existing scoped Memory model. [Summary updates](conversation-summaries.md) run through the worker and preserve the full conversation history.


Saved project test/lint/build commands now run through the worker and a managed native sandbox in an owned worktree. Commands are snapshotted from versioned project settings, Git metadata stays read-only, networking is blocked, and results become events plus a JSON artifact. Declared Python dependencies are installed by a separate typed Run that uses vendor wheels offline or a public PyPI index after SSRF-safe DNS checks. See [project validation and dependency installation](coding-boundary.md). The [bounded Cursor adapter](coding-cursor.md) adds explicit external-AI consent, checked selected-file writes, review artifacts and a separate validation Run; other provider adapters remain disabled. Coding, follow-up and assistant consent checkboxes reuse the shared list keyboard with a unique Consent name; Space or Enter selects it and does not start a coding Run.

## Reviewed Git progression

[Reviewed commits](coding-commits.md) extend a completed coding Task with a user-approved Git Run. The review acknowledgement reuses the shared list keyboard with a unique Review name; Space or Enter selects it and does not queue a commit. Approval data binds the exact review and validation snapshot; the native Runner owns checked commit publication and its interruption journal. The [full-product ledger](product-completion.md) tracks the remaining acceptance increments.

## Conversation orchestration

The [Managed Inference Gateway](managed-inference.md) exposes the local model wire protocol at
`/v1`. Scoped, revisioned aliases resolve through the model registry. Request tickets share SQLite
admission with ordinary worker Runs, while the existing Host Runner owns process startup, the
native socket, device binding and completion proof. A raw completion never invokes the assistant
or executes tools. The MCP client can submit a subsequent orchestrated request after its native
inference slot is released.

The [MCP server](mcp.md) runs as a Streamable HTTP route in the control plane.
It authenticates an integration before entering the existing owner scope and
submits through the unified conversation controller. The same transaction saves
the canonical Task and Run with an integration-scoped operation receipt. Polling
uses read projections of the canonical graph. Library operations reuse the same
artifact storage. The controller freezes the integration's capability grants and
applies them at both tool selection and dispatch.

The default entry point is the [platform assistant](orchestrator.md). Dedicated workspaces remain available. Conversation intent is compiled into typed capability actions, dispatched as ordinary Runs, and projected back into the conversation with live state and artifacts. Coding review in that conversation and on the Run inspector lists files as a keyboard listbox that shows only the selected patch, labels cumulative diffs against the task base, lists saved validation commands from that validation Run with unique Command names, and links the stored patch artifact without changing commit or publication permissions. There is no inspectable validation-command child Run. That file list reuses the shared list keyboard; Enter does not open a Run. Repository exploration steps use the same sequence with unique Step names and do not invent an exploration Run. Explicit assistant file checkboxes reuse that sequence with unique Edit file names; Space or Enter removes the focused path and does not enqueue a coding Run. Staged Chat text attachments and assistant image references reuse that list keyboard with unique Attachment and Image reference names; Remove and reorder stay on the selected item and Enter does not send. Saved Chat transcript attachments are a nested sequence with unique Saved attachment names; Enter opens the selected file and does not inspect a Run. Images workspace sources use the same sequence with unique Source names; Enter does not queue a photo Run. The assistant shares domain services with workspaces; it cannot bypass their permissions, resource scheduling or native boundaries.

## Owned llama.cpp instances

[Managed llama.cpp](managed-llama.md) loads discovered GGUF files into an owned container through the native Runner. Inference uses a private Unix socket, selected GPUs remain reserved for the runtime lifetime, and a separate stop Run releases them after confirmed termination. Health inspects only that owned instance; restart reuses the saved load preset after a confirmed stop. The configured Ollama/OpenAI-compatible endpoint remains available alongside it.

## Runtime prerequisites

RunDependency records durable scheduling prerequisites independently of parent Run provenance. The worker skips blocked Runs, fails consumers of unsuccessful prerequisites, and continues unrelated work. Managed model selection and idle eviction compose ordinary load/stop Runs with Chat, agent, summary and image Runs. See [managed llama.cpp](managed-llama.md).

Speech and images share the owned-process media executor lifecycle; capability adapters provide typed dispatch and output validation. See [local speech](audio.md) for the Chatterbox contract.

Portrait animation uses the same owned-process media lifecycle as images and speech. The native EchoMimic adapter runs offline with CPU offload; Video and Avatars expose the real `avatar.animate` capability, and MP4 results retain image/audio lineage. See [avatar execution](avatars.md).

Reviewed Coding commits use `coding.commit` Runs and a typed native job. A private Git index limits the commit to verified review snapshots; compare-and-swap advances only the owned task ref. Worktree manifests retain their original base and current owned HEAD. NativeJobExecutor shares the existing dispatch/poll/cancel lifecycle with Cursor proposals.

[Library management](library.md) separates versioned user annotations and reversible Trash from immutable execution provenance. Run history and source/derived lineage retain access to artifacts in Trash.

[Local coding proposals](local-coding.md) extend the existing owned-worktree proposal and validation flow with local inference through the private Runner bridge. The native snapshot/write boundary and review artifacts are shared across proposal providers.

The central Assistant can route selected-project coding to the conversation's local model through the same local proposal workflow. A coding scope without external consent routes locally; model-generated plans cannot grant Cursor permission. Project/version/file validation remains in the shared coding enqueue boundary. After a proposal in that conversation, the assistant projects the review and can queue `coding.commit` or `coding.publish` through the same domain services; the model cannot confirm review or GitHub approval.

[Localune Search](web-search.md) runs in the existing worker. With Web enabled, the assistant can propose a short public lookup or use ReAct for multi-step work. The model assesses evidence needs. The controller checks permissions and source availability. A text request with only empty search observations cannot proceed straight to a factual reply. SearXNG combines external search engines. The worker filters candidate snippets before opening any results. The client can opt into bounded page reads and local JPEG previews. Source evidence stays in the owned search Run and JSON artifact. Preview bytes are separate from observations. Web off grants no search access.

Research agents reuse the same bounded search tool as Chat. An explicit saved query is required before activating web_search, and only that query reaches search engines. Manual and scheduled executions snapshot the query and network permission in ordinary Runs; sources are recorded before local report generation. No browser/page-fetch capability or model-generated network permission is introduced.

Local coding optionally uses a bounded read-only repository exploration loop inside its owned worktree before proposal generation. The local model requests typed listing, literal search, file reads, public GET and optional configured search; public URLs written in the task are fetched first. The Runner validates each request and records observations. Cursor and Codex discovery stay repository-only. Selected snapshots then enter the existing checked-write, validation and review workflow. No arbitrary shell, browser, external model or access to the active checkout is introduced.

Agent report retention is an explicit output tool. Selecting `remember_report` grants only scoped `memory_write`; successful output is stored as an observation with Run provenance. `remember_workflow` stores successful telemetry, public search and HTTP fetch child observations the same way and does not copy `memory_search`. Retention and successful final state share one transaction, while cancellation/failure do not populate memory. Existing scoped retrieval and Memory CRUD remain the inspection and control surface.

Local coding repair is a user-requested child Run after confirmed validation failure. It reuses the owned task worktree, original model/file scope and saved validation commands. Bounded failure observations enter the local prompt as untrusted data. The Runner retains a cumulative review against the task base; superseded proposals cannot be committed. Each repair reruns validation and requires a fresh human review. No cloud execution, automatic retry or command changes are introduced.

Local tasks may opt into at most two automatic repair attempts. The budget radios reuse the shared list keyboard with unique Repair names; Space or Enter selects a row and does not start a coding Run. The budget is snapshotted at task creation; only confirmed validation failures queue the existing local repair operation. Each attempt is a separate Run using the same owned worktree, model, scope and commands. Cancellation, interruption, proposal failure or exhausted budgets stop the chain. Review/commit remain explicit.

Reviewed GitHub publication is a separate user-approved Task/Run operation after a successful reviewed commit. The approval checkbox reuses the shared list keyboard with a unique Publication name; Space or Enter selects it and does not publish. The control plane snapshots project policy, exact commit, origin repository, integration branch and PR text into an approval record. The native Runner revalidates ownership and origin before dispatch, publishes only the owned `ai/` ref, and opens a draft PR. Network Git uses a private bare export with the validated object store and clean configuration, so source repository hooks, credential helpers and URL rewrites are not executed. Existing `gh` authentication is reused without copying credentials. Cancellation or uncertain network completion requires inspection; publication is never blindly retried and never merges.

Automatic conversation memory is a saved opt-in policy, default off. A successful Chat Run may enqueue one existing summary Run in the same transaction, linked to that answer. Summary failure cannot change answer success or previous memory; provenance, cancellation and inspection use the established Run lifecycle.

The Codex proposal adapter reuses selected-file snapshot application, native process ownership, validation and reviewed Git progression. It isolates the provider workspace and permission profile from the task worktree; explicit external consent remains required. See [adapter contract](coding-codex.md).

Coding workspaces make Task the durable user-facing coding conversation. Managed project setup and subsequent turns remain ordinary Runs; the Host Runner owns repository creation and isolated worktrees. See [coding workspace design](coding-workspaces.md).

## Conversation workstation inspection

`system.inspect` is a read-only child Run. The worker invokes the existing typed Runner hardware endpoint, then atomically publishes observed artifacts and an inline conversation report. It needs no LLM or GPU reservation. The planner also receives bounded, immutable same-conversation excerpts without previous permissions or attachment IDs. See [station inspection](station-inspection.md).

## Architecture-aware model context

Owned Q8 llama.cpp load Runs inspect a bounded GGUF header through the typed Runner model-verification operation. The worker records the architecture-derived KV estimate and fitted context before dispatch; handlers do not open external model files. Saved observations are bound to file size and modification time. See [local coding context](model-context.md).

## Local pixel vision

The assistant dispatches image inspection through ordinary owned runtime-load and Chat Runs. Its worker prepares explicit artifact images as bounded inline inputs, and the private Runner rejects remote image URLs. A paired projector is mounted read-only beside the selected model. Descriptions persist as Markdown artifacts with source lineage. See [Chat vision](chat-vision.md).

## Coding agents

Agents may explicitly select the Local coding tool and a Project. They publish the same fresh-worktree/exploration/proposal/validation Runs as manual Coding. The child chain stays inspectable in agent history and Coding; no commit or publication is implied. See [coding agents](agent-coding.md).

Image generation and edits can now queue a dependent 4× Upscale with the existing photo executor. The result/completion and child publication are atomic, and Images follows the active stage after refresh. See [image workflows](image-workflows.md).

Portraits can now use a voice reference and typed Polish speech through a sequential Chatterbox → EchoMimic workflow, retaining both outputs and following the active stage after refresh. See [speaking avatars](speaking-avatars.md).

Public GET adapters pin connections to checked DNS addresses, preserve original HTTP/TLS identity and isolate each redirect connection. Origin changes drop connector credentials. See [network boundaries](security-model.md#public-connection-identity).


Public-page browsing is available as an optional isolated agent workflow tool,
with JavaScript, Library screenshots, bounded text, exact container ownership and
cancellation/recovery. It requires an explicitly built local executor image and
configuration; missing setup remains unavailable. See [browser setup and security](browser.md).


## General video

[Wan video](video.md) reuses HostMediaExecutor and native process ownership. A fixed
worker invokes required built-in ComfyUI components; no ComfyUI server or raw
workflow graph is exposed. Inputs/output/cache and transient configured-model aliases
belong to the Run directory/data root; installed models and runtimes are unchanged.


The Assistant's bounded Image → video workflow composes the existing photo and
Wan executors. Successful image registration, child publication and completion
commit atomically; the child consumes only that registered artifact and uses a
new normal GPU reservation. See [media workflow](image-workflows.md).

Search-informed image generation composes ordinary Assistant → Chat brief →
Photo Runs in one Task. The search switch augments an explicit new-image intent
instead of overriding routing. Sources and the generated prompt are persisted;
only successful bounded inference publishes the photo child in the completion
transaction. See [web search](web-search.md#search-informed-image-generation).

The image Generate adapter's prompt-only profile changes two style defaults in
an owned imported pipeline process without changing the original file. The
configured pipeline and Python remain administrator-owned; callers select only
the typed profile. See [image profiles](image-workflows.md#prompt-only-generation-profile).

Optional research can now precede the same first-frame animation workflow.
The selected action determines whether a bounded Chat brief publishes a plain
image or an image with the user's separate motion instruction; photo completion
then publishes Wan atomically. No model-generated tool graph is executed.

Assistant project creation reuses the existing pure setup enqueue service with
its parent's Task and ordinary native executor. The worker alone creates the
repository/environment. Success publishes the saved project's identity back
to the conversation; continuation selects a versioned coding scope without
starting work from the UI. See [assistant projects](orchestrator.md#create-a-project-in-the-assistant).

System and the central workstation report now include bounded NVIDIA compute
process observations: GPU, executable basename, PID and reported VRAM. They
never expose command lines or control external processes. See
[GPU process reporting](gpu-processes.md).


Chat and Work Stop address the active Task within that conversation, including
project setup before a coding workspace exists. The durable Task stop marker
blocks later child publication; a stale stop targets the original Task, never a
new turn. A pending owned llama.cpp load is retained if another active Task
already depends on it. The stopped conversation's consumers are canceled while
the other conversation keeps its model prerequisite. Newly submitted consumers
cannot attach to a startup already being canceled. Native cancellation and
process inspection continue through the existing worker/Runner contracts.

Work can explicitly bind a conversation to an existing owned coding Task through
`ChatWorkContext`. This selection is metadata only and version-checked; it never
moves the Task's original conversation/history, grants external-provider consent,
or launches work. Follow-up Runs retain the same Task/worktree and record the
conversation that submitted that turn. Existing conversations without an explicit
binding retain their original automatic task context.

A Coding session can stage its existing Task in the blank Work composer. The
read-only draft context and pinned proposal version do not create database rows.
First Send atomically binds the new conversation to that Task, enqueues its
follow-up and records the existing chat turn receipt. Invalid scope/consent or a
stale proposal rolls back the conversation and binding. Conversation model
settings never replace the selected task's executor/model.

Full-recording EchoMimic jobs can carry bounded, model-observed safetensors motion
checkpoints as hidden general document Artifacts. Their in-process adapter preserves
the existing portrait identity reference and shared seventeen-frame prefix through
flow-scheduler steps. Installed models/runtime source are unchanged. Legacy clips
without checkpoints use the existing pixel path. See [Echo motion](echo-motion-context.md).

GitHub repository snapshots use the same [connector registry](connectors.md) and
ordinary native Run contract. Only fixed GET projections run through the existing
host gh session; connector metadata and snapshots never expose credential values.

Local agent workflows can now gather [reviewed GitHub snapshots](agent-github-reports.md) through the same native connector executor. The agent stores a resource identity, receives minimum child permissions, and passes only a bounded excerpt to its local report model. No extra execution engine or account-write integration is introduced.

## Offline transcription

[Audio transcription](audio-transcription.md) adds a CPU-only typed native executor
and conversation action using the shared Task/Run infrastructure. Audio remains
inside application storage; model files remain external references. Whisper's
optional Python environment does not change the control-plane image or existing
speech/video runtimes. Immutable source/model checks, bounded offline audio decoding and
verified completion gate TXT/SRT/JSON artifact publication.

[Transcript conversation continuity](transcript-conversation-context.md) adds bounded, source-checked artifact references to the existing Chat, planner and summary snapshots. It grants no new tools or host access and preserves original message coverage offsets.

[Recording questions](conversational-audio-analysis.md) publish an ordinary Chat child only after verified native CPU transcription. Both stages share the original Task, frozen provider/model selection and task-wide Stop; publication is transactional and idempotent. No additional execution engine or schema is introduced.

[Chat recording](chat-recording.md) is browser-side capture and an ordinary artifact upload; no workload executes until Send. It reuses the existing typed local transcription and Chat graph, without another executor or database migration.

[Conversation archive](conversation-archive.md) adds a reversible metadata lifecycle with migration 0024. Archived history remains inspectable, while idle/version guards prevent new execution until restoration. Related Tasks, Runs, artifacts and memory retain their original ownership.

[Agent coding providers](agent-coding-providers.md) reuse the same worktree/proposal/validation chain for explicitly selected Local AI, Codex and Cursor tools. A frozen exclusive tool and permission profile bind the parent to one provider; no external fallback or separate coding executor architecture is added.

[Auto Local Coding agents](agent-coding-auto.md) reuse the existing observed-fit/context router. Drafts and definition edits are metadata-only; enable/launch check candidate fit and post-approval coding dispatch records the actual local model. No separate inference engine or silent small-model/external fallback is introduced.


## Node project dependency execution

The existing project dependency executor also handles Node-only worktrees through
the native runner. A checked npm v3 lockfile pins canonical public-registry tarballs
and SHA-512 integrity. Runtime selection is host configuration; HTTP cannot supply
commands or runtime paths. Lifecycle scripts are disabled during installation.
Saved build/test argv use the same configured runtime with network access disabled.
See [Node project dependencies](node-project-dependencies.md).

Missing npm lockfiles are resolved in an owned staging directory by a network-disabled
npm process. A typed public-registry metadata client primes its bounded cache;
only checked source/integrity records enter it. Complete optional dependency
coverage and final lock validation gate exclusive worktree publication and npm ci.
There is no caller-selected registry URL or additional execution architecture.


## Automatic coding project preparation

Explicit persisted project policies are snapshotted on Send and agent launch.
The ordinary coding Task adds a read-only project-plan Run, serial typed
Python/Node dependency Runs and dependency-gated isolated validation. Manifest
hashes and source ownership bind the graph; manually configured argv remain
trusted project configuration. See [project preparation](coding-boundary.md).

## Coding build artifacts

Successful project validation can capture bounded root `dist` output as a ZIP
within its owned native process and existing worktree lock. The worker verifies
report identity, size/hash and ZIP members before registering an ordinary archive
Artifact. Coding/Work link to its download and Library provenance. No server or
HTML execution is added. See [the contract](coding-build-artifacts.md).

## Repeating Coding checks

The typed Coding check action enqueues another ordinary `project_validation` Run
on the same Task/worktree. It freezes the previous validation's recorded commands
and manifest snapshot, preserves earlier history and creates no inference or
dependency stages. See [check reruns](coding-rerun-checks.md).

### Bounded cumulative coding review

Source discovery excludes only untracked reserved root validation/dependency scratch directories at the Git scan. External model context and local review are separate contracts: ten selected files at 32,000 bytes each / 64,000 combined versus 200 review files at 256,000 bytes each / 2 MiB combined. Local AI uses the separate larger source policy below. The Runner computes the projected task-base diff before applying a proposal, bounds base blobs and the encoded 1 MiB report, then rechecks source snapshots and task branch/HEAD. Reviewed commit verifies the same broader snapshots using its private index. This permits generated lockfiles and multi-turn projects without increasing source sent to providers. See [coding continuation review](coding-continuation-review.md).

[Local source context](local-coding-source-context.md) is a native Local AI policy,
separate from external source sharing: ten paths / 256000 bytes combined, bounded
line-window exploration and hash-checked unique snippet edits for large files.
A dedicated text-only Coding bridge reuses existing owned-runtime identity,
streaming and disconnect contracts; ordinary Chat/vision limits are unchanged.

[Independent video shots](parallel-video-shots.md) remove unnecessary motion
dependencies only for shot-mode windows. GPU/host RAM admission and owned
process/lease contracts remain unchanged; continuous video/avatars retain prior
motion edges. Final composition and lineage use timeline order, while partial
preview uses completion time. Shared job projection exposes current running,
queued and active-stage GPU state to the conversation and media workspace.

## Automatic local-agent workspaces

[Managed agent workspaces](agent-workspaces.md) compose the existing typed project
setup with a bound Local coding workflow. A reviewed project-free local agent may
provision one app-owned project; later executions reuse its registered identity
and create fresh worktrees. Original definition snapshots remain immutable.
## Data inputs

[CSV/XLSX input previews](data-inputs.md) use the artifact store and the ordinary
worker queue. Trusted bounded read-only parsers operate on verified app-owned
bytes in a control-plane worker, without host access, network or user code.
Generated Python execution remains the separate isolated native-runner container
boundary; metadata inspection does not grant that permission.

## Context-aware Chat search

Ordinary Chat enables its visible search switch by default, with a versioned
operator preference for opt-out. HTTP APIs still require per-request selection.
Work tasks retain their explicit network scopes. The worker resolves automatic
follow-up subjects from a frozen, bounded ordinary-text window before retrieval;
manual queries bypass resolution. Only the short query reaches SearXNG. Actual
queries, original follow-ups and source artifacts remain auditable; cancellation
and failed resolution stop retrieval. See [web search](web-search.md).

## Local data-agent execution

[Python data agents](python-data-agents.md) reuse ordinary agent workflows,
automatic private projects, owned worktree preparation and the existing offline
Python executor. Local source generation and result verification are separate
Runs; script, inputs, raw outputs and a literal CSV download are ordinary artifacts.
The original workflow deadline, Task Stop and frozen definition cover repairs.
No unrestricted filesystem or shell API is activated.

## Planned agent website preview

[Interactive site preview](agent-site-preview.md) executes generated JavaScript
inside an owned network-disabled Chromium workload, returning PNG frames and
accepting only typed revision-bound interactions through ordinary Runs. It is
unpublished until permissions, resource admission, process ownership, Stop,
recovery and real browser/agent acceptance pass. No generated script executes in
the authenticated UI origin; no public preview port is introduced.


[Reviewed email delivery](reviewed-email.md) is being qualified as a control-plane
SMTP connector. It reuses SecretProvider references, operator previews/approvals,
ordinary Tasks/Runs and a durable delivery journal; no Host Runner or shell API is
needed for SMTP. Automated agent email remains a separately scoped integration.


### Stock-data account execution

[Stock agents](plans/stock-price-agents.md) extend the deterministic price workflow.
Named `market_data` connectors store write-only Finnhub credential references.
Handlers enqueue account-check/symbol-search Runs; `market_feed` workers use fixed
DNS-pinned endpoints and return canonical bounded artifacts. Stock quote children
require both network-read and account-read permissions. The selected account
revision, symbols, provider timestamps/currency/session and approval scope are
frozen and revalidated before notification. Migration 0031 adds source metadata
without replacing crypto history or changing its policy hashes/template IDs.
Deployment requires full local qualification and reviewed integration through develop.


Goal-based vocal agents extend the existing local media preparation with an
explicit reviewed lyric-writing mode. One bounded JSON preparation produces the
caption and original song text; the existing music Run receives finalized words.
Supplied lyrics retain their default exact-word contract. UI and Library preserve
the actual words, while Task ownership, immutable expiry, Stop and publication
receipts reuse [the media-agent contract](plans/agent-media-generation.md).


Conversation original-song writing reuses the existing orchestrator Run before
its atomic music-child publication. Shared pure text schemas match agent song
preparation; ordinary provider snapshots, grants, model admission, leases and
Stop bind creative inference. Prepared JSON and final WAV preserve provenance.
Instrumental/supplied words retain their no-text-model path. There is no new
executor, persistent transient agent or native API; see
[the conversation contract](plans/conversational-music.md).

Agent cron schedules resolve reviewed IANA wall-clock rules into durable UTC due
instants through the existing scheduler. Daily/custom controls share the same
contract in Agents and conversations; legacy schedules retain UTC. See
[calendar scheduling](plans/agent-schedule-timezones.md).

[Explicit natural data follow-ups](plans/conversation-data-references.md) resolve
current-user file references to a verified completed same-conversation analysis.
Controller-owned source/context/input snapshots feed the existing private data
workspace pipeline. Each question has a new Task/deadline; quoted prior context
adds no tool authority. No new executor or native API is introduced.

## Reviewed research for offline data agents

[Research/data composition](plans/agent-research-data.md) reuses public source
Runs and their existing verified context handoff before the ordinary Python data
workflow. One bounded JSON Artifact contains complete saved observations and
source lineage. It becomes an immutable read-only input beside optional CSV/XLSX
files; Python remains offline. The original agent definition, Task, private
workspace, deadline, Stop and repair budget bind every stage. No new executor,
native API, dependency or database migration is introduced.

## Public data analysis in conversations

[Conversation research/data](plans/conversation-research-data.md) extends the
existing file-analysis scope with explicit reviewed public query/URLs. The
ordinary agent-free workflow reuses verified research, one inspected JSON capture,
owned project/worktree, local generation and offline Python. Each source child
checks its exact conversation/message/scope/dependency before a public request.
Completed captures can become ordinary offline inputs on a later conversation
Task, with their original attribution rechecked. Explicit refresh creates another
source snapshot. No persistent Agent row or new execution engine is introduced.

[Captured-source context](plans/captured-data-context.md) reuses verified response
excerpts when a capture becomes an ordinary offline input. These bounded,
explicitly partial previews expose response bodies beyond generic nested-cell
prefixes; code still reads the complete input and inherits no public tool scope.

## Offline metadata recovery

Database replacement belongs to the host operator lifecycle, never a worker or
request handler. `scripts/station_recovery` separates read-only inspection/private
normalization, host quiescence, durable atomic replacement and explicit CLI input.
Alembic supports an injected staging connection without touching the configured
live engine. Pending receipts cooperate with the launcher lock/startup guard.
Normal Tasks/Runs/Events/Artifacts remain the workload architecture; recovery
adds no execution service or shell endpoint. [Recovery contract](plans/offline-database-recovery.md).

[Reviewed multi-hour agent budgets](plans/long-media-agent-budgets.md) extend the
existing absolute deadline contract to at most four hours. A pure backend limit
is shared by definitions, proposals and media publication; native owned-process
admission enforces the same finite ceiling. The shared UI selector preserves
exact saved seconds. This adds no executor, schema change, permissions or resource
capacity; child publication and replay keep the original expiry.

## Memory-aware local execution

[Scoped memory context](plans/agent-data-memory.md) reuses existing context child
Runs, immutable JSON observations and the offline Python/local coding handoff.
Optional data-result retention uses the existing MemoryEntry service after result
validation, in the success transaction. No new schema/native executor is added.

## Selected agent documents

[Read documents](plans/agent-document-context.md) adds a scoped registry context
step to existing report, offline code/data and goal-based media workflows. API
handlers validate/store uploads and enqueue as usual; only the worker extracts.
A fixed short-lived Python helper receives verified bytes on stdin, fixed format
arguments and a minimal environment. CPU/address-space/wall/input/output limits,
owned process-group Stop/reap and Linux parent-death signaling bound its lifecycle.
This is a fixed parser inside the control plane, not a generated-code executor or
new host filesystem API. The existing native offline Python receives only verified
captured text. Migration0035 adds nullable agents.documents; absent scope is omitted
from frozen definitions to preserve legacy consent/receipt identities.

## Conversation document analysis

The existing Files & data turn can carry the same selected-document scope as an
Agent. Metadata snapshots bind the current message and orchestration Run; worker
byte checks precede workspace creation. The ordinary source/context/Python graph
runs with no Agent row. Context tools order documents before public research and
retain per-source permissions. Follow-ups adopt immutable capture inputs through
the existing data reference service, without renewed document/network authority.
Absent document scope is omitted from legacy identities. No migration, native
protocol or second execution engine is added; see
[conversation documents](plans/conversation-document-context.md).

## Source-bound analysis agents

An explicit Work request to repeat the latest completed conversation analysis uses
the existing agent_draft child Run. The controller freezes and rechecks the visible
same-conversation result, source scope, input/inspection snapshots, verified result
artifacts and original definition. A restricted model proposal supplies identity and
schedule; source tools, local data model, goal and inputs remain controller-owned.
Publication uses the shared settings mapper, a definition JSON artifact with source
lineage and the existing atomic disabled-Agent/terminal-Run transaction. No schema,
native protocol or separate execution engine is introduced. See
[analysis-to-agent design](plans/conversation-data-agent-draft.md).

The [selected-analysis action](plans/analysis-agent-action.md) adds an optional typed
conversation message reference and a focused schedule dialog to the same draft
service. Exact same-conversation root selection replaces latest-result lookup only
when explicitly supplied; all existing source verification and execution apply.

[Direct selected-input drafts](plans/selected-input-agent-draft.md) normalize an
explicit Work creation request before one-off analysis dispatch. Existing data
selection becomes frozen user/orchestrator/agent_draft metadata. The existing
factory proposes bounded identity/task wording/schedule and publishes a disabled
Agent. No new executor, native protocol, database table or preliminary data Run.

[Selected-agent families](plans/selected-agent-families.md) extends only the source-
bound factory proposal. Document/public-only scope admits controller-mapped data,
report or local-code recipes; data files and instruction-only creation retain the
data recipe. Source snapshots and existing AgentSettings remain unchanged. The
controller maps tools/models/workspace policy, and normal explicit activation
starts the existing report or code/data workflow. No new execution system/schema.

Operator startup recovery stays outside agent tools and the Docker control plane.
The [recovery utility](operations.md#recovering-an-api-port-after-network-startup)
repairs a failed publish mapping only for the validated owned API and its existing
image. It does not stop running workers, restart native executors or apply an
upgrade.

## Private saved media timelines

Video editing extends CreativeSession with capability `timeline`; immutable
TimelineRevision rows own no independent execution architecture. Each revision
belongs to its private workspace and freezes source observations and a typed
frame/sample manifest. Ordinary CreativeTurns enqueue `timeline_render` Runs;
the worker reserves RAM and dispatches the native CPU renderer through the
private Unix socket. Waveform analysis is a bounded ordinary container Run.
The native renderer verifies source hashes, timing and output coverage before
publishing a general video Artifact. Preview and export reuse the same verified
result; changed drafts cannot export an earlier mix as their current edit.
See [timeline plan](plans/media-timeline.md).

Sound-effect media agents reuse the shared pure `EffectsRequest` contract and
existing `create_effects_run` service. Agent preparation freezes the selected film
and cues, and passes its trusted engine preflight into transactional child
publication. GPU sound generation and CPU preview remain ordinary existing Runs;
no agent-specific process or separate execution engine is introduced. Final
media-result summaries recognize only the verified effects preview.


## Guided avatar preparation

The fixed Linux NVIDIA Sonic profile extends the shared model-download and
owned environment-preparation services. Ordinary private setup Tasks/Runs freeze
all source, model, Python and dependency hashes; a separate worker supervises a
four-GiB zero-swap native preparation process. The prepared Python 3.10 runtime
is independent of the Python 3.12 Host Runner and control plane. A single pinned
pure-Python dependency is built offline with fixed tools and an exact derived
wheel hash. Readiness follows CPU-only SDK/audio-feature/codec verification.

Whole-recording avatar Runs reuse the existing Sonic executor, saved creative
history, canonical audio, owned process and 18-GiB zero-swap budget. The model
view contains only validated links to the fixed immutable shared companions.
Runs freeze an opaque environment identity; another account cannot infer the
preparing account's Run UUID. Explicit Sonic configuration retains priority,
including partial configuration; EchoMimic remains independent. The prepared
finishing codec is checked before dispatch so an unavailable codec cannot fall
back to unrelated host software after a long render. See
[the profile, admission and qualification gates](plans/managed-avatar-setup.md).


## Guided film-sound preparation

The fixed MMAudio profile extends the ordinary private setup Task/Run and shared
owned offline environment services. Hash-verified Python, source, binary wheels,
one fixed source-wheel exception and seven companions prepare an independent
runtime in a four-GiB zero-swap native process. Build-only tools remain separate
from the exact runtime dependency lock. Model references cross symlinks only in
the closed-world immutable managed namespace; explicit/partial external settings
retain priority. No caller selects a command, package, model URL or path.

Ordinary effects Runs freeze opaque environment/GPU observations and retain the
existing 18-GiB owned inference scope, conditioning, window/cue timing and complete
publication. Their separate sound-preview Run freezes the same codec environment
and reserves four GiB for CPU work. The saved timeline renderer may also use this
prepared Python when no explicit CPU/video configuration exists, so installing
film sound does not silently require a second video engine. Public readiness
shares no private setup UUID or logs. See [profile qualification and component
licenses](plans/managed-effects-setup.md).

The Windows consumer packaging increment keeps the same control-plane/Runner Unix-socket boundary inside an application-owned WSL2 distribution. A native Windows lifecycle shell is separate from workload execution; it must not adopt existing distributions, expose Windows drives or change global WSL policy. The [Windows installation contract](plans/windows-consumer-installation.md) tracks the guest filesystem builder, private readiness pipe and pending real-platform acceptance. This is experimental packaging, not qualified Windows support.

The offline [Windows preserving-update candidate](plans/windows-consumer-installation.md#preserving-guest-update--implementation-contract)
replaces only a verified application package inside the same owned WSL guest.
Its private native Update UI owns the bounded transport, with no workload
API connection; the existing desktop/supervisor owns idle/Stop, while private
kernel locks, a backup and exact update journal protect the retained state.

Windows capacity admission uses an ordinary native quota observation for the
owned WSL volume. A fixed helper stores only bounded byte counts in a private,
boot-bound file outside shared data. Telemetry, catalog download workers and
native preparation take the physical ceiling instead of trusting virtual WSL
capacity. Native lifecycle refresh keeps it current without another server or
Windows-drive mount. Actual platform qualification remains separate from this
implementation; see the Windows installation contract.
No second execution architecture or application root service is introduced.

Reviewed model downloads can recover a missing Hugging Face locator inside the
existing worker Run. Bounded public metadata may locate the same filename at a
new immutable commit only when its LFS hash and size equal the frozen manifest.
Normal verification/publication, cancellation, resource admission and private
events remain authoritative. Catalog fingerprints and model coordinates do not
change. [Content-preserving recovery](plans/catalog-source-recovery.md).
The seven file-based media preparations share that storage/audit contract and
retain their existing assembly reserve; no separate transfer engine is added.

Guided model setup now receives explicit Runner host OS/architecture facts and
selects its matching native Mac engine profile. The existing pinned Qwen3 4/8/14B
weights have separate native CPU offers and RAM estimates; Linux catalog identities
remain unchanged. Engine and weight preparation remain independent: explicit
owned-file inspection without an SDK reports no runtime readiness, then ordinary
verification binds the prepared opaque SDK reference before model use. The shared
engine panel handles native SDK bytes/readiness/history separately from image
layers while preserving the same license consent and Task/Run controls.

Mac desktop image import and the existing Compose supervisor share process-local
Docker Desktop routing: an installed application CLI and explicit local Unix
endpoint. The child verifies the parent's discovered coordinates before starting
or inspecting containers, and retains the same target through bootstrap and
shutdown. No global context/settings, HTTP execution authority or Linux routing
changes. This prepares the [Mac consumer path](plans/macos-consumer-installation.md);
actual Docker Desktop transport and complete installation remain separate gates.

The Mac startup candidate checks its native bridge using the already verified
bundled application image, never a downloaded test image. The existing bounded
nonce/WAL/artifact protocol runs in an owned isolated child against fresh files
on the configured data filesystem before Compose starts. Stop waits for owned
cleanup. Private pending receipts prevent uncertain replay and allow recovery
only from a matching confirmed-clean result. The Linux consumer path and Mac
consumer admission gate remain unchanged.

Desktop update preparation has a trusted offline image command, separate from
workload/HTTP execution. It uses the existing launcher/migration locks, a verified
SQLite backup and an explicitly supplied Alembic staging connection. A durable
operation marker blocks supervisor and API startup, including a recheck after
waiting for the migration lock. Prepared data publishes only against its frozen
source fingerprints; interrupted publication can resume without re-execution.
Accounts, live login cookies, schedules and queued work are preserved rather than
normalized as in an explicit disaster restore. Native update consent, ownership
handoff and complete Mac qualification remain later installer steps.

Registry deletion uses account-scoped, versioned tombstones for Agents and Projects. Active work blocks removal; historical execution records keep their references. New work cannot reference deleted definitions. Repository files remain native and untouched. See [registry deletion](plans/registry-deletion.md).

New agent drafts preserve controller-parsed explicit user schedules over model defaults across ordinary, selected-source and repeat-analysis paths. Compact conversation cards activate the saved revision through the existing permission/readiness-checked API; draft creation remains disabled. See [conversation activation](plans/agent-chat-activation.md).

Image-agent proposals default to Qwen unless the user names another supported engine. Agent model selectors share backend-specific option cleanup; the typed image API keeps rejecting incompatible settings. Vertical agent media results use static positioning while Images keeps its sticky preview. See [agent image models](plans/agent-image-models.md).

Prepared speech engines expose a separate opaque identity for explicit model
bindings. A private index resolves that identity to the exact prepared Python,
ready receipt and fixed model view; the public value contains no preparation
Run/account coordinate. Read-only fallback admits an older active engine without
rewriting its metadata. Explicit adoption remembers the previous and new engines
before changing the active pointer, so later activation preserves existing
bindings. The catalog reports managed-engine readiness separately from an
externally configured speech default. New model installation/dispatch still
requires the reviewed source/graph/workload contract above.

Hardware comparison reuses the private model-inspection executor: a saved search
selects at most three bounded public source inspections under one Run and hardware
observation. Its structured result retains independently hashed immutable source
observations. Existing planning may select only one of those verified nested
observations; it does not resolve a moving publisher branch again. Partial source
unavailability stays explicit, while Stop, claim and administrator fences cover
the entire inspection. Comparison grants no installation or inference authority.

Discovered memory encoders reuse the bounded worker-side CPU service. A finite
E5 ONNX profile freezes the whole encoder, fixed tokenizer and export graph;
source/configuration estimates precede the existing download Run. An offline,
owned 2-GiB child verifies the complete graph and a normalized probe before shared
registry publication. Explicit administrator selection freezes that bundle in
ordinary account-private health/index/search Runs. CPU reservations also observe
the worker's cgroup limit. Installation never replaces current semantic settings;
FTS and existing CPU/endpoint configurations remain available. See
[encoder bundles and qualification](models.md#discovered-memory-encoder-bundles-candidate-under-qualification).

The native music preparation catalog now declares a finite ACE-Step 1.5 Turbo
BF16 diffusion slot. Its typed owned-model inspection reuses bounded SafeTensors
metadata validation and freezes the existing runtime, SDK and all 15 companions,
including trusted model Python. It does not activate a new music model or admit
publisher code. Source planning, installation and selected inference remain
separate stages. [Music slot](models.md#native-music-checkpoint-slot).

The discovered-music candidate composes the normal model downloader with the
existing `music_setup` prerequisite under one licensed Task. Native music engine
identities are opaque and independent of the configured default. A shared model
binding freezes the owned diffusion checkpoint and that engine; ordinary Music,
agent and conversation Runs snapshot both. The offline child verifies the original
complete engine/companions and selected weights, then substitutes only diffusion
in its private view. Explicit per-device GPU/RAM/offload admission, absolute
execution deadlines and owned-process inspection remain in the existing lifecycle.
[Candidate contract and qualification](models.md#discovered-music-bundles-under-qualification).

The avatar installation candidate connects source inspection and complete engine
preparation to shared avatar definitions. A typed read-only native capability
query resolves a selected checkpoint and opaque engine, independently of current
defaults. Avatars, reviewed agents and explicit conversation tools share that
selection; whole-recording plans retain it through speech preparation and resume.
Per-device VRAM, physical RAM, fixed CPU offload and complete disk requirements
are reviewed before transfer. A metadata match alone still grants no readiness;
selected inference remains subject to its separate native qualification gate.

Split-GGUF source inspection retains a bounded declared part manifest from the
same immutable publisher revision, including siblings of a pasted non-first file.
Files reference one shared manifest rather than duplicating its members. Source
advice uses the complete declared weights for disk lower bounds, while unknown
or incomplete sets retain unknown requirements. Filename grouping grants neither
native graph verification nor installation: existing fragment refusal stays in
place for incomplete or unsupported sets. Complete compatible installation is
described below.


Native split-GGUF admission now has a closed owned-object coordinate. The bounded
reader verifies every part's wire types/order/count, complete unique tensor
inventory, storage extents and first-part context. A Linux llama.cpp load binds
each immutable store object read-only under server-generated part names; request
replay freezes the whole set and inspection/Stop check its complete mount policy.
Per-device admission uses complete weight size, equal-layer rounding, shared
weights, Q8 context/state and runtime headroom, with a separate available-RAM
check. The native path is qualified against one pinned CUDA image; the complete
source installation and ordinary Chat qualification are described below.


The complete-source installation path extends the existing download
executor and model definitions. A closed publisher set becomes an owned binding
only after every object and the native whole-model proof pass. The physical
primary ModelFile size is preserved; complete size and immutable component
observations belong to the binding. Runtime source/handoff facts include all
parts without exposing private initiating Runs. A numeric SQL read preserves the
new bundle coordinate's exact timestamp double; legacy single-file source
serialization is retained. The source-installation gate is enabled after real public multipart download and
ordinary Linux GPU Chat/agent qualification. The native file context may exceed
the publisher config without changing the reviewed default; attention geometry
and sufficient native context remain required.


Single-file llama.cpp context/discovery estimates follow the native equal-layer
CUDA split: each selected device must hold an equal share, so usable aggregate
capacity is capped by the smallest selected device times the device count. Extra
VRAM on a larger device is not pooled into another device's allocation. Curated
equal-capacity presets and explicit CPU profiles are unchanged; native inspection
and actual runtime readiness remain separate from this pre-download estimate.


Additional complete GGUF definitions may share one physical ModelFile. Migration
0044 preserves a unique default definition per file and adds a unique optional
ordered-content binding key for additional sets. Legacy file UUID references are
unchanged; additional definitions use their own UUID in the existing llama.cpp
selection namespace. The optional logical ID is control-plane metadata only; the
Runner still receives its closed complete owned-object coordinate. Runtime reuse,
context history, reasoning and deferred resumes distinguish sibling selections.
Removed bundle definitions retain their identity and source binding; only an
explicit verified restoration re-enables that choice. No weights are deleted.


Publisher origin is a closed shared metadata projection of the verified source
snapshot and physical primary identity. Known curated legacy files require an
exact current catalog SHA/size match; unknown origins are not inferred from
private download Runs. Generated publisher URLs use validated HF coordinates,
never caller-provided raw recipe URLs. Update review pre-fills the existing
metadata-only discovery flow, with no background download or model replacement.

### Guided discovery entry

The model discovery entry queues one ordinary administrator-owned metadata Run,
not an installation. A capability and popular/recent preference select a pinned
runtime starting point plus at most two other public repository matches. The
existing bounded comparer inspects all three sources, freezes their observations
and applies actual hardware, disk and optional conversation-context budgets.
Starting points convey navigation rather than compatibility authority; unrelated
profiles cannot earn a fit for the selected capability. A publisher search outage
keeps the individually inspected starting point with a visible notice. Opening an
installed model's publisher-update link still only prefills the source; it never
launches inspection, download or replacement by itself.

Recurring reference-image agents reuse the existing preparation and image Run
lifecycle. The opt-in [generic variation contract](plans/agent-image-scenes.md)
plans only changes appropriate to the user brief, without assuming a human subject,
bounds owner-scoped completed-run context and keeps execution settings outside
model authority.

Agent media streaming retains one provider request across transient SQLite
contention: only rolled-back observations/event writes retry, bounded by the
existing deadline and durable claim/cancellation checks. The generic image-plan
compiler includes all declared invariants and changes in the single image prompt;
it does not assume a subject or add model-specific sampling changes.


The [durable conversation controller](plans/react-assistant-controller.md) candidate
replaces automatic keyword routing with selected-model infer → tool → observe
rounds. Each decision and capability is a normal Run; observing dependencies free
the worker while waiting, and scoped capability Tasks preserve their own metadata.
Frozen outcome kinds/counts and owned result aliases constrain subsequent actions.
This adds no framework, native authority or Chat/Work mode switch. Qualification
and deployment status are recorded in that plan.

The conversation reliability candidate replaces new-turn JSON tool selection with
LlamaIndex Core's actual ReActAgent single-step parser/formatter. The existing
Run engine alone validates, dispatches, observes and recovers work; framework
functions cannot execute. A separate protocol coordinate preserves queued legacy
Runs. Immediate results and future automation definitions are independently typed;
source-bound image drafts retain actual result hashes, compatible model settings
and exact cadence, and remain disabled for review. Bounded owned conversation
attachments and visible dialogue survive clarification and intervening text turns.
[Repair plan and qualification gates](plans/conversation-reliability-repair.md).

Configured and managed Chatterbox speech may explicitly select Polish or English.
The runner advertises English only when static inspection finds the bounded CLI
language contract wired into multilingual generation. The worker freezes that
source hash before dispatch; the runner rejects a changed or unsupported adapter.
Legacy requests remain Polish and keep their original serialization. Fish follows
the supplied text and does not accept this Chatterbox-specific option. Long
configured speech forwards the same language to every owned subprocess. The
app-owned configured adapter reuses the operator's existing Python/cache offline;
independent external speech scripts remain untouched.


Idle workers check the interactive queue every 150 ms using a read snapshot.
The check only wakes the ordinary scheduler. A blocked candidate cannot trigger
repeated ticks between heartbeats. For a self-contained question the model can
declare a single text outcome with a compact direct-reply hint. The controller
freezes that outcome, validates the normal `chat.reply` action and schedules the
same owned streaming child. Mixed outcomes, explicit sources, MCP scopes
and follow-ups to tool work retain the separate action step.

For short, self-contained conversations on a managed llama.cpp model, the
first ReAct decision can ask the same model for a compact decision before
sending the full planning schema. This includes follow-ups to successful
chat-only turns. The check sends the instruction and recent conversation,
bounded together at 8,000 characters, and requests up to 128 tokens. Only an
explicit single positive boolean can propose a text reply.

For a new turn without history, references, numeric quantities or captured
render settings, an instruction up to 2,000 characters can also receive a
single typed outcome, tool and brief. The offered pairs come from the current
tool scope and cover standalone image generation, music composition and
workstation inspection. Retrieved preferences are untrusted reference text.
More than 2,000 characters of saved content disables the compact tool proposal. The model chooses the pair. The controller freezes
the requested result first, then validates the proposed operation and
arguments against the scoped tools. The ordinary child, observation and
completion checks still apply. The model is instructed to defer compound or
uncertain requests to full planning. Negative, malformed, mismatched and
length-limited decisions cost one extra inference before normal planning.
Longer contexts and turns with explicit inputs skip the compact check.
The final reply retains the usual memory, authority and streaming path.

During decision inference, workers recheck the claim and cancellation every
250 ms and at stream completion. Warm chat and decision consumers look up
active runtimes first. Semantic recall reads matching vectors for current
owner-scoped entries in batches and verifies content hashes before scoring.
Each consumer rechecks all selected entries together against current ownership,
enabled status and timestamps, retaining their original relevance order.

Scoped reads reuse the structure of SQLAlchemy loader predicates with
scope-specific bound parameters. Each inherited record checks the primary
key of every required parent. Account and backup predicates still read the
current transaction. Migration 0056 adds indexes for parent, conversation,
task, executor and artifact lookups within an account.

The controller signals a queued reply in the transaction that creates its
message. The UI discovers the visible child through conversation detail. Chat
SSE checks authority and events in one fresh read snapshot per batch, polling
chat every 80 ms. The worker measures its 100 ms delivery interval from the
last successful flush, including time spent waiting for the model. The UI
replays ordered deltas over a matching partial message, rendering once per
animation frame. Periodic and terminal snapshots reconcile gaps, redacted
events and final state. A new account or Run cannot inherit another stream.

Streaming Chat retries short SQLite persistence checkpoints independently of its
one provider stream. Every update verifies the original worker/claim and a
nonterminal Run in the same transaction. Received batches remain in memory until
commit; silent waits reserve no writer, and recovery cannot be overwritten by a
stale stream. Controller observations retain structured failures while bounding
prompt excerpts. Working software requests remain project/code/file outcomes,
with existing owned workspace and validation services.
[Repair and verification](plans/assistant-website-recovery.md).

Native local coding bounds SSE transport independently of decoded proposal
content: repeated token metadata is not code. Transport remains capped at 16 MiB,
decoded UTF-8 content and individual events at 2 MiB, alongside the existing
model output-token budget, timeout and confirmed-completion checks.
The single-message, JSON-only coding bridge admits a separate 16,384-token output
budget. Ordinary Chat retains its 8,192-token maximum; this does not change model
context/VRAM admission or selected-path authority.
Owned llama.cpp coding proposals use a Runner-constructed JSON schema for the
bounded selected-path list. This constrains decoding; the canonical proposal
parser and checked filesystem application remain the permission boundary.


[Speech volume finishing](plans/speech-volume-leveling.md) runs in the control-plane
worker on app-owned artifacts, using a fixed CPU filter policy. No model, network,
GPU, host command or user-defined filter is involved. Database transactions close
before DSP; cancellation, source identity and the worker claim are rechecked
between bounded processing steps and before publication. Native model outputs
remain intact. Library repair creates an owned Task/Run and separate derived
artifact. MP4 processing copies encoded video packets and checks their timestamps;
already processed canonical speech is inherited by avatars without double processing.

[Desktop automatic updates](plans/desktop-auto-update.md) extend the existing
trusted installation layer. Administrator-owned maintenance Runs freeze the
official release observation; an independent native owner performs bounded,
verified package preparation and the existing preserving offline image update.
The Runner bridges finite messages to the supervisor's private socket and never
accepts shell commands, destinations or arbitrary publisher URLs. A short global
idle gate participates in atomic claiming while preserving queued Runs. Recovery
inspects the same native operation rather than redispatching installation. Native
Linux and dedicated Windows/WSL application are qualified through preserving
package/restart/recovery exercises. This does not enable the Mac installer or
change external runtimes.

The [Windows handoff](plans/windows-auto-update-handoff.md) transfers
only the approved installer over finite ordinary-guest WSL stdin/stdout operations.
A separate SID-private native owner independently checks the official publisher,
waits for normal Stop and UI-lease release, runs the per-user installer silently
and verifies its retained publisher registration. The existing preserving guest
transaction retains the original old/target pair and database backup proof.
Automatic target startup and actual native/guest health precede Run completion.
Neither a Windows-drive mount nor WSL interop is enabled.

### Studio motion renderer

The [Hyperframes renderer](hyperframes-renderer.md) uses the native Runner's
owned process lifecycle and one fixed, network-disabled CPU container. It
compiles typed scenes into trusted local HTML/GSAP, combines frozen image/video
assets and an already-mixed soundtrack, and verifies full-HD exports. It is a
rendering component connected to saved materials through a typed API/worker
export bridge. Actual shot/audio orchestration and Chat integration remain
subsequent increments. The control plane receives no Docker
socket or new execution privileges.

Studio [materials and editorial versions](studio-materials.md) persist independently
of software repositories. Owner-scoped planning Runs use the existing local
provider/model lifecycle and save immutable brief/identity/source snapshots.
Typed storyboards separate planned visual and audio work from actual completed
child Runs; the editor never presents a plan as rendered media.

Studio exports freeze the saved revision and actual owned image/video/audio
sources, reserve the combined 4352-MiB native/container budget and publish the
verified output into the existing Library. Missing native dispatch records are
fenced before release; uncertain cleanup retains resources. The Docker image
shares only the pure composition contract, without native execution modules.

An optional typed presenter layer freezes one completed owned video or a bounded
contiguous sequence and a finite placement. The trusted compiler reserves a
separate region beside/below the story
and places one muted video on the whole timeline, retaining the original mix.
The renderer inspects actual source coverage and nonoverlapping layout before
publication. An unused layer is omitted from serialization so old request hashes
remain valid. Manual export selects existing Library footage. Automatic generation
is an optional stage of the existing whole-material production coordinator.

The queued `studio_narration` CPU step prepares the next postproduction boundary:
one clean stem and contiguous speech parts from a successful measured soundtrack's
frozen cues. It reuses the exact scene/cue PCM edit, without synthesizing speech
or including the music bus. Sources, hashes, ownership and the measured revision
are rechecked before publication. Intermediate artifacts retain lineage and are
inspectable through Runs. Parts respect the existing sixty-second Sonic input
bound while preserving the complete film timeline. Only this pure local PCM
step can requeue computation after worker loss; native avatar execution retains
its independent inspection-only recovery.

Optional production presenter settings freeze an owned portrait and the actual
Sonic model/recipe. The CPU preparation step normalizes PNG/JPEG/WebP to the
bounded Sonic canvas without changing the original. Each speech part queues one
ordinary whole-recording avatar Task, using the same portrait and captured
model, with no repeated TTS or voice finishing. The existing closed child registry
provides Stop, claim-fenced coordination and reuse of complete parts. An uncertain
native launch cannot be replayed. Exact editorial intervals drive the muted
presenter sequence; the original mastered mix remains the only final audio.
The production editor and semantic assistant share this coordinator. Presenter
aliases are resolved separately from story footage, without a keyword router.
Complete generated-film quality and fresh renderer installation remain separate
qualification gates.

Saved-shot production reuses `create_image_run` or the existing segmented-video
Task graph; it adds no inference adapter. Account image defaults remain authoritative
unless explicitly overridden. Immutable shot/revision/source coordinates follow
every child Run and output; source bytes are rechecked before dispatch and
publication. A shot's Stop cancels its entire Task and leaves other materials
alone. Editorial plans and actual generated takes remain distinct in the UI.

The Studio soundtrack assembler is an ordinary CPU worker Run over completed
owned PCM, like existing waveform/voice finishing operations. Header/hash
snapshots and measured utterance durations precede editing; an immutable derived
revision records extended timing. A bounded streaming resampler and disk-backed
two-pass bus provide exact 48-kHz stereo output, music ducking/fades and one
global peak adjustment. Publication verifies sources and the worker claim under
Task Stop serialization. No host paths, native launch or external inference are
introduced by this assembler; speech/music generation remains separate children.


Studio sound production composes existing speech and music executors through
short transactional `studio_audio_step` Runs. Native generators remain distinct
children with their own resource, cancellation and recovery contracts. Measured
complete narration determines score duration before the existing CPU mix; a long
first passage may produce a separate bounded lossless reference for consistent
later speech. An expired SQL-only queue-publisher lease can be requeued only
without dispatch/PID evidence and under the same owner/Task Stop fence. This does
not replay media generation. Saved and measured versions, actual takes and
playable soundtrack results remain inspectable through the ordinary API/Library.


The Studio export workspace shares the chosen image/video takes with its shot
previews and uses the existing immutable render request. A private, bounded
material/revision history returns only complete live MP4s from successful render
Runs; generic owned Run cancellation supplies Stop. Playback/download needs no
running inference/renderer, while new exports require actual native readiness and
complete saved inputs. This adds presentation and metadata inspection, not an
execution adapter or additional host authority.

Studio export can adopt an existing compatible local renderer through the ordinary
administrator-owned runtime preparation lifecycle (`motion_setup`). The control
plane passes only a fixed profile, manifest fingerprint, Run identity, deadline
and setup permissions over the private socket. Native metadata publication binds
the actual image, packaged recipe and local daemon; native rendering retains its
separate resource, source, Stop and cleanup contract.

Missing engines use the same `motion_setup` Task. A 256-MiB owned native helper
prepares two serial two-GiB CPU containers from fixed official base digests and
packaged source/lockfile archives. Existing setup admission reserves their combined
2304 MiB; rendering retains its independent 4352-MiB reservation. No BuildKit job,
host SDK/package installation or control-plane Docker access is introduced.
The helper journals stage intent, checks the exact container/image/daemon policy,
commits one finite renderer image and removes its owned stages. A surviving or
completed helper is inspected after worker/Runner loss; an uncertain operation
cannot be replayed. Native observation publishes the atomic shared selection only
after result verification and cleanup. Existing compatible images take the
activation fast path. [Preparation contract](plans/studio-renderer-setup.md).

Whole-material Studio production uses short durable `studio_production_step`
Runs and dependencies. The existing audio, segmented-video and render Tasks keep
their own execution/recovery contracts. A verified registry binds each newly
created child Task to its originating owned coordinator; Task-wide Stop follows
only those links. Narration produces measured timing before footage publication.
Continuation freezes the same editorial/model request and rechecks reusable
completed sound/visual sources; it does not replay successful inference merely
because a later export failed. No new execution service or schema is introduced.


The conversation Studio bridge uses the existing LlamaIndex ReAct interpretation
and dispatch, with a frozen `studio_material` outcome. A local owner-scoped brand
catalog supplies aliases and immutable identity/default snapshots; it is not
sent to external providers. The composed `assistant_studio` tool queues the same
local director and whole-film services. It releases its worker while waiting,
uses a closed owned child-Task registry for Stop, and projects only the complete
rendered MP4 into the conversation. SQL-only publication may recover without
replaying inference. Individual raw clips and storyboards do not fulfill the
material outcome; original outcome indices separate multiple brand requests.


For a presenter-led film with cutaways, the assistant binds a separate WAV
sample to the narration settings and a portrait to the avatar profile. The
director reserves the two outer graphics scenes for the presenter. After
speech measurement, the narration worker seeks to the exact first and last
intervals of the same 48 kHz stem. Only those two intervals require avatar
inference. The production coordinator binds their adopted video IDs in a
private render receipt. The native compiler draws the middle illustrations
on the existing seekable GSAP timeline and mutes both presenter clips. The
single final mix continues across every cut. A revision can reuse the clips
only under Studio's existing exact audio and timing contract.

For speech-timed graphics with a Fish recording and at most 1,200 input
characters, the audio root freezes one complete script including delivery
hints. A single child produces the WAV. The mixer binds it at scene zero,
distributes the measured frames by spoken character count and reads one
uninterrupted cue for both the final mix and clean presenter stem. Only
the outer edges have cue padding. An edit cannot reinterpret independent
cues as one take or vice versa. A new spoken word target in a conversation
requires a matching quote from the current user instruction.

New Studio soundtrack coordination pins a fixed publishing-volume profile. The
same CPU mix Run measures canonical PCM with packaged libav EBU R128 metadata,
applies bounded global gain plus oversampled peak limiting, remeasures the output
and verifies unchanged sample coverage and source hashes before publication.
Stop/lease checks remain active for every streaming pass. Old requests and queued
coordinators preserve their original policy; there is no new execution boundary,
media service, model download or arbitrary filter argument. The observed
before/after report distinguishes target loudness from attained loudness.

Studio conversation revisions retain the same execution boundary. A bounded,
local-only catalog captures completed same-account, same-conversation material
versions and immutable export/revision provenance. Semantic intent selects an
opaque captured alias; the normal Studio wrapper revalidates it before enqueueing
a parented director plan. Caption/identity edits reuse actual completed Library
sources and an exact-compatible soundtrack/presenter through normal production
and render validation. A different brand creates a copy. The original Tasks stay
historical inputs, outside the new Stop registry. See
[the revision contract](plans/studio-conversation-revisions.md).

The conversation's public-image flow composes ordinary typed search/import Runs
with existing image executors. Canonical imported references, provenance and
thumbnails belong in Artifact storage and are visible in chat/Library. An explicit
web reference contract requires import before transformation; it does not treat
an original downloaded image as the completed edit. Clipboard attachment events
reuse the existing browser attachment pipeline. See
[the 0.6.1 contract](plans/chat-web-images-and-clipboard.md).

Qualified recurrent portrait support adds a second finite generation geometry over
the same owned SVI engine and six-component binding. Typed capabilities,
orientation-bound motion conditioning/checkpoints, immutable timelines and
model-aware workspace/agent controls now agree on the requested format. Studio
requests that same explicit portrait capability. A cached landscape observation
cannot authorize portrait, and saved unsupported choices remain visible for
correction. It adds no execution service or arbitrary model graph. Both native
qualification gates now admit this fixed Linux profile after complete local
checks and real visual qualification. A matching installed engine and current
resource/source admission are still required. See the [long-video plan](plans/long-video-temporal-quality.md).

The staged conversation bridge freezes at most sixteen registered video choices
from metadata at enqueue, including an explicitly selected choice first. Local
planning sees bounded names, conditioning/workload hints and the user's reviewed
video settings. Closed model aliases are rechecked before binding ordinary film
Runs; selected native capabilities supply the sampling recipe and orientation.
No hardware probe or inference runs in the enqueue handler. Unsupported or
changed choices refuse rather than falling back to the default 5B engine.
Personal cross-conversation memory is account-private control-plane metadata.
Opt-in successful-turn capture, bounded history learning and pre-inference recall
reuse durable Tasks/Runs and existing local providers/CPU embeddings. Structured
proposals require exact owned user-message evidence; consolidation, consent and
source/version checks remain server-owned. Workers record recalled context and
sources separately from immutable queued messages. Manual corrections, disabling
and hashed-topic forgetting fence automatic updates. No inference runs in HTTP
handlers, no vector service is added, and project/agent scope stays explicit.
See [personal memory](plans/personal-conversation-memory.md).

## Meeting devices in Talk

For FlashHead calls, a Runner with both verified speech components advertises an optional Whisper Small fallback. After the LLM loads, the worker chooses a face and voice GPU using free VRAM and freezes the transcription placement in the allocation. If Turbo cannot fit, only the recognizer moves to CPU. The fixed RAM reservation and both exclusive device locks remain in effect.


An explicit meeting request freezes the detected camera backend on the Talk
Run. After model startup the live supervisor launches one more worker in
the same memory scope. The worker starts PipeWire and GStreamer before the
Run reports readiness. The browser acknowledges displayed frame numbers
on the authenticated Talk stream using its audio clock. The broker retains
up to 160 recent renderer JPEGs and pipes selected frames to the worker.
A one-byte flag selects the fixed AI label on the 640 × 480 YUY2 output
at 25 fps using V4L2 or PipeWire. Two independent
PipeWire loopbacks connect Voice to Mic and Meeting to Return. The browser
routes speech only to Voice and captures only Return. Optional headphone
monitoring taps both paths without feeding them into the avatar input.
The avatar-only browser window is an alternate video path for screen sharing.


The meeting worker checks the PipeWire graph off the video thread every two
seconds. It reports changes in the active input link to the virtual Meeting
sink over its existing stdout pipe. The broker forwards the connection state
on the authenticated meeting stream, independently of speech turn numbers.
The browser measures incoming signal level from its existing Return capture.

For FlashHead, the broker can offer one speech continuation on the current
turn. The client keeps its text until the next offer acknowledges consumption.
If completion wins that race, the client can speak the retained text as a
new turn. Synthesized fragments share the same 24-frame render windows and
sample clock. Each synthesis stays within 55 seconds. A continuous reply
can cover up to five minutes of sample positions without growing the queues.
When less than one phrase budget remains, the client retains the next phrase
for a fresh turn. Interrupting clears the pending continuation at both ends.

### Video only in Talk

The mic_avatar live Run reserves one or two GPUs and freezes a portrait, a managed
LivePortrait install, the expression encoder and the camera backend. Free GPUs are preferred. A camera may share an owned ready llama.cpp GPU after
checking its active load, GPU UUID and free memory. An additional avatar GPU
lock protects the camera independently if that load stops.

Chrome sends 640 mono PCM16 samples at 16 kHz every 40 ms. The broker keeps
a rolling 640 ms window and replaces pending renders with the newest window
when the renderer falls behind. Wav2ARKit estimates speech expressions with
one frame of lookahead. LivePortrait renders continuous lip, gaze and head
motion from the fixed portrait. Each available renderer takes the latest unclaimed window. The microphone sequence number drives the same gestures on both GPUs. Late results that would reverse time are discarded. The broker sends each published JPEG to the
supervised camera and independently to the preview. The meeting app captures
the original microphone directly, so video can trail the voice under load.

### Reference-led films

Chat binds the reference and optional brand artwork to separate input aliases.
A new Studio production can place an owned reference Task before planning.
The worker uses the existing local vision loader and an in-memory contact
sheet. It estimates cut spacing and, when possible, musical pulse. The director
receives descriptive observations and timings. It writes one original action
per planned take. The compositor gets the supplied artwork on a fitted card.
Only this card can enter the new storyboard as an existing visual. Ordinary
Studio music, shot, export and Library workflows handle the result.

### Documentary archive and picture edit

An optional public topic assigns a single episode. A scheduled follow-up
discovers a new subject from public signals. An assignment never silently
switches to another story. An invalid outline can be corrected twice with
the same evidence, but an explicit finding of insufficient evidence ends
the attempt. The editor requires three distinct publishers, including two
for the central event. It can compare a chapter against extracts ordered
by the model, redraft an entire passage and check the new lines against
sources again. These checks reduce errors but do not establish truth or
guarantee the independence of publishers. An editor should verify the
source notes before publication. For long articles the documentary
reader samples contiguous passages throughout a bounded window. A final
read can cut entire redundant statements uncovered by evidence corrections. Omitted stretches
are marked and cannot be joined into a new catalog phrase. Earlier
chapters can contribute spare narration time to shorter later chapters.
The assembled film and standalone shorts can receive a joint review for
missing outcomes and inconsistent claims. Changes are checked again
against excerpts and receive new camera directions before adoption.
For up to four chapters the editor first tries a complete spoken
reading with the shorts in the same response. It works from the first
four selected reports. A continuity edit is followed by attribution to
server-numbered passages with page offsets. Each chapter and short still
requires two publishers. An independent check can remove unsupported
sentences. Shot boundaries carry all the references of the paragraphs
they intersect. Repairs for copied language go through the separate
claim checks again. The camera and title passes cannot rewrite this
reading. If the editor cannot validate the reading in four attempts,
or the script is too long to request together, it uses the chapter
workflow below.

The outline records the destination of the last chapter and can carry
a verbatim request for shorts separately from the long-film brief.
The editor can rehearse a new continuous reading of each chapter and
short from the evidence behind the draft. Each short also gets a fresh
search of the retrieved reports for its assigned mystery. The writer and
reviewer see earlier shorts to avoid telling the same story twice.
The model can select a small set of approved film scenes for an
independent five-sentence reading. A new opening question can be checked
against the exact cited passages of those scenes. If necessary the editor
can instead use complete, ordered lines from the film itself, with
their original evidence, a new verified question and fresh shot directions.
These excerpt shorts may share wording with the film. They still require
a separate check that the excerpt answers the question.
A short flagged as a duplicate needs a distinct verified replacement
before the editor can commission media.
If verification leaves a short read, the editor can insert separately
checked details between complete sentences, preserving the original
evidence offsets, opening and payoff. It verifies the new lines,
checks the opening, reviews the whole passage and directs new shots
before adopting it. A later location check can narrow a reported position
or phase that could not be found in the cited passages. Replacements
still require a fresh claim check. A comparison against the central
reports can trim conflicts or repetition, preserving the first and last
lines of each cut. If either end did not pass, the editor
commissions a cold opening and payoff together for that cut. The editor
sees retrieved reports even when previous trims removed the only
reference to an outcome. It sees the retained body without a discarded
opening or a second opening question.
It checks each proposed change separately and applies the pair only when
both can be substantiated and directed. An additional resolution check
can append a missing outcome after independent source and continuity
checks. It pitches titles and short
thumbnail headlines from the resulting script. A separate read selects
a pair and individual short titles by index. The original titles remain
available as fallbacks. The chosen cover text travels with the source notes.

For eligible local GPU models the editor requests up to 32,768 tokens
within the hardware budget for the evidence and writing passes. Existing
larger contexts, managed presets and vision profiles are preserved.

For an archive-enabled episode
with local vision available, the editor scouts the catalogs before outlining.
The writer sees possible visual subjects, while the evidence review still
requires retrieved articles. Only the editor has network access for this
work. Catalog labels are untrusted hints. Where the first page contains
many matches the editor can read up to four pages of the principal photo
collection within the same request budget. A local model compares captions
against source excerpts, neighboring sentences and locked lines. Its edit
plan can only reference bounded catalog and line indices. A second
pass over larger selections compares the event and phase shown with
the spoken moment. For a group introduction, two reported names must
also appear in the caption before the image can be nominated. Where a catalog
caption is available, a generic illustration requires another visual check
for changes of subject, setting or event. The editor records normalized local excerpts
with provenance. After the script is locked, sparse scenes get another
catalog search using phrases verified in the public evidence. The editor
can reuse matching archive downloads from prior successful editor runs
by this same owner. Both new and reused records go through placement and
local visual inspection again. A covered shot needs no generated
background in a voice-over episode. A verified photo supplies a Library
shot or a full-duration insert, and motion graphics cover any space around
short moving excerpts. The episode reports actual insert seconds over all
cuts separately from the number of candidates found in this Library.

When a large fast-start reel supports byte ranges, the
editor uses the packet index when available to sample different positions
with a bounded sparse reader. Each
sample records the URL, ranges as offset and length, digest of concatenated
bytes in listed order and source start time. The editor also searches
selected institutional film collections on Internet Archive. An exact
event match lets the editor sample the reel before deciding where any
one shot belongs. It can take two disjoint shots from one range, and
reuse prior shots while exploring other sections of the same reel.
Reviewed footage may run to the end of the voice cue, up to 340 frames
at 30 fps. The episode records moving archive frames per cut separately
from total archive time including photographs. When a local vision review
proposes movie excerpts, a separate local text review compares the blind
observations with the narrated setting and phase. A second comparison
with the script in order checks for premature reveals. It can veto an excerpt
independently for each cut, but cannot add a new placement. Missing or
failed decisions exclude that footage. The episode producer can enqueue a
local vision review before commissioning the chapters. A blind inspection
precedes comparison to up to four lines for photos or five for video
in the film and two in the vertical cuts. Approved team introductions and
moving footage have priority over general establishing shots. A source may
appear once in the film and once in a short with independent checks. An inconclusive review
does not replace a generated scene. Approved photos can supply a Library
shot directly. The default excludes identifiable people. A separate per-episode
choice permits original group photos and team scenes for editorial use. Featured
individuals are still excluded. Group imagery goes directly to the final
edit with no crop or animation of the subjects and stays out of the
thumbnail source. The option resets for scheduled episodes.

The director works on up to six locked lines at a time with the preceding
dialogue and subject. An archive-enabled production with local vision can
inspect three samples per shot from the bound chapter exports. The model
describes them before seeing the narration. Explicit visual conflicts
receive animated typography using the actual spoken words, preserving
presenters and approved inserts. Missing or inconclusive verdicts leave
the underlying footage unchanged. This check is a sample, not a guarantee
of historical accuracy or absence of artifacts. The final pass animates the stills, preserves wide compositions
and times extracted terms to estimates from the narration waveform.
Measured voice durations set the actual insert windows. The picture pass reads owned artifacts, preserves the encoded
audio and publishes the film, vertical cuts and source notes together.

### Production entry points

The [creation workflow catalog](plans/creation-workflows.md) connects installed
coordinators to Workflows and the existing Studio and Chat inputs. Discovery
is read-only. Chat snapshots eligibility from the actual source, voice and
web selection. Existing queues, checks and output ownership remain in force.
