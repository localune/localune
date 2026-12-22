# Project landing page

The public site is **https://localune.dev**, hosted on Cloudflare Pages from
`master`. The landing page and installation guide use `site.config.json` for
release filenames and links. The current candidate is **0.14.0**.
Update the configuration and the version link below the download buttons together when preparing a
release, then verify the compiled output against the GitHub release assets.
See [the release checklist](../docs/release-policy.md#public-release-information).

On 2026-12-15 the owner approved the 0.12.0 showcase, including the trailer,
creator portrait, voice, avatars, camera excerpts and profile link. Future
photographs, generated imagery and Library exports require owner review;
see [the showcase plan](../docs/plans/public-showcase.md).

The output is static. The full repository also builds an interactive demo from
the same React components as the installed app. It has no connection to a station,
model or database. The sample sign-in unlocks a browser-only tour. The tour opens on a new chat.
Visitors can explore sample conversations and media, switch creation modes,
edit drafts, inspect a storyboard, open an agent and browse example workstation
settings. Drafts stay in memory and disappear on sign-out or reload. Generation,
file input and actions requiring an installed station open an installation prompt.

## Build and preview

Use Python 3.12+, Node 22 and npm from the repository root. The build installs
the locked frontend dependencies when needed and runs `npm run build:demo`.
Serve the full build at the root of a domain so both languages share assets.

```bash
python3 website/test_site.py
python3 website/build.py
python3 -m http.server 8766 --bind 127.0.0.1 --directory website/dist
```

Open **http://127.0.0.1:8766**. Stop the preview with Ctrl+C. The Localune app
on port 8765 is independent and is not restarted or exposed by this preview.

For the standalone site without the tour, run `python3 website/build.py --static-only`
with a clean output directory. A checkout of just the website automatically uses
this mode and needs only Python. To check the full tour with Playwright and Chrome
while the preview is running, run `python3 website/check_demo.py http://127.0.0.1:8766`.

## Rename, change repository or add a domain

Edit **site.config.json**, then rebuild. It controls the product name, release
version, GitHub repository, release branch and optional canonical website URL.
The Linux source instructions at `install/#source` derive the clone URL,
checkout directory and branch from the same configuration. Both language
versions link there from the download menu. Names and links are rendered
into HTML at build time and work without JavaScript. Keep the crescent in `assets/station.svg`, the
desktop landscape and the font
in sync with `frontend/public/` when updating the shared design. Changing the
display name leaves the installer filenames and repository slug intact. A full
rename also needs a review of the app, screenshots, credits and release assets.

`canonical_url` is set to `https://localune.dev`. For a standalone fork, set it
to the fork’s own HTTPS address, or leave it empty until one exists. Once configured,
the build adds canonical/Open Graph URL and image tags, a sitemap and its robots
entry. A URL with a repository subpath works; asset paths are relative. Rebuilding
without a domain removes an old generated sitemap. No fabricated domain is used.

## Page structure

- English is the default at `/`, `/install/`, `/examples/`, `/about/` and `/business/`.
  Polish uses the same routes under `/pl/`. Each pair shares one HTML
  template and a translation file (`home.json`, `install.json`, `about.json`, `business.json` or
  `examples.json` in `src/`). The builder escapes translated text and
  generates canonical and alternate links for each page. The home and
  gallery switches preserve fragments with JavaScript enabled. The guide
  works entirely without JavaScript. Keep the two languages in sync when
  adding steps, examples, captions and accessibility labels.
- The footer links to the creator at `about/`. Each locale has one AI avatar
  video with WebVTT captions and a matching transcript. The player has native
  controls with JavaScript disabled. Use the blue shirt portrait in both locales.
  Keep the private voice reference and intermediate audio outside the site.
- **For business** explains licensing and possible rebranding. On both live
  hosts the form uses Turnstile and a [dedicated Worker](contact/README.md)
  to send inquiries directly. The Worker has no database or application access.
  If the endpoint or challenge script cannot load, the page offers an email
  draft, copying and LinkedIn, as on static previews. Failed sends preserve
  the draft. The email and LinkedIn links work without JavaScript.
- **Platform** links to the product demos, the orchestrator and integrations.
  Without JavaScript the workspace images and examples are ordinary links.
- The hero links to `#hardware` for the in-app recommendation steps. A gaming
  card may suffice. Keep the distinction between CPU chat and video requirements.
- `#orchestrator` shows four actions behind each example request. The podcast
  panel pairs the English source with a new Polish recording and links to the
  original Chat screenshot (`#chat-preview`).
  The other panels show the harbor movie, a fragrance campaign photo, Little
  Signals, the newsroom avatar and a stock report with its chart. Requests
  are shortened for illustration. The Little Signals player uses the waveform
  of the full MP3. The gallery reads the song prompt and supplied lyrics
  directly from the recording entry in `asset-provenance.json`.
  Switching panels pauses the example and closes the technical replay.
  Without JavaScript all six examples and their direct links remain visible.
  The English recording and its timed transcript share the panel with the Polish player.
  The optional technical replay at `#replay` shows twelve milestones from the first Chat adaptation
  of The Last Ferry. Elapsed times and resource allocations come from
  `homepage_demos.podcast.replay` in `asset-provenance.json`. The 48-second
  replay assigns four seconds per stage. The RAM label is the reservation for
  that speech job. The queue event reports available host RAM, separate from GPU memory.
  The 32-second reload spans the start of llama.cpp to the runtime ready event.
  The durations and hardware reflect this specific run. The static timeline remains
  readable without JavaScript. The page never connects to a running station.
- `#integrations` links to the built-in MCP server and Hermes setup. Verify
  changes against `docs/memory.md`, `docs/mcp.md` and `docs/managed-inference.md`.
  Keep the tool credential separate from the model inference token.
- Legacy `#video-swap` links point to the Live demonstration. The previous
  recorded comparisons remain available at their original media URLs.
- `#live` shows the Live portrait and face engines processing the same
  recorded performance separately. Playback follows the source cadence.
  The speed selector also offers half and quarter speed. The slider samples
  the middle and right panels of the same frame. The explorer reference opens
  as a still. The page never opens a camera or microphone.
  See `homepage_demos.live`, `homepage_demos.video_swap` and NOTICE for
  Wikitongues credits, synthetic portraits, edits and capture details.
- Both locales play the English original of The Last Ferry with the same
  timed transcript in `#episode`, inside the orchestrator. The Polish recording
  has its own waveform and playback controls on both pages. Check the
  relevant waveform, transcript seek points, MP3 hash and playback buttons
  when replacing either recording.
- `#soundtracks` features one album at `#album`, November Relay’s
  Borrowed Morning. The track links work without JavaScript. One audio element
  plays the 12 stereo MP3s (224 kbps) in order, starting only on request.
  Scrolling away reveals a floating pause button and a link back to the album.
  When replacing a recording, update the duration, hash, byte count and waveform
  (96 hexadecimal amplitude levels) in `homepage_demos.album`. Check the booklet,
  track download, keyboard seeking, automatic advance and stop after track 12.
- The gallery includes `examples/#porchlight` and `examples/#blackglass`. Both
  tracks were generated locally. The animations were rendered separately to
  the audio. The project sheets display the original prompts and supplied
  lyrics, which may differ from the sung arrangements. See `showcase.projects`
  for seeds and WAV hashes. With Playwright and Chrome installed, run
  `python website/check_media.py --channel chrome` to exercise both languages
  on a host that ignores byte ranges.
- The homepage and gallery share `src/examples.js` for exclusive media
  playback and keyboard seeking. For local seeking tests use an HTTP server
  with byte-range support. Python's basic HTTP server is sufficient for layout.
- **Inside Localune** at `#workflows` opens with the Library inspector and
  includes Chat, Agents, Studio, Avatars and the video editor. The YouTube
  example lives in Chat. Its old link still opens the correct tab.
  Wide screenshots can be panned in the dialog on small screens. All six
  are direct links without JavaScript.
  Memory and integration details are available at `#integrations`.
- The full gallery at `examples/` uses `src/examples.html` and `src/examples.js`.
  Published home page fragments for the film, music, avatar and agent examples
  still work through a small redirect. Link directly to the new paths in new copy.
- The illustrated setup guide at `install/` uses `src/install.html` and
  `src/install.css`. It has no scripts. The gallery and guide share `src/style.css`.

The download menu, navigation, FAQ, tour link and gallery media work without
JavaScript. Keyboard tabs, the tour dialog and audio player controls progressively
enhance the pages. The static build needs no analytics, external fonts or app endpoints. On localune.dev, Cloudflare injects its Web Analytics beacon at the edge. Installer download totals come from GitHub release assets and can include repeat downloads and QA.

## Hosting

Cloudflare Pages builds the production `master` branch with
`python3 website/build.py` and publishes **website/dist/** from the repository
root. Set `SKIP_DEPENDENCY_INSTALL=1` to avoid installing the monorepo as a Python package.
The build script runs `npm ci` in `frontend/` on Pages. The owner
approves and merges promotions to `master`; Pages then rebuilds automatically.
When `CF_PAGES_BRANCH` differs from `release_branch`, the preview links to
GitHub's latest public release for downloads, with a warning that the installers
may be older. Release notes and licensing links refer to the preview branch.
Production keeps the last verified installers, version label and release notes
while the next release is being built. Without a published version, it falls
back to the latest public release. Update `published_version` in
`site.config.json` only after verifying that all assets are publicly available.
Local builds without `CF_PAGES_BRANCH` emit candidate URLs for packaging checks.

Keep the existing Cloudflare Pages project (`ai-station`) connected to
`localune/localune`. Its project name preserves the existing preview URLs.
Use `https://localune.dev` as canonical. The Cloudflare redirect rule in the
`ai-station.dev` zone sends both the apex and `www.ai-station.dev` to that
host with a 301, keeping the original path and query. Keep both records proxied.

To use another static host, upload the contents of `dist/`. No application API,
models, secrets or private workstation endpoints belong in the public output.

## Content, privacy and licensing

- The home page uses original decorative dawn illustrations, with a separate
  composition for small screens. The app and website share the crescent and
  desktop landscape. See `asset-provenance.json` for hashes and capture details.
- The installation and workspace previews use an isolated build with demo
  data for setup, Chat starters, drafts and the avatar in progress. The Library
  and gallery inspector views, gallery conversation and Live sessions show real
  work in the dedicated Localune demo account. The new Library screenshot
  captures a previously featured portrait edit at 1.5× device scale.
- Keep supported systems, unsigned Windows installer status and pending Windows
  GPU qualification visible. macOS remains unsupported. The FAQ links to the
  QA workbook, issue tracker and feedback form.
- Chat, Library, Video and Agents captures are real application screens.
  The homepage shows an unsent BTC/USD agent request. The Studio storyboard
  and avatar script are examples of editing. The timeline shows a saved edit
  with two existing clips and a sound effects track in the demo account.
  These screenshots do not document a finished film or an active schedule.
  The chart and report come from a separate verified run. The gallery uses
  results and recipe views from a dedicated demo account. No operator data belongs on the public site.
  Voice impressions are labeled synthetic, with source attribution;
  they are not authentic speech, endorsements or official built-in presets.
  The five voice impression MP3s use linear volume matching only; original application
  artifacts stay unchanged. No denoising, EQ or watermark-removal processing.
- Original public examples stay safe for work. Compatible adult/NSFW models are
  described in text, without generating nudity or implying that blurred clothed
  photography was explicit material. Faster GPU performance is distinguished
  from model/settings-dependent quality.
- Native audio/video controls work without JavaScript. Media uses explicit
  playback; no voice or video autoplays. The enhanced voice cards load metadata
  for real durations, provide keyboard play/pause and progress, and pause other
  showcase players. Native audio controls remain the no-JavaScript fallback.
  Five English clips replace the Polish drafts. Licensed portrait thumbnails
  retain their separate source licenses and attribution in each card and NOTICE. Per-result links
  expose the actual prompt/recipe screenshot, not a fabricated chat success.
- `asset-provenance.json` records the media hashes and upstream font source. Geist
  is hosted locally under the SIL OFL; its full license is included.
- `LICENSE` and `NOTICE` are included here and in the output so this directory can
  stand alone. The project is source-available, free for permitted noncommercial
  use; other commercial use requires a separate written license. Models retain
  their own licenses.

Browser QA should cover mobile/desktop, keyboard tabs, FAQs, menu, modal focus and
Escape, media playback, download links, no external requests, and no JavaScript errors.
Use the compiled output and include a GitHub Pages-style subpath. Application
tests are independent; do not claim a new full app qualification for a site-only
change.

The archived gallery music examples use exclusive playback and keyboard seeking.
Both are complete 45-second tracks, exported from real demo-owned
ACE-Step Runs as 320 kbps stereo MP3s. Prompts and settings are visible; the
owner-selected synthpop recording includes a synthetic vocal and its supplied lyrics.

The featured projects are defined in the showcase section of
`asset-provenance.json`. The builder renders the same original English
prompts in both languages. The interface and captions are localized.
`gallery.js` adds filters, clipboard controls and a project dialog to
native disclosure elements. Older project links open the archive.

At the water’s edge is a three-shot edit at 1280 × 704 and 24 fps. Krea 2
generated the stills, Wan animated them, and MMAudio provided the sea sounds.
The Examples page and homepage share the same video and poster.

The Optimus Prime fan example uses a supplied still and a seven-second
reference clip. Localune generated the motion and new dialogue. The orbital
sunrise, eye glow, final cut, frame interpolation and stereo sound design
were done separately.
Do not add raw references to the public site.

The market example
publishes the original agent chart and report/CSV contents with source dates;
text exports normalize line endings/trailing padding and retain source hashes. It is a
recorded research result, not a live quote feed or proof of unattended daily runs.

Agent positioning leads with one natural-language instruction, review/enable,
and recurring results across content creation, research and routine file jobs.
The market result is one supporting example. The prompt cards are illustrative,
not fabricated transcripts or additional smoke tests. Social video generation is
distinguished from direct social publishing, whose integrations remain planned.

## Historical Live capture in the [Live guide](../docs/live-and-video-swap.md)

The owner-approved `assets/live.png` is a real pre-release Animated portrait
capture with Show local input enabled. A fictional generated webcam participant
is visible in the inset; the main view uses the already credited public-domain
Morgan Freeman reference. The screen is not retouched or composited for the site.
The earlier Face swap candidate was rejected and is not published. This capture
has no voice conversion; independent measured duplex results are labeled in the
release text. The guide identifies the synthetic footage and explains that it implies no endorsement.

## Localune 0.12 launch

Both home pages serve the same 51-second English film at `#sample-trailer`.
Polish subtitles are on by default at `/pl/`. English captions are selectable
in the native player. Keep `guess.mp4`, the localized posters and the WebVTT
tracks together. The prompt at the end summarizes the idea behind the edit.

The Film tab in the orchestrator plays the harbor film. The three portrait examples at
`#premiere` use fictional characters with synthetic English voices.
The lighthouse keeper and pitch rehearsal use FlashHead Lite. The virtual
camera example uses the microphone renderer with synthetic speech as input,
rendered offline. The speech in the pitch rehearsal is scripted. Both pages
offer English captions and Polish subtitles. All three examples work without
JavaScript. Social previews use a 1200 × 630 JPEG per language.
