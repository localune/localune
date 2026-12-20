"""Subtitle tracks from a Studio shot clock, independent of the video renderer."""

import html
import re
import textwrap
from fractions import Fraction

import av

from app.studio_pcm import PAD_FRAMES

# ISO 639-1 -> ISO 639-2/T. MP4 language tags use three letters.
LANGUAGES = dict(
    (pair[:2], pair[2:])
    for pair in """
aaaar ababk aeave afafr akaka amamh anarg arara asasm avava ayaym azaze babak bebel bgbul
bhbih bibis bmbam bnben bobod brbre bsbos cacat ceche chcha cocos crcre csces cuchu cvchv
cycym dadan dedeu dvdiv dzdzo eeewe elell eneng eoepo esspa etest eueus fafas ffful fifin
fjfij fofao frfra fyfry gagle gdgla glglg gngrn guguj gvglv hahau heheb hihin hohmo hrhrv
hthat huhun hyhye hzher iaina idind ieile igibo iiiii ikipk ioido isisl itita iuiku jajpn
jvjav kakat kgkon kikik kjkua kkkaz klkal kmkhm knkan kokor krkau kskas kukur kvkom kwcor
kykir lalat lbltz lglug lilim lnlin lolao ltlit lulub lvlav mgmlg mhmah mimri mkmkd mlmal
mnmon mrmar msmsa mtmlt mymya nanau nbnob ndnde nenep ngndo nlnld nnnno nonor nrnbl nvnav
nynya ococi ojoji omorm orori ososs papan pipli plpol pspus ptpor quque rmroh rnrun roron
rurus rwkin sasan scsrd sdsnd sesme sgsag sisin skslk slslv smsmo snsna sosom sqsqi srsrp
ssssw stsot susun svswe swswa tatam tetel tgtgk ththa titir tktuk tltgl tntsn toton trtur
tstso tttat twtwi tytah uguig ukukr ururd uzuzb veven vivie vovol wawln wowol xhxho yiyid
yoyor zazha zhzho zuzul
""".split()
)
MS = Fraction(1, 1000)


def narration_windows(plan, voices):
    """Use measured speech inside each cut, not the pre-production estimates."""
    frame = 0
    windows = []
    for index, scene in enumerate(plan.scenes):
        start = round(frame * 1000 / 30)
        frame += scene.duration_frames
        end = round(frame * 1000 / 30)
        if not scene.narration.strip():
            continue
        take = voices.get(str(index))
        if take:
            start += round(take.get("padding_frames", [PAD_FRAMES])[0] * 1000 / 30)
            end = min(end, start + round(take["samples"] * 1000 / take["sample_rate"]))
        if end <= start:
            raise ValueError("Invalid spoken interval")
        windows.append((start, end, scene.narration))
    if not windows:
        raise ValueError("No narrated Studio scenes in this film")
    return windows


def blocks(text, width=41):
    """Prefer punctuation and balance two lines, including unspaced scripts."""
    text = " ".join(text.split())
    while text:
        limit = 2 * width
        if len(text) > limit:
            breaks = [m.end() for m in re.finditer(r"[。？！]|[.!?,;:]\s+", text[:limit]) if m.end() >= width]
            stop = breaks[-1] if breaks else text.rfind(" ", width, limit + 1)
            if stop < 0:
                stop = limit
        else:
            stop = len(text)
        phrase = text[:stop].strip()
        lines = textwrap.wrap(phrase, width, break_on_hyphens=False)
        if len(lines) > 2:
            phrase = lines[0]
            stop = len(phrase)
            lines = [phrase]
        if len(lines) == 2:
            spaces = [i for i, c in enumerate(phrase) if c == " " and len(phrase) - 1 - width <= i <= width]
            if spaces:
                pos = min(spaces, key=lambda i: abs(2 * i - len(phrase)))
                lines = [phrase[:pos], phrase[pos + 1 :]]
        yield "\n".join(lines)
        text = text[stop:].strip()


def cues(windows, translated):
    for (start, end, _), text in zip(windows, translated, strict=True):
        lines = list(blocks(text))
        total = sum(map(len, lines))
        left = start
        done = 0
        for line in lines:
            done += len(line)
            right = start + round((end - start) * done / total)
            if right <= left:
                raise ValueError("Subtitle text exceeds the available duration")
            yield left, right, line
            left = right


def timestamp(ms, sep):
    minutes, ms = divmod(ms, 60000)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{ms // 1000:02}{sep}{ms % 1000:03}"


def sidecar(track, *, vtt=False):
    sep = "." if vtt else ","
    return ("WEBVTT\n\n" if vtt else "") + "".join(
        f"{i}\n{timestamp(start, sep)} --> {timestamp(end, sep)}\n{html.escape(text, quote=False)}\n\n"
        for i, (start, end, text) in enumerate(track, 1)
    )


def mux(source, destination, language, track):
    """Copy the original A/V packets. Interleave UTF-8 tx3g samples on the same timeline."""
    with (
        av.open(source, format="mp4", options={"enable_drefs": "0", "use_absolute_path": "0"}) as src,
        av.open(destination, mode="w", format="mp4", options={"movflags": "+faststart"}) as out,
    ):
        if sorted(s.type for s in src.streams) != ["audio", "video"] or not track:
            raise ValueError("Expected a complete narrated Studio MP4 and subtitles")
        streams = {s.index: out.add_stream_from_template(s) for s in src.streams}
        sub = out.add_mux_stream("mov_text", time_base=MS)
        code = language.split("-")[0]
        sub.metadata["language"] = LANGUAGES.get(code, code if len(code) == 3 else "und")
        sub.metadata["handler_name"] = language
        sub.disposition = 1
        index = 0
        for packet in src.demux():
            if packet.dts is None:
                continue
            while index < len(track) and track[index][0] * MS <= packet.dts * packet.time_base:
                start, end, text = track[index]
                payload = text.encode()
                sample = av.Packet(len(payload).to_bytes(2, "big") + payload)
                sample.dts = sample.pts = start
                sample.duration = end - start
                sample.time_base = MS
                sample.stream = sub
                out.mux(sample)
                index += 1
            packet.stream = streams[packet.stream.index]
            out.mux(packet)
        if index != len(track):
            raise ValueError("Subtitle track exceeds the source timeline")
