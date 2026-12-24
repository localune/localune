"""Original, local voice references for presenter productions without supplied audio."""

from hashlib import sha256
from pathlib import Path

from app.artifacts import register_file
from app.audio import wav_metadata
from app.events import append_event
from app.studio_audio_production import voice_sample

# Fixed package assets, never a path, library search or identifier from a model.
CAST = {
    ("en", "female"): ("alto-en.wav", "d460f31d4a09e6788db55bf0eeb2c7942b19e453164e59c5d8ab0e3fa2c24d91"),
    ("pl", "female"): ("alto.wav", "ffd8676d73f576b32002b9b8237ecf7eeedf6fcf43c445627e7ce441549e472e"),
    ("pl", "male"): ("baritone-pl.wav", "28816ee061389982948bb309849d5e59949411428b92d6f98001d87e313fe6f9"),
    ("en", "male"): ("baritone.wav", "6d403710a5d01fe3b1ee9e35e3902c29232c1cf92e227078486dd7afbb6b0c77"),
}


def bind_voice(session, wrapper):
    from app.audio import capabilities
    from app.transcription import capabilities as transcription

    params = wrapper.parameters
    speaker = params.get("presenter_speaker")
    language = (params.get("narration_language") or params.get("presenter_language") or "").split("-")[0]
    key = (language, speaker)
    if (
        key not in CAST
        or params.get("voice_sample")
        or not params.get("portrait_prompt")
        or params.get("presenter_pace") != "natural"
    ):
        return
    profile = capabilities()
    if (
        not profile.get("available")
        or profile.get("backend") != "chatterbox"
        or language not in profile.get("languages", [])
        or (profile.get("delivery") or {}).get("version") != "chatterbox-controls-v1"
    ):
        return
    sample = packaged_sample(session, wrapper, language, speaker)
    cast = {
        "voice_sample": voice_sample(session, sample.id, verify=True),
        "voice_language": language,
        "voice_engine": "chatterbox",
        "studio_cast": speaker,
        "cast_review": bool(transcription().get("available")),
    }
    wrapper.metadata_json = {**wrapper.metadata_json, "original_voice": cast}
    append_event(
        session,
        wrapper.id,
        "studio.voice.cast",
        {"engine": "chatterbox", "language": language, "speaker": speaker},
    )


def packaged_sample(session, wrapper, language, speaker):
    key = language, speaker
    filename, expected = CAST[key]
    path = Path(__file__).with_name("voices") / filename
    if path.resolve(strict=True) != path or path.stat().st_size > 1024**2:
        raise ValueError("Invalid packaged voice sample")
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError("The original Studio voice sample changed")
    sample = register_file(
        session,
        source=path,
        artifact_type="audio",
        mime_type="audio/wav",
        original_filename=filename,
        run_id=wrapper.id,
        metadata={
            **wav_metadata(data),
            "internal_media": True,
            "studio_voice_reference": True,
            "synthetic": True,
        },
    )
    if sample.sha256 != expected or sample.owner_id != wrapper.owner_id:
        raise ValueError("Invalid Studio voice copy")
    return sample
