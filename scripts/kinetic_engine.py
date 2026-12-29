#!/usr/bin/env python3
"""Reusable Explosive Beat-Synced Full-Bleed 2D Motion Engine.

Transforms ANY standard 5-act episode JSON (s01..s05) + THEMES palette into a
zero-PPT, full-bleed 1080x1920 30fps kinetic explainer featuring:
  - Per-act expressive voiceover (zh-CN-YunjianNeural prosody + broadcast EQ/comp/de-ess)
  - Real beat-grid locking (scripts/beat_analyzer.py) or 120 BPM synthetic fallback
  - Full-bleed deterministic 2D <canvas> driven strictly by GSAP timeline proxy `t`:
      * s01: Dual live oscilloscope waveforms + sweeping bypass arc + ghost label
      * s02: Physical falling/rebounding traffic blocks hitting crimson wall + 12x4 heatmap
      * s03: 8x8 tile slicer -> flying circuit packets -> live Softmax/process curve -> zero-writeback laser
      * s04: Rolling numeric odometers + liquid-fill sheen bars + hand-drawn SVG highlighter loop
      * s05: Magazine curtain statement + 32-bar real BGM beat visualizer + attribution
  - Explosive beat-sync juice (punch_level="explosive"):
      * Radial shockwave ring ripples on strong kicks (kick >= 0.88)
      * Brief RGB chromatic split glitch strictly on the 3 signature beat drops (<=3 per R4)
      * Diagonal neon slash beams across the 4 distinct inter-scene transitions
  - Dual mastering: BGM + sidechaincompress auto-ducking (-14 LUFS) & No-BGM (VO+SFX)
"""

from __future__ import annotations

import html
import importlib.util
import json
import math
import pathlib
import random
import re
import shutil
import struct
import subprocess
import sys
import wave

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent

ACT_PROSODY = {
    "s01": {"rate": "+16%", "pitch": "+3Hz", "volume": "+4%"},
    "s02": {"rate": "+11%", "pitch": "-2Hz", "volume": "+2%"},
    "s03": {"rate": "+15%", "pitch": "+1Hz", "volume": "+4%"},
    "s04": {"rate": "+18%", "pitch": "+4Hz", "volume": "+6%"},
    "s05": {"rate": "+8%", "pitch": "-1Hz", "volume": "+2%"},
}

BGM_BASE_VOL = 0.60
SFX_VOL = 0.54


def _edge_tts_cmd(*args: str) -> list[str]:
    if shutil.which("edge-tts"):
        return ["edge-tts", *args]
    if shutil.which("uvx"):
        return ["uvx", "--from", "edge-tts", "edge-tts", *args]
    return [sys.executable, "-m", "edge_tts", *args]


def _probe_duration(path: pathlib.Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        text=True,
    ).strip()
    return float(out)


def _synthetic_beat_grid(target_dur: float = 55.0, bpm: float = 120.0) -> dict:
    t_step = 60.0 / bpm
    n_total = int((target_dur + 8.0) / t_step)
    beats = []
    for n in range(n_total):
        is_bar = (n % 4 == 0)
        is_half = (n % 2 == 0)
        beats.append({
            "rel_n": n,
            "rel_t": round(n * t_step, 4),
            "src_t": round(n * t_step, 4),
            "kick": 1.05 if is_bar else (0.78 if is_half else 0.42),
            "snare": 0.92 if n % 4 == 2 else 0.25,
            "hihat": 0.72,
            "rms": 0.28,
        })
    return {
        "file": "synthetic",
        "bpm": bpm,
        "T": round(t_step, 5),
        "t0": 0.0,
        "grid_max_residual_ms": 0.0,
        "grid_med_residual_ms": 0.0,
        "winner": {"mult": 1.0, "bpm": bpm, "T": round(t_step, 5), "on_off_kick_ratio": 1.8, "kick_match_rate": 1.0},
        "best_start_beat": 0,
        "best_start_sec": 0.0,
        "window_beats": beats,
    }


def analyze_or_fallback_beats(bgm_path: pathlib.Path | None, out_json: pathlib.Path, target_dur: float = 45.0) -> dict:
    if bgm_path is None or not bgm_path.is_file():
        data = _synthetic_beat_grid(target_dur=target_dur + 12.0, bpm=120.0)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return data

    analyzer = SCRIPT_DIR / "beat_analyzer.py"
    try:
        has_local_librosa = importlib.util.find_spec("librosa") is not None
        if has_local_librosa:
            cmd = [sys.executable, str(analyzer), str(bgm_path), "--out", str(out_json), "--target-dur", str(target_dur)]
        elif shutil.which("uv"):
            cmd = [
                "uv", "run", "--with", "numpy", "--with", "scipy", "--with", "librosa", "--python", "3.11",
                str(analyzer), str(bgm_path), "--out", str(out_json), "--target-dur", str(target_dur),
            ]
        else:
            raise RuntimeError("Neither librosa nor uv available")
        subprocess.run(cmd, check=True)
        return json.loads(out_json.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[BEAT] Analysis fallback to 120 BPM grid ({exc})")
        data = _synthetic_beat_grid(target_dur=target_dur + 12.0, bpm=120.0)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return data


def snap_to_strong_beat(beats: list[dict], min_t: float, max_window: float = 1.65) -> dict:
    cands = [b for b in beats if min_t <= b["rel_t"] <= min_t + max_window]
    if not cands:
        cands = [b for b in beats if b["rel_t"] >= min_t][:2]
    if not cands:
        return beats[-1]
    return max(cands, key=lambda b: b["kick"] * 1.15 + b["snare"] * 0.45 + (0.14 if b["rel_n"] % 2 == 0 else 0.0))


def _synthesize_beat_sfx(timeline: dict, audio_dir: pathlib.Path, punch_level: str = "explosive") -> pathlib.Path:
    sr = 48000
    total = float(timeline["total_duration"]) + 0.6
    n_samples = int(sr * total)
    buf = [0.0] * n_samples
    rng = random.Random(2026)
    boost = 1.18 if punch_level == "explosive" else 0.90

    def add_tone(t0: float, dur: float, sample_fn, gain: float = 0.28):
        i0 = max(0, int(t0 * sr))
        count = int(dur * sr)
        for k in range(count):
            idx = i0 + k
            if idx >= n_samples:
                break
            u = k / max(1, count - 1)
            buf[idx] += sample_fn(k / sr, u) * gain * boost

    def sub_hit(t0: float, g: float = 0.44):
        phase = 0.0
        def fn(dt, u):
            nonlocal phase
            freq = 128.0 * math.exp(-u * 2.5) + 34.0
            phase += 2.0 * math.pi * freq / sr
            return math.sin(phase) * math.sin(min(1.0, u / 0.025) * math.pi * 0.5) * math.exp(-u * 4.0)
        add_tone(t0, 0.58, fn, gain=g)

    def whoosh(t0: float, dur: float = 0.34):
        prev = 0.0
        def fn(dt, u):
            nonlocal prev
            n = rng.uniform(-1.0, 1.0)
            alpha = 0.05 + 0.32 * math.sin(u * math.pi)
            prev += alpha * (n - prev)
            return prev * (math.sin(u * math.pi) ** 1.7) * 1.85
        add_tone(t0, dur, fn, gain=0.28)

    def tick(t0: float, f0: float = 680.0):
        phase = 0.0
        def fn(dt, u):
            nonlocal phase
            freq = f0 * (1.0 - 0.45 * u)
            phase += 2.0 * math.pi * freq / sr
            return math.sin(phase) * min(1.0, u / 0.022) * math.exp(-u * 13.5)
        add_tone(t0, 0.13, fn, gain=0.24)

    def chime(t0: float, base_freq: float = 659.25):
        def fn(dt, u):
            env = math.exp(-u * 4.5) * min(1.0, u / 0.015)
            return (
                0.55 * math.sin(2 * math.pi * base_freq * dt)
                + 0.28 * math.sin(2 * math.pi * base_freq * 1.5 * dt)
                + 0.16 * math.sin(2 * math.pi * base_freq * 2.0 * dt)
            ) * env
        add_tone(t0, 0.72, fn, gain=0.20)

    def glitch(t0: float):
        def fn(dt, u):
            step = int(dt * 48)
            freq = 190 + (step * 179) % 720
            sq = 1.0 if math.sin(2 * math.pi * freq * dt) > 0 else -1.0
            return (0.48 * sq + 0.52 * rng.uniform(-0.6, 0.6)) * ((1.0 - u) ** 1.3)
        add_tone(t0, 0.20, fn, gain=0.19)

    def riser(t_end: float, dur: float = 0.62):
        t0 = max(0.0, t_end - dur)
        phase = 0.0
        def fn(dt, u):
            nonlocal phase
            freq = 130.0 * (4.1 ** u)
            phase += 2.0 * math.pi * freq / sr
            return math.sin(phase) * (u ** 1.8) * (1.0 - max(0.0, (u - 0.92) / 0.08))
        add_tone(t0, dur, fn, gain=0.19)

    s_map = {s["id"]: s for s in timeline["scenes"]}
    cues = 0
    # 3 signature slams (R4 <= 3)
    sub_hit(timeline["s1_res_beat"], 0.42); cues += 1
    sub_hit(s_map["s02"]["start"], 0.44); cues += 1
    sub_hit(s_map["s04"]["start"], 0.44); cues += 1
    whoosh(max(0.0, s_map["s02"]["start"] - 0.19)); cues += 1
    glitch(s_map["s02"]["start"] + 0.03); cues += 1
    riser(s_map["s03"]["start"], 0.62); cues += 1
    whoosh(max(0.0, s_map["s03"]["start"] - 0.18)); cues += 1
    riser(s_map["s04"]["start"], 0.58); cues += 1
    whoosh(max(0.0, s_map["s05"]["start"] - 0.19)); cues += 1
    for idx, bt in enumerate(timeline["s3_step_beats"]):
        tick(bt, 520.0 + idx * 140.0); cues += 1
    for idx, bt in enumerate(timeline["s4_kpi_beats"]):
        tick(bt, 560.0 + idx * 150.0); cues += 1
    if punch_level == "explosive":
        glitch(s_map["s04"]["start"] + 0.02); cues += 1
    chime(timeline["s4_eq_beat"], 659.25); cues += 1
    chime(s_map["s05"]["start"] + 0.05, 523.25); cues += 1
    chime(timeline["scenes"][-1]["end"] - 1.5, 587.33); cues += 1

    sfx_wav = audio_dir / "sfx_beatsync.wav"
    with wave.open(str(sfx_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for v in buf:
            frames.extend(struct.pack("<h", int(max(-0.98, min(0.98, v)) * 32767)))
        wf.writeframes(bytes(frames))
    print(f"[SFX ] Synthesized {cues} peak-aligned beat-synced SFX cues ({punch_level}) -> {sfx_wav.name}")
    return sfx_wav


def stage_kinetic_audio(
    ep: dict,
    build_dir: pathlib.Path,
    beat_data: dict,
    bgm_meta: dict | None,
    voice_mode: str = "upgraded",
    punch_level: str = "explosive",
    reuse_audio: bool = False,
) -> dict:
    audio_dir = build_dir / "assets" / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    beats = list(beat_data["window_beats"])
    t_step = float(beat_data.get("T") or 0.5)
    # Guarantee enough beat headroom even for longer 50-65s scripts
    while beats[-1]["rel_t"] < 85.0:
        last = beats[-1]
        beats.append({
            "rel_n": int(last["rel_n"]) + 1,
            "rel_t": round(float(last["rel_t"]) + t_step, 4),
            "src_t": round(float(last.get("src_t", last["rel_t"])) + t_step, 4),
            "kick": 0.92 if (int(last["rel_n"]) + 1) % 4 == 0 else 0.55,
            "snare": 0.72 if (int(last["rel_n"]) + 1) % 4 == 2 else 0.30,
            "hihat": 0.65,
            "rms": float(last.get("rms", 0.2)),
        })

    ep_voice = str(ep.get("voice") or "zh-CN-YunjianNeural")
    if voice_mode == "upgraded" and ep_voice in ("", "zh-CN-YunxiNeural"):
        active_voice = "zh-CN-YunjianNeural"
    else:
        active_voice = ep_voice

    raw_segs = []
    for sid in ("s01", "s02", "s03", "s04", "s05"):
        sc = ep[sid]
        p = ACT_PROSODY[sid] if voice_mode == "upgraded" else {"rate": str(ep.get("rate") or "+8%"), "pitch": "+0Hz", "volume": "+0%"}
        mp3 = audio_dir / f"{sid}_raw.mp3"
        wav = audio_dir / f"{sid}_vo.wav"
        if not (reuse_audio and mp3.exists()):
            cmd = _edge_tts_cmd(
                "--voice", active_voice,
                f"--rate={p['rate']}",
                f"--pitch={p['pitch']}",
                f"--volume={p['volume']}",
                "--text", str(sc["narration"]),
                "--write-media", str(mp3),
            )
            subprocess.run(cmd, check=True)
        if voice_mode == "upgraded":
            af = (
                "silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.04,"
                "highpass=f=85,"
                "equalizer=f=220:t=q:w=1.2:g=2.0,"
                "equalizer=f=3400:t=q:w=1.4:g=3.2,"
                "equalizer=f=7500:t=q:w=2.0:g=-2.5,"
                "acompressor=threshold=-18dB:ratio=3:attack=8:release=90:makeup=2.5dB,"
                "aresample=48000"
            )
        else:
            af = "silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.04,aresample=48000"
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(mp3), "-af", af, "-ac", "1", "-c:a", "pcm_s16le", str(wav)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        dur = _probe_duration(wav)
        raw_segs.append({"sid": sid, "sc": sc, "wav": wav, "dur": dur})
        print(f"[VO  ] {sid} ({active_voice} r={p['rate']} p={p['pitch']}): {dur:.3f}s")

    scenes_meta = []
    captions = []
    voice_placements = []
    cur_beat = beats[0]

    for i, item in enumerate(raw_segs):
        sid = item["sid"]
        sc = item["sc"]
        s_start = round(float(cur_beat["rel_t"]), 4)
        vo_offset = 0.06 if i == 0 else 0.12
        vo_start = round(s_start + vo_offset, 4)
        vo_end = vo_start + item["dur"]

        if i < len(raw_segs) - 1:
            next_beat = snap_to_strong_beat(beats, vo_end + 0.16, max_window=1.60)
            s_end = round(float(next_beat["rel_t"]), 4)
            cut_beat_info = next_beat
        else:
            end_beat = snap_to_strong_beat(beats, vo_end + 2.20, max_window=1.80)
            s_end = round(float(end_beat["rel_t"]), 4)
            cut_beat_info = end_beat

        s_dur = round(s_end - s_start, 4)
        scenes_meta.append({
            "id": sid,
            "start": s_start,
            "duration": s_dur,
            "end": s_end,
            "start_beat": int(cur_beat["rel_n"]),
            "start_kick": float(cur_beat["kick"]),
            "end_beat": int(cut_beat_info["rel_n"]),
            "vo_start": vo_start,
            "vo_dur": round(item["dur"], 4),
        })
        voice_placements.append((item["wav"], vo_start))

        caps = sc.get("captions") or []
        if caps:
            span = max(1.0, item["dur"] - 0.10)
            weights = [max(4, len(str(c[0]))) for c in caps]
            wsum = sum(weights)
            cc = vo_start + 0.02
            for j, cap in enumerate(caps):
                text = str(cap[0])
                hls = list(cap[1]) if len(cap) > 1 and isinstance(cap[1], (list, tuple)) else []
                col = str(cap[2]) if len(cap) > 2 else "cyan"
                cd = span * (weights[j] / wsum)
                captions.append({
                    "text": text,
                    "highlights": hls,
                    "color": col,
                    "start": round(cc, 3),
                    "duration": round(cd, 3),
                })
                cc += cd
        cur_beat = cut_beat_info

    total_dur = round(scenes_meta[-1]["end"], 4)

    sr = 48000
    n_total = int(math.ceil((total_dur + 0.30) * sr))
    vo_buf = [0.0] * n_total
    for wav_path, t_start in voice_placements:
        with wave.open(str(wav_path), "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            samples = struct.unpack(f"<{len(frames) // 2}h", frames)
        i0 = int(t_start * sr)
        for k, s in enumerate(samples):
            idx = i0 + k
            if idx < n_total:
                vo_buf[idx] += s / 32768.0

    vo_wav = audio_dir / "narration_master.wav"
    with wave.open(str(vo_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        out_bytes = bytearray()
        for v in vo_buf:
            out_bytes.extend(struct.pack("<h", int(max(-0.98, min(0.98, v)) * 32767)))
        wf.writeframes(bytes(out_bytes))

    vo_mp3 = audio_dir / "narration.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(vo_wav), "-c:a", "libmp3lame", "-b:a", "192k", str(vo_mp3)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    s1, s3, s4 = scenes_meta[0], scenes_meta[2], scenes_meta[3]
    s1_kicks = [b for b in beats if s1["start"] + 0.7 <= b["rel_t"] <= s1["end"] - 1.4]
    s1_res_beat = round(max(s1_kicks[:3], key=lambda b: b["kick"])["rel_t"], 4) if s1_kicks else round(s1["start"] + 1.0, 4)
    s1_arc_beat = round(s1_kicks[min(len(s1_kicks) - 1, 4)]["rel_t"], 4) if len(s1_kicks) > 4 else round(s1["start"] + 3.0, 4)

    s3_beats = [b for b in beats if s3["start"] + 0.6 <= b["rel_t"] <= s3["end"] - 0.8]
    s3_step_beats = [
        round(s3_beats[min(len(s3_beats) - 1, idx)]["rel_t"], 4)
        for idx in (1, max(2, len(s3_beats) // 3), max(3, (2 * len(s3_beats)) // 3))
    ] if s3_beats else [round(s3["start"] + 1.0, 4), round(s3["start"] + 2.4, 4), round(s3["start"] + 3.8, 4)]

    s4_beats = [b for b in beats if s4["start"] + 0.35 <= b["rel_t"] <= s4["end"] - 0.6]
    s4_kpi_beats = [
        round(s4_beats[min(len(s4_beats) - 1, idx)]["rel_t"], 4)
        for idx in (1, 3, 5)
    ] if s4_beats else [round(s4["start"] + 0.6, 4), round(s4["start"] + 1.8, 4), round(s4["start"] + 3.0, 4)]
    s4_eq_beat = round(s4_beats[min(len(s4_beats) - 1, 7)]["rel_t"], 4) if s4_beats else round(s4["start"] + 4.0, 4)

    timeline = {
        "total_duration": total_dur,
        "bpm": beat_data["bpm"],
        "beat_interval": beat_data["T"],
        "bgm_start_sec": beat_data.get("best_start_sec", 0.0),
        "bgm_start_beat": beat_data.get("best_start_beat", 0),
        "bgm_title": (bgm_meta or {}).get("title", "No BGM"),
        "bgm_creator": (bgm_meta or {}).get("creator", ""),
        "bgm_license": (bgm_meta or {}).get("license", "LOCAL"),
        "bgm_source": (bgm_meta or {}).get("source", "none"),
        "bgm_path": (bgm_meta or {}).get("local_path", ""),
        "voice": active_voice,
        "voice_mode": voice_mode,
        "punch_level": punch_level,
        "scenes": scenes_meta,
        "captions": captions,
        "s1_res_beat": s1_res_beat,
        "s1_arc_beat": s1_arc_beat,
        "s3_step_beats": s3_step_beats,
        "s4_kpi_beats": s4_kpi_beats,
        "s4_eq_beat": s4_eq_beat,
        "kick_pulses": [
            {"t": round(b["rel_t"], 4), "kick": float(b["kick"]), "snare": float(b["snare"]), "hihat": float(b["hihat"]), "rms": float(b["rms"])}
            for b in beats
            if 0.0 <= b["rel_t"] <= total_dur + 0.6
        ],
    }
    sfx_wav = _synthesize_beat_sfx(timeline, audio_dir, punch_level=punch_level)
    timeline["sfx_path"] = str(sfx_wav)
    timeline["vo_wav_path"] = str(vo_wav)
    (audio_dir / "timeline_data.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[PLAN] total={total_dur:.3f}s | BPM={beat_data['bpm']} | punch={punch_level} | bgm='{timeline['bgm_title']}'")
    return timeline


def _format_caption_html(text: str, highlights: list[str], color: str) -> str:
    esc = html.escape(text)
    cls = "hl-lime" if color == "lime" else ("hl-orange" if color == "orange" else "hl-cyan")
    for h in highlights:
        if h and html.escape(h) in esc:
            esc = esc.replace(html.escape(h), f'<span class="{cls}">{html.escape(h)}</span>', 1)
    return esc


def _sanitize_no_forbidden(text: str) -> str:
    return re.sub(r"horizon", "radar", text, flags=re.IGNORECASE)


def build_kinetic_index_html(ep: dict, timeline: dict, th: dict[str, str], punch_level: str = "explosive") -> str:
    total = timeline["total_duration"]
    s1, s2, s3, s4, s5 = ep["s01"], ep["s02"], ep["s03"], ep["s04"], ep["s05"]

    pri, sec, dng = th["primary"], th["secondary"], th["danger"]
    pr_rgb, sr_rgb, dr_rgb = th["primary_rgb"], th["secondary_rgb"], th["danger_rgb"]
    bg_dark, bg_rad = th["bg_dark"], th["bg_radial"]

    # Safe text extraction from any episode JSON schema
    s1_tags = list(s1.get("tags") or ["核心突破", "效率跃迁", "底层机制"])[:3]
    s1_ghost = _sanitize_no_forbidden(str(s1.get("winner_label") or "PRO"))[:6]
    s1_hero_val = _sanitize_no_forbidden(str(s4.get("banner_val") or s3.get("stat_from") or "UP"))[:8]

    lost_tags = list(s2.get("lost_tags") or ["瓶颈", "阻塞"])
    s2_block_labels = [str(x)[:4] for x in (lost_tags + [str(s2.get("funnel_neck") or "瓶颈")[:4], "等待", "阻塞"])][:5]

    s3_layers = list(s3.get("layers") or ["输入拆解", "核心处理", "高速输出"])[:3]
    s3_core = _sanitize_no_forbidden(str(s3.get("core_label") or s1.get("winner_label") or "CORE"))[:8]
    s3_out = _sanitize_no_forbidden(str(s3.get("output_label") or "高效输出"))[:12]

    cards = list(s4.get("cards") or [])
    while len(cards) < 3:
        cards.append({"title": "关键指标", "badge": "显著提升", "old_label": "旧版", "old_val": "基准", "new_label": "新版", "new_val": "跃迁", "old_scale": 0.35, "new_scale": 0.92, "gauge_pct": 90})
    c0, c1, c2 = cards[0], cards[1], cards[2]

    canvas_anims = ep.get("canvas_anims") if isinstance(ep.get("canvas_anims"), dict) else {}
    anti_scenes = (ep.get("anti_homogenization_plan") or {}).get("scenes") or []
    beat_modes = {}
    for idx, sc_key in enumerate(("s01", "s02", "s03", "s04", "s05")):
        if idx < len(anti_scenes) and isinstance(anti_scenes[idx], dict):
            beat_modes[sc_key] = str(((anti_scenes[idx].get("beat_sync") or {}).get("mode")) or "downbeat_snap")
        else:
            beat_modes[sc_key] = "downbeat_snap"
    s4_data_js = json.dumps({
        "c0_title": _sanitize_no_forbidden(str(c0.get("title") or "核心效率")),
        "c0_old_lbl": _sanitize_no_forbidden(str(c0.get("old_label") or "旧版")),
        "c0_old_val": _sanitize_no_forbidden(str(c0.get("old_val") or "基准")),
        "c0_new_lbl": _sanitize_no_forbidden(str(c0.get("new_label") or "新版")),
        "c0_new_val": _sanitize_no_forbidden(str(c0.get("new_val") or c0.get("badge") or "UP")),
        "c0_old_scale": max(0.08, min(1.0, float(c0.get("old_scale", 0.32)))),
        "c0_new_scale": max(0.10, min(1.0, float(c0.get("new_scale", 0.96)))),
        "c1_title": _sanitize_no_forbidden(str(c1.get("title") or "资源占用")),
        "c1_old_lbl": _sanitize_no_forbidden(str(c1.get("old_label") or "旧版")),
        "c1_old_val": _sanitize_no_forbidden(str(c1.get("old_val") or "100%")),
        "c1_new_lbl": _sanitize_no_forbidden(str(c1.get("new_label") or "新版")),
        "c1_new_val": _sanitize_no_forbidden(str(c1.get("new_val") or c1.get("badge") or "更低")),
        "c1_old_scale": max(0.08, min(1.0, float(c1.get("old_scale", 0.98)))),
        "c1_new_scale": max(0.08, min(1.0, float(c1.get("new_scale", 0.24)))),
        "s2_labels": [_sanitize_no_forbidden(x) for x in s2_block_labels],
        "s3_core": s3_core,
        "s3_out_short": s3_out[:6],
        "punch": punch_level,
        "pri": pri,
        "sec": sec,
        "dng": dng,
        "pr_rgb": pr_rgb,
        "sr_rgb": sr_rgb,
        "dr_rgb": dr_rgb,
        "canvas_anims": canvas_anims,
        "beat_modes": beat_modes,
    }, ensure_ascii=False)

    tl_public = {k: v for k, v in timeline.items() if k not in ("bgm_path", "sfx_path", "vo_wav_path")}
    tl_json = json.dumps(tl_public, ensure_ascii=False)

    has_bgm = bool(timeline.get("bgm_path"))
    hud_badge = f"{timeline['bpm']:.0f} BPM · {'AUTO-BGM' if has_bgm else 'BEAT-SYNC'}"
    bgm_credit = f"{timeline.get('bgm_title', '')} ({timeline.get('bgm_license', '')})" if has_bgm else "NO-BGM PURE SFX"
    if len(bgm_credit) > 34:
        bgm_credit = bgm_credit[:31] + "..."

    cap_divs = []
    for idx, c in enumerate(timeline["captions"]):
        inner = _format_caption_html(_sanitize_no_forbidden(c["text"]), [_sanitize_no_forbidden(h) for h in c["highlights"]], c["color"])
        cap_divs.append(
            f'      <div id="cap-{idx}" class="cap-item" data-start="{c["start"]}" data-duration="{c["duration"]}">'
            f'<span class="cap-pill">{inner}</span></div>'
        )
    caps_html = "\n".join(cap_divs)

    s3_steps_html = "\n".join(
        f'          <div class="s3-st" id="s3-st{i+1}"><span class="idx">0{i+1}</span><span>{html.escape(_sanitize_no_forbidden(str(lbl)))}</span></div>'
        for i, lbl in enumerate(s3_layers)
    )
    s1_ribbon_html = " · ".join(html.escape(_sanitize_no_forbidden(str(x))) for x in s1_tags)

    return _sanitize_no_forbidden(f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=1080, height=1920, initial-scale=1.0" />
  <title>{html.escape(_sanitize_no_forbidden(ep.get("title", "AI Explainer")))}</title>
  <style>
    @font-face {{
      font-family: 'NotoSansSC';
      src: url('assets/fonts/NotoSansSC-VF.ttf') format('truetype');
      font-weight: 100 900;
      font-display: block;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      width: 1080px; height: 1920px; overflow: hidden;
      background: {bg_dark}; font-family: 'NotoSansSC', sans-serif; color: #F8FAFC;
    }}
    #root {{
      position: relative; width: 1080px; height: 1920px; overflow: hidden;
      background: {bg_dark};
    }}
    #cam-rig {{
      position: absolute; inset: 0; width: 1080px; height: 1920px; transform-origin: 50% 48%; z-index: 5;
    }}
    #bg-grid {{
      position: absolute; left: -120px; top: -120px; width: 1320px; height: 2160px; z-index: 1;
      opacity: 0.34; pointer-events: none;
      background-image:
        linear-gradient(rgba({pr_rgb},0.11) 1px, transparent 1px),
        linear-gradient(90deg, rgba({pr_rgb},0.11) 1px, transparent 1px);
      background-size: 60px 60px;
    }}
    #bg-glow {{
      position: absolute; left: -180px; top: 180px; width: 1440px; height: 1440px;
      border-radius: 50%; z-index: 2; pointer-events: none;
      background: radial-gradient(circle, rgba({pr_rgb},0.22) 0%, {bg_rad} 36%, transparent 66%);
    }}
    .vignette {{
      position: absolute; inset: 0; z-index: 3; pointer-events: none;
      background: radial-gradient(ellipse at 50% 46%, transparent 50%, rgba(2,4,9,0.74) 100%);
    }}
    #fx-canvas {{
      position: absolute; inset: 0; width: 1080px; height: 1920px; z-index: 6; pointer-events: none;
    }}
    /* Perimeter-only RGB edge pulse & halo (never covers central text/diagrams) */
    #rgb-c, #rgb-m {{
      position: absolute; inset: 0; pointer-events: none; z-index: 34; opacity: 0;
    }}
    #rgb-c {{
      box-shadow:
        inset 16px 0 34px rgba({pr_rgb},0.48),
        inset -16px 0 34px rgba({sr_rgb},0.42),
        inset 0 14px 28px rgba({pr_rgb},0.26),
        inset 0 -22px 44px rgba({sr_rgb},0.34);
    }}
    #rgb-m {{
      box-shadow:
        inset 10px 0 24px rgba({dr_rgb},0.38),
        inset -10px 0 24px rgba({pr_rgb},0.36),
        inset 0 -14px 30px rgba({dr_rgb},0.26);
    }}
    #kick-flash {{
      position: absolute; inset: 0; z-index: 36; pointer-events: none; opacity: 0;
      background: radial-gradient(ellipse at 50% 45%, transparent 56%, rgba({sr_rgb},0.22) 82%, rgba({pr_rgb},0.32) 100%);
    }}
    .progress-track {{
      position: absolute; left: 0; right: 0; top: 0; height: 7px; z-index: 55;
      background: rgba(255,255,255,0.08);
    }}
    #progress-bar {{
      width: 100%; height: 100%; transform-origin: left center; transform: scaleX(0);
      background: linear-gradient(90deg, {pri}, {sec}, #FBBF24);
      box-shadow: 0 0 18px rgba({sr_rgb},0.65);
    }}
    .hud-tag {{
      position: absolute; right: 44px; top: 38px; z-index: 45;
      display: flex; align-items: center; gap: 10px;
      padding: 7px 16px; border-radius: 999px;
      background: rgba(4,8,16,0.74); border: 1px solid rgba({pr_rgb},0.42);
      font-size: 19px; font-weight: 800; letter-spacing: 0.08em; color: #E2E8F0;
    }}
    #beat-dot {{
      width: 10px; height: 10px; border-radius: 50%; background: {sec};
      box-shadow: 0 0 12px {sec};
    }}
    .hud-left {{
      position: absolute; left: 44px; top: 44px; z-index: 45;
      font-size: 19px; font-weight: 800; letter-spacing: 0.14em; color: rgba(203,213,225,0.82);
    }}

    .act {{
      position: absolute; inset: 0; z-index: 15; pointer-events: none; opacity: 0;
    }}
    .act-kicker {{
      position: absolute; left: 64px; top: 118px;
      display: inline-flex; align-items: center; gap: 12px;
      font-size: 26px; font-weight: 800; letter-spacing: 0.10em; color: {pri};
    }}
    .act-kicker::before {{
      content: ''; width: 32px; height: 4px; border-radius: 2px; background: currentColor;
    }}
    #act-s02 .act-kicker {{ color: {dng}; }}
    #act-s03 .act-kicker {{ color: {sec}; }}
    #act-s04 .act-kicker {{ color: #FBBF24; }}

    .act-title {{
      position: absolute; left: 64px; right: 64px; top: 168px;
      text-shadow: 0 12px 34px rgba(0,0,0,0.68);
    }}
    .t-l1 {{ font-size: 64px; font-weight: 900; line-height: 1.09; color: #F8FAFC; letter-spacing: -0.02em; }}
    .t-l2 {{ font-size: 72px; font-weight: 900; line-height: 1.12; color: #F8FAFC; margin-top: 4px; letter-spacing: -0.02em; }}
    .acc-c {{ color: {pri}; }}
    .acc-r {{ color: {dng}; }}
    .acc-g {{ color: {sec}; }}
    .acc-y {{ color: #FBBF24; }}

    /* Act 1 */
    .s1-ghost {{
      position: absolute; right: 18px; top: 376px; font-size: 250px; font-weight: 900;
      color: rgba({pr_rgb},0.08); line-height: 0.85; letter-spacing: -0.04em;
    }}
    .s1-lbl-gpu, .s1-lbl-hbm {{
      position: absolute; left: 64px; right: 64px;
      display: flex; justify-content: space-between; align-items: baseline;
    }}
    .s1-lbl-gpu {{ top: 432px; }}
    .s1-lbl-hbm {{ top: 690px; }}
    .sig-name {{ font-size: 30px; font-weight: 900; color: #E2E8F0; }}
    .sig-val {{ font-size: 34px; font-weight: 900; }}
    .s1-hero-num {{
      position: absolute; left: 64px; right: 64px; top: 966px;
      display: flex; align-items: baseline; justify-content: space-between; gap: 20px;
      border-top: 2px solid rgba({sr_rgb},0.50); padding-top: 18px;
    }}
    .s1-big-val {{ font-size: 102px; font-weight: 900; color: #FBBF24; line-height: 0.96; text-shadow: 0 0 38px rgba(251,191,36,0.36); white-space: nowrap; }}
    .s1-hero-sub {{ text-align: right; }}
    .s1-hero-sub .h1 {{ font-size: 31px; font-weight: 900; color: {sec}; }}
    .s1-hero-sub .h2 {{ font-size: 23px; font-weight: 700; color: #CBD5E1; margin-top: 6px; }}

    /* Act 2 */
    .s2-gpu-strip {{
      position: absolute; left: 64px; right: 64px; top: 392px;
      display: flex; justify-content: space-between; align-items: center;
      padding: 12px 0; border-bottom: 3px solid {pri};
    }}
    .s2-gpu-strip .gn {{ font-size: 28px; font-weight: 900; color: #E0F2FE; }}
    .s2-wait {{ font-size: 24px; font-weight: 900; color: #FBBF24; }}
    .s2-wall-banner {{
      position: absolute; left: 0; right: 0; top: 738px; text-align: center;
      font-size: 38px; font-weight: 900; color: #FFE4E6; letter-spacing: 0.12em;
      text-shadow: 0 0 28px rgba({dr_rgb},0.95);
    }}
    .s2-foot-stats {{
      position: absolute; left: 64px; right: 64px; top: 1094px;
      display: flex; justify-content: space-between; align-items: baseline; gap: 20px;
      border-top: 2px solid rgba({dr_rgb},0.48); padding-top: 16px;
    }}
    .s2-fs-item .v {{ font-size: 36px; font-weight: 900; color: {dng}; line-height: 1.15; }}
    .s2-fs-item .l {{ font-size: 23px; font-weight: 700; color: #FFE4E6; margin-top: 6px; }}

    /* Act 3 */
    .s3-zone-lbl {{ position: absolute; font-size: 24px; font-weight: 900; letter-spacing: 0.05em; }}
    .s3-lbl-left {{ left: 64px; top: 416px; color: #CBD5E1; }}
    .s3-lbl-mid {{ left: 376px; top: 416px; width: 442px; text-align: center; color: {sec}; }}
    .s3-lbl-right {{ left: 896px; top: 416px; width: 120px; text-align: center; color: #FBBF24; }}
    .s3-softmax-tag {{
      position: absolute; left: 376px; top: 736px; width: 442px; text-align: center;
      font-size: 22px; font-weight: 800; color: #ECFCCB;
    }}
    .s3-zero-txt {{
      position: absolute; left: 0; right: 0; top: 882px; text-align: center;
      font-size: 25px; font-weight: 900; color: {th.get("danger_soft", "#FFE4E6")}; letter-spacing: 0.08em;
      text-shadow: 0 0 18px rgba({dr_rgb},0.85);
    }}
    .s3-steps {{ position: absolute; left: 64px; right: 64px; top: 966px; display: grid; gap: 16px; }}
    .s3-st {{
      display: flex; align-items: center; gap: 20px; padding: 10px 0;
      border-bottom: 1.5px solid rgba({sr_rgb},0.30);
      font-size: 31px; font-weight: 900; color: #F8FAFC;
    }}
    .s3-st .idx {{ font-size: 36px; font-weight: 900; color: {sec}; font-variant-numeric: tabular-nums; }}

    /* Act 4 */
    .s4-odoms {{
      position: absolute; left: 64px; right: 64px; top: 404px;
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px;
    }}
    .od-item {{ border-left: 4px solid {pri}; padding-left: 16px; }}
    .od-item.lime {{ border-color: {sec}; }}
    .od-item.gold {{ border-color: #FBBF24; }}
    .od-num {{ font-size: 52px; font-weight: 900; line-height: 1.05; font-variant-numeric: tabular-nums; white-space: nowrap; }}
    .od-lbl {{ font-size: 24px; font-weight: 700; color: #CBD5E1; margin-top: 8px; }}
    .s4-bar-labels {{ position: absolute; left: 64px; right: 64px; top: 586px; display: grid; gap: 18px; }}
    .s4-grp-title {{ font-size: 28px; font-weight: 900; color: #E2E8F0; display: flex; justify-content: space-between; }}
    .s4-grp-spacer {{ height: 120px; }}
    .s4-eq-wrap {{
      position: absolute; left: 48px; right: 48px; top: 1026px; height: 180px;
      display: flex; flex-direction: column; align-items: center; justify-content: center;
    }}
    .s4-eq-svg {{ position: absolute; left: 0; top: 0; width: 984px; height: 148px; pointer-events: none; }}
    .s4-eq-text {{ position: relative; font-size: 36px; font-weight: 900; color: #F8FAFC; text-align: center; padding: 0 36px; }}
    .s4-eq-sub {{ position: relative; font-size: 24px; font-weight: 800; color: {sec}; margin-top: 12px; letter-spacing: 0.06em; }}

    /* Act 5 */
    .s5-statement {{ position: absolute; left: 64px; right: 64px; top: 430px; display: flex; flex-direction: column; gap: 14px; }}
    .s5-line-old {{
      font-size: 48px; font-weight: 900; color: #94A3B8; text-decoration: line-through;
      text-decoration-color: {dng}; text-decoration-thickness: 6px;
    }}
    .s5-gt {{ font-size: 62px; font-weight: 900; color: #FBBF24; line-height: 0.9; }}
    .s5-line-new {{
      font-size: 76px; font-weight: 900; color: {sec}; line-height: 1.08;
      text-shadow: 0 0 42px rgba({sr_rgb},0.34);
    }}
    .s5-note {{
      margin-top: 14px; font-size: 32px; font-weight: 800; color: #E2E8F0;
      border-left: 6px solid {pri}; padding-left: 22px; line-height: 1.4;
    }}
    .s5-cta-line {{
      position: absolute; left: 64px; right: 64px; top: 1126px;
      display: flex; justify-content: space-between; align-items: center;
      border-top: 1.5px solid rgba({pr_rgb},0.40); padding-top: 18px;
      font-size: 26px; font-weight: 800; color: #E0F2FE;
    }}
    .s5-bgm-credit {{ font-size: 19px; font-weight: 700; color: #94A3B8; letter-spacing: 0.04em; }}

    #cap-wrap {{
      position: absolute; left: 56px; right: 56px; top: 1326px; height: 168px; z-index: 48;
      display: flex; align-items: center; justify-content: center;
    }}
    .cap-item {{
      position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
      opacity: 0; pointer-events: none;
    }}
    .cap-pill {{
      display: inline-block; padding: 20px 38px; border-radius: 22px; text-align: center;
      font-size: 50px; font-weight: 900; line-height: 1.25; color: #F8FAFC;
      background: rgba(4,8,16,0.92); border: 1.5px solid rgba(255,255,255,0.16);
      box-shadow: 0 18px 46px rgba(0,0,0,0.62); max-width: 960px;
    }}
    .hl-cyan {{ color: {pri}; }}
    .hl-lime {{ color: {sec}; }}
    .hl-orange {{ color: {dng}; }}

    .hud-corner {{ position: absolute; width: 30px; height: 30px; z-index: 40; opacity: 0.36; pointer-events: none; }}
    .hc-tl {{ left: 28px; top: 32px; border-left: 2px solid {pri}; border-top: 2px solid {pri}; }}
    .hc-br {{ right: 28px; bottom: 42px; border-right: 2px solid {sec}; border-bottom: 2px solid {sec}; }}
  </style>
</head>
<body>
  <div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1920">
    <div id="cam-rig" data-layout-allow-overflow>
      <div id="bg-grid" data-layout-allow-overflow></div>
      <div id="bg-glow" data-layout-allow-overflow></div>
      <div class="vignette" data-layout-allow-overflow></div>
      <canvas id="fx-canvas" width="1080" height="1920" data-layout-allow-overflow></canvas>

      <section id="act-s01" class="act" data-layout-allow-overflow>
        <div class="s1-ghost" id="s1-ghost">{html.escape(s1_ghost)}</div>
        <div class="act-kicker">{html.escape(str(s1.get("badge") or "热点解密 · 01"))}</div>
        <div class="act-title">
          <div class="t-l1">{html.escape(str(s1.get("title_line1") or ""))}</div>
          <div class="t-l2">{html.escape(str(s1.get("title_line2_prefix") or ""))}<span class="acc-c">{html.escape(str(s1.get("title_line2_accent") or ""))}</span></div>
        </div>
        <div class="s1-lbl-gpu">
          <span class="sig-name">旧方案真实算力利用</span>
          <span class="sig-val acc-y">未吃满 · 冗余</span>
        </div>
        <div class="s1-lbl-hbm">
          <span class="sig-name">瓶颈开销负载波形</span>
          <span class="sig-val acc-r">满载堵死</span>
        </div>
        <div class="s1-hero-num" id="s1-hero">
          <div class="s1-big-val">{html.escape(s1_hero_val)}</div>
          <div class="s1-hero-sub">
            <div class="h1">{html.escape(str(s1.get("winner_label") or "核心突破"))}</div>
            <div class="h2">{s1_ribbon_html}</div>
          </div>
        </div>
      </section>

      <section id="act-s02" class="act" data-layout-allow-overflow>
        <div class="act-kicker">{html.escape(str(s2.get("badge") or "旧瓶颈 · 核心痛点"))}</div>
        <div class="act-title">
          <div class="t-l1">{html.escape(str(s2.get("title_prefix") or ""))}</div>
          <div class="t-l2"><span class="acc-r">{html.escape(str(s2.get("title_accent") or ""))}</span></div>
        </div>
        <div class="s2-gpu-strip">
          <span class="gn">{html.escape(str(s2.get("funnel_top") or "传统串行流程"))}</span>
          <span class="s2-wait" id="s2-wait">{html.escape(str(s2.get("warn_badge") or "⚠ 瓶颈凸显"))}</span>
        </div>
        <div class="s2-wall-banner">⚠ {html.escape(str(s2.get("funnel_neck") or "系统瓶颈墙"))}</div>
        <div class="s2-foot-stats">
          <div class="s2-fs-item"><div class="v">{html.escape(str(lost_tags[0]))}</div><div class="l">{html.escape(str(s2.get("bottom_left") or ""))}</div></div>
          <div class="s2-fs-item" style="text-align:right;"><div class="v">{html.escape(str(lost_tags[1] if len(lost_tags) > 1 else "效率骤降"))}</div><div class="l">{html.escape(str(s2.get("bottom_right") or ""))}</div></div>
        </div>
      </section>

      <section id="act-s03" class="act" data-layout-allow-overflow>
        <div class="act-kicker">{html.escape(str(s3.get("badge") or "新机制 · 三步破局"))}</div>
        <div class="act-title">
          <div class="t-l1">{html.escape(str(s3.get("title_prefix") or ""))}</div>
          <div class="t-l2"><span class="acc-g">{html.escape(str(s3.get("title_accent") or ""))}</span></div>
        </div>
        <div class="s3-zone-lbl s3-lbl-left">输入切块</div>
        <div class="s3-zone-lbl s3-lbl-mid">{html.escape(s3_core)}</div>
        <div class="s3-zone-lbl s3-lbl-right">高速输出</div>
        <div class="s3-softmax-tag">{html.escape(str(s3.get("core_sub") or "CORE PIPELINE"))}</div>
        <div class="s3-zero-txt">✓ {html.escape(s3_out)}</div>
        <div class="s3-steps">
{s3_steps_html}
        </div>
      </section>

      <section id="act-s04" class="act" data-layout-allow-overflow>
        <div class="act-kicker">{html.escape(str(s4.get("badge") or "实测对比"))}</div>
        <div class="act-title">
          <div class="t-l1">{html.escape(str(s4.get("title_prefix") or "核心指标"))}</div>
          <div class="t-l2"><span class="acc-y">{html.escape(str(s4.get("title_accent") or "全面对比"))}</span></div>
        </div>
        <div class="s4-odoms">
          <div class="od-item lime"><div class="od-num acc-g" id="od-0">{html.escape(str(c0.get("badge") or "UP"))}</div><div class="od-lbl">{html.escape(str(c0.get("title") or "关键效率"))}</div></div>
          <div class="od-item"><div class="od-num acc-c" id="od-1">{html.escape(str(c1.get("badge") or "96%"))}</div><div class="od-lbl">{html.escape(str(c1.get("title") or "核心精度"))}</div></div>
          <div class="od-item gold"><div class="od-num acc-y" id="od-2">{html.escape(str(c2.get("badge") or "LOW"))}</div><div class="od-lbl">{html.escape(str(c2.get("title") or "综合成本"))}</div></div>
        </div>
        <div class="s4-bar-labels">
          <div class="s4-grp-title"><span>{html.escape(str(c0.get("title") or "核心效率"))}</span><span class="acc-g">{html.escape(str(c0.get("badge") or ""))}</span></div>
          <div class="s4-grp-spacer"></div>
          <div class="s4-grp-title"><span>{html.escape(str(c1.get("title") or "关键指标"))}</span><span class="acc-c">{html.escape(str(c1.get("badge") or ""))}</span></div>
        </div>
        <div class="s4-eq-wrap" id="s4-eq">
          <svg class="s4-eq-svg" viewBox="0 0 984 148" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path id="s4-loop" d="M 48 76 C 42 18, 280 8, 500 10 C 760 12, 956 22, 944 76 C 932 130, 710 138, 482 136 C 220 134, 56 126, 48 76 Z" stroke="#FBBF24" stroke-width="5" stroke-linecap="round" stroke-dasharray="2200" stroke-dashoffset="2200" />
          </svg>
          <div class="s4-eq-text">{html.escape(str(s4.get("banner_title") or "性能与成本全面突破"))}</div>
          <div class="s4-eq-sub">✓ {html.escape(str(s4.get("banner_sub") or "底层逻辑拆解"))}</div>
        </div>
      </section>

      <section id="act-s05" class="act" data-layout-allow-overflow>
        <div class="act-kicker">{html.escape(str(s5.get("badge") or "总结 · 底层逻辑"))}</div>
        <div class="act-title">
          <div class="t-l1">{html.escape(str(s5.get("title_prefix") or "看懂底层逻辑"))}</div>
          <div class="t-l2"><span class="acc-c">{html.escape(str(s5.get("title_accent") or "抓住技术拐点"))}</span></div>
        </div>
        <div class="s5-statement">
          <div class="s5-line-old" id="s5-l1">{html.escape(str(s5.get("old_thesis") or "靠死堆算力硬扛"))}</div>
          <div class="s5-gt" id="s5-l2">↓ 不如</div>
          <div class="s5-line-new" id="s5-l3">{html.escape(str(s5.get("new_thesis_1") or "抓准关键机制"))}</div>
          <div class="s5-note" id="s5-note">{html.escape(str(s5.get("new_thesis_accent") or "用更少资源跑出强效果"))}</div>
        </div>
        <div class="s5-cta-line" id="s5-cta">
          <span>点赞 · 收藏 · 关注下期硬核 AI</span>
          <span class="s5-bgm-credit">♪ {html.escape(bgm_credit)}</span>
        </div>
      </section>
    </div>

    <div id="rgb-c" data-layout-allow-overflow></div>
    <div id="rgb-m" data-layout-allow-overflow></div>
    <div id="kick-flash" data-layout-allow-overflow></div>
    <div class="hud-corner hc-tl" data-layout-allow-overflow></div>
    <div class="hud-corner hc-br" data-layout-allow-overflow></div>
    <div class="hud-left">KINETIC · 2D</div>
    <div class="hud-tag"><span id="beat-dot"></span><span>{hud_badge}</span></div>
    <div class="progress-track" data-layout-allow-overflow><div id="progress-bar"></div></div>

    <div id="cap-wrap">
{caps_html}
    </div>

    <audio id="vo-main" class="clip" src="assets/audio/narration.mp3" data-start="0" data-duration="{total}" data-track-index="1" data-volume="1.0"></audio>
  </div>

  <script src="assets/js/gsap.min.js"></script>
  <script src="assets/js/procedural_animations.js"></script>
  <script>
    const TL_DATA = {tl_json};
    const CFG = {s4_data_js};
    const TOTAL = TL_DATA.total_duration;
    const SCENES = Object.fromEntries(TL_DATA.scenes.map(s => [s.id, s]));
    const BEATS = TL_DATA.kick_pulses;
    const IS_EXPLOSIVE = (CFG.punch === 'explosive');

    const canvas = document.getElementById('fx-canvas');
    const ctx = canvas.getContext('2d');
    const clamp01 = (x) => Math.max(0, Math.min(1, x));
    const easeOut = (x) => 1 - Math.pow(1 - clamp01(x), 3);
    const easeInOut = (x) => {{
      const c = clamp01(x);
      return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
    }};

    function drawRoundRect(x, y, w, h, r) {{
      const rr = Math.min(r, w / 2, h / 2);
      ctx.beginPath();
      ctx.moveTo(x + rr, y);
      ctx.arcTo(x + w, y, x + w, y + h, rr);
      ctx.arcTo(x + w, y + h, x, y + h, rr);
      ctx.arcTo(x, y + h, x, y, rr);
      ctx.arcTo(x, y, x + w, y, rr);
      ctx.closePath();
    }}

    function beatEnvAt(t) {{
      let bestK = 0, bestS = 0, bestH = 0, bestR = 0.2;
      for (let i = 0; i < BEATS.length; i++) {{
        const b = BEATS[i];
        const dt = t - b.t;
        if (dt >= -0.02 && dt < 0.44) {{
          const env = Math.exp(-Math.max(0, dt) * 7.2);
          bestK = Math.max(bestK, b.kick * env);
          bestS = Math.max(bestS, b.snare * env);
          bestH = Math.max(bestH, b.hihat * env);
          bestR = b.rms;
        }}
      }}
      return {{ k: bestK, s: bestS, h: bestH, r: bestR }};
    }}

    // Non-occluding corner-anchored beat shockwaves (never crosses central text/diagrams)
    function drawShockwaves(t) {{
      if (!IS_EXPLOSIVE) return;
      const anchors = [
        [0, 0],
        [1080, 0],
        [0, 1920],
        [1080, 1920],
      ];
      for (let i = 0; i < BEATS.length; i++) {{
        const b = BEATS[i];
        if (b.kick < 0.85) continue;
        const dt = t - b.t;
        if (dt < 0 || dt > 0.56) continue;
        const u = dt / 0.56;
        const rad = 36 + easeOut(u) * 235;
        const alpha = (1 - u) * 0.34;
        const col = (i % 2 === 0) ? `rgba(${{CFG.pr_rgb}},${{alpha.toFixed(3)}})` : `rgba(${{CFG.sr_rgb}},${{alpha.toFixed(3)}})`;
        ctx.save();
        ctx.strokeStyle = col;
        ctx.lineWidth = Math.max(1.5, (1 - u) * 5.5);
        for (const [ax, ay] of anchors) {{
          ctx.beginPath();
          ctx.arc(ax, ay, rad, 0, Math.PI * 2);
          ctx.stroke();
        }}
        // Extra crisp concentric pulse centered inside the Bottom Rhythm Deck (y=1716, below captions!)
        const deckRad = 28 + easeOut(u) * 195;
        ctx.beginPath();
        ctx.ellipse(540, 1716, deckRad * 2.1, deckRad * 0.58, 0, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }}
    }}

    // Perimeter-only reactive side equalizer rails + snapping corner brackets (safe margin x<34 / x>1046)
    function drawPerimeterFrame(t, actId) {{
      const be = beatEnvAt(t);
      const kick = be.k;
      const snare = be.s;
      const hihat = be.h;
      const beatMode = ((CFG.beat_modes || {{}})[actId] || 'downbeat_snap');
      const intensity = IS_EXPLOSIVE ? 1.0 : 0.72;

      // 1) Left & Right symmetric vertical VU equalizer rails (x=10..28 & x=1052..1070)
      const segs = 22;
      const topY = 170;
      const botY = 1280;
      const segGap = 8;
      const segH = (botY - topY - segGap * (segs - 1)) / segs;
      const centerIdx = (segs - 1) / 2;
      for (let i = 0; i < segs; i++) {{
        const distNorm = Math.abs(i - centerIdx) / centerIdx; // 0 center .. 1 edge
        const modeWave = beatMode.includes('harmonic') || beatMode.includes('glide')
          ? 0.5 + 0.5 * Math.sin(t * 6.5 - distNorm * 4.2)
          : 0.5 + 0.5 * Math.sin(t * 9.0 + i * 0.58);
        const energy = clamp01((1.0 - distNorm * 0.52) * (kick * 0.72 + snare * 0.42 + hihat * 0.25 + modeWave * 0.28) * intensity);
        const w = 4 + energy * 16;
        const y = topY + i * (segH + segGap);
        const alpha = 0.16 + energy * 0.62;
        const col = energy > 0.72 ? '#FBBF24' : (i % 2 === 0 ? CFG.pri : CFG.sec);
        ctx.save();
        ctx.globalAlpha = alpha;
        ctx.fillStyle = col;
        drawRoundRect(10, y, w, segH, 3);
        ctx.fill();
        drawRoundRect(1070 - w, y, w, segH, 3);
        ctx.fill();
        ctx.restore();
      }}

      // 2) Outer snapping corner brackets pulsing outward on strong kicks
      const snap = (kick * 10 + snare * 4) * intensity;
      const bl = 38 + kick * 16;
      ctx.save();
      ctx.strokeStyle = kick > 0.65 ? CFG.sec : CFG.pri;
      ctx.globalAlpha = 0.42 + kick * 0.48;
      ctx.lineWidth = 2.5 + kick * 1.8;
      ctx.shadowColor = ctx.strokeStyle;
      ctx.shadowBlur = 10 + kick * 14;
      const inset = Math.max(8, 20 - snap * 0.6);
      // Top-left / top-right / bottom-left / bottom-right
      ctx.beginPath();
      ctx.moveTo(inset, inset + bl); ctx.lineTo(inset, inset); ctx.lineTo(inset + bl, inset);
      ctx.moveTo(1080 - inset - bl, inset); ctx.lineTo(1080 - inset, inset); ctx.lineTo(1080 - inset, inset + bl);
      ctx.moveTo(inset, 1920 - inset - bl); ctx.lineTo(inset, 1920 - inset); ctx.lineTo(inset + bl, 1920 - inset);
      ctx.moveTo(1080 - inset - bl, 1920 - inset); ctx.lineTo(1080 - inset, 1920 - inset); ctx.lineTo(1080 - inset, 1920 - inset - bl);
      ctx.stroke();
      ctx.restore();

      // 3) Subtle glowing perimeter rim trace on strong beats
      if (kick > 0.25 || snare > 0.35) {{
        ctx.save();
        ctx.strokeStyle = snare > kick ? CFG.sec : CFG.pri;
        ctx.globalAlpha = Math.min(0.42, (kick * 0.26 + snare * 0.18) * intensity);
        ctx.lineWidth = 2;
        ctx.strokeRect(5, 5, 1070, 1910);
        ctx.restore();
      }}
    }}

    // Dedicated offscreen canvas so procedural RENDERERS' internal globalAlpha resets never leak!
    const procCanvas = document.createElement('canvas');
    procCanvas.width = 936;
    procCanvas.height = 218;
    const procCtx = procCanvas.getContext('2d');

    // Dedicated Lower Rhythm Deck (y=1544..1886, 100% clear below caption pill y=1326..1494)
    function drawBottomRhythmDeck(t, actId) {{
      const be = beatEnvAt(t);
      const kick = be.k;
      const snare = be.s;
      const deckX = 56, deckY = 1546, deckW = 968, deckH = 314;

      // Subtle glass deck plate & glowing header rule
      ctx.save();
      const bgGrad = ctx.createLinearGradient(0, deckY, 0, deckY + deckH);
      bgGrad.addColorStop(0, `rgba(${{CFG.pr_rgb}},0.07)`);
      bgGrad.addColorStop(1, 'rgba(3,7,16,0.58)');
      ctx.fillStyle = bgGrad;
      drawRoundRect(deckX, deckY, deckW, deckH, 22);
      ctx.fill();
      ctx.strokeStyle = `rgba(${{CFG.pr_rgb}},${{(0.24 + kick * 0.40).toFixed(3)}})`;
      ctx.lineWidth = 1.6 + kick * 0.9;
      ctx.stroke();
      ctx.restore();

      // A) Procedural 24-preset animation composited via offscreen canvas (crisp, never behind main text!)
      if (window.ProceduralAnimations && window.ProceduralAnimations.renderFrame) {{
        const animId = (CFG.canvas_anims || {{}})[actId];
        if (animId) {{
          const sc = SCENES[actId];
          const localT = sc ? Math.max(0, t - sc.start) : t;
          procCtx.clearRect(0, 0, procCanvas.width, procCanvas.height);
          window.ProceduralAnimations.renderFrame(procCtx, procCanvas.width, procCanvas.height, animId, localT, {{
            accent: CFG.pri,
            secondary: CFG.sec,
            showGrid: false,
          }});
          ctx.save();
          drawRoundRect(deckX + 8, deckY + 8, deckW - 16, deckH - 16, 18);
          ctx.clip();
          ctx.globalAlpha = IS_EXPLOSIVE ? (0.48 + kick * 0.16) : 0.36;
          ctx.drawImage(procCanvas, deckX + 16, deckY + 14);
          ctx.restore();
        }}
      }}

      // A2) Subtle symmetric kick flare sparks inside deck bottom corners (zero content overlap)
      if (kick > 0.35 || snare > 0.45) {{
        ctx.save();
        const rG = 72 + kick * 90;
        const gL = ctx.createRadialGradient(deckX + 42, deckY + deckH - 22, 4, deckX + 42, deckY + deckH - 22, rG);
        gL.addColorStop(0, `rgba(${{CFG.pr_rgb}},${{(kick * 0.36).toFixed(3)}})`);
        gL.addColorStop(1, 'transparent');
        ctx.fillStyle = gL;
        ctx.fillRect(deckX + 4, deckY + deckH - rG, rG + 42, rG);
        const gR = ctx.createRadialGradient(deckX + deckW - 42, deckY + deckH - 22, 4, deckX + deckW - 42, deckY + deckH - 22, rG);
        gR.addColorStop(0, `rgba(${{CFG.sr_rgb}},${{(Math.max(kick, snare) * 0.34).toFixed(3)}})`);
        gR.addColorStop(1, 'transparent');
        ctx.fillStyle = gR;
        ctx.fillRect(deckX + deckW - rG - 46, deckY + deckH - rG, rG + 42, rG);
        ctx.restore();
      }}

      // B) Mirrored 48-bar live beat spectrum with peak-hold caps
      const bars = 48;
      const specX = deckX + 28, specW = deckW - 56, specBaseY = deckY + 236, gap = 5;
      const bw = (specW - gap * (bars - 1)) / bars;
      for (let i = 0; i < bars; i++) {{
        const u = i / (bars - 1);
        const sym = 1.0 - Math.abs(u - 0.5) * 1.45;
        const band = sym > 0.45 ? kick : (sym > 0.15 ? be.s * 0.8 + kick * 0.4 : be.h * 0.9 + be.r * 0.7);
        const w1 = 0.5 + 0.5 * Math.sin(t * 9.2 + i * 0.44);
        const w2 = 0.5 + 0.5 * Math.cos(t * 6.4 - i * 0.31);
        const h = Math.max(8, (14 + band * (IS_EXPLOSIVE ? 92 : 68) + w1 * 26 + w2 * 14) * (0.35 + 0.65 * Math.max(0.15, sym)));
        const grad = ctx.createLinearGradient(0, specBaseY - h, 0, specBaseY);
        grad.addColorStop(0, kick > 0.75 ? '#FBBF24' : CFG.sec);
        grad.addColorStop(0.55, CFG.pri);
        grad.addColorStop(1, `rgba(${{CFG.pr_rgb}},0.16)`);
        ctx.fillStyle = grad;
        drawRoundRect(specX + i * (bw + gap), specBaseY - h, bw, h, 3);
        ctx.fill();
        // Peak cap dot floating above each bar
        ctx.fillStyle = i % 3 === 0 ? '#FBBF24' : CFG.sec;
        ctx.globalAlpha = 0.65;
        ctx.fillRect(specX + i * (bw + gap), specBaseY - h - 6, bw, 2.5);
        ctx.globalAlpha = 1;
      }}

      // C) Scrolling real beat-grid ruler at deck floor (shows exact kicks coming up!)
      const ruleY = deckY + 272;
      const midX = 540;
      const pxPerSec = 175;
      ctx.save();
      ctx.strokeStyle = 'rgba(148,163,184,0.25)';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(deckX + 24, ruleY);
      ctx.lineTo(deckX + deckW - 24, ruleY);
      ctx.stroke();

      for (let i = 0; i < BEATS.length; i++) {{
        const b = BEATS[i];
        const dt = b.t - t;
        if (dt < -2.6 || dt > 2.6) continue;
        const bx = midX + dt * pxPerSec;
        if (bx < deckX + 24 || bx > deckX + deckW - 24) continue;
        const isKick = b.kick >= 0.75;
        const tickH = isKick ? 26 : (b.snare >= 0.6 ? 18 : 10);
        const proximity = Math.max(0, 1 - Math.abs(dt) / 0.25);
        ctx.strokeStyle = isKick ? (proximity > 0.2 ? '#FBBF24' : CFG.sec) : CFG.pri;
        ctx.globalAlpha = 0.35 + proximity * 0.65;
        ctx.lineWidth = isKick ? (2.5 + proximity * 2) : 1.5;
        ctx.beginPath();
        ctx.moveTo(bx, ruleY - tickH * 0.55);
        ctx.lineTo(bx, ruleY + tickH * 0.45);
        ctx.stroke();
      }}
      // Center playhead diamond marker
      const dp = 6 + kick * 5;
      ctx.globalAlpha = 0.95;
      ctx.fillStyle = kick > 0.65 ? '#FBBF24' : '#F8FAFC';
      ctx.beginPath();
      ctx.moveTo(midX, ruleY - dp - 2);
      ctx.lineTo(midX + dp, ruleY);
      ctx.lineTo(midX, ruleY + dp + 2);
      ctx.lineTo(midX - dp, ruleY);
      ctx.closePath();
      ctx.fill();
      ctx.restore();

      // D) Subtle 5-act step dots along very bottom edge (y=1888)
      const actIds = ['s01', 's02', 's03', 's04', 's05'];
      for (let i = 0; i < 5; i++) {{
        const dx = 460 + i * 40;
        const active = actIds[i] === actId;
        const done = actIds.indexOf(actId) > i;
        ctx.save();
        ctx.fillStyle = active ? CFG.sec : (done ? CFG.pri : 'rgba(148,163,184,0.32)');
        const rw = active ? 22 : 8;
        drawRoundRect(dx - rw / 2, 1884, rw, 5, 3);
        ctx.fill();
        ctx.restore();
      }}
    }}

    // Non-occluding perimeter laser sweep + bottom-deck cut flare on scene transitions
    function drawTransitionSlashes(t) {{
      if (!IS_EXPLOSIVE) return;
      const cuts = [SCENES.s02.start, SCENES.s03.start, SCENES.s04.start, SCENES.s05.start];
      for (let i = 0; i < cuts.length; i++) {{
        const dt = t - cuts[i];
        if (dt < -0.05 || dt > 0.34) continue;
        const u = clamp01((dt + 0.05) / 0.39);
        const env = Math.sin(u * Math.PI);
        const col = (i % 2 === 0) ? CFG.sec : CFG.pri;
        const x = u * 1080;

        // Top & bottom border laser chase (never crosses content!)
        ctx.save();
        ctx.globalAlpha = env * 0.92;
        ctx.fillStyle = col;
        ctx.shadowColor = col;
        ctx.shadowBlur = 20;
        ctx.fillRect(Math.max(0, x - 220), 6, 260, 7);
        ctx.fillRect(Math.max(0, 1080 - x - 40), 1906, 260, 7);
        // Bottom deck horizontal impact pulse (below captions!)
        ctx.globalAlpha = env * 0.55;
        ctx.fillRect(56, 1544, 968, 5);
        // Side hairline pulse along outer safe margin
        ctx.globalAlpha = env * 0.65;
        ctx.fillRect(8, 120 + u * 1200, 5, 220);
        ctx.fillRect(1067, 1320 - u * 1200, 5, 220);
        ctx.restore();
      }}
    }}

    function drawAct1(t) {{
      const s = SCENES.s01;
      const p = clamp01((t - s.start) / Math.max(0.1, s.duration));
      const reveal = easeOut(Math.min(1, p / 0.16));
      const endX = 64 + 952 * reveal;

      // Upper flat trace
      const yGpu = 570;
      ctx.save();
      ctx.fillStyle = `rgba(${{CFG.pr_rgb}},0.05)`;
      ctx.fillRect(64, yGpu - 70, 952, 140);
      ctx.strokeStyle = CFG.pri;
      ctx.lineWidth = 5;
      ctx.shadowColor = CFG.pri;
      ctx.shadowBlur = 16;
      ctx.beginPath();
      for (let x = 64; x <= endX; x += 6) {{
        const u = (x - 64) / 952;
        const amp = 14 + Math.sin(u * 18 + t * 5.0) * 6;
        const y = yGpu + Math.sin(u * 26 - t * 6.5) * amp * (0.45 + 0.55 * Math.sin(u * Math.PI));
        if (x === 64) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }}
      ctx.stroke();
      ctx.restore();

      // Lower clipping bottleneck wave
      const yHbm = 826;
      const be = beatEnvAt(t);
      ctx.save();
      ctx.fillStyle = `rgba(${{CFG.dr_rgb}},0.07)`;
      ctx.fillRect(64, yHbm - 76, 952, 152);
      ctx.setLineDash([12, 10]);
      ctx.strokeStyle = `rgba(${{CFG.dr_rgb}},0.55)`;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(64, yHbm - 66); ctx.lineTo(1016, yHbm - 66);
      ctx.moveTo(64, yHbm + 66); ctx.lineTo(1016, yHbm + 66);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.strokeStyle = CFG.dng;
      ctx.lineWidth = 5;
      ctx.shadowColor = CFG.dng;
      ctx.shadowBlur = 18;
      ctx.beginPath();
      for (let x = 64; x <= endX; x += 5) {{
        const u = (x - 64) / 952;
        const raw = (Math.sin(u * 48 - t * 11.0) * 0.72 + Math.sin(u * 92 + t * 15.0) * 0.48) * (76 + be.k * 28);
        const y = yHbm + Math.max(-65, Math.min(65, raw));
        if (x === 64) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }}
      ctx.stroke();
      ctx.restore();

      // Sweeping bypass arc
      const arcP = easeInOut((t - TL_DATA.s1_arc_beat) / 1.10);
      if (arcP > 0.01) {{
        ctx.save();
        ctx.strokeStyle = CFG.sec;
        ctx.lineWidth = 9;
        ctx.lineCap = 'round';
        ctx.shadowColor = CFG.sec;
        ctx.shadowBlur = 24;
        ctx.beginPath();
        const maxS = Math.floor(64 * arcP);
        for (let i = 0; i <= maxS; i++) {{
          const u = i / 64;
          const x = 90 + 900 * u;
          const y = 928 - Math.sin(u * Math.PI) * 192;
          if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }}
        ctx.stroke();
        ctx.fillStyle = '#F8FAFC';
        ctx.beginPath();
        ctx.arc(90 + 900 * arcP, 928 - Math.sin(arcP * Math.PI) * 192, 11, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }}
    }}

    function drawAct2(t) {{
      const s = SCENES.s02;
      const lt = Math.max(0, t - s.start);
      const wallY = 740;
      const be = beatEnvAt(t);

      ctx.save();
      const gradW = ctx.createLinearGradient(0, wallY - 36, 0, wallY + 42);
      gradW.addColorStop(0, `rgba(${{CFG.dr_rgb}},0)`);
      gradW.addColorStop(0.5, `rgba(${{CFG.dr_rgb}},${{(0.40 + be.k * 0.25).toFixed(2)}})`);
      gradW.addColorStop(1, `rgba(${{CFG.dr_rgb}},0)`);
      ctx.fillStyle = gradW;
      ctx.fillRect(0, wallY - 36, 1080, 78);
      ctx.strokeStyle = CFG.dng;
      ctx.lineWidth = 4;
      ctx.shadowColor = CFG.dng;
      ctx.shadowBlur = 18;
      ctx.beginPath();
      ctx.moveTo(0, wallY - 12); ctx.lineTo(1080, wallY - 12);
      ctx.moveTo(0, wallY + 48); ctx.lineTo(1080, wallY + 48);
      ctx.stroke();
      ctx.restore();

      const labels = CFG.s2_labels;
      for (let i = 0; i < 18; i++) {{
        const col = i % 6;
        const laneX = 112 + col * 158;
        const row = Math.floor(i / 6);
        const speed = 0.85 + (col % 3) * 0.14;
        const cycle = (lt * speed * 0.48 + col * 0.19) % 1.0;
        const dropTop = 480 + (2 - row) * 8;
        const stackY = wallY - 56 - row * 56;
        let y;
        if (cycle < 0.62) {{
          const u = cycle / 0.62;
          y = dropTop + (stackY - dropTop) * (u * u);
        }} else {{
          const u = (cycle - 0.62) / 0.38;
          y = stackY - Math.sin(u * Math.PI) * (24 + (col % 2) * 10);
        }}
        const wobble = Math.sin(t * 7.2 + i * 1.7) * (cycle >= 0.56 ? 4.5 : 1.2);
        const isHot = i % 2 === 0;
        ctx.save();
        ctx.translate(laneX + wobble, y);
        ctx.fillStyle = isHot ? `rgba(${{CFG.dr_rgb}},0.90)` : 'rgba(234,88,12,0.86)';
        ctx.strokeStyle = isHot ? '#FDA4AF' : '#FDBA74';
        ctx.lineWidth = 2;
        drawRoundRect(-54, -20, 108, 40, 8);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#FFF';
        ctx.font = '800 18px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(labels[i % labels.length], 0, 1);
        ctx.restore();
      }}

      const gx0 = 64, gy0 = 824, cols = 12, rows = 4, cw = 74, ch = 50, gap = 6;
      const fillProg = easeOut(Math.min(1, lt / 3.0));
      for (let r = 0; r < rows; r++) {{
        for (let c = 0; c < cols; c++) {{
          if ((r * cols + c) / (rows * cols) > fillProg) continue;
          const pulse = 0.5 + 0.5 * Math.sin(t * 5.2 - (r + c) * 0.45);
          ctx.fillStyle = `rgba(${{CFG.dr_rgb}},${{(0.22 + 0.56 * pulse).toFixed(2)}})`;
          ctx.strokeStyle = `rgba(${{CFG.dr_rgb}},0.48)`;
          ctx.lineWidth = 1.5;
          drawRoundRect(gx0 + c * (cw + gap), gy0 + r * (ch + gap), cw, ch, 6);
          ctx.fill(); ctx.stroke();
        }}
      }}
    }}

    function drawAct3(t) {{
      const s = SCENES.s03;
      const lt = Math.max(0, t - s.start);
      const [b1, b2, b3] = TL_DATA.s3_step_beats;
      const be = beatEnvAt(t);

      const mx = 64, my = 472, sz = 28, mg = 4;
      for (let r = 0; r < 8; r++) {{
        for (let c = 0; c < 8; c++) {{
          const blockId = Math.floor(r / 2) * 4 + Math.floor(c / 2);
          const active = Math.floor(lt * 2.2) % 16 === blockId;
          ctx.fillStyle = active ? CFG.sec : `rgba(${{CFG.pr_rgb}},0.22)`;
          ctx.strokeStyle = active ? '#ECFCCB' : `rgba(${{CFG.pr_rgb}},0.45)`;
          ctx.lineWidth = active ? 2 : 1;
          drawRoundRect(mx + c * (sz + mg), my + r * (sz + mg), sz, sz, 4);
          ctx.fill(); ctx.stroke();
        }}
      }}

      const sx = 376, sy = 466, sw = 442, sh = 326;
      ctx.save();
      ctx.strokeStyle = `rgba(${{CFG.sr_rgb}},${{(0.68 + be.k * 0.25).toFixed(2)}})`;
      ctx.lineWidth = 3;
      ctx.shadowColor = CFG.sec;
      ctx.shadowBlur = 22;
      ctx.fillStyle = `rgba(${{CFG.sr_rgb}},0.08)`;
      drawRoundRect(sx, sy, sw, sh, 20);
      ctx.fill(); ctx.stroke();
      ctx.restore();

      const tags = ['01', '02', '03'];
      const ys = [[515, 530], [600, 600], [685, 670]];
      const cols = [CFG.pri, CFG.sec, '#FBBF24'];
      for (let idx = 0; idx < 3; idx++) {{
        const [y0, y1] = ys[idx];
        ctx.save();
        ctx.strokeStyle = cols[idx]; ctx.globalAlpha = 0.44; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(324, y0); ctx.bezierCurveTo(350, y0, 355, y1, sx + 12, y1); ctx.stroke();
        ctx.restore();
        const u = (lt * 0.85 + idx * 0.31) % 1.0;
        const px = 324 + (sx + 80 - 324) * u;
        const py = y0 + (y1 - y0) * u;
        ctx.save();
        ctx.fillStyle = cols[idx]; ctx.shadowColor = cols[idx]; ctx.shadowBlur = 14;
        drawRoundRect(px - 22, py - 18, 44, 36, 8); ctx.fill();
        ctx.fillStyle = '#04070E'; ctx.font = '900 18px NotoSansSC'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(tags[idx], px, py + 1);
        ctx.restore();
      }}

      const curveActive = easeOut(clamp01((t - s.start - 0.45) / 1.2));
      ctx.save();
      const bx0 = sx + 40, bw = sw - 80, byBase = sy + 245;
      ctx.strokeStyle = t >= b2 ? CFG.sec : CFG.pri;
      ctx.lineWidth = 5;
      ctx.shadowColor = ctx.strokeStyle;
      ctx.shadowBlur = 16;
      ctx.beginPath();
      const peakShift = Math.sin(t * 2.2) * 0.16;
      for (let i = 0; i <= 60 * curveActive; i++) {{
        const u = i / 60;
        const gauss = Math.exp(-Math.pow((u - (0.5 + peakShift)) / 0.16, 2));
        const x = bx0 + u * bw;
        const y = byBase - gauss * (128 + be.k * 24);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }}
      ctx.stroke();
      ctx.restore();

      const oProg = clamp01((t - (b3 - 0.6)) / 1.0);
      ctx.save();
      ctx.strokeStyle = '#FBBF24'; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(sx + sw, 600); ctx.lineTo(sx + sw + 80, 600); ctx.stroke();
      for (let k = 0; k < 3; k++) {{
        const ox = sx + sw + 82;
        const oy = 485 + k * 84 + Math.sin(t * 3 + k) * 4;
        ctx.fillStyle = oProg > 0.1 ? 'rgba(251,191,36,0.92)' : 'rgba(251,191,36,0.38)';
        drawRoundRect(ox, oy, 108, 62, 12); ctx.fill();
        ctx.fillStyle = '#04070E'; ctx.font = '900 22px NotoSansSC'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(`OUT ${{k + 1}}`, ox + 54, oy + 32);
      }}
      ctx.restore();

      ctx.save();
      ctx.strokeStyle = CFG.sec; ctx.lineWidth = 5; ctx.setLineDash([22, 12]);
      ctx.lineDashOffset = -t * 95; ctx.shadowColor = CFG.sec; ctx.shadowBlur = 18;
      ctx.beginPath(); ctx.moveTo(64, 858); ctx.lineTo(1016, 858); ctx.stroke();
      ctx.restore();
    }}

    function drawAct4(t) {{
      const [k1, k2] = TL_DATA.s4_kpi_beats;
      const p0 = easeOut(clamp01((t - k1) / 0.85));
      const p1 = easeOut(clamp01((t - k2) / 0.75));

      function drawBar(y, ratio, col1, col2, labelRight, prog) {{
        const x = 64, w = 952, h = 44;
        ctx.save();
        ctx.fillStyle = 'rgba(255,255,255,0.06)';
        drawRoundRect(x, y, w, h, 10); ctx.fill();
        const fw = Math.max(14, w * ratio * prog);
        const grad = ctx.createLinearGradient(x, y, x + fw, y);
        grad.addColorStop(0, col1); grad.addColorStop(1, col2);
        ctx.fillStyle = grad; ctx.shadowColor = col2; ctx.shadowBlur = 16;
        drawRoundRect(x, y, fw, h, 10); ctx.fill();

        const sheenU = ((t * 0.70) % 1.4) - 0.2;
        const sx = x + fw * sheenU;
        ctx.save();
        drawRoundRect(x, y, fw, h, 10); ctx.clip();
        ctx.fillStyle = 'rgba(255,255,255,0.24)';
        ctx.beginPath();
        ctx.moveTo(sx - 28, y); ctx.lineTo(sx + 18, y);
        ctx.lineTo(sx - 12, y + h); ctx.lineTo(sx - 58, y + h);
        ctx.closePath(); ctx.fill();
        ctx.restore();

        ctx.shadowBlur = 0; ctx.fillStyle = '#F8FAFC';
        ctx.font = '900 23px NotoSansSC'; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
        ctx.fillText(labelRight, x + w - 18, y + h / 2 + 1);
        ctx.restore();
      }}

      drawBar(642, CFG.c0_old_scale, '#475569', '#64748B', `${{CFG.c0_old_lbl}} ${{CFG.c0_old_val}}`, easeOut(clamp01((t - k1 + 0.2) / 0.55)));
      drawBar(698, CFG.c0_new_scale, CFG.pri, CFG.sec, `${{CFG.c0_new_lbl}} ${{CFG.c0_new_val}}`, p0);
      drawBar(832, CFG.c1_old_scale, '#BE123C', CFG.dng, `${{CFG.c1_old_lbl}} ${{CFG.c1_old_val}}`, easeOut(clamp01((t - k2 + 0.2) / 0.55)));
      drawBar(888, CFG.c1_new_scale, '#0284C7', CFG.pri, `${{CFG.c1_new_lbl}} ${{CFG.c1_new_val}}`, p1);
    }}

    function drawAct5(t) {{
      const be = beatEnvAt(t);
      const yMid = 1018, x0 = 64, w = 952;
      // Distinct dual-phase beat oscilloscope ribbon (avoids duplicating the 48-bar deck below!)
      ctx.save();
      ctx.strokeStyle = `rgba(${{CFG.pr_rgb}},0.22)`;
      ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(x0, yMid); ctx.lineTo(x0 + w, yMid); ctx.stroke();

      for (let layer = 0; layer < 2; layer++) {{
        const col = layer === 0 ? CFG.sec : CFG.pri;
        const amp = (layer === 0 ? 34 : 20) + be.k * (IS_EXPLOSIVE ? 52 : 34) + be.s * 18;
        ctx.strokeStyle = col;
        ctx.lineWidth = layer === 0 ? 4.2 : 2.6;
        ctx.globalAlpha = layer === 0 ? 0.92 : 0.62;
        ctx.shadowColor = col;
        ctx.shadowBlur = layer === 0 ? 18 : 10;
        ctx.beginPath();
        for (let i = 0; i <= 96; i++) {{
          const u = i / 96;
          const env = Math.sin(u * Math.PI);
          const wave = Math.sin(u * (layer === 0 ? 16 : 26) - t * (layer === 0 ? 8.2 : 11.4))
            * Math.cos(u * 5.0 + t * 2.2);
          const px = x0 + u * w;
          const py = yMid + wave * amp * env;
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        }}
        ctx.stroke();
      }}
      ctx.globalAlpha = 1;
      ctx.restore();
    }}

    const proxy = {{ t: 0 }};
    function renderCanvasAt() {{
      const t = proxy.t;
      ctx.clearRect(0, 0, 1080, 1920);
      const s1 = SCENES.s01, s2 = SCENES.s02, s3 = SCENES.s03, s4 = SCENES.s04, s5 = SCENES.s05;
      const activeAct = (t < s2.start) ? 's01' : (t < s3.start ? 's02' : (t < s4.start ? 's03' : (t < s5.start ? 's04' : 's05')));
      drawShockwaves(t);
      drawPerimeterFrame(t, activeAct);
      if (t >= s1.start && t < s1.end + 0.05) drawAct1(t);
      if (t >= s2.start - 0.05 && t < s2.end + 0.05) drawAct2(t);
      if (t >= s3.start - 0.05 && t < s3.end + 0.05) drawAct3(t);
      if (t >= s4.start - 0.05 && t < s4.end + 0.05) drawAct4(t);
      if (t >= s5.start - 0.05) drawAct5(t);
      drawBottomRhythmDeck(t, activeAct);
      drawTransitionSlashes(t);
    }}

    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});

    tl.fromTo('#progress-bar', {{ scaleX: 0 }}, {{ scaleX: 1, duration: TOTAL, ease: 'none' }}, 0);
    tl.fromTo(proxy, {{ t: 0 }}, {{ t: TOTAL, duration: TOTAL, ease: 'none', onUpdate: renderCanvasAt }}, 0);
    tl.fromTo('#bg-grid', {{ x: 0, y: 0 }}, {{ x: -60, y: -120, duration: TOTAL, ease: 'none' }}, 0);
    tl.fromTo('#s1-ghost', {{ scale: 0.88, y: 26 }}, {{ scale: 1.08, y: -26, duration: SCENES.s01.duration, ease: 'none' }}, 0);

    for (const kp of BEATS) {{
      if (kp.kick >= 0.65) {{
        const s = kp.kick >= 1.1 ? 1.85 : 1.42;
        tl.fromTo('#beat-dot', {{ scale: s, opacity: 1 }}, {{ scale: 1.0, opacity: 0.55, duration: 0.22, ease: 'power2.out' }}, kp.t);
      }}
    }}

    const glowColors = {{
      s01: `radial-gradient(circle, rgba(${{CFG.pr_rgb}},0.22) 0%, transparent 62%)`,
      s02: `radial-gradient(circle, rgba(${{CFG.dr_rgb}},0.22) 0%, transparent 62%)`,
      s03: `radial-gradient(circle, rgba(${{CFG.sr_rgb}},0.20) 0%, transparent 62%)`,
      s04: `radial-gradient(circle, rgba(251,191,36,0.18) 0%, transparent 62%)`,
      s05: `radial-gradient(circle, rgba(${{CFG.pr_rgb}},0.20) 0%, transparent 62%)`,
    }};
    for (const sid of ['s01', 's02', 's03', 's04', 's05']) {{
      tl.set('#bg-glow', {{ background: glowColors[sid] }}, SCENES[sid].start);
    }}

    tl.set(['#act-s01', '#act-s02', '#act-s03', '#act-s04', '#act-s05'], {{ opacity: 0 }}, 0);
    tl.fromTo('#act-s01', {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: 'expo.out' }}, 0);
    tl.to('#act-s01', {{ opacity: 0, duration: 0.14, ease: 'power2.in' }}, SCENES.s02.start - 0.10);

    // 1) s01 -> s02: Diagonal blade clip-path wipe
    tl.set('#act-s02', {{ opacity: 1, clipPath: 'polygon(0 0, 0 0, 0 100%, 0 100%)' }}, SCENES.s02.start);
    tl.to('#act-s02', {{ clipPath: 'polygon(0 0, 100% 0, 100% 100%, 0 100%)', duration: 0.36, ease: 'expo.out' }}, SCENES.s02.start);
    tl.to('#act-s02', {{ opacity: 0, scale: 1.08, duration: 0.18, ease: 'power2.in' }}, SCENES.s03.start - 0.16);

    // 2) s02 -> s03: Zoom-through dive
    tl.fromTo('#act-s03', {{ opacity: 0, scale: 0.84 }}, {{ opacity: 1, scale: 1.0, duration: 0.38, ease: 'expo.out' }}, SCENES.s03.start);
    tl.to('#act-s03', {{ opacity: 0, x: -240, duration: 0.18, ease: 'power2.in' }}, SCENES.s04.start - 0.16);

    // 3) s03 -> s04: Sideways whip-pan reveal
    tl.fromTo('#act-s04', {{ opacity: 0, x: 420 }}, {{ opacity: 1, x: 0, duration: 0.34, ease: 'expo.out' }}, SCENES.s04.start);
    tl.to('#act-s04', {{ opacity: 0, duration: 0.16, ease: 'power2.in' }}, SCENES.s05.start - 0.14);

    // 4) s04 -> s05: Vertical curtain reveal
    tl.set('#act-s05', {{ opacity: 1, clipPath: 'inset(100% 0% 0% 0%)' }}, SCENES.s05.start);
    tl.to('#act-s05', {{ clipPath: 'inset(0% 0% 0% 0%)', duration: 0.44, ease: 'expo.out' }}, SCENES.s05.start);

    // <=3 signature beat drops (R4 safe) — edge-only halo & crisp subtle camera punch (never obscures text!)
    const slamTimes = [TL_DATA.s1_res_beat, SCENES.s02.start, SCENES.s04.start];
    for (const st of slamTimes) {{
      tl.fromTo('#kick-flash', {{ opacity: IS_EXPLOSIVE ? 0.62 : 0.36 }}, {{ opacity: 0, duration: 0.24, ease: 'power2.out' }}, st);
      tl.fromTo('#cam-rig', {{ scale: IS_EXPLOSIVE ? 1.028 : 1.016 }}, {{ scale: 1.0, duration: 0.24, ease: 'expo.out' }}, st);
      if (IS_EXPLOSIVE) {{
        tl.fromTo('#rgb-c', {{ opacity: 0.78 }}, {{ opacity: 0, duration: 0.22, ease: 'power2.out' }}, st);
        tl.fromTo('#rgb-m', {{ opacity: 0.60 }}, {{ opacity: 0, duration: 0.20, ease: 'power2.out' }}, st);
      }}
    }}

    tl.fromTo('#s1-hero', {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.32, ease: 'back.out(1.4)' }}, TL_DATA.s1_res_beat);
    tl.fromTo('#s2-wait', {{ scale: 1 }}, {{ scale: 1.08, duration: 0.24, repeat: 9, yoyo: true, ease: 'sine.inOut' }}, SCENES.s02.start + 0.8);

    const [st1, st2, st3] = TL_DATA.s3_step_beats;
    tl.fromTo('#s3-st1', {{ opacity: 0, x: -30 }}, {{ opacity: 1, x: 0, duration: 0.30, ease: 'expo.out' }}, st1);
    tl.fromTo('#s3-st2', {{ opacity: 0, x: -30 }}, {{ opacity: 1, x: 0, duration: 0.30, ease: 'expo.out' }}, st2);
    tl.fromTo('#s3-st3', {{ opacity: 0, x: -30 }}, {{ opacity: 1, x: 0, duration: 0.30, ease: 'expo.out' }}, st3);

    tl.fromTo('#s4-eq', {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.32, ease: 'expo.out' }}, TL_DATA.s4_eq_beat - 0.15);
    tl.fromTo('#s4-loop', {{ strokeDashoffset: 2200 }}, {{ strokeDashoffset: 0, duration: 0.82, ease: 'power2.inOut' }}, TL_DATA.s4_eq_beat);

    tl.fromTo('#s5-l1', {{ opacity: 0, x: -24 }}, {{ opacity: 1, x: 0, duration: 0.32, ease: 'expo.out' }}, SCENES.s05.start + 0.35);
    tl.fromTo('#s5-l2', {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.28, ease: 'expo.out' }}, SCENES.s05.start + 0.90);
    tl.fromTo('#s5-l3', {{ opacity: 0, y: 26, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.36, ease: 'back.out(1.4)' }}, SCENES.s05.start + 1.45);
    tl.fromTo('#s5-note', {{ opacity: 0, x: -20 }}, {{ opacity: 1, x: 0, duration: 0.34, ease: 'expo.out' }}, SCENES.s05.start + 2.25);
    tl.fromTo('#s5-cta', {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.32, ease: 'expo.out' }}, SCENES.s05.start + 3.15);

    for (let i = 0; i < TL_DATA.captions.length; i++) {{
      const c = TL_DATA.captions[i];
      const id = '#cap-' + i;
      const end = c.start + c.duration;
      tl.set(id, {{ opacity: 0 }}, 0);
      tl.fromTo(id, {{ opacity: 0, y: 16, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.20, ease: 'back.out(1.4)' }}, c.start);
      tl.to(id, {{ opacity: 0, y: -10, duration: 0.12, ease: 'power2.in' }}, Math.max(c.start + 0.22, end - 0.12));
    }}

    renderCanvasAt();
    window.__timelines['main'] = tl;
  </script>
</body>
</html>
""")


def master_kinetic_outputs(
    raw_mp4: pathlib.Path,
    timeline: dict,
    out_bgm: pathlib.Path,
    out_nobgm: pathlib.Path,
    bgm_volume: float = 0.60,
) -> None:
    dur = float(timeline["total_duration"])
    vo_wav = pathlib.Path(timeline["vo_wav_path"])
    sfx_wav = pathlib.Path(timeline["sfx_path"])
    bgm_path_str = str(timeline.get("bgm_path") or "")
    bgm_file = pathlib.Path(bgm_path_str) if bgm_path_str else None
    bgm_ss = float(timeline.get("bgm_start_sec", 0.0))
    fade_out_st = max(0.5, dur - 1.45)

    # Always generate clean No-BGM (VO + SFX) version
    fc_nobgm = (
        f"[1:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=1.0[vo];"
        f"[2:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume={SFX_VOL:.2f}[sfx];"
        f"[vo][sfx]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
        f"loudnorm=I=-14:TP=-1.0:LRA=8[a]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(raw_mp4),
            "-i", str(vo_wav),
            "-i", str(sfx_wav),
            "-filter_complex", fc_nobgm,
            "-map", "0:v", "-map", "[a]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-t", f"{dur:.3f}",
            str(out_nobgm),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"[MASTER] No-BGM (VO+SFX) MP4: {out_nobgm.name} ({out_nobgm.stat().st_size / 1024 / 1024:.2f} MB)")

    if bgm_file and bgm_file.is_file():
        bgm_prep = vo_wav.parent / "_bgm_prep.wav"
        # Use stream_loop in case an online loop is slightly shorter than dur
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-stream_loop", "-1",
                "-ss", f"{bgm_ss:.4f}", "-i", str(bgm_file),
                "-t", f"{dur + 0.5:.3f}",
                "-af", "aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=9",
                "-c:a", "pcm_s16le", str(bgm_prep),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        eff_vol = max(0.15, min(1.0, bgm_volume if bgm_volume > 0.35 else bgm_volume * 2.0))
        fc_bgm = (
            f"[1:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=1.0,asplit=2[vo_mix][vo_sc];"
            f"[2:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume={SFX_VOL:.2f}[sfx];"
            f"[3:a]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,"
            f"volume={eff_vol:.2f},afade=t=in:st=0:d=0.35,afade=t=out:st={fade_out_st:.3f}:d=1.45[bgm_raw];"
            f"[bgm_raw][vo_sc]sidechaincompress=threshold=0.042:ratio=4.8:attack=16:release=260:makeup=1.0[bgm_duck];"
            f"[vo_mix][sfx][bgm_duck]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,"
            f"loudnorm=I=-14:TP=-1.0:LRA=8[a]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(raw_mp4),
                "-i", str(vo_wav),
                "-i", str(sfx_wav),
                "-i", str(bgm_prep),
                "-filter_complex", fc_bgm,
                "-map", "0:v", "-map", "[a]",
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-t", f"{dur:.3f}",
                str(out_bgm),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        bgm_prep.unlink(missing_ok=True)
        print(f"[MASTER] BGM + Auto-Ducking MP4: {out_bgm.name} ({out_bgm.stat().st_size / 1024 / 1024:.2f} MB)")
    else:
        shutil.copy2(out_nobgm, out_bgm)
        print(f"[MASTER] No BGM requested -> copied VO+SFX to {out_bgm.name}")
