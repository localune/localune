"""Optional fit of complete spoken cues through elastic still-image holds."""

import math
from fractions import Fraction

from app.studio_pcm import cue_frames
from app.studio_storyboard import visual_origin


def fit_measured(storyboard, voices, sources):
    floors, weights = [], []
    for index, shot in enumerate(storyboard.scenes):
        voice = voices.get(index)
        spoken = cue_frames(voice) if voice else 30
        origin = storyboard.scenes[visual_origin(storyboard, index)]
        kind = sources.get(str(origin.source_artifact_id), {}).get("kind")
        elastic = origin.visual_kind in {"image", "graphics"} or (
            origin.visual_kind == "library" and kind == "image"
        )
        if origin.visual_kind == "library" and not elastic and spoken > shot.duration_frames:
            raise ValueError(
                f"Scene {index + 1}: complete narration needs {spoken / 30:g}s, beyond its planned Library window of {shot.duration_frames / 30:g}s. Choose a longer source window or move some narration to another scene."
            )
        floor = max(30 if elastic else shot.duration_frames, spoken)
        if floor > 2700:
            raise ValueError(f"Scene {index + 1}: complete narration exceeds the ninety-second scene limit")
        floors.append(floor)
        weights.append(max(0, shot.duration_frames - floor) if elastic else 0)
    target = max(storyboard.frames, sum(floors))
    if target > 18000:
        raise ValueError("Complete narration and retained video windows exceed the ten-minute edit limit")
    remaining = target - sum(floors)
    if remaining:
        shares = [Fraction(remaining * weight, sum(weights)) for weight in weights]
        lengths = [floor + math.floor(share) for floor, share in zip(floors, shares, strict=True)]
        for index in sorted(range(len(shares)), key=lambda i: (-(shares[i] % 1), i))[: target - sum(lengths)]:
            lengths[index] += 1
    else:
        lengths = floors
    # For newly measured presenter takes spend spare time on the moving
    # graphics instead of holding a finished speaker on camera. Never borrow
    # from speech, change a clip window or remove a deliberately silent beat.
    ends = (0, len(lengths) - 1)
    if len(lengths) >= 3 and all(
        "padding_frames" in voices.get(i, {}) and storyboard.scenes[i].visual_kind == "graphics" for i in ends
    ):
        cards = [
            i
            for i in range(1, len(lengths) - 1)
            if i in voices and storyboard.scenes[i].visual_kind == "graphics"
        ]
        for index in ends:
            spare = lengths[index] - floors[index] - 12
            for card in sorted(cards, key=lambda i: lengths[i] - floors[i]):
                room = min(2700, floors[card] + 60) - lengths[card]
                move = max(0, min(spare, room))
                lengths[card] += move
                lengths[index] -= move
                spare -= move
        # A long cast read can be much faster on some lines than on
        # others. Spread excess holds across flexible narrated scenes
        # instead of leaving multi-second holes after the fastest lines.
        if storyboard.frames >= 3000:
            flexible = [
                i
                for i in range(1, len(lengths) - 1)
                if "padding_frames" in voices.get(i, {})
                and storyboard.scenes[i].visual_kind in {"graphics", "image"}
            ]
            balance_holds(lengths, floors, flexible)
    values = storyboard.model_dump(mode="json")
    for shot, length in zip(values["scenes"], lengths, strict=True):
        shot["duration_frames"] = length
    return type(storyboard).model_validate(values)


def balance_holds(lengths, floors, flexible):
    """Cap a hold at 0.6s or the lowest feasible common ceiling."""
    spare = sum(lengths[i] - floors[i] for i in flexible)
    if not spare:
        return
    low, high = 18, 2700
    while low < high:
        cap = (low + high) // 2
        if sum(min(cap, 2700 - floors[i]) for i in flexible) >= spare:
            high = cap
        else:
            low = cap + 1
    for i in flexible:
        lengths[i] = min(lengths[i], floors[i] + low)
        spare -= lengths[i] - floors[i]
    while spare:
        available = [i for i in flexible if lengths[i] < min(2700, floors[i] + low)]
        for i in sorted(available, key=lambda j: lengths[j] - floors[j])[:spare]:
            lengths[i] += 1
            spare -= 1
