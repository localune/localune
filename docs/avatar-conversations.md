# Talk to an avatar

This experimental Linux profile combines an installed language model, either LivePortrait with Wav2ARKit or FlashHead Lite, VoxCPM2 and a multilingual Whisper recognizer. **Avatars → Talk to an avatar** opens at `#/talk`. **Live** remains the separate camera and voice transformation workspace.

## Make a call

1. Open the station on localhost or its existing private HTTPS address. On a phone, join the same tailnet and use the station’s HTTPS name. Sign in to your own account. Microphone access requires a secure browser context.
2. Enter a name, choose a front-facing PNG or JPEG with one face, and select a clean 1–30 second mono or stereo WAV. You can use Library or record a new sample. Speak for about 10 seconds without music. The browser converts a recorded take to mono PCM WAV and saves it in Library.
3. Pick a language or follow the speaker. Choose a role and answer length. Add your own speaking style, instructions and files. Open **Reference notes, pronunciation & model** to add facts or pronunciation hints and choose a local model.
4. Confirm permission to use both references. **Save avatar** keeps the profile on your account. Starting a call also saves changes. Each call opens a separate conversation with personal memory turned off.
5. Choose **Start voice call** and grant microphone access, or **Start without mic** and type. Model verification, expression preparation and voice warm-up happen at the start of every call. Wait for **Listening** or **Muted**. Keep the tab visible and use headphones to reduce echo.
6. Speak in turns of up to 35 seconds. Longer questions are divided near pauses into packets of up to 15 seconds. The browser joins the transcripts into one question before requesting an answer. A short silence sends the question. Talk over the reply or press **Interrupt** to stop it. **Mute** disables microphone input. **End call** releases live capture. Leaving the page ends the call. A disconnected call must be started again.

Speech detection, transcription, conversation, synthesis and animation use local resources. **Create image** explicitly requests a normal image task and can wait for a free GPU. Image tasks are off by default and only available in private calls. A generated image task has its own lifecycle.

## Roles, sources and web access

**General assistant** is the default for new avatars and older profiles without a saved role. Choose it for open conversation, explanations, suggestions and stories. **Custom**, **Customer support**, **Receptionist** and **Santa Claus** set the role for a call. Add instructions such as “Explain each step and wait for confirmation” or “Invite the child to choose an ending”. Roles guide conversation. They cannot book appointments, access a CRM or transfer a call. Supervise children's interactions and leave web access off for them.

**Adapt to the question** keeps greetings short and develops open questions. Choose **Brief** or **Detailed** for a different default. A reply can use up to 1,200 model tokens. Ask a follow-up to continue a long story.

**Knowledge base** accepts up to 12 UTF-8 TXT, Markdown or CSV files, 80,000 characters per file and 160,000 in total. The browser reads the selected text into your private profile. Local keyword search ranks short overlapping passages. In a short follow-up, the previous topic helps break ties. If you ask about parking and then reception hours, a passage about parking alone no longer qualifies. A brief follow-up such as “And the price?” can still use the previous topic. For faster turns, each worker keeps one in-memory index of term hashes and counts, scoped to the authorized session and document contents. It reads the actual passages from your current profile each time. The model sees at most three matches and the full reference notes. Matching filenames appear beside the answer. Put essential facts in the notes. For best retrieval, use clear headings, repeat the subject in each entry and use the language of your callers. Different wording or language can miss a match.

**Ask the avatar to use only my files and notes for facts** turns off web access and instructs the model to refer unanswered questions to a human. Check its responses before using it with callers. Instructions cannot guarantee accuracy or confidentiality. Only include facts that every listener can hear.

**Allow web searches on request** is off by default. In meetings also select **Allow participants to request web searches** before starting. With permission, start with a web command followed by the subject. Examples include “Search the web for…”, “Sprawdź w internecie…”, “Sprawdź w necie…”, “Cherche sur internet…”, “Suche im Internet…”, “Busca en internet…”, “Cerca su internet…” and “Pesquise na internet…”. Other opening phrases can leave the question local. Only a recognized command reaches the local query planner. The generated public query goes to the configured search service. The planner sees only this question. It can misclassify requests or include details you say. Keep web off for sensitive calls. **Search web** sends the typed query directly. The app shows links alongside the spoken answer.

## What is saved

The profile holds owned Library references, configuration and a revision. The conversation stores its prompt, transcribed questions and answers. The browser keeps a short microphone buffer. Audio, portrait frames and intermediate expressions for a call are transient. Task history records resource use, references and aggregate stream counts. Removing a profile does not remove its Library inputs, generated artifacts or Chat history. Replacing a profile or removing a reference invalidates its active media stream.

## Video only

When you want to speak for yourself, open **Talk to an avatar → Video only** in Chrome on localhost as an administrator. This mode uses one or two compatible CUDA GPUs, the prepared LivePortrait extension, the Wav2ARKit expression files from the avatar installation and the virtual camera described below. No language model or voice sample is required.

1. Choose a saved avatar, or select **Use a photo** and confirm permission to use a clear single-face portrait. Choose your local microphone. On first use, allow microphone access to see device names.
2. Select **Start avatar camera**. Wait for **Camera live**, speak and check the preview and level meter. Localune never requests your webcam.
3. In Teams or Zoom, choose **Localune Camera** (or **Localune-Camera** for PipeWire). Use the same physical microphone and your usual speakers or headphones. Let participants know you use an avatar.
4. **Pause lip sync** stops mouth motion while leaving the camera live. Mute audio separately in Teams. Muting Teams alone leaves Localune listening to your microphone.
5. Turn off video in the meeting app before choosing **Stop camera** so it cannot switch to another camera. Closing the page also ends the session. Start a new session after a disconnect or the one-hour limit.

The portrait breathes, blinks and shifts its gaze even during pauses. Speech rhythm adds small nods and changes in shoulder position. These gestures are synthesized locally. They do not track your actual movements. Use a portrait with visible shoulders and a little space around the head.

If no input appears, check the system sound settings. A connected Bluetooth speaker needs a hands-free profile to provide microphone input. Localune waits briefly for the selected device to appear. If an explicitly chosen device disconnects, reconnect it or select another microphone.

Localune processes microphone audio in memory without storing a recording or transcript. The meeting app handles all audio. Camera motion can lag under heavy GPU load.

## Meeting devices on Ubuntu

This setup connects an existing Talk avatar to a meeting app on the **same Linux desktop**.
The Host Runner provides the devices. You stay in control of joining, muting and
leaving. [Teams for Web](https://learn.microsoft.com/en-us/microsoftteams/new-teams-web)
supports Chrome on Linux. An organization can restrict devices and sharing.

1. In Chrome, sign in as an administrator on localhost. Open **Talk to an avatar**
   and select a profile you can share with other participants.
2. Select **Start meeting**. Once the Host Runner has created the virtual devices,
   allow microphone access in Chrome if prompted. No physical microphone is required.
   If device names are hidden, Chrome briefly opens its default microphone to
   obtain permission. The call accepts only **Localune Return**. Wait for the
   animated portrait. The avatar starts with listening paused.
   **Show “Localune · AI AVATAR” on video** toggles the label for both the
   camera and the avatar window. It starts off when you open Talk. You can
   change it during a meeting. Always tell participants you are using an avatar.
3. In the [Teams audio settings](https://support.microsoft.com/en-us/teams/meetings/manage-audio-settings-in-microsoft-teams-meetings)
   select **Computer audio** and choose the devices below. Check the preview and
   mic meter before unmuting. If needed, allow camera or microphone access for
   the meeting site and reopen the device list after the avatar appears.

| Meeting app setting | Choose | Purpose |
| --- | --- | --- |
| Camera | **Localune Camera** (V4L2) or **Localune-Camera** (PipeWire) | Avatar with an optional AI label |
| Microphone | **Localune Mic** | Synthesized voice only |
| Speaker | **Localune Meeting** | Participants' voices go to Talk via Localune Return |

Check the speaker connection above the avatar. If Localune shows **No audio connection**, select **Localune Meeting** in the meeting app on the avatar computer. If the app already displays that name, select a different speaker and switch back. Do this after the avatar starts, including when you rejoin a meeting. Localune listens to the meeting speaker output. It does not capture the desktop mix. Hearing the avatar on another computer confirms only the outgoing route.

A connection means some application is playing to the virtual speaker. It can still be silent. After participants consent, choose **Listen to meeting**, have another participant speak and watch **Incoming meeting audio**. If the meter stays flat, check the far-end microphone, the meeting app’s selected speaker and playback volume. A paused or inactive playback stream can also show as disconnected.

4. If the camera is absent, click **Open avatar window** in Talk and share
   just the **Localune · AI Avatar** window or tab. Keep it open. Do not share
   the Talk controls, transcript, desktop or computer sound. Keep the two audio
   selections above. With a virtual speaker you will not hear normal playback.
   Select **Monitor in headphones** in Talk to hear replies and, while listening,
   participants through a separate physical output. Monitoring starts off.
5. Introduce the avatar as an AI assistant and identify who it represents.
   Obtain participants' consent. Select **Listen to meeting** when the avatar
   should answer. It answers after a pause and can be interrupted. All speakers
   share one input. Pause listening during group discussion. **Pause listening**
   interrupts the current answer. Typed questions can still trigger speech.
   Use the meeting app's mute to block **all** outgoing speech.
6. Mute or leave the meeting **before** ending the avatar call. Meeting apps
   may switch to a physical device when a virtual device disappears. **End call**
   closes the output window and releases the temporary routes. To start another
   meeting, use the same Talk page.

Audio and video leave the computer through the meeting app. Other local apps
with device access can also consume the virtual outputs. Localune keeps the
normal Talk text history, including transcribed questions and answers. It does
not save a meeting recording. The external meeting service has its own policies.
The avatar answers ordinary conversation questions, including anything it can
infer from the profile. The owner must explicitly allow web requests from participants before starting. Image generation stays unavailable in meetings.

### Prepare the Ubuntu desktop

The Host Runner needs a signed-in PipeWire desktop, system Python with Pillow
and PyGObject, GStreamer and PipeWire tools. Install missing packages once.

```sh
sudo apt install python3-gi python3-pil gir1.2-gstreamer-1.0 gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-x gstreamer1.0-pipewire pipewire-bin
```

The Host Runner starts the devices after FlashHead and the speech models are
ready. No separate desktop launcher or pairing link is required.

A native PipeWire camera is available without a kernel module. Some Chrome
builds enumerate only V4L2 cameras. For these, on a machine with
`v4l2loopback` installed and **not already loaded**, an administrator can use
the following command before starting a meeting. Choose an unused number.
If the module already serves another app, preserve it and ask the desktop
administrator to add a separate camera. Never unload an in-use camera.

```sh
sudo modprobe v4l2loopback devices=1 video_nr=42 card_label="Localune Camera" exclusive_caps=1
```

The Host Runner discovers the writable virtual device by label, independent of the
example number. The module command lasts until reboot. If the camera is absent
or inaccessible, Talk offers the PipeWire camera and window sharing.
Test each meeting app and organization separately before a real call.

## Prepare a host

This adapter is for an administrator-prepared Linux host with two compatible NVIDIA cards of at least 11,000 MiB each, at least 24 GiB host RAM and user memory scopes. Leave room for the rest of the system. With the default renderer one card runs an installed local language GGUF up to 9 GiB with an 8,192-token context on a new load. The other card takes the speech and animation session with a 16 GiB host reservation. Close incompatible split model loads in Models before calling. The language model follows normal managed runtime residency after a call.

- Prepare the existing Live base and Animated portrait extension in the application, including their license checks. See [Live prerequisites](plans/live-identity.md). Install a suitable local language model.
- Configure the native Host Runner with an absolute `AI_STATION_AVATAR_VOICE_PYTHON` for VoxCPM 2.0.3 with CUDA PyTorch, NumPy and SoundFile, and `AI_STATION_TRANSCRIPTION_PYTHON` for faster-whisper with CTranslate2. The managed Live interpreter runs both portrait preparation and ONNX expression inference. Use dedicated administrator-prepared interpreters. Packages, interpreter paths and model roots cannot be chosen by browser requests.
- Point `AI_STATION_AVATAR_SPEECH_MODELS` at a direct local directory with `vox/`, `small/` and `expressions/`. Use the files listed in [the pinned recipe](../host-runner/ai_station_runner/recipes/avatar-voice-v1.json) from [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2), [Wav2ARKit](https://huggingface.co/myned-ai/wav2arkit_cpu/tree/48b7d27a147d4dfcce4c8225b11209ce4cd76e05) and [faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small). Check the upstream terms for the intended use. Each listed file must be owned by the Runner user, read-only, with a single link, the expected byte length and digest. No files are downloaded by a call. Keep the ONNX graph and external data file together in `expressions/`.
- Restart the Host Runner when idle. Check `GET /api/live/capabilities?mode=conversation` in an authenticated session. A missing runtime keeps calling disabled. This profile currently requires manual speech setup on other machines.

## Optional FlashHead Lite renderer

This is a manual Linux administrator profile. Keep the Live prerequisites above. Review [the component terms and pinned revisions](plans/flashhead-lite-local-test.md) before installation. Use a dedicated, directly owned directory with no group or world write access. Set the Host Runner variable `AI_STATION_AVATAR_FLASHHEAD_ROOT` to that directory. It must contain the following items.

- `env/bin/python` with CUDA PyTorch, Triton, OpenCV, NumPy and the [pinned SDK](https://github.com/Soul-AILab/SoulX-FlashHead/tree/8ca0f753181ec972eb6eff8455638f0878a74317) dependencies. The tested environment used Python 3.12, PyTorch 2.14 cu130, Transformers 4.57.3, Diffusers 0.36.0 and xFuser 0.4.3.
- `sdk/flash_head/` with just the listed Python files and configuration. Put the Lite and LTX weights in `models/soul/` and the Wav2Vec2 encoder in `models/w2v/`. The [file inventory](../host-runner/ai_station_runner/recipes/flashhead-lite-v1.json) lists the exact paths, sizes and SHA-256 digests. Files must be read-only and have a single link. Preserve upstream licenses.
- Restart the idle Runner. Verify that conversation capabilities advertise `renderer=flashhead-lite`. Invalid installations disable calling. To restore the original renderer, clear the variable and restart the idle Runner.

Use a language model small enough to leave the required free VRAM on both cards. Stop incompatible loads in Models first. A new conversation load splits the selected GGUF across both GPUs. The session checks both existing llama.cpp locks and device identities, then acquires a second exclusive pair of locks for its own media processes. FlashHead needs at least 6400 MiB free, and the card with more room must have at least 7300 MiB free for VoxCPM2. Other workloads wait. Speech recognition uses Whisper Small on CPU by default. The language model runs on the GPUs.

The face worker verifies a single face and generates 24 new frames per 960 ms of speech at 512 × 512 with four denoising steps by default. When rendering falls behind during a live reply, the worker temporarily uses Lite’s two-step schedule to preserve speech continuity. Some frames may lose fine detail. It returns to four steps as the buffer recovers. Offline renders are unchanged. Before loading FlashHead, the worker uses the verified LivePortrait models to animate three quiet breaths, small head turns, gaze shifts and blinks. These 328 frames stay in session memory and repeat at 25 fps during listening, transcription and response preparation. The movements are synthesized and do not track participants. FlashHead takes over for speech. Preparing these gestures adds startup time but requires no concurrent portrait inference during a conversation. Bounded queues overlap voice generation, rendering and delivery. Interrupting a turn discards queued samples and frames. For longer answers the next speech fragment can be synthesized while the current one is still playing. A small initial buffer absorbs variations in rendering time. Slower hardware can still introduce pauses. Initial loading and verification can take considerably longer than a spoken turn.

### Optional GPU transcription for FlashHead

For higher recognition quality, set the Host Runner variable `AI_STATION_AVATAR_TURBO_ROOT` to a separate absolute directory. This profile uses [Whisper large-v3-turbo converted for faster-whisper](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo/tree/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf) with INT8 weights, FP16 arithmetic and a five-beam search. Use the existing transcription interpreter with CUDA-capable CTranslate2. The tested versions are faster-whisper 1.2.1 and CTranslate2 4.8.3 on Linux x86-64.

Install the five pinned files under `turbo/` and the two libraries from [nvidia-cublas-cu12 12.6.4.1](https://pypi.org/project/nvidia-cublas-cu12/12.6.4.1/) under `cublas/`. Keep the licenses at the root and follow the [exact file inventory](../host-runner/ai_station_runner/recipes/avatar-turbo-v1.json). Both folders and the root must be direct, Runner-owned directories without group or public write access. Files must be private read-only regular files with one link. Do not modify the global library search path. The supervisor exposes these libraries only to the recognition process after verification.

Restart the idle Runner and check for `recognizer=whisper-turbo-cuda` in the conversation capabilities. The GPU with more free memory hosts the face and recognizer (at least 7,900 MiB free after the language model loads). The other needs at least 7,300 MiB for voice. An incomplete installation disables startup. Clear the variable and restart the idle Runner to return to Whisper Small. This setting applies only to conversations, independently of transcription for uploaded media.

With both speech profiles installed, Localune first checks whether Turbo fits after the language model loads. If it does not, the same call can use the verified Whisper Small recognizer on the CPU. The face then needs 6,400 MiB and the voice needs 7,300 MiB. The call displays this change. The language model, face and voice remain on the GPUs. To change the model, open **Avatars → Talk to an avatar → Local language model** under the saved avatar. Stop an incompatible load in **Models** first.

## Execution

The session is a normal Task and Run with an explicit load dependency when necessary. The worker reserves the speech card, rechecks profile ownership and references, and dispatches a typed request through the private Unix socket. The supervisor verifies weights and snapshots input files into sealed memory before launching bounded children. Only the server chooses child modules and local paths. The browser opens one same-origin authenticated WebSocket. The proxy periodically rechecks account, profile and artifact access.

Whisper detects language and decodes each short utterance from the same encoder pass. Replies use normal Chat turns. While Chat streams the answer, FlashHead can begin on a complete sentence or a clause. The browser groups subsequent sentences into speech commands up to 320 characters, paces synthesis against the audio clock and discards buffered speech on interruption. VoxCPM2 produces PCM. With the default renderer, LivePortrait renders 60 head poses with 24 mouth shapes each during startup. The portrait worker retains complete JPEG frames in memory and releases the rendering networks before voice warm-up. Wav2ARKit estimates facial expression coefficients on the CPU using 320 ms of history and up to 160 ms of lookahead. For each 40 ms block the worker smooths the opening and rounding controls and chooses one complete portrait. An interruption discards pending selections. The head motion repeats and the range of lip shapes is finite. This profile does not perform live face tracking or meeting delegation. Browser presentation depends on inference speed, network and playback buffering.

Stop, disconnect and worker recovery reuse Live ownership and fencing. Raw stream content does not go through the Run event log. Interruptions advance a turn identifier and retire queued audio and images. A closed microphone stream is never replayed on recovery.

Normal tests use fake models and an isolated socket. Hardware qualification requires explicit opt-in, an authorized portrait and voice, an idle card and the exact installed dependencies. Check cold start, a Polish and an English question, transcribed text, audible playback, interruption, a call longer than 15 seconds, account revocation and release of the native process. The [roadmap](plans/realtime-avatar-assistant.md) separates future model experiments and meeting integrations from this profile.

### Voice continuity and playback

During a FlashHead reply, the voice worker keeps the original voice reference and the first complete spoken phrase as a short example for the following phrases. It never builds a growing recording. A new speech sequence starts from the original voice reference. The example stays in the private worker and is discarded on reset or exit.

Use **Voice volume** during a private call to adjust playback on the listening device. The default 200% doubles quieter samples, with soft limiting on peaks. Changing it also affects speech already queued for playback. It leaves microphone input and meeting output unchanged.
