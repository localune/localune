"""Local speech checks for generated multi-shot presenters, before animation."""

import re
import unicodedata
from difflib import SequenceMatcher

from app.events import append_event
from app.models import Artifact, Run

RETRY_THRESHOLD = 0.26
MAX_RETAKES = 2


INITIALS = re.compile(r"\b([A-Z]{2,5})(s?)\b")


def pronounce_initials(text, language):
    """Cue a letter-by-letter read on the English cast without editing the transcript."""
    if language != "en" or text.isupper():
        return text

    def spell(match):
        letters, plural = match.groups()
        # Prefer natural pronunciation for longer word-like acronyms.
        if len(letters) > 2 and re.search("[AEIOUY]", letters[:-1]):
            return match.group()
        return "-".join(letters) + plural

    result = INITIALS.sub(spell, text)
    return result if len(result) <= 1000 else text


def words(text):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


def discrepancy(script, heard):
    """Compare position as well as wording. Ignore case and punctuation."""
    expected, actual = words(script), words(heard)
    if not expected or expected == actual:
        return 0.0
    if not actual:
        return 1.0

    # A missing initial can change the name even when every surrounding
    # word is correct. Spaced or dotted initials are equivalent in ASR.
    if not script.isupper():
        for match in INITIALS.finditer(script):
            letters = match[1].casefold()
            pattern = r"[\W_]*".join(letters)
            if not re.search(r"\b" + pattern + r"s?\b", heard.casefold()):
                return max(0.5, 1 - SequenceMatcher(None, expected, actual, autojunk=False).ratio())

    # ASR often splits one word in two, which otherwise moves a matching
    # word outside a three-token boundary. Preserve actual word/number changes.
    normalized = []
    for _, start, end, left, right in SequenceMatcher(None, expected, actual, autojunk=False).get_opcodes():
        target, observed = expected[start:end], actual[left:right]
        normalized.extend(target if "".join(target) == "".join(observed) else observed)
    actual = normalized

    def score(a, b):
        return 1 - SequenceMatcher(None, a, b, autojunk=False).ratio()

    whole = score(expected, actual)
    edge = max(score(expected[:3], actual[:3]), score(expected[-3:], actual[-3:]))
    # A single dropped or substituted word in the attack or payoff merits
    # a second reading. Break edge ties using the entire take.
    return max(whole, 0.8 * edge + 0.2 * whole)


def read_take(session, root, take, script):
    from app.fish_speech import source_snapshot, transcript_text
    from app.studio_audio_production import completed_audio

    audio_id = completed_audio(session, root, root, {"kind": "voice", "run_id": take["speech"]})
    transcript = session.get(Run, take["transcript"])
    if (
        not transcript
        or transcript.owner_id != root.owner_id
        or transcript.task_id != root.task_id
        or transcript.parameters.get("studio_audio_root_id") != root.id
        or transcript.parameters.get("parent_artifact_ids") != [audio_id]
    ):
        raise ValueError("Speech review must use this take's owned transcript")
    heard = transcript_text(session, source_snapshot(session.get(Artifact, audio_id)), transcript)
    return audio_id, discrepancy(script, heard)


def advance_review(session, run, root, plan, voice, voices, reference, pending):
    from app.studio_audio_production import completed_audio, continuation, create_audio_run
    from app.transcription import TranscriptionRequest, create_transcription_run

    scene = pending["scene"]
    line = plan.scenes[scene].narration
    first = pending.get("first")
    if pending["kind"] == "voice":
        audio_id = completed_audio(session, run, root, pending)
        child = create_transcription_run(
            session, TranscriptionRequest(audio_artifact_id=audio_id), task=run.task, parent_run_id=run.id
        )
        continuation(
            session,
            run,
            root,
            voices,
            child,
            "review",
            scene,
            reference,
            review={"speech": pending["run_id"], "first": first},
        )
        return True
    take = {"speech": pending["speech"], "transcript": pending["run_id"]}
    selected, error = read_take(session, root, take, line)
    if first:
        original, previous = read_take(session, root, first, line)
        if previous <= error:
            selected, error = original, previous
    elif error > RETRY_THRESHOLD and root.metadata_json.get("voice_retries", 0) < MAX_RETAKES:
        # Keep the actual speaker. A new reference conditions the first line,
        # later takes keep the opening voice but drop phrase directions.
        anchor = voice.reference_artifact_id or reference or next(iter(voices.values()), selected)
        spoken = pronounce_initials(line, voice.language) if root.parameters.get("studio_cast") else line
        request = voice.request(spoken, anchor)
        prior = session.get(Run, pending["speech"])
        if voice.engine == "chatterbox":
            from app.audio_schema import SpeechDelivery

            request.delivery = SpeechDelivery(exaggeration=0.45, cfg_weight=0.5, temperature=0.55)
        elif (
            prior.parameters.get("text") == request.text
            and prior.parameters.get("reference_artifact_id") == anchor
        ):
            alternate = "[clear diction] " + line
            if len(alternate) <= 1000:
                request = voice.request(alternate, anchor)
            else:
                request = None
        if request is not None:
            child = create_audio_run(session, request, task=run.task, parent_run_id=run.id)
            root.metadata_json = {
                **root.metadata_json,
                "voice_retries": root.metadata_json.get("voice_retries", 0) + 1,
            }
            continuation(session, run, root, voices, child, "voice", scene, reference, review={"first": take})
            append_event(
                session, run.id, "studio.voice.retry", {"scene": scene, "difference": round(error, 3)}
            )
            return True
    voices[str(scene)] = selected
    append_event(
        session,
        run.id,
        "studio.voice.checked",
        {
            "scene": scene,
            "difference": round(error, 3),
            "retried": bool(first),
            "needs_review": error > RETRY_THRESHOLD,
        },
    )
    return False
