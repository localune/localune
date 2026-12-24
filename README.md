[![Localune — All your local AI in one chat.](docs/assets/localune.svg)](https://localune.dev/)

<p align="center">
  <strong><a href="https://github.com/localune/localune/releases/latest">Download</a></strong> &nbsp; · &nbsp;
  <a href="https://localune.dev/#sample-trailer">Trailer (51s)</a> &nbsp; · &nbsp;
  <a href="https://localune.dev/install/">Setup</a>
</p>

**Localune runs AI on your computer.** Ask for a film, a song or a research report.
It picks the tools and switches models for you, all in the same conversation.

<p align="center">
  <a href="https://localune.dev/#sample-avatar-film"><img src="website/assets/launch/host.webp" width="25%" alt="Play a talking avatar made from a portrait"></a>
  <a href="https://localune.dev/#sample-route-film"><img src="website/assets/showcase/coastal-video-poster.webp" width="45.45%" alt="Watch a coastal photograph come to life with motion and sound"></a>
  <a href="https://localune.dev/#soundtracks"><img src="website/assets/borrowed-morning/cover.webp" width="25%" alt="Listen to all twelve songs on Borrowed Morning"></a>
  <br>
  <a href="https://localune.dev/#sample-avatar-film">Avatar</a> ·
  <a href="https://localune.dev/#sample-route-film">Photo to film</a> ·
  <a href="https://localune.dev/#soundtracks">Full album</a>
</p>

[Free for noncommercial use](LICENSE). Run locally without a cloud account, subscription or per-token fees.

## A podcast in your voice

> Record this English podcast in Polish using the voice in my sample.

We attached *The Last Ferry* and a voice sample. Localune transcribed the episode and wrote a Polish script.
Then the computer ran short of memory.

The speech model needed **24 GiB of RAM**. Only **22.4 GiB** was free. Localune’s orchestrator
queued the recording, unloaded the idle language model and gave the speech model both GPUs.
It brought the language model back and returned an MP3 to the chat.

The first run took **6 minutes and 8 seconds**. We didn’t have to change a setting.

[Replay the run](https://localune.dev/#replay) · [Hear both languages](https://localune.dev/#episode) · [Try your own podcast](docs/podcasts.md)

## Get started

Download the [latest release](https://github.com/localune/localune/releases/latest) and check the file against `SHA256SUMS`.
The installers still use the **AI Station** filename. [Instrukcja po polsku](https://localune.dev/pl/install/)

| Platform | Installer | Before you start |
| --- | --- | --- |
| [Windows 10/11 x64](https://localune.dev/install/#windows) | `Setup.exe` | Setup prepares WSL2. The installer is unsigned and Windows GPU testing is pending. |
| [Ubuntu 24.04 x86-64](https://localune.dev/install/#ubuntu) | `.deb` | A compatible NVIDIA GPU is required for the media workflows shown here. |

[Android companion beta](https://localune.dev/install/#android) · Connect to an existing PC over your private network. [Pairing and requirements](android/README.md)

Open Localune, create your account and go to **Models → Quick setup**. Start with **Conversation**.
Check the download size and license before installing. Add other models when you need them.

**Already running AI Station?** Back up first. Older clients check the previous GitHub address.
On Ubuntu, installing the 0.12.0 package over 0.10.0 can leave 0.10.0 active.
Check the version in the app. Keep your existing data and installation intact.
[Upgrade notes and help](https://localune.dev/install/#upgrade-help)

<details>
<summary><strong>Hardware, model fit and Windows requirements</strong></summary>

On Linux with NVIDIA GPUs, open **Models → Quick setup → Review hardware presets** as an administrator.
Localune estimates how much room the model weights and context cache will need. Review a suggested
set before installing it. A pair of 12 GiB cards can share some language models, but a job that
requires 24 GiB on one card still needs a single card that large.

Windows 10 requires 21H2 or 22H2 with KB5020030 or a newer cumulative update.
You don’t need Docker Desktop or a separate Ubuntu installation. Keep Windows security enabled.
There is no macOS installer in this release.

[Hardware presets](docs/models.md#install-a-hardware-preset) · [Measured speeds on two RTX 3060 cards](docs/benchmarks.md) · [Installation and troubleshooting](https://localune.dev/install/)

</details>

<details>
<summary><strong>Run from source on Linux</strong></summary>

Install Git, Python 3.12 with venv support, Docker Engine and Docker Compose.
Review `.env` and configure existing model and runtime paths before starting.

```bash
git clone --branch master https://github.com/localune/localune.git
cd localune
cp .env.example .env
./scripts/bootstrap.sh
./scripts/start.sh
```

Open the private setup link printed in the terminal. The local address is **http://127.0.0.1:8765**.
For development, use `./scripts/dev.sh`. Run `./scripts/check-all.sh` for verification.
Normal tests use fake executors. Real integrations are opt-in.

[Setup guide](docs/getting-started.md) · [Backups](docs/operations.md) · [Verification](docs/verification.md)

</details>

[Localune 0.17.1](docs/releases/0.17.1.md) adds volume control for avatar calls and keeps supported screens awake during calls and video playback.

**Using Android?** In **Settings → Private access**, choose a reachable address and scan its QR code with the Android app. Sign in to continue the same chat on your phone.

## From chat to the cutting room

Attach a portrait and a voice sample to make a narrated film.
Open **Workflows** to start a documentary, a brand film, a podcast retelling or a short with an avatar. Open **Studio** to change the order of the shots, adjust the narration and music, or export the finished MP4.

[![Localune editing a coastal film, with a video preview, playback controls and a multitrack timeline](website/assets/workspaces/editor.png)](https://localune.dev/#sample-editor)

| Try it | Where to start |
| --- | --- |
| Turn a still image into a scene with its own soundscape. | [Images](docs/image-workflows.md) · [Video](docs/video.md) · [Studio](docs/plans/creative-studio.md) |
| Write a rock ballad, record a voice or transcribe an interview. | [Audio](docs/audio.md) · [Listen to a 12-track album](https://localune.dev/#soundtracks) |
| Give an avatar a voice and a local FAQ. Talk to it, or use a portrait as your camera in Teams or Zoom. | [Avatars](docs/avatars.md) · [Conversations and meetings](docs/avatar-conversations.md) |
| Change a face in a clip or drive a portrait with your expressions. | [Live and Video Swap](docs/live-and-video-swap.md) |
| Check a price every 15 minutes and report a change of 2% or more. Review the tools and permissions before enabling the schedule. | [Agents](docs/agents.md) · [Market watch](docs/agent-market-watch.md) |

Live and avatar conversations are experimental Linux features with additional setup.
Talking to an AI avatar requires two compatible GPUs. Use images, voices and recordings you have permission to use.
Label synthetic media when sharing it.

## What stays on your computer?

Your account has its own chats, [Library](docs/library.md) and agents. Accounts on the same station
share installed models and hardware. [Personal memory](docs/memory.md) is optional. You decide whether it learns from your chats.

Localune adds no platform content filter. You can install compatible uncensored models.
Web search, model downloads and optional external providers use the network.
[Localune Search](docs/web-search.md) sends short queries through SearXNG. With memory enabled these may include saved details by default. To review them first, enable **Memory → Ask before using memories in web searches**. Localune can read matching pages and prepare previews on your machine.
Try a name or narrow the search with `site:example.org`. The chat shows links, excerpts and available previews.

<details>
<summary><strong>Connect other AI tools or inspect how Localune runs</strong></summary>

Enable **Settings → Integrations → MCP Server** to give an external assistant scoped access
to Localune tools and the Library. Connect OpenAI-compatible clients through **Managed inference**
to load a local model on demand. Use separate credentials for the two endpoints.

[Connect Claude Code or Codex](docs/mcp.md) · [Configure Hermes Agent](docs/managed-inference.md#hermes-agent) · [Private remote access](docs/private-network-access.md)

The Docker control plane owns the interface, queue and history. A user-level Host Runner handles
GPUs and validated file access over a private Unix socket. The control plane has no Docker socket
or unrestricted host mount. Follow a job through **Task → Run → Events → Artifacts**.

[Architecture](docs/architecture.md) · [Security model](docs/security-model.md) · [Comparison with other tools](docs/alternatives.md)

</details>

## Feedback and licensing

[Ask a setup question](https://github.com/localune/localune/discussions/categories/q-a) · [Share what you made](https://github.com/localune/localune/discussions/categories/show-and-tell) · [Suggest an improvement](https://github.com/localune/localune/discussions/categories/ideas)

Built by [Jacek Gralak](https://localune.dev/about/). If a job fails on your machine, please
[open an issue](https://github.com/localune/localune/issues/new/choose) with your OS, GPU and what you tried.
Remove private files and credentials first. Contributions target `develop` under the [contribution terms](CONTRIBUTING.md).

Localune is source-available under [PolyForm Noncommercial 1.0.0](LICENSE).
Commercial use requires a [separate written license](COMMERCIAL.md).
Models and dependencies have their own licenses. [Business inquiries](https://localune.dev/business/) · [Notices](NOTICE)
