# Library management

The collection opens on **Media** (images, video and audio). **Files** exposes
JSON/documents and **All** includes both; Run history still lists every artifact.
Filtering happens before database pagination, so technical outputs cannot hide
older media. Input pickers in agents, media workspaces, chat and the timeline
search the full private collection on the server and progressively load older
pages as you scroll, with a Load more / retry button as a fallback. Compatibility
checks still restrict which inputs each operation can use. Image cards are large
enough to inspect, with whole-image previews rather than cropped 36px icons.

Use **Edit details → Collection → Final** to approve a named deliverable.
The **Final** filter shows approved versions. **Library** includes those and
ordinary files. Marking a chat film final also moves untouched outputs of that
verified Studio production to **Working files**. Uploaded inputs, manually
edited items and other productions stay in place. To bring a file back,
choose **Library** in its edit dialog. The file stays on disk throughout.
Its chat, run, timeline and subtitle downloads remain available.

Audio and video cards show the duration. When stored timing is missing,
the browser reads media metadata as the thumbnail approaches the viewport.
Video and avatar cards show a still from the actual stored film, decoded locally
by the browser only when the card approaches the viewport. They do not autoplay
or play audio. Existing films need no migration, GPU job or re-generation. The
file endpoint supports byte-range delivery. Metadata preloading and a seek of
at most one second request the preview; buffering is controlled by the browser. A failed/unsupported video keeps its film icon.


Completed permanent-deletion cards can be closed with X. Dismissal is stored on
that terminal deletion Run and survives navigation/reload; it does not remove
the Run, its events, approval or per-file outcomes. The recent three-card window
stays stable so an older identical completion does not immediately replace a
closed card. A failed save restores the card with an error. Active deletions
in the fetched history stay ahead of completed cards with Stop available and
cannot be dismissed through the progress endpoint.

Library manages general Artifacts, not an image-only store. Import uses the existing bounded image/WAV upload adapters; generated outputs retain their Run and parent relationships. Search, type filters and pagination operate on persisted artifact records. The collection grid is one keyboard sequence (arrows, Home, End, Enter inspects) with unique Inspect names; decorative type icons stay out of the tab order. Edit details, Trash and Restore stay on the selected card through the same Library actions and do not invent a Run. Run inspector artifact cards reuse that sequence. The input picker uses the same sequence with unique Choose names; Enter selects or deselects the focused file. Images Edit/Recompose/Upscale attach through that dialog. A finished Images result offers the same Edit, Recompose and Upscale actions in place; they stage that artifact as the next source and do not queue a Run. A finished Audio result offers Use as voice reference the same way. Finished Images and Audio results, and Library inspect, can also stage a portrait or WAV into Avatars without queueing a Run. Images, Audio, Avatars and assistant inline results can Edit details or Trash through the same Library actions without opening the inspector; that does not queue a Run. A failed, canceled or interrupted Images generation can Retry as a new run in the workspace or the conversation through `POST /api/images/runs/{id}/retry`; the new Run stays in Images or on that transcript. Audio and avatar retries stay unpublished. Audio and Avatars keep an inline picker with the same sequence; Enter attaches the focused file.

The inspector, Images/Audio/Avatars result panels and assistant inline media load `GET /api/artifacts/{id}/lineage` and show resolved source and derived artifacts across image, audio and video records. Sources keep stored parent order; derived rows are newest first, at most 50. Missing IDs are omitted; self-references and duplicate parents are ignored. Artifacts in Trash stay in the graph. Each strip is a keyboard sequence with unique Source or Derived names; Enter inspects the related artifact. The endpoint does not create a Run.

User-editable display titles and notes are separate from immutable generation parameters, original filenames, hashes and paths. Versioned updates reject stale edits. Moving an artifact to Trash hides it from the normal Library and new input pickers; it does not delete bytes or break historical Runs, existing inputs or source lineage. Trash supports inspection and restoration. Permanent file deletion is intentionally separate from this reversible action.

Run-scoped artifact listing includes trashed artifacts for audit continuity. Direct inspection and media delivery remain available locally. Mutations on Run-owned artifacts append structured events; metadata operations do not create execution Runs. Migration 0005 adds the library fields without moving media files.
