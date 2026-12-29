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

    v1 = str(s1.get("variant") or "waveform_burst")
    v2 = str(s2.get("variant") or "dense_grid")
    v3 = str(s3.get("variant") or "step_cascade")
    v4 = str(s4.get("variant") or "bar_cards")
    v5 = str(s5.get("variant") or "orbital_thesis")
    bg_motion = str(ep.get("bg_motion") or "grid_drift")
    caption_style = str(ep.get("caption_style") or "spring_pop")
    rhythm_skin = str(ep.get("rhythm_skin") or "minimal_hairline")
    frame_style = str(ep.get("frame_style") or "editorial_left")

    canvas_anims = ep.get("canvas_anims") if isinstance(ep.get("canvas_anims"), dict) else {}
    anti_scenes = (ep.get("anti_homogenization_plan") or {}).get("scenes") or []
    default_trans = ["match_cut_scale", "directional_wipe", "iris_expand", "slide_stack_over", "mask_curtain_wipe"]
    beat_modes = {}
    transitions = {}
    for idx, sc_key in enumerate(("s01", "s02", "s03", "s04", "s05")):
        if idx < len(anti_scenes) and isinstance(anti_scenes[idx], dict):
            beat_modes[sc_key] = str(((anti_scenes[idx].get("beat_sync") or {}).get("mode")) or "downbeat_snap")
            transitions[sc_key] = str(anti_scenes[idx].get("transition") or default_trans[idx])
        else:
            beat_modes[sc_key] = "downbeat_snap"
            transitions[sc_key] = default_trans[idx]

    s4_cards_js = []
    for ci in range(3):
        card = cards[ci]
        raw_g = card.get("gauge_pct")
        try:
            gp = float(raw_g) if raw_g is not None else float(card.get("new_scale", 0.85)) * 100.0
        except Exception:
            gp = 85.0
        s4_cards_js.append({
            "title": _sanitize_no_forbidden(str(card.get("title") or "关键指标")),
            "badge": _sanitize_no_forbidden(str(card.get("badge") or "显著提升")),
            "old_label": _sanitize_no_forbidden(str(card.get("old_label") or "旧版")),
            "old_val": _sanitize_no_forbidden(str(card.get("old_val") or "基准")),
            "new_label": _sanitize_no_forbidden(str(card.get("new_label") or "新版")),
            "new_val": _sanitize_no_forbidden(str(card.get("new_val") or card.get("badge") or "跃迁")),
            "old_scale": max(0.08, min(1.0, float(card.get("old_scale", 0.35)))),
            "new_scale": max(0.10, min(1.0, float(card.get("new_scale", 0.90)))),
            "gauge_pct": max(5.0, min(100.0, gp)),
        })

    s4_data_js = json.dumps({
        "c0_title": s4_cards_js[0]["title"],
        "c0_old_lbl": s4_cards_js[0]["old_label"],
        "c0_old_val": s4_cards_js[0]["old_val"],
        "c0_new_lbl": s4_cards_js[0]["new_label"],
        "c0_new_val": s4_cards_js[0]["new_val"],
        "c0_old_scale": s4_cards_js[0]["old_scale"],
        "c0_new_scale": s4_cards_js[0]["new_scale"],
        "c1_title": s4_cards_js[1]["title"],
        "c1_old_lbl": s4_cards_js[1]["old_label"],
        "c1_old_val": s4_cards_js[1]["old_val"],
        "c1_new_lbl": s4_cards_js[1]["new_label"],
        "c1_new_val": s4_cards_js[1]["new_val"],
        "c1_old_scale": s4_cards_js[1]["old_scale"],
        "c1_new_scale": s4_cards_js[1]["new_scale"],
        "s4_cards": s4_cards_js,
        "s1_tags": [_sanitize_no_forbidden(str(x)) for x in s1_tags],
        "s1_ghost": s1_ghost,
        "s2_labels": [_sanitize_no_forbidden(x) for x in s2_block_labels],
        "s2_neck": _sanitize_no_forbidden(str(s2.get("funnel_neck") or "系统瓶颈")),
        "s3_layers": [_sanitize_no_forbidden(str(x)) for x in s3_layers],
        "s3_core": s3_core,
        "s3_out_short": s3_out[:10],
        "punch": punch_level,
        "pri": pri,
        "sec": sec,
        "dng": dng,
        "pr_rgb": pr_rgb,
        "sr_rgb": sr_rgb,
        "dr_rgb": dr_rgb,
        "canvas_anims": canvas_anims,
        "beat_modes": beat_modes,
        "variants": {"s01": v1, "s02": v2, "s03": v3, "s04": v4, "s05": v5},
        "transitions": transitions,
        "bg_motion": bg_motion,
        "caption_style": caption_style,
        "rhythm_skin": rhythm_skin,
        "frame_style": frame_style,
    }, ensure_ascii=False)

    s1_wave_labels_html = ""
    if v1 == "waveform_burst":
        s1_wave_labels_html = """        <div class="s1-lbl-gpu">
          <span class="sig-name">旧方案真实算力利用</span>
          <span class="sig-val acc-y">未吃满 · 冗余</span>
        </div>
        <div class="s1-lbl-hbm">
          <span class="sig-name">瓶颈开销负载波形</span>
          <span class="sig-val acc-r">满载堵死</span>
        </div>"""

    s2_wall_html = ""
    if v2 == "dense_grid":
        s2_wall_html = f'        <div class="s2-wall-banner">⚠ {html.escape(str(s2.get("funnel_neck") or "系统瓶颈墙"))}</div>'

    s3_zone_labels_html = ""
    if v3 == "step_cascade":
        s3_zone_labels_html = (
            '        <div class="s3-zone-lbl s3-lbl-left">输入切块</div>\n'
            f'        <div class="s3-zone-lbl s3-lbl-mid">{html.escape(s3_core)}</div>\n'
            '        <div class="s3-zone-lbl s3-lbl-right">高速输出</div>\n'
            f'        <div class="s3-softmax-tag">{html.escape(str(s3.get("core_sub") or "CORE PIPELINE"))}</div>'
        )

    s4_bar_labels_html = ""
    if v4 == "bar_cards":
        s4_bar_labels_html = (
            '        <div class="s4-bar-labels">\n'
            f'          <div class="s4-grp-title"><span>{html.escape(str(c0.get("title") or "核心效率"))}</span><span class="acc-g">{html.escape(str(c0.get("badge") or ""))}</span></div>\n'
            '          <div class="s4-grp-spacer"></div>\n'
            f'          <div class="s4-grp-title"><span>{html.escape(str(c1.get("title") or "关键指标"))}</span><span class="acc-c">{html.escape(str(c1.get("badge") or ""))}</span></div>\n'
            '        </div>'
        )

    bg_tween_map = {
        "radial_breathe": (
            "tl.fromTo('#bg-glow', { scale: 0.88 }, { scale: 1.18, duration: 3.4, repeat: Math.max(1, Math.floor(TOTAL / 3.4)), yoyo: true, ease: 'sine.inOut' }, 0);\n"
            "    tl.fromTo('#bg-grid', { opacity: 0.24 }, { opacity: 0.42, duration: 2.8, repeat: Math.max(1, Math.floor(TOTAL / 2.8)), yoyo: true, ease: 'sine.inOut' }, 0);"
        ),
        "scanline_sweep": (
            "tl.fromTo('#bg-grid', { y: 0 }, { y: -240, duration: TOTAL, ease: 'none' }, 0);\n"
            "    tl.fromTo('#bg-glow', { y: -120 }, { y: 260, duration: 5.5, repeat: Math.max(1, Math.floor(TOTAL / 5.5)), yoyo: true, ease: 'sine.inOut' }, 0);"
        ),
        "starfield_parallax": "tl.fromTo('#bg-grid', { scale: 1.0, x: 0, y: 0 }, { scale: 1.16, x: -48, y: -64, duration: TOTAL, ease: 'none' }, 0);",
        "aurora_waves": (
            "tl.fromTo('#bg-glow', { x: -90, y: -40, scale: 1.06 }, { x: 90, y: 70, scale: 1.18, duration: 6.0, repeat: Math.max(1, Math.floor(TOTAL / 6.0)), yoyo: true, ease: 'sine.inOut' }, 0);\n"
            "    tl.fromTo('#bg-grid', { x: 0 }, { x: -60, duration: TOTAL, ease: 'none' }, 0);"
        ),
        "cyber_hex_drift": "tl.fromTo('#bg-grid', { x: 0, y: 0, rotation: 0 }, { x: -80, y: -80, rotation: 3, duration: TOTAL, ease: 'none' }, 0);",
    }
    bg_tween_js = bg_tween_map.get(
        bg_motion,
        "tl.fromTo('#bg-grid', { x: 0, y: 0 }, { x: -60, y: -120, duration: TOTAL, ease: 'none' }, 0);",
    )

    bg_texture_css_map = {
        "radial_breathe": (
            f"background-image: radial-gradient(rgba({pr_rgb},0.16) 1.6px, transparent 1.6px);\n"
            "      background-size: 46px 46px;"
        ),
        "scanline_sweep": (
            f"background-image: repeating-linear-gradient(0deg, rgba({pr_rgb},0.07) 0px, rgba({pr_rgb},0.07) 1px, transparent 1px, transparent 22px);"
        ),
        "cyber_hex_drift": (
            f"background-image: repeating-linear-gradient(30deg, rgba({pr_rgb},0.06) 0px, rgba({pr_rgb},0.06) 1px, transparent 1px, transparent 54px),\n"
            f"        repeating-linear-gradient(-30deg, rgba({sr_rgb},0.05) 0px, rgba({sr_rgb},0.05) 1px, transparent 1px, transparent 54px);"
        ),
        "aurora_waves": "background-image: none; opacity: 0.0;",
        "starfield_parallax": (
            f"background-image: radial-gradient(rgba({sr_rgb},0.22) 1.3px, transparent 1.3px), radial-gradient(rgba({pr_rgb},0.18) 1.2px, transparent 1.2px);\n"
            "      background-size: 118px 118px, 79px 79px;\n"
            "      background-position: 0 0, 38px 52px;"
        ),
    }
    bg_texture_css = bg_texture_css_map.get(
        bg_motion,
        f"background-image: linear-gradient(rgba({pr_rgb},0.08) 1px, transparent 1px), linear-gradient(90deg, rgba({pr_rgb},0.08) 1px, transparent 1px);\n      background-size: 60px 60px;",
    )

    frame_css_extra = ""
    if frame_style == "centered_magazine":
        frame_css_extra = """
    .act-kicker { left: 0; right: 0; justify-content: center; letter-spacing: 0.16em; }
    .act-kicker::before { display: none; }
    .act-title { text-align: center; }"""
    elif frame_style == "bracket_mono":
        frame_css_extra = f"""
    .act-kicker {{ padding: 5px 16px; border-radius: 999px; border: 1px solid rgba({pr_rgb},0.34); background: rgba(4,8,16,0.52); font-size: 22px; }}
    .act-kicker::before {{ display: none; }}"""

    # Quiet, unobtrusive HUD tag instead of shouting BPM pill

    tl_public = {k: v for k, v in timeline.items() if k not in ("bgm_path", "sfx_path", "vo_wav_path")}
    tl_json = json.dumps(tl_public, ensure_ascii=False)

    has_bgm = bool(timeline.get("bgm_path"))
    hud_badge = f"{timeline['bpm']:.0f} BPM" if has_bgm else "2D"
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
      opacity: 0.28; pointer-events: none;
      {bg_texture_css}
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
    /* Subtle perimeter accent only (low presence, zero distraction from main content) */
    #rgb-c, #rgb-m {{
      position: absolute; inset: 0; pointer-events: none; z-index: 34; opacity: 0;
    }}
    #rgb-c {{
      box-shadow:
        inset 10px 0 24px rgba({pr_rgb},0.26),
        inset -10px 0 24px rgba({sr_rgb},0.22);
    }}
    #rgb-m {{
      box-shadow:
        inset 6px 0 16px rgba({dr_rgb},0.18),
        inset -6px 0 16px rgba({pr_rgb},0.18);
    }}
    #kick-flash {{
      position: absolute; inset: 0; z-index: 36; pointer-events: none; opacity: 0;
      background: radial-gradient(ellipse at 50% 45%, transparent 66%, rgba({sr_rgb},0.10) 88%, rgba({pr_rgb},0.14) 100%);
    }}
    .progress-track {{
      position: absolute; left: 0; right: 0; top: 0; height: 4px; z-index: 55;
      background: rgba(255,255,255,0.06);
    }}
    #progress-bar {{
      width: 100%; height: 100%; transform-origin: left center; transform: scaleX(0);
      background: linear-gradient(90deg, {pri}, {sec});
      opacity: 0.72;
    }}
    .hud-tag {{
      position: absolute; right: 44px; top: 42px; z-index: 45;
      display: flex; align-items: center; gap: 8px;
      padding: 4px 12px; border-radius: 999px;
      background: rgba(4,8,16,0.44); border: 1px solid rgba(148,163,184,0.18);
      font-size: 16px; font-weight: 700; letter-spacing: 0.08em; color: rgba(203,213,225,0.76);
    }}
    #beat-dot {{
      width: 6px; height: 6px; border-radius: 50%; background: {sec};
      opacity: 0.65;
    }}
    .hud-left {{
      position: absolute; left: 44px; top: 44px; z-index: 45;
      font-size: 16px; font-weight: 700; letter-spacing: 0.14em; color: rgba(203,213,225,0.72);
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

    .hud-corner {{ position: absolute; width: 22px; height: 22px; z-index: 40; opacity: 0.18; pointer-events: none; }}
    .hc-tl {{ left: 28px; top: 32px; border-left: 1.5px solid {pri}; border-top: 1.5px solid {pri}; }}
    .hc-br {{ right: 28px; bottom: 42px; border-right: 1.5px solid {sec}; border-bottom: 1.5px solid {sec}; }}
    {frame_css_extra}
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
{s1_wave_labels_html}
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
{s2_wall_html}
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
{s3_zone_labels_html}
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
{s4_bar_labels_html}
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

    // Deliberately quiet shockwaves disabled to keep beat-sync presence refined & unobtrusive
    function drawShockwaves(t) {{
      return;
    }}

    // Subtle skin-dependent peripheral ticks (no loud side equalizer rails or glowing full-frame borders)
    function drawPerimeterFrame(t, actId) {{
      const skin = CFG.rhythm_skin || 'minimal_hairline';
      const be = beatEnvAt(t);
      const kick = be.k;
      if (skin === 'minimal_hairline') return;
      ctx.save();
      ctx.strokeStyle = CFG.pri;
      ctx.globalAlpha = 0.12 + kick * 0.16;
      ctx.lineWidth = 1.5;
      const bl = skin === 'waveform_whisper' ? 18 : 26;
      const inset = 22;
      ctx.beginPath();
      ctx.moveTo(inset, inset + bl); ctx.lineTo(inset, inset); ctx.lineTo(inset + bl, inset);
      ctx.moveTo(1080 - inset - bl, inset); ctx.lineTo(1080 - inset, inset); ctx.lineTo(1080 - inset, inset + bl);
      ctx.moveTo(inset, 1920 - inset - bl); ctx.lineTo(inset, 1920 - inset); ctx.lineTo(inset + bl, 1920 - inset);
      ctx.moveTo(1080 - inset - bl, 1920 - inset); ctx.lineTo(1080 - inset, 1920 - inset); ctx.lineTo(1080 - inset, 1920 - inset - bl);
      ctx.stroke();
      ctx.restore();
    }}

    // Dedicated offscreen canvas so procedural RENDERERS' internal globalAlpha resets never leak!
    const procCanvas = document.createElement('canvas');
    procCanvas.width = 936;
    procCanvas.height = 200;
    const procCtx = procCanvas.getContext('2d');

    // Calm, borderless, skin-varied Lower Rhythm Zone (y=1568..1886, 100% clear below captions)
    function drawBottomRhythmDeck(t, actId) {{
      const skin = CFG.rhythm_skin || 'minimal_hairline';
      const be = beatEnvAt(t);
      const kick = be.k;
      const snare = be.s;
      const deckX = 64, deckY = 1568, deckW = 952;

      // Soft procedural 24-preset motif breathing quietly below captions (distinct per act!)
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
          ctx.globalAlpha = 0.22 + kick * 0.05;
          ctx.drawImage(procCanvas, deckX + 8, deckY + 6);
          ctx.restore();
        }}
      }}

      // Skin-specific whisper-quiet beat indicator (4 genuinely distinct silhouettes!)
      if (skin === 'minimal_hairline') {{
        const ry = 1812;
        ctx.save();
        ctx.strokeStyle = `rgba(${{CFG.pr_rgb}},0.18)`;
        ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.moveTo(deckX, ry); ctx.lineTo(deckX + deckW, ry); ctx.stroke();
        const midX = 540, span = 180 + kick * 130;
        ctx.strokeStyle = CFG.sec;
        ctx.globalAlpha = 0.34 + kick * 0.28;
        ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.moveTo(midX - span, ry); ctx.lineTo(midX + span, ry); ctx.stroke();
        ctx.restore();
      }} else if (skin === 'waveform_whisper') {{
        const ry = 1796;
        ctx.save();
        ctx.strokeStyle = CFG.pri;
        ctx.globalAlpha = 0.28 + kick * 0.16;
        ctx.lineWidth = 2;
        ctx.beginPath();
        for (let i = 0; i <= 84; i++) {{
          const u = i / 84;
          const env = Math.sin(u * Math.PI);
          const amp = (8 + kick * 22 + snare * 10) * env;
          const px = deckX + u * deckW;
          const py = ry + Math.sin(u * 18 - t * 6.0) * amp;
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        }}
        ctx.stroke();
        ctx.restore();
      }} else if (skin === 'dot_matrix_pulse') {{
        const ry = 1796, cols = 28;
        ctx.save();
        for (let i = 0; i < cols; i++) {{
          const u = i / (cols - 1);
          const sym = 1.0 - Math.abs(u - 0.5) * 1.6;
          const wv = 0.5 + 0.5 * Math.sin(t * 5.6 + i * 0.45);
          const energy = clamp01(sym * (kick * 0.72 + wv * 0.38));
          const px = deckX + 24 + u * (deckW - 48);
          ctx.fillStyle = energy > 0.65 ? CFG.sec : CFG.pri;
          ctx.globalAlpha = 0.16 + energy * 0.38;
          ctx.beginPath(); ctx.arc(px, ry, 2.5 + energy * 3.5, 0, Math.PI * 2); ctx.fill();
        }}
        ctx.restore();
      }} else {{
        // studio_meter: slim, single-tone, low-contrast 24-bar meter (no heavy box, no yellow caps)
        const bars = 24, gap = 12, specX = deckX + 48, specW = deckW - 96, baseY = 1824;
        const bw = (specW - gap * (bars - 1)) / bars;
        ctx.save();
        for (let i = 0; i < bars; i++) {{
          const u = i / (bars - 1);
          const sym = 1.0 - Math.abs(u - 0.5) * 1.4;
          const wv = 0.5 + 0.5 * Math.sin(t * 6.8 + i * 0.52);
          const h = Math.max(4, (6 + (kick * 0.6 + wv * 0.4) * 34) * Math.max(0.2, sym));
          ctx.fillStyle = CFG.pri;
          ctx.globalAlpha = 0.20 + Math.min(0.24, (h / 40) * 0.22);
          drawRoundRect(specX + i * (bw + gap), baseY - h, bw, h, 3);
          ctx.fill();
        }}
        ctx.restore();
      }}

      // Quiet 5-act step dots along very bottom edge (y=1878)
      const actIds = ['s01', 's02', 's03', 's04', 's05'];
      for (let i = 0; i < 5; i++) {{
        const dx = 472 + i * 34;
        const active = actIds[i] === actId;
        const done = actIds.indexOf(actId) > i;
        ctx.save();
        ctx.fillStyle = active ? CFG.sec : (done ? CFG.pri : 'rgba(148,163,184,0.22)');
        ctx.globalAlpha = active ? 0.72 : 0.42;
        const rw = active ? 18 : 6;
        drawRoundRect(dx - rw / 2, 1876, rw, 4, 2);
        ctx.fill();
        ctx.restore();
      }}
    }}

    // Ultra-slim top/bottom hairline glint on scene cuts (whisper-quiet, never distracting)
    function drawTransitionSlashes(t) {{
      if (!IS_EXPLOSIVE) return;
      const cuts = [SCENES.s02.start, SCENES.s03.start, SCENES.s04.start, SCENES.s05.start];
      for (let i = 0; i < cuts.length; i++) {{
        const dt = t - cuts[i];
        if (dt < -0.04 || dt > 0.28) continue;
        const u = clamp01((dt + 0.04) / 0.32);
        const env = Math.sin(u * Math.PI);
        const col = (i % 2 === 0) ? CFG.sec : CFG.pri;
        const x = u * 1080;
        ctx.save();
        ctx.globalAlpha = env * 0.28;
        ctx.fillStyle = col;
        ctx.fillRect(Math.max(0, x - 140), 4, 180, 3);
        ctx.fillRect(Math.max(0, 1080 - x - 40), 1912, 180, 3);
        ctx.restore();
      }}
    }}

    function drawAct1Waveform(t) {{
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

    function drawAct1Radar(t) {{
      const s = SCENES.s01;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const cx = 540, cy = 675, maxR = 235;
      ctx.save();
      for (let rIdx = 1; rIdx <= 4; rIdx++) {{
        const rr = (maxR * rIdx) / 4;
        ctx.strokeStyle = `rgba(${{CFG.pr_rgb}},${{(0.18 + rIdx * 0.06).toFixed(2)}})`;
        ctx.lineWidth = rIdx === 4 ? 2.5 : 1.5;
        ctx.beginPath(); ctx.arc(cx, cy, rr, 0, Math.PI * 2); ctx.stroke();
      }}
      ctx.strokeStyle = `rgba(${{CFG.pr_rgb}},0.18)`;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(cx - maxR - 20, cy); ctx.lineTo(cx + maxR + 20, cy);
      ctx.moveTo(cx, cy - maxR - 20); ctx.lineTo(cx, cy + maxR + 20);
      ctx.stroke();

      const ang = lt * 1.9 - Math.PI / 2;
      const wg = ctx.createRadialGradient(cx, cy, 10, cx, cy, maxR);
      wg.addColorStop(0, `rgba(${{CFG.sr_rgb}},0.05)`);
      wg.addColorStop(1, `rgba(${{CFG.sr_rgb}},0.34)`);
      ctx.fillStyle = wg;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, maxR, ang - 0.65, ang);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = CFG.sec;
      ctx.lineWidth = 3.5;
      ctx.shadowColor = CFG.sec; ctx.shadowBlur = 16;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.cos(ang) * maxR, cy + Math.sin(ang) * maxR);
      ctx.stroke();
      ctx.shadowBlur = 0;

      const tags = CFG.s1_tags || ['核心突破', '效率跃迁', '底层机制'];
      const blips = [[-132, -88], [136, -64], [18, 128]];
      for (let i = 0; i < 3; i++) {{
        const bx = cx + blips[i][0];
        const by = cy + blips[i][1];
        const blipR = 11 + be.k * 6;
        const col = i === 1 ? '#FBBF24' : (i === 2 ? CFG.sec : CFG.pri);
        ctx.strokeStyle = col;
        ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.arc(bx, by, blipR + 8 + Math.sin(t * 5 + i) * 3, 0, Math.PI * 2); ctx.stroke();
        ctx.fillStyle = col;
        ctx.beginPath(); ctx.arc(bx, by, blipR * 0.62, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#F8FAFC';
        ctx.font = '800 22px NotoSansSC';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'top';
        ctx.fillText(tags[i] || '', bx, by + blipR + 14);
      }}

      ctx.strokeStyle = '#FBBF24';
      ctx.lineWidth = 2.5;
      const lr = 24 + be.k * 8;
      ctx.beginPath(); ctx.arc(cx, cy, lr, 0, Math.PI * 2); ctx.stroke();
      ctx.fillStyle = '#F8FAFC';
      ctx.beginPath(); ctx.arc(cx, cy, 5, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    }}

    function drawAct1OrbitNodes(t) {{
      const s = SCENES.s01;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const cx = 540, cy = 675;
      ctx.save();
      const orbits = [
        {{ rx: 320, ry: 118, tilt: -0.28, col: CFG.pri, dir: 1 }},
        {{ rx: 280, ry: 112, tilt: 0.34, col: CFG.sec, dir: -1 }},
      ];
      for (const orb of orbits) {{
        ctx.save();
        ctx.translate(cx, cy);
        ctx.rotate(orb.tilt);
        ctx.strokeStyle = orb.col;
        ctx.globalAlpha = 0.34 + be.k * 0.25;
        ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.ellipse(0, 0, orb.rx, orb.ry, 0, 0, Math.PI * 2); ctx.stroke();
        ctx.restore();
      }}
      const nodeCoords = [];
      for (let i = 0; i < 6; i++) {{
        const orb = orbits[i % 2];
        const a = lt * (0.95 + (i % 2) * 0.28) * orb.dir + (i * Math.PI) / 3;
        const lx = Math.cos(a) * orb.rx;
        const ly = Math.sin(a) * orb.ry;
        const px = cx + lx * Math.cos(orb.tilt) - ly * Math.sin(orb.tilt);
        const py = cy + lx * Math.sin(orb.tilt) + ly * Math.cos(orb.tilt);
        nodeCoords.push([px, py, i % 3 === 2 ? '#FBBF24' : orb.col]);
        ctx.strokeStyle = orb.col;
        ctx.globalAlpha = 0.28 + be.k * 0.32;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.quadraticCurveTo((cx + px) / 2, (cy + py) / 2 - 28 * orb.dir, px, py);
        ctx.stroke();
      }}
      ctx.globalAlpha = 1;
      for (let i = 0; i < nodeCoords.length; i++) {{
        const [px, py, col] = nodeCoords[i];
        ctx.fillStyle = col;
        ctx.shadowColor = col; ctx.shadowBlur = 16;
        ctx.beginPath(); ctx.arc(px, py, 12 + be.k * 5, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#04070E';
        ctx.shadowBlur = 0;
        ctx.beginPath(); ctx.arc(px, py, 4.5, 0, Math.PI * 2); ctx.fill();
      }}
      const hubR = 68 + be.k * 10;
      const hg = ctx.createRadialGradient(cx, cy, 8, cx, cy, hubR + 28);
      hg.addColorStop(0, `rgba(${{CFG.pr_rgb}},0.55)`);
      hg.addColorStop(1, 'transparent');
      ctx.fillStyle = hg;
      ctx.beginPath(); ctx.arc(cx, cy, hubR + 28, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = 'rgba(8,14,28,0.92)';
      ctx.strokeStyle = CFG.sec;
      ctx.lineWidth = 4;
      ctx.shadowColor = CFG.sec; ctx.shadowBlur = 22;
      ctx.beginPath(); ctx.arc(cx, cy, hubR, 0, Math.PI * 2); ctx.stroke(); ctx.fill();
      ctx.shadowBlur = 0;
      ctx.fillStyle = '#F8FAFC';
      ctx.font = '900 28px NotoSansSC';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(CFG.s1_ghost || 'CORE', cx, cy + 1);
      ctx.restore();
    }}

    function drawAct1HexGrid(t) {{
      const s = SCENES.s01;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const cx0 = 540, cy0 = 675;
      const r = 42;
      const dx = r * 1.78;
      const dy = r * 1.54;
      ctx.save();
      for (let row = -3; row <= 3; row++) {{
        const cols = 5 - (Math.abs(row) >= 2 ? 1 : 0);
        for (let col = -cols; col <= cols; col++) {{
          const hx = cx0 + col * dx + (Math.abs(row) % 2 === 1 ? dx / 2 : 0);
          const hy = cy0 + row * dy;
          if (hx < 96 || hx > 984 || hy < 452 || hy > 900) continue;
          const dist = Math.hypot(hx - cx0, hy - cy0);
          const wave = 0.5 + 0.5 * Math.sin(dist * 0.025 - lt * 5.2);
          const active = wave > 0.72;
          ctx.beginPath();
          for (let k = 0; k < 6; k++) {{
            const a = (Math.PI / 3) * k - Math.PI / 6;
            const px = hx + Math.cos(a) * (r - 4);
            const py = hy + Math.sin(a) * (r - 4);
            if (k === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
          }}
          ctx.closePath();
          ctx.fillStyle = active
            ? `rgba(${{CFG.sr_rgb}},${{(0.22 + be.k * 0.35 + (wave - 0.72) * 0.9).toFixed(2)}})`
            : `rgba(${{CFG.pr_rgb}},${{(0.06 + wave * 0.14).toFixed(2)}})`;
          ctx.strokeStyle = active ? CFG.sec : `rgba(${{CFG.pr_rgb}},0.34)`;
          ctx.lineWidth = active ? 2.8 : 1.3;
          ctx.fill(); ctx.stroke();
        }}
      }}
      ctx.restore();
    }}

    function drawAct1SignalSpectrum(t) {{
      const s = SCENES.s01;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const x0 = 84, w = 912, baseY = 856;
      const bars = 26, gap = 10, bw = (w - gap * (bars - 1)) / bars;
      ctx.save();
      ctx.strokeStyle = `rgba(${{CFG.pr_rgb}},0.22)`;
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(x0, baseY); ctx.lineTo(x0 + w, baseY); ctx.stroke();
      for (let i = 0; i < bars; i++) {{
        const u = i / (bars - 1);
        const bell = Math.exp(-Math.pow((u - 0.52) / 0.34, 2));
        const mod = 0.55 + 0.45 * Math.sin(u * 14 - lt * 4.2 + i * 0.25);
        const h = 38 + (bell * 285 + mod * 90) * (0.72 + be.k * 0.28);
        const grad = ctx.createLinearGradient(0, baseY - h, 0, baseY);
        grad.addColorStop(0, i === 6 || i === 13 || i === 20 ? '#FBBF24' : CFG.sec);
        grad.addColorStop(1, `rgba(${{CFG.pr_rgb}},0.20)`);
        ctx.fillStyle = grad;
        drawRoundRect(x0 + i * (bw + gap), baseY - h, bw, h, 6);
        ctx.fill();
      }}
      // Smooth harmonic envelope curve
      ctx.strokeStyle = '#F8FAFC'; ctx.lineWidth = 3;
      ctx.globalAlpha = 0.65;
      ctx.beginPath();
      for (let i = 0; i <= 52; i++) {{
        const u = i / 52;
        const env = Math.exp(-Math.pow((u - 0.52) / 0.36, 2));
        const px = x0 + u * w;
        const py = baseY - 65 - env * (260 + Math.sin(lt * 3.0 + u * 8) * 28);
        if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }}
      ctx.stroke();
      ctx.globalAlpha = 1;
      const tags = CFG.s1_tags || ['核心突破', '效率跃迁', '底层机制'];
      const marks = [6, 13, 20];
      for (let k = 0; k < 3; k++) {{
        const mx = x0 + marks[k] * (bw + gap) + bw / 2;
        ctx.fillStyle = '#FBBF24';
        ctx.beginPath(); ctx.arc(mx, baseY + 18, 6, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#E2E8F0'; ctx.font = '800 20px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'top';
        ctx.fillText(String(tags[k] || '').slice(0, 6), mx, baseY + 30);
      }}
      ctx.restore();
    }}

    function drawAct1MatrixCascade(t) {{
      const s = SCENES.s01;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const cols = 10, rows = 8;
      const x0 = 104, y0 = 468, cw = 82, ch = 50, gx = 10, gy = 8;
      ctx.save();
      for (let c = 0; c < cols; c++) {{
        const speed = 1.6 + ((c * 37) % 5) * 0.25;
        const head = Math.floor(lt * speed + c * 2.1) % (rows + 3);
        for (let r = 0; r < rows; r++) {{
          const dist = head - r;
          const on = dist >= 0 && dist < 3;
          const isLead = dist === 0;
          const x = x0 + c * (cw + gx), y = y0 + r * (ch + gy);
          ctx.fillStyle = isLead
            ? `rgba(${{CFG.sr_rgb}},${{(0.68 + be.k * 0.25).toFixed(2)}})`
            : on ? `rgba(${{CFG.pr_rgb}},${{(0.34 - dist * 0.08).toFixed(2)}})` : 'rgba(15,23,42,0.45)';
          ctx.strokeStyle = on ? CFG.pri : 'rgba(148,163,184,0.14)';
          ctx.lineWidth = isLead ? 2.2 : 1;
          drawRoundRect(x, y, cw, ch, 8);
          ctx.fill(); ctx.stroke();
        }}
      }}
      // Highlight 3 breakthrough pills floating cleanly across mid-band
      const tags = CFG.s1_tags || ['核心', '突破', '机制'];
      for (let k = 0; k < 3; k++) {{
        const px = 228 + k * 312;
        const py = 560 + k * 105 + Math.sin(t * 2.6 + k) * 6;
        ctx.fillStyle = 'rgba(4,8,16,0.90)';
        ctx.strokeStyle = k === 1 ? '#FBBF24' : CFG.sec;
        ctx.lineWidth = 2.5;
        drawRoundRect(px - 108, py - 24, 216, 48, 24);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#F8FAFC'; ctx.font = '800 22px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(String(tags[k] || '').slice(0, 8), px, py + 1, 192);
      }}
      ctx.restore();
    }}

    function drawAct1Constellation(t) {{
      const s = SCENES.s01;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const cx = 540, cy = 675;
      const pts = [];
      for (let i = 0; i < 14; i++) {{
        const ang = (i / 14) * Math.PI * 2 + Math.sin(lt * 0.4 + i) * 0.08;
        const rad = i % 2 === 0 ? 255 : 152;
        const px = cx + Math.cos(ang) * rad * 1.32;
        const py = cy + Math.sin(ang) * rad * 0.82;
        pts.push([px, py]);
      }}
      ctx.save();
      for (let i = 0; i < pts.length; i++) {{
        for (let j = i + 1; j < pts.length; j++) {{
          const d = Math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]);
          if (d < 220) {{
            ctx.strokeStyle = (i + j) % 3 === 0 ? CFG.sec : CFG.pri;
            ctx.globalAlpha = (1 - d / 220) * (0.42 + be.k * 0.25);
            ctx.lineWidth = 2;
            ctx.beginPath(); ctx.moveTo(pts[i][0], pts[i][1]); ctx.lineTo(pts[j][0], pts[j][1]); ctx.stroke();
          }}
        }}
      }}
      ctx.globalAlpha = 1;
      for (let i = 0; i < pts.length; i++) {{
        const [px, py] = pts[i];
        ctx.fillStyle = i % 4 === 0 ? '#FBBF24' : (i % 2 === 0 ? CFG.sec : CFG.pri);
        ctx.beginPath(); ctx.arc(px, py, i % 4 === 0 ? 9 + be.k * 3 : 6, 0, Math.PI * 2); ctx.fill();
      }}
      // Clean center emblem
      ctx.fillStyle = 'rgba(6,10,20,0.92)';
      ctx.strokeStyle = CFG.pri; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(cx, cy, 62, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#F8FAFC'; ctx.font = '900 24px NotoSansSC';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(CFG.s1_ghost || 'AI', cx, cy + 1, 108);
      ctx.restore();
    }}

    function drawAct1PulseRings(t) {{
      const s = SCENES.s01;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const cx = 540, cy = 675;
      ctx.save();
      for (let k = 0; k < 4; k++) {{
        const phase = (lt * 0.38 + k * 0.25) % 1.0;
        const r = 72 + phase * 210;
        ctx.strokeStyle = k % 2 === 0 ? CFG.pri : CFG.sec;
        ctx.globalAlpha = (1 - phase) * (0.58 + be.k * 0.22);
        ctx.lineWidth = 3 - phase * 1.5;
        ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
      }}
      // Outer rotating dashed azimuth ticks
      ctx.globalAlpha = 0.42;
      ctx.strokeStyle = '#FBBF24'; ctx.lineWidth = 2;
      ctx.setLineDash([8, 16]);
      ctx.beginPath(); ctx.arc(cx, cy, 224, lt * 0.35, lt * 0.35 + Math.PI * 2); ctx.stroke();
      ctx.setLineDash([]);
      ctx.globalAlpha = 1;
      ctx.fillStyle = 'rgba(6,10,20,0.92)';
      ctx.strokeStyle = CFG.sec; ctx.lineWidth = 3.5;
      ctx.beginPath(); ctx.arc(cx, cy, 70 + be.k * 6, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#F8FAFC'; ctx.font = '900 28px NotoSansSC';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(CFG.s1_ghost || 'KEY', cx, cy + 1, 120);
      ctx.restore();
    }}

    function drawAct1(t) {{
      const v = (CFG.variants && CFG.variants.s01) || 'waveform_burst';
      if (v === 'radar') return drawAct1Radar(t);
      if (v === 'orbit_nodes') return drawAct1OrbitNodes(t);
      if (v === 'hex_pulse_grid') return drawAct1HexGrid(t);
      if (v === 'signal_spectrum') return drawAct1SignalSpectrum(t);
      if (v === 'matrix_cascade') return drawAct1MatrixCascade(t);
      if (v === 'constellation_mesh') return drawAct1Constellation(t);
      if (v === 'pulse_rings') return drawAct1PulseRings(t);
      return drawAct1Waveform(t);
    }}

    function drawAct2DenseGrid(t) {{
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

    function drawAct2FunnelChoke(t) {{
      const s = SCENES.s02;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const cx = 540;
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(140, 488); ctx.lineTo(940, 488);
      ctx.lineTo(662, 710); ctx.lineTo(662, 810);
      ctx.lineTo(418, 810); ctx.lineTo(418, 710);
      ctx.closePath();
      ctx.fillStyle = `rgba(${{CFG.dr_rgb}},${{(0.09 + be.k * 0.08).toFixed(2)}})`;
      ctx.strokeStyle = CFG.dng;
      ctx.lineWidth = 4;
      ctx.shadowColor = CFG.dng; ctx.shadowBlur = 18;
      ctx.fill(); ctx.stroke();
      ctx.shadowBlur = 0;

      const labels = CFG.s2_labels || ['瓶颈', '阻塞'];
      for (let i = 0; i < 15; i++) {{
        const row = Math.floor(i / 5);
        const col = i % 5;
        const spread = 138 - row * 28;
        const px = cx + (col - 2) * spread + Math.sin(t * 5.2 + i * 1.4) * 5;
        const py = 542 + row * 56 + Math.abs(Math.sin(t * 4.4 + i)) * 9;
        ctx.fillStyle = i % 2 === 0 ? `rgba(${{CFG.dr_rgb}},0.92)` : 'rgba(234,88,12,0.88)';
        drawRoundRect(px - 42, py - 18, 84, 36, 8);
        ctx.fill();
        ctx.fillStyle = '#FFF';
        ctx.font = '800 17px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(labels[i % labels.length], px, py + 1, 76);
      }}

      ctx.fillStyle = '#FFE4E6';
      ctx.font = '900 24px NotoSansSC';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText((CFG.s2_neck || '瓶颈').slice(0, 8), cx, 760, 224);

      for (let k = 0; k < 4; k++) {{
        const u = (lt * 0.42 + k * 0.25) % 1.0;
        const py = 835 + u * 205;
        ctx.fillStyle = `rgba(${{CFG.pr_rgb}},${{(0.85 - u * 0.35).toFixed(2)}})`;
        drawRoundRect(cx - 28, py - 12, 56, 24, 6);
        ctx.fill();
      }}
      ctx.strokeStyle = `rgba(${{CFG.dr_rgb}},0.42)`;
      ctx.lineWidth = 2; ctx.setLineDash([10, 10]);
      ctx.beginPath();
      ctx.moveTo(418, 814); ctx.lineTo(418, 1052);
      ctx.moveTo(662, 814); ctx.lineTo(662, 1052);
      ctx.stroke();
      ctx.restore();
    }}

    function drawAct2OverloadMeter(t) {{
      const s = SCENES.s02;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const gauges = [
        {{ cx: 310, cy: 745, label: '负载压力', pct: Math.min(0.98, 0.72 + Math.sin(t * 2.4) * 0.14 + be.k * 0.14) }},
        {{ cx: 770, cy: 745, label: '阻塞峰值', pct: Math.min(0.99, 0.78 + Math.cos(t * 2.9) * 0.12 + be.k * 0.14) }},
      ];
      ctx.save();
      for (const g of gauges) {{
        const R = 168;
        ctx.lineWidth = 26; ctx.lineCap = 'round';
        ctx.strokeStyle = 'rgba(255,255,255,0.09)';
        ctx.beginPath(); ctx.arc(g.cx, g.cy, R, Math.PI, Math.PI * 2); ctx.stroke();

        const endA = Math.PI + Math.PI * g.pct;
        const grad = ctx.createLinearGradient(g.cx - R, g.cy, g.cx + R, g.cy);
        grad.addColorStop(0, '#FBBF24');
        grad.addColorStop(0.6, '#EA580C');
        grad.addColorStop(1, CFG.dng);
        ctx.strokeStyle = grad;
        ctx.shadowColor = CFG.dng; ctx.shadowBlur = 18;
        ctx.beginPath(); ctx.arc(g.cx, g.cy, R, Math.PI, endA); ctx.stroke();
        ctx.shadowBlur = 0;

        const nx = g.cx + Math.cos(endA) * (R - 22);
        const ny = g.cy + Math.sin(endA) * (R - 22);
        ctx.strokeStyle = '#F8FAFC'; ctx.lineWidth = 5;
        ctx.beginPath(); ctx.moveTo(g.cx, g.cy); ctx.lineTo(nx, ny); ctx.stroke();
        ctx.fillStyle = CFG.dng;
        ctx.beginPath(); ctx.arc(g.cx, g.cy, 12, 0, Math.PI * 2); ctx.fill();

        ctx.fillStyle = '#F8FAFC';
        ctx.font = '900 44px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
        ctx.fillText(`${{Math.round(g.pct * 100)}}%`, g.cx, g.cy - 28);
        ctx.fillStyle = '#FFE4E6';
        ctx.font = '800 24px NotoSansSC';
        ctx.textBaseline = 'top';
        ctx.fillText(g.label, g.cx, g.cy + 16);
      }}

      const wy0 = 965;
      ctx.fillStyle = `rgba(${{CFG.dr_rgb}},0.08)`;
      drawRoundRect(64, 885, 952, 160, 14); ctx.fill();
      ctx.strokeStyle = CFG.dng; ctx.lineWidth = 4;
      ctx.shadowColor = CFG.dng; ctx.shadowBlur = 14;
      ctx.beginPath();
      for (let x = 80; x <= 1000; x += 8) {{
        const u = (x - 80) / 920;
        const amp = (22 + u * 44) * (0.85 + be.k * 0.35);
        const y = wy0 - Math.sin(u * 26 - lt * 10.5) * amp * 0.65 - Math.cos(u * 11 + lt * 4.5) * amp * 0.35;
        if (x === 80) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }}
      ctx.stroke();
      ctx.restore();
    }}

    function drawAct2PipelineJam(t) {{
      const s = SCENES.s02;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const gateX = 672;
      const labels = CFG.s2_labels || ['等待', '阻塞'];
      ctx.save();
      for (let r = 0; r < 4; r++) {{
        const ty = 545 + r * 140;
        ctx.fillStyle = 'rgba(255,255,255,0.05)';
        drawRoundRect(64, ty - 28, 952, 56, 12); ctx.fill();
        ctx.strokeStyle = `rgba(${{CFG.dr_rgb}},0.35)`; ctx.lineWidth = 2; ctx.stroke();

        for (let k = 0; k < 4; k++) {{
          const stopX = gateX - 66 - k * 124;
          const jitter = Math.sin(t * 7.5 + r * 2 + k) * 4;
          const px = stopX + jitter;
          ctx.fillStyle = (k + r) % 2 === 0 ? `rgba(${{CFG.dr_rgb}},0.92)` : 'rgba(234,88,12,0.88)';
          drawRoundRect(px - 48, ty - 20, 96, 40, 8); ctx.fill();
          ctx.fillStyle = '#FFF';
          ctx.font = '800 17px NotoSansSC';
          ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
          ctx.fillText(labels[(r + k) % labels.length], px, ty + 1);
        }}

        const u = (lt * 0.38 + r * 0.24) % 1.0;
        const ex = gateX + 34 + u * 270;
        ctx.fillStyle = `rgba(${{CFG.pr_rgb}},${{(0.85 - u * 0.4).toFixed(2)}})`;
        drawRoundRect(ex - 20, ty - 14, 40, 28, 7); ctx.fill();
      }}
      ctx.fillStyle = `rgba(${{CFG.dr_rgb}},${{(0.68 + be.k * 0.30).toFixed(2)}})`;
      ctx.shadowColor = CFG.dng; ctx.shadowBlur = 24;
      drawRoundRect(gateX - 10, 495, 20, 520, 10); ctx.fill();
      ctx.shadowBlur = 0;
      ctx.fillStyle = '#FFE4E6';
      ctx.font = '900 24px NotoSansSC';
      ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
      ctx.fillText((CFG.s2_neck || '限流阻塞').slice(0, 8), gateX, 486);
      ctx.restore();
    }}

    function drawAct2MemoryStack(t) {{
      const s = SCENES.s02;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const sx = 320, sw = 440, botY = 1040, topLimit = 630;
      const labels = CFG.s2_labels || ['缓存', '显存', '溢出', '等待'];
      ctx.save();
      // Container walls
      ctx.strokeStyle = 'rgba(148,163,184,0.45)'; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(sx, 500); ctx.lineTo(sx, botY); ctx.lineTo(sx + sw, botY); ctx.lineTo(sx + sw, 500); ctx.stroke();
      // Dashed crimson overflow line
      ctx.strokeStyle = CFG.dng; ctx.lineWidth = 3.5; ctx.setLineDash([14, 10]);
      ctx.beginPath(); ctx.moveTo(110, topLimit); ctx.lineTo(970, topLimit); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = '#FFE4E6'; ctx.font = '900 22px NotoSansSC';
      ctx.textAlign = 'right'; ctx.textBaseline = 'bottom';
      ctx.fillText(`⚠ ${{(CFG.s2_neck || 'OVERFLOW').slice(0, 8)}}`, 968, topLimit - 10);

      // Filling stacked blocks past threshold
      const totalBlocks = 8;
      const vis = Math.min(totalBlocks, Math.floor(easeOut(Math.min(1, lt / 3.8)) * totalBlocks) + 1);
      for (let i = 0; i < vis; i++) {{
        const bh = 52, gap = 8;
        const by = botY - 12 - (i + 1) * (bh + gap);
        const over = by < topLimit;
        const wobble = over ? Math.sin(t * 9.0 + i) * (5 + be.k * 4) : 0;
        ctx.fillStyle = over ? `rgba(${{CFG.dr_rgb}},0.92)` : (i % 2 === 0 ? 'rgba(234,88,12,0.78)' : `rgba(${{CFG.pr_rgb}},0.42)`);
        ctx.strokeStyle = over ? '#FDA4AF' : 'rgba(255,255,255,0.18)';
        ctx.lineWidth = 2;
        drawRoundRect(sx + 18 + wobble, by, sw - 36, bh, 10);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#FFF'; ctx.font = '800 20px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(labels[i % labels.length], sx + sw / 2 + wobble, by + bh / 2 + 1, sw - 60);
      }}
      ctx.restore();
    }}

    function drawAct2DominoFail(t) {{
      const s = SCENES.s02;
      const lt = Math.max(0, t - s.start);
      const labels = CFG.s2_labels || ['误差', '雪球', '阻塞', '崩坏'];
      const count = 6, baseY = 900, startX = 158, stepX = 148;
      ctx.save();
      ctx.strokeStyle = 'rgba(148,163,184,0.35)'; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(64, baseY); ctx.lineTo(1016, baseY); ctx.stroke();
      for (let i = 0; i < count; i++) {{
        const triggerT = 0.45 + i * 0.48;
        const p = easeOut(clamp01((lt - triggerT) / 0.55));
        const angle = p * 0.92;
        const px = startX + i * stepX;
        ctx.save();
        ctx.translate(px, baseY);
        ctx.rotate(angle);
        ctx.fillStyle = p > 0.25 ? `rgba(${{CFG.dr_rgb}},0.88)` : 'rgba(51,65,85,0.85)';
        ctx.strokeStyle = p > 0.25 ? '#FDA4AF' : '#94A3B8';
        ctx.lineWidth = 2.5;
        drawRoundRect(-22, -260, 44, 260, 10);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#FFF'; ctx.font = '800 18px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(`0${{i + 1}}`, 0, -220);
        ctx.restore();

        ctx.fillStyle = p > 0.4 ? '#FFE4E6' : '#CBD5E1';
        ctx.font = '800 20px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'top';
        ctx.fillText(labels[i % labels.length], px, baseY + 18, 120);
      }}
      ctx.fillStyle = '#FFE4E6'; ctx.font = '900 26px NotoSansSC';
      ctx.textAlign = 'center'; ctx.textBaseline = 'top';
      ctx.fillText(`⚠ ${{(CFG.s2_neck || '连锁失效').slice(0, 10)}}`, 540, 520, 720);
      ctx.restore();
    }}

    function drawAct2QueueSpiral(t) {{
      const s = SCENES.s02;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const cx = 540, cy = 765;
      const labels = CFG.s2_labels || ['排队', '等待'];
      ctx.save();
      for (let r = 1; r <= 3; r++) {{
        ctx.strokeStyle = `rgba(${{CFG.dr_rgb}},${{(0.16 + r * 0.12).toFixed(2)}})`;
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(cx, cy, r * 86, 0, Math.PI * 2); ctx.stroke();
      }}
      for (let i = 0; i < 14; i++) {{
        const u = ((lt * 0.35 + i * 0.13) % 1.0);
        const rad = 112 + (i % 3) * 74;
        const ang = u * Math.PI * 2 + i * 0.72;
        const px = cx + Math.cos(ang) * rad;
        const py = cy + Math.sin(ang) * rad;
        ctx.fillStyle = i % 2 === 0 ? `rgba(${{CFG.dr_rgb}},0.88)` : 'rgba(234,88,12,0.82)';
        drawRoundRect(px - 36, py - 16, 72, 32, 8);
        ctx.fill();
        ctx.fillStyle = '#FFF'; ctx.font = '800 16px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(labels[i % labels.length], px, py + 1, 64);
      }}
      // Choked center hub
      ctx.fillStyle = 'rgba(28,8,14,0.95)';
      ctx.strokeStyle = CFG.dng; ctx.lineWidth = 4 + be.k * 2;
      ctx.beginPath(); ctx.arc(cx, cy, 74, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#FFE4E6'; ctx.font = '900 22px NotoSansSC';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText((CFG.s2_neck || '拥堵').slice(0, 6), cx, cy + 1, 128);
      ctx.restore();
    }}

    function drawAct2CrackFracture(t) {{
      const s = SCENES.s02;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const cx = 540, cy = 760;
      const grow = easeOut(Math.min(1, lt / 3.0));
      ctx.save();
      ctx.fillStyle = 'rgba(18,12,18,0.82)';
      ctx.strokeStyle = `rgba(${{CFG.dr_rgb}},${{(0.48 + be.k * 0.25).toFixed(2)}})`;
      ctx.lineWidth = 3;
      drawRoundRect(110, 520, 860, 480, 20);
      ctx.fill(); ctx.stroke();

      // Radiating stress fracture branches
      const branches = [
        [[0,0],[-90,-65],[-210,-120],[-340,-180]],
        [[0,0],[110,-52],[240,-118],[380,-165]],
        [[0,0],[-120,40],[-260,96],[-370,175]],
        [[0,0],[95,70],[215,120],[360,185]],
        [[0,0],[-18,-120],[22,-210]],
        [[0,0],[16,115],[-24,205]],
      ];
      ctx.strokeStyle = CFG.dng; ctx.lineWidth = 4 + be.k * 2;
      ctx.shadowColor = CFG.dng; ctx.shadowBlur = 16;
      for (const br of branches) {{
        ctx.beginPath();
        const segs = Math.max(1, Math.floor((br.length - 1) * grow));
        ctx.moveTo(cx + br[0][0], cy + br[0][1]);
        for (let i = 1; i <= segs; i++) {{
          ctx.lineTo(cx + br[i][0], cy + br[i][1]);
        }}
        ctx.stroke();
      }}
      ctx.shadowBlur = 0;
      ctx.fillStyle = `rgba(${{CFG.dr_rgb}},0.92)`;
      ctx.beginPath(); ctx.arc(cx, cy, 18 + be.k * 8, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#FFE4E6'; ctx.font = '900 26px NotoSansSC';
      ctx.textAlign = 'center'; ctx.textBaseline = 'top';
      ctx.fillText(`⚠ ${{(CFG.s2_neck || '结构过载').slice(0, 10)}}`, cx, 938, 720);
      ctx.restore();
    }}

    function drawAct2(t) {{
      const v = (CFG.variants && CFG.variants.s02) || 'dense_grid';
      if (v === 'funnel_choke') return drawAct2FunnelChoke(t);
      if (v === 'overload_meter') return drawAct2OverloadMeter(t);
      if (v === 'pipeline_jam') return drawAct2PipelineJam(t);
      if (v === 'memory_stack_overflow') return drawAct2MemoryStack(t);
      if (v === 'domino_chain_fail') return drawAct2DominoFail(t);
      if (v === 'queue_spiral') return drawAct2QueueSpiral(t);
      if (v === 'crack_fracture') return drawAct2CrackFracture(t);
      return drawAct2DenseGrid(t);
    }}

    function drawAct3RouterPods(t) {{
      const s = SCENES.s03;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const sx = 140, sy = 645, ox = 932, oy = 645;
      const activeA = Math.floor(lt * 1.6) % 6;
      const activeB = (activeA + 2) % 6;
      ctx.save();
      for (let i = 0; i < 6; i++) {{
        const py = 468 + i * 70;
        const on = (i === activeA || i === activeB);
        const col = on ? (i === activeA ? CFG.sec : CFG.pri) : 'rgba(148,163,184,0.28)';
        ctx.strokeStyle = col;
        ctx.lineWidth = on ? 4 : 1.5;
        ctx.beginPath();
        ctx.moveTo(sx + 48, sy);
        ctx.bezierCurveTo(300, sy, 330, py, 456, py);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(696, py);
        ctx.bezierCurveTo(772, py, 800, oy, ox - 76, oy);
        ctx.stroke();

        ctx.fillStyle = on ? `rgba(${{i === activeA ? CFG.sr_rgb : CFG.pr_rgb}},${{(0.24 + be.k * 0.25).toFixed(2)}})` : 'rgba(15,23,42,0.58)';
        ctx.strokeStyle = col;
        ctx.lineWidth = on ? 3 : 1.5;
        drawRoundRect(458, py - 24, 236, 48, 12);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = on ? '#F8FAFC' : '#94A3B8';
        ctx.font = '800 20px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(`专家通道 0${{i + 1}}`, 576, py + 1);
      }}
      ctx.fillStyle = 'rgba(8,14,28,0.92)';
      ctx.strokeStyle = CFG.pri; ctx.lineWidth = 4;
      ctx.shadowColor = CFG.pri; ctx.shadowBlur = 18;
      ctx.beginPath(); ctx.arc(sx, sy, 48 + be.k * 5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.shadowBlur = 0; ctx.fillStyle = '#F8FAFC'; ctx.font = '900 22px NotoSansSC';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('输入', sx, sy + 1);
      ctx.fillStyle = 'rgba(251,191,36,0.20)';
      ctx.strokeStyle = '#FBBF24'; ctx.lineWidth = 4;
      ctx.shadowColor = '#FBBF24'; ctx.shadowBlur = 18;
      drawRoundRect(ox - 76, oy - 48, 152, 96, 18); ctx.fill(); ctx.stroke();
      ctx.shadowBlur = 0; ctx.fillStyle = '#FEF3C7'; ctx.font = '900 19px NotoSansSC';
      ctx.fillText(CFG.s3_out_short || '输出', ox, oy + 1, 134);
      ctx.restore();
    }}

    function drawAct3DualStream(t) {{
      const s = SCENES.s03;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const cx = 540, cy = 645;
      ctx.save();
      const streams = [{{ y: 515, col: CFG.pri, label: '流 A' }}, {{ y: 775, col: CFG.sec, label: '流 B' }}];
      for (let idx = 0; idx < 2; idx++) {{
        const st = streams[idx];
        ctx.strokeStyle = st.col; ctx.lineWidth = 4; ctx.globalAlpha = 0.52;
        ctx.beginPath();
        ctx.moveTo(78, st.y);
        ctx.bezierCurveTo(280, st.y, 340, cy, cx - 72, cy);
        ctx.stroke();
        ctx.globalAlpha = 1;
        for (let k = 0; k < 3; k++) {{
          const u = (lt * 0.72 + k * 0.33 + idx * 0.16) % 1.0;
          const px = 78 + (cx - 72 - 78) * u;
          const py = st.y + (cy - st.y) * Math.pow(u, 1.8);
          ctx.fillStyle = st.col; ctx.shadowColor = st.col; ctx.shadowBlur = 14;
          ctx.beginPath(); ctx.arc(px, py, 11, 0, Math.PI * 2); ctx.fill();
        }}
        ctx.shadowBlur = 0;
        ctx.fillStyle = st.col; ctx.font = '900 22px NotoSansSC';
        ctx.textAlign = 'left'; ctx.textBaseline = 'bottom';
        ctx.fillText(st.label, 82, st.y - 14);
      }}
      ctx.strokeStyle = '#FBBF24'; ctx.lineWidth = 10 + be.k * 6;
      ctx.shadowColor = '#FBBF24'; ctx.shadowBlur = 22;
      ctx.beginPath(); ctx.moveTo(cx + 76, cy); ctx.lineTo(1002, cy); ctx.stroke();
      const pu = (lt * 1.15) % 1.0;
      ctx.fillStyle = '#F8FAFC';
      ctx.beginPath(); ctx.arc(cx + 76 + pu * (1002 - cx - 76), cy, 10, 0, Math.PI * 2); ctx.fill();
      ctx.shadowBlur = 0;

      const pr = 78 + be.k * 10;
      ctx.fillStyle = 'rgba(8,14,28,0.94)';
      ctx.strokeStyle = CFG.sec; ctx.lineWidth = 4;
      ctx.shadowColor = CFG.sec; ctx.shadowBlur = 24;
      ctx.beginPath();
      ctx.moveTo(cx, cy - pr); ctx.lineTo(cx + pr, cy);
      ctx.lineTo(cx, cy + pr); ctx.lineTo(cx - pr, cy);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.shadowBlur = 0;
      ctx.fillStyle = '#F8FAFC'; ctx.font = '900 24px NotoSansSC';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText((CFG.s3_core || '融合').slice(0, 6), cx, cy + 1);
      ctx.restore();
    }}

    function drawAct3LayeredShield(t) {{
      const s = SCENES.s03;
      const lt = Math.max(0, t - s.start);
      const be = beatEnvAt(t);
      const cx = 540, cy = 645;
      ctx.save();
      const rings = [
        {{ r: 96, col: CFG.sec, dir: 1, segs: 3 }},
        {{ r: 148, col: CFG.pri, dir: -1, segs: 4 }},
        {{ r: 200, col: '#FBBF24', dir: 1, segs: 5 }},
      ];
      for (const rg of rings) {{
        ctx.strokeStyle = rg.col;
        ctx.lineWidth = 8 + be.k * 3;
        ctx.shadowColor = rg.col; ctx.shadowBlur = 14;
        const step = (Math.PI * 2) / rg.segs;
        for (let k = 0; k < rg.segs; k++) {{
          const a0 = lt * 0.7 * rg.dir + k * step;
          ctx.beginPath(); ctx.arc(cx, cy, rg.r, a0, a0 + step * 0.68); ctx.stroke();
        }}
      }}
      ctx.shadowBlur = 0;
      for (let i = 0; i < 4; i++) {{
        const u = (lt * 0.8 + i * 0.25) % 1.0;
        const sy = 520 + i * 82;
        const ex = 88 + u * 238;
        ctx.strokeStyle = CFG.dng; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.moveTo(ex - 36, sy); ctx.lineTo(ex, sy); ctx.stroke();
        if (u > 0.88) {{
          ctx.fillStyle = CFG.dng;
          ctx.beginPath(); ctx.arc(328, sy, 8 + be.k * 5, 0, Math.PI * 2); ctx.fill();
        }}
      }}
      ctx.strokeStyle = CFG.sec; ctx.lineWidth = 6;
      ctx.shadowColor = CFG.sec; ctx.shadowBlur = 16;
      ctx.beginPath(); ctx.moveTo(cx + 206, cy); ctx.lineTo(1002, cy); ctx.stroke();
      ctx.shadowBlur = 0;
      ctx.fillStyle = 'rgba(8,14,28,0.92)';
      ctx.beginPath(); ctx.arc(cx, cy, 62, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#F8FAFC'; ctx.font = '900 24px NotoSansSC';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText((CFG.s3_core || '核心').slice(0, 5), cx, cy + 1);
      ctx.restore();
    }}

    function drawAct3(t) {{
      const v = (CFG.variants && CFG.variants.s03) || 'step_cascade';
      if (v === 'router_pods') return drawAct3RouterPods(t);
      if (v === 'dual_stream_fusion') return drawAct3DualStream(t);
      if (v === 'layered_shield') return drawAct3LayeredShield(t);
      return drawAct3StepCascade(t);
    }}

    function drawAct3StepCascade(t) {{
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

    function drawAct4BarCards(t) {{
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

    function drawAct4RadialGauges(t) {{
      const [k1, k2] = TL_DATA.s4_kpi_beats;
      const cards = CFG.s4_cards || [];
      const xs = [220, 540, 860];
      const cy = 775, R = 114;
      const cols = [CFG.sec, CFG.pri, '#FBBF24'];
      const starts = [k1 - 0.15, k1 + 0.15, k2 - 0.10];
      ctx.save();
      for (let i = 0; i < 3; i++) {{
        const c = cards[i] || {{ title: '指标', badge: 'UP', gauge_pct: 85 }};
        const prog = easeOut(clamp01((t - starts[i]) / 0.90));
        const pct = Math.max(0.12, Math.min(1.0, (c.gauge_pct || 85) / 100.0)) * prog;
        ctx.strokeStyle = 'rgba(255,255,255,0.10)';
        ctx.lineWidth = 22; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.arc(xs[i], cy, R, 0, Math.PI * 2); ctx.stroke();

        const a0 = -Math.PI / 2;
        const a1 = a0 + Math.PI * 2 * pct;
        ctx.strokeStyle = cols[i];
        ctx.shadowColor = cols[i]; ctx.shadowBlur = 18;
        ctx.beginPath(); ctx.arc(xs[i], cy, R, a0, a1); ctx.stroke();
        ctx.shadowBlur = 0;

        const ex = xs[i] + Math.cos(a1) * R;
        const ey = cy + Math.sin(a1) * R;
        ctx.fillStyle = '#F8FAFC';
        ctx.beginPath(); ctx.arc(ex, ey, 9, 0, Math.PI * 2); ctx.fill();

        ctx.fillStyle = cols[i];
        ctx.font = '900 34px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(String(c.badge || '').slice(0, 7), xs[i], cy + 2);
        ctx.fillStyle = '#E2E8F0';
        ctx.font = '800 24px NotoSansSC';
        ctx.textBaseline = 'top';
        ctx.fillText(String(c.title || '').slice(0, 8), xs[i], cy + R + 24);
      }}
      ctx.restore();
    }}

    function drawAct4SplitMetrics(t) {{
      const [k1, k2] = TL_DATA.s4_kpi_beats;
      const cards = CFG.s4_cards || [];
      const be = beatEnvAt(t);
      ctx.save();
      ctx.fillStyle = `rgba(${{CFG.dr_rgb}},0.07)`;
      drawRoundRect(64, 600, 456, 376, 18); ctx.fill();
      ctx.strokeStyle = `rgba(${{CFG.dr_rgb}},0.35)`; ctx.lineWidth = 2; ctx.stroke();

      ctx.fillStyle = `rgba(${{CFG.sr_rgb}},0.08)`;
      drawRoundRect(560, 600, 456, 376, 18); ctx.fill();
      ctx.strokeStyle = `rgba(${{CFG.sr_rgb}},0.48)`; ctx.lineWidth = 2.5; ctx.stroke();

      ctx.strokeStyle = CFG.sec; ctx.lineWidth = 4 + be.k * 3;
      ctx.shadowColor = CFG.sec; ctx.shadowBlur = 18;
      ctx.beginPath(); ctx.moveTo(540, 600); ctx.lineTo(540, 976); ctx.stroke();
      ctx.shadowBlur = 0;

      ctx.font = '900 24px NotoSansSC'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillStyle = CFG.dng; ctx.fillText('OLD · 旧方案', 292, 642);
      ctx.fillStyle = CFG.sec; ctx.fillText('NEW · 新突破', 788, 642);

      for (let i = 0; i < 3; i++) {{
        const c = cards[i] || {{ title: '指标', old_val: '基准', new_val: '跃迁' }};
        const ry = 716 + i * 96;
        const p = easeOut(clamp01((t - (i === 0 ? k1 - 0.1 : (i === 1 ? k1 + 0.15 : k2))) / 0.55));
        ctx.globalAlpha = p;
        ctx.fillStyle = '#94A3B8'; ctx.font = '700 21px NotoSansSC';
        ctx.fillText(String(c.title || '').slice(0, 8), 292, ry - 18);
        ctx.fillStyle = '#FFE4E6'; ctx.font = '900 32px NotoSansSC';
        ctx.fillText(String(c.old_val || '基准').slice(0, 8), 292, ry + 18);

        ctx.fillStyle = '#F8FAFC'; ctx.font = '700 21px NotoSansSC';
        ctx.fillText(String(c.title || '').slice(0, 8), 788, ry - 18);
        ctx.fillStyle = i === 2 ? '#FBBF24' : CFG.sec; ctx.font = '900 34px NotoSansSC';
        ctx.fillText(String(c.new_val || c.badge || '跃迁').slice(0, 8), 788, ry + 18);
      }}
      ctx.globalAlpha = 1;
      ctx.restore();
    }}

    function drawAct4VersusMatrix(t) {{
      const s = SCENES.s04;
      const lt = Math.max(0, t - s.start);
      const cards = CFG.s4_cards || [];
      const activeRow = Math.floor(lt * 1.4) % 3;
      ctx.save();
      for (let i = 0; i < 3; i++) {{
        const c = cards[i] || {{ title: '指标', badge: 'UP', old_scale: 0.4, new_scale: 0.9 }};
        const y = 606 + i * 124;
        const on = (i === activeRow);
        ctx.fillStyle = on ? `rgba(${{CFG.pr_rgb}},0.14)` : 'rgba(15,23,42,0.56)';
        ctx.strokeStyle = on ? CFG.sec : 'rgba(148,163,184,0.24)';
        ctx.lineWidth = on ? 3 : 1.5;
        drawRoundRect(64, y, 952, 102, 16);
        ctx.fill(); ctx.stroke();

        ctx.fillStyle = '#F8FAFC'; ctx.font = '900 26px NotoSansSC';
        ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
        ctx.fillText(String(c.title || '').slice(0, 9), 92, y + 32);

        const bx = 92, bw = 620;
        ctx.fillStyle = `rgba(${{CFG.dr_rgb}},0.55)`;
        drawRoundRect(bx, y + 58, bw * (c.old_scale || 0.35), 14, 7); ctx.fill();
        ctx.fillStyle = on ? CFG.sec : CFG.pri;
        drawRoundRect(bx, y + 78, bw * (c.new_scale || 0.90), 14, 7); ctx.fill();

        ctx.fillStyle = on ? CFG.sec : 'rgba(56,189,248,0.22)';
        drawRoundRect(756, y + 26, 232, 50, 12); ctx.fill();
        ctx.fillStyle = on ? '#041016' : '#F8FAFC';
        ctx.font = '900 26px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(String(c.badge || '').slice(0, 8), 872, y + 52);
      }}
      ctx.restore();
    }}

    function drawAct4(t) {{
      const v = (CFG.variants && CFG.variants.s04) || 'bar_cards';
      if (v === 'radial_gauges') return drawAct4RadialGauges(t);
      if (v === 'split_metrics') return drawAct4SplitMetrics(t);
      if (v === 'versus_matrix') return drawAct4VersusMatrix(t);
      return drawAct4BarCards(t);
    }}

    function drawAct5OrbitalThesis(t) {{
      const be = beatEnvAt(t);
      const cx = 540, cy = 1018;
      ctx.save();
      const rings = [{{ rx: 410, ry: 48, col: CFG.pri, dir: 1 }}, {{ rx: 280, ry: 34, col: CFG.sec, dir: -1 }}];
      for (const rg of rings) {{
        ctx.strokeStyle = rg.col;
        ctx.globalAlpha = 0.50 + be.k * 0.32;
        ctx.lineWidth = 3;
        ctx.beginPath(); ctx.ellipse(cx, cy, rg.rx, rg.ry, 0, 0, Math.PI * 2); ctx.stroke();
        for (let k = 0; k < 2; k++) {{
          const a = t * 1.45 * rg.dir + k * Math.PI;
          const px = cx + Math.cos(a) * rg.rx;
          const py = cy + Math.sin(a) * rg.ry;
          ctx.globalAlpha = 1;
          ctx.fillStyle = k === 0 ? '#FBBF24' : rg.col;
          ctx.shadowColor = ctx.fillStyle; ctx.shadowBlur = 16;
          ctx.beginPath(); ctx.arc(px, py, 9 + be.k * 4, 0, Math.PI * 2); ctx.fill();
          ctx.shadowBlur = 0;
        }}
      }}
      ctx.restore();
    }}

    function drawAct5SplitVerdict(t) {{
      const be = beatEnvAt(t);
      const y = 1018;
      ctx.save();
      ctx.strokeStyle = 'rgba(148,163,184,0.48)';
      ctx.lineWidth = 4; ctx.setLineDash([16, 12]);
      ctx.beginPath(); ctx.moveTo(64, y); ctx.lineTo(440, y); ctx.stroke();
      ctx.setLineDash([]);

      ctx.strokeStyle = CFG.sec; ctx.lineWidth = 6 + be.k * 3;
      ctx.shadowColor = CFG.sec; ctx.shadowBlur = 18;
      ctx.beginPath(); ctx.moveTo(440, y); ctx.lineTo(980, y); ctx.stroke();
      for (let i = 0; i < 4; i++) {{
        const cx = 560 + ((t * 190 + i * 110) % 420);
        ctx.strokeStyle = i % 2 === 0 ? '#FBBF24' : CFG.pri;
        ctx.lineWidth = 4;
        ctx.beginPath();
        ctx.moveTo(cx - 22, y - 28); ctx.lineTo(cx + 8, y); ctx.lineTo(cx - 22, y + 28);
        ctx.stroke();
      }}
      ctx.restore();
    }}

    function drawAct5(t) {{
      const v = (CFG.variants && CFG.variants.s05) || 'orbital_thesis';
      if (v === 'orbital_thesis') return drawAct5OrbitalThesis(t);
      if (v === 'split_verdict') return drawAct5SplitVerdict(t);
      const be = beatEnvAt(t);
      const yMid = 1018, x0 = 64, w = 952;
      ctx.save();
      ctx.fillStyle = `rgba(${{CFG.pr_rgb}},0.55)`;
      ctx.font = '900 44px NotoSansSC';
      ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
      ctx.fillText('“', x0, yMid - 42);
      ctx.textAlign = 'right';
      ctx.fillText('”', x0 + w, yMid + 42);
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
    {bg_tween_js}
    tl.fromTo('#s1-ghost', {{ scale: 0.88, y: 26 }}, {{ scale: 1.08, y: -26, duration: SCENES.s01.duration, ease: 'none' }}, 0);

    for (const kp of BEATS) {{
      if (kp.kick >= 0.80) {{
        tl.fromTo('#beat-dot', {{ scale: 1.24, opacity: 0.9 }}, {{ scale: 1.0, opacity: 0.52, duration: 0.24, ease: 'power2.out' }}, kp.t);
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

    function addActTransition(prevSel, nextSel, transName, tCut) {{
      const name = transName || 'directional_wipe';
      if (name === 'directional_wipe' || name === 'pendulum_wipe') {{
        tl.to(prevSel, {{ opacity: 0, duration: 0.14, ease: 'power2.in' }}, tCut - 0.12);
        tl.set(nextSel, {{ opacity: 1, clipPath: 'polygon(0 0, 0 0, 0 100%, 0 100%)' }}, tCut);
        tl.to(nextSel, {{ clipPath: 'polygon(0 0, 100% 0, 100% 100%, 0 100%)', duration: 0.36, ease: 'expo.out' }}, tCut);
      }} else if (name === 'match_cut_scale' || name === 'hard_cut_beat') {{
        tl.to(prevSel, {{ opacity: 0, scale: 1.08, duration: 0.16, ease: 'power2.in' }}, tCut - 0.14);
        tl.fromTo(nextSel, {{ opacity: 0, scale: 0.86 }}, {{ opacity: 1, scale: 1.0, duration: 0.36, ease: 'expo.out' }}, tCut);
      }} else if (name === 'slide_stack_over' || name === 'glitch_slice_brief') {{
        tl.to(prevSel, {{ opacity: 0, x: -260, duration: 0.18, ease: 'power2.in' }}, tCut - 0.15);
        tl.fromTo(nextSel, {{ opacity: 0, x: 420 }}, {{ opacity: 1, x: 0, duration: 0.34, ease: 'expo.out' }}, tCut);
      }} else if (name === 'iris_expand' || name === 'spotlight_iris_cut') {{
        tl.to(prevSel, {{ opacity: 0, duration: 0.16, ease: 'power2.in' }}, tCut - 0.14);
        tl.set(nextSel, {{ opacity: 1, clipPath: 'circle(0% at 50% 45%)' }}, tCut);
        tl.to(nextSel, {{ clipPath: 'circle(110% at 50% 45%)', duration: 0.42, ease: 'expo.out' }}, tCut);
      }} else if (name === 'soft_crossfade' || name === 'prism_blur_dissolve') {{
        tl.to(prevSel, {{ opacity: 0, scale: 0.96, duration: 0.24, ease: 'power2.inOut' }}, tCut - 0.18);
        tl.fromTo(nextSel, {{ opacity: 0, scale: 1.04 }}, {{ opacity: 1, scale: 1.0, duration: 0.38, ease: 'power2.out' }}, tCut);
      }} else {{
        tl.to(prevSel, {{ opacity: 0, duration: 0.16, ease: 'power2.in' }}, tCut - 0.14);
        tl.set(nextSel, {{ opacity: 1, clipPath: 'inset(100% 0% 0% 0%)' }}, tCut);
        tl.to(nextSel, {{ clipPath: 'inset(0% 0% 0% 0%)', duration: 0.44, ease: 'expo.out' }}, tCut);
      }}
    }}

    tl.set(['#act-s01', '#act-s02', '#act-s03', '#act-s04', '#act-s05'], {{ opacity: 0 }}, 0);
    tl.fromTo('#act-s01', {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: 'expo.out' }}, 0);
    const TR = CFG.transitions || {{}};
    addActTransition('#act-s01', '#act-s02', TR.s02 || 'directional_wipe', SCENES.s02.start);
    addActTransition('#act-s02', '#act-s03', TR.s03 || 'match_cut_scale', SCENES.s03.start);
    addActTransition('#act-s03', '#act-s04', TR.s04 || 'slide_stack_over', SCENES.s04.start);
    addActTransition('#act-s04', '#act-s05', TR.s05 || 'mask_curtain_wipe', SCENES.s05.start);

    // <=3 whisper-quiet beat drops (low presence, refined polish)
    const slamTimes = [TL_DATA.s1_res_beat, SCENES.s02.start, SCENES.s04.start];
    for (const st of slamTimes) {{
      tl.fromTo('#kick-flash', {{ opacity: IS_EXPLOSIVE ? 0.14 : 0.06 }}, {{ opacity: 0, duration: 0.28, ease: 'power2.out' }}, st);
      tl.fromTo('#cam-rig', {{ scale: IS_EXPLOSIVE ? 1.008 : 1.004 }}, {{ scale: 1.0, duration: 0.28, ease: 'power2.out' }}, st);
      if (IS_EXPLOSIVE) {{
        tl.fromTo('#rgb-c', {{ opacity: 0.22 }}, {{ opacity: 0, duration: 0.22, ease: 'power2.out' }}, st);
        tl.fromTo('#rgb-m', {{ opacity: 0.14 }}, {{ opacity: 0, duration: 0.20, ease: 'power2.out' }}, st);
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

    const capStyle = CFG.caption_style || 'spring_pop';
    for (let i = 0; i < TL_DATA.captions.length; i++) {{
      const c = TL_DATA.captions[i];
      const id = '#cap-' + i;
      const end = c.start + c.duration;
      tl.set(id, {{ opacity: 0 }}, 0);
      if (capStyle === 'kinetic_slide') {{
        tl.fromTo(id, {{ opacity: 0, x: -48 }}, {{ opacity: 1, x: 0, duration: 0.22, ease: 'expo.out' }}, c.start);
        tl.to(id, {{ opacity: 0, x: 34, duration: 0.12, ease: 'power2.in' }}, Math.max(c.start + 0.24, end - 0.12));
      }} else if (capStyle === 'neon_flip') {{
        tl.fromTo(id, {{ opacity: 0, scaleY: 0.2, y: 12 }}, {{ opacity: 1, scaleY: 1, y: 0, duration: 0.22, ease: 'back.out(1.6)' }}, c.start);
        tl.to(id, {{ opacity: 0, scaleY: 0.3, duration: 0.12, ease: 'power2.in' }}, Math.max(c.start + 0.24, end - 0.12));
      }} else if (capStyle === 'zoom_punch' || capStyle === 'slam_shock') {{
        tl.fromTo(id, {{ opacity: 0, scale: 1.24 }}, {{ opacity: 1, scale: 1, duration: 0.18, ease: 'expo.out' }}, c.start);
        tl.to(id, {{ opacity: 0, scale: 0.92, duration: 0.12, ease: 'power2.in' }}, Math.max(c.start + 0.22, end - 0.12));
      }} else if (capStyle === 'whip_snap') {{
        tl.fromTo(id, {{ opacity: 0, x: 56, skewX: -8 }}, {{ opacity: 1, x: 0, skewX: 0, duration: 0.20, ease: 'expo.out' }}, c.start);
        tl.to(id, {{ opacity: 0, x: -36, duration: 0.12, ease: 'power2.in' }}, Math.max(c.start + 0.22, end - 0.12));
      }} else if (capStyle === 'glitch_pop' || capStyle === 'electric_rough') {{
        tl.fromTo(id, {{ opacity: 0, x: -14, scale: 1.06 }}, {{ opacity: 1, x: 0, scale: 1, duration: 0.16, ease: 'steps(3)' }}, c.start);
        tl.to(id, {{ opacity: 0, x: 12, duration: 0.10, ease: 'power2.in' }}, Math.max(c.start + 0.22, end - 0.10));
      }} else if (capStyle === 'type_reveal') {{
        tl.fromTo(id, {{ opacity: 1, clipPath: 'inset(0 100% 0 0)' }}, {{ opacity: 1, clipPath: 'inset(0 0% 0 0)', duration: 0.28, ease: 'power2.out' }}, c.start);
        tl.to(id, {{ opacity: 0, y: -8, duration: 0.12, ease: 'power2.in' }}, Math.max(c.start + 0.30, end - 0.12));
      }} else {{
        tl.fromTo(id, {{ opacity: 0, y: 16, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.20, ease: 'back.out(1.4)' }}, c.start);
        tl.to(id, {{ opacity: 0, y: -10, duration: 0.12, ease: 'power2.in' }}, Math.max(c.start + 0.22, end - 0.12));
      }}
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
