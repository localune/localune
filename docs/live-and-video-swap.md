# Live and Video Swap

Open **Avatars → Live camera** to preview a face or voice change as you perform. Choose **Video Swap** for a recording.
For a virtual camera in Teams or Zoom, see [Video only](avatar-conversations.md#video-only).
Use faces, voices and recordings you have permission to use. Tell viewers when you alter a performance.

## Live preview

Choose a portrait and a short voice recording in **Live**, then start your browser
camera and microphone. Localune transforms the preview locally. It keeps the
same references throughout the session and stops capture when you leave the page.
Live camera frames and microphone samples are not recorded by default.

Choose **Face swap** to keep your camera scene, or **Animated portrait** to drive
the reference portrait with your expressions and head motion, keeping its hair
and appearance. The optional portrait extension reuses the prepared Live runtime.
Start facing the camera with a relaxed expression to calibrate motion.

An administrator prepares the optional runtime from the Live page, with reviewed
sizes and component licenses. The first qualified profile uses Linux and NVIDIA
GPUs with compute capability 7.5 or newer. Allow one GPU per enabled medium, at least
4 GiB VRAM each and 16 GiB system RAM. Face and voice together currently require
two compatible GPUs. Use localhost or your private HTTPS address for camera/mic
permissions. Ordinary HTTP LAN access cannot provide browser capture.

This experimental Linux feature runs locally. On two RTX 3060 12 GB cards,
Face swap with voice reached about **10 fps** and Animated portrait with voice
about **5 fps**. The portrait engine alone measured **6.7 fps**. These
tests used synthetic browser capture.
The Live workspace does not export virtual devices to OBS or Zoom.
[Implementation and measured qualification →](plans/live-identity.md)

![Live Animated portrait with Morgan Freeman and the synthetic webcam participant visible in Show local input](../website/assets/live.png)

*Actual local-model preview. The inset is a fictional, AI-generated webcam
participant. The main view animates a public-domain Morgan Freeman portrait.
This synthetic demonstration does not imply endorsement.*

## Video Swap for recorded clips

Open **Video Swap** or follow **Swap a recorded
video** from Live. Prepare the Live face and voice runtime on Linux first.
The offline renderer processes one frame at a time on one compatible NVIDIA
GPU and reserves 12 GiB of host RAM. It needs no webcam or microphone.

1. Upload an MP4, MOV or WebM, or choose one from your Library. Keep one
   face clearly visible throughout. Use only material and identities you
   have permission to use.
2. Select a clear JPG or PNG portrait. The replacement covers the face.
   Hair, clothes, body movement and surroundings come from the original clip.
3. Optionally add a clean WAV, MP3 or FLAC voice sample. Use one speaker.
   Conversion affects the whole soundtrack, including background sounds.
   Without a sample, existing audio is re-encoded to AAC and silent clips stay silent.
4. Choose **Render MP4**. You can leave the page, check progress or stop a
   render. Preview the synthetic result and download it from the workspace
   or Library. Disclose the edit when sharing.

Limits include 96 MiB for a new video upload, 512 MiB for a Library video,
20 MiB per reference, one video and at most one audio track, five minutes,
18,000 frames at 1–60 fps, even dimensions up to 4K and 2 GiB per export.
The job stops after an hour or if it cannot track exactly one face.
