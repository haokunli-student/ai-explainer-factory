#!/usr/bin/env python3
"""Token-saving AI explainer short-video factory (HyperFrames + edge-tts).

Features:
- 6 pluggable high-contrast color themes:
  "cyber_cyan" | "violet_pulse" | "amber_forge" | "emerald_matrix" | "crimson_pulse" | "cobalt_aurora"
- 4 deterministic background motion FX:
  "grid_drift" | "radial_breathe" | "scanline_sweep" | "starfield_parallax"
- Pluggable scene animation presets (anti-homogeneity, zero extra HTML tokens):
  s01.variant: "radar" | "waveform_burst" | "orbit_nodes" | "hex_pulse_grid"
  s02.variant: "dense_grid" | "pipeline_jam" | "funnel_choke"
  s03.variant: "router_pods" | "dual_stream_fusion" | "layered_shield"
  s04.variant: "bar_cards" | "split_metrics" | "radial_gauges"
  caption_style: "spring_pop" | "kinetic_slide" | "neon_flip" | "zoom_punch" | "type_reveal"
- Integrated smart anti-homogeneity selector (scripts/motion_selector.py):
  Set any slot to "auto" (or omit it, or pass --auto-select) to pick by topic keywords + usage history.
- Enlarged centered 9:16 canvas (960px wide, stage y=525..1255, 50px captions at y=1330 => 75px hard gap)
- 3:4 cover export (1080x1440) synced with active color theme

Usage:
  python scripts/video_factory.py episodes/<slug>.json [--auto-select] [--no-history] [--reuse-audio] [--check] [--cover] [--render]
"""

from __future__ import annotations

import argparse
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

FACTORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
SHARED_FONT = FACTORY_ROOT / "assets" / "fonts" / "NotoSansSC-VF.ttf"
SHARED_GSAP = FACTORY_ROOT / "assets" / "js" / "gsap.min.js"
GSAP_PLUGINS = [
    "ScrambleTextPlugin.min.js",
    "DrawSVGPlugin.min.js",
    "CustomEase.min.js",
    "EasePack.min.js",
]
HF_CLI = os.environ.get("HF_CLI") or r"C:\Users\Haokun LI\.gemini\config\skills\hyperframes\scripts\plugin-cli.mjs"


def _hf_cmd(*args: str) -> list[str]:
    if pathlib.Path(HF_CLI).is_file():
        return ["node", HF_CLI, *args]
    if shutil.which("hyperframes"):
        return ["hyperframes", *args]
    return ["npx", "--yes", "hyperframes", *args]


def _edge_tts_cmd(*args: str) -> list[str]:
    if shutil.which("edge-tts"):
        return ["edge-tts", *args]
    if shutil.which("uvx"):
        return ["uvx", "--from", "edge-tts", "edge-tts", *args]
    return [sys.executable, "-m", "edge_tts", *args]

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import motion_selector  # noqa: E402
import bgm_collector  # noqa: E402
import kinetic_engine  # noqa: E402

FONT_FACE = """@font-face {
      font-family: 'NotoSansSC';
      src: url('assets/fonts/NotoSansSC-VF.ttf') format('truetype');
      font-weight: 100 900;
      font-display: block;
    }"""

THEMES: dict[str, dict[str, str]] = {
    "cyber_cyan": {
        "bg": "#070B14", "bg_radial": "#0C1A30", "bg_dark": "#04070D", "card_bg": "rgba(11, 19, 36, 0.86)",
        "primary": "#00F0FF", "secondary": "#A3FF12", "danger": "#FF5A36", "danger_soft": "#FFD1C4",
        "primary_rgb": "0, 240, 255", "secondary_rgb": "163, 255, 18", "danger_rgb": "255, 90, 54",
    },
    "violet_pulse": {
        "bg": "#090616", "bg_radial": "#1E1142", "bg_dark": "#05030C", "card_bg": "rgba(18, 12, 40, 0.88)",
        "primary": "#A855F7", "secondary": "#38BDF8", "danger": "#FB7185", "danger_soft": "#FFE4E6",
        "primary_rgb": "168, 85, 247", "secondary_rgb": "56, 189, 248", "danger_rgb": "251, 113, 133",
    },
    "amber_forge": {
        "bg": "#0C0906", "bg_radial": "#291A08", "bg_dark": "#060402", "card_bg": "rgba(24, 17, 10, 0.88)",
        "primary": "#F59E0B", "secondary": "#2DD4BF", "danger": "#EF4444", "danger_soft": "#FEE2E2",
        "primary_rgb": "245, 158, 11", "secondary_rgb": "45, 212, 191", "danger_rgb": "239, 68, 68",
    },
    "emerald_matrix": {
        "bg": "#050E0B", "bg_radial": "#0A2A20", "bg_dark": "#030705", "card_bg": "rgba(8, 24, 19, 0.88)",
        "primary": "#10B981", "secondary": "#FACC15", "danger": "#F97316", "danger_soft": "#FFEDD5",
        "primary_rgb": "16, 185, 129", "secondary_rgb": "250, 204, 21", "danger_rgb": "249, 115, 22",
    },
    "crimson_pulse": {
        "bg": "#10060A", "bg_radial": "#33101D", "bg_dark": "#070205", "card_bg": "rgba(30, 11, 19, 0.88)",
        "primary": "#F43F5E", "secondary": "#38BDF8", "danger": "#FB923C", "danger_soft": "#FFEDD5",
        "primary_rgb": "244, 63, 94", "secondary_rgb": "56, 189, 248", "danger_rgb": "251, 146, 60",
    },
    "cobalt_aurora": {
        "bg": "#050A18", "bg_radial": "#0F224D", "bg_dark": "#02050D", "card_bg": "rgba(10, 20, 44, 0.88)",
        "primary": "#3B82F6", "secondary": "#34D399", "danger": "#F472B6", "danger_soft": "#FCE7F3",
        "primary_rgb": "59, 130, 246", "secondary_rgb": "52, 211, 153", "danger_rgb": "244, 114, 182",
    },
    # taste-skill curated editorial & restrained high-contrast palettes
    "editorial_obsidian": {
        "bg": "#0D0C0B", "bg_radial": "#211D18", "bg_dark": "#060504", "card_bg": "rgba(24, 22, 19, 0.90)",
        "primary": "#E5C07B", "secondary": "#98C379", "danger": "#E06C53", "danger_soft": "#FDE8E2",
        "primary_rgb": "229, 192, 123", "secondary_rgb": "152, 195, 121", "danger_rgb": "224, 108, 83",
    },
    "linear_graphite": {
        "bg": "#090A0C", "bg_radial": "#181C24", "bg_dark": "#040507", "card_bg": "rgba(18, 20, 26, 0.92)",
        "primary": "#E2E8F0", "secondary": "#2DD4BF", "danger": "#F59E0B", "danger_soft": "#FEF3C7",
        "primary_rgb": "226, 232, 240", "secondary_rgb": "45, 212, 191", "danger_rgb": "245, 158, 11",
    },
    "nordic_slate": {
        "bg": "#081018", "bg_radial": "#13263A", "bg_dark": "#04080D", "card_bg": "rgba(14, 24, 36, 0.90)",
        "primary": "#60A5FA", "secondary": "#FBBF24", "danger": "#F87171", "danger_soft": "#FEE2E2",
        "primary_rgb": "96, 165, 250", "secondary_rgb": "251, 191, 36", "danger_rgb": "248, 113, 113",
    },
}


def bg_fx_markup_and_js(bg_motion: str, th: dict[str, str], sid: str, dur: float, fx_preset: str = "kinetic_slam") -> tuple[str, str, str]:
    pr, sr, dr = th["primary_rgb"], th["secondary_rgb"], th["danger_rgb"]
    p, s, d = th["primary"], th["secondary"], th["danger"]
    css = f"""
    .bg-scanline {{
      position: absolute; left: 0; right: 0; top: 0; height: 220px; pointer-events: none;
      background: linear-gradient(180deg, rgba({pr},0) 0%, rgba({pr},0.16) 50%, rgba({sr},0) 100%);
      opacity: 0; z-index: 1;
    }}
    .bg-orb {{
      position: absolute; left: 190px; top: 540px; width: 700px; height: 700px; border-radius: 50%;
      background: radial-gradient(circle, rgba({pr},0.22) 0%, rgba({sr},0.06) 45%, transparent 72%);
      pointer-events: none; z-index: 1; opacity: 0.45;
    }}
    .bg-stars {{ position: absolute; inset: 0; pointer-events: none; z-index: 1; overflow: hidden; }}
    .bg-star {{ position: absolute; border-radius: 50%; }}
    .bg-aurora {{ position: absolute; width: 920px; height: 920px; border-radius: 50%; pointer-events: none; z-index: 1; filter: blur(42px); }}
    .bg-hex-svg {{ position: absolute; inset: 0; width: 1080px; height: 1920px; pointer-events: none; z-index: 1; opacity: 0.32; }}
    .fx-shockwave {{ position: absolute; left: 240px; top: 610px; width: 600px; height: 600px; border-radius: 50%; border: 6px solid {p}; box-shadow: 0 0 42px rgba({pr},0.65), inset 0 0 28px rgba({sr},0.35); pointer-events: none; z-index: 18; opacity: 0; }}
    .fx-flash {{ position: absolute; inset: 0; background: radial-gradient(circle at 50% 47%, rgba({pr},0.24) 0%, rgba({sr},0.08) 38%, transparent 70%); pointer-events: none; z-index: 17; opacity: 0; }}
    .fx-glitch-bar {{ position: absolute; left: 0; right: 0; height: 16px; pointer-events: none; z-index: 18; opacity: 0; }}
    .fx-beam {{ position: absolute; top: -300px; left: -300px; width: 280px; height: 2600px; transform: rotate(-22deg); background: linear-gradient(90deg, transparent 0%, rgba({pr},0.28) 50%, rgba({sr},0.16) 72%, transparent 100%); pointer-events: none; z-index: 18; opacity: 0; }}
    .fx-iris {{ position: absolute; left: 190px; top: 560px; width: 700px; height: 700px; border-radius: 50%; border: 3px dashed rgba({pr},0.72); pointer-events: none; z-index: 18; opacity: 0; }}
    .fx-laser-svg {{ position: absolute; inset: 0; width: 1080px; height: 1920px; pointer-events: none; z-index: 19; }}
    .fx-scramble-tag {{ position: absolute; right: 64px; top: 88px; font-family: 'NotoSansSC', monospace; font-size: 22px; font-weight: 800; letter-spacing: 0.14em; color: {p}; text-shadow: 0 0 18px rgba({pr}, 0.55); pointer-events: none; z-index: 22; opacity: 0.85; }}
    .fx-surge-bar {{ position: absolute; left: 60px; right: 60px; top: 514px; height: 4px; border-radius: 99px; background: linear-gradient(90deg, transparent, {p}, {s}, transparent); box-shadow: 0 0 22px rgba({pr}, 0.7); pointer-events: none; z-index: 19; opacity: 0; }}"""
    if bg_motion == "scanline_sweep":
        # Two distinct scan divs so GSAP never triggers repeated_fromto_without_baseline lint warning
        html_part = (
            f'<div id="{sid}-scan1" class="bg-scanline" data-layout-allow-overflow></div>'
            f'<div id="{sid}-scan2" class="bg-scanline" data-layout-allow-overflow></div>'
        )
        js_part = (
            f'tl.fromTo("#{sid}-scan1", {{ y: -220, opacity: 0.0 }}, {{ y: 1920, opacity: 0.82, duration: {min(dur, 4.6):.3f}, ease: "none" }}, 0.15);\n'
            f'      tl.fromTo("#{sid}-scan2", {{ y: -220, opacity: 0.0 }}, {{ y: 1920, opacity: 0.70, duration: {max(1.2, min(dur - 4.8, 4.8)):.3f}, ease: "none" }}, {min(4.8, max(0.5, dur * 0.52)):.3f});'
        )
    elif bg_motion == "radial_breathe":
        html_part = f'<div id="{sid}-orb" class="bg-orb" data-layout-allow-overflow></div>'
        js_part = (
            f'tl.fromTo("#{sid}-orb", {{ scale: 0.88, opacity: 0.32 }}, {{ scale: 1.18, opacity: 0.72, duration: {dur * 0.5:.3f}, ease: "sine.inOut" }}, 0);\n'
            f'      tl.to("#{sid}-orb", {{ scale: 0.90, opacity: 0.36, duration: {dur * 0.5:.3f}, ease: "sine.inOut" }}, {dur * 0.5:.3f});'
        )
    elif bg_motion == "starfield_parallax":
        # Deterministic starfield dots (zero Math.random!)
        stars = []
        pts = [
            (92, 1650, 7, th["primary"]), (210, 1420, 5, th["secondary"]), (340, 1780, 6, th["primary"]),
            (485, 1520, 8, th["secondary"]), (610, 1690, 5, th["primary"]), (770, 1460, 7, th["secondary"]),
            (910, 1740, 6, th["primary"]), (995, 1560, 5, th["secondary"]), (140, 1180, 5, th["secondary"]),
            (940, 1120, 6, th["primary"]), (260, 860, 4, th["primary"]), (860, 790, 5, th["secondary"]),
        ]
        for idx, (x, y, sz, col) in enumerate(pts):
            stars.append(f'<div id="{sid}-st-{idx}" class="bg-star" style="left:{x}px; top:{y}px; width:{sz}px; height:{sz}px; background:{col}; box-shadow:0 0 {sz * 2}px {col}; opacity:0.35;"></div>')
        html_part = f'<div class="bg-stars" data-layout-allow-overflow>{"".join(stars)}</div>'
        js_part = f'document.querySelectorAll("#{sid}-st-0,#{sid}-st-1,#{sid}-st-2,#{sid}-st-3,#{sid}-st-4,#{sid}-st-5,#{sid}-st-6,#{sid}-st-7,#{sid}-st-8,#{sid}-st-9,#{sid}-st-10,#{sid}-st-11").forEach((el, i) => {{ tl.fromTo(el, {{ y: 0, opacity: 0.20 }}, {{ y: -420 - (i % 4) * 110, opacity: 0.72, duration: {dur:.3f}, ease: "none" }}, 0); }});'
    elif bg_motion == "aurora_waves":
        html_part = (
            f'<div id="{sid}-aur1" class="bg-aurora" style="left:-240px; top:-160px; background:radial-gradient(circle, rgba({pr},0.34) 0%, transparent 68%);" data-layout-allow-overflow></div>'
            f'<div id="{sid}-aur2" class="bg-aurora" style="right:-260px; bottom:-120px; background:radial-gradient(circle, rgba({sr},0.28) 0%, transparent 68%);" data-layout-allow-overflow></div>'
        )
        js_part = (
            f'tl.fromTo("#{sid}-aur1", {{ x: -40, y: 0, scale: 0.92, opacity: 0.45 }}, {{ x: 180, y: 120, scale: 1.18, opacity: 0.78, duration: {dur:.3f}, ease: "sine.inOut" }}, 0);\n'
            f'      tl.fromTo("#{sid}-aur2", {{ x: 40, y: 0, scale: 1.12, opacity: 0.40 }}, {{ x: -190, y: -130, scale: 0.92, opacity: 0.72, duration: {dur:.3f}, ease: "sine.inOut" }}, 0);'
        )
    elif bg_motion == "cyber_hex_drift":
        hex_nodes = []
        for idx, (cx, cy) in enumerate([(180, 420), (900, 460), (140, 1080), (940, 1040), (260, 1580), (820, 1620)]):
            col = p if idx % 2 == 0 else s
            hex_nodes.append(
                f'<polygon id="{sid}-hx-{idx}" points="{cx},{cy-54} {cx+47},{cy-27} {cx+47},{cy+27} {cx},{cy+54} {cx-47},{cy+27} {cx-47},{cy-27}" fill="none" stroke="{col}" stroke-width="2" opacity="0.35" />'
            )
        html_part = f'<svg class="bg-hex-svg" viewBox="0 0 1080 1920" data-layout-allow-overflow>{"".join(hex_nodes)}</svg>'
        js_part = (
            f'[{",".join(f"{i}" for i in range(6))}].forEach((i) => {{ '
            f'tl.fromTo("#{sid}-hx-" + i, {{ y: 20, opacity: 0.16 }}, {{ y: -90 - (i % 3) * 35, opacity: 0.56, duration: {dur:.3f}, ease: "none" }}, 0); }});'
        )
    else:
        html_part = ""
        js_part = f'tl.fromTo(".bg-grid-anim", {{ backgroundPosition: "0px 0px, 0px 0px, 0px 0px" }}, {{ backgroundPosition: "0px 0px, 0px 72px, 72px 72px", duration: {dur:.3f}, ease: "none" }}, 0);'

    # Deterministic scene-entry impact FX (anti-homogeneity, zero Math.random)
    fx_extra_html = ""
    fx_extra_js = ""
    if fx_preset == "rgb_glitch_cut":
        fx_extra_html = (
            f'<div id="{sid}-gl1" class="fx-glitch-bar" style="top:540px; background:rgba({pr},0.55);" data-layout-allow-overflow></div>'
            f'<div id="{sid}-gl2" class="fx-glitch-bar" style="top:860px; background:rgba({dr},0.48);" data-layout-allow-overflow></div>'
            f'<div id="{sid}-gl3" class="fx-glitch-bar" style="top:1180px; background:rgba({sr},0.45);" data-layout-allow-overflow></div>'
        )
        fx_extra_js = (
            f'tl.fromTo("#{sid}-gl1", {{ x: -48, opacity: 0.78 }}, {{ x: 48, opacity: 0, duration: 0.24, ease: "power3.out" }}, 0.02);\n'
            f'      tl.fromTo("#{sid}-gl2", {{ x: 52, opacity: 0.72 }}, {{ x: -44, opacity: 0, duration: 0.22, ease: "power3.out" }}, 0.06);\n'
            f'      tl.fromTo("#{sid}-gl3", {{ x: -34, opacity: 0.65 }}, {{ x: 38, opacity: 0, duration: 0.20, ease: "power3.out" }}, 0.10);'
        )
    elif fx_preset == "light_sweep_wipe":
        fx_extra_html = f'<div id="{sid}-beam" class="fx-beam" data-layout-allow-overflow></div>'
        fx_extra_js = f'tl.fromTo("#{sid}-beam", {{ x: -200, opacity: 0.85 }}, {{ x: 1650, opacity: 0.0, duration: 0.78, ease: "power3.out" }}, 0.02);'
    elif fx_preset == "iris_zoom_pulse":
        fx_extra_html = (
            f'<div id="{sid}-ir1" class="fx-iris" data-layout-allow-overflow></div>'
            f'<div id="{sid}-ir2" class="fx-iris" style="border-color:rgba({sr},0.65); border-style:solid;" data-layout-allow-overflow></div>'
        )
        fx_extra_js = (
            f'tl.fromTo("#{sid}-ir1", {{ scale: 0.55, opacity: 0.82, rotation: 0 }}, {{ scale: 1.48, opacity: 0, rotation: 40, duration: 0.64, ease: "expo.out" }}, 0.02);\n'
            f'      tl.fromTo("#{sid}-ir2", {{ scale: 0.42, opacity: 0.72 }}, {{ scale: 1.24, opacity: 0, duration: 0.58, ease: "expo.out" }}, 0.08);'
        )
    elif fx_preset == "laser_draw_frame":
        fx_extra_html = (
            f'<svg class="fx-laser-svg" viewBox="0 0 1080 1920" data-layout-allow-overflow>'
            f'<path id="{sid}-lp1" d="M 60 520 L 60 1260 L 1020 1260" fill="none" stroke="{p}" stroke-width="4" stroke-linecap="round" opacity="0.82" />'
            f'<path id="{sid}-lp2" d="M 1020 1260 L 1020 520 L 60 520" fill="none" stroke="{s}" stroke-width="4" stroke-linecap="round" opacity="0.82" />'
            f'</svg>'
        )
        fx_extra_js = (
            f'if (window.DrawSVGPlugin) {{ '
            f'tl.fromTo("#{sid}-lp1", {{ drawSVG: "0% 0%", opacity: 0.95 }}, {{ drawSVG: "0% 100%", opacity: 0.55, duration: 0.78, ease: "whip" }}, 0.04); '
            f'tl.fromTo("#{sid}-lp2", {{ drawSVG: "0% 0%", opacity: 0.95 }}, {{ drawSVG: "0% 100%", opacity: 0.55, duration: 0.78, ease: "whip" }}, 0.12); '
            f'}}'
        )
    elif fx_preset == "cyber_scramble_surge":
        fx_extra_html = (
            f'<div id="{sid}-scr" class="fx-scramble-tag" data-layout-allow-overflow>0101 // INIT</div>'
            f'<div id="{sid}-srg" class="fx-surge-bar" data-layout-allow-overflow></div>'
        )
        fx_extra_js = (
            f'if (window.ScrambleTextPlugin) {{ '
            f'tl.to("#{sid}-scr", {{ duration: 0.78, scrambleText: {{ text: "SYS // LIVE SYNC", chars: "01X#", speed: 0.6 }} }}, 0.04); '
            f'}}\n'
            f'      tl.fromTo("#{sid}-srg", {{ opacity: 0, scaleX: 0.2 }}, {{ opacity: 0.92, scaleX: 1.0, duration: 0.45, ease: "rough({{ strength: 1.4, points: 14, taper: out }})" }}, 0.06);\n'
            f'      tl.to("#{sid}-srg", {{ opacity: 0.18, duration: 0.65, ease: "power2.out" }}, 0.58);'
        )
    else:  # kinetic_slam
        fx_extra_html = (
            f'<div id="{sid}-sw" class="fx-shockwave" data-layout-allow-overflow></div>'
            f'<div id="{sid}-fl" class="fx-flash" data-layout-allow-overflow></div>'
        )
        fx_extra_js = (
            f'tl.fromTo("#{sid}-sw", {{ scale: 0.35, opacity: 0.86 }}, {{ scale: 2.35, opacity: 0, duration: 0.58, ease: "expo.out" }}, 0.02);\n'
            f'      tl.fromTo("#{sid}-fl", {{ opacity: 0.85 }}, {{ opacity: 0, duration: 0.28, ease: "power2.out" }}, 0.02);'
        )

    return css, html_part + fx_extra_html, js_part + "\n      " + fx_extra_js


def probe_duration(path: pathlib.Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            text=True,
        ).strip()
    )


def parse_vtt_bounds(vtt_path: pathlib.Path, fallback_dur: float) -> tuple[float, float]:
    if not vtt_path.exists():
        return 0.08, max(0.3, fallback_dur - 0.05)
    txt = vtt_path.read_text(encoding="utf-8", errors="ignore")
    hits = re.findall(r"(\d{2}):(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[.,](\d{3})", txt)
    if not hits:
        return 0.08, max(0.3, fallback_dur - 0.05)
    to_sec = lambda h, m, s, ms: int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0
    return max(0.0, min(to_sec(*h[:4]) for h in hits)), min(fallback_dur, max(to_sec(*h[4:]) for h in hits))


def highlight_html(text: str, highlights: list[str], color_map: dict[str, str]) -> str:
    esc = html.escape(text)
    for kw in sorted(highlights, key=len, reverse=True):
        ke = html.escape(kw)
        if not ke:
            continue
        esc = re.sub(re.escape(ke), f'<span class="{color_map.get(kw, "kw-primary")}">{ke}</span>', esc)
    return esc


def stage_audio(ep: dict, build_dir: pathlib.Path, reuse_audio: bool = False) -> dict:
    audio_dir = build_dir / "assets" / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    tl_path = audio_dir / "timeline_data.json"
    final_mp3 = audio_dir / "narration.mp3"
    if reuse_audio and tl_path.exists() and final_mp3.exists():
        print(f"[AUDIO] Reusing cached narration & timeline: {tl_path}")
        return json.loads(tl_path.read_text(encoding="utf-8"))

    voice, rate = ep.get("voice", "zh-CN-YunxiNeural"), ep.get("rate", "+8%")
    gap_sec, tail_pad = 0.25, 0.55
    scene_defs = [
        ("s01_hook", ep["s01"]), ("s02_pain", ep["s02"]), ("s03_mech", ep["s03"]),
        ("s04_compare", ep["s04"]), ("s05_takeaway", ep["s05"]),
    ]
    seg_wavs, scenes_meta, captions = [], [], []
    cursor, cap_idx = 0.0, 0

    for i, (sid, sc) in enumerate(scene_defs):
        seg_mp3, seg_vtt, seg_wav = audio_dir / f"{sid}.mp3", audio_dir / f"{sid}.vtt", audio_dir / f"{sid}.wav"
        print(f"[TTS] {sid} ...")
        subprocess.run(
            _edge_tts_cmd("--voice", voice, f"--rate={rate}", "--text", sc["narration"], "--write-media", str(seg_mp3), "--write-subtitles", str(seg_vtt)),
            check=True,
        )
        raw_dur = probe_duration(seg_mp3)
        sp_s, sp_e = parse_vtt_bounds(seg_vtt, raw_dur)
        pad = tail_pad if i == len(scene_defs) - 1 else gap_sec
        subprocess.run(["ffmpeg", "-y", "-i", str(seg_mp3), "-ar", "48000", "-ac", "1", "-af", f"apad=pad_dur={pad:.3f}", str(seg_wav)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        slot_dur = probe_duration(seg_wav)
        seg_wavs.append(seg_wav)

        phrases = sc["captions"]
        weights = [max(len(re.sub(r"\s+", "", p[0])), 2) for p in phrases]
        total_w = float(sum(weights))
        u_start = cursor + max(0.08 if i == 0 else 0.05, sp_s)
        u_end = cursor + min(raw_dur, sp_e)
        span = max(u_end - u_start, 0.8)
        t = u_start
        for j, item in enumerate(phrases):
            ptext = item[0]
            hls = item[1] if len(item) > 1 else []
            tone = item[2] if len(item) > 2 else "cyan"
            cls_name = {"lime": "kw-secondary", "secondary": "kw-secondary", "orange": "kw-danger", "danger": "kw-danger"}.get(tone, "kw-primary")
            cmap = {kw: cls_name for kw in hls}
            dur = span * (weights[j] / total_w)
            c_s, c_e = round(t, 3), round(min(t + dur, cursor + slot_dur - 0.06), 3)
            if c_e - c_s < 0.45:
                c_e = round(c_s + 0.45, 3)
            captions.append({"id": f"cap-{cap_idx}", "text": ptext, "highlights": hls, "color_map": cmap, "start": c_s, "end": c_e, "duration": round(c_e - c_s, 3)})
            cap_idx += 1
            t += dur
        scenes_meta.append({"id": sid, "start": round(cursor, 3), "duration": round(slot_dur, 3)})
        cursor += slot_dur
        print(f"  {sid}: start={scenes_meta[-1]['start']:.3f}s slot={slot_dur:.3f}s")

    concat_txt = audio_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{w.name}'" for w in seg_wavs) + "\n", encoding="utf-8")
    raw_wav = audio_dir / "narration_raw.wav"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(raw_wav)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["ffmpeg", "-y", "-i", str(raw_wav), "-af", "loudnorm=I=-15:TP=-1.0:LRA=9", "-ar", "48000", "-c:a", "libmp3lame", "-b:a", "192k", str(final_mp3)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    total_dur = round(probe_duration(final_mp3), 3)
    diff = round(total_dur - cursor, 3)
    if abs(diff) < 0.25:
        scenes_meta[-1]["duration"] = round(scenes_meta[-1]["duration"] + diff, 3)
    for k in range(len(captions) - 1):
        if captions[k]["end"] > captions[k + 1]["start"]:
            captions[k]["end"] = round(max(captions[k]["start"] + 0.2, captions[k + 1]["start"] - 0.02), 3)
            captions[k]["duration"] = round(captions[k]["end"] - captions[k]["start"], 3)
    if captions and captions[-1]["end"] > total_dur - 0.15:
        captions[-1]["end"] = round(total_dur - 0.15, 3)
        captions[-1]["duration"] = round(captions[-1]["end"] - captions[-1]["start"], 3)
    data = {"total_duration": total_dur, "scenes": scenes_meta, "captions": captions}
    tl_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def _hex_points(cx: float, cy: float, r: float) -> str:
    import math
    return " ".join(f"{cx + r * math.cos(math.radians(60 * k - 30)):.1f},{cy + r * math.sin(math.radians(60 * k - 30)):.1f}" for k in range(6))


# ==================== S01 HOOK ====================
def build_s01(sc: dict, dur: float, th: dict[str, str], bg_motion: str, fx_preset: str = "kinetic_slam") -> str:
    variant = sc.get("variant", "radar")
    tags = sc["tags"]
    t = lambda r: round(r * dur, 3)
    p, s, d, pr, sr, dr = th["primary"], th["secondary"], th["danger"], th["primary_rgb"], th["secondary_rgb"], th["danger_rgb"]
    fx_css, fx_html, fx_js = bg_fx_markup_and_js(bg_motion, th, "s01", dur, fx_preset)

    if variant == "hex_pulse_grid":
        # 19-hex honeycomb centered at (540, 355)
        hexes = []
        r_cell = 66
        import math
        dx = r_cell * math.sqrt(3)
        dy = r_cell * 1.5
        coords = [(0, 0)]
        for row, count in [(-2, 3), (-1, 4), (0, 5), (1, 4), (2, 3)]:
            if row == 0:
                xs = [-2, -1, 1, 2]
            else:
                xs = [-(count - 1) / 2 + i for i in range(count)]
            for col in xs:
                coords.append((col * dx, row * dy))
        for i, (ox, oy) in enumerate(coords):
            cx, cy = 540 + ox, 355 + oy
            col = p if i % 3 == 0 else (s if i % 3 == 1 else "rgba(148,163,184,0.6)")
            stroke_w = "3.5" if i == 0 else "2.2"
            hexes.append(f'<polygon class="hx-cell" points="{_hex_points(cx, cy, r_cell - 5)}" fill="rgba({pr},0.06)" stroke="{col}" stroke-width="{stroke_w}" opacity="0.25" style="transform-box: fill-box; transform-origin: center center;" />')
        visual_svg = f"""
      <g id="s01-hex-grp">{"".join(hexes)}</g>
      <circle id="s01-pulse-1" cx="540" cy="355" r="88" fill="none" stroke="{p}" stroke-width="3.5" opacity="0" />
      <circle id="s01-pulse-2" cx="540" cy="355" r="88" fill="none" stroke="{s}" stroke-width="3.5" opacity="0" />
      <g id="s01-reticle" opacity="0"><polygon points="{_hex_points(540, 355, 118)}" fill="none" stroke="{s}" stroke-width="4" stroke-dasharray="18 10" /></g>"""
        anim_js = f"""
      document.querySelectorAll(".hx-cell").forEach((cell, i) => {{
        const delay = 0.08 + (i % 7) * 0.07;
        tl.fromTo(cell, {{ opacity: 0.18, scale: 0.86 }}, {{ opacity: 0.92, scale: 1.0, duration: 0.48, ease: "expo.out" }}, delay);
        if (i % 2 === 0) {{
          tl.to(cell, {{ fill: "rgba({pr},0.22)", opacity: 1.0, duration: 0.45, ease: "power2.inOut" }}, {t(0.28)} + (i % 5) * 0.09);
        }} else {{
          tl.to(cell, {{ fill: "rgba({sr},0.16)", opacity: 0.85, duration: 0.45, ease: "power2.inOut" }}, {t(0.36)} + (i % 5) * 0.09);
        }}
      }});
      tl.fromTo("#s01-pulse-1", {{ scale: 0.95, opacity: 0.82, svgOrigin: "540 355" }}, {{ scale: 3.3, opacity: 0, svgOrigin: "540 355", duration: 1.8, ease: "power2.out" }}, {t(0.12)});
      tl.fromTo("#s01-pulse-2", {{ scale: 0.95, opacity: 0.78, svgOrigin: "540 355" }}, {{ scale: 3.3, opacity: 0, svgOrigin: "540 355", duration: 1.8, ease: "power2.out" }}, {t(0.50)});"""
    elif variant == "waveform_burst":
        heights = [54, 96, 146, 82, 186, 122, 224, 158, 256, 134, 198, 274, 274, 198, 134, 256, 158, 224, 122, 186, 82, 146, 96, 54]
        bars = "".join(
            f'<rect class="wf-bar" x="{540 - 12 * 26 + idx * 26 + 6}" y="{355 - h // 2}" width="14" height="{h}" rx="7" fill="{p if idx % 2 == 0 else s}" opacity="0.90" style="transform-box: fill-box; transform-origin: center center;" />'
            for idx, h in enumerate(heights)
        )
        visual_svg = f"""
      <circle cx="540" cy="355" r="320" fill="none" stroke="rgba({pr},0.16)" stroke-width="2" stroke-dasharray="10 12" />
      <g id="s01-ring-a"><circle cx="540" cy="355" r="270" fill="none" stroke="rgba({pr},0.34)" stroke-width="3" stroke-dasharray="48 18" /><circle cx="810" cy="355" r="10" fill="{p}" /></g>
      <g id="s01-ring-b"><circle cx="540" cy="355" r="222" fill="none" stroke="rgba({sr},0.30)" stroke-width="2.5" stroke-dasharray="30 22" /><circle cx="318" cy="355" r="9" fill="{s}" /></g>
      <g id="s01-bars">{bars}</g>
      <circle id="s01-pulse-1" cx="540" cy="355" r="102" fill="none" stroke="{p}" stroke-width="3" opacity="0" />
      <circle id="s01-pulse-2" cx="540" cy="355" r="102" fill="none" stroke="{s}" stroke-width="3" opacity="0" />
      <circle cx="540" cy="355" r="84" fill="rgba(7,11,20,0.88)" stroke="{p}" stroke-width="3" />
      <g id="s01-reticle" opacity="0"><circle cx="540" cy="355" r="118" fill="none" stroke="{s}" stroke-width="4" stroke-dasharray="22 12" /></g>"""
        anim_js = f"""
      tl.fromTo("#s01-ring-a", {{ rotation: 0, svgOrigin: "540 355" }}, {{ rotation: 115, svgOrigin: "540 355", duration: {t(0.98)}, ease: "none" }}, 0);
      tl.fromTo("#s01-ring-b", {{ rotation: 0, svgOrigin: "540 355" }}, {{ rotation: -145, svgOrigin: "540 355", duration: {t(0.98)}, ease: "none" }}, 0);
      document.querySelectorAll(".wf-bar").forEach((b, i) => {{
        const ph = (i % 5) * 0.08;
        tl.fromTo(b, {{ scaleY: 0.25, opacity: 0.45 }}, {{ scaleY: 1.0, opacity: 0.95, duration: 0.55, ease: "expo.out" }}, ph);
        tl.to(b, {{ scaleY: 0.45 + (i % 4) * 0.14, duration: 0.50, ease: "power2.inOut" }}, 0.9 + ph);
        tl.to(b, {{ scaleY: 0.94 - (i % 3) * 0.12, duration: 0.55, ease: "power2.inOut" }}, 1.9 + ph);
      }});
      tl.fromTo("#s01-pulse-1", {{ scale: 0.95, opacity: 0.78, svgOrigin: "540 355" }}, {{ scale: 3.1, opacity: 0, svgOrigin: "540 355", duration: 1.8, ease: "power2.out" }}, {t(0.05)});
      tl.fromTo("#s01-pulse-2", {{ scale: 0.95, opacity: 0.72, svgOrigin: "540 355" }}, {{ scale: 3.1, opacity: 0, svgOrigin: "540 355", duration: 1.8, ease: "power2.out" }}, {t(0.45)});"""
    elif variant == "orbit_nodes":
        visual_svg = f"""
      <g id="s01-orb-1"><circle cx="540" cy="355" r="308" fill="none" stroke="rgba({pr},0.28)" stroke-width="2.5" stroke-dasharray="16 14" /><circle cx="848" cy="355" r="16" fill="{p}" /><circle cx="232" cy="355" r="11" fill="{s}" /><circle cx="540" cy="47" r="9" fill="{d}" /></g>
      <g id="s01-orb-2"><circle cx="540" cy="355" r="222" fill="none" stroke="rgba({sr},0.34)" stroke-width="3" stroke-dasharray="10 14" /><circle cx="540" cy="133" r="14" fill="{s}" /><circle cx="540" cy="577" r="12" fill="{p}" /></g>
      <g id="s01-orb-3"><circle cx="540" cy="355" r="148" fill="none" stroke="rgba({pr},0.42)" stroke-width="2" stroke-dasharray="4 10" /><circle cx="688" cy="355" r="9" fill="#FFFFFF" /></g>
      <circle cx="540" cy="355" r="102" fill="rgba({pr},0.14)" stroke="{p}" stroke-width="3.5" />
      <circle id="s01-pulse-1" cx="540" cy="355" r="102" fill="none" stroke="{s}" stroke-width="3" opacity="0" />
      <circle id="s01-pulse-2" cx="540" cy="355" r="102" fill="none" stroke="{p}" stroke-width="3" opacity="0" />
      <g id="s01-reticle" opacity="0"><circle cx="540" cy="355" r="136" fill="none" stroke="{s}" stroke-width="4" stroke-dasharray="22 12" /></g>"""
        anim_js = f"""
      tl.fromTo("#s01-orb-1", {{ rotation: 0, svgOrigin: "540 355" }}, {{ rotation: 165, svgOrigin: "540 355", duration: {t(0.98)}, ease: "none" }}, 0);
      tl.fromTo("#s01-orb-2", {{ rotation: 0, svgOrigin: "540 355" }}, {{ rotation: -230, svgOrigin: "540 355", duration: {t(0.98)}, ease: "none" }}, 0);
      tl.fromTo("#s01-orb-3", {{ rotation: 0, svgOrigin: "540 355" }}, {{ rotation: 310, svgOrigin: "540 355", duration: {t(0.98)}, ease: "none" }}, 0);
      tl.fromTo("#s01-pulse-1", {{ scale: 0.95, opacity: 0.78, svgOrigin: "540 355" }}, {{ scale: 3.1, opacity: 0, svgOrigin: "540 355", duration: 1.9, ease: "power2.out" }}, {t(0.14)});
      tl.fromTo("#s01-pulse-2", {{ scale: 0.95, opacity: 0.72, svgOrigin: "540 355" }}, {{ scale: 3.1, opacity: 0, svgOrigin: "540 355", duration: 1.9, ease: "power2.out" }}, {t(0.52)});"""
    else:
        visual_svg = f"""
      <defs><linearGradient id="sweepGrad" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="{p}" stop-opacity="0" /><stop offset="100%" stop-color="{p}" stop-opacity="0.34" /></linearGradient></defs>
      <circle cx="540" cy="355" r="315" fill="none" stroke="rgba({pr},0.18)" stroke-width="2" stroke-dasharray="6 8" />
      <circle cx="540" cy="355" r="232" fill="none" stroke="rgba({pr},0.26)" stroke-width="2" />
      <circle cx="540" cy="355" r="152" fill="none" stroke="rgba({pr},0.34)" stroke-width="2" />
      <g id="s01-sweep"><path d="M540 355 L540 40 A315 315 0 0 1 785 170 Z" fill="url(#sweepGrad)" /><line x1="540" y1="355" x2="785" y2="170" stroke="{p}" stroke-width="3.5" stroke-linecap="round" /></g>
      <circle id="s01-pulse-1" cx="540" cy="355" r="78" fill="none" stroke="{p}" stroke-width="3" opacity="0" />
      <circle id="s01-pulse-2" cx="540" cy="355" r="78" fill="none" stroke="{s}" stroke-width="3" opacity="0" />
      <circle cx="540" cy="355" r="14" fill="{p}" />
      <g id="s01-reticle" opacity="0"><circle cx="540" cy="355" r="72" fill="none" stroke="{s}" stroke-width="4" stroke-dasharray="18 10" /></g>"""
        anim_js = f"""
      tl.fromTo("#s01-sweep", {{ rotation: -20, svgOrigin: "540 355" }}, {{ rotation: 860, svgOrigin: "540 355", duration: {t(0.98)}, ease: "none" }}, 0);
      tl.fromTo("#s01-pulse-1", {{ scale: 0.95, opacity: 0.75, svgOrigin: "540 355" }}, {{ scale: 3.9, opacity: 0, svgOrigin: "540 355", duration: 1.8, ease: "power2.out" }}, {t(0.05)});
      tl.fromTo("#s01-pulse-2", {{ scale: 0.95, opacity: 0.68, svgOrigin: "540 355" }}, {{ scale: 3.9, opacity: 0, svgOrigin: "540 355", duration: 1.8, ease: "power2.out" }}, {t(0.45)});"""

    return f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; overflow: hidden; font-family: 'NotoSansSC', sans-serif; color: #F8FAFC; }}
    .bg-grid-anim {{
      position: absolute; inset: 0;
      background-image:
        radial-gradient(circle at 50% 47%, rgba({pr}, 0.18) 0%, rgba(7, 11, 20, 0) 58%),
        linear-gradient(rgba({pr}, 0.055) 1px, transparent 1px),
        linear-gradient(90deg, rgba({pr}, 0.055) 1px, transparent 1px);
      background-size: 100% 100%, 72px 72px, 72px 72px;
    }}
    {fx_css}
    .badge-wrap {{ position: absolute; left: 0; right: 0; top: 280px; display: flex; justify-content: center; z-index: 10; }}
    .badge {{ display: inline-flex; align-items: center; gap: 12px; padding: 12px 26px; border-radius: 999px; background: rgba({pr}, 0.14); border: 1.5px solid rgba({pr}, 0.55); color: {p}; font-size: 28px; font-weight: 800; letter-spacing: 0.08em; }}
    .badge-dot {{ width: 12px; height: 12px; border-radius: 50%; background: {s}; box-shadow: 0 0 14px {s}; }}
    .hook-wrap {{ position: absolute; left: 60px; width: 960px; top: 362px; text-align: center; z-index: 10; }}
    .hook-line-1 {{ font-size: 74px; font-weight: 900; line-height: 1.12; letter-spacing: -0.02em; color: #F8FAFC; }}
    .hook-line-2 {{ font-size: 68px; font-weight: 900; line-height: 1.18; letter-spacing: -0.02em; color: {p}; text-shadow: 0 0 30px rgba({pr}, 0.40); }}
    .hook-accent {{ color: {s}; text-shadow: 0 0 28px rgba({sr}, 0.38); }}
    .center-svg {{ position: absolute; left: 0; top: 535px; width: 1080px; height: 710px; pointer-events: none; z-index: 4; }}
    .blip-tag {{ position: absolute; padding: 12px 22px; border-radius: 16px; background: {th["card_bg"]}; border: 1.5px solid rgba({pr}, 0.38); color: #F1F5F9; font-size: 30px; font-weight: 800; white-space: nowrap; opacity: 0; z-index: 8; }}
    .winner-wrap {{ position: absolute; left: 0; right: 0; top: 856px; display: flex; justify-content: center; z-index: 12; pointer-events: none; }}
    .winner-pill {{ background: {th["bg"]}; border: 2.5px solid {s}; color: #F8FAFC; box-shadow: 0 0 36px rgba({sr}, 0.42); font-size: 38px; font-weight: 900; padding: 16px 34px; border-radius: 20px; opacity: 0; white-space: nowrap; }}
    .winner-score {{ color: {s}; font-weight: 900; margin-right: 12px; }}
    .expand-ring {{ position: absolute; left: 460px; top: 810px; width: 160px; height: 160px; border-radius: 50%; border: 4px solid {p}; background: radial-gradient(circle, rgba({dr}, 0.22), {th["bg"]} 70%); opacity: 0; z-index: 30; pointer-events: none; }}
  </style>
  <div id="root" data-composition-id="s01_hook" data-width="1080" data-height="1920">
    <div class="bg-grid-anim" data-layout-allow-overflow></div>
    {fx_html}
    <div id="s01-badge" class="badge-wrap" data-layout-ignore><div class="badge"><span class="badge-dot"></span><span>{html.escape(sc["badge"])}</span></div></div>
    <div id="s01-hook" class="hook-wrap"><div class="hook-line-1">{html.escape(sc["title_line1"])}</div><div class="hook-line-2">{html.escape(sc["title_line2_prefix"])}<span class="hook-accent">{html.escape(sc["title_line2_accent"])}</span></div></div>
    <svg id="s01-svg" class="center-svg" viewBox="0 0 1080 710" data-layout-allow-overflow>{visual_svg}</svg>
    <div id="tag-1" class="blip-tag" style="left: 64px; top: 580px;">{html.escape(tags[0])}</div>
    <div id="tag-2" class="blip-tag" style="right: 64px; top: 580px;">{html.escape(tags[1])}</div>
    <div id="tag-3" class="blip-tag" style="left: 64px; top: 1168px;">{html.escape(tags[2])}</div>
    <div id="tag-4" class="blip-tag" style="right: 64px; top: 1168px;">{html.escape(tags[3])}</div>
    <div class="winner-wrap"><div id="tag-win" class="winner-pill"><span class="winner-score">{html.escape(sc["winner_badge"])}</span><span>{html.escape(sc["winner_label"])}</span></div></div>
    <div id="s01-expand" class="expand-ring" data-layout-allow-overflow></div>
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      {fx_js}
      tl.fromTo("#s01-badge", {{ opacity: 0.92 }}, {{ opacity: 1, duration: 0.35, ease: "power2.out" }}, 0);
      tl.fromTo("#s01-hook", {{ opacity: 1, scale: 0.98 }}, {{ opacity: 1, scale: 1.0, duration: 0.45, ease: "expo.out" }}, 0);
      {anim_js}
      [["#tag-1", {t(0.10)}], ["#tag-2", {t(0.19)}], ["#tag-3", {t(0.28)}], ["#tag-4", {t(0.36)}]].forEach(([sel, at]) => {{
        tl.fromTo(sel, {{ opacity: 0, y: 14, scale: 0.93 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.38, ease: "expo.out" }}, at);
      }});
      if (document.querySelector("#s01-reticle")) tl.fromTo("#s01-reticle", {{ opacity: 0, scale: 1.9, rotation: -45, svgOrigin: "540 355" }}, {{ opacity: 1, scale: 1.0, rotation: 0, svgOrigin: "540 355", duration: 0.56, ease: "expo.out" }}, {t(0.45)});
      tl.fromTo("#tag-win", {{ opacity: 0, scale: 0.88, y: 16 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.42, ease: "back.out(1.4)" }}, {t(0.50)});
      tl.to(["#tag-1", "#tag-2", "#tag-3", "#tag-4"], {{ opacity: 0.30, duration: 0.42, ease: "power2.out" }}, {t(0.52)});
      tl.fromTo("#s01-expand", {{ opacity: 0, scale: 0.6 }}, {{ opacity: 1, scale: 16, duration: 0.58, ease: "power3.in" }}, {t(0.91)});
      tl.to(["#s01-hook", "#s01-badge", "#tag-win", "#tag-1", "#tag-2", "#tag-3", "#tag-4", "#s01-svg"], {{ opacity: 0, duration: 0.28, ease: "power2.in" }}, {t(0.91)});
      window.__timelines["s01_hook"] = tl;
    }})();
  </script>
</template>
"""


# ==================== S02 PAIN ====================
def build_s02(sc: dict, dur: float, th: dict[str, str], bg_motion: str, fx_preset: str = "kinetic_slam") -> str:
    variant = sc.get("variant", "dense_grid")
    t = lambda r: round(r * dur, 3)
    p, s, d, ds, pr, dr = th["primary"], th["secondary"], th["danger"], th["danger_soft"], th["primary_rgb"], th["danger_rgb"]
    fx_css, fx_html, fx_js = bg_fx_markup_and_js(bg_motion, th, "s02", dur, fx_preset)

    if variant == "funnel_choke":
        f_top = sc.get("funnel_top", "全精度 30B 权重 (60GB)")
        f_neck = sc.get("funnel_neck", "消费级显存上限")
        drops = sc.get("lost_tags", ["直接爆显存", "加载卡死"])
        body_html = f"""
      <div class="meter-text">{html.escape(sc["meter_label"])} <span id="s02-pct" class="meter-pct">0%</span></div>
      <div id="s02-warn" class="overload-badge">{html.escape(sc["warn_badge"])}</div>
      <svg viewBox="0 0 960 540" style="position:absolute; left:0; top:86px; width:960px; height:540px; z-index:2;">
        <!-- Trapezoid funnel shell -->
        <polygon points="150,70 810,70 570,290 570,418 390,418 390,290" fill="rgba({dr},0.09)" stroke="{d}" stroke-width="3.5" />
        <text x="480" y="54" text-anchor="middle" fill="#F8FAFC" font-size="30" font-weight="900" font-family="NotoSansSC">{html.escape(f_top)}</text>
        <text x="480" y="458" text-anchor="middle" fill="{ds}" font-size="30" font-weight="900" font-family="NotoSansSC">{html.escape(f_neck)}</text>
        <!-- Falling heavy weight blocks crowding the bottleneck -->
        <rect id="fb-1" x="250" y="96" width="120" height="46" rx="12" fill="rgba({pr},0.28)" stroke="{p}" stroke-width="2" />
        <rect id="fb-2" x="420" y="96" width="120" height="46" rx="12" fill="rgba({dr},0.34)" stroke="{d}" stroke-width="2" />
        <rect id="fb-3" x="590" y="96" width="120" height="46" rx="12" fill="rgba({pr},0.28)" stroke="{p}" stroke-width="2" />
        <rect id="fb-4" x="340" y="160" width="120" height="46" rx="12" fill="rgba({dr},0.38)" stroke="{d}" stroke-width="2" />
        <rect id="fb-5" x="500" y="160" width="120" height="46" rx="12" fill="rgba({dr},0.38)" stroke="{d}" stroke-width="2" />
        <!-- Choke jam ring at neck -->
        <rect id="fb-jam" x="394" y="290" width="172" height="22" rx="11" fill="{d}" opacity="0" />
        <rect x="64" y="498" width="832" height="16" rx="8" fill="#1E293B" />
        <rect id="s02-heatbar" x="64" y="498" width="832" height="16" rx="8" fill="{d}" style="transform-box: fill-box; transform-origin: left center; transform: scaleX(0);" />
      </svg>
      <div id="lost-1" class="lost-chip" style="left: 72px; top: 386px;">✕ {html.escape(drops[0])}</div>
      <div id="lost-2" class="lost-chip" style="right: 72px; top: 386px;">✕ {html.escape(drops[1])}</div>
      <div class="bottom-note"><span>{html.escape(sc["bottom_left"])}</span><span style="color:{d};">{html.escape(sc["bottom_right"])}</span></div>"""
        anim_js = f"""
      tl.fromTo(["#fb-1","#fb-2","#fb-3"], {{ opacity: 0, y: -32 }}, {{ opacity: 1, y: 84, duration: 0.62, stagger: 0.08, ease: "power2.in" }}, {t(0.18)});
      tl.fromTo(["#fb-4","#fb-5"], {{ opacity: 0, y: -36 }}, {{ opacity: 1, y: 74, duration: 0.58, stagger: 0.09, ease: "power2.in" }}, {t(0.32)});
      tl.fromTo("#fb-jam", {{ opacity: 0, scaleX: 0.4, svgOrigin: "480 301" }}, {{ opacity: 1, scaleX: 1.0, svgOrigin: "480 301", duration: 0.35, ease: "back.out(1.6)" }}, {t(0.46)});
      tl.fromTo("#lost-1", {{ opacity: 0, x: -24, scale: 0.90 }}, {{ opacity: 1, x: 0, scale: 1.0, duration: 0.42, ease: "back.out(1.4)" }}, {t(0.54)});
      tl.fromTo("#lost-2", {{ opacity: 0, x: 24, scale: 0.90 }}, {{ opacity: 1, x: 0, scale: 1.0, duration: 0.42, ease: "back.out(1.4)" }}, {t(0.60)});
      tl.fromTo("#s02-heatbar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 1.65, ease: "power2.out" }}, {t(0.42)});
      const pctEl = document.getElementById("s02-pct");
      const counter = {{ v: 0 }};
      tl.fromTo(counter, {{ v: 0 }}, {{ v: 100, duration: 1.65, ease: "power2.out", onUpdate: () => {{ pctEl.textContent = Math.round(counter.v) + "%"; }} }}, {t(0.42)});
      tl.fromTo("#s02-warn", {{ opacity: 0, scale: 0.9, y: -8 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.34, ease: "back.out(1.5)" }}, {t(0.72)});
      tl.to(["#s02-title", "#s02-label", "#s02-query", "#s02-matrix"], {{ opacity: 0, filter: "blur(8px)", scale: 0.97, duration: 0.34, ease: "power2.in" }}, {t(0.93)});"""
    elif variant == "pipeline_jam":
        steps = sc.get("pipeline_steps", ["指令接收", "执行操作", "事后过滤", "结果输出"])
        drops = sc.get("lost_tags", ["风险已发生", "越权难拦截"])
        xs = [36, 272, 508, 744]
        node_html = "".join(f'<div id="pn-{i}" class="pipe-node" style="left:{xs[i]}px; top:226px;">{html.escape(lbl)}</div>' for i, lbl in enumerate(steps))
        body_html = f"""
      <div class="meter-text">{html.escape(sc["meter_label"])} <span id="s02-pct" class="meter-pct">0%</span></div>
      <div id="s02-warn" class="overload-badge">{html.escape(sc["warn_badge"])}</div>
      <svg viewBox="0 0 960 560" style="position:absolute; left:0; top:82px; width:960px; height:560px; z-index:1;">
        <line x1="216" y1="196" x2="272" y2="196" stroke="rgba(148,163,184,0.50)" stroke-width="5" />
        <line x1="452" y1="196" x2="508" y2="196" stroke="{d}" stroke-width="6" />
        <line x1="688" y1="196" x2="744" y2="196" stroke="rgba(148,163,184,0.50)" stroke-width="5" />
        <polygon points="270,196 254,185 254,207" fill="#94A3B8" />
        <polygon points="506,196 490,185 490,207" fill="{d}" />
        <polygon points="742,196 726,185 726,207" fill="#94A3B8" />
        <circle id="pkt-1" cx="238" cy="196" r="11" fill="{p}" opacity="0" />
        <circle id="pkt-2" cx="474" cy="196" r="13" fill="{d}" opacity="0" />
        <circle id="pkt-3" cx="710" cy="196" r="11" fill="#64748B" opacity="0" />
        <rect x="64" y="514" width="832" height="16" rx="8" fill="#1E293B" />
        <rect id="s02-heatbar" x="64" y="514" width="832" height="16" rx="8" fill="{d}" style="transform-box: fill-box; transform-origin: left center; transform: scaleX(0);" />
      </svg>
      {node_html}
      <div id="lost-1" class="lost-chip" style="left: 206px; top: 382px;">✕ {html.escape(drops[0])}</div>
      <div id="lost-2" class="lost-chip" style="left: 526px; top: 382px;">✕ {html.escape(drops[1])}</div>
      <div class="bottom-note"><span>{html.escape(sc["bottom_left"])}</span><span style="color:{d};">{html.escape(sc["bottom_right"])}</span></div>"""
        anim_js = f"""
      tl.fromTo(["#pn-0","#pn-1","#pn-2","#pn-3"], {{ opacity: 0, y: 18, scale: 0.92 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.42, stagger: 0.08, ease: "expo.out" }}, {t(0.16)});
      tl.fromTo("#pkt-1", {{ opacity: 0, scale: 0.7, svgOrigin: "238 196" }}, {{ opacity: 1, scale: 1.15, svgOrigin: "238 196", duration: 0.35, ease: "back.out(1.4)" }}, {t(0.28)});
      tl.fromTo("#pkt-2", {{ opacity: 0, scale: 0.7, svgOrigin: "474 196" }}, {{ opacity: 1, scale: 1.35, svgOrigin: "474 196", duration: 0.42, ease: "back.out(1.5)" }}, {t(0.38)});
      tl.fromTo("#pkt-3", {{ opacity: 0, scale: 0.7, svgOrigin: "710 196" }}, {{ opacity: 0.65, scale: 1.0, svgOrigin: "710 196", duration: 0.35, ease: "power2.out" }}, {t(0.50)});
      tl.to(["#pn-1","#pn-2"], {{ borderColor: "{d}", backgroundColor: "rgba({dr},0.22)", color: "{ds}", scale: 1.05, duration: 0.34, ease: "back.out(1.4)" }}, {t(0.48)});
      tl.fromTo("#lost-1", {{ opacity: 0, y: -42, scale: 0.92 }}, {{ opacity: 1, y: 18, scale: 1.0, duration: 0.58, ease: "bounce.out" }}, {t(0.54)});
      tl.fromTo("#lost-2", {{ opacity: 0, y: -42, scale: 0.92 }}, {{ opacity: 1, y: 18, scale: 1.0, duration: 0.58, ease: "bounce.out" }}, {t(0.62)});
      tl.fromTo("#s02-heatbar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 1.65, ease: "power2.out" }}, {t(0.44)});
      const pctEl = document.getElementById("s02-pct");
      const counter = {{ v: 0 }};
      tl.fromTo(counter, {{ v: 0 }}, {{ v: 100, duration: 1.65, ease: "power2.out", onUpdate: () => {{ pctEl.textContent = Math.round(counter.v) + "%"; }} }}, {t(0.44)});
      tl.fromTo("#s02-warn", {{ opacity: 0, scale: 0.9, y: -8 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.34, ease: "back.out(1.5)" }}, {t(0.72)});
      tl.to(["#s02-title", "#s02-label", "#s02-query", "#s02-matrix"], {{ opacity: 0, filter: "blur(8px)", scale: 0.97, duration: 0.34, ease: "power2.in" }}, {t(0.93)});"""
    elif variant == "overload_meter":
        body_html = f"""
      <div class="meter-text">{html.escape(sc["meter_label"])} <span id="s02-pct" class="meter-pct">0%</span></div>
      <div id="s02-warn" class="overload-badge">{html.escape(sc["warn_badge"])}</div>
      <svg viewBox="0 0 960 560" style="position:absolute; left:0; top:84px; width:960px; height:560px; z-index:2;">
        <defs>
          <linearGradient id="om-grad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="{s}" />
            <stop offset="55%" stop-color="{p}" />
            <stop offset="100%" stop-color="{d}" />
          </linearGradient>
        </defs>
        <path d="M 220 380 A 260 260 0 0 1 740 380" fill="none" stroke="rgba(148,163,184,0.18)" stroke-width="34" stroke-linecap="round" />
        <path id="om-arc" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100" d="M 220 380 A 260 260 0 0 1 740 380" fill="none" stroke="url(#om-grad)" stroke-width="34" stroke-linecap="butt" />
        <text id="om-num" x="480" y="318" text-anchor="middle" fill="{d}" font-size="112" font-weight="900" font-family="NotoSansSC">0%</text>
        <text x="480" y="378" text-anchor="middle" fill="#CBD5E1" font-size="30" font-weight="800" font-family="NotoSansSC">{html.escape(sc.get("funnel_neck", sc["meter_label"]))}</text>
      </svg>
      <div class="bottom-note"><span>{html.escape(sc["bottom_left"])}</span><span style="color:{d};">{html.escape(sc["bottom_right"])}</span></div>"""
        anim_js = f"""
      tl.to("#om-arc", {{ strokeDashoffset: 6, autoRound: false, duration: 1.55, ease: "expo.out" }}, {t(0.24)});
      const omEl = document.getElementById("om-num");
      const pctEl = document.getElementById("s02-pct");
      const counter = {{ v: 0 }};
      tl.fromTo(counter, {{ v: 0 }}, {{ v: 94, duration: 1.55, ease: "expo.out", onUpdate: () => {{ const val = Math.round(counter.v) + "%"; omEl.textContent = val; pctEl.textContent = val; }} }}, {t(0.24)});
      tl.fromTo("#s02-warn", {{ opacity: 0, scale: 0.9, y: -8 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.34, ease: "back.out(1.5)" }}, {t(0.68)});
      tl.to(["#s02-title", "#s02-label", "#s02-query", "#s02-matrix"], {{ opacity: 0, filter: "blur(8px)", scale: 0.97, duration: 0.34, ease: "power2.in" }}, {t(0.93)});"""
    else:
        circles = "".join(f'<circle class="dn" cx="{180 + c * 120}" cy="{64 + r * 74}" r="25" fill="#1E293B" stroke="#475569" stroke-width="2" />' for r in range(6) for c in range(6))
        body_html = f"""
      <div class="meter-text">{html.escape(sc["meter_label"])} <span id="s02-pct" class="meter-pct">0%</span></div>
      <div id="s02-warn" class="overload-badge">{html.escape(sc["warn_badge"])}</div>
      <svg viewBox="0 0 960 520" style="position:absolute; left:0; top:92px; width:960px; height:520px;">
        <g id="s02-nodes">{circles}</g>
        <rect x="64" y="498" width="832" height="14" rx="7" fill="#1E293B" />
        <rect id="s02-heatbar" x="64" y="498" width="832" height="14" rx="7" fill="{d}" style="transform-box: fill-box; transform-origin: left center; transform: scaleX(0);" />
      </svg>
      <div class="bottom-note"><span>{html.escape(sc["bottom_left"])}</span><span style="color:{d};">{html.escape(sc["bottom_right"])}</span></div>"""
        anim_js = f"""
      const nodes = document.querySelectorAll("#s02-nodes .dn");
      const ws = {t(0.42)};
      nodes.forEach((node, idx) => {{
        const row = Math.floor(idx / 6), col = idx % 6, st = ws + row * 0.16 + Math.abs(col - 2.5) * 0.05;
        tl.fromTo(node, {{ fill: "#1E293B", stroke: "#475569", scale: 1.0 }}, {{ fill: "{d}", stroke: "{ds}", scale: 1.12, duration: 0.24, ease: "power3.out", transformOrigin: "50% 50%" }}, st);
        tl.to(node, {{ scale: 1.0, duration: 0.24, ease: "power2.out" }}, st + 0.24);
      }});
      tl.fromTo("#s02-heatbar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 1.8, ease: "power2.out" }}, ws);
      const pctEl = document.getElementById("s02-pct");
      const counter = {{ v: 0 }};
      tl.fromTo(counter, {{ v: 0 }}, {{ v: 100, duration: 1.8, ease: "power2.out", onUpdate: () => {{ pctEl.textContent = Math.round(counter.v) + "%"; }} }}, ws);
      tl.fromTo("#s02-warn", {{ opacity: 0, scale: 0.9, y: -8 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.34, ease: "back.out(1.5)" }}, {t(0.74)});
      tl.to(["#s02-title", "#s02-label", "#s02-query", "#s02-matrix"], {{ opacity: 0, filter: "blur(8px)", duration: 0.32, ease: "power2.in" }}, {t(0.94)});"""

    return f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; overflow: hidden; font-family: 'NotoSansSC', sans-serif; color: #F8FAFC; }}
    .bg-grid-anim {{
      position: absolute; inset: 0;
      background-image:
        radial-gradient(circle at 50% 48%, rgba({dr}, 0.22) 0%, rgba(7, 11, 20, 0) 58%),
        linear-gradient(rgba({dr}, 0.05) 1px, transparent 1px),
        linear-gradient(90deg, rgba({dr}, 0.05) 1px, transparent 1px);
      background-size: 100% 100%, 64px 64px, 64px 64px;
    }}
    {fx_css}
    .badge-wrap {{ position: absolute; left: 0; right: 0; top: 280px; display: flex; justify-content: center; }}
    .label-chip {{ padding: 10px 24px; border-radius: 999px; background: rgba({dr}, 0.16); border: 1.5px solid rgba({dr}, 0.58); color: {d}; font-size: 26px; font-weight: 800; letter-spacing: 0.08em; }}
    .title-block {{ position: absolute; left: 60px; width: 960px; top: 356px; text-align: center; }}
    .scene-title {{ font-size: 68px; font-weight: 900; line-height: 1.15; color: #F8FAFC; }}
    .accent-d {{ color: {d}; text-shadow: 0 0 26px rgba({dr}, 0.44); }}
    .query-wrap {{ position: absolute; left: 0; right: 0; top: 458px; display: flex; justify-content: center; z-index: 12; }}
    .query-chip {{ display: inline-flex; align-items: center; gap: 14px; padding: 14px 30px; border-radius: 18px; background: {th["card_bg"]}; border: 1.5px solid rgba({pr}, 0.52); color: #F8FAFC; font-size: 34px; font-weight: 700; box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45); }}
    .query-pill {{ padding: 5px 14px; border-radius: 9px; background: rgba({pr}, 0.20); color: {p}; font-size: 22px; font-weight: 800; }}
    .matrix-box {{ position: absolute; left: 60px; top: 555px; width: 960px; height: 700px; border-radius: 34px; background: {th["card_bg"]}; border: 1.5px solid rgba({dr}, 0.34); box-shadow: 0 26px 64px rgba(0,0,0,0.48), inset 0 0 60px rgba({dr}, 0.08); overflow: hidden; }}
    .pipe-node {{ position: absolute; width: 180px; height: 104px; border-radius: 20px; z-index: 6; background: {th["bg"]}; border: 2px solid rgba(148,163,184,0.48); display: flex; align-items: center; justify-content: center; font-size: 32px; font-weight: 800; color: #F8FAFC; text-align: center; }}
    .lost-chip {{ position: absolute; padding: 12px 26px; border-radius: 16px; background: rgba({dr},0.22); border: 1.5px solid {d}; color: {ds}; font-size: 30px; font-weight: 800; z-index: 8; opacity: 0; white-space: nowrap; }}
    .overload-badge {{ position: absolute; right: 36px; top: 26px; padding: 10px 24px; border-radius: 14px; background: rgba({dr}, 0.24); border: 1.5px solid {d}; color: {ds}; font-size: 30px; font-weight: 900; opacity: 0; }}
    .meter-text {{ position: absolute; left: 36px; top: 26px; font-size: 32px; font-weight: 800; color: #CBD5E1; }}
    .meter-pct {{ color: {d}; font-size: 44px; font-weight: 900; margin-left: 10px; }}
    .bottom-note {{ position: absolute; left: 36px; right: 36px; bottom: 26px; display: flex; justify-content: space-between; align-items: center; font-size: 30px; color: #CBD5E1; font-weight: 700; }}
  </style>
  <div id="root" data-composition-id="s02_pain" data-width="1080" data-height="1920">
    <div class="bg-grid-anim" data-layout-allow-overflow></div>
    {fx_html}
    <div id="s02-label" class="badge-wrap" data-layout-ignore><div class="label-chip">{html.escape(sc["badge"])}</div></div>
    <div id="s02-title" class="title-block"><div class="scene-title">{html.escape(sc["title_prefix"])}<span class="accent-d">{html.escape(sc["title_accent"])}</span></div></div>
    <div id="s02-query" class="query-wrap"><div class="query-chip"><span class="query-pill" data-layout-ignore>{html.escape(sc["input_tag"])}</span><span>{html.escape(sc["input_text"])}</span></div></div>
    <div id="s02-matrix" class="matrix-box">{body_html}</div>
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      {fx_js}
      tl.fromTo("#s02-label", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: "power4.out" }}, 0.05);
      tl.fromTo("#s02-title", {{ opacity: 0, y: 18, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.48, ease: "expo.out" }}, 0.12);
      tl.fromTo("#s02-matrix", {{ opacity: 0, scale: 0.95, y: 20 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.52, ease: "expo.out" }}, 0.18);
      tl.fromTo("#s02-query", {{ opacity: 0, y: -18, scale: 0.92 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.48, ease: "back.out(1.3)" }}, {t(0.16)});
      {anim_js}
      window.__timelines["s02_pain"] = tl;
    }})();
  </script>
</template>
"""


# ==================== S03 MECH ====================
def build_s03(sc: dict, dur: float, th: dict[str, str], bg_motion: str, fx_preset: str = "kinetic_slam") -> str:
    variant = sc.get("variant", "router_pods")
    t = lambda r: round(r * dur, 3)
    p, s, pr, sr = th["primary"], th["secondary"], th["primary_rgb"], th["secondary_rgb"]
    fx_css, fx_html, fx_js = bg_fx_markup_and_js(bg_motion, th, "s03", dur, fx_preset)

    if variant == "layered_shield":
        layers = sc.get("layers", ["INT4 权重量化", "KV 缓存压缩", "算子分层卸载"])
        out_label = sc.get("output_label", "16GB 显存流畅跑 30B")
        inner_html = f"""
      <svg viewBox="0 0 960 600" style="position:absolute; inset:0; width:960px; height:600px; z-index:2;">
        <g id="ls-outer"><circle cx="480" cy="272" r="228" fill="none" stroke="rgba({pr},0.34)" stroke-width="5" stroke-dasharray="44 18" /></g>
        <g id="ls-mid"><circle cx="480" cy="272" r="168" fill="none" stroke="rgba({sr},0.42)" stroke-width="5" stroke-dasharray="32 16" /></g>
        <g id="ls-inner"><circle cx="480" cy="272" r="110" fill="rgba({pr},0.12)" stroke="{p}" stroke-width="4" /></g>
        <text x="480" y="264" text-anchor="middle" fill="{p}" font-size="34" font-weight="900" font-family="NotoSansSC">{html.escape(sc["core_label"])}</text>
        <text x="480" y="298" text-anchor="middle" fill="{s}" font-size="20" font-weight="800" font-family="NotoSansSC" data-layout-ignore>{html.escape(sc["core_sub"])}</text>
        <path id="ls-beam" class="draw-line" pathLength="100" d="M480 388 L480 510" stroke="{s}" stroke-width="7" />
      </svg>
      <div id="ls-tag-1" class="stream-pill stream-p" style="left: 42px; top: 56px;">01 · {html.escape(layers[0])}</div>
      <div id="ls-tag-2" class="stream-pill stream-s" style="right: 42px; top: 56px;">02 · {html.escape(layers[1])}</div>
      <div id="ls-tag-3" class="stream-pill stream-p" style="left: 42px; top: 416px;">03 · {html.escape(layers[2])}</div>
      <div style="position:absolute; right:42px; top:412px; z-index:8;"><div id="ds-out" class="out-pill" style="padding:14px 28px; font-size:30px;">⚡ {html.escape(out_label)}</div></div>
      <div class="stat-bar">
        <span style="color:#CBD5E1;">{html.escape(sc["stat_label"])}</span>
        <span><span id="s03-pct" style="color:{s}; font-size:44px; font-weight:900;">{html.escape(sc["stat_from"])}</span> <span style="color:#94A3B8; font-size:26px;" data-layout-ignore>{html.escape(sc["stat_note"])}</span></span>
      </div>"""
        anim_js = f"""
      tl.fromTo("#ls-outer", {{ opacity: 0, scale: 0.88, rotation: -40, svgOrigin: "480 272" }}, {{ opacity: 1, scale: 1.0, rotation: 95, svgOrigin: "480 272", duration: {t(0.92)}, ease: "power2.out" }}, {t(0.08)});
      tl.fromTo("#ls-mid", {{ opacity: 0, scale: 0.88, rotation: 50, svgOrigin: "480 272" }}, {{ opacity: 1, scale: 1.0, rotation: -120, svgOrigin: "480 272", duration: {t(0.92)}, ease: "power2.out" }}, {t(0.14)});
      tl.fromTo("#ls-inner", {{ opacity: 0, scale: 0.86, svgOrigin: "480 272" }}, {{ opacity: 1, scale: 1.0, svgOrigin: "480 272", duration: 0.55, ease: "back.out(1.4)" }}, {t(0.18)});
      tl.fromTo("#ls-tag-1", {{ opacity: 0, x: -24 }}, {{ opacity: 1, x: 0, duration: 0.42, ease: "expo.out" }}, {t(0.24)});
      tl.fromTo("#ls-tag-2", {{ opacity: 0, x: 24 }}, {{ opacity: 1, x: 0, duration: 0.42, ease: "expo.out" }}, {t(0.36)});
      tl.fromTo("#ls-tag-3", {{ opacity: 0, x: -24 }}, {{ opacity: 1, x: 0, duration: 0.42, ease: "expo.out" }}, {t(0.48)});
      tl.to("#ls-beam", {{ strokeDashoffset: 0, autoRound: false, duration: 0.48, ease: "power3.out" }}, {t(0.56)});
      tl.fromTo("#ds-out", {{ opacity: 0, scale: 0.90, y: 12 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.46, ease: "back.out(1.45)" }}, {t(0.60)});
      const pctEl = document.getElementById("s03-pct");
      const counter = {{ v: {sc["stat_num_from"]} }};
      tl.fromTo(counter, {{ v: {sc["stat_num_from"]} }}, {{ v: {sc["stat_num_to"]}, duration: 1.4, ease: "expo.out", onUpdate: () => {{ pctEl.textContent = Math.round(counter.v) + "{sc["stat_unit"]}"; }} }}, {t(0.62)});
      tl.to(["#s03-title", "#s03-label", "#s03-stage"], {{ opacity: 0, filter: "blur(10px)", scale: 0.97, duration: 0.34, ease: "power2.in" }}, {t(0.94)});"""
    elif variant == "dual_stream_fusion":
        streams = sc.get("streams", ["视觉运动流", "原始声学流"])
        out_label = sc.get("output_label", "毫秒级同步响应")
        inner_html = f"""
      <div id="ds-left" class="stream-pill stream-p" style="left: 64px; top: 42px;">● {html.escape(streams[0])}</div>
      <div id="ds-right" class="stream-pill stream-s" style="right: 64px; top: 42px;">● {html.escape(streams[1])}</div>
      <svg viewBox="0 0 960 600" style="position:absolute; inset:0; width:960px; height:600px; z-index:3;">
        <path id="ds-path-l" class="draw-line" pathLength="100" d="M235 120 C235 204, 345 218, 404 246" stroke="{p}" stroke-width="7" />
        <path id="ds-path-r" class="draw-line" pathLength="100" d="M725 120 C725 204, 615 218, 556 246" stroke="{s}" stroke-width="7" />
        <path id="ds-path-out" class="draw-line" pathLength="100" d="M480 388 L480 468" stroke="{s}" stroke-width="8" />
        <circle id="ds-orb-l" cx="235" cy="120" r="13" fill="{p}" opacity="0" />
        <circle id="ds-orb-r" cx="725" cy="120" r="13" fill="{s}" opacity="0" />
        <g id="s03-router">
          <polygon points="480,210 626,260 626,348 480,398 334,348 334,260" fill="{th["bg"]}" stroke="{p}" stroke-width="4" />
          <text x="480" y="300" text-anchor="middle" fill="{p}" font-size="40" font-weight="900" font-family="NotoSansSC">{html.escape(sc["core_label"])}</text>
          <text x="480" y="340" text-anchor="middle" fill="{s}" font-size="22" font-weight="800" font-family="NotoSansSC" data-layout-ignore>{html.escape(sc["core_sub"])}</text>
        </g>
      </svg>
      <div style="position:absolute; left:0; right:0; top:468px; display:flex; justify-content:center; z-index:8;"><div id="ds-out" class="out-pill">⚡ {html.escape(out_label)}</div></div>
      <div class="stat-bar">
        <span style="color:#CBD5E1;">{html.escape(sc["stat_label"])}</span>
        <span><span id="s03-pct" style="color:{s}; font-size:44px; font-weight:900;">{html.escape(sc["stat_from"])}</span> <span style="color:#94A3B8; font-size:26px;" data-layout-ignore>{html.escape(sc["stat_note"])}</span></span>
      </div>"""
        anim_js = f"""
      tl.fromTo("#ds-left", {{ opacity: 0, x: -30, scale: 0.92 }}, {{ opacity: 1, x: 0, scale: 1, duration: 0.48, ease: "expo.out" }}, {t(0.10)});
      tl.fromTo("#ds-right", {{ opacity: 0, x: 30, scale: 0.92 }}, {{ opacity: 1, x: 0, scale: 1, duration: 0.48, ease: "expo.out" }}, {t(0.14)});
      tl.fromTo("#s03-router", {{ opacity: 0, scale: 0.88, svgOrigin: "480 304" }}, {{ opacity: 1, scale: 1.0, svgOrigin: "480 304", duration: 0.52, ease: "back.out(1.4)" }}, {t(0.18)});
      tl.to("#ds-path-l", {{ strokeDashoffset: 0, autoRound: false, duration: 0.62, ease: "power3.out" }}, {t(0.32)});
      tl.to("#ds-path-r", {{ strokeDashoffset: 0, autoRound: false, duration: 0.62, ease: "power3.out" }}, {t(0.36)});
      tl.fromTo("#ds-orb-l", {{ opacity: 0, x: 0, y: 0 }}, {{ opacity: 1, x: 169, y: 126, duration: 0.65, ease: "power2.inOut" }}, {t(0.42)});
      tl.fromTo("#ds-orb-r", {{ opacity: 0, x: 0, y: 0 }}, {{ opacity: 1, x: -169, y: 126, duration: 0.65, ease: "power2.inOut" }}, {t(0.42)});
      tl.to("#ds-path-out", {{ strokeDashoffset: 0, autoRound: false, duration: 0.48, ease: "power3.out" }}, {t(0.58)});
      tl.fromTo("#ds-out", {{ opacity: 0, scale: 0.90, y: 16 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.46, ease: "back.out(1.45)" }}, {t(0.63)});
      const pctEl = document.getElementById("s03-pct");
      const counter = {{ v: {sc["stat_num_from"]} }};
      tl.fromTo(counter, {{ v: {sc["stat_num_from"]} }}, {{ v: {sc["stat_num_to"]}, duration: 1.35, ease: "expo.out", onUpdate: () => {{ pctEl.textContent = Math.round(counter.v) + "{sc["stat_unit"]}"; }} }}, {t(0.66)});
      tl.to(["#s03-title", "#s03-label", "#s03-stage"], {{ opacity: 0, filter: "blur(10px)", scale: 0.97, duration: 0.34, ease: "power2.in" }}, {t(0.94)});"""
    elif variant == "step_cascade":
        steps = sc.get("layers") or sc.get("streams") or ["结构拆解", "核心压缩", "高速输出"]
        if len(steps) < 3:
            steps = (list(steps) + [sc.get("output_label", "高效输出")])[:3]
        cols = [p, s, p]
        rgbs = [pr, sr, pr]
        row_html = []
        for idx, st_txt in enumerate(steps[:3]):
            top_px = 42 + idx * 142
            row_html.append(
                f'<div id="sc-row-{idx}" style="position:absolute; left:92px; right:64px; top:{top_px}px; height:108px; border-radius:24px; '
                f'background:{th["card_bg"]}; border:1.5px solid rgba({rgbs[idx]},0.42); display:flex; align-items:center; gap:24px; padding:0 32px; '
                f'box-shadow:0 16px 38px rgba(0,0,0,0.48), inset 0 1px 0 rgba(255,255,255,0.12); opacity:0;">'
                f'<span style="font-size:44px; font-weight:900; color:{cols[idx]}; width:72px;">0{idx + 1}</span>'
                f'<span style="font-size:36px; font-weight:900; color:#F8FAFC;">{html.escape(st_txt)}</span>'
                f'<span style="margin-left:auto; font-size:28px; font-weight:800; color:{cols[idx]}; opacity:0.85;" data-layout-ignore>STEP</span>'
                f'</div>'
            )
        inner_html = f"""
      <svg viewBox="0 0 960 600" style="position:absolute; inset:0; width:960px; height:600px; z-index:2;">
        <line x1="56" y1="88" x2="56" y2="386" stroke="rgba(148,163,184,0.22)" stroke-width="5" stroke-linecap="round" />
        <line id="sc-spine" x1="56" y1="88" x2="56" y2="386" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100" stroke="{p}" stroke-width="6" stroke-linecap="butt" />
        <circle cx="56" cy="96" r="10" fill="{p}" />
        <circle cx="56" cy="238" r="10" fill="{s}" />
        <circle cx="56" cy="380" r="10" fill="{p}" />
      </svg>
      {"".join(row_html)}
      <div class="stat-bar">
        <span style="color:#CBD5E1;">{html.escape(sc["stat_label"])}</span>
        <span><span id="s03-pct" style="color:{s}; font-size:44px; font-weight:900;">{html.escape(sc["stat_from"])}</span> <span style="color:#94A3B8; font-size:26px;" data-layout-ignore>{html.escape(sc["stat_note"])}</span></span>
      </div>"""
        anim_js = f"""
      tl.to("#sc-spine", {{ strokeDashoffset: 0, autoRound: false, duration: 1.25, ease: "power3.out" }}, {t(0.14)});
      tl.fromTo("#sc-row-0", {{ opacity: 0, x: 32, scale: 0.96 }}, {{ opacity: 1, x: 0, scale: 1.0, duration: 0.46, ease: "expo.out" }}, {t(0.16)});
      tl.fromTo("#sc-row-1", {{ opacity: 0, x: 32, scale: 0.96 }}, {{ opacity: 1, x: 0, scale: 1.0, duration: 0.46, ease: "expo.out" }}, {t(0.34)});
      tl.fromTo("#sc-row-2", {{ opacity: 0, x: 32, scale: 0.96 }}, {{ opacity: 1, x: 0, scale: 1.0, duration: 0.46, ease: "expo.out" }}, {t(0.52)});
      const pctEl = document.getElementById("s03-pct");
      const counter = {{ v: {sc["stat_num_from"]} }};
      tl.fromTo(counter, {{ v: {sc["stat_num_from"]} }}, {{ v: {sc["stat_num_to"]}, duration: 1.35, ease: "expo.out", onUpdate: () => {{ pctEl.textContent = Math.round(counter.v) + "{sc["stat_unit"]}"; }} }}, {t(0.64)});
      tl.to(["#s03-title", "#s03-label", "#s03-stage"], {{ opacity: 0, filter: "blur(10px)", scale: 0.97, duration: 0.34, ease: "power2.in" }}, {t(0.94)});"""
    else:
        pods = sc["pods"]
        a1, a2 = sc["active_indices"][0], sc["active_indices"][1]
        xs, ys, cx = [48, 272, 496, 720], [364, 480], [144, 368, 592, 816]
        pod_html_parts = []
        for idx, name in enumerate(pods):
            sub_attr = f' id="ex-{idx}-sub"' if idx in (a1, a2) else ""
            sub_txt = "待命" if idx in (a1, a2) else "休眠"
            pod_html_parts.append(f'<div id="ex-{idx}" class="expert-card" style="left:{xs[idx % 4]}px; top:{ys[idx // 4]}px;" data-layout-ignore><div>{html.escape(name)}</div><div{sub_attr} class="expert-sub">{sub_txt}</div></div>')
        pod_html = "".join(pod_html_parts)
        bp = lambda i: f"M480 264 L480 318 L{cx[i % 4]} 318 L{cx[i % 4]} 364" if i < 4 else f"M480 264 L480 462 L{cx[i % 4]} 462 L{cx[i % 4]} 480"
        inner_html = f"""
      <div style="position:absolute; left:0; right:0; top:26px; display:flex; justify-content:center; z-index:10;"><div id="s03-query" class="query-tag">{html.escape(sc["input_text"])}</div></div>
      <svg viewBox="0 0 960 600" style="position:absolute; inset:0; width:960px; height:600px; z-index:2;">
        <path d="M480 264 L480 318 L144 318 L144 364" fill="none" stroke="rgba(148,163,184,0.24)" stroke-width="2.5" />
        <path d="M480 318 L368 318 L368 364" fill="none" stroke="rgba(148,163,184,0.24)" stroke-width="2.5" />
        <path d="M480 318 L592 318 L592 364" fill="none" stroke="rgba(148,163,184,0.24)" stroke-width="2.5" />
        <path d="M480 318 L816 318 L816 364" fill="none" stroke="rgba(148,163,184,0.24)" stroke-width="2.5" />
        <path d="M480 318 L480 462 L144 462 L144 480" fill="none" stroke="rgba(148,163,184,0.20)" stroke-width="2.5" />
        <path d="M480 462 L816 462 L816 480" fill="none" stroke="rgba(148,163,184,0.20)" stroke-width="2.5" />
        <path id="s03-in-line" class="draw-line" pathLength="100" d="M480 94 L480 120" stroke="{p}" stroke-width="5" />
        <path id="s03-beam-1" class="draw-line" pathLength="100" d="{bp(a1)}" stroke="{p}" stroke-width="6" />
        <path id="s03-beam-2" class="draw-line" pathLength="100" d="{bp(a2)}" stroke="{s}" stroke-width="6" />
        <g id="s03-router">
          <polygon points="480,118 610,156 610,230 480,268 350,230 350,156" fill="{th["bg"]}" stroke="{p}" stroke-width="3.5" />
          <text x="480" y="190" text-anchor="middle" fill="{p}" font-size="36" font-weight="900" font-family="NotoSansSC">{html.escape(sc["core_label"])}</text>
          <text x="480" y="224" text-anchor="middle" fill="{s}" font-size="20" font-weight="800" font-family="NotoSansSC" data-layout-ignore>{html.escape(sc["core_sub"])}</text>
        </g>
      </svg>
      {pod_html}
      <div class="stat-bar">
        <span style="color:#CBD5E1;">{html.escape(sc["stat_label"])}</span>
        <span><span id="s03-pct" style="color:{s}; font-size:44px; font-weight:900;">{html.escape(sc["stat_from"])}</span> <span style="color:#94A3B8; font-size:26px;" data-layout-ignore>{html.escape(sc["stat_note"])}</span></span>
      </div>"""
        anim_js = f"""
      tl.fromTo("#s03-query", {{ opacity: 0, y: -16 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: "back.out(1.3)" }}, {t(0.06)});
      tl.fromTo("#s03-router", {{ opacity: 0, scale: 0.88, svgOrigin: "480 193" }}, {{ opacity: 1, scale: 1.0, svgOrigin: "480 193", duration: 0.50, ease: "back.out(1.4)" }}, {t(0.11)});
      const pods = ["#ex-0","#ex-1","#ex-2","#ex-3","#ex-4","#ex-5","#ex-6","#ex-7"];
      tl.fromTo(pods, {{ opacity: 0, scale: 0.92, y: 12 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.36, stagger: 0.05, ease: "expo.out" }}, {t(0.16)});
      tl.to("#s03-in-line", {{ strokeDashoffset: 0, autoRound: false, duration: 0.48, ease: "power2.out" }}, {t(0.28)});
      tl.to("#s03-beam-1", {{ strokeDashoffset: 0, autoRound: false, duration: 0.56, ease: "power3.out" }}, {t(0.45)});
      tl.to("#s03-beam-2", {{ strokeDashoffset: 0, autoRound: false, duration: 0.56, ease: "power3.out" }}, {t(0.50)});
      tl.to("#ex-{a1}", {{ scale: 1.06, borderColor: "{p}", backgroundColor: "rgba({pr}, 0.20)", color: "#F8FAFC", duration: 0.34, ease: "back.out(1.5)" }}, {t(0.52)});
      tl.set("#ex-{a1}-sub", {{ textContent: "● 已激活", color: "{p}" }}, {t(0.52)});
      tl.to("#ex-{a2}", {{ scale: 1.06, borderColor: "{s}", backgroundColor: "rgba({sr}, 0.20)", color: "#F8FAFC", duration: 0.34, ease: "back.out(1.5)" }}, {t(0.56)});
      tl.set("#ex-{a2}-sub", {{ textContent: "● 已激活", color: "{s}" }}, {t(0.56)});
      tl.to(pods.filter((el) => el !== "#ex-{a1}" && el !== "#ex-{a2}"), {{ opacity: 0.24, scale: 0.95, duration: 0.52, ease: "power2.out" }}, {t(0.68)});
      const pctEl = document.getElementById("s03-pct");
      const counter = {{ v: {sc["stat_num_from"]} }};
      tl.fromTo(counter, {{ v: {sc["stat_num_from"]} }}, {{ v: {sc["stat_num_to"]}, duration: 1.35, ease: "expo.out", onUpdate: () => {{ pctEl.textContent = Math.round(counter.v) + "{sc["stat_unit"]}"; }} }}, {t(0.70)});
      tl.to(["#s03-title", "#s03-label", "#s03-stage"], {{ opacity: 0, filter: "blur(10px)", scale: 0.97, duration: 0.32, ease: "power2.in" }}, {t(0.94)});"""

    return f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; overflow: hidden; font-family: 'NotoSansSC', sans-serif; color: #F8FAFC; }}
    .bg-grid-anim {{
      position: absolute; inset: 0;
      background-image:
        radial-gradient(circle at 50% 47%, rgba({pr}, 0.20) 0%, rgba(7, 11, 20, 0) 60%),
        linear-gradient(rgba({pr}, 0.045) 1px, transparent 1px),
        linear-gradient(90deg, rgba({pr}, 0.045) 1px, transparent 1px);
      background-size: 100% 100%, 64px 64px, 64px 64px;
    }}
    {fx_css}
    .badge-wrap {{ position: absolute; left: 0; right: 0; top: 280px; display: flex; justify-content: center; }}
    .label-chip {{ padding: 10px 24px; border-radius: 999px; background: rgba({pr}, 0.14); border: 1.5px solid rgba({pr}, 0.55); color: {p}; font-size: 26px; font-weight: 800; letter-spacing: 0.08em; }}
    .title-block {{ position: absolute; left: 60px; width: 960px; top: 356px; text-align: center; }}
    .scene-title {{ font-size: 66px; font-weight: 900; line-height: 1.15; color: #F8FAFC; }}
    .accent-s {{ color: {s}; text-shadow: 0 0 26px rgba({sr}, 0.42); }}
    .stage-box {{ position: absolute; left: 60px; top: 525px; width: 960px; height: 730px; border-radius: 34px; background: {th["card_bg"]}; border: 1.5px solid rgba({pr}, 0.34); box-shadow: 0 26px 64px rgba(0, 0, 0, 0.50); overflow: hidden; }}
    .query-tag {{ padding: 12px 28px; border-radius: 16px; background: {th["bg"]}; border: 1.5px solid {p}; color: #F8FAFC; font-size: 32px; font-weight: 800; }}
    .stream-pill {{ position: absolute; padding: 14px 26px; border-radius: 18px; font-size: 29px; font-weight: 900; z-index: 8; white-space: nowrap; }}
    .stream-p {{ background: rgba({pr}, 0.16); border: 2px solid {p}; color: #F8FAFC; box-shadow: 0 0 26px rgba({pr}, 0.30); }}
    .stream-s {{ background: rgba({sr}, 0.16); border: 2px solid {s}; color: #F8FAFC; box-shadow: 0 0 26px rgba({sr}, 0.30); }}
    .out-pill {{ padding: 18px 42px; border-radius: 22px; background: rgba({sr}, 0.22); border: 2px solid {s}; color: #F8FAFC; font-size: 36px; font-weight: 900; box-shadow: 0 0 36px rgba({sr}, 0.36); opacity: 0; white-space: nowrap; }}
    .expert-card {{ position: absolute; width: 192px; height: 92px; border-radius: 18px; background: {th["bg"]}; border: 1.5px solid rgba(148, 163, 184, 0.45); display: flex; flex-direction: column; align-items: center; justify-content: center; color: #F1F5F9; font-size: 29px; font-weight: 800; z-index: 8; }}
    .expert-sub {{ font-size: 18px; font-weight: 700; margin-top: 4px; color: #94A3B8; }}
    .stat-bar {{ position: absolute; left: 36px; right: 36px; bottom: 28px; height: 86px; border-radius: 22px; background: {th["bg"]}; border: 1.5px solid rgba({sr}, 0.42); display: flex; align-items: center; justify-content: space-between; padding: 0 32px; font-size: 32px; font-weight: 800; }}
    .draw-line {{ fill: none; stroke-dasharray: 100 120; stroke-dashoffset: 110; stroke-linecap: round; }}
  </style>
  <div id="root" data-composition-id="s03_mech" data-width="1080" data-height="1920">
    <div class="bg-grid-anim" data-layout-allow-overflow></div>
    {fx_html}
    <div id="s03-label" class="badge-wrap" data-layout-ignore><div class="label-chip">{html.escape(sc["badge"])}</div></div>
    <div id="s03-title" class="title-block"><div class="scene-title">{html.escape(sc["title_prefix"])}<span class="accent-s">{html.escape(sc["title_accent"])}</span></div></div>
    <div id="s03-stage" class="stage-box">{inner_html}</div>
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      {fx_js}
      tl.fromTo("#s03-label", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: "power4.out" }}, 0.05);
      tl.fromTo("#s03-title", {{ opacity: 0, y: 18, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.45, ease: "expo.out" }}, 0.12);
      tl.fromTo("#s03-stage", {{ opacity: 0, scale: 0.95 }}, {{ opacity: 1, scale: 1.0, duration: 0.48, ease: "expo.out" }}, 0.15);
      {anim_js}
      window.__timelines["s03_mech"] = tl;
    }})();
  </script>
</template>
"""


# ==================== S04 COMPARE ====================
def build_s04(sc: dict, dur: float, th: dict[str, str], bg_motion: str, fx_preset: str = "kinetic_slam") -> str:
    variant = sc.get("variant", "bar_cards")
    t = lambda r: round(r * dur, 3)
    cards = sc["cards"]
    p, s, d, ds, pr, sr, dr = th["primary"], th["secondary"], th["danger"], th["danger_soft"], th["primary_rgb"], th["secondary_rgb"], th["danger_rgb"]
    colors = [p, s, p]
    fx_css, fx_html, fx_js = bg_fx_markup_and_js(bg_motion, th, "s04", dur, fx_preset)

    if variant == "radial_gauges":
        # 3 side-by-side circular gauge cards inside 960px row
        g_cards = []
        for i, c in enumerate(cards, 1):
            col = colors[i - 1]
            pct = int(c.get("gauge_pct", round(c.get("new_scale", 0.75) * 100)))
            g_cards.append(f"""      <div id="mc-{i}" class="rg-card">
        <div class="rg-title">{html.escape(c["title"])}</div>
        <svg viewBox="0 0 220 220" style="width:204px; height:204px; margin: 16px auto; display:block;">
          <circle cx="110" cy="110" r="88" fill="none" stroke="rgba(148,163,184,0.20)" stroke-width="18" />
          <circle id="rg-arc-{i}" cx="110" cy="110" r="88" fill="none" stroke="{col}" stroke-width="18" stroke-linecap="round" pathLength="100" stroke-dasharray="100 120" stroke-dashoffset="100" transform="rotate(-90 110 110)" />
          <text id="rg-num-{i}" x="110" y="122" text-anchor="middle" fill="{col}" font-size="48" font-weight="900" font-family="NotoSansSC">0%</text>
        </svg>
        <div class="rg-new" style="color:{col};">{html.escape(c["new_val"])}</div>
        <div class="rg-old">{html.escape(c["old_val"])}</div>
      </div>""")
        stack_cls = "rg-row"
        anim_js = f"""
      const gs = [{", ".join(f'[{i}, {int(c.get("gauge_pct", round(c.get("new_scale", 0.75) * 100)))}, {t(0.14 + (i - 1) * 0.19):.3f}]' for i, c in enumerate(cards, 1))}];
      gs.forEach(([i, pct, at]) => {{
        tl.fromTo("#mc-" + i, {{ opacity: 0, y: 24, scale: 0.93 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.44, ease: "expo.out" }}, at);
        tl.to("#rg-arc-" + i, {{ strokeDashoffset: 100 - pct, autoRound: false, duration: 1.15, ease: "expo.out" }}, at + 0.15);
        const num = document.getElementById("rg-num-" + i);
        const obj = {{ v: 0 }};
        tl.fromTo(obj, {{ v: 0 }}, {{ v: pct, duration: 1.15, ease: "expo.out", onUpdate: () => {{ num.textContent = Math.round(obj.v) + "%"; }} }}, at + 0.15);
      }});"""
        cards_html = g_cards
    elif variant == "split_metrics":
        stack_cls = "models-stack"
        cards_html = [
            f"""      <div id="mc-{i}" class="sm-card">
        <div class="sm-top"><div class="sm-title">{html.escape(c["title"])}</div><div class="sm-badge" style="color:{colors[i-1]}; border-color:{colors[i-1]};">{html.escape(c["badge"])}</div></div>
        <div class="sm-grid">
          <div id="sm-old-{i}" class="sm-old">{html.escape(c["old_val"])}</div>
          <div id="sm-arr-{i}" class="sm-arrow" style="color:{colors[i-1]};">➜</div>
          <div id="sm-new-{i}" class="sm-new" style="color:{colors[i-1]}; border-color:{colors[i-1]};">{html.escape(c["new_val"])}</div>
        </div>
      </div>"""
            for i, c in enumerate(cards, 1)
        ]
        anim_js = f"""
      [{", ".join(f'[{i}, {t(0.14 + (i - 1) * 0.21):.3f}]' for i in range(1, 4))}].forEach(([i, at]) => {{
        tl.fromTo("#mc-" + i, {{ opacity: 0, y: 22, scale: 0.95 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.44, ease: "expo.out" }}, at);
        tl.fromTo("#sm-arr-" + i, {{ opacity: 0, x: -14 }}, {{ opacity: 1, x: 0, duration: 0.34, ease: "power3.out" }}, at + 0.26);
        tl.fromTo("#sm-new-" + i, {{ opacity: 0, scale: 0.90, x: 14 }}, {{ opacity: 1, scale: 1.0, x: 0, duration: 0.40, ease: "back.out(1.4)" }}, at + 0.38);
      }});"""
    elif variant == "versus_matrix":
        stack_cls = "models-stack"
        cards_html = [
            f"""      <div id="mc-{i}" style="display:grid; grid-template-columns: 1.15fr 0.9fr 1.1fr; align-items:center; gap:18px; padding:32px 34px; border-radius:24px; background:{th["card_bg"]}; border:1.5px solid rgba({pr},0.28); box-shadow:0 16px 38px rgba(0,0,0,0.44), inset 0 1px 0 rgba(255,255,255,0.12);">
        <div><div style="font-size:22px; font-weight:800; color:#94A3B8; letter-spacing:0.08em;">METRIC 0{i}</div><div style="font-size:34px; font-weight:900; color:#F8FAFC; margin-top:4px;">{html.escape(c["title"])}</div></div>
        <div style="padding:14px 16px; border-radius:14px; background:rgba({dr},0.12); border:1px solid rgba({dr},0.35); color:{ds}; font-size:28px; font-weight:800; text-align:center; text-decoration:line-through;">{html.escape(c["old_val"])}</div>
        <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; padding:14px 20px; border-radius:14px; background:{th["bg"]}; border:1.5px solid {colors[i-1]};">
          <span style="font-size:30px; font-weight:900; color:{colors[i-1]};">{html.escape(c["new_val"])}</span>
          <span style="font-size:24px; font-weight:900; color:#F8FAFC;">{html.escape(c["badge"])}</span>
        </div>
      </div>"""
            for i, c in enumerate(cards, 1)
        ]
        anim_js = f"""
      [{", ".join(f'[{i}, {t(0.14 + (i - 1) * 0.20):.3f}]' for i in range(1, 4))}].forEach(([i, at]) => {{
        tl.fromTo("#mc-" + i, {{ opacity: 0, x: i % 2 === 0 ? 32 : -32, scale: 0.96 }}, {{ opacity: 1, x: 0, scale: 1.0, duration: 0.46, ease: "expo.out" }}, at);
      }});"""
    else:
        stack_cls = "models-stack"
        cards_html = [
            f"""      <div id="mc-{i}" class="model-card">
        <div class="model-head"><div class="model-name">{html.escape(c["title"])}</div><div class="model-ratio" style="color:{colors[i-1]};">{html.escape(c["badge"])}</div></div>
        <div class="bar-row"><div class="bar-lbl">{html.escape(c["old_label"])}</div><div class="bar-track"><div id="b{i}-old" class="bar-fill" style="background: rgba({dr},0.70);"></div></div><div class="bar-val">{html.escape(c["old_val"])}</div></div>
        <div class="bar-row"><div class="bar-lbl">{html.escape(c["new_label"])}</div><div class="bar-track"><div id="b{i}-new" class="bar-fill" style="background: {colors[i-1]};"></div></div><div class="bar-val" style="color:{colors[i-1]};">{html.escape(c["new_val"])}</div></div>
      </div>"""
            for i, c in enumerate(cards, 1)
        ]
        anim_js = f"""
      tl.fromTo("#mc-1", {{ opacity: 0, x: -24, scale: 0.96 }}, {{ opacity: 1, x: 0, scale: 1, duration: 0.46, ease: "expo.out" }}, {t(0.14)});
      tl.fromTo("#b1-old", {{ scaleX: 0 }}, {{ scaleX: {cards[0]["old_scale"]}, duration: 0.58, ease: "expo.out" }}, {t(0.18)});
      tl.fromTo("#b1-new", {{ scaleX: 0 }}, {{ scaleX: {cards[0]["new_scale"]}, duration: 0.58, ease: "power4.out" }}, {t(0.22)});
      tl.fromTo("#mc-2", {{ opacity: 0, x: -24, scale: 0.96 }}, {{ opacity: 1, x: 0, scale: 1, duration: 0.46, ease: "expo.out" }}, {t(0.36)});
      tl.fromTo("#b2-old", {{ scaleX: 0 }}, {{ scaleX: {cards[1]["old_scale"]}, duration: 0.58, ease: "expo.out" }}, {t(0.40)});
      tl.fromTo("#b2-new", {{ scaleX: 0 }}, {{ scaleX: {cards[1]["new_scale"]}, duration: 0.58, ease: "power4.out" }}, {t(0.44)});
      tl.fromTo("#mc-3", {{ opacity: 0, x: -24, scale: 0.96 }}, {{ opacity: 1, x: 0, scale: 1, duration: 0.46, ease: "expo.out" }}, {t(0.58)});
      tl.fromTo("#b3-old", {{ scaleX: 0 }}, {{ scaleX: {cards[2]["old_scale"]}, duration: 0.58, ease: "expo.out" }}, {t(0.62)});
      tl.fromTo("#b3-new", {{ scaleX: 0 }}, {{ scaleX: {cards[2]["new_scale"]}, duration: 0.58, ease: "power4.out" }}, {t(0.66)});"""

    return f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; overflow: hidden; font-family: 'NotoSansSC', sans-serif; color: #F8FAFC; }}
    .bg-grid-anim {{
      position: absolute; inset: 0;
      background-image:
        radial-gradient(circle at 50% 47%, rgba({sr}, 0.14) 0%, rgba(7, 11, 20, 0) 60%),
        linear-gradient(rgba(148, 163, 184, 0.05) 1px, transparent 1px),
        linear-gradient(90deg, rgba(148, 163, 184, 0.05) 1px, transparent 1px);
      background-size: 100% 100%, 70px 70px, 70px 70px;
    }}
    {fx_css}
    .badge-wrap {{ position: absolute; left: 0; right: 0; top: 280px; display: flex; justify-content: center; }}
    .label-chip {{ padding: 10px 24px; border-radius: 999px; background: rgba({sr}, 0.14); border: 1.5px solid rgba({sr}, 0.55); color: {s}; font-size: 26px; font-weight: 800; letter-spacing: 0.08em; }}
    .title-block {{ position: absolute; left: 60px; width: 960px; top: 356px; text-align: center; }}
    .scene-title {{ font-size: 68px; font-weight: 900; line-height: 1.15; }}
    .accent-p {{ color: {p}; }}
    .models-stack {{ position: absolute; left: 60px; top: 505px; width: 960px; display: flex; flex-direction: column; gap: 22px; }}
    .rg-row {{ position: absolute; left: 60px; top: 585px; width: 960px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 22px; }}
    .rg-card {{
      padding: 34px 20px; border-radius: 28px; background: {th["card_bg"]}; border: 1.5px solid rgba({pr}, 0.32);
      text-align: center; box-shadow: 0 18px 46px rgba(0,0,0,0.45);
    }}
    .rg-title {{ font-size: 32px; font-weight: 900; color: #F8FAFC; }}
    .rg-new {{ font-size: 30px; font-weight: 900; margin-top: 8px; }}
    .rg-old {{ font-size: 24px; font-weight: 700; color: #94A3B8; margin-top: 8px; text-decoration: line-through; }}
    .model-card, .sm-card {{ padding: 26px 32px; border-radius: 28px; background: {th["card_bg"]}; border: 1.5px solid rgba({pr}, 0.28); box-shadow: 0 16px 40px rgba(0, 0, 0, 0.42); }}
    .sm-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }}
    .sm-title {{ font-size: 36px; font-weight: 900; color: #F8FAFC; }}
    .sm-badge {{ padding: 6px 18px; border-radius: 999px; border: 1.5px solid; font-size: 26px; font-weight: 800; }}
    .sm-grid {{ display: grid; grid-template-columns: 1fr 80px 1fr; align-items: center; gap: 12px; }}
    .sm-old {{ padding: 16px 18px; border-radius: 18px; background: rgba({dr},0.14); border: 1px solid rgba({dr},0.45); font-size: 32px; font-weight: 800; color: {ds}; text-align: center; text-decoration: line-through; }}
    .sm-arrow {{ font-size: 42px; font-weight: 900; text-align: center; opacity: 0; }}
    .sm-new {{ padding: 16px 18px; border-radius: 18px; background: {th["bg"]}; border: 2px solid; font-size: 34px; font-weight: 900; text-align: center; opacity: 0; }}
    .model-head {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 14px; }}
    .model-name {{ font-size: 34px; font-weight: 900; color: #F8FAFC; }}
    .model-ratio {{ font-size: 32px; font-weight: 900; }}
    .bar-row {{ display: flex; align-items: center; gap: 16px; margin-top: 10px; }}
    .bar-lbl {{ width: 104px; font-size: 26px; font-weight: 700; color: #CBD5E1; flex-shrink: 0; }}
    .bar-track {{ position: relative; flex: 1; height: 24px; border-radius: 999px; background: rgba(30, 41, 59, 0.9); overflow: hidden; }}
    .bar-fill {{ position: absolute; inset: 0; border-radius: 999px; transform-origin: left center; }}
    .bar-val {{ width: 158px; text-align: right; font-size: 26px; font-weight: 800; color: #F1F5F9; flex-shrink: 0; }}
    .share-banner {{ position: absolute; left: 60px; top: 1126px; width: 960px; padding: 24px 36px; border-radius: 28px; background: linear-gradient(135deg, rgba({pr}, 0.18), rgba({sr}, 0.16)); border: 1.5px solid rgba({pr}, 0.52); display: flex; align-items: center; justify-content: space-between; box-shadow: 0 0 42px rgba({pr}, 0.20); }}
    .share-text {{ font-size: 34px; font-weight: 900; color: #F8FAFC; }}
    .share-sub {{ font-size: 24px; font-weight: 700; color: #CBD5E1; margin-top: 4px; }}
    .share-num {{ font-size: 50px; font-weight: 900; color: {s}; text-shadow: 0 0 24px rgba({sr}, 0.45); white-space: nowrap; }}
  </style>
  <div id="root" data-composition-id="s04_compare" data-width="1080" data-height="1920">
    <div class="bg-grid-anim" data-layout-allow-overflow></div>
    {fx_html}
    <div id="s04-label" class="badge-wrap" data-layout-ignore><div class="label-chip">{html.escape(sc["badge"])}</div></div>
    <div id="s04-title" class="title-block"><div class="scene-title">{html.escape(sc["title_prefix"])}<span class="accent-p">{html.escape(sc["title_accent"])}</span></div></div>
    <div class="{stack_cls}" data-layout-ignore>
{chr(10).join(cards_html)}
    </div>
    <div id="s04-share" class="share-banner">
      <div><div class="share-text">{html.escape(sc["banner_title"])}</div><div class="share-sub" data-layout-ignore>{html.escape(sc["banner_sub"])}</div></div>
      <div class="share-num">{html.escape(sc["banner_val"])}</div>
    </div>
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      {fx_js}
      tl.fromTo("#s04-label", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.32, ease: "power4.out" }}, 0.05);
      tl.fromTo("#s04-title", {{ opacity: 0, y: 16, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.44, ease: "expo.out" }}, 0.12);
      {anim_js}
      tl.fromTo("#s04-share", {{ opacity: 0, y: 20, scale: 0.95 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.48, ease: "back.out(1.3)" }}, {t(0.76)});
      tl.to(["#s04-title", "#s04-label", "#mc-1", "#mc-2", "#mc-3", "#s04-share"], {{ opacity: 0, filter: "blur(8px)", y: -14, duration: 0.34, ease: "power2.in" }}, {t(0.95)});
      window.__timelines["s04_compare"] = tl;
    }})();
  </script>
</template>
"""


# ==================== S05 TAKEAWAY (3 variants) ====================
def build_s05(sc: dict, dur: float, th: dict[str, str], bg_motion: str, fx_preset: str = "kinetic_slam") -> str:
    t = lambda r: round(r * dur, 3)
    p, s, pr, sr, dr = th["primary"], th["secondary"], th["primary_rgb"], th["secondary_rgb"], th["danger_rgb"]
    d, ds = th["danger"], th["danger_soft"]
    fx_css, fx_html, fx_js = bg_fx_markup_and_js(bg_motion, th, "s05", dur, fx_preset)
    variant = sc.get("variant", "orbital_thesis")

    if variant == "editorial_quote":
        body_html = f"""
    <div data-layout-ignore style="position:absolute; left:78px; top:590px; font-size:290px; font-weight:900; color:rgba({pr},0.10); line-height:0.8; pointer-events:none; z-index:2;">“</div>
    <div id="s05-card" style="position:absolute; left:78px; top:630px; width:924px; padding:48px 48px 48px 66px; border-radius:28px; background:{th["card_bg"]}; border:1.5px solid rgba({pr},0.34); box-shadow:0 28px 72px rgba(0,0,0,0.62), inset 0 1px 0 rgba(255,255,255,0.14); text-align:left; z-index:10;">
      <div style="position:absolute; left:24px; top:48px; bottom:48px; width:10px; border-radius:99px; background:linear-gradient(180deg, {p}, {s});"></div>
      <div class="kicker" style="margin-bottom:26px;" data-layout-ignore>{html.escape(sc["badge"])}</div>
      <div id="s05-dim" class="line-dim" style="font-size:42px; margin-bottom:24px;">{html.escape(sc["old_thesis"])}</div>
      <div id="s05-hero" class="line-hero" style="font-size:66px; line-height:1.22;">{html.escape(sc["new_thesis_line1"])}<br /><span>{html.escape(sc["new_thesis_accent"])}</span></div>
      <div id="s05-ul" style="margin-top:24px; height:6px; width:360px; border-radius:99px; background:linear-gradient(90deg, {s}, transparent); transform-origin:left center;"></div>
      <div id="s05-cta" class="cta-row" style="justify-content:flex-start; margin-top:34px; padding-top:24px;"><span class="cta-dot"></span><span>{html.escape(sc["cta"])}</span></div>
    </div>"""
        anim_js = f"""
      tl.fromTo("#s05-card", {{ opacity: 0, x: -30, scale: 0.96 }}, {{ opacity: 1, x: 0, scale: 1.0, duration: 0.56, ease: "expo.out" }}, 0.08);
      tl.fromTo("#s05-dim", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: "power3.out" }}, {t(0.12)});
      tl.fromTo("#s05-hero", {{ opacity: 0, y: 16, filter: "blur(6px)" }}, {{ opacity: 1, y: 0, filter: "blur(0px)", duration: 0.52, ease: "expo.out" }}, {t(0.26)});
      tl.fromTo("#s05-ul", {{ scaleX: 0 }}, {{ scaleX: 1.0, duration: 0.65, ease: "expo.out" }}, {t(0.42)});
      tl.fromTo("#s05-cta", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: "power3.out" }}, {t(0.52)});"""
    elif variant == "split_verdict":
        body_html = f"""
    <div id="s05-dim" style="position:absolute; left:80px; top:560px; width:920px; padding:34px 44px; border-radius:24px; background:rgba({dr},0.10); border:1.5px solid rgba({dr},0.38); text-align:center; z-index:10;">
      <div style="font-size:28px; font-weight:800; color:{d}; letter-spacing:0.12em; margin-bottom:10px;">PAST · 旧范式</div>
      <div style="font-size:46px; font-weight:900; color:{ds}; text-decoration:line-through; text-decoration-color:{d}; text-decoration-thickness:4px;">{html.escape(sc["old_thesis"])}</div>
    </div>
    <div id="s05-arr" style="position:absolute; left:0; right:0; top:738px; text-align:center; font-size:56px; font-weight:900; color:{p}; z-index:10;">↓</div>
    <div id="s05-card" style="position:absolute; left:60px; top:822px; width:960px; padding:48px 50px; border-radius:30px; background:{th["card_bg"]}; border:1.5px solid rgba({sr},0.48); box-shadow:0 28px 72px rgba(0,0,0,0.62), inset 0 1px 0 rgba(255,255,255,0.16); text-align:center; z-index:10;">
      <div class="kicker" style="margin-bottom:20px; color:{s}; border-color:rgba({sr},0.50); background:rgba({sr},0.12);" data-layout-ignore>{html.escape(sc["badge"])}</div>
      <div id="s05-hero" class="line-hero" style="font-size:66px; line-height:1.22;">{html.escape(sc["new_thesis_line1"])}<br /><span>{html.escape(sc["new_thesis_accent"])}</span></div>
      <div id="s05-cta" class="cta-row" style="margin-top:34px; padding-top:24px;"><span class="cta-dot"></span><span>{html.escape(sc["cta"])}</span></div>
    </div>"""
        anim_js = f"""
      tl.fromTo("#s05-dim", {{ opacity: 0, y: -22, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.46, ease: "expo.out" }}, 0.08);
      tl.fromTo("#s05-arr", {{ opacity: 0, y: -16 }}, {{ opacity: 1, y: 0, duration: 0.36, ease: "back.out(1.6)" }}, {t(0.20)});
      tl.fromTo("#s05-card", {{ opacity: 0, y: 26, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1.0, duration: 0.56, ease: "expo.out" }}, {t(0.26)});
      tl.fromTo("#s05-hero", {{ opacity: 0, scale: 0.94 }}, {{ opacity: 1, scale: 1.0, duration: 0.48, ease: "expo.out" }}, {t(0.32)});
      tl.fromTo("#s05-cta", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: "power3.out" }}, {t(0.50)});"""
    else:
        body_html = f"""
    <svg class="orbital-svg" viewBox="0 0 1080 900" data-layout-allow-overflow>
      <g id="s05-orbit-1"><circle cx="540" cy="450" r="425" fill="none" stroke="rgba({pr},0.20)" stroke-width="2" stroke-dasharray="12 14" /><circle cx="965" cy="450" r="9" fill="{p}" /></g>
      <g id="s05-orbit-2"><circle cx="540" cy="450" r="345" fill="none" stroke="rgba({sr},0.18)" stroke-width="2" stroke-dasharray="6 12" /><circle cx="195" cy="450" r="8" fill="{s}" /></g>
    </svg>
    <div id="s05-card" class="thesis-card">
      <div class="kicker" data-layout-ignore>{html.escape(sc["badge"])}</div>
      <div id="s05-dim" class="line-dim">{html.escape(sc["old_thesis"])}</div>
      <div id="s05-hero" class="line-hero">{html.escape(sc["new_thesis_line1"])}<br /><span>{html.escape(sc["new_thesis_accent"])}</span></div>
      <div id="s05-cta" class="cta-row"><span class="cta-dot"></span><span>{html.escape(sc["cta"])}</span></div>
    </div>"""
        anim_js = f"""
      tl.fromTo("#s05-orbit-1", {{ rotation: 0, svgOrigin: "540 450" }}, {{ rotation: 36, svgOrigin: "540 450", duration: {dur:.3f}, ease: "none" }}, 0);
      tl.fromTo("#s05-orbit-2", {{ rotation: 0, svgOrigin: "540 450" }}, {{ rotation: -28, svgOrigin: "540 450", duration: {dur:.3f}, ease: "none" }}, 0);
      tl.fromTo("#s05-card", {{ opacity: 0, scale: 0.93, y: 22 }}, {{ opacity: 1, scale: 1.0, y: 0, duration: 0.56, ease: "expo.out" }}, 0.08);
      tl.fromTo("#s05-dim", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: "power3.out" }}, {t(0.08)});
      tl.fromTo("#s05-hero", {{ opacity: 0, scale: 0.94, filter: "blur(6px)" }}, {{ opacity: 1, scale: 1.0, filter: "blur(0px)", duration: 0.52, ease: "expo.out" }}, {t(0.24)});
      tl.fromTo("#s05-cta", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: "power3.out" }}, {t(0.48)});"""

    return f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; overflow: hidden; font-family: 'NotoSansSC', sans-serif; color: #F8FAFC; }}
    .bg-grid-anim {{
      position: absolute; inset: 0;
      background-image:
        radial-gradient(circle at 50% 47%, rgba({pr}, 0.20) 0%, rgba({sr}, 0.08) 38%, rgba(7, 11, 20, 0) 68%),
        linear-gradient(rgba({pr}, 0.04) 1px, transparent 1px),
        linear-gradient(90deg, rgba({pr}, 0.04) 1px, transparent 1px);
      background-size: 100% 100%, 72px 72px, 72px 72px;
    }}
    {fx_css}
    .orbital-svg {{ position: absolute; left: 0; top: 440px; width: 1080px; height: 900px; pointer-events: none; }}
    .thesis-card {{ position: absolute; left: 60px; top: 618px; width: 960px; padding: 62px 54px; border-radius: 30px; background: {th["card_bg"]}; border: 1.5px solid rgba({pr}, 0.36); box-shadow: 0 30px 76px rgba(0, 0, 0, 0.62), inset 0 1px 0 rgba(255, 255, 255, 0.14); text-align: center; z-index: 10; }}
    .kicker {{ display: inline-block; padding: 12px 26px; border-radius: 999px; background: rgba({pr}, 0.14); border: 1.5px solid rgba({pr}, 0.50); color: {p}; font-size: 26px; font-weight: 800; letter-spacing: 0.1em; margin-bottom: 30px; }}
    .line-dim {{ font-size: 46px; font-weight: 800; color: #94A3B8; text-decoration: line-through; text-decoration-color: rgba({dr}, 0.88); text-decoration-thickness: 5px; margin-bottom: 20px; }}
    .line-hero {{ font-size: 68px; font-weight: 900; line-height: 1.24; color: #F8FAFC; }}
    .line-hero span {{ color: {s}; }}
    .cta-row {{ margin-top: 42px; padding-top: 28px; border-top: 1px solid rgba(148, 163, 184, 0.24); display: flex; align-items: center; justify-content: center; gap: 16px; font-size: 34px; font-weight: 800; color: #E2E8F0; }}
    .cta-dot {{ width: 15px; height: 15px; border-radius: 50%; background: {p}; box-shadow: 0 0 16px {p}; }}
  </style>
  <div id="root" data-composition-id="s05_takeaway" data-width="1080" data-height="1920">
    <div class="bg-grid-anim" data-layout-allow-overflow></div>
    {fx_html}
    {body_html}
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      {fx_js}
      {anim_js}
      window.__timelines["s05_takeaway"] = tl;
    }})();
  </script>
</template>
"""


# ==================== CAPTIONS (50px enlarged, 5 styles) ====================
def build_captions(timeline: dict, th: dict[str, str], style: str = "spring_pop") -> str:
    caps = timeline["captions"]
    total = timeline["total_duration"]
    p, s, d, pr, sr, dr = th["primary"], th["secondary"], th["danger"], th["primary_rgb"], th["secondary_rgb"], th["danger_rgb"]
    divs = [
        f'      <div id="{c["id"]}" class="clip cap-group" data-start="{c["start"]}" data-duration="{c["duration"]}">\n        <div class="cap-inner">{highlight_html(c["text"], c["highlights"], c["color_map"])}</div>\n      </div>'
        for c in caps
    ]
    cj = json.dumps([{"id": c["id"], "start": c["start"], "end": c["end"]} for c in caps], ensure_ascii=False)
    if style == "type_reveal":
        en = 'tl.fromTo(inner, { opacity: 0.2, clipPath: "inset(0 100% 0 0)" }, { opacity: 1, clipPath: "inset(0 0% 0 0)", duration: 0.22, ease: "power3.out" }, s);'
        ex = 'tl.to(inner, { opacity: 0, clipPath: "inset(0 0 0 100%)", duration: 0.11, ease: "power2.in" }, Math.max(s + 0.22, e - 0.11));'
    elif style == "kinetic_slide":
        en = 'tl.fromTo(inner, { opacity: 0, x: -34, filter: "blur(6px)" }, { opacity: 1, x: 0, filter: "blur(0px)", duration: 0.19, ease: "expo.out" }, s);'
        ex = 'tl.to(inner, { opacity: 0, x: 26, filter: "blur(5px)", duration: 0.11, ease: "power2.in" }, Math.max(s + 0.18, e - 0.11));'
    elif style == "neon_flip":
        en = 'tl.fromTo(inner, { opacity: 0, scaleY: 0.70, y: 14 }, { opacity: 1, scaleY: 1.0, y: 0, duration: 0.18, ease: "back.out(1.5)" }, s);'
        ex = 'tl.to(inner, { opacity: 0, scaleY: 0.78, y: -8, duration: 0.10, ease: "power2.in" }, Math.max(s + 0.18, e - 0.10));'
    elif style == "zoom_punch":
        en = 'tl.fromTo(inner, { opacity: 0, scale: 1.18, filter: "blur(5px)" }, { opacity: 1, scale: 1.0, filter: "blur(0px)", duration: 0.18, ease: "power4.out" }, s);'
        ex = 'tl.to(inner, { opacity: 0, scale: 0.94, duration: 0.10, ease: "power2.in" }, Math.max(s + 0.18, e - 0.10));'
    elif style == "slam_shock":
        en = 'tl.fromTo(inner, { opacity: 0, scale: 1.32, y: -26 }, { opacity: 1, scale: 1.0, y: 0, duration: 0.16, ease: "power4.out" }, s);'
        ex = 'tl.to(inner, { opacity: 0, scale: 0.90, y: 12, duration: 0.09, ease: "power2.in" }, Math.max(s + 0.18, e - 0.09));'
    elif style == "glitch_pop":
        en = 'tl.fromTo(inner, { opacity: 0, skewX: 14, x: -18 }, { opacity: 1, skewX: 0, x: 0, duration: 0.15, ease: "expo.out" }, s);'
        ex = 'tl.to(inner, { opacity: 0, skewX: -12, x: 18, duration: 0.09, ease: "power2.in" }, Math.max(s + 0.18, e - 0.09));'
    elif style == "whip_snap":
        en = 'tl.fromTo(inner, { opacity: 0, y: 26, scale: 0.86 }, { opacity: 1, y: 0, scale: 1.0, duration: 0.20, ease: "whip" }, s);'
        ex = 'tl.to(inner, { opacity: 0, y: -14, scale: 0.94, duration: 0.10, ease: "power2.in" }, Math.max(s + 0.20, e - 0.10));'
    elif style == "electric_rough":
        en = 'tl.fromTo(inner, { opacity: 0, x: -20, scale: 1.08 }, { opacity: 1, x: 0, scale: 1.0, duration: 0.22, ease: "power3.out" }, s);'
        ex = 'tl.to(inner, { opacity: 0, x: 16, scale: 0.95, duration: 0.09, ease: "power2.in" }, Math.max(s + 0.20, e - 0.09));'
    else:
        en = 'tl.fromTo(inner, { opacity: 0, y: 16, scale: 0.92 }, { opacity: 1, y: 0, scale: 1.0, duration: 0.17, ease: "back.out(1.35)" }, s);'
        ex = 'tl.to(inner, { opacity: 0, y: -8, scale: 0.97, duration: 0.10, ease: "power2.in" }, Math.max(s + 0.18, e - 0.10));'
    return f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; font-family: 'NotoSansSC', sans-serif; pointer-events: none; overflow: visible; }}
    .cap-group {{ position: absolute; left: 60px; width: 960px; top: 1330px; text-align: center; overflow: visible; z-index: 50; }}
    .cap-inner {{
      display: inline-block; padding: 20px 36px; border-radius: 22px; background: {th["card_bg"]};
      border: 1.5px solid rgba({pr}, 0.34); box-shadow: 0 18px 42px rgba(0, 0, 0, 0.64), inset 0 1px 0 rgba(255, 255, 255, 0.14);
      color: #F8FAFC; font-size: 50px; font-weight: 800; line-height: 1.24; letter-spacing: 0.01em;
      white-space: nowrap; max-width: 940px; text-align: center; opacity: 0;
    }}
    .kw-primary {{ color: {p}; text-shadow: 0 0 18px rgba({pr}, 0.50); }}
    .kw-secondary {{ color: {s}; text-shadow: 0 0 18px rgba({sr}, 0.45); }}
    .kw-danger {{ color: {d}; text-shadow: 0 0 18px rgba({dr}, 0.50); }}
  </style>
  <div id="root" data-composition-id="captions" data-width="1080" data-height="1920" data-duration="{total}">
{chr(10).join(divs)}
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      {cj}.forEach((item) => {{
        const g = document.getElementById(item.id);
        if (!g) return;
        const inner = g.querySelector(".cap-inner");
        if (!inner) return;
        const s = Math.max(0.08, item.start), e = Math.max(s + 0.35, item.end);
        {en}
        {ex}
      }});
      window.__timelines["captions"] = tl;
    }})();
  </script>
</template>
"""


def build_index(ep: dict, timeline: dict, th: dict[str, str], scene_3d: bool = False, has_hero_glb: bool = False) -> str:
    total = timeline["total_duration"]
    hosts = "\n\n".join(
        f"""      <div id="{s["id"]}" data-composition-id="{s["id"]}" data-composition-src="compositions/{s["id"]}.html" data-start="{s["start"]}" data-duration="{s["duration"]}" data-track-index="1" data-track-kind="graphics" data-width="1080" data-height="1920" style="z-index: 20;"></div>"""
        for s in timeline["scenes"]
    )
    stage_name = ep.get("scene_3d_stage") or "stage_plinth_arch"
    stage_file = f"{stage_name}.glb"
    stage_exists = (FACTORY_ROOT / "assets" / "models" / stage_file).is_file()
    pain_scene = next((s for s in timeline["scenes"] if s["id"] == "s02_pain"), None)
    hero_windows = [
        {"start": s["start"], "duration": s["duration"]}
        for s in timeline["scenes"]
        if s["id"] in ("s01_hook", "s05_takeaway")
    ]

    importmap_html = ""
    canvas3d_html = ""
    script3d_html = ""
    if scene_3d and stage_exists:
        p_hex = th["primary"].replace("#", "0x")
        s_hex = th["secondary"].replace("#", "0x")
        d_hex = th["danger"].replace("#", "0x")
        pain_json = json.dumps({"start": pain_scene["start"], "end": pain_scene["start"] + pain_scene["duration"]} if pain_scene else None)
        hero_win_json = json.dumps(hero_windows)
        importmap_html = """    <script type="importmap">
      {"imports": {"three": "./assets/js/three.module.min.js"}}
    </script>"""
        canvas3d_html = '      <canvas id="global-3d" width="1080" height="1920" style="position:absolute; inset:0; width:1080px; height:1920px; z-index:4; pointer-events:none; opacity:0.55;"></canvas>'
        script3d_html = f"""    <script type="module">
      import * as THREE from 'three';
      import {{ GLTFLoader }} from './assets/js/GLTFLoader.js';

      const stageFile = {json.dumps(stage_file)};
      const hasHero = {'true' if has_hero_glb else 'false'};
      const painWin = {pain_json};
      const heroWins = {hero_win_json};
      const totalDur = {total};

      const canvas = document.getElementById('global-3d');
      const renderer = new THREE.WebGLRenderer({{ canvas, alpha: true, antialias: true, preserveDrawingBuffer: true }});
      renderer.setPixelRatio(1);
      renderer.setSize(1080, 1920, false);
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.25;
      renderer.outputColorSpace = THREE.SRGBColorSpace;

      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(40, 1080 / 1920, 0.1, 100);
      camera.position.set(0, 0.9, 9.6);
      camera.lookAt(0, 0, -0.8);

      scene.add(new THREE.HemisphereLight(0xf8f5ec, 0x0b111c, 1.35));
      const keyL = new THREE.DirectionalLight({p_hex}, 2.8); keyL.position.set(4.5, 5.5, 5.0); scene.add(keyL);
      const rimL = new THREE.DirectionalLight({s_hex}, 2.2); rimL.position.set(-4.8, 2.8, -3.5); scene.add(rimL);
      const fillL = new THREE.PointLight(0xffffff, 8, 22); fillL.position.set(0, 2.5, 4.5); scene.add(fillL);

      const loader = new GLTFLoader();
      const stageGltf = await loader.loadAsync('./assets/models/' + stageFile);
      const stageGrp = new THREE.Group();
      const stageObj = stageGltf.scene;
      const sBox = new THREE.Box3().setFromObject(stageObj);
      const sSize = sBox.getSize(new THREE.Vector3());
      const sCenter = sBox.getCenter(new THREE.Vector3());
      const sMax = Math.max(sSize.x, sSize.y, sSize.z) || 1;
      const sScale = 5.4 / sMax;
      stageObj.scale.setScalar(sScale);
      stageObj.position.sub(sCenter.multiplyScalar(sScale));
      stageGrp.add(stageObj);
      stageGrp.position.set(0, -0.25, -1.6);
      scene.add(stageGrp);

      let heroGrp = null;
      if (hasHero) {{
        const heroGltf = await loader.loadAsync('./assets/models/hero.glb');
        heroGrp = new THREE.Group();
        const heroObj = heroGltf.scene;
        const hBox = new THREE.Box3().setFromObject(heroObj);
        const hSize = hBox.getSize(new THREE.Vector3());
        const hCenter = hBox.getCenter(new THREE.Vector3());
        const hMax = Math.max(hSize.x, hSize.y, hSize.z) || 1;
        const hScale = 2.1 / hMax;
        heroObj.scale.setScalar(hScale);
        heroObj.position.sub(hCenter.multiplyScalar(hScale));
        heroGrp.add(heroObj);
        heroGrp.position.set(0, 0.15, -0.4);
        heroGrp.visible = false;
        scene.add(heroGrp);
      }}

      const clockProxy = {{ t: 0 }};
      renderer.setClearColor(0x000000, 0);
      function renderAt() {{
        const cur = clockProxy.t;
        const prog = Math.min(1, Math.max(0, cur / Math.max(0.1, totalDur)));
        // Slow deterministic stage & camera drift (pure architectural backdrop)
        stageGrp.rotation.set(0.18 + Math.sin(prog * Math.PI * 2) * 0.04, -0.22 + prog * 0.44, 0);
        camera.position.x = Math.sin(prog * Math.PI * 2) * 0.45;
        camera.position.y = 0.85 + Math.cos(prog * Math.PI * 2) * 0.15;
        camera.lookAt(0, -0.1, -1.2);

        const inPain = painWin && cur >= painWin.start && cur < painWin.end;
        keyL.color.setHex(inPain ? {d_hex} : {p_hex});

        if (heroGrp) {{
          let showHero = false;
          let localP = 0;
          for (const w of heroWins) {{
            if (cur >= w.start && cur < w.start + w.duration) {{
              showHero = true;
              localP = (cur - w.start) / Math.max(0.1, w.duration);
              break;
            }}
          }}
          heroGrp.visible = showHero;
          if (showHero) {{
            const fade = localP < 0.1 ? localP / 0.1 : (localP > 0.9 ? (1 - localP) / 0.1 : 1);
            heroGrp.rotation.set(0.12, -0.55 + localP * 1.4, 0);
            heroGrp.position.y = 0.12 + Math.sin(localP * Math.PI * 2) * 0.08;
            heroGrp.scale.setScalar(0.85 + fade * 0.15);
          }}
        }}

        renderer.clear(true, true, true);
        renderer.render(scene, camera);
      }}
      renderAt();
      window.__timelines["main"].fromTo(clockProxy, {{ t: 0 }}, {{ t: totalDur, duration: totalDur, ease: "none", onUpdate: renderAt }}, 0);
    </script>"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920, initial-scale=1.0" />
    <title>{html.escape(ep["title"])}</title>
    <style>
      {FONT_FACE}
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: {th["bg"]}; font-family: 'NotoSansSC', sans-serif; }}
      #root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; }}
      .backdrop {{ position: absolute; inset: 0; background: radial-gradient(circle at 50% 45%, {th["bg_radial"]} 0%, {th["bg"]} 68%, {th["bg_dark"]} 100%); z-index: 0; }}
      .vignette {{ position: absolute; inset: 0; pointer-events: none; background: radial-gradient(ellipse at 50% 48%, transparent 54%, rgba(0, 0, 0, 0.52) 100%); z-index: 25; }}
      .hud-corner {{ position: absolute; width: 36px; height: 36px; pointer-events: none; z-index: 26; opacity: 0.34; }}
      .hud-tl {{ left: 32px; top: 38px; border-left: 2px solid {th["primary"]}; border-top: 2px solid {th["primary"]}; }}
      .hud-tr {{ right: 32px; top: 38px; border-right: 2px solid {th["secondary"]}; border-top: 2px solid {th["secondary"]}; }}
      .hud-bl {{ left: 32px; bottom: 44px; border-left: 2px solid {th["secondary"]}; border-bottom: 2px solid {th["secondary"]}; }}
      .hud-br {{ right: 32px; bottom: 44px; border-right: 2px solid {th["primary"]}; border-bottom: 2px solid {th["primary"]}; }}
      .progress-track {{ position: absolute; left: 0; right: 0; top: 0; height: 5px; background: rgba(255,255,255,0.06); z-index: 35; pointer-events: none; }}
      #global-progress {{ width: 100%; height: 100%; transform-origin: left center; transform: scaleX(0); background: linear-gradient(90deg, {th["primary"]}, {th["secondary"]}); box-shadow: 0 0 12px rgba({th["primary_rgb"]}, 0.45); }}
    </style>
{importmap_html}
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1920">
      <div class="backdrop" data-layout-allow-overflow></div>
{hosts}
{canvas3d_html}
      <div class="vignette" data-layout-allow-overflow></div>
      <div class="hud-corner hud-tl" data-layout-allow-overflow></div>
      <div class="hud-corner hud-tr" data-layout-allow-overflow></div>
      <div class="hud-corner hud-bl" data-layout-allow-overflow></div>
      <div class="hud-corner hud-br" data-layout-allow-overflow></div>
      <div class="progress-track" data-layout-allow-overflow><div id="global-progress"></div></div>
      <div id="captions" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0" data-duration="{total}" data-track-index="2" data-track-kind="captions" data-width="1080" data-height="1920" style="z-index: 40;"></div>
      <audio id="voiceover" class="clip" src="assets/audio/narration.mp3" data-start="0" data-duration="{total}" data-track-index="3" data-volume="1.0"></audio>
    </div>
    <script src="assets/js/gsap.min.js"></script>
    <script src="assets/js/ScrambleTextPlugin.min.js"></script>
    <script src="assets/js/DrawSVGPlugin.min.js"></script>
    <script src="assets/js/CustomEase.min.js"></script>
    <script src="assets/js/EasePack.min.js"></script>
    <script>
      if (window.ScrambleTextPlugin) gsap.registerPlugin(ScrambleTextPlugin);
      if (window.DrawSVGPlugin) gsap.registerPlugin(DrawSVGPlugin);
      if (window.CustomEase) {{
        gsap.registerPlugin(CustomEase);
        CustomEase.create("whip", "M0,0 C0.12,0.88 0.22,1.08 1,1");
        CustomEase.create("snap", "M0,0 C0.08,0.94 0.18,1.0 1,1");
      }}
      if (window.RoughEase) gsap.registerPlugin(RoughEase);
      window.__timelines = window.__timelines || {{}};
      const mainTl = gsap.timeline({{ paused: true }});
      mainTl.fromTo("#global-progress", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {total}, ease: "none" }}, 0);
      window.__timelines["main"] = mainTl;
    </script>
{script3d_html}
  </body>
</html>
"""


def build_cover_3x4(cv: dict, th: dict[str, str], style: str = "split_vs") -> str:
    """Render 3:4 (1080x1440) cover with 4 distinct anti-homogeneity layouts.

    - split_vs: Classic A vs B binary comparison card
    - editorial_magazine: 3-line bold Chinese hook + oversized watermark (baoyu-cover-image + ah-xhs-cover-title)
    - bento_cards: Asymmetric Bento infographic grid (baoyu-infographic)
    - spotlight_ring: Minimalist multi-ring hero poster with floating KPI pills (remotion-motion-graphics)
    """
    p, s, d, ds, pr, sr, dr = th["primary"], th["secondary"], th["danger"], th["danger_soft"], th["primary_rgb"], th["secondary_rgb"], th["danger_rgb"]
    chips = cv["chips"]
    chips_html = "\n".join(f'          <div class="chip">{html.escape(c[0])} <b>{html.escape(c[1])}</b></div>' for c in chips)
    left_nodes = cv.get("left_nodes", ["指令输入", "直接执行", "事后过滤", "风险已出"])
    r_in = cv.get("right_inputs", ["动作意图", "风险阈值"])
    wm_text = html.escape(chips[0][0] if chips else "AI")
    vignette_css = "radial-gradient(ellipse at 50% 50%, rgba(0,0,0,0) 46%, rgba(0,0,0,0.58) 100%)"

    if style == "editorial_magazine":
        line3_txt = html.escape(cv["sub_prefix"] + cv["sub_accent"] + cv["sub_suffix"])
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1440, initial-scale=1.0" />
    <title>Cover 3:4 Editorial</title>
    <style>
      {FONT_FACE}
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body {{ width: 1080px; height: 1440px; overflow: hidden; background: {th["bg"]}; font-family: 'NotoSansSC', sans-serif; }}
      #root {{ position: relative; width: 1080px; height: 1440px; overflow: hidden; color: #F8FAFC; }}
      .bg {{
        position: absolute; inset: 0;
        background:
          {vignette_css},
          radial-gradient(circle at 82% 20%, rgba({pr}, 0.34) 0%, transparent 48%),
          radial-gradient(circle at 18% 78%, rgba({sr}, 0.22) 0%, transparent 50%),
          linear-gradient(rgba({pr}, 0.045) 1px, transparent 1px),
          linear-gradient(90deg, rgba({pr}, 0.045) 1px, transparent 1px),
          {th["bg"]};
        background-size: 100% 100%, 100% 100%, 100% 100%, 84px 84px, 84px 84px, 100% 100%;
      }}
      .wm {{
        position: absolute; right: -30px; top: 210px; font-size: 360px; font-weight: 900;
        color: rgba({pr}, 0.08); letter-spacing: -0.05em; line-height: 0.9; pointer-events: none; z-index: 1;
      }}
      .accent-bar {{ position: absolute; left: 72px; top: 264px; width: 10px; height: 390px; border-radius: 99px; background: linear-gradient(180deg, {p}, {s}); box-shadow: 0 0 28px rgba({pr}, 0.55); z-index: 5; }}
      .mast {{ position: absolute; left: 72px; right: 72px; top: 72px; display: flex; justify-content: space-between; align-items: center; padding-bottom: 24px; border-bottom: 2px solid rgba({pr}, 0.35); z-index: 10; }}
      .mast-l {{ display: flex; align-items: center; gap: 14px; font-size: 28px; font-weight: 900; letter-spacing: 0.12em; color: {p}; }}
      .dot {{ width: 14px; height: 14px; border-radius: 50%; background: {s}; box-shadow: 0 0 14px {s}; }}
      .mast-r {{ font-size: 26px; font-weight: 800; color: #94A3B8; letter-spacing: 0.08em; }}
      .hero {{ position: absolute; left: 112px; right: 72px; top: 256px; z-index: 10; }}
      .kicker {{ display: inline-block; padding: 10px 22px; border-radius: 10px; background: rgba({sr}, 0.16); border: 1.5px solid {s}; color: {s}; font-size: 28px; font-weight: 900; margin-bottom: 34px; letter-spacing: 0.06em; }}
      .l1 {{ font-size: 116px; font-weight: 900; line-height: 1.08; color: #F8FAFC; }}
      .l1 span {{ color: {p}; text-shadow: 0 0 40px rgba({pr}, 0.55); }}
      .l2 {{ font-size: 92px; font-weight: 900; line-height: 1.12; color: #F8FAFC; margin-top: 10px; white-space: nowrap; }}
      .l2 span {{ color: {s}; text-shadow: 0 0 38px rgba({sr}, 0.48); }}
      .l3 {{ margin-top: 38px; font-size: 42px; font-weight: 800; line-height: 1.35; color: #E2E8F0; max-width: 820px; }}
      .float-card {{
        position: absolute; left: 72px; right: 72px; top: 880px; padding: 40px 44px; border-radius: 34px;
        background: {th["card_bg"]}; border: 2px solid rgba({pr}, 0.44);
        box-shadow: 0 30px 76px rgba(0,0,0,0.62), inset 0 0 48px rgba({pr}, 0.08);
        display: grid; grid-template-columns: 1fr 2px 1fr; gap: 36px; align-items: center; z-index: 10;
      }}
      .fc-div {{ height: 140px; background: linear-gradient(180deg, transparent, rgba({pr}, 0.55), transparent); }}
      .fc-tag {{ font-size: 24px; font-weight: 800; color: #94A3B8; margin-bottom: 10px; letter-spacing: 0.06em; }}
      .fc-old {{ font-size: 42px; font-weight: 900; color: {d}; text-decoration: line-through; }}
      .fc-new {{ font-size: 46px; font-weight: 900; color: {s}; text-shadow: 0 0 26px rgba({sr}, 0.35); }}
      .fc-sub {{ font-size: 26px; font-weight: 700; color: #CBD5E1; margin-top: 8px; }}
      .bottom-row {{ position: absolute; left: 72px; right: 72px; bottom: 72px; display: flex; justify-content: space-between; align-items: center; z-index: 10; }}
      .bottom-chips {{ display: flex; gap: 16px; }}
      .chip {{ padding: 14px 24px; border-radius: 16px; background: {th["card_bg"]}; border: 1.5px solid rgba({pr}, 0.40); font-size: 27px; font-weight: 800; color: #E2E8F0; white-space: nowrap; }}
      .chip b {{ color: {p}; }}
      .issue-no {{ font-size: 26px; font-weight: 900; color: #64748B; letter-spacing: 0.14em; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="cover_3x4" data-no-timeline data-duration="1" data-width="1080" data-height="1440">
      <div class="bg" data-layout-allow-overflow></div>
      <div class="wm">{wm_text}</div>
      <div class="accent-bar"></div>
      <div class="mast">
        <div class="mast-l"><span class="dot"></span><span>{html.escape(cv["badge"])}</span></div>
        <div class="mast-r">TECH BRIEF</div>
      </div>
      <div class="hero">
        <div class="kicker">★ {html.escape(cv["right_core"])}</div>
        <div class="l1"><span>{html.escape(cv["line1_accent"])}</span>{html.escape(cv["line1_rest"])}</div>
        <div class="l2">{html.escape(cv["line2_prefix"])}<span>{html.escape(cv["line2_accent"])}</span></div>
        <div class="l3">{line3_txt}</div>
      </div>
      <div class="float-card">
        <div>
          <div class="fc-tag">PAST · {html.escape(cv["left_title"])}</div>
          <div class="fc-old">{html.escape(cv["left_pill"])}</div>
        </div>
        <div class="fc-div"></div>
        <div>
          <div class="fc-tag" style="color:{p};">NOW · {html.escape(cv["right_title"])}</div>
          <div class="fc-new">{html.escape(cv["right_pill"])}</div>
          <div class="fc-sub">{html.escape(cv.get("right_core_sub", "NEXT GEN"))}</div>
        </div>
      </div>
      <div class="bottom-row">
        <div class="bottom-chips">
{chips_html}
        </div>
        <div class="issue-no">03 / 04</div>
      </div>
    </div>
  </body>
</html>
"""

    if style == "bento_cards":
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1440, initial-scale=1.0" />
    <title>Cover 3:4 Bento</title>
    <style>
      {FONT_FACE}
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body {{ width: 1080px; height: 1440px; overflow: hidden; background: {th["bg"]}; font-family: 'NotoSansSC', sans-serif; }}
      #root {{ position: relative; width: 1080px; height: 1440px; overflow: hidden; color: #F8FAFC; }}
      .bg {{
        position: absolute; inset: 0;
        background:
          {vignette_css},
          radial-gradient(circle at 22% 72%, rgba({pr}, 0.28) 0%, transparent 50%),
          radial-gradient(circle at 80% 30%, rgba({sr}, 0.22) 0%, transparent 48%),
          linear-gradient(rgba({pr}, 0.045) 1px, transparent 1px),
          linear-gradient(90deg, rgba({pr}, 0.045) 1px, transparent 1px),
          {th["bg"]};
        background-size: 100% 100%, 100% 100%, 100% 100%, 60px 60px, 60px 60px, 100% 100%;
      }}
      .wrap {{ position: absolute; left: 60px; right: 60px; top: 68px; bottom: 68px; display: flex; flex-direction: column; justify-content: space-between; z-index: 10; }}
      .head {{ text-align: center; }}
      .pill {{ display: inline-flex; align-items: center; gap: 12px; padding: 12px 28px; border-radius: 999px; background: {th["card_bg"]}; border: 2px solid rgba({pr}, 0.55); color: {p}; font-size: 27px; font-weight: 800; letter-spacing: 0.08em; margin-bottom: 26px; }}
      .dot {{ width: 12px; height: 12px; border-radius: 50%; background: {s}; box-shadow: 0 0 12px {s}; }}
      .h1 {{ font-size: 108px; font-weight: 900; line-height: 1.08; text-shadow: 0 14px 34px rgba(0,0,0,0.65); }}
      .h1 span {{ color: {p}; text-shadow: 0 0 40px rgba({pr}, 0.52); }}
      .h2 {{ font-size: 98px; font-weight: 900; line-height: 1.12; margin-top: 6px; }}
      .h2 span {{ color: {s}; text-shadow: 0 0 40px rgba({sr}, 0.45); }}
      .bento {{ display: grid; grid-template-columns: 1.12fr 1fr; grid-template-rows: 270px 270px; gap: 24px; margin: 10px 0; }}
      .b-card {{
        border-radius: 32px; background: {th["card_bg"]}; border: 2px solid rgba({pr}, 0.32);
        padding: 34px 32px; box-shadow: 0 24px 60px rgba(0,0,0,0.55); position: relative; overflow: hidden;
        display: flex; flex-direction: column; justify-content: space-between;
      }}
      .b-main {{ grid-row: 1 / 3; border-color: rgba({sr}, 0.55); background: linear-gradient(160deg, rgba({pr}, 0.14), rgba({sr}, 0.08), {th["bg"]}); }}
      .b-danger {{ border-color: rgba({dr}, 0.45); background: linear-gradient(160deg, rgba({dr}, 0.14), {th["bg"]}); }}
      .b-kicker {{ font-size: 24px; font-weight: 900; letter-spacing: 0.08em; color: {p}; }}
      .b-big {{ font-size: 112px; font-weight: 900; color: {s}; line-height: 1.02; text-shadow: 0 0 36px rgba({sr}, 0.42); }}
      .b-label {{ font-size: 36px; font-weight: 900; color: #F8FAFC; line-height: 1.25; }}
      .b-sub {{ font-size: 25px; font-weight: 700; color: #CBD5E1; }}
      .b-val-d {{ font-size: 38px; font-weight: 900; color: {d}; text-decoration: line-through; white-space: nowrap; }}
      .b-val-p {{ font-size: 38px; font-weight: 900; color: {p}; white-space: nowrap; }}
      .b-mini-chips {{ display: flex; flex-wrap: wrap; gap: 12px; }}
      .mini {{ padding: 8px 18px; border-radius: 12px; background: rgba({pr}, 0.16); border: 1px solid rgba({pr}, 0.45); color: #F1F5F9; font-size: 24px; font-weight: 800; }}
      .bottom-chips {{ display: flex; gap: 18px; justify-content: center; }}
      .chip {{ padding: 15px 28px; border-radius: 18px; background: {th["card_bg"]}; border: 1.5px solid rgba({pr}, 0.40); font-size: 28px; font-weight: 800; color: #E2E8F0; white-space: nowrap; }}
      .chip b {{ color: {p}; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="cover_3x4" data-no-timeline data-duration="1" data-width="1080" data-height="1440">
      <div class="bg" data-layout-allow-overflow></div>
      <div class="wrap">
        <div class="head">
          <div class="pill"><span class="dot"></span><span>{html.escape(cv["badge"])}</span></div>
          <div class="h1"><span>{html.escape(cv["line1_accent"])}</span>{html.escape(cv["line1_rest"])}</div>
          <div class="h2">{html.escape(cv["line2_prefix"])}<span>{html.escape(cv["line2_accent"])}</span></div>
        </div>
        <div class="bento">
          <div class="b-card b-main">
            <div class="b-kicker" style="color:{s};">★ {html.escape(cv["right_core"])}</div>
            <div>
              <div class="b-big">{html.escape(chips[1][1] if len(chips) > 1 else "NEW")}</div>
              <div class="b-label" style="margin-top:16px;">{html.escape(cv["sub_accent"])}</div>
              <div class="b-sub" style="margin-top:10px;">{html.escape(cv["sub_suffix"].lstrip("：:"))}</div>
            </div>
            <div class="b-mini-chips">
              <span class="mini">{html.escape(r_in[0])}</span>
              <span class="mini">{html.escape(r_in[1])}</span>
            </div>
          </div>
          <div class="b-card b-danger">
            <div class="b-kicker" style="color:{d};">BEFORE · 旧瓶颈</div>
            <div class="b-val-d">{html.escape(cv["left_pill"])}</div>
            <div class="b-sub">{html.escape(cv["left_title"])}</div>
          </div>
          <div class="b-card">
            <div class="b-kicker">AFTER · 新方案</div>
            <div class="b-val-p">{html.escape(cv["right_pill"])}</div>
            <div class="b-sub">{html.escape(cv["right_title"])}</div>
          </div>
        </div>
        <div class="bottom-chips">
{chips_html}
        </div>
      </div>
    </div>
  </body>
</html>
"""

    if style == "spotlight_ring":
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1440, initial-scale=1.0" />
    <title>Cover 3:4 Spotlight</title>
    <style>
      {FONT_FACE}
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body {{ width: 1080px; height: 1440px; overflow: hidden; background: {th["bg"]}; font-family: 'NotoSansSC', sans-serif; }}
      #root {{ position: relative; width: 1080px; height: 1440px; overflow: hidden; color: #F8FAFC; }}
      .bg {{
        position: absolute; inset: 0;
        background:
          {vignette_css},
          radial-gradient(circle at 50% 60%, rgba({pr}, 0.36) 0%, rgba({sr}, 0.14) 30%, transparent 62%),
          linear-gradient(rgba({pr}, 0.04) 1px, transparent 1px),
          linear-gradient(90deg, rgba({pr}, 0.04) 1px, transparent 1px),
          {th["bg"]};
        background-size: 100% 100%, 100% 100%, 68px 68px, 68px 68px, 100% 100%;
      }}
      .wrap {{ position: absolute; left: 60px; right: 60px; top: 68px; bottom: 68px; display: flex; flex-direction: column; align-items: center; justify-content: space-between; z-index: 10; }}
      .pill {{ display: inline-flex; align-items: center; gap: 12px; padding: 12px 28px; border-radius: 999px; background: {th["card_bg"]}; border: 2px solid rgba({pr}, 0.58); color: {p}; font-size: 27px; font-weight: 800; letter-spacing: 0.08em; }}
      .dot {{ width: 12px; height: 12px; border-radius: 50%; background: {s}; box-shadow: 0 0 12px {s}; }}
      .head {{ text-align: center; }}
      .h1 {{ font-size: 112px; font-weight: 900; line-height: 1.06; text-shadow: 0 16px 40px rgba(0,0,0,0.7); }}
      .h1 span {{ color: {p}; text-shadow: 0 0 44px rgba({pr}, 0.58); }}
      .h2 {{ font-size: 102px; font-weight: 900; line-height: 1.12; margin-top: 4px; }}
      .h2 span {{ color: {s}; text-shadow: 0 0 44px rgba({sr}, 0.48); }}
      .ring-stage {{ position: relative; width: 960px; height: 610px; display: flex; align-items: center; justify-content: center; }}
      .core-badge {{
        position: relative; z-index: 8; padding: 38px 54px; border-radius: 36px; text-align: center;
        background: {th["bg"]}; border: 3px solid {s}; box-shadow: 0 0 60px rgba({sr}, 0.36), 0 0 110px rgba({pr}, 0.25);
      }}
      .core-title {{ font-size: 56px; font-weight: 900; color: #F8FAFC; }}
      .core-sub {{ font-size: 30px; font-weight: 800; color: {s}; margin-top: 10px; }}
      .orbit-pill {{
        position: absolute; padding: 14px 26px; border-radius: 18px; background: {th["card_bg"]};
        border: 2px solid rgba({pr}, 0.55); font-size: 28px; font-weight: 800; color: #F1F5F9; z-index: 10;
        box-shadow: 0 16px 36px rgba(0,0,0,0.55); white-space: nowrap;
      }}
      .bottom-chips {{ display: flex; gap: 18px; justify-content: center; }}
      .chip {{ padding: 15px 28px; border-radius: 18px; background: {th["card_bg"]}; border: 1.5px solid rgba({pr}, 0.42); font-size: 28px; font-weight: 800; color: #E2E8F0; white-space: nowrap; }}
      .chip b {{ color: {p}; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="cover_3x4" data-no-timeline data-duration="1" data-width="1080" data-height="1440">
      <div class="bg" data-layout-allow-overflow></div>
      <div class="wrap">
        <div class="pill"><span class="dot"></span><span>{html.escape(cv["badge"])}</span></div>
        <div class="head">
          <div class="h1"><span>{html.escape(cv["line1_accent"])}</span>{html.escape(cv["line1_rest"])}</div>
          <div class="h2">{html.escape(cv["line2_prefix"])}<span>{html.escape(cv["line2_accent"])}</span></div>
        </div>
        <div class="ring-stage">
          <svg viewBox="0 0 960 610" style="position:absolute; inset:0; width:960px; height:610px; z-index:2;">
            <circle cx="480" cy="305" r="278" fill="none" stroke="rgba({pr},0.22)" stroke-width="2.5" stroke-dasharray="12 14" />
            <circle cx="480" cy="305" r="222" fill="none" stroke="rgba({sr},0.34)" stroke-width="3.5" stroke-dasharray="44 18" />
            <circle cx="480" cy="305" r="168" fill="rgba({pr},0.08)" stroke="{p}" stroke-width="2.5" />
            <circle cx="702" cy="305" r="12" fill="{s}" />
            <circle cx="258" cy="305" r="10" fill="{p}" />
          </svg>
          <div class="core-badge">
            <div class="core-title">{html.escape(cv["right_core"])}</div>
            <div class="core-sub">{html.escape(cv["right_pill"])}</div>
          </div>
          <div class="orbit-pill" style="left: 16px; top: 54px; border-color: {d}; color: {ds};">✕ {html.escape(cv["left_pill"])}</div>
          <div class="orbit-pill" style="right: 16px; top: 54px;">● {html.escape(r_in[0])}</div>
          <div class="orbit-pill" style="left: 16px; bottom: 54px;">● {html.escape(r_in[1])}</div>
          <div class="orbit-pill" style="right: 16px; bottom: 54px; border-color: {s}; color: {s};">★ {html.escape(cv["sub_accent"])}</div>
        </div>
        <div class="bottom-chips">
{chips_html}
        </div>
      </div>
    </div>
  </body>
</html>
"""

    # Default: split_vs
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1440, initial-scale=1.0" />
    <title>Cover 3:4</title>
    <style>
      {FONT_FACE}
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body {{ width: 1080px; height: 1440px; overflow: hidden; background: {th["bg"]}; font-family: 'NotoSansSC', sans-serif; }}
      #root {{ position: relative; width: 1080px; height: 1440px; overflow: hidden; color: #F8FAFC; }}
      .bg {{
        position: absolute; inset: 0;
        background:
          radial-gradient(circle at 18% 22%, rgba({dr}, 0.25) 0%, rgba(0, 0, 0, 0) 48%),
          radial-gradient(circle at 82% 52%, rgba({pr}, 0.28) 0%, rgba(0, 0, 0, 0) 52%),
          radial-gradient(circle at 50% 85%, rgba({sr}, 0.18) 0%, rgba(0, 0, 0, 0) 46%),
          linear-gradient(rgba({pr}, 0.055) 1px, transparent 1px),
          linear-gradient(90deg, rgba({pr}, 0.055) 1px, transparent 1px),
          {th["bg"]};
        background-size: 100% 100%, 100% 100%, 100% 100%, 64px 64px, 64px 64px, 100% 100%;
      }}
      .safe {{ position: absolute; left: 60px; right: 60px; top: 64px; bottom: 64px; display: flex; flex-direction: column; align-items: center; justify-content: space-between; z-index: 10; }}
      .top-pill {{ display: inline-flex; align-items: center; gap: 12px; padding: 12px 28px; border-radius: 999px; background: {th["card_bg"]}; border: 2px solid rgba({pr}, 0.60); color: {p}; font-size: 28px; font-weight: 800; letter-spacing: 0.08em; box-shadow: 0 0 32px rgba({pr}, 0.24); }}
      .dot {{ width: 13px; height: 13px; border-radius: 50%; background: {s}; box-shadow: 0 0 14px {s}; }}
      .hero-head {{ text-align: center; }}
      .h1-top {{ font-size: 110px; font-weight: 900; line-height: 1.06; color: #F8FAFC; text-shadow: 0 14px 36px rgba(0,0,0,0.65); }}
      .h1-top span {{ color: {p}; text-shadow: 0 0 42px rgba({pr}, 0.55); }}
      .h1-bot {{ font-size: 98px; font-weight: 900; line-height: 1.12; color: #F8FAFC; margin-top: 4px; text-shadow: 0 14px 36px rgba(0,0,0,0.65); }}
      .h1-bot span {{ color: {s}; text-shadow: 0 0 42px rgba({sr}, 0.45); }}
      .sub-pill {{ margin-top: 22px; display: inline-block; padding: 14px 34px; border-radius: 20px; background: {th["card_bg"]}; border: 2px solid rgba({sr}, 0.55); font-size: 32px; font-weight: 800; color: #F1F5F9; }}
      .sub-pill b {{ color: {s}; }}
      .visual-split {{ position: relative; width: 960px; height: 590px; border-radius: 34px; background: {th["card_bg"]}; border: 2px solid rgba({pr}, 0.34); box-shadow: 0 28px 70px rgba(0,0,0,0.65); overflow: hidden; }}
      .bottom-chips {{ display: flex; gap: 18px; justify-content: center; }}
      .chip {{ padding: 15px 26px; border-radius: 18px; background: {th["card_bg"]}; border: 1.5px solid rgba({pr}, 0.38); font-size: 28px; font-weight: 800; color: #E2E8F0; white-space: nowrap; }}
      .chip b {{ color: {p}; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="cover_3x4" data-no-timeline data-duration="1" data-width="1080" data-height="1440">
      <div class="bg" data-layout-allow-overflow></div>
      <div class="safe">
        <div class="top-pill"><span class="dot"></span><span>{html.escape(cv["badge"])}</span></div>
        <div class="hero-head">
          <div class="h1-top"><span>{html.escape(cv["line1_accent"])}</span>{html.escape(cv["line1_rest"])}</div>
          <div class="h1-bot">{html.escape(cv["line2_prefix"])}<span>{html.escape(cv["line2_accent"])}</span></div>
          <div class="sub-pill">{html.escape(cv["sub_prefix"])}<b>{html.escape(cv["sub_accent"])}</b>{html.escape(cv["sub_suffix"])}</div>
        </div>
        <div class="visual-split">
          <svg viewBox="0 0 960 590" style="width:960px; height:590px;">
            <defs>
              <linearGradient id="div34" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="{d}" stop-opacity="0.2" /><stop offset="50%" stop-color="#F8FAFC" stop-opacity="0.85" /><stop offset="100%" stop-color="{p}" stop-opacity="0.2" /></linearGradient>
              <filter id="glow34"><feGaussianBlur stdDeviation="8" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
            </defs>
            <rect x="0" y="0" width="480" height="590" fill="rgba({dr},0.08)" />
            <text x="240" y="68" text-anchor="middle" fill="{d}" font-size="34" font-weight="900" font-family="NotoSansSC">{html.escape(cv["left_title"])}</text>
            <g fill="rgba({dr},0.18)" stroke="{d}" stroke-width="3">
              <rect x="64" y="132" width="144" height="92" rx="16" /><rect x="272" y="132" width="144" height="92" rx="16" />
              <rect x="64" y="274" width="144" height="92" rx="16" /><rect x="272" y="274" width="144" height="92" rx="16" />
            </g>
            <g stroke="{ds}" stroke-width="3" stroke-dasharray="8 8" opacity="0.75">
              <line x1="212" y1="178" x2="268" y2="178" /><line x1="212" y1="320" x2="268" y2="320" />
              <line x1="136" y1="228" x2="136" y2="270" /><line x1="344" y1="228" x2="344" y2="270" />
            </g>
            <text x="136" y="187" text-anchor="middle" fill="{ds}" font-size="25" font-weight="800" font-family="NotoSansSC">{html.escape(left_nodes[0])}</text>
            <text x="344" y="187" text-anchor="middle" fill="{ds}" font-size="25" font-weight="800" font-family="NotoSansSC">{html.escape(left_nodes[1])}</text>
            <text x="136" y="329" text-anchor="middle" fill="{ds}" font-size="25" font-weight="800" font-family="NotoSansSC">{html.escape(left_nodes[2])}</text>
            <text x="344" y="329" text-anchor="middle" fill="{ds}" font-size="25" font-weight="800" font-family="NotoSansSC">{html.escape(left_nodes[3])}</text>
            <rect x="86" y="492" width="308" height="56" rx="16" fill="rgba({dr},0.22)" stroke="{d}" stroke-width="2" />
            <text x="240" y="530" text-anchor="middle" fill="{ds}" font-size="27" font-weight="900" font-family="NotoSansSC">{html.escape(cv["left_pill"])}</text>
            <line x1="480" y1="28" x2="480" y2="562" stroke="url(#div34)" stroke-width="3" stroke-dasharray="10 8" />
            <circle cx="480" cy="295" r="40" fill="{th["bg"]}" stroke="#F8FAFC" stroke-width="3" />
            <text x="480" y="306" text-anchor="middle" fill="#F8FAFC" font-size="28" font-weight="900" font-family="NotoSansSC">VS</text>
            <rect x="480" y="0" width="480" height="590" fill="rgba({pr},0.08)" />
            <text x="720" y="68" text-anchor="middle" fill="{p}" font-size="34" font-weight="900" font-family="NotoSansSC">{html.escape(cv["right_title"])}</text>
            <path d="M554 182 Q606 118 646 238" fill="none" stroke="{p}" stroke-width="7" filter="url(#glow34)" stroke-linecap="round" />
            <path d="M886 182 Q834 118 794 238" fill="none" stroke="{s}" stroke-width="7" filter="url(#glow34)" stroke-linecap="round" />
            <polygon points="720,204 826,244 826,326 720,366 614,326 614,244" fill="{th["bg"]}" stroke="{p}" stroke-width="4" filter="url(#glow34)" />
            <text x="720" y="284" text-anchor="middle" fill="{p}" font-size="32" font-weight="900" font-family="NotoSansSC">{html.escape(cv["right_core"])}</text>
            <text x="720" y="320" text-anchor="middle" fill="{s}" font-size="19" font-weight="800" font-family="NotoSansSC">{html.escape(cv.get("right_core_sub", "ACTIVE ENGINE"))}</text>
            <path d="M720 370 L720 462" fill="none" stroke="{s}" stroke-width="7" filter="url(#glow34)" stroke-linecap="round" />
            <circle cx="562" cy="176" r="13" fill="{p}" filter="url(#glow34)" /><text x="582" y="142" text-anchor="middle" fill="#F1F5F9" font-size="24" font-weight="800" font-family="NotoSansSC">{html.escape(r_in[0])}</text>
            <circle cx="878" cy="176" r="13" fill="{s}" filter="url(#glow34)" /><text x="858" y="142" text-anchor="middle" fill="#F1F5F9" font-size="24" font-weight="800" font-family="NotoSansSC">{html.escape(r_in[1])}</text>
            <rect x="566" y="492" width="308" height="56" rx="16" fill="rgba({sr},0.20)" stroke="{s}" stroke-width="2" />
            <text x="720" y="530" text-anchor="middle" fill="{s}" font-size="27" font-weight="900" font-family="NotoSansSC">{html.escape(cv["right_pill"])}</text>
          </svg>
        </div>
        <div class="bottom-chips">
{chips_html}
        </div>
      </div>
    </div>
  </body>
</html>
"""


def resolve_bgm_path(bgm_arg: str | None) -> pathlib.Path | None:
    if not bgm_arg or bgm_arg.lower() == "none":
        return None
    bgm_dir = FACTORY_ROOT / "assets" / "bgm"
    bgm_dir.mkdir(parents=True, exist_ok=True)
    if bgm_arg.lower() == "auto":
        exts = {".mp3", ".wav", ".m4a", ".flac", ".ogg"}
        files = sorted([p for p in bgm_dir.iterdir() if p.is_file() and p.suffix.lower() in exts])
        if not files:
            return None
        preferred = [p for p in files if re.search(r"we.*never|初见", p.name, re.IGNORECASE)]
        return preferred[0] if preferred else files[0]
    p = pathlib.Path(bgm_arg)
    return p if p.is_file() else None


def post_process_video(
    src_mp4: pathlib.Path,
    speed: float = 1.0,
    bgm_path: pathlib.Path | None = None,
    bgm_volume: float = 0.30,
) -> pathlib.Path:
    if not src_mp4.is_file():
        raise FileNotFoundError(f"Video not found for post-process: {src_mp4}")
    if abs(speed - 1.0) < 1e-3 and bgm_path is None:
        return src_mp4

    orig_dur = probe_duration(src_mp4)
    new_dur = max(0.5, orig_dur / speed)
    tmp_out = src_mp4.with_name(src_mp4.stem + "_master_tmp.mp4")

    cmd = ["ffmpeg", "-y", "-i", str(src_mp4)]
    if bgm_path is not None:
        fade_out_start = max(0.5, new_dur - 1.5)
        cmd.extend(["-stream_loop", "-1", "-i", str(bgm_path)])
        af = (
            f"[0:a]atempo={speed:.4f}[vo];"
            f"[1:a]volume={bgm_volume:.3f},afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_start:.2f}:d=1.5[bgm];"
            f"[vo][bgm]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-14:TP=-1.2:LRA=9[aout]"
        )
        cmd.extend([
            "-filter_complex",
            f"[0:v]setpts=PTS/{speed:.4f}[vout];{af}",
            "-map", "[vout]",
            "-map", "[aout]",
        ])
        print(f"[POST] speed={speed}x | BGM={bgm_path.name} (vol={int(bgm_volume * 100)}%) | {orig_dur:.2f}s -> {new_dur:.2f}s")
    else:
        cmd.extend([
            "-filter:v", f"setpts=PTS/{speed:.4f}",
            "-filter:a", f"atempo={speed:.4f},loudnorm=I=-14:TP=-1.2:LRA=9",
        ])
        print(f"[POST] speed={speed}x | no BGM | {orig_dur:.2f}s -> {new_dur:.2f}s")

    cmd.extend([
        "-r", "30",
        "-c:v", "libx264",
        "-crf", "18",
        "-preset", "medium",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        str(tmp_out),
    ])
    subprocess.run(cmd, check=True)
    shutil.move(str(tmp_out), str(src_mp4))
    final_dur = probe_duration(src_mp4)
    print(f"[POST] Done: {src_mp4} | duration={final_dur:.2f}s | size={src_mp4.stat().st_size / (1024 * 1024):.2f} MB")
    return src_mp4


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("episode", help="Path to episode JSON config")
    parser.add_argument("--auto-select", action="store_true", help="Force smart selector on all slots")
    parser.add_argument("--cover-style", default=None, help="Override 3:4 cover layout preset")
    parser.add_argument("--no-history", action="store_true", help="Do not update state/usage_history.json")
    parser.add_argument("--reuse-audio", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--cover", action="store_true")
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--speed", type=float, default=1.0, help="Final playback speed multiplier (e.g. 1.1)")
    parser.add_argument("--bgm", default=None, help="BGM path, 'auto' (collects fresh CC0/Mixkit), 'fixed' (we_never), or 'none'")
    parser.add_argument("--bgm-volume", type=float, default=0.30, help="BGM volume ratio (0.0 - 1.0)")
    parser.add_argument("--bgm-mood", default="tech_electro", choices=("tech_electro", "editorial_chill", "cinematic_tension"))
    parser.add_argument("--bgm-source", default="auto", choices=("auto", "openverse", "shotcraft", "local"))
    parser.add_argument("--visual-mode", default="kinetic_2d", choices=("kinetic_2d", "classic"))
    parser.add_argument("--punch", default="explosive", choices=("explosive", "balanced"))
    parser.add_argument("--voice-mode", default="upgraded", choices=("upgraded", "classic"))
    parser.add_argument("--post-only", action="store_true", help="Only apply speed/BGM mastering to existing MP4")
    parser.add_argument("--scene-3d", "--prefer-3d", action="store_true", dest="scene_3d", help="Enable Sculta 3D architectural stage backdrop support (plus optional Tripo C-end hero.glb)")
    args = parser.parse_args()

    ep_path = pathlib.Path(args.episode).resolve()
    raw_ep = json.loads(ep_path.read_text(encoding="utf-8"))
    if "horizon" in json.dumps(raw_ep, ensure_ascii=False).lower():
        print("[ERROR] Episode JSON contains forbidden word 'Horizon'. Remove it first.", file=sys.stderr)
        sys.exit(2)

    slug = raw_ep["slug"]
    build_dir = FACTORY_ROOT / "builds" / slug
    out_dir = build_dir / "output"

    if args.post_only:
        dst_mp4 = out_dir / f"{slug}.mp4"
        bgm_path = resolve_bgm_path(args.bgm)
        if args.bgm and args.bgm.lower() != "none" and bgm_path is None:
            print(f"[POST] Note: No BGM file found in assets/bgm/ (arg={args.bgm}); applying speed={args.speed}x only.")
        post_process_video(dst_mp4, speed=args.speed, bgm_path=bgm_path, bgm_volume=args.bgm_volume)
        return

    ep, report = motion_selector.select_for_episode(raw_ep, force_auto=args.auto_select)
    if args.cover_style:
        ep["cover_style"] = args.cover_style
    motion_selector.print_report(report)

    theme_name = ep.get("theme", "cyber_cyan")
    th = THEMES.get(theme_name, THEMES["cyber_cyan"])
    bg_motion = ep.get("bg_motion", "grid_drift")
    cap_style = ep.get("caption_style", "spring_pop")
    cover_style = ep.get("cover_style", "split_vs")
    fx_preset = ep.get("fx_preset", "kinetic_slam")

    comp_dir, cover_dir = build_dir / "compositions", build_dir / "cover_3x4"
    for d in (comp_dir, out_dir, build_dir / "assets" / "fonts", build_dir / "assets" / "js", build_dir / "assets" / "utils", build_dir / "assets" / "models", cover_dir / "assets" / "fonts"):
        d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SHARED_FONT, build_dir / "assets" / "fonts" / "NotoSansSC-VF.ttf")
    shutil.copy2(SHARED_GSAP, build_dir / "assets" / "js" / "gsap.min.js")
    for plugin_name in GSAP_PLUGINS:
        plugin_src = FACTORY_ROOT / "assets" / "js" / plugin_name
        if plugin_src.is_file():
            shutil.copy2(plugin_src, build_dir / "assets" / "js" / plugin_name)
    for js_extra in ("three.module.min.js", "GLTFLoader.js"):
        src_extra = FACTORY_ROOT / "assets" / "js" / js_extra
        if src_extra.is_file():
            shutil.copy2(src_extra, build_dir / "assets" / "js" / js_extra)
    proc_js_src = FACTORY_ROOT / "assets" / "js" / "procedural_animations.js"
    if proc_js_src.is_file():
        proc_js = proc_js_src.read_text(encoding="utf-8")
        if "function mount(" in proc_js:
            proc_js = (
                proc_js.split("function mount(", 1)[0]
                + "  global.ProceduralAnimations = {\n"
                + "    list() { return Object.keys(RENDERERS); },\n"
                + "    renderFrame,\n"
                + "  };\n"
                + "})(typeof window !== \"undefined\" ? window : globalThis);\n"
            )
        (build_dir / "assets" / "js" / "procedural_animations.js").write_text(proc_js, encoding="utf-8")
    css_motion_src = FACTORY_ROOT / "assets" / "css" / "explainer_motions.css"
    if css_motion_src.is_file():
        css_dst = build_dir / "assets" / "css"
        css_dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(css_motion_src, css_dst / "explainer_motions.css")
    bgu_src = FACTORY_ROOT / "assets" / "js" / "BufferGeometryUtils.js"
    if bgu_src.is_file():
        shutil.copy2(bgu_src, build_dir / "assets" / "utils" / "BufferGeometryUtils.js")
    models_dst = build_dir / "assets" / "models"
    for old_glb in models_dst.glob("*.glb"):
        old_glb.unlink()
    models_src = FACTORY_ROOT / "assets" / "models"
    if models_src.is_dir():
        for glb in models_src.glob("stage_*.glb"):
            shutil.copy2(glb, models_dst / glb.name)
    hero_dir = models_src / "hero"
    has_hero_glb = False
    if hero_dir.is_dir():
        hero_glbs = sorted(hero_dir.glob("*.glb"), key=lambda x: x.stat().st_mtime, reverse=True)
        if hero_glbs:
            shutil.copy2(hero_glbs[0], models_dst / "hero.glb")
            has_hero_glb = True
    shutil.copy2(SHARED_FONT, cover_dir / "assets" / "fonts" / "NotoSansSC-VF.ttf")

    cov_cfg = ep.get("cover_3x4") or ep.get("cover_9x16")
    is_kinetic = (args.visual_mode == "kinetic_2d" and not args.scene_3d)

    if is_kinetic:
        bgm_meta = None
        bgm_path = None
        bgm_arg = (args.bgm or "auto").strip()
        if bgm_arg.lower() == "none":
            bgm_meta = None
        elif bgm_arg.lower() == "fixed":
            bgm_path = resolve_bgm_path("auto")
            if bgm_path:
                bgm_meta = {"source": "local-fixed", "title": bgm_path.stem, "creator": "local", "license": "LOCAL", "local_path": str(bgm_path)}
        elif bgm_arg.lower() == "auto":
            if args.bgm_source == "local":
                bgm_path = resolve_bgm_path("auto")
                if bgm_path:
                    bgm_meta = {"source": "local", "title": bgm_path.stem, "creator": "local", "license": "LOCAL", "local_path": str(bgm_path)}
            else:
                bgm_meta = bgm_collector.collect_bgm(
                    mood=args.bgm_mood,
                    min_dur_sec=38.0,
                    allow_online=(args.bgm_source in ("auto", "openverse")),
                    prefer_fresh=True,
                    source=args.bgm_source,
                )
                bgm_path = pathlib.Path(bgm_meta["local_path"])
        else:
            p = pathlib.Path(bgm_arg)
            if not p.is_file():
                p = FACTORY_ROOT / "assets" / "bgm" / bgm_arg
            if p.is_file():
                bgm_path = p
                bgm_meta = {"source": "custom", "title": p.stem, "creator": "user", "license": "LOCAL", "local_path": str(p)}

        beat_json = build_dir / "assets" / "audio" / "beat_data.json"
        beat_data = kinetic_engine.analyze_or_fallback_beats(bgm_path, beat_json, target_dur=58.0)
        if bgm_meta and bgm_meta.get("source") == "openverse":
            k_match = float(beat_data.get("winner", {}).get("kick_match_rate", 0.0))
            med_res = float(beat_data.get("grid_med_residual_ms", 99.0))
            if k_match < 0.45 or med_res > 25.0:
                print(f"[BGM ] Online track weak beat grid (match={k_match:.3f}, med_res={med_res:.1f}ms) -> fallback to shotcraft pack")
                bgm_meta = bgm_collector.collect_bgm(mood=args.bgm_mood, min_dur_sec=38.0, allow_online=False, source="shotcraft")
                bgm_path = pathlib.Path(bgm_meta["local_path"])
                beat_data = kinetic_engine.analyze_or_fallback_beats(bgm_path, beat_json, target_dur=58.0)

        timeline = kinetic_engine.stage_kinetic_audio(
            ep, build_dir, beat_data, bgm_meta,
            voice_mode=args.voice_mode,
            punch_level=args.punch,
            reuse_audio=args.reuse_audio,
        )
        (build_dir / "index.html").write_text(
            kinetic_engine.build_kinetic_index_html(ep, timeline, th, punch_level=args.punch),
            encoding="utf-8",
        )
        (cover_dir / "index.html").write_text(build_cover_3x4(cov_cfg, th, style=cover_style), encoding="utf-8")
        print(f"[BUILD] {slug} [KINETIC_2D/{args.punch}] | total={timeline['total_duration']}s | bpm={timeline['bpm']} | bgm='{timeline['bgm_title']}' | theme={theme_name} | cover={cover_style}")
    else:
        timeline = stage_audio(ep, build_dir, reuse_audio=args.reuse_audio)
        durs = {s["id"]: s["duration"] for s in timeline["scenes"]}
        (comp_dir / "s01_hook.html").write_text(build_s01(ep["s01"], durs["s01_hook"], th, bg_motion, fx_preset), encoding="utf-8")
        (comp_dir / "s02_pain.html").write_text(build_s02(ep["s02"], durs["s02_pain"], th, bg_motion, fx_preset), encoding="utf-8")
        (comp_dir / "s03_mech.html").write_text(build_s03(ep["s03"], durs["s03_mech"], th, bg_motion, fx_preset), encoding="utf-8")
        (comp_dir / "s04_compare.html").write_text(build_s04(ep["s04"], durs["s04_compare"], th, bg_motion, fx_preset), encoding="utf-8")
        (comp_dir / "s05_takeaway.html").write_text(build_s05(ep["s05"], durs["s05_takeaway"], th, bg_motion, fx_preset), encoding="utf-8")
        (comp_dir / "captions.html").write_text(build_captions(timeline, th, style=cap_style), encoding="utf-8")
        (build_dir / "index.html").write_text(build_index(ep, timeline, th, scene_3d=args.scene_3d, has_hero_glb=has_hero_glb), encoding="utf-8")
        (cover_dir / "index.html").write_text(build_cover_3x4(cov_cfg, th, style=cover_style), encoding="utf-8")
        print(f"[BUILD] {slug} [CLASSIC] | total={timeline['total_duration']}s | caps={len(timeline['captions'])} | theme={theme_name} | bg={bg_motion} | fx={fx_preset} | cover={cover_style} | presets=({ep['s01'].get('variant')},{ep['s02'].get('variant')},{ep['s03'].get('variant')},{ep['s04'].get('variant')},{ep['s05'].get('variant')},{cap_style})")

    if not args.no_history:
        motion_selector.record_usage(slug, ep)

    if args.check:
        print("[CHECK] Running hyperframes check --json ...")
        res = subprocess.run(_hf_cmd("check", "--json"), cwd=str(build_dir), capture_output=True, text=True, encoding="utf-8", errors="ignore")
        try:
            payload = json.loads(res.stdout)
            print(f"[CHECK] ok={payload.get('ok')}")
            for k in ("lint", "runtime", "layout", "motion", "contrast", "craft", "audio"):
                blk = payload.get(k, {})
                print(f"  {k}: errors={blk.get('errorCount', 0)} warnings={blk.get('warningCount', 0)}")
                for f in blk.get("findings", []):
                    if f.get("severity") in ("error", "warning") and f.get("code") != "outside_safe_zone":
                        print(f"    - [{f.get('severity')}] {f.get('code')} ({f.get('sourceFile')}): {f.get('message','')[:110]}")
        except Exception:
            print("[CHECK] raw tail:", res.stdout[-400:])

    if args.cover:
        tmp_cov = out_dir / "_tmp_cov"
        if tmp_cov.exists():
            shutil.rmtree(tmp_cov)
        subprocess.run(_hf_cmd("snapshot", "--at", "0", "--out", str(tmp_cov)), cwd=str(cover_dir), check=True)
        dst_cov = out_dir / f"{slug}_cover_3x4.png"
        shutil.copy2(tmp_cov / "frame-00-at-0s.png", dst_cov)
        shutil.rmtree(tmp_cov, ignore_errors=True)
        print(f"[COVER 3:4] Saved: {dst_cov} ({dst_cov.stat().st_size} bytes)")

    if args.render:
        dst_mp4 = out_dir / f"{slug}.mp4"
        if is_kinetic:
            raw_mp4 = out_dir / f"{slug}_raw.mp4"
            dst_nobgm = out_dir / f"{slug}_nobgm.mp4"
            print(f"[RENDER] Rendering kinetic 2D raw MP4 -> {raw_mp4} ...")
            subprocess.run(_hf_cmd("render", "--output", str(raw_mp4)), cwd=str(build_dir), check=True)
            kinetic_engine.master_kinetic_outputs(raw_mp4, timeline, dst_mp4, dst_nobgm, bgm_volume=args.bgm_volume)
            raw_mp4.unlink(missing_ok=True)
        else:
            print(f"[RENDER] Rendering {dst_mp4} ...")
            subprocess.run(_hf_cmd("render", "--output", str(dst_mp4)), cwd=str(build_dir), check=True)
            bgm_path = resolve_bgm_path(args.bgm)
            if abs(args.speed - 1.0) > 1e-3 or bgm_path is not None:
                post_process_video(dst_mp4, speed=args.speed, bgm_path=bgm_path, bgm_volume=args.bgm_volume)
        info = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_name,width,height,r_frame_rate,sample_rate,channels", "-of", "compact", str(dst_mp4)],
            text=True,
        ).strip()
        print("[FFPROBE]\n" + info)
        loud = subprocess.run(["ffmpeg", "-i", str(dst_mp4), "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
        for line in loud.stderr.splitlines():
            if any(k in line for k in ("input_i", "input_tp", "input_lra")):
                print(" ", line.strip())


if __name__ == "__main__":
    main()
