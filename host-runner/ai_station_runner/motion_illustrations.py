"""Fixed SVG motifs and seekable animation for narrated editorial graphics.

The director selects one bounded illustration. Only generated selectors,
numbers and static drawing commands enter the timeline.
"""

import math

from ai_station_runner.motion_contract import MarkerPlot

COLORS = dict(
    red="#ff595e",
    orange="#ff9b52",
    yellow="#ffd541",
    green="#92e468",
    teal="#51dfcc",
    blue="#4295ff",
    purple="#be92ff",
    white="#fcfcff",
)


def markers(plot):
    count = plot.count
    shapes = []
    if plot.arrangement == "ring":
        angles = [i * math.tau / count - math.pi / 2 for i in range(count)]
        positions = [(180 + 84 * math.cos(a), 100 + 84 * math.sin(a)) for a in angles]
        radius = min(13, 184 / count)
        if plot.center:
            shapes.append(f'<circle cx="180" cy="100" r="13" fill="{COLORS[plot.center]}"/>')
        if plot.boundary == "line":
            shapes.append('<path class="divider" d="M92 162L306 38"/>')
        elif plot.boundary == "circle":
            shapes.append('<circle class="divider" cx="180" cy="100" r="46"/>')
    else:
        columns = count if plot.arrangement == "row" else math.ceil(math.sqrt(count * 1.6))
        rows = math.ceil(count / columns)
        spacing = min(60, 320 / columns, 180 / rows)
        radius = spacing * 0.32
        positions = [
            (
                180 + (i % columns - (min(columns, count - i // columns * columns) - 1) / 2) * spacing,
                100 + (i // columns - (rows - 1) / 2) * spacing,
            )
            for i in range(count)
        ]
    shapes.extend(
        f'<circle class="beat" cx="{x:.3f}" cy="{y:.3f}" r="{radius:.3f}" fill="{COLORS[plot.color]}"/>'
        for x, y in positions
    )
    return (
        '<svg class="motif reveal markers" viewBox="0 0 360 200" aria-hidden="true">'
        + "".join(shapes)
        + "</svg>"
    )


def illustration(kind):
    if not kind:
        return ""
    if isinstance(kind, MarkerPlot):
        return markers(kind)
    if kind == "waveform":
        shapes = "".join(
            f'<rect class="beat" x="{20 + i * 10}" y="{100 - height / 2}" width="6" height="{height}" rx="3"/>'
            for i in range(33)
            for height in [round(12 + 145 * abs(math.sin(i * 0.65) * math.sin(i * 0.19)))]
        )
    elif kind == "conversation":
        shapes = """
        <g class="beat"><path class="glass" d="M56 19H234Q254 19 254 39V76Q254 96 234 96H82L40 114V39Q40 19 56 19Z"/>
        <path class="wire" d="M68 47H219M68 68H153"/></g>
        <g class="beat"><path class="solid" d="M168 107H296Q316 107 316 127V194L283 176H168Q148 176 148 156V127Q148 107 168 107Z"/>
        <path class="answer" d="M178 140H286"/></g>"""
    elif kind == "processor":
        pins = "".join(f"M{x} 8v22 M{x} 170v22" for x in range(132, 229, 16))
        shapes = f"""
        <path class="wire" d="{pins}"/><path class="wire" transform="rotate(90 180 100)" d="{pins}"/>
        <rect class="glass" x="110" y="30" width="140" height="140" rx="18"/>
        <rect class="wire" x="129" y="49" width="102" height="102" rx="10"/>
        <g class="beat"><path d="M180 64Q182 98 216 100Q182 102 180 136Q178 102 144 100Q178 98 180 64"/></g>"""
    elif kind == "layers":
        shapes = "".join(
            f'<g class="beat"><path class="glass" d="M180 {y}l134 52-134 52L46 {y + 52}Z"/></g>'
            for y in (90, 48, 6)
        )
    elif kind == "branch":
        shapes = '<path class="wire" d="M59 100H286 M120 100C184 100 156 28 220 28H286 M120 100C184 100 156 172 220 172H286"/>'
        shapes += "".join(
            f'<circle class="beat" cx="{x}" cy="{y}" r="{r}"/>'
            for x, y, r in [(59, 100, 34), (286, 28, 21), (286, 100, 21), (286, 172, 21)]
        )
    else:
        shapes = '<circle cx="180" cy="100" r="26"/>'
        shapes += "".join(
            f'<g transform="rotate({angle} 180 100)"><ellipse class="wire" cx="180" cy="100" rx="150" ry="48"/><circle class="beat" cx="{x}" cy="100" r="11"/></g>'
            for angle, x in ((-32, 330), (0, 30), (32, 330))
        )
    return f'<svg class="motif reveal motif-{kind}" viewBox="0 0 360 200" aria-hidden="true">{shapes}</svg>'


def backdrop():
    # Deterministic two-layer waves and a light field. All SVG data is local.
    waves = "".join(
        f'<path d="M-180 {80 + i * 6} C230 {690 - i * 16} 510 {-320 + i * 16} 1190 {480 + i * 4}"/>'
        f'<path class="lower" d="M-170 {720 + i * 6} C270 {210 + i * 10} 720 {1300 - i * 10} 1200 {605 - i * 8}"/>'
        for i in range(24)
    )
    return f'<svg class="ribbon" viewBox="0 0 1000 1000" preserveAspectRatio="none" aria-hidden="true">{waves}</svg>'


def animate(sid, scene, start):
    seconds = scene.duration_frames / 30
    commands = [
        f'tl.fromTo("#{sid} .ribbon",{{xPercent:-7,yPercent:-4}},{{xPercent:7,yPercent:4,duration:{seconds},ease:"sine.inOut",immediateRender:false}},{start});'
    ]
    if scene.illustration == "orbit":
        commands.append(
            f'tl.fromTo("#{sid} .motif",{{rotation:-12}},{{rotation:20,duration:{seconds},ease:"sine.inOut",immediateRender:false}},{start});'
        )
    if isinstance(scene.illustration, MarkerPlot):
        span = seconds * 0.46
        commands.append(
            f'tl.fromTo("#{sid} .beat",{{opacity:.76,scale:1}},{{opacity:1,scale:1.15,duration:{span},stagger:{{amount:{seconds * 0.5 - span}}},repeat:1,yoyo:true,ease:"sine.inOut",immediateRender:false}},{start});'
        )
        if scene.illustration.boundary != "none":
            commands.append(
                f'tl.fromTo("#{sid} .divider",{{strokeDashoffset:320}},{{strokeDashoffset:0,duration:{min(2, seconds)},ease:"power2.out",immediateRender:false}},{start});'
            )
    elif scene.illustration:
        waveform = scene.illustration == "waveform"
        cycles = max(1, round(seconds * (3 if waveform else 0.6)))
        period = seconds / cycles
        delta = min(period * 0.4, 0.6) if scene.illustration != "processor" else 0
        commands.append(
            f'tl.fromTo("#{sid} .beat",{{scaleY:{0.24 if waveform else 0.82},opacity:.58}},'
            f'{{scaleY:1,opacity:1,stagger:{{amount:{delta}}},duration:{period - delta},repeat:{cycles - 1},yoyo:true,ease:"sine.inOut",immediateRender:false}},{start});'
        )
    if scene.points:
        spacing = seconds * 0.58 / max(1, len(scene.points) - 1)
        for i in range(len(scene.points)):
            if scene.layout == "steps":
                commands.append(
                    f'tl.fromTo("#{sid} li:nth-child({i + 1}) .progress",{{scaleX:0}},'
                    f'{{scaleX:1,duration:{seconds * 0.25},immediateRender:false,ease:"power2.out"}},{start + seconds * 0.12 + i * spacing});'
                )
            commands.append(
                f'tl.fromTo("#{sid} li:nth-child({i + 1})",{{x:-24,opacity:0}},'
                f'{{x:0,opacity:1,duration:{min(0.4, seconds * 0.2)},immediateRender:false,ease:"power3.out"}},{start + seconds * 0.12 + i * spacing});'
            )
    return "".join(commands)


CSS = """
.film .scene footer,.film .accent-rule{display:none}
.film .layout-full_bleed.has-copy .scene-copy{bottom:110px}
.film .layout-full_bleed:not(.has-copy) .scene-media{object-position:center 34%}
.insert{background:radial-gradient(ellipse at 85% 12%,color-mix(in srgb,var(--accent) 38%,var(--bg)),transparent 53%),
 radial-gradient(ellipse at 12% 88%,color-mix(in srgb,#4177ff 48%,var(--bg)),transparent 58%),var(--bg)}
.insert::before{content:"";position:absolute;inset:0;opacity:.34;
 background:radial-gradient(circle,var(--ink) 1px,transparent 1.7px) 7px 22px/71px 123px,
 radial-gradient(circle,var(--accent-ink) 1.5px,transparent 2.5px) 13px 41px/113px 94px}
.ribbon{position:absolute;inset:-10%;width:120%;height:120%;fill:none;stroke:var(--accent);opacity:.47;stroke-width:1.2}
.ribbon .lower{stroke:color-mix(in srgb,#74ceff 65%,var(--accent))}
.insert .title{text-shadow:0 4px 24px var(--bg)}
.insert .progress{transform:scaleX(0);position:absolute;bottom:0;left:8%;width:84%;height:5px;border-radius:4px;
 transform-origin:left;background:linear-gradient(90deg,var(--accent),#77d9fb);box-shadow:0 -4px 18px var(--accent)}
.insert li:nth-child(even) .progress{background:linear-gradient(90deg,#ffbb82,var(--accent))}
.insert .scene-inner,.film .insert .scene-inner{inset:8% 9%;gap:52px;align-items:center;text-align:center}
.insert .scene-copy{flex-shrink:0;width:100%}
.insert .title{font-size:82px;letter-spacing:-.05em;line-height:1.13;margin:0;text-wrap:balance}
.insert .eyebrow{margin-bottom:20px;font-size:30px;letter-spacing:.08em;font-weight:700}
.insert .body{font-size:36px;margin:22px auto 0;max-width:32em}
.insert .points{gap:20px;max-width:960px;margin:44px auto 0}
.insert .points li{opacity:0;position:relative;align-items:center;text-align:left;border-radius:32px;padding:24px 32px;
 background:color-mix(in srgb,var(--ink) 8%,var(--bg));border:2px solid color-mix(in srgb,var(--ink) 21%,var(--bg));
 box-shadow:0 12px 30px #0002;font-size:38px;line-height:1.18;font-weight:600;letter-spacing:-.02em}
.insert .point-number{flex:none;padding:14px 16px;border-radius:16px;background:color-mix(in srgb,var(--accent) 15%,var(--bg));font-weight:700;font-size:24px}
.insert.layout-split .points{grid-template-columns:repeat(2,minmax(0,1fr));max-width:100%}
.insert.layout-split li{flex-direction:column;align-items:flex-start;justify-content:center}
.insert.layout-split li:nth-child(even){border-color:var(--accent-ink)}
.insert.layout-quote .title{background:color-mix(in srgb,var(--accent) 14%,var(--bg));border-radius:48px 48px 48px 0;padding:52px;font-weight:550;font-size:65px;font-style:normal}
.motif{display:block;width:100%;height:30%;flex:none;fill:var(--accent-ink);filter:drop-shadow(0 0 18px color-mix(in srgb,var(--accent) 42%,transparent));overflow:visible}
.markers .divider{fill:none;stroke:var(--ink);stroke-width:2;stroke-linecap:round;stroke-dasharray:320;stroke-dashoffset:320}
.motif .glass{fill:color-mix(in srgb,var(--accent) 23%,var(--bg));stroke:var(--accent-ink);stroke-width:2}
.motif .wire,.motif .answer{fill:none;stroke:var(--accent-ink);stroke-width:4;stroke-linecap:round}
.motif .answer{stroke:var(--bg)}
.motif .beat{transform-origin:center;transform-box:fill-box}
.film.wide .insert.with-motif .scene-inner,.wide .insert.with-motif .scene-inner{flex-direction:row;gap:6%;text-align:left}
.wide .insert.with-motif .motif{width:39%;height:100%}
.wide .insert.with-motif .scene-copy{width:55%}
.wide .insert .title{font-size:96px}
.wide .insert.reverse.with-motif .scene-inner{flex-direction:row-reverse}
.insert.alternate{background:radial-gradient(ellipse at 86% 30%,#148c8d66,transparent 58%),var(--bg)}
.insert.alternate .ribbon{stroke:#51dfcc;opacity:.29}
.insert.alternate .title{color:var(--ink)}
.insert.alternate .motif{--accent-ink:#69ece0;--accent:#51dfcc}
.insert.alternate .body{font-size:42px}
.insert.alternate .eyebrow{color:#ffcb90}
.tall .insert .scene-inner,.film.tall .insert .scene-inner{gap:76px;inset:11% 8%}
.tall .insert .title{font-size:90px}
.tall .insert .points li{padding:36px 32px;font-size:42px}
"""
