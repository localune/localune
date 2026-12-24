# Studio materials and editorial versions

Studio materials are independent of software Projects and Git. A material has
an optional creative project, a brief and format/aspect/length/audio preferences.
Its immutable editorial revisions retain the exact brief, preferences, identity
snapshot, source observations and parent version. Archiving preserves history;
optimistic edits cannot overwrite another browser's newer work. Creation and
revision receipts are idempotent. Migration 0047 adds separate collections and
does not rebuild existing creative sessions or change their generators.

The account policy treats materials as private roots and revisions as inherited
records through their material and optional source Run. A foreign project,
revision, source Artifact or Run cannot be attached. Administrator inspection
remains explicitly read-only. Library sources are live image/MP4 artifacts,
canonical below app storage, hash-observed and checked again in the worker.

`/studio` and each project list materials as well as existing creative assets.
A material opens a storyboard workspace: numbered shots, their narrative
purpose, visual direction/framing, on-screen text, narration and sound direction.
Scene edits/reordering create a new version. Earlier versions remain selectable;
unsaved edits block replanning/version switching. Materials can be archived and
restored. Desktop gives the storyboard the main area; mobile presents a saved
storyboard before the refinement controls.

The director is a normal queued `studio.plan` Task/Run, executed by
`studio_director` through the selected local provider. Managed llama.cpp uses
existing model preparation, dependencies and resource ownership. No inference
runs in an HTTP handler. Streaming has cancellation, a twenty-minute absolute
budget, a bounded response and one schema correction. Success stores a JSON
Artifact, a revision and structured events. Failure/Stop retains existing
versions and never publishes a partial plan as generated media.

The structured storyboard separates narrative intent from runtime settings.
Each shot chooses planned image/video, an existing Library source or deliberate
editorial graphics. It includes framing, motion, timing and actual spoken words.
No shell, HTML, tools, arbitrary source paths or URLs are executable input.
Requested voice/music policy cannot silently disappear. Sources can only come
from the supplied owner-scoped catalog. Source descriptions are not claimed as
visual inspection; model output is a plan, not evidence that assets were made.

The typed export bridge now accepts a saved revision with actual owned media
bindings and a complete soundtrack. It enqueues a normal `motion_render` Run,
reserves 4352 MiB and dispatches through the private Runner socket. A planned
video shot requires real video; missing footage cannot become a text template.
The soundtrack must contain exactly the saved frame coverage in 48-kHz stereo
PCM. Source hashes and the frozen storyboard are rechecked before dispatch and
Library publication. The export retains its revision, identity and source lineage.

A lost launch reply leads to observation, never replay. A missing native record
must be cancellation-fenced before release; unreachable or unconfirmed container
cleanup retains reservations for inspection. The control-plane image includes
only the pure composition contract, never native launchers or Docker authority.

Private actual API/worker/Unix-socket qualification on 2026-11-11 produced a
1080×1920, 30-fps, 180-frame MP4 with real image/video sources and calibration
audio, adopted into the private Library with verified cleanup. Fake tests also
cover ownership, changed sources, lost replies and uncertain cleanup. This is
integration evidence, not a professional complete reel or generated narration.

Saved image/video shots now enqueue their existing generators from the storyboard.
Each take has its own ordinary Task and inspectable Runs, with frozen revision,
identity, direction and reference observations. Images use the account's
per-operation default or an explicit compatible model; reference shots use
Recompose. Generated footage uses the existing real continuation/assembly graph
for the full requested coverage, not a still or repeated short clip. A retry of
the same receipt keeps its identity/seed; a new take changes supported seeds.
Concurrent duplicate active work is refused. Stop applies to all stages of that
shot, preserving other materials and earlier takes.

The storyboard shows actual image/video previews, take comparison, Library links,
progress and model choices on desktop/mobile. Unsaved edits cannot launch media
against the saved version. Archived materials retain their results. Existing
video runtime limits remain explicit: at most sixty seconds per generated shot,
one optional first-frame reference and native widescreen footage. The final
portrait composition does not imply native portrait inference. Full-image
prompts retain the supplied generic subject/framing/brand direction, without
person-specific presets. Runtime video prompts have their existing 2000-character
budget; over-budget directions are rejected rather than silently truncated.

Private actual browser/API checks exercised generation enqueue/Stop, existing
approved SFW fixture previews/take comparison and desktop/mobile layout. This is
not a claim that new image/video inference was performed in those UI checks.

A queued soundtrack assembly API now measures completed owned PCM cues before
editing. It preserves every spoken sample, extends scenes where necessary and
saves the measured edit as a new immutable revision. The score must cover that
whole edit; short music is rejected, never looped invisibly. A streaming local
worker mix applies smooth cue-level music ducking, opening/closing fades and one
global peak adjustment. Two disk-backed streaming passes avoid source-sized
arrays and per-block pumping. Output is exact 48-kHz stereo PCM, with source
lineage, measured timing and mix settings in Library. No external tool/network,
GPU, executable filter string or extra native privilege is involved.

Mixing checks sources again before publication and fences results by worker
claim and Task Stop. A failed/canceled mix keeps earlier revisions and deletes
its private scratch files. Synthetic PCM integration tests cover resampling,
complete narration, voice/music policy, peak control, ducking, privacy and Stop;
they do not qualify generated voices or subjective final soundtrack quality.

The saved storyboard now starts a durable speech → measured score → final mix
production. Each spoken cue uses the existing local speech executor; the first
generated narrator becomes the reference for later cues, or the chosen Library
recording remains authoritative. Structured director delivery selects the declared
local expression/pace controls. Music follows the single saved Music direction,
with optional runtime/level choices. It is generated only after actual utterance
measurement, and the final mix retains all completed narration. No model inference
runs in the enqueue-only coordinator or HTTP request.

A first passage longer than the existing sixty-second voice-reference limit is
kept in full. A separate CPU Run prepares a lossless fifteen-second reference for
later speech, with frozen source/parent lineage, bounded streaming buffers and
Stop/claim fences. The complete original cue remains the narration source. A
selected Library narrator must already satisfy the existing 0.1–60s/20-MiB speech
contract, checked before queueing. This is voice consistency, not word truncation
or an additional voice model.

Only SQL-only coordinator publication may safely requeue after an expired lease;
actual voice/music/reference generation retains its ordinary execution/recovery
contract. Whole-production Stop preserves completed cues. The UI shows real
progress, take comparison, playable results, model/reference choices and an
explicit action to apply the immutable measured edit. That timing-only revision
retains its verified actual visual takes; rewritten storyboards do not inherit
unrelated footage. Short existing footage is flagged for a longer take. Failed
production retains completed artifacts but does not yet resume them in a new
production request.

Fake-generator/real-PCM integration covers the complete durable chain, private
status, Stop, SQL-only recovery, narrator continuity, long-cue reference sampling
and unchanged full narration. Actual browser/API checks play a calibration WAV,
apply measured timing while retaining both existing approved visual fixtures, and
inspect desktop/mobile settings with no overflow. These checks performed no new
speech/music inference and do not qualify subjective audio quality.

The export workspace shares selected takes with shot previews and freezes those
exact choices in the existing typed render request. Missing footage, short known
clips, missing measured audio, unsaved edits, active generation and unavailable
renderer readiness gate submission. It never silently replaces a selected deleted
take or substitutes an image for video. An advanced option accepts an owned final
WAV; the server still enforces exact complete 48-kHz stereo coverage. The private
export history exposes only live complete MP4s from successful render Runs.
Earlier versions, playback, authenticated downloads and Run inspection remain
available even when a new export cannot run. Stop uses existing owned Run
cancellation. No new executor or native privilege is added by this UI.

Private actual browser qualification plays the previously qualified six-second
1080×1920 composition with calibration audio, tests authenticated range/download
and inspects desktop/mobile layout and expanded options. Its real unavailable
renderer remains unavailable. This is UI/fixture evidence, not new model
inference, a fresh render, or professional-film acceptance.

Full-material automation, guided renderer preparation and Chat project inference
remain in development. Final publication-quality acceptance requires a complete newly
generated voiced/scored reel and educational film with full playback/visual
review, not just a valid storyboard or fixture export.

## Whole-film production

The saved storyboard now has a **Produce film** action. A normal queued
production creates sound and a measured edit before generating footage, then
exports completed selected takes and the full soundtrack. Individual shot,
soundtrack and export controls remain available. The material's original version,
source observations and chosen model settings are retained for inspection.

`POST /api/studio/materials/{id}/produce` accepts a submission UUID, saved revision,
optional selected takes and local generator choices. It performs metadata/readiness
inspection and queues work; inference runs only in existing workers/Host Runner
executors. `GET /{id}/productions` reports the complete owned Task graph and actual
finished MP4. A successful coordination Run alone is not a completed film.

**Stop production** follows verified owned child Tasks, including video segment
plans. **Continue · reuse completed media** starts a new attempt of the frozen
request and preserves complete sound and takes. If speech failed partway through,
completed spoken cues can be reused with the same narrator; modified or unavailable
sources cannot silently enter the next generation. A short implicit video take
can be replaced by longer footage for the measured narration. An explicitly
selected short take needs review instead of silent looping, padding or substitution.

Qualification uses temporary databases and fake image/speech/music/video/export
executors, with the actual PCM mixer and ordinary queue/dependency services.
Desktop/mobile browser checks cover the real account/API and unavailable-export
state. These checks do not qualify a newly generated professional film, portrait
video quality, fresh renderer installation or a production rollout. The complete
Creative Studio delivery goal remains active.

### Generate a speaking presenter

In the material's production panel, open **Create a speaking presenter**. Upload
or choose a clear portrait, choose an installed avatar model and leave placement
on Automatic, or place the presenter beside/below the story. Use narration or
narration with music in the saved story settings. Production becomes available
when both the avatar model and current Studio renderer report readiness.

Studio uses the film's actual measured speech, including pauses. It generates
the presenter in bounded parts for longer films, keeps the story visible and
retains the original soundtrack exactly once. There is no need to create a
separate voiceover or avatar first. The original portrait is preserved; normalized
inputs and generated parts remain inspectable in Runs, while the finished film
appears in Library. Continuation keeps complete unchanged parts. Stop applies
to the whole owned production.

In the conversation, attach a portrait and explicitly ask for a speaking
presenter in the reel, lesson or presentation. The semantic assistant can pass
that supplied image to the same workflow without treating it as story footage.
This development workflow is under real generated-film qualification; it is not
part of the published 0.5.0 installer.


### Make an illustrated avatar film from one message

In a local conversation, attach a face photo and a clean, authorized WAV voice
sample. A short example in Polish follows.

> Zrób kwadratowy film po polsku na podstawie mojego zdjęcia i próbki głosu.
> Niech mój awatar zacznie i zakończy film. W środku pokaż na animowanym
> schemacie, jak światło załamuje się w pryzmacie. Niech cały czas mówi
> moim głosem. Użyj wysokiej jakości awatara.

An English prompt can also specify a script, aspect ratio or target duration.

> Use my attached portrait and voice to make a short English film about
> recording music at home. Open and close with my talking avatar. Cut to
> animated graphics of the recording process while I keep speaking.

The Studio director writes a scene plan. The first and last scenes are
narrated graphics placeholders whose titles label the shots in the editor.
The finished film replaces each placeholder with a talking portrait.
At least one narrated graphics scene goes between them. The director can
choose animated diagrams, waveforms, chat bubbles, layers, a processor or
an orbital system. Other shots can use normal Studio media. Each on-camera
shot may last up to 60 seconds. A standalone film without a specified length
follows the recorded speech. For a fully narrated graphics sequence with a
Fish voice sample, Studio can read up to 1,200 characters (including style
directions) in one take. It estimates the visual cuts from each scene's share
of the spoken text and adds no silence between scenes. Longer scripts,
Chatterbox, mixed footage and fixed-duration edits keep separate cues.
Explicit durations may grow to keep complete words. To supply an exact
script, quote the words to speak. Give a word count only if you want Studio
to enforce a length constraint.

The local speech engine uses the supplied voice on every cue. English and
multilingual narration default to Fish S2 Pro, Polish to Chatterbox. A request
can explicitly select either engine for English or Polish. Revisions retain
the original engine. Quality selects Wan S2V FP8, Q4_K selects the smaller
Wan S2V profile, and standard and fast select Sonic. Prepare the selected models and the current Hyperframes
renderer on this machine first. The rendering recipe includes the new local
illustrations, so installations with an older renderer need to prepare it
again. No model or renderer is downloaded by the prompt itself.

This is a conversation workflow. The manual presenter placement controls
still create a continuous overlay. The director picks from built-in motion
graphics and cannot write arbitrary animation code.

Studio smooths eligible low-frame-rate presenter clips individually before
the cuts. It preserves the timing of the master and keeps motion estimation
within each clip. Fast motion and occlusion can still produce interpolation
artifacts. Check the mouth, hands and hair at full size.

### Add a subtitle language

Ask for a narrated Studio film with a separate language for subtitles.
For example, “Make a three-minute film in English about ocean currents
with French subtitles.” Omit the subtitle request for a clean master.

In the same conversation, try “Add Spanish subtitles to that finished
film. Keep the edit and sound unchanged.” Studio translates the saved
narration locally and uses the existing cut times and measured voice lengths.
It copies the master audio and video packets and adds a selectable text
track in a new MP4. The master stays in the Library. Chat and Library
offer the original and separate SRT and WebVTT downloads. Some players
require manually selecting the embedded track.

This workflow needs an available narrated Studio export and its saved
storyboard. It does not transcribe arbitrary video uploads. Subtitle
accuracy depends on the selected local language model. Within a shot,
cue times are estimated by text length. Review wording, technical terms
and synchronization before publication.

## Unified assistant production

A complete edited reel, presentation or film can be selected semantically by the
existing LlamaIndex ReAct assistant as `studio_material`. The captured intent
contains the creative-project alias (or standalone/clarify), format/aspect,
duration and audio policy. The owner-scoped catalog remains local; no new mode
switch or word-matching router is used. `studio.produce` accepts editorial text,
title and exact supplied media aliases and queues the same local director and
full-production workflow as Studio. The assistant waits for a complete final MP4,
with a link to the material for storyboard/production review. Stop forwards only
to its verified owned planning/production Tasks. Intermediate images, narration
cues and video segments are retained in Library/history but are not substituted
for the requested final film in the conversation.

This bridge is in qualification: synthetic workflow checks establish lifecycle,
privacy and result publication; they do not qualify actual generated quality,
portrait footage or fresh renderer installation.


Captured project names and domains are exact resource aliases as well as opaque
catalog keys. After semantic model selection, the server canonicalizes a unique
advertised name/domain to its frozen key; unknown, partial and shared labels
require clarification. This is resource binding, not a keyword intent router.
When a cold native renderer reports `checking`, the conversation keeps its
completed storyboard and waits using durable admission backoff without a worker
slot. Verification has a two-minute bound; unavailable engines still fail for
inspection, and no media execution is repeated during this metadata wait.


## Publishing volume (development)

New soundtrack Runs freeze the `studio-lufs16-v1` finishing profile. The packaged
PyAV/libav EBU R128 meter measures the complete canonical stereo PCM, applies one
bounded whole-file gain toward -16 LUFS, and protects peaks using a 4× oversampled
limiter. The finished PCM is measured again: the stored report includes actual
before/after loudness, a conservative true-peak bound, gain, target attainment
and exact sample coverage. It does not substitute target values for observations.
Gain is capped at 18 dB; gated audio is not amplified and digital silence stays
zero. The PCM true-peak ceiling is -1.5 dBFS, with a -2 dB limiter setting to leave
resampling/encoding margin. [EBU filter semantics](https://ffmpeg.org/ffmpeg-filters.html#ebur128).

All passes stream bounded blocks through existing CPU worker code, check Stop
and the claim, and publish only after source revalidation. No model, shell,
network operation or native capability is added. Music stays ducked under speech;
music-only output is finished as a complete score instead of remaining at the
low background-bed volume. Each new audio coordinator pins the selected policy;
historical queued coordinators and mixes without that coordinate keep their
original behavior. Existing submission receipts and published files are unchanged.
An explicit typed `mastering_profile: "none"` on the manual mix API retains original
volume. Inspector/Library metadata retains the measured result; the sound panel
claims balanced volume only when the target was actually attained.

Actual-model qualification has also identified two remaining editorial gates:
planned reuse of one image across scenes must share one generated source, and
silent/music-only scene timings must honor the requested complete duration.
Repeatedly generating a described "same image" or accepting a longer storyboard
is not proof of visual continuity or correct timing. These remain active work,
separate from DSP qualification.


## First-use film export

If no renderer is ready, open **Prepare film export** below the material, review
the component licenses/download notice and prepare it once. An administrator
can follow the actual installation stages or stop the operation. Preparation
uses the CPU, keeps existing shots/soundtracks and downloads no AI models.
When an existing compatible engine is available, the same panel activates it
without downloading components. Readiness is shared; setup history stays private.

The actual 17.2-second presenter-film baseline retained all 516 editorial frames
and the original mixed soundtrack, with one audio stream, verified source hashes
and complete decoding. Six sampled frames retained a coherent presenter identity
and reserved story space. This does not replace longer-film and full audiovisual
quality acceptance.

### Exact diagrams for illustrated talks

The local director can replace a generated picture or graphic with a grid,
row or ring of up to 24 countable markers. The renderer draws the specified
symbols. The language model still has to interpret their number and color
correctly. In the film conversation you can also ask to correct a counting
diagram while keeping the shot times, voice and footage. This produces a new
edit and requires another video export. Adding subtitles alone skips this step.

## Make a new commercial from a reference

In Chat, leave the action on Auto. Enable Web for public links. Add a logo with
**Add images**, or include its direct PNG, JPEG or WebP URL. Try this brief
with your own link and artwork.

> Watch https://example.org/campaign.mp4 and make a similar 30-second ad
> for my outdoor clothing label, North Ridge. Use the attached logo.

Studio measures the pace of the edit, estimates the pulse of the soundtrack
when available and asks a local vision model to describe sampled frames.
It directs new footage, composes an instrumental score and reserves a final
card for the supplied mark. Specify the target product if it differs from
the one shown. Ask explicitly for narration or silence to change the soundtrack.

Before export, the local vision model checks three frames per generated
shot. It inspects faces separately in a larger still and prioritizes visible
facial distortions. It can request simpler takes for up to two shots,
compare each pair and keep the original if the verdict is unclear. This
sampled check can miss problems between frames. Review the saved storyboard
and the finished MP4 before publishing. Generated facilities, products and
people are illustrative.

The default standalone spot lasts 30 seconds. A public reference must be
available anonymously, at most five minutes long, with a compatible MP4
or WebM track within the reader's 96 MiB budget. A YouTube link may require
verification or offer no usable stream. In that case use an accessible
reference or attach an MP4. Remote logos must fit in 8 MiB. This workflow
requires a local chat model, a vision model with its projector, text-to-video
generation, Studio export and the selected audio engines. If the renderer
shows as unavailable after updating, prepare it again in Studio. Each new take
is a separate generation. Runtime depends on hardware and the number of cuts.

## Produce a documentary series

Open **Workflows → Documentary series** or **Studio → Documentary series**, then choose **New episode**. Name the series and describe
what should make a story worth telling. For example, try “Look for a true
story behind a current headline. Start with one puzzling object, follow its
history and end with what the evidence still cannot tell us.” The editor
chooses a topic. It does not need a script, footage or a channel login.

Start with a pilot. The current workflow produces an English 16:9 film
(target 4–36 minutes) and one to three individually scripted 9:16 shorts.
Length follows the measured narration. Choose the local editor and either
packaged synthetic voice. The same voice sample, visual direction and score
brief guide every part. The score is generated separately for each chapter.
Use **Use settings** to make another episode with the same profile.
The editor plans each shot against its spoken line and checks new directions
against recent compositions. A compatible local text-to-video model can
animate up to three events per chapter and two per short. When archive search
is on but yields no usable moving footage, Studio fills gaps up to five
events per chapter and three per short. Without motion
generation, the edit still combines illustrations with chapter titles,
animated comparisons, close-ups and transitions. With an authorized
portrait, chapter boundaries are reserved for the speaker.

New vertical exports have permanent English captions. The highlighted word
follows an estimate based on speech energy, pauses and the length of each
word in the script. Timing can drift within a line. Check on a phone with
the sound muted. Use the clean chapter exports in Studio for a different
caption style. The final picture pass verifies the encoded soundtrack and
its timestamps and publishes the cuts together. Generated scenes are
illustrations. The **Find archive footage and photos** option searches NASA, Wikimedia
Commons and Openverse using terms in public evidence. These services and
their media hosts can observe requests. Disable the option before submitting
to skip archive traffic. Localune checks the selected clips for usable motion,
avoids duplicate views and asks a local vision model to check the frame for
obstructions before comparing its subject to the narration. Without a local
visual check or a suitable match it keeps
the generated shot. A photograph can appear as an animated inset. English
captions remain visible over archive material in shorts.

The source notes include the insert times, original pages, credit information
and catalog rights labels. These are leads for editorial review. Check
attribution, reuse rights, people, brands and factual context before release.
A search hit and a matching picture cannot authenticate an event.

Prepare local chat, image generation, Chatterbox English, instrumental music
and Studio export. Transcription enables automated narration checks and
limited retakes. Presenter shots also need the local avatar runtime.
A full production can keep the workstation busy for hours. Stop it from the
episode row. Completed chapters remain available in Studio.

The editor reads public search-interest and news feeds, popular Wikipedia
pages, search results and bounded excerpts. The topic picker sees your brief
and recent titles locally. Search phrases are built separately from public
headlines and public excerpts. Trends and search requests require internet
access. Search providers and publishers can observe those requests. Fresh
headlines can refer to old work. Popularity signals do not measure predicted
views on any specific platform.

Review the sources, description, spoken script and chapter timing in the
episode's editorial notes. The final script review asks the local model to
distinguish the event in the headline from related events, and select supporting
passages for every spoken line after edits. The server verifies the reference IDs
and records original excerpt offsets. Missing assessments or unresolved edits
block recording. This checks traceability, not factual accuracy. Three domains
can still repeat a single source. The local model checks its own work and
can make mistakes. Check factual claims against original evidence, consider
rights to any supplied likeness and apply appropriate disclosure for synthetic
media. The SRT links use the measured scene clock and estimate cue breaks
within each line. They do not perform word alignment.

The final film, shorts and notes appear in Library. Untouched intermediates
move to Working after successful assembly. No files are automatically posted.
There is no social account connection.

### Optional evening production

Scheduling starts off. After reviewing a successful pilot, open **Schedule
future episodes** to explicitly enable a 21:00 start every evening or every
other evening in the browser's time zone. Leave the station running.
The scheduler skips missed starts after one hour and skips a slot while
another episode is active for this owner. An unsuccessful scheduled episode
pauses subsequent production. **Turn off schedule** stops future starts.
Use **Stop production** separately to stop current work. Start time does
not guarantee completion by morning.

### Voice continuity

The speech finisher no longer reduces gain on preceding words just because
a quiet pause follows them. The original delivery can still soften. A brief gap between adjacent takes keeps the underscore
at its narration level. There is no need to change the narration prompt.

For pilots made with the earlier speech profile, an internal maintenance
operation can rebuild sound from retained original takes and the score.
It needs the recorded digests, original voice files, Library sources and
completed picture. The worker verifies video packets and timestamps, keeps
the old files and publishes replacement cuts together. It cannot recover
purged sources. This operation is not part of the automatic schedule or
available as a public HTTP route.

### Episode thumbnails

New documentary cuts queue a separate local thumbnail job. Studio shows the
JPEG next to the finished cuts and stores it in the Library. Older episodes
can use **Create YouTube thumbnail** while their original opening chapter is
still available. The worker samples the first chapter before archive inserts
and graphics, compares exposure, detail and text space, then sets the chapter
title and channel name on a 3840 × 2160 canvas. Frame detail comes from the
1080p cut. Thumbnail creation does not require another film render or connect
to YouTube. The thumbnail can fail independently of an already delivered film.
