#!/usr/bin/env python3
"""Zero-PPT Full-Bleed Kinetic 2D Showcase with Auto-Collected BGM & Beat Sync.

Upgrades over the previous 2D card showcase:
  1. Auto-collects a fresh royalty-free BGM every run via scripts/bgm_collector.py
     (Openverse live CC0/commercial API -> video-shotcraft Mixkit pack -> local fallback).
  2. Analyzes the collected BGM with scripts/beat_analyzer.py (HPSS + least-squares grid
     + 3-band kick/snare/hihat + RMS). Automatically falls back to the Mixkit pack if an
     online track lacks a clean beat grid (kick_match_rate < 0.45 or med_res_ms > 25ms).
  3. Zero-PPT full-bleed 1080x1920 visual engine:
       - NO repetitive outer rounded .stage-panel slide boxes!
       - Deterministic 2D <canvas id="fx-canvas"> driven strictly by GSAP timeline proxy `t`
         (dual live oscilloscope waveforms, physical HBM traffic pile-up & rebound,
          8x8 matrix slicing into SRAM flying tiles + online Softmax bell curve,
          angled liquid-fill comparison bars + sheen, and 32-bar beat-driven visualizer).
       - 4 distinct inter-scene transitions: diagonal clip-path blade wipe, zoom-through dive,
         horizontal whip-pan, and vertical curtain reveal (+ <=3 restrained kick flashes).
       - Rolling numeric odometers (1.0x -> 4.0x, 100% -> 10%, 0.00%) & hand-drawn SVG loop.
  4. Upgraded per-act expressive voiceover (zh-CN-YunjianNeural + broadcast EQ/comp/de-ess)
     + FFmpeg sidechaincompress auto-ducking + pre-normalized BGM + dual delivery
     (BGM version + No-BGM VO+SFX version) + post-render cross-correlation sync check.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import pathlib
import random
import re
import shutil
import struct
import subprocess
import sys
import wave

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
FACTORY_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import bgm_collector  # noqa: E402

SLUG = "showcase_kinetic_autobgm_flashattn"
BUILD_DIR = FACTORY_ROOT / "builds" / SLUG
OUT_DIR = BUILD_DIR / "output"
AUDIO_DIR = BUILD_DIR / "assets" / "audio"
COVER_DIR = BUILD_DIR / "cover_3x4"
SHARED_FONT = FACTORY_ROOT / "assets" / "fonts" / "NotoSansSC-VF.ttf"
SHARED_GSAP = FACTORY_ROOT / "assets" / "js" / "gsap.min.js"
HF_CLI = os.environ.get("HF_CLI") or r"C:\Users\Haokun LI\.gemini\config\skills\hyperframes\scripts\plugin-cli.mjs"

VOICE = "zh-CN-YunjianNeural"
BGM_BASE_VOL = 0.62   # applied after BGM pre-normalization to -16 LUFS
SFX_VOL = 0.52

SCENES = [
    {
        "id": "s01",
        "kicker": "底层架构解密 · 01",
        "title_l1": "算力明明没吃满",
        "title_l2": "怎么凭空提速 ",
        "title_accent": "4 倍？",
        "prosody": {"rate": "+16%", "pitch": "+3Hz", "volume": "+4%"},
        "narration": "算力明明没吃满，大模型训练却能凭空提速四倍？一分钟看懂 FlashAttention 怎么绕开显存墙。",
        "captions": [
            ("算力明明没吃满", ["没吃满"], "cyan"),
            ("训练却能凭空提速 4 倍？", ["提速 4 倍"], "lime"),
            ("一分钟看懂 FlashAttention", ["FlashAttention"], "cyan"),
            ("怎么绕开显卡显存墙", ["显存墙"], "lime"),
        ],
    },
    {
        "id": "s02",
        "kicker": "痛点 · HBM 显存墙",
        "title_l1": "反复搬砖",
        "title_l2": "全卡死在 ",
        "title_accent": "慢速读写",
        "prosody": {"rate": "+11%", "pitch": "-2Hz", "volume": "+2%"},
        "narration": "旧方案最大痛点是反复搬砖：每算完一步，都要把庞大矩阵写回慢速显存，算力只能干等带宽。",
        "captions": [
            ("旧方案痛点是反复搬砖", ["反复搬砖"], "orange"),
            ("每步都要写回庞大矩阵", ["庞大矩阵"], "orange"),
            ("慢速 HBM 显存直接堵死", ["直接堵死"], "orange"),
            ("算力单元只能干等带宽", ["干等带宽"], "orange"),
        ],
    },
    {
        "id": "s03",
        "kicker": "破局 · 片上 SRAM 分块融合",
        "title_l1": "切块驻留",
        "title_l2": "高速缓存 ",
        "title_accent": "一次算完",
        "prosody": {"rate": "+15%", "pitch": "+1Hz", "volume": "+4%"},
        "narration": "破局只要三步：数据切进高速片上缓存 SRAM，融合在线归一化算子，中间结果彻底不写回。",
        "captions": [
            ("破局只要三步", ["三步"], "cyan"),
            ("① 数据切进高速缓存 SRAM", ["SRAM"], "cyan"),
            ("② 融合在线归一化算子", ["融合"], "lime"),
            ("③ 中间结果彻底不写回", ["彻底不写回"], "lime"),
        ],
    },
    {
        "id": "s04",
        "kicker": "实测 · 硬件感知跃迁",
        "title_l1": "不改公式",
        "title_l2": "性能与显存 ",
        "title_accent": "双爆发",
        "prosody": {"rate": "+18%", "pitch": "+4Hz", "volume": "+6%"},
        "narration": "不改一行数学公式，训练整体提速四倍，中间显存暴降百分之九十，结果严格数学等价！",
        "captions": [
            ("不改一行数学公式", ["数学公式"], "cyan"),
            ("训练整体提速 4 倍", ["提速 4 倍"], "lime"),
            ("中间显存暴降 90%", ["暴降 90%"], "lime"),
            ("输出结果严格数学等价", ["严格数学等价"], "cyan"),
        ],
    },
    {
        "id": "s05",
        "kicker": "总结 · IO-AWARE",
        "title_l1": "懂硬件搬运",
        "title_l2": "比猛堆算力 ",
        "title_accent": "更管用",
        "prosody": {"rate": "+8%", "pitch": "-1Hz", "volume": "+2%"},
        "narration": "记住这个底层逻辑：减少数据搬运，往往比盲目堆算力更管用。关注我，下期继续拆解硬核 AI。",
        "captions": [
            ("记住这个底层逻辑", ["底层逻辑"], "cyan"),
            ("减少数据搬运", ["减少数据搬运"], "lime"),
            ("比盲目堆算力更管用", ["更管用"], "lime"),
            ("关注我 · 拆解更多硬核 AI", ["硬核 AI"], "cyan"),
        ],
    },
]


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


def probe_duration(path: pathlib.Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        text=True,
    ).strip()
    return float(out)


def analyze_audio_beats(bgm_path: pathlib.Path, out_json: pathlib.Path, target_dur: float = 44.0) -> dict:
    analyzer = SCRIPT_DIR / "beat_analyzer.py"
    subprocess.run(
        [
            "uv", "run", "--with", "numpy", "--with", "scipy", "--with", "librosa", "--python", "3.11",
            str(analyzer), str(bgm_path), "--out", str(out_json), "--target-dur", str(target_dur),
        ],
        check=True,
    )
    return json.loads(out_json.read_text(encoding="utf-8"))


def select_and_analyze_bgm(mood: str, bgm_override: str | None = None, offline: bool = False) -> tuple[dict, dict]:
    """Auto-collect fresh BGM and verify beat-grid quality; fallback to shotcraft Mixkit pack if weak."""
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    beat_json = AUDIO_DIR / "beat_data.json"
    meta_json = AUDIO_DIR / "bgm_meta.json"

    if bgm_override:
        p = pathlib.Path(bgm_override).resolve()
        if not p.exists():
            raise SystemExit(f"ERROR: --bgm-file not found: {p}")
        ledger = bgm_collector._load_json(bgm_collector.LEDGER_PATH, [])
        matched = next((it for it in ledger if pathlib.Path(it.get("local_path", "")).resolve() == p), None)
        bgm_meta = matched or {
            "source": "custom-override",
            "mood": mood,
            "title": p.stem,
            "creator": "user",
            "license": "CC0/LOCAL",
            "local_path": str(p),
        }
        beat_data = analyze_audio_beats(p, beat_json, target_dur=44.0)
        meta_json.write_text(json.dumps(bgm_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return bgm_meta, beat_data

    # Try auto-collection (Openverse online -> shotcraft pack)
    bgm_meta = bgm_collector.collect_bgm(mood=mood, min_dur_sec=44.0, allow_online=not offline, prefer_fresh=True)
    beat_data = analyze_audio_beats(pathlib.Path(bgm_meta["local_path"]), beat_json, target_dur=44.0)

    k_match = float(beat_data.get("winner", {}).get("kick_match_rate", 0.0))
    med_res = float(beat_data.get("grid_med_residual_ms", 99.0))
    if bgm_meta.get("source") == "openverse" and (k_match < 0.45 or med_res > 25.0):
        print(f"[BGM ] Online track weak beat grid (match={k_match:.3f}, med_res={med_res:.1f}ms) -> falling back to shotcraft pack")
        bgm_meta = bgm_collector.collect_bgm(mood=mood, min_dur_sec=44.0, allow_online=False, source="shotcraft")
        beat_data = analyze_audio_beats(pathlib.Path(bgm_meta["local_path"]), beat_json, target_dur=44.0)

    meta_json.write_text(json.dumps(bgm_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return bgm_meta, beat_data


def snap_to_strong_beat(beats: list[dict], min_t: float, max_window: float = 1.65) -> dict:
    cands = [b for b in beats if min_t <= b["rel_t"] <= min_t + max_window]
    if not cands:
        cands = [b for b in beats if b["rel_t"] >= min_t][:2]
    if not cands:
        return beats[-1]
    return max(cands, key=lambda b: b["kick"] * 1.15 + b["snare"] * 0.45 + (0.14 if b["rel_n"] % 2 == 0 else 0.0))


def generate_beat_locked_audio(beat_data: dict, bgm_meta: dict) -> dict:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    beats = beat_data["window_beats"]
    raw_segs = []

    for sc in SCENES:
        sid = sc["id"]
        p = sc["prosody"]
        mp3 = AUDIO_DIR / f"{sid}_raw.mp3"
        wav = AUDIO_DIR / f"{sid}_vo.wav"
        if not mp3.exists():
            cmd = _edge_tts_cmd(
                "--voice", VOICE,
                f"--rate={p['rate']}",
                f"--pitch={p['pitch']}",
                f"--volume={p['volume']}",
                "--text", sc["narration"],
                "--write-media", str(mp3),
            )
            subprocess.run(cmd, check=True)
        af = (
            "silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.04,"
            "highpass=f=85,"
            "equalizer=f=220:t=q:w=1.2:g=2.0,"
            "equalizer=f=3400:t=q:w=1.4:g=3.2,"
            "equalizer=f=7500:t=q:w=2.0:g=-2.5,"
            "acompressor=threshold=-18dB:ratio=3:attack=8:release=90:makeup=2.5dB,"
            "aresample=48000"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(mp3), "-af", af, "-ac", "1", "-c:a", "pcm_s16le", str(wav)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        dur = probe_duration(wav)
        raw_segs.append({"sc": sc, "wav": wav, "dur": dur})
        print(f"[VO  ] {sid} ({VOICE} r={p['rate']} p={p['pitch']}): {dur:.3f}s")

    scenes_meta = []
    captions = []
    voice_placements = []
    cur_beat = beats[0]

    for i, item in enumerate(raw_segs):
        sc = item["sc"]
        sid = sc["id"]
        s_start = round(float(cur_beat["rel_t"]), 4)
        vo_offset = 0.06 if i == 0 else 0.12
        vo_start = round(s_start + vo_offset, 4)
        vo_end = vo_start + item["dur"]

        if i < len(raw_segs) - 1:
            next_beat = snap_to_strong_beat(beats, vo_end + 0.18, max_window=1.60)
            s_end = round(float(next_beat["rel_t"]), 4)
            cut_beat_info = next_beat
        else:
            end_beat = snap_to_strong_beat(beats, vo_end + 2.25, max_window=1.80)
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

        caps = sc["captions"]
        span = max(1.0, item["dur"] - 0.10)
        weights = [max(4, len(c[0])) for c in caps]
        wsum = sum(weights)
        cc = vo_start + 0.02
        for j, (text, hls, col) in enumerate(caps):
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
    n_total = int(math.ceil((total_dur + 0.25) * sr))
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

    vo_wav = AUDIO_DIR / "narration_master.wav"
    with wave.open(str(vo_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        out_bytes = bytearray()
        for v in vo_buf:
            out_bytes.extend(struct.pack("<h", int(max(-0.98, min(0.98, v)) * 32767)))
        wf.writeframes(bytes(out_bytes))

    vo_mp3 = AUDIO_DIR / "narration.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(vo_wav), "-c:a", "libmp3lame", "-b:a", "192k", str(vo_mp3)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    s1 = scenes_meta[0]
    s3 = scenes_meta[2]
    s4 = scenes_meta[3]

    s1_kicks = [b for b in beats if s1["start"] + 0.7 <= b["rel_t"] <= s1["end"] - 1.4]
    s1_res_beat = round(max(s1_kicks[:3], key=lambda b: b["kick"])["rel_t"], 4) if s1_kicks else round(s1["start"] + 1.0, 4)
    s1_arc_beat = round(s1_kicks[min(len(s1_kicks) - 1, 4)]["rel_t"], 4) if len(s1_kicks) > 4 else round(s1["start"] + 3.0, 4)

    s3_beats = [b for b in beats if s3["start"] + 0.7 <= b["rel_t"] <= s3["end"] - 0.8]
    s3_step_beats = [
        round(s3_beats[min(len(s3_beats) - 1, idx)]["rel_t"], 4)
        for idx in (1, max(2, len(s3_beats) // 3), max(3, (2 * len(s3_beats)) // 3))
    ]

    s4_beats = [b for b in beats if s4["start"] + 0.35 <= b["rel_t"] <= s4["end"] - 0.6]
    s4_kpi_beats = [
        round(s4_beats[min(len(s4_beats) - 1, idx)]["rel_t"], 4)
        for idx in (1, 3, 5)
    ]
    s4_eq_beat = round(s4_beats[min(len(s4_beats) - 1, 7)]["rel_t"], 4)

    timeline = {
        "total_duration": total_dur,
        "bpm": beat_data["bpm"],
        "beat_interval": beat_data["T"],
        "bgm_start_sec": beat_data["best_start_sec"],
        "bgm_start_beat": beat_data["best_start_beat"],
        "bgm_title": bgm_meta.get("title", "Auto BGM"),
        "bgm_creator": bgm_meta.get("creator", ""),
        "bgm_license": bgm_meta.get("license", "CC0"),
        "bgm_source": bgm_meta.get("source", "auto"),
        "bgm_path": bgm_meta["local_path"],
        "voice": VOICE,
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
    (AUDIO_DIR / "timeline_data.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[PLAN] total={total_dur:.3f}s | BPM={beat_data['bpm']} | bgm='{bgm_meta['title']}' ({bgm_meta['license']}) @ {beat_data['best_start_sec']}s")
    for sm in scenes_meta:
        print(f"  {sm['id']}: [{sm['start']:.3f}s (b{sm['start_beat']}, k={sm['start_kick']:.2f}) -> {sm['end']:.3f}s (b{sm['end_beat']})] dur={sm['duration']:.3f}s vo={sm['vo_dur']:.3f}s")
    return timeline


def synthesize_beat_sfx(timeline: dict) -> pathlib.Path:
    sr = 48000
    total = float(timeline["total_duration"]) + 0.5
    n_samples = int(sr * total)
    buf = [0.0] * n_samples
    rng = random.Random(2026)

    def add_tone(t0: float, dur: float, sample_fn, gain: float = 0.28):
        i0 = max(0, int(t0 * sr))
        count = int(dur * sr)
        for k in range(count):
            idx = i0 + k
            if idx >= n_samples:
                break
            u = k / max(1, count - 1)
            buf[idx] += sample_fn(k / sr, u) * gain

    def sub_hit(t0: float, g: float = 0.42):
        phase = 0.0
        def fn(dt, u):
            nonlocal phase
            freq = 122.0 * math.exp(-u * 2.4) + 36.0
            phase += 2.0 * math.pi * freq / sr
            return math.sin(phase) * math.sin(min(1.0, u / 0.03) * math.pi * 0.5) * math.exp(-u * 4.2)
        add_tone(t0, 0.55, fn, gain=g)

    def whoosh(t0: float, dur: float = 0.34):
        prev = 0.0
        def fn(dt, u):
            nonlocal prev
            n = rng.uniform(-1.0, 1.0)
            alpha = 0.05 + 0.30 * math.sin(u * math.pi)
            prev += alpha * (n - prev)
            return prev * (math.sin(u * math.pi) ** 1.8) * 1.8
        add_tone(t0, dur, fn, gain=0.28)

    def tick(t0: float, f0: float = 680.0):
        phase = 0.0
        def fn(dt, u):
            nonlocal phase
            freq = f0 * (1.0 - 0.45 * u)
            phase += 2.0 * math.pi * freq / sr
            return math.sin(phase) * min(1.0, u / 0.025) * math.exp(-u * 14.0)
        add_tone(t0, 0.12, fn, gain=0.24)

    def chime(t0: float, base_freq: float = 659.25):
        def fn(dt, u):
            env = math.exp(-u * 4.8) * min(1.0, u / 0.015)
            return (
                0.55 * math.sin(2 * math.pi * base_freq * dt)
                + 0.28 * math.sin(2 * math.pi * base_freq * 1.5 * dt)
                + 0.16 * math.sin(2 * math.pi * base_freq * 2.0 * dt)
            ) * env
        add_tone(t0, 0.72, fn, gain=0.20)

    def glitch(t0: float):
        def fn(dt, u):
            step = int(dt * 44)
            freq = 190 + (step * 179) % 700
            sq = 1.0 if math.sin(2 * math.pi * freq * dt) > 0 else -1.0
            return (0.45 * sq + 0.55 * rng.uniform(-0.6, 0.6)) * ((1.0 - u) ** 1.3)
        add_tone(t0, 0.20, fn, gain=0.18)

    def riser(t_end: float, dur: float = 0.60):
        t0 = max(0.0, t_end - dur)
        phase = 0.0
        def fn(dt, u):
            nonlocal phase
            freq = 135.0 * (3.8 ** u)
            phase += 2.0 * math.pi * freq / sr
            return math.sin(phase) * (u ** 1.9) * (1.0 - max(0.0, (u - 0.92) / 0.08))
        add_tone(t0, dur, fn, gain=0.18)

    s_map = {s["id"]: s for s in timeline["scenes"]}
    cues = 0
    sub_hit(timeline["s1_res_beat"], 0.40); cues += 1
    sub_hit(s_map["s02"]["start"], 0.42); cues += 1
    sub_hit(s_map["s04"]["start"], 0.42); cues += 1
    whoosh(max(0.0, s_map["s02"]["start"] - 0.19)); cues += 1
    glitch(s_map["s02"]["start"] + 0.04); cues += 1
    riser(s_map["s03"]["start"], 0.60); cues += 1
    whoosh(max(0.0, s_map["s03"]["start"] - 0.18)); cues += 1
    riser(s_map["s04"]["start"], 0.56); cues += 1
    whoosh(max(0.0, s_map["s05"]["start"] - 0.19)); cues += 1
    for idx, bt in enumerate(timeline["s3_step_beats"]):
        tick(bt, 520.0 + idx * 140.0); cues += 1
    for idx, bt in enumerate(timeline["s4_kpi_beats"]):
        tick(bt, 560.0 + idx * 150.0); cues += 1
    chime(timeline["s4_eq_beat"], 659.25); cues += 1
    chime(s_map["s05"]["start"] + 0.05, 523.25); cues += 1
    chime(timeline["scenes"][-1]["end"] - 1.5, 587.33); cues += 1

    sfx_wav = AUDIO_DIR / "sfx_beatsync.wav"
    with wave.open(str(sfx_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for v in buf:
            frames.extend(struct.pack("<h", int(max(-0.98, min(0.98, v)) * 32767)))
        wf.writeframes(bytes(frames))
    print(f"[SFX ] Synthesized {cues} peak-aligned beat-synced SFX cues -> {sfx_wav.name}")
    return sfx_wav


def format_caption_html(text: str, highlights: list[str], color: str) -> str:
    esc = html.escape(text)
    cls = "hl-lime" if color == "lime" else ("hl-orange" if color == "orange" else "hl-cyan")
    for h in highlights:
        if h and html.escape(h) in esc:
            esc = esc.replace(html.escape(h), f'<span class="{cls}">{html.escape(h)}</span>', 1)
    return esc


def build_index_html(timeline: dict) -> str:
    total = timeline["total_duration"]
    tl_json = json.dumps(timeline, ensure_ascii=False)
    bpm_txt = f"{timeline['bpm']:.1f} BPM · AUTO-BGM"
    bgm_credit = f"{timeline['bgm_title']} ({timeline['bgm_license']})"
    if len(bgm_credit) > 36:
        bgm_credit = bgm_credit[:33] + "..."

    cap_divs = []
    for idx, c in enumerate(timeline["captions"]):
        inner = format_caption_html(c["text"], c["highlights"], c["color"])
        cap_divs.append(
            f'      <div id="cap-{idx}" class="cap-item" data-start="{c["start"]}" data-duration="{c["duration"]}">'
            f'<span class="cap-pill">{inner}</span></div>'
        )
    caps_html = "\n".join(cap_divs)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=1080, height=1920, initial-scale=1.0" />
  <title>FlashAttention 全画幅动效 · 自动配 BGM 卡点版</title>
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
      background: #04070E; font-family: 'NotoSansSC', sans-serif; color: #F8FAFC;
    }}
    #root {{
      position: relative; width: 1080px; height: 1920px; overflow: hidden;
      background: #04070E;
    }}
    #cam-rig {{
      position: absolute; inset: 0; width: 1080px; height: 1920px; transform-origin: 50% 48%; z-index: 5;
    }}
    /* Subtle parallax architectural blueprint grid */
    #bg-grid {{
      position: absolute; left: -120px; top: -120px; width: 1320px; height: 2160px; z-index: 1;
      opacity: 0.36; pointer-events: none;
      background-image:
        linear-gradient(rgba(56,189,248,0.10) 1px, transparent 1px),
        linear-gradient(90deg, rgba(56,189,248,0.10) 1px, transparent 1px);
      background-size: 60px 60px;
    }}
    #bg-glow {{
      position: absolute; left: -180px; top: 180px; width: 1440px; height: 1440px;
      border-radius: 50%; z-index: 2; pointer-events: none;
      background: radial-gradient(circle, rgba(56,189,248,0.22) 0%, transparent 62%);
    }}
    /* Deterministic full-bleed 2D kinetic graphics canvas */
    #fx-canvas {{
      position: absolute; inset: 0; width: 1080px; height: 1920px; z-index: 5; pointer-events: none;
    }}
    /* Brief chromatic/flash accent strictly on <=3 strongest kicks */
    #kick-flash {{
      position: absolute; inset: 0; z-index: 35; pointer-events: none; opacity: 0;
      background: radial-gradient(ellipse at 50% 48%, rgba(163,230,53,0.34), rgba(56,189,248,0.18) 55%, transparent 80%);
    }}
    .vignette {{
      position: absolute; inset: 0; z-index: 3; pointer-events: none;
      background: radial-gradient(ellipse at 50% 46%, transparent 52%, rgba(2,4,9,0.72) 100%);
    }}
    .progress-track {{
      position: absolute; left: 0; right: 0; top: 0; height: 7px; z-index: 55;
      background: rgba(255,255,255,0.08);
    }}
    #progress-bar {{
      width: 100%; height: 100%; transform-origin: left center; transform: scaleX(0);
      background: linear-gradient(90deg, #38BDF8, #A3E635, #FBBF24);
      box-shadow: 0 0 18px rgba(163,230,53,0.65);
    }}
    .hud-tag {{
      position: absolute; right: 44px; top: 38px; z-index: 45;
      display: flex; align-items: center; gap: 10px;
      padding: 7px 16px; border-radius: 999px;
      background: rgba(4,8,16,0.72); border: 1px solid rgba(56,189,248,0.38);
      font-size: 19px; font-weight: 800; letter-spacing: 0.08em; color: #E2E8F0;
    }}
    #beat-dot {{
      width: 10px; height: 10px; border-radius: 50%; background: #A3E635;
      box-shadow: 0 0 12px #A3E635;
    }}
    .hud-left {{
      position: absolute; left: 44px; top: 44px; z-index: 45;
      font-size: 19px; font-weight: 800; letter-spacing: 0.14em; color: rgba(148,163,184,0.85);
    }}

    /* Full-bleed scene layers (NO outer card boxes!) */
    .act {{
      position: absolute; inset: 0; z-index: 15; pointer-events: none; opacity: 0;
    }}
    .act-kicker {{
      position: absolute; left: 64px; top: 118px;
      display: inline-flex; align-items: center; gap: 12px;
      font-size: 26px; font-weight: 800; letter-spacing: 0.12em; color: #38BDF8;
    }}
    .act-kicker::before {{
      content: ''; width: 32px; height: 4px; border-radius: 2px; background: currentColor;
    }}
    #act-s02 .act-kicker {{ color: #FB7185; }}
    #act-s03 .act-kicker {{ color: #A3E635; }}
    #act-s04 .act-kicker {{ color: #FBBF24; }}

    .act-title {{
      position: absolute; left: 64px; right: 64px; top: 168px;
      text-shadow: 0 12px 34px rgba(0,0,0,0.68);
    }}
    .t-l1 {{ font-size: 68px; font-weight: 900; line-height: 1.08; color: #F8FAFC; letter-spacing: -0.02em; }}
    .t-l2 {{ font-size: 76px; font-weight: 900; line-height: 1.12; color: #F8FAFC; margin-top: 4px; letter-spacing: -0.02em; }}
    .acc-c {{ color: #38BDF8; }}
    .acc-r {{ color: #FB7185; }}
    .acc-g {{ color: #A3E635; }}
    .acc-y {{ color: #FBBF24; }}

    /* Act 1: Giant kinetic backdrop + raw typographic callouts (no outer frame) */
    .s1-ghost {{
      position: absolute; right: 20px; top: 370px; font-size: 360px; font-weight: 900;
      color: rgba(56,189,248,0.065); line-height: 0.85; letter-spacing: -0.05em;
    }}
    .s1-lbl-gpu {{
      position: absolute; left: 64px; top: 432px; right: 64px;
      display: flex; justify-content: space-between; align-items: baseline;
    }}
    .s1-lbl-hbm {{
      position: absolute; left: 64px; top: 690px; right: 64px;
      display: flex; justify-content: space-between; align-items: baseline;
    }}
    .sig-name {{ font-size: 31px; font-weight: 900; color: #E2E8F0; }}
    .sig-val {{ font-size: 38px; font-weight: 900; letter-spacing: -0.01em; }}
    .s1-hero-num {{
      position: absolute; left: 64px; right: 64px; top: 966px;
      display: flex; align-items: baseline; justify-content: space-between;
      border-top: 2px solid rgba(163,230,53,0.48); padding-top: 18px;
    }}
    .s1-big-4x {{ font-size: 132px; font-weight: 900; color: #FBBF24; line-height: 0.92; text-shadow: 0 0 42px rgba(251,191,36,0.38); }}
    .s1-hero-sub {{ text-align: right; }}
    .s1-hero-sub .h1 {{ font-size: 32px; font-weight: 900; color: #A3E635; }}
    .s1-hero-sub .h2 {{ font-size: 25px; font-weight: 700; color: #CBD5E1; margin-top: 6px; }}

    /* Act 2: Full-bleed HBM Wall labels */
    .s2-gpu-strip {{
      position: absolute; left: 64px; right: 64px; top: 392px;
      display: flex; justify-content: space-between; align-items: center;
      padding: 12px 0; border-bottom: 3px solid #38BDF8;
    }}
    .s2-gpu-strip .gn {{ font-size: 29px; font-weight: 900; color: #BAE6FD; }}
    .s2-wait {{ font-size: 24px; font-weight: 900; color: #FBBF24; letter-spacing: 0.06em; }}
    .s2-wall-banner {{
      position: absolute; left: 0; right: 0; top: 738px; text-align: center;
      font-size: 40px; font-weight: 900; color: #FFE4E6; letter-spacing: 0.14em;
      text-shadow: 0 0 28px rgba(251,113,133,0.95);
    }}
    .s2-foot-stats {{
      position: absolute; left: 64px; right: 64px; top: 1094px;
      display: flex; justify-content: space-between; align-items: baseline;
      border-top: 2px solid rgba(251,113,133,0.45); padding-top: 16px;
    }}
    .s2-fs-item .v {{ font-size: 62px; font-weight: 900; color: #FB7185; line-height: 1; }}
    .s2-fs-item .l {{ font-size: 24px; font-weight: 700; color: #FFE4E6; margin-top: 6px; }}

    /* Act 3: Full-bleed Macro SRAM labels (floating cleanly over canvas schematic) */
    .s3-zone-lbl {{
      position: absolute; font-size: 25px; font-weight: 900; letter-spacing: 0.06em;
    }}
    .s3-lbl-left {{ left: 64px; top: 416px; color: #94A3B8; }}
    .s3-lbl-mid {{ left: 404px; top: 416px; color: #A3E635; }}
    .s3-lbl-right {{ left: 906px; top: 416px; width: 110px; text-align: center; color: #FBBF24; }}
    .s3-softmax-tag {{
      position: absolute; left: 376px; top: 734px; width: 442px; text-align: center;
      font-size: 22px; font-weight: 800; color: #ECFCCB;
    }}
    .s3-zero-txt {{
      position: absolute; left: 0; right: 0; top: 882px; text-align: center;
      font-size: 26px; font-weight: 900; color: #FDA4AF; letter-spacing: 0.10em;
      text-shadow: 0 0 18px rgba(225,29,72,0.85);
    }}
    .s3-steps {{
      position: absolute; left: 64px; right: 64px; top: 966px; display: grid; gap: 16px;
    }}
    .s3-st {{
      display: flex; align-items: center; gap: 20px; padding: 10px 0;
      border-bottom: 1.5px solid rgba(163,230,53,0.28);
      font-size: 32px; font-weight: 900; color: #F8FAFC;
    }}
    .s3-st .idx {{ font-size: 36px; font-weight: 900; color: #A3E635; font-variant-numeric: tabular-nums; }}

    /* Act 4: Full-bleed Kinetic Odometers + Hand-Drawn SVG Loop (NO BOXES!) */
    .s4-odoms {{
      position: absolute; left: 64px; right: 64px; top: 404px;
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px;
    }}
    .od-item {{ border-left: 4px solid #38BDF8; padding-left: 18px; }}
    .od-item.lime {{ border-color: #A3E635; }}
    .od-item.gold {{ border-color: #FBBF24; }}
    .od-num {{ font-size: 76px; font-weight: 900; line-height: 1.0; font-variant-numeric: tabular-nums; }}
    .od-lbl {{ font-size: 25px; font-weight: 700; color: #CBD5E1; margin-top: 8px; }}

    .s4-bar-labels {{
      position: absolute; left: 64px; right: 64px; top: 586px;
      display: grid; gap: 18px;
    }}
    .s4-grp-title {{ font-size: 28px; font-weight: 900; color: #E2E8F0; display: flex; justify-content: space-between; }}
    .s4-grp-spacer {{ height: 120px; }}
    .s4-eq-wrap {{
      position: absolute; left: 48px; right: 48px; top: 1030px; height: 180px;
      display: flex; flex-direction: column; align-items: center; justify-content: center;
    }}
    .s4-eq-svg {{
      position: absolute; left: 0; top: 0; width: 984px; height: 140px; pointer-events: none;
    }}
    .s4-eq-text {{
      position: relative; font-size: 36px; font-weight: 900; color: #F8FAFC;
      letter-spacing: 0.01em; text-align: center;
    }}
    .s4-eq-sub {{
      position: relative; font-size: 25px; font-weight: 800; color: #A3E635; margin-top: 12px;
      letter-spacing: 0.08em;
    }}

    /* Act 5: Magazine Curtain Reveal + Real BGM Visualizer */
    .s5-statement {{
      position: absolute; left: 64px; right: 64px; top: 430px;
      display: flex; flex-direction: column; gap: 14px;
    }}
    .s5-line-old {{
      font-size: 56px; font-weight: 900; color: #94A3B8; text-decoration: line-through;
      text-decoration-color: #FB7185; text-decoration-thickness: 6px;
    }}
    .s5-gt {{ font-size: 72px; font-weight: 900; color: #FBBF24; line-height: 0.85; }}
    .s5-line-new {{
      font-size: 92px; font-weight: 900; color: #A3E635; line-height: 1.04;
      text-shadow: 0 0 42px rgba(163,230,53,0.34);
    }}
    .s5-note {{
      margin-top: 14px; font-size: 31px; font-weight: 700; color: #E2E8F0;
      border-left: 6px solid #38BDF8; padding-left: 22px; line-height: 1.4;
    }}
    .s5-cta-line {{
      position: absolute; left: 64px; right: 64px; top: 1126px;
      display: flex; justify-content: space-between; align-items: center;
      border-top: 1.5px solid rgba(56,189,248,0.40); padding-top: 18px;
      font-size: 27px; font-weight: 800; color: #BAE6FD;
    }}
    .s5-bgm-credit {{ font-size: 19px; font-weight: 700; color: #94A3B8; letter-spacing: 0.04em; }}

    /* Lower safe-zone mobile-first captions (always crisp above bottom UI) */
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
      background: rgba(4,8,16,0.90); border: 1.5px solid rgba(255,255,255,0.16);
      box-shadow: 0 18px 46px rgba(0,0,0,0.62);
      max-width: 960px;
    }}
    .hl-cyan {{ color: #38BDF8; }}
    .hl-lime {{ color: #A3E635; }}
    .hl-orange {{ color: #FB7185; }}

    .hud-corner {{ position: absolute; width: 30px; height: 30px; z-index: 40; opacity: 0.36; pointer-events: none; }}
    .hc-tl {{ left: 28px; top: 32px; border-left: 2px solid #38BDF8; border-top: 2px solid #38BDF8; }}
    .hc-br {{ right: 28px; bottom: 42px; border-right: 2px solid #A3E635; border-bottom: 2px solid #A3E635; }}
  </style>
</head>
<body>
  <div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1920">
    <div id="cam-rig" data-layout-allow-overflow>
      <div id="bg-grid" data-layout-allow-overflow></div>
      <div id="bg-glow" data-layout-allow-overflow></div>
      <div class="vignette" data-layout-allow-overflow></div>
      <canvas id="fx-canvas" width="1080" height="1920" data-layout-allow-overflow></canvas>

      <!-- ACT 1: Full-bleed dual live oscilloscope -->
      <section id="act-s01" class="act" data-layout-allow-overflow>
        <div class="s1-ghost" id="s1-ghost">4×</div>
        <div class="act-kicker">{html.escape(SCENES[0]["kicker"])}</div>
        <div class="act-title">
          <div class="t-l1">{html.escape(SCENES[0]["title_l1"])}</div>
          <div class="t-l2">{html.escape(SCENES[0]["title_l2"])}<span class="acc-c">{html.escape(SCENES[0]["title_accent"])}</span></div>
        </div>
        <div class="s1-lbl-gpu">
          <span class="sig-name">GPU 算力核心利用率</span>
          <span class="sig-val acc-y">未吃满 · 干等</span>
        </div>
        <div class="s1-lbl-hbm">
          <span class="sig-name">HBM 显存读写带宽</span>
          <span class="sig-val acc-r">满载堵死</span>
        </div>
        <div class="s1-hero-num" id="s1-hero">
          <div class="s1-big-4x">4.0×</div>
          <div class="s1-hero-sub">
            <div class="h1">绕开显存墙 · 释放算力</div>
            <div class="h2">FlashAttention · 数学严格无损</div>
          </div>
        </div>
      </section>

      <!-- ACT 2: Full-bleed physical HBM traffic jam -->
      <section id="act-s02" class="act" data-layout-allow-overflow>
        <div class="act-kicker">{html.escape(SCENES[1]["kicker"])}</div>
        <div class="act-title">
          <div class="t-l1">{html.escape(SCENES[1]["title_l1"])}</div>
          <div class="t-l2">{html.escape(SCENES[1]["title_l2"])}<span class="acc-r">{html.escape(SCENES[1]["title_accent"])}</span></div>
        </div>
        <div class="s2-gpu-strip">
          <span class="gn">GPU 算力核心 (Compute / SRAM)</span>
          <span class="s2-wait" id="s2-wait">⏳ 算力等待带宽</span>
        </div>
        <div class="s2-wall-banner">⚠ 慢速 HBM 显存墙 · 带宽堵死</div>
        <div class="s2-foot-stats">
          <div class="s2-fs-item"><div class="v">O(n²)</div><div class="l">中间矩阵反复写回</div></div>
          <div class="s2-fs-item" style="text-align:right;"><div class="v">4× 读写</div><div class="l">序列翻倍 · 搬运暴增</div></div>
        </div>
      </section>

      <!-- ACT 3: Full-bleed macro chip zoom SRAM tiling -->
      <section id="act-s03" class="act" data-layout-allow-overflow>
        <div class="act-kicker">{html.escape(SCENES[2]["kicker"])}</div>
        <div class="act-title">
          <div class="t-l1">{html.escape(SCENES[2]["title_l1"])}</div>
          <div class="t-l2">{html.escape(SCENES[2]["title_l2"])}<span class="acc-g">{html.escape(SCENES[2]["title_accent"])}</span></div>
        </div>
        <div class="s3-zone-lbl s3-lbl-left">HBM · 8×8 切块</div>
        <div class="s3-zone-lbl s3-lbl-mid">片上 SRAM 高速核</div>
        <div class="s3-zone-lbl s3-lbl-right">输出 Oᵢ</div>
        <div class="s3-softmax-tag">Online Softmax (m, l)</div>
        <div class="s3-zero-txt">✕ 禁止中间 S / P 矩阵写回 HBM</div>
        <div class="s3-steps">
          <div class="s3-st" id="s3-st1"><span class="idx">01</span><span>Q / K / V 分块载入高速缓存 SRAM</span></div>
          <div class="s3-st" id="s3-st2"><span class="idx">02</span><span>融合在线 Softmax 归一化算子</span></div>
          <div class="s3-st" id="s3-st3"><span class="idx">03</span><span>中间大表彻底零写回慢显存</span></div>
        </div>
      </section>

      <!-- ACT 4: Full-bleed rolling odometers & angled liquid bars -->
      <section id="act-s04" class="act" data-layout-allow-overflow>
        <div class="act-kicker">{html.escape(SCENES[3]["kicker"])}</div>
        <div class="act-title">
          <div class="t-l1">{html.escape(SCENES[3]["title_l1"])}</div>
          <div class="t-l2">{html.escape(SCENES[3]["title_l2"])}<span class="acc-y">{html.escape(SCENES[3]["title_accent"])}</span></div>
        </div>
        <div class="s4-odoms">
          <div class="od-item lime"><div class="od-num acc-g" id="od-spd">1.0×</div><div class="od-lbl">训练整体提速</div></div>
          <div class="od-item"><div class="od-num acc-c" id="od-mem">100%</div><div class="od-lbl">中间矩阵显存</div></div>
          <div class="od-item gold"><div class="od-num acc-y" id="od-err">0.00%</div><div class="od-lbl">数学误差</div></div>
        </div>
        <div class="s4-bar-labels">
          <div class="s4-grp-title"><span>训练整体速度</span><span class="acc-g">标准 1.0× → Flash 4.0×</span></div>
          <div class="s4-grp-spacer"></div>
          <div class="s4-grp-title"><span>中间矩阵显存占用</span><span class="acc-c">O(n²) 100% → O(n) 10%</span></div>
        </div>
        <div class="s4-eq-wrap" id="s4-eq">
          <svg class="s4-eq-svg" viewBox="0 0 984 140" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path id="s4-loop" d="M 48 72 C 42 18, 280 8, 500 10 C 760 12, 956 22, 944 74 C 932 124, 710 132, 482 130 C 220 128, 56 122, 48 72 Z" stroke="#FBBF24" stroke-width="5" stroke-linecap="round" stroke-dasharray="2200" stroke-dashoffset="2200" />
          </svg>
          <div class="s4-eq-text">Softmax(QKᵀ / √d) · V <span class="acc-y">≡</span> FlashAttention(Q, K, V)</div>
          <div class="s4-eq-sub">✓ 严格数学等价 · 输出零偏差</div>
        </div>
      </section>

      <!-- ACT 5: Editorial curtain reveal + live BGM visualizer -->
      <section id="act-s05" class="act" data-layout-allow-overflow>
        <div class="act-kicker">{html.escape(SCENES[4]["kicker"])}</div>
        <div class="act-title">
          <div class="t-l1">{html.escape(SCENES[4]["title_l1"])}</div>
          <div class="t-l2">{html.escape(SCENES[4]["title_l2"])}<span class="acc-c">{html.escape(SCENES[4]["title_accent"])}</span></div>
        </div>
        <div class="s5-statement">
          <div class="s5-line-old" id="s5-l1">盲目堆算力 FLOPs</div>
          <div class="s5-gt" id="s5-l2">↓ 不如</div>
          <div class="s5-line-new" id="s5-l3">减少数据搬运</div>
          <div class="s5-note" id="s5-note">IO-Aware 才是大模型训练<br/>真正的性能倍增器</div>
        </div>
        <div class="s5-cta-line" id="s5-cta">
          <span>点赞 · 收藏 · 关注下期硬核 AI</span>
          <span class="s5-bgm-credit">♪ {html.escape(bgm_credit)}</span>
        </div>
      </section>
    </div>

    <div id="kick-flash" data-layout-allow-overflow></div>
    <div class="hud-corner hc-tl" data-layout-allow-overflow></div>
    <div class="hud-corner hc-br" data-layout-allow-overflow></div>
    <div class="hud-left">FLASHATTENTION · 2D</div>
    <div class="hud-tag"><span id="beat-dot"></span><span>{bpm_txt}</span></div>
    <div class="progress-track" data-layout-allow-overflow><div id="progress-bar"></div></div>

    <div id="cap-wrap">
{caps_html}
    </div>

    <audio id="vo-main" class="clip" src="assets/audio/narration.mp3" data-start="0" data-duration="{total}" data-track-index="1" data-volume="1.0"></audio>
  </div>

  <script src="assets/js/gsap.min.js"></script>
  <script>
    const TL_DATA = {tl_json};
    const TOTAL = TL_DATA.total_duration;
    const SCENES = Object.fromEntries(TL_DATA.scenes.map(s => [s.id, s]));
    const BEATS = TL_DATA.kick_pulses;

    const canvas = document.getElementById('fx-canvas');
    const ctx = canvas.getContext('2d');
    const odSpd = document.getElementById('od-spd');
    const odMem = document.getElementById('od-mem');
    const odErr = document.getElementById('od-err');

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

    // Helper: deterministic kick intensity at time t
    function beatEnvAt(t) {{
      let bestK = 0.0, bestS = 0.0, bestH = 0.0, bestR = 0.2;
      for (let i = 0; i < BEATS.length; i++) {{
        const b = BEATS[i];
        const dt = t - b.t;
        if (dt >= -0.02 && dt < 0.42) {{
          const env = Math.exp(-Math.max(0, dt) * 7.5);
          bestK = Math.max(bestK, b.kick * env);
          bestS = Math.max(bestS, b.snare * env);
          bestH = Math.max(bestH, b.hihat * env);
          bestR = b.rms;
        }}
      }}
      return {{ k: bestK, s: bestS, h: bestH, r: bestR }};
    }}

    // === ACT 1: Full-Bleed Dual Live Oscilloscope + Emerald Bypass Arc ===
    function drawAct1(t) {{
      const s = SCENES.s01;
      const p = clamp01((t - s.start) / Math.max(0.1, s.duration));
      const reveal = easeOut(Math.min(1, p / 0.16));

      // Upper trace: flat under-utilized GPU compute waveform
      const yGpu = 570;
      ctx.save();
      ctx.strokeStyle = 'rgba(56,189,248,0.16)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(64, yGpu);
      ctx.lineTo(1016, yGpu);
      ctx.stroke();

      // Subtle idle floor zone shading
      ctx.fillStyle = 'rgba(251,191,36,0.06)';
      ctx.fillRect(64, yGpu - 72, 952, 144);
      ctx.strokeStyle = 'rgba(56,189,248,0.92)';
      ctx.lineWidth = 5;
      ctx.shadowColor = 'rgba(56,189,248,0.65)';
      ctx.shadowBlur = 16;
      ctx.beginPath();
      const endX = 64 + 952 * reveal;
      for (let x = 64; x <= endX; x += 6) {{
        const u = (x - 64) / 952;
        const amp = 14 + Math.sin(u * 18 + t * 5.0) * 6;
        const y = yGpu + Math.sin(u * 26 - t * 6.5) * amp * (0.45 + 0.55 * Math.sin(u * Math.PI));
        if (x === 64) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }}
      ctx.stroke();
      ctx.restore();

      // Lower trace: saturated crimson HBM clipping waveform
      const yHbm = 826;
      const be = beatEnvAt(t);
      ctx.save();
      ctx.fillStyle = 'rgba(251,113,133,0.07)';
      ctx.fillRect(64, yHbm - 76, 952, 152);
      // Clipping rail lines
      ctx.setLineDash([12, 10]);
      ctx.strokeStyle = 'rgba(251,113,133,0.55)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(64, yHbm - 66); ctx.lineTo(1016, yHbm - 66);
      ctx.moveTo(64, yHbm + 66); ctx.lineTo(1016, yHbm + 66);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.strokeStyle = '#FB7185';
      ctx.lineWidth = 5;
      ctx.shadowColor = 'rgba(251,113,133,0.72)';
      ctx.shadowBlur = 18;
      ctx.beginPath();
      for (let x = 64; x <= endX; x += 5) {{
        const u = (x - 64) / 952;
        const raw = (Math.sin(u * 48 - t * 11.0) * 0.72 + Math.sin(u * 92 + t * 15.0) * 0.48) * (76 + be.k * 26);
        const clipped = Math.max(-65, Math.min(65, raw));
        const y = yHbm + clipped;
        if (x === 64) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }}
      ctx.stroke();
      ctx.restore();

      // Sweeping emerald bypass arc after s1_arc_beat
      const arcP = easeInOut((t - TL_DATA.s1_arc_beat) / 1.15);
      if (arcP > 0.01) {{
        ctx.save();
        ctx.strokeStyle = '#A3E635';
        ctx.lineWidth = 9;
        ctx.lineCap = 'round';
        ctx.shadowColor = 'rgba(163,230,53,0.85)';
        ctx.shadowBlur = 24;
        ctx.beginPath();
        const steps = 64;
        const maxS = Math.floor(steps * arcP);
        for (let i = 0; i <= maxS; i++) {{
          const u = i / steps;
          const x = 90 + 900 * u;
          const y = 928 - Math.sin(u * Math.PI) * 195;
          if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }}
        ctx.stroke();
        // Glowing tracer head
        const hx = 90 + 900 * arcP;
        const hy = 928 - Math.sin(arcP * Math.PI) * 195;
        ctx.fillStyle = '#ECFCCB';
        ctx.beginPath(); ctx.arc(hx, hy, 11, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      }}
    }}

    // === ACT 2: Full-Bleed Physical HBM Traffic Pile-Up & Heatmap ===
    function drawAct2(t) {{
      const s = SCENES.s02;
      const lt = Math.max(0, t - s.start);
      const wallY = 740;
      const be = beatEnvAt(t);

      // Glowing crimson full-width HBM Memory Wall barrier
      ctx.save();
      const gradW = ctx.createLinearGradient(0, wallY - 36, 0, wallY + 42);
      gradW.addColorStop(0, 'rgba(225,29,72,0)');
      gradW.addColorStop(0.5, `rgba(225,29,72,${{0.42 + be.k * 0.22}})`);
      gradW.addColorStop(1, 'rgba(225,29,72,0)');
      ctx.fillStyle = gradW;
      ctx.fillRect(0, wallY - 36, 1080, 78);

      ctx.strokeStyle = '#FB7185';
      ctx.lineWidth = 4;
      ctx.shadowColor = '#FB7185';
      ctx.shadowBlur = 18;
      ctx.beginPath();
      ctx.moveTo(0, wallY - 12); ctx.lineTo(1080, wallY - 12);
      ctx.moveTo(0, wallY + 48); ctx.lineTo(1080, wallY + 48);
      ctx.stroke();
      ctx.restore();

      // 18 deterministic labeled attention-matrix blocks falling & rebounding off the wall
      const labels = ['QKᵀ', 'SM', 'N×N', 'Sᵢⱼ', 'Pᵢⱼ'];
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
        ctx.fillStyle = isHot ? 'rgba(225,29,72,0.88)' : 'rgba(234,88,12,0.86)';
        ctx.strokeStyle = isHot ? '#FDA4AF' : '#FDBA74';
        ctx.lineWidth = 2;
        drawRoundRect(-48, -20, 96, 40, 8);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#FFF';
        ctx.font = '800 20px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(labels[i % labels.length], 0, 1);
        ctx.restore();
      }}

      // Pulsing N x N O(n^2) memory heatmap expanding below the HBM wall
      const gx0 = 64, gy0 = 824, cols = 12, rows = 4;
      const cw = 74, ch = 50, gap = 6;
      const fillProg = easeOut(Math.min(1, lt / 3.2));
      for (let r = 0; r < rows; r++) {{
        for (let c = 0; c < cols; c++) {{
          const idx = r * cols + c;
          const thr = idx / (rows * cols);
          if (thr > fillProg) continue;
          const pulse = 0.5 + 0.5 * Math.sin(t * 5.2 - (r + c) * 0.45);
          const alpha = 0.25 + 0.55 * pulse;
          ctx.fillStyle = `rgba(225,29,72,${{alpha.toFixed(2)}})`;
          ctx.strokeStyle = 'rgba(251,113,133,0.45)';
          ctx.lineWidth = 1.5;
          drawRoundRect(gx0 + c * (cw + gap), gy0 + r * (ch + gap), cw, ch, 6);
          ctx.fill(); ctx.stroke();
        }}
      }}
    }}

    // === ACT 3: Macro Chip Zoom — 8x8 Matrix Slicing into Flying SRAM Tiles + Softmax Curve ===
    function drawAct3(t) {{
      const s = SCENES.s03;
      const lt = Math.max(0, t - s.start);
      const [b1, b2, b3] = TL_DATA.s3_step_beats;
      const be = beatEnvAt(t);

      // Left: 8x8 HBM matrix splitting visually into 2x2 glowing tiles
      const mx = 64, my = 472, sz = 28, mg = 4;
      for (let r = 0; r < 8; r++) {{
        for (let c = 0; c < 8; c++) {{
          const blockId = Math.floor(r / 2) * 4 + Math.floor(c / 2);
          const active = Math.floor(lt * 2.1) % 16 === blockId;
          const tx = mx + c * (sz + mg);
          const ty = my + r * (sz + mg);
          ctx.fillStyle = active ? 'rgba(163,230,53,0.90)' : 'rgba(56,189,248,0.22)';
          ctx.strokeStyle = active ? '#ECFCCB' : 'rgba(56,189,248,0.45)';
          ctx.lineWidth = active ? 2 : 1;
          drawRoundRect(tx, ty, sz, sz, 4);
          ctx.fill(); ctx.stroke();
        }}
      }}

      // Center: glowing SRAM emerald zone (open-frame macro die outline, NOT a white PPT card!)
      const sx = 376, sy = 466, sw = 442, sh = 326;
      ctx.save();
      ctx.strokeStyle = `rgba(163,230,53,${{0.68 + be.k * 0.25}})`;
      ctx.lineWidth = 3;
      ctx.shadowColor = 'rgba(163,230,53,0.48)';
      ctx.shadowBlur = 22;
      ctx.fillStyle = 'rgba(6,44,34,0.38)';
      drawRoundRect(sx, sy, sw, sh, 20);
      ctx.fill(); ctx.stroke();
      ctx.restore();

      // Subtle circuit trace curves from HBM -> SRAM -> Output O_i
      const traces = [
        {{ y0: 515, y1: 530, col: '#38BDF8', lbl: 'Qᵢ' }},
        {{ y0: 600, y1: 600, col: '#A3E635', lbl: 'Kⱼ' }},
        {{ y0: 685, y1: 670, col: '#FBBF24', lbl: 'Vⱼ' }},
      ];
      traces.forEach((tr, idx) => {{
        ctx.save();
        ctx.strokeStyle = tr.col;
        ctx.globalAlpha = 0.42;
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(324, tr.y0);
        ctx.bezierCurveTo(350, tr.y0, 355, tr.y1, sx + 12, tr.y1);
        ctx.stroke();
        ctx.restore();

        // Flying tile packets cycling along each trace!
        const u = (lt * 0.85 + idx * 0.31) % 1.0;
        const px = 324 + (sx + 80 - 324) * u;
        const py = tr.y0 + (tr.y1 - tr.y0) * u;
        ctx.save();
        ctx.fillStyle = tr.col;
        ctx.shadowColor = tr.col;
        ctx.shadowBlur = 14;
        drawRoundRect(px - 22, py - 18, 44, 36, 8);
        ctx.fill();
        ctx.fillStyle = '#04070E';
        ctx.font = '900 18px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(tr.lbl, px, py + 1);
        ctx.restore();
      }});

      // Live Online Softmax bell curve inside SRAM core (lights strongly after b2)
      const curveActive = easeOut(clamp01((t - s.start - 0.5) / 1.2));
      ctx.save();
      const bx0 = sx + 40, bw = sw - 80, byBase = sy + 245;
      ctx.strokeStyle = t >= b2 ? '#A3E635' : 'rgba(56,189,248,0.75)';
      ctx.lineWidth = 5;
      ctx.shadowColor = t >= b2 ? 'rgba(163,230,53,0.75)' : 'rgba(56,189,248,0.5)';
      ctx.shadowBlur = 16;
      ctx.beginPath();
      const peakShift = Math.sin(t * 2.2) * 0.16;
      for (let i = 0; i <= 60 * curveActive; i++) {{
        const u = i / 60;
        const x = bx0 + u * bw;
        const gauss = Math.exp(-Math.pow((u - (0.5 + peakShift)) / 0.16, 2));
        const y = byBase - gauss * (128 + be.k * 20);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }}
      ctx.stroke();
      ctx.restore();

      // Right: Clean O_i output stream firing rightward
      const oProg = clamp01((t - (b3 - 0.6)) / 1.0);
      ctx.save();
      ctx.strokeStyle = '#FBBF24';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(sx + sw, 600);
      ctx.lineTo(sx + sw + 95, 600);
      ctx.stroke();
      for (let k = 0; k < 3; k++) {{
        const ou = (lt * 0.72 + k * 0.33) % 1.0;
        const ox = sx + sw + 95;
        const oy = 485 + k * 84 + Math.sin(t * 3 + k) * 4;
        ctx.fillStyle = oProg > 0.1 ? 'rgba(251,191,36,0.90)' : 'rgba(251,191,36,0.35)';
        drawRoundRect(ox, oy, 94, 62, 12);
        ctx.fill();
        ctx.fillStyle = '#04070E';
        ctx.font = '900 24px NotoSansSC';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(`O${{k + 1}}`, ox + 47, oy + 32);
      }}
      ctx.restore();

      // Neon crimson Zero-Writeback laser barrier below SRAM
      ctx.save();
      const ly = 858;
      ctx.strokeStyle = '#FB7185';
      ctx.lineWidth = 5;
      ctx.setLineDash([22, 12]);
      ctx.lineDashOffset = -t * 90;
      ctx.shadowColor = '#FB7185';
      ctx.shadowBlur = 18;
      ctx.beginPath();
      ctx.moveTo(64, ly); ctx.lineTo(1016, ly);
      ctx.stroke();
      ctx.restore();
    }}

    // === ACT 4: Full-Bleed Angled Liquid-Fill Bars + Sheen & Rolling Odometers ===
    function drawAct4(t) {{
      const [k1, k2, k3] = TL_DATA.s4_kpi_beats;
      // Deterministic rolling odometers
      const pSpd = easeOut(clamp01((t - k1) / 0.85));
      const pMem = easeOut(clamp01((t - k2) / 0.75));
      odSpd.textContent = (1.0 + 3.0 * pSpd).toFixed(1) + '×';
      odMem.textContent = Math.round(100 - 90 * pMem) + '%';
      odErr.textContent = '0.00%';

      function drawBar(y, ratio, col1, col2, labelRight, prog) {{
        const x = 64, w = 952, h = 44;
        ctx.save();
        ctx.fillStyle = 'rgba(255,255,255,0.06)';
        drawRoundRect(x, y, w, h, 10);
        ctx.fill();

        const fw = Math.max(12, w * ratio * prog);
        const grad = ctx.createLinearGradient(x, y, x + fw, y);
        grad.addColorStop(0, col1);
        grad.addColorStop(1, col2);
        ctx.fillStyle = grad;
        ctx.shadowColor = col2;
        ctx.shadowBlur = 16;
        drawRoundRect(x, y, fw, h, 10);
        ctx.fill();

        // Moving specular sheen sweep
        const sheenU = ((t * 0.65) % 1.4) - 0.2;
        const sx = x + fw * sheenU;
        ctx.save();
        drawRoundRect(x, y, fw, h, 10);
        ctx.clip();
        ctx.fillStyle = 'rgba(255,255,255,0.24)';
        ctx.beginPath();
        ctx.moveTo(sx - 28, y); ctx.lineTo(sx + 18, y);
        ctx.lineTo(sx - 12, y + h); ctx.lineTo(sx - 58, y + h);
        ctx.closePath(); ctx.fill();
        ctx.restore();

        ctx.shadowBlur = 0;
        ctx.fillStyle = '#F8FAFC';
        ctx.font = '900 24px NotoSansSC';
        ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
        ctx.fillText(labelRight, x + w - 18, y + h / 2 + 1);
        ctx.restore();
      }}

      drawBar(642, 0.25, '#475569', '#64748B', '标准 1.0×', easeOut(clamp01((t - k1 + 0.2) / 0.55)));
      drawBar(698, 1.00, '#65A30D', '#A3E635', 'Flash 4.0×', pSpd);

      drawBar(832, 1.00, '#BE123C', '#FB7185', '标准 O(n²) 100%', easeOut(clamp01((t - k2 + 0.2) / 0.55)));
      drawBar(888, 0.10, '#0284C7', '#38BDF8', 'Flash O(n) 10%', easeOut(clamp01((t - k2 - 0.1) / 0.55)));
    }}

    // === ACT 5: 32-Bar Real BGM Beat-Driven Audio Visualizer ===
    function drawAct5(t) {{
      const be = beatEnvAt(t);
      const bars = 32;
      const x0 = 64, totalW = 952, gap = 8;
      const bw = (totalW - gap * (bars - 1)) / bars;
      const baseY = 1094;

      for (let i = 0; i < bars; i++) {{
        const u = i / (bars - 1);
        const centerWeight = 1.0 - Math.abs(u - 0.5) * 1.15;
        const band = i < 10 ? be.k : (i < 22 ? be.s * 0.75 + be.k * 0.45 : be.h * 0.9 + be.r);
        const wave = 0.5 + 0.5 * Math.sin(t * 7.5 + i * 0.55);
        const h = Math.max(14, (22 + (band * 115 + wave * 34) * (0.45 + 0.55 * centerWeight)));
        const grad = ctx.createLinearGradient(0, baseY - h, 0, baseY);
        grad.addColorStop(0, '#A3E635');
        grad.addColorStop(0.55, '#38BDF8');
        grad.addColorStop(1, 'rgba(56,189,248,0.18)');
        ctx.fillStyle = grad;
        drawRoundRect(x0 + i * (bw + gap), baseY - h, bw, h, 4);
        ctx.fill();
      }}
    }}

    const proxy = {{ t: 0 }};
    function renderCanvasAt() {{
      const t = proxy.t;
      ctx.clearRect(0, 0, 1080, 1920);
      const s1 = SCENES.s01, s2 = SCENES.s02, s3 = SCENES.s03, s4 = SCENES.s04, s5 = SCENES.s05;
      if (t >= s1.start && t < s1.end + 0.05) drawAct1(t);
      if (t >= s2.start - 0.05 && t < s2.end + 0.05) drawAct2(t);
      if (t >= s3.start - 0.05 && t < s3.end + 0.05) drawAct3(t);
      if (t >= s4.start - 0.05 && t < s4.end + 0.05) drawAct4(t);
      if (t >= s5.start - 0.05) drawAct5(t);
    }}

    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});

    tl.fromTo('#progress-bar', {{ scaleX: 0 }}, {{ scaleX: 1, duration: TOTAL, ease: 'none' }}, 0);
    tl.fromTo(proxy, {{ t: 0 }}, {{ t: TOTAL, duration: TOTAL, ease: 'none', onUpdate: renderCanvasAt }}, 0);
    // Subtle continuous parallax blueprint drift across entire video (kills static slide feel!)
    tl.fromTo('#bg-grid', {{ x: 0, y: 0 }}, {{ x: -60, y: -120, duration: TOTAL, ease: 'none' }}, 0);
    tl.fromTo('#s1-ghost', {{ scale: 0.88, y: 30 }}, {{ scale: 1.08, y: -30, duration: SCENES.s01.duration, ease: 'none' }}, 0);

    // Element-only beat dot pulse on real kicks (R4 safe)
    for (const kp of BEATS) {{
      if (kp.kick >= 0.65) {{
        const s = kp.kick >= 1.1 ? 1.75 : 1.38;
        tl.fromTo('#beat-dot', {{ scale: s, opacity: 1 }}, {{ scale: 1.0, opacity: 0.55, duration: 0.22, ease: 'power2.out' }}, kp.t);
      }}
    }}

    // Ambient glow mood per act
    const glowColors = {{
      s01: 'radial-gradient(circle, rgba(56,189,248,0.22) 0%, transparent 62%)',
      s02: 'radial-gradient(circle, rgba(251,113,133,0.22) 0%, transparent 62%)',
      s03: 'radial-gradient(circle, rgba(163,230,53,0.20) 0%, transparent 62%)',
      s04: 'radial-gradient(circle, rgba(251,191,36,0.18) 0%, transparent 62%)',
      s05: 'radial-gradient(circle, rgba(56,189,248,0.20) 0%, transparent 62%)',
    }};
    for (const sid of ['s01', 's02', 's03', 's04', 's05']) {{
      tl.set('#bg-glow', {{ background: glowColors[sid] }}, SCENES[sid].start);
    }}

    // === 4 DISTINCT INTER-SCENE TRANSITIONS (ZERO PPT HARD CUTS!) ===
    tl.set(['#act-s01', '#act-s02', '#act-s03', '#act-s04', '#act-s05'], {{ opacity: 0 }}, 0);
    // Act 1 enters immediately
    tl.fromTo('#act-s01', {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: 'expo.out' }}, 0);
    tl.to('#act-s01', {{ opacity: 0, duration: 0.14, ease: 'power2.in' }}, SCENES.s02.start - 0.10);

    // 1) s01 -> s02: Diagonal blade clip-path wipe
    tl.set('#act-s02', {{ opacity: 1, clipPath: 'polygon(0 0, 0 0, 0 100%, 0 100%)' }}, SCENES.s02.start);
    tl.to('#act-s02', {{ clipPath: 'polygon(0 0, 100% 0, 100% 100%, 0 100%)', duration: 0.36, ease: 'expo.out' }}, SCENES.s02.start);
    tl.to('#act-s02', {{ opacity: 0, scale: 1.08, duration: 0.18, ease: 'power2.in' }}, SCENES.s03.start - 0.16);

    // 2) s02 -> s03: Zoom-through dive into chip SRAM macro
    tl.fromTo('#act-s03', {{ opacity: 0, scale: 0.84 }}, {{ opacity: 1, scale: 1.0, duration: 0.38, ease: 'expo.out' }}, SCENES.s03.start);
    tl.to('#act-s03', {{ opacity: 0, x: -240, duration: 0.18, ease: 'power2.in' }}, SCENES.s04.start - 0.16);

    // 3) s03 -> s04: Sideways whip-pan reveal
    tl.fromTo('#act-s04', {{ opacity: 0, x: 420 }}, {{ opacity: 1, x: 0, duration: 0.34, ease: 'expo.out' }}, SCENES.s04.start);
    tl.to('#act-s04', {{ opacity: 0, duration: 0.16, ease: 'power2.in' }}, SCENES.s05.start - 0.14);

    // 4) s04 -> s05: Vertical curtain reveal
    tl.set('#act-s05', {{ opacity: 1, clipPath: 'inset(100% 0% 0% 0%)' }}, SCENES.s05.start);
    tl.to('#act-s05', {{ clipPath: 'inset(0% 0% 0% 0%)', duration: 0.44, ease: 'expo.out' }}, SCENES.s05.start);

    // === <=3 Signature Kick Slams + Accent Flash (video-shotcraft R4!) ===
    const slamTimes = [TL_DATA.s1_res_beat, SCENES.s02.start, SCENES.s04.start];
    for (const st of slamTimes) {{
      tl.fromTo('#kick-flash', {{ opacity: 0.55 }}, {{ opacity: 0, duration: 0.22, ease: 'power2.out' }}, st);
      tl.fromTo('#cam-rig', {{ scale: 1.028 }}, {{ scale: 1.0, duration: 0.22, ease: 'expo.out' }}, st);
    }}

    // Per-act element choreography locked to real beats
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

    // Lower safe-zone captions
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
"""


def build_cover_html(timeline: dict) -> str:
    bpm_lbl = f"{timeline['bpm']:.0f} BPM · 全画幅动效"
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=1080, height=1440, initial-scale=1.0" />
  <style>
    @font-face {{
      font-family: 'NotoSansSC';
      src: url('assets/fonts/NotoSansSC-VF.ttf') format('truetype');
      font-weight: 100 900;
      font-display: block;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      width: 1080px; height: 1440px; overflow: hidden;
      background: #04070E; font-family: 'NotoSansSC', sans-serif; color: #F8FAFC;
    }}
    #root {{
      position: relative; width: 1080px; height: 1440px; overflow: hidden;
      background: radial-gradient(circle at 80% 22%, rgba(56,189,248,0.26) 0%, transparent 44%),
                  radial-gradient(circle at 18% 78%, rgba(163,230,53,0.20) 0%, transparent 45%),
                  linear-gradient(155deg, #091528 0%, #04070E 65%, #020408 100%);
      padding: 86px 76px;
    }}
    .grid {{
      position: absolute; inset: 0; opacity: 0.28;
      background-image: linear-gradient(rgba(56,189,248,0.12) 1px, transparent 1px), linear-gradient(90deg, rgba(56,189,248,0.12) 1px, transparent 1px);
      background-size: 60px 60px;
    }}
    .wm {{ position: absolute; right: -16px; top: 310px; font-size: 400px; font-weight: 900; color: rgba(163,230,53,0.07); letter-spacing: -0.05em; }}
    .badge {{ position: relative; display: inline-block; padding: 12px 28px; border-radius: 999px; background: rgba(163,230,53,0.14); border: 1.5px solid rgba(163,230,53,0.58); color: #A3E635; font-size: 28px; font-weight: 800; letter-spacing: 0.08em; }}
    .l1 {{ position: relative; font-size: 138px; font-weight: 900; line-height: 1.04; margin-top: 56px; color: #FBBF24; }}
    .l2 {{ position: relative; font-size: 108px; font-weight: 900; line-height: 1.10; margin-top: 10px; color: #F8FAFC; }}
    .l3 {{ position: relative; font-size: 88px; font-weight: 900; line-height: 1.16; margin-top: 10px; color: #38BDF8; }}
    .sub {{ position: relative; margin-top: 40px; font-size: 38px; font-weight: 700; color: #CBD5E1; line-height: 1.42; border-left: 8px solid #A3E635; padding-left: 26px; }}
    .stats {{ position: absolute; left: 76px; right: 76px; bottom: 92px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 28px; }}
    .st {{ border-left: 5px solid #A3E635; padding-left: 20px; }}
    .st.c {{ border-color: #38BDF8; }} .st.y {{ border-color: #FBBF24; }}
    .bv {{ font-size: 74px; font-weight: 900; line-height: 1.02; }}
    .bl {{ font-size: 30px; font-weight: 700; color: #CBD5E1; margin-top: 8px; }}
  </style>
</head>
<body>
  <div id="root" data-composition-id="cover" data-start="0" data-duration="1" data-width="1080" data-height="1440">
    <div class="grid"></div>
    <div class="wm">4×</div>
    <div class="badge">{html.escape(bpm_lbl)}</div>
    <div class="l1">提速 4 倍</div>
    <div class="l2">不改公式</div>
    <div class="l3">绕开显存墙</div>
    <div class="sub">拆解 FlashAttention<br />为什么减少数据搬运比猛堆算力更管用</div>
    <div class="stats">
      <div class="st"><div class="bv" style="color:#A3E635;">4×</div><div class="bl">训练提速</div></div>
      <div class="st c"><div class="bv" style="color:#38BDF8;">-90%</div><div class="bl">显存占用</div></div>
      <div class="st y"><div class="bv" style="color:#FBBF24;">0</div><div class="bl">数学误差</div></div>
    </div>
  </div>
  <script>window.__timelines = window.__timelines || {{}};</script>
</body>
</html>
"""


def master_dual_outputs(
    raw_mp4: pathlib.Path,
    vo_wav: pathlib.Path,
    sfx_wav: pathlib.Path,
    timeline: dict,
    out_bgm: pathlib.Path,
    out_nobgm: pathlib.Path,
) -> None:
    dur = float(timeline["total_duration"])
    bgm_ss = float(timeline["bgm_start_sec"])
    bgm_file = pathlib.Path(timeline["bgm_path"])
    fade_out_st = max(0.5, dur - 1.45)

    # Pre-normalize trimmed BGM clip so Openverse quiet loops (-26dB) & Mixkit loud tracks (-10dB) match identically!
    bgm_prep = AUDIO_DIR / "_bgm_prep.wav"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-ss", f"{bgm_ss:.4f}", "-i", str(bgm_file),
            "-t", f"{dur + 0.5:.3f}",
            "-af", "aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=9",
            "-c:a", "pcm_s16le", str(bgm_prep),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    fc_bgm = (
        f"[1:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=1.0,asplit=2[vo_mix][vo_sc];"
        f"[2:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume={SFX_VOL:.2f}[sfx];"
        f"[3:a]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,"
        f"volume={BGM_BASE_VOL:.2f},afade=t=in:st=0:d=0.35,afade=t=out:st={fade_out_st:.3f}:d=1.45[bgm_raw];"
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
    print(f"[MASTER] BGM + Auto-Ducking MP4: {out_bgm.name} ({out_bgm.stat().st_size / 1024 / 1024:.2f} MB)")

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
    print(f"[MASTER] No-BGM (VO+SFX) MP4   : {out_nobgm.name} ({out_nobgm.stat().st_size / 1024 / 1024:.2f} MB)")


def verify_beat_alignment(final_mp4: pathlib.Path, timeline: dict) -> None:
    tmp_wav = OUT_DIR / "_verify_audio.wav"
    bgm_prep = AUDIO_DIR / "_bgm_prep.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(final_mp4), "-vn", "-ac", "1", "-ar", "22050", "-c:a", "pcm_s16le", str(tmp_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    checker = (
        "import numpy as np, librosa; "
        f"y, sr = librosa.load(r'{tmp_wav}', sr=22050, mono=True); "
        f"b_ref, _ = librosa.load(r'{bgm_prep}', sr=22050, mono=True, duration=12.0); "
        "n = min(len(y), len(b_ref)); "
        "s1 = (y[:n]-y[:n].mean())/(y[:n].std()+1e-9); "
        "s2 = (b_ref[:n]-b_ref[:n].mean())/(b_ref[:n].std()+1e-9); "
        "c = np.correlate(s1, s2, mode='full'); "
        "lag = int(np.argmax(c) - (n - 1)); "
        "lag_ms = lag / sr * 1000.0; "
        "print(f'SYNC_LAG_SAMPLES={lag} ({lag_ms:+.2f} ms = {lag_ms/33.333:+.2f} frames @30fps)')"
    )
    res = subprocess.run(
        ["uv", "run", "--with", "numpy", "--with", "scipy", "--with", "librosa", "--python", "3.11", "python", "-c", checker],
        capture_output=True, text=True,
    )
    print("[VERIFY] " + (res.stdout.strip() or res.stderr.strip()[-240:]))
    tmp_wav.unlink(missing_ok=True)
    bgm_prep.unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mood", default="tech_electro", choices=list(bgm_collector.MOOD_QUERIES.keys()))
    ap.add_argument("--bgm-file", default=None, help="Reuse a specific collected BGM file")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()

    for d in (OUT_DIR, AUDIO_DIR, BUILD_DIR / "assets" / "fonts", BUILD_DIR / "assets" / "js", COVER_DIR / "assets" / "fonts"):
        d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SHARED_FONT, BUILD_DIR / "assets" / "fonts" / "NotoSansSC-VF.ttf")
    shutil.copy2(SHARED_GSAP, BUILD_DIR / "assets" / "js" / "gsap.min.js")
    shutil.copy2(SHARED_FONT, COVER_DIR / "assets" / "fonts" / "NotoSansSC-VF.ttf")

    # Reuse already-analyzed beat data & bgm meta on second pass (e.g. render after --check-only)
    meta_json = AUDIO_DIR / "bgm_meta.json"
    beat_json = AUDIO_DIR / "beat_data.json"
    if not args.bgm_file and meta_json.exists() and beat_json.exists() and not args.check_only:
        bgm_meta = json.loads(meta_json.read_text(encoding="utf-8"))
        beat_data = json.loads(beat_json.read_text(encoding="utf-8"))
        print(f"[BGM ] Reusing staged BGM: {bgm_meta.get('title')} ({bgm_meta.get('license')})")
    else:
        bgm_meta, beat_data = select_and_analyze_bgm(args.mood, bgm_override=args.bgm_file, offline=args.offline)

    timeline = generate_beat_locked_audio(beat_data, bgm_meta)
    sfx_wav = synthesize_beat_sfx(timeline)

    (BUILD_DIR / "index.html").write_text(build_index_html(timeline), encoding="utf-8")
    (COVER_DIR / "index.html").write_text(build_cover_html(timeline), encoding="utf-8")

    # Zero-Horizon guard
    combined = (BUILD_DIR / "index.html").read_text(encoding="utf-8") + (COVER_DIR / "index.html").read_text(encoding="utf-8")
    if "horizon" in combined.lower():
        raise SystemExit("ERROR: Forbidden word 'Horizon' detected!")

    print("[CHECK] Running hyperframes check --json ...")
    chk = subprocess.run(_hf_cmd("check", "--json"), cwd=str(BUILD_DIR), capture_output=True, text=True, encoding="utf-8", errors="ignore")
    try:
        res = json.loads(chk.stdout)
        print(f"[CHECK] ok={res.get('ok')}")
        for k in ("lint", "runtime", "layout", "motion", "contrast", "craft", "audio"):
            blk = res.get(k, {})
            print(f"  {k}: errors={blk.get('errorCount', 0)} warnings={blk.get('warningCount', 0)}")
            for f in blk.get("findings", []):
                if f.get("severity") == "error":
                    print(f"    - [error] {f.get('code')}: {f.get('message','')[:140]}")
    except Exception:
        print("[CHECK] tail:", chk.stdout[-400:])

    if args.check_only:
        return

    # 3:4 Cover snapshot
    tmp_cov = OUT_DIR / "_tmp_cov"
    if tmp_cov.exists():
        shutil.rmtree(tmp_cov)
    subprocess.run(_hf_cmd("snapshot", "--at", "0", "--out", str(tmp_cov)), cwd=str(COVER_DIR), check=True)
    dst_cov = OUT_DIR / f"{SLUG}_cover_3x4.png"
    shutil.copy2(tmp_cov / "frame-00-at-0s.png", dst_cov)
    shutil.rmtree(tmp_cov, ignore_errors=True)
    print(f"[COVER] Saved: {dst_cov.name} ({dst_cov.stat().st_size} bytes)")

    raw_mp4 = OUT_DIR / f"{SLUG}_raw.mp4"
    out_bgm = OUT_DIR / f"{SLUG}.mp4"
    out_nobgm = OUT_DIR / f"{SLUG}_nobgm.mp4"
    print("[RENDER] Rendering raw full-bleed kinetic 2D HyperFrames MP4 ...")
    subprocess.run(_hf_cmd("render", "--output", str(raw_mp4)), cwd=str(BUILD_DIR), check=True)

    master_dual_outputs(raw_mp4, AUDIO_DIR / "narration_master.wav", sfx_wav, timeline, out_bgm, out_nobgm)
    raw_mp4.unlink(missing_ok=True)

    info = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration,size,bit_rate:stream=codec_name,width,height,r_frame_rate,sample_rate", "-of", "compact", str(out_bgm)],
        text=True,
    ).strip()
    print("[FFPROBE]\n" + info)
    for label, p in (("BGM", out_bgm), ("NO_BGM", out_nobgm)):
        ln = subprocess.run(["ffmpeg", "-i", str(p), "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
        vals = [line.strip() for line in ln.stderr.splitlines() if any(k in line for k in ('"input_i"', '"input_tp"', '"input_lra"'))]
        print(f"[LOUDNESS {label}] " + " ".join(vals))

    verify_beat_alignment(out_bgm, timeline)


if __name__ == "__main__":
    main()
