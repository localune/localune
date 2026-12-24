"""Overlap speech, 960 ms neural rendering windows and bounded browser playback."""

import asyncio
import time

from ai_station_runner.avatar_stream import MAX_REPLY_SAMPLES, RATE, SAMPLES, call

WINDOW = 24
BLOCK = SAMPLES * 2
MAX_PHRASE_SAMPLES = RATE * 55


def continuation_mode(lead, normal_cost):
    """Spend fewer denoising steps only when playback is at risk."""
    # When a normal window is slower than real time, rebuild enough
    # headroom to try full quality again. Preserve 25 fps and audio rate.
    duration = WINDOW * SAMPLES / RATE
    if lead < duration - 0.1 or (normal_cost > duration and lead < 2.4):
        return b"Q"
    return b"C"


async def speak(broker, body, current, emit, more=None):
    audio = asyncio.Queue(maxsize=2)
    frames = asyncio.Queue(maxsize=WINDOW * 2)

    async def put(queue, item):
        while current():
            try:
                await asyncio.wait_for(queue.put(item), 0.1)
                return
            except TimeoutError:
                continue

    async def take(queue):
        while current():
            try:
                return await asyncio.wait_for(queue.get(), 0.1)
            except TimeoutError:
                continue
        return None

    async def synthesize():
        pending = bytearray()
        command = b"S" + body
        generated = phrase = 0
        while current():
            patch = await call(broker.voice, command)
            if patch == b"E":
                # Keep the trailing partial window for the next utterance.
                # Reserve a complete phrase before acknowledging its text.
                # A rollover after 25 seconds would stall the sample clock
                # while the next voice and portrait windows warm up again.
                if current() and more is not None and generated <= MAX_REPLY_SAMPLES - MAX_PHRASE_SAMPLES:
                    words = await more()
                    # Give the text stream time to finish the next sentence
                    # only while a full render window is still waiting.
                    while words is None and current() and not audio.empty():
                        await asyncio.sleep(0.02)
                        words = await more()
                    if words is not None:
                        phrase = 0
                        command = b"C" + words
                        continue
                if pending:
                    await put(audio, bytes(pending))
                await put(audio, None)
                return
            if patch[:1] != b"A" or not BLOCK <= len(patch) - 1 <= 8 * BLOCK or (len(patch) - 1) % BLOCK:
                raise ValueError("Invalid generated speech patch")
            command = b"N"
            samples = (len(patch) - 1) // 2
            phrase += samples
            generated += samples
            if phrase > MAX_PHRASE_SAMPLES:
                raise ValueError("Live speech exceeded the phrase budget")
            pending.extend(patch[1:])
            if len(pending) >= WINDOW * BLOCK:
                await put(audio, bytes(pending[: WINDOW * BLOCK]))
                del pending[: WINDOW * BLOCK]
        if command == b"N":
            await call(broker.voice, b"X")

    async def render():
        rendered = 0
        normal_cost = 0.0
        while (pcm := await take(audio)) is not None:
            now = time.monotonic()
            # A fast renderer may fill the queue before the sender has set
            # its clock. Only the very first window resets motion history.
            if not rendered:
                command = b"S"
            elif first is None:
                command = b"C"
            else:
                command = continuation_mode(first + rendered / RATE - now, normal_cost)

            for start in range(0, len(pcm), BLOCK):
                if not current():
                    return
                frame = await call(broker.face, command + pcm if start == 0 else b"N")
                if not start:
                    if command != b"Q":
                        normal_cost = time.monotonic() - now
                    counter = "fast_windows" if command == b"Q" else "full_windows"
                    broker.counts[counter] = broker.counts.get(counter, 0) + 1
                if not frame.startswith(b"F"):
                    raise ValueError("Missing speech frame")
                await put(frames, (pcm[start : start + BLOCK], frame))
            rendered += len(pcm) // 2
        await put(frames, None)

    offset = 0
    first = None
    async with asyncio.TaskGroup() as group:
        group.create_task(synthesize())
        group.create_task(render())
        while (item := await take(frames)) is not None:
            if first is None:
                first = time.monotonic()
            # Leave enough buffered speech for the start of the next phrase.
            await asyncio.sleep(max(0, first + offset / RATE - 2.45 - time.monotonic()))
            if not current():
                break
            if offset >= MAX_REPLY_SAMPLES:
                raise ValueError("Live speech exceeded the turn budget")
            await emit(offset, *item)
            offset += SAMPLES
    return offset
