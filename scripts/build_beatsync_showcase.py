#!/usr/bin/env python3
"""Upgraded Voiceover + Auto-BGM Beat-Sync 2D Showcase (FlashAttention, 1080x1920, 30fps).

Applies the exact best practices found across our installed skills:
  - media-use: Local beat analysis (hyperframes beats) + vocal-first mixing.
  - video-shotcraft (music-beat-sync.md & sound-design.md):
      * Least-squares beat grid & 3-band drum transient detection (scripts/beat_analyzer.py)
      * Native-tempo BGM window starting on the strongest bar-aligned downbeat (NO tempo warping!)
      * Every scene cut, diagram step, and SFX cue snapped onto REAL kick/snare beats (beatT(n))
      * Restrained element-level kick pulses + <=3 stage slams (aesthetic-rules R4)
      * Post-render AAC priming offset & cut-to-beat error verification table
      * Dual delivery: BGM version + No-BGM (VO + SFX) version
  - invideo-media (voice-music.md):
      * Expressive per-act voiceover (zh-CN-YunjianNeural with dynamic rate/pitch/volume)
      * Broadcast vocal chain (highpass 85Hz, warm 220Hz body, 3.4kHz presence, 7.5kHz de-ess, compressor)
      * Automatic vocal-driven BGM sidechain ducking (FFmpeg sidechaincompress) — swells on pauses & outro!
      * Clean ~2.6s music-only outro tail after the final spoken line
      * -14 LUFS loudness normalization (TP -1.0 dBTP)
"""

from __future__ import annotations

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

FACTORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
SLUG = "showcase_2d_beatsync_flashattn"
BUILD_DIR = FACTORY_ROOT / "builds" / SLUG
OUT_DIR = BUILD_DIR / "output"
AUDIO_DIR = BUILD_DIR / "assets" / "audio"
COVER_DIR = BUILD_DIR / "cover_3x4"
SHARED_FONT = FACTORY_ROOT / "assets" / "fonts" / "NotoSansSC-VF.ttf"
SHARED_GSAP = FACTORY_ROOT / "assets" / "js" / "gsap.min.js"
SHARED_BGM = FACTORY_ROOT / "assets" / "bgm" / "we_never_若如初见.mp3"
HF_CLI = os.environ.get("HF_CLI") or r"C:\Users\Haokun LI\.gemini\config\skills\hyperframes\scripts\plugin-cli.mjs"

# Upgraded voiceover: expressive authoritative male tech-explainer voice
VOICE = "zh-CN-YunjianNeural"
BGM_BASE_VOL = 0.56   # pre-duck level (sidechaincompress pulls down ~8dB during speech, swells in gaps!)
SFX_VOL = 0.55        # restrained per sound-design.md (lets real drums breathe)

SCENES = [
    {
        "id": "s01",
        "kicker": "2026 · 底层架构解密",
        "title_l1": "算力明明没吃满",
        "title_l2": "怎么凭空提速 ",
        "title_accent": "4 倍？",
        "chip": "FlashAttention · 数学严格无损",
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
        "kicker": "瓶颈 · HBM 显存墙",
        "title_l1": "反复搬砖：",
        "title_l2": "全卡死在 ",
        "title_accent": "慢速读写",
        "chip": "HBM 显存带宽堵塞 · 算力饥饿",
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
        "title_l1": "分块驻留：",
        "title_l2": "只在高速缓存 ",
        "title_accent": "一次算完",
        "chip": "01 分块加载 · 02 在线归一 · 03 零写回",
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
        "title_l1": "不改公式：",
        "title_l2": "性能与显存 ",
        "title_accent": "双爆发",
        "chip": "4× 提速 · -90% 显存 · 0 数学误差",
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
        "kicker": "总结 · 工程智慧",
        "title_l1": "懂硬件搬运",
        "title_l2": "比猛堆算力 ",
        "title_accent": "更管用",
        "chip": "关注我 · 下期拆解更多硬核 AI",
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


def parse_vtt_bounds(vtt_path: pathlib.Path, fallback: float) -> tuple[float, float]:
    pat = re.compile(r"(\d+):(\d+):(\d+[.,]\d+)\s*-->\s*(\d+):(\d+):(\d+[.,]\d+)")
    starts, ends = [], []
    if vtt_path.exists():
        for line in vtt_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = pat.search(line)
            if m:
                to_s = lambda h, mn, s: int(h) * 3600 + int(mn) * 60 + float(s.replace(",", "."))
                starts.append(to_s(m.group(1), m.group(2), m.group(3)))
                ends.append(to_s(m.group(4), m.group(5), m.group(6)))
    return (min(starts), max(ends)) if starts else (0.06, max(0.5, fallback - 0.10))


def ensure_beat_data(beat_json: pathlib.Path, target_dur: float = 44.0) -> dict:
    """Run scripts/beat_analyzer.py via uv+librosa if beat_data.json is missing."""
    if not beat_json.exists():
        analyzer = FACTORY_ROOT / "scripts" / "beat_analyzer.py"
        subprocess.run(
            ["uv", "run", "--with", "numpy", "--with", "scipy", "--with", "librosa", "--python", "3.11",
             str(analyzer), str(SHARED_BGM), "--out", str(beat_json), "--target-dur", str(target_dur)],
            check=True,
        )
    return json.loads(beat_json.read_text(encoding="utf-8"))


def snap_to_strong_beat(beats: list[dict], min_t: float, max_window: float = 1.65) -> dict:
    """Pick the highest-energy kick/snare beat inside [min_t, min_t + max_window]."""
    cands = [b for b in beats if min_t <= b["rel_t"] <= min_t + max_window]
    if not cands:
        cands = [b for b in beats if b["rel_t"] >= min_t][:2]
    if not cands:
        return beats[-1]
    return max(cands, key=lambda b: b["kick"] * 1.15 + b["snare"] * 0.45 + (0.15 if b["rel_n"] % 2 == 0 else 0.0))


def generate_beat_locked_audio(beat_data: dict) -> dict:
    """Generate expressive per-act voiceover, apply studio vocal EQ/comp, and lock cuts to real beats."""
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    beats = beat_data["window_beats"]
    raw_segs = []

    for sc in SCENES:
        sid = sc["id"]
        p = sc["prosody"]
        mp3 = AUDIO_DIR / f"{sid}_raw.mp3"
        vtt = AUDIO_DIR / f"{sid}_raw.vtt"
        wav = AUDIO_DIR / f"{sid}_vo.wav"
        if not mp3.exists():
            cmd = _edge_tts_cmd(
                "--voice", VOICE,
                f"--rate={p['rate']}",
                f"--pitch={p['pitch']}",
                f"--volume={p['volume']}",
                "--text", sc["narration"],
                "--write-media", str(mp3),
                "--write-subtitles", str(vtt),
            )
            subprocess.run(cmd, check=True)
        # Studio vocal chain: HPF + chest warmth + mobile clarity + gentle de-ess + broadcast comp + trim silence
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
        v_s, v_e = parse_vtt_bounds(vtt, dur)
        raw_segs.append({"sc": sc, "wav": wav, "dur": dur, "v_s": v_s, "v_e": v_e})
        print(f"[VO  ] {sid} ({VOICE} r={p['rate']} p={p['pitch']}): {dur:.3f}s")

    # Lock every scene transition strictly onto a REAL strong beat from beat_data.json!
    scenes_meta = []
    captions = []
    voice_placements = []
    cur_beat = beats[0]  # start right on downbeat b0 @ 0.000s

    for i, item in enumerate(raw_segs):
        sc = item["sc"]
        sid = sc["id"]
        s_start = round(float(cur_beat["rel_t"]), 4)
        # Let voice begin slightly after scene cut (0.08s breathe for hit clarity; s01 at 0.06s)
        vo_offset = 0.06 if i == 0 else 0.12
        vo_start = round(s_start + vo_offset, 4)
        vo_end = vo_start + item["dur"]

        if i < len(raw_segs) - 1:
            # Minimum breath before next strong kick cut
            next_beat = snap_to_strong_beat(beats, vo_end + 0.18, max_window=1.60)
            s_end = round(float(next_beat["rel_t"]), 4)
            cut_beat_info = next_beat
        else:
            # Clean ~2.4–3.2s music-only outro tail after final spoken line (invideo-media rule!)
            end_beat = snap_to_strong_beat(beats, vo_end + 2.15, max_window=1.80)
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

        # Distribute captions across actual voiced span (no early flash, no overlap)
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

    # Assemble single deterministic master narration WAV (exact sample-aligned placements!)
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

    # Also encode MP3 for HyperFrames HTML <audio> tag preview/check
    vo_mp3 = AUDIO_DIR / "narration.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(vo_wav), "-c:a", "libmp3lame", "-b:a", "192k", str(vo_mp3)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    # Select exact internal beat cues (strictly from real beats in each scene!)
    beat_cues = {}
    for sm in scenes_meta:
        sid = sm["id"]
        in_scene = [b for b in beats if sm["start"] + 0.35 <= b["rel_t"] <= sm["end"] - 0.35]
        # Strong kicks inside this scene for element hits
        kicks = sorted(in_scene, key=lambda b: b["kick"] * 1.1 + b["snare"] * 0.3, reverse=True)
        beat_cues[sid] = {
            "all_beats": [round(b["rel_t"], 4) for b in in_scene if b["kick"] >= 0.45],
            "strong_kicks": sorted([round(b["rel_t"], 4) for b in kicks[:4]]),
        }

    # Pick exact 3 sequential step beats inside s03
    s3 = next(s for s in scenes_meta if s["id"] == "s03")
    s3_beats = [b for b in beats if s3["start"] + 0.8 <= b["rel_t"] <= s3["end"] - 0.8]
    s3_step_beats = [
        round(s3_beats[min(len(s3_beats) - 1, idx)]["rel_t"], 4)
        for idx in (1, max(2, len(s3_beats) // 3), max(3, (2 * len(s3_beats)) // 3))
    ]
    # Pick exact 3 KPI beats inside s04 + equivalence seal beat
    s4 = next(s for s in scenes_meta if s["id"] == "s04")
    s4_beats = [b for b in beats if s4["start"] + 0.4 <= b["rel_t"] <= s4["end"] - 0.6]
    s4_kpi_beats = [
        round(s4_beats[min(len(s4_beats) - 1, idx)]["rel_t"], 4)
        for idx in (1, 3, 5)
    ]
    s4_eq_beat = round(s4_beats[min(len(s4_beats) - 1, 7)]["rel_t"], 4)

    # Pick s01 hook kick & bypass arc beats
    s1 = next(s for s in scenes_meta if s["id"] == "s01")
    s1_kicks = [b for b in beats if s1["start"] + 0.8 <= b["rel_t"] <= s1["end"] - 1.2]
    s1_res_beat = round(max(s1_kicks[:3], key=lambda b: b["kick"])["rel_t"], 4) if s1_kicks else round(s1["start"] + 1.075, 4)
    s1_arc_beat = round(s1_kicks[min(len(s1_kicks) - 1, 4)]["rel_t"], 4) if len(s1_kicks) > 4 else round(s1["start"] + 3.2, 4)

    timeline = {
        "total_duration": total_dur,
        "bpm": beat_data["bpm"],
        "beat_interval": beat_data["T"],
        "bgm_start_sec": beat_data["best_start_sec"],
        "bgm_start_beat": beat_data["best_start_beat"],
        "voice": VOICE,
        "scenes": scenes_meta,
        "captions": captions,
        "beat_cues": beat_cues,
        "s1_res_beat": s1_res_beat,
        "s1_arc_beat": s1_arc_beat,
        "s3_step_beats": s3_step_beats,
        "s4_kpi_beats": s4_kpi_beats,
        "s4_eq_beat": s4_eq_beat,
        "kick_pulses": [
            {"t": round(b["rel_t"], 4), "kick": float(b["kick"])}
            for b in beats
            if 0.0 <= b["rel_t"] <= total_dur and b["kick"] >= 0.68
        ],
    }
    (AUDIO_DIR / "timeline_data.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[PLAN] total={total_dur:.3f}s | BPM={beat_data['bpm']} | bgm_ss={beat_data['best_start_sec']}s")
    for sm in scenes_meta:
        print(f"  {sm['id']}: [{sm['start']:.3f}s (b{sm['start_beat']}, k={sm['start_kick']:.2f}) -> {sm['end']:.3f}s (b{sm['end_beat']})] dur={sm['duration']:.3f}s vo={sm['vo_dur']:.3f}s")
    return timeline


def synthesize_beat_sfx(timeline: dict) -> pathlib.Path:
    """Restrained, peak-aligned cinema SFX on real musical beats (lets BGM drums lead)."""
    sr = 48000
    total = float(timeline["total_duration"]) + 0.5
    n_samples = int(sr * total)
    buf = [0.0] * n_samples
    rng = random.Random(2026)

    def add_tone(t0: float, dur: float, sample_fn, gain: float = 0.30):
        i0 = max(0, int(t0 * sr))
        count = int(dur * sr)
        for k in range(count):
            idx = i0 + k
            if idx >= n_samples:
                break
            u = k / max(1, count - 1)
            buf[idx] += sample_fn(k / sr, u) * gain

    def sub_hit(t0: float, g: float = 0.44):
        phase = 0.0
        def fn(dt, u):
            nonlocal phase
            freq = 122.0 * math.exp(-u * 2.4) + 36.0
            phase += 2.0 * math.pi * freq / sr
            env = math.sin(min(1.0, u / 0.03) * math.pi * 0.5) * math.exp(-u * 4.2)
            return math.sin(phase) * env
        add_tone(t0, 0.55, fn, gain=g)

    def whoosh(t0: float, dur: float = 0.34):
        prev = 0.0
        def fn(dt, u):
            nonlocal prev
            n = rng.uniform(-1.0, 1.0)
            alpha = 0.05 + 0.30 * math.sin(u * math.pi)
            prev += alpha * (n - prev)
            return prev * (math.sin(u * math.pi) ** 1.8) * 1.8
        # Peak lands at ~0.55*dur; caller passes target_beat - 0.18s!
        add_tone(t0, dur, fn, gain=0.28)

    def tick(t0: float, f0: float = 680.0):
        phase = 0.0
        def fn(dt, u):
            nonlocal phase
            freq = f0 * (1.0 - 0.45 * u)
            phase += 2.0 * math.pi * freq / sr
            env = min(1.0, u / 0.025) * math.exp(-u * 14.0)
            return math.sin(phase) * env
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
            n = rng.uniform(-0.6, 0.6)
            return (0.45 * sq + 0.55 * n) * ((1.0 - u) ** 1.3)
        add_tone(t0, 0.20, fn, gain=0.18)

    def riser(t_end: float, dur: float = 0.62):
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
    # 3 restrained signature slams (R4 <=3!) aligned to exact kick beats
    sub_hit(timeline["s1_res_beat"], 0.40); cues += 1            # Slam 1: Hook 4.0x
    sub_hit(s_map["s02"]["start"], 0.42); cues += 1              # Slam 2: HBM Memory Wall
    sub_hit(s_map["s04"]["start"], 0.42); cues += 1              # Slam 3: 4x Proof Reveal

    # Scene transitions (riser/whoosh leading into exact beat!)
    whoosh(max(0.0, s_map["s02"]["start"] - 0.19)); cues += 1
    glitch(s_map["s02"]["start"] + 0.04); cues += 1
    riser(s_map["s03"]["start"], 0.62); cues += 1
    whoosh(max(0.0, s_map["s03"]["start"] - 0.18)); cues += 1
    riser(s_map["s04"]["start"], 0.56); cues += 1
    whoosh(max(0.0, s_map["s05"]["start"] - 0.19)); cues += 1

    # Beat-locked step ticks & proof chimes (rising pitch ladder!)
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
    s_map = {s["id"]: s for s in timeline["scenes"]}
    tl_json = json.dumps(timeline, ensure_ascii=False)

    cap_divs = []
    for idx, c in enumerate(timeline["captions"]):
        inner = format_caption_html(c["text"], c["highlights"], c["color"])
        cap_divs.append(
            f'      <div id="cap-{idx}" class="cap-item" data-start="{c["start"]}" data-duration="{c["duration"]}">'
            f'<span class="cap-pill">{inner}</span></div>'
        )
    caps_html = "\n".join(cap_divs)

    s02_cells = "".join(
        f'<div class="mx-cell {"hot" if (r + col) % 2 == 0 or r == col else ""}">{r},{col}</div>'
        for r in range(4) for col in range(4)
    )

    scene_stage_map = {
        "s01": """        <div class="stage-panel s1-panel">
          <div class="panel-hdr">
            <span class="ph-dot cyan"></span>
            <span>GPU 训练瓶颈诊断</span>
            <span class="ph-tag">REALITY CHECK</span>
          </div>
          <div class="meter-block">
            <div class="meter-row">
              <div class="meter-label">
                <span class="ml-title">GPU 算力核心利用率</span>
                <span class="ml-sub">Tensor Core · 计算单元大量干等</span>
              </div>
              <span class="ml-val c-gold">未吃满</span>
            </div>
            <div class="meter-track">
              <div class="meter-fill mf-low" id="s1-bar-gpu"></div>
              <div class="meter-mark" style="left: 28%;"></div>
              <div class="meter-idle-zone"><span>IDLE · 算力饥饿区</span></div>
            </div>
          </div>
          <div class="meter-block">
            <div class="meter-row">
              <div class="meter-label">
                <span class="ml-title">HBM 显存读写带宽</span>
                <span class="ml-sub">Attention 中间矩阵频繁往返搬运</span>
              </div>
              <span class="ml-val c-red">堵死</span>
            </div>
            <div class="meter-track">
              <div class="meter-fill mf-full" id="s1-bar-hbm"></div>
              <div class="meter-stripe"></div>
            </div>
          </div>
          <div class="s1-bypass-wrap">
            <svg class="s1-arc-svg" viewBox="0 0 840 130" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M 90 100 L 750 100" stroke="rgba(251,113,133,0.45)" stroke-width="6" stroke-dasharray="12 10" />
              <rect x="330" y="76" width="180" height="46" rx="12" fill="rgba(42,14,22,0.95)" stroke="#FB7185" stroke-width="2.5" />
              <text x="420" y="106" text-anchor="middle" fill="#FDA4AF" font-size="22" font-weight="800" font-family="NotoSansSC">HBM 显存墙</text>
              <path id="s1-bypass-path" d="M 90 96 C 180 -10, 660 -10, 750 96" stroke="#A3E635" stroke-width="8" stroke-linecap="round" stroke-dasharray="860" stroke-dashoffset="860" />
              <polygon id="s1-bypass-arrow" points="754,96 722,74 748,58" fill="#A3E635" opacity="0" />
              <rect id="s1-arc-badge" x="258" y="2" width="324" height="44" rx="22" fill="rgba(14,32,22,0.96)" stroke="#A3E635" stroke-width="2" opacity="0" />
              <text id="s1-arc-txt" x="420" y="31" text-anchor="middle" fill="#A3E635" font-size="22" font-weight="900" font-family="NotoSansSC" opacity="0">FlashAttention 绕开路径</text>
            </svg>
          </div>
          <div class="s1-result-card" id="s1-result">
            <div class="sr-left">
              <div class="sr-kicker">数学严格无损</div>
              <div class="sr-desc">绕开显存墙 · 释放闲置算力</div>
            </div>
            <div class="sr-right">
              <span class="sr-big">4.0×</span>
              <span class="sr-unit">训练提速</span>
            </div>
          </div>
          <div class="s1-mini-flow" id="s1-ribbon">
            <div class="mf-chip c-b">Q · K · V</div><span class="mf-arr">→</span>
            <div class="mf-chip c-g">片上 SRAM 分块</div><span class="mf-arr">→</span>
            <div class="mf-chip c-y">零写回融合</div>
          </div>
        </div>""",

        "s02": f"""        <div class="stage-panel s2-panel">
          <div class="panel-hdr hdr-red">
            <span class="ph-dot red"></span>
            <span>标准 Attention · 反复搬砖现场</span>
            <span class="ph-tag red">BOTTLENECK</span>
          </div>
          <div class="s2-compute-box">
            <div class="box-title-row">
              <span class="bt-main">GPU 算力核心 (Compute / SRAM)</span>
              <span class="bt-badge wait" id="s2-wait-badge">⏳ 干等带宽</span>
            </div>
            <div class="box-spec">算得极快 · 容量很小 · 每步都要等数据回来</div>
          </div>
          <div class="s2-pipe-zone">
            <div class="pipe-rail">
              <div class="pipe-dir">↓ 写回 HBM</div>
              <div class="pipe-lanes">
                <div class="pipe-lane"><div class="pkt p-red" id="s2-pkt-w1">S=QKᵀ</div></div>
                <div class="pipe-lane"><div class="pkt p-org" id="s2-pkt-w2">P=SM</div></div>
              </div>
            </div>
            <div class="pipe-center-wall" id="s2-wall">
              <div class="wall-icon">⚠</div>
              <div class="wall-t1">慢速 HBM</div>
              <div class="wall-t2">带宽堵死</div>
            </div>
            <div class="pipe-rail">
              <div class="pipe-dir">↑ 重新读取</div>
              <div class="pipe-lanes">
                <div class="pipe-lane"><div class="pkt p-org" id="s2-pkt-r1">读 S</div></div>
                <div class="pipe-lane"><div class="pkt p-red" id="s2-pkt-r2">读 P</div></div>
              </div>
            </div>
          </div>
          <div class="s2-hbm-box">
            <div class="box-title-row">
              <span class="bt-main c-red">HBM 主显存 (慢速大仓库)</span>
              <span class="bt-badge red">占用 O(n²)</span>
            </div>
            <div class="mx-wrap">
              <div class="mx-grid" id="s2-grid">{s02_cells}</div>
              <div class="mx-meta">
                <div class="mm-big">N × N</div>
                <div class="mm-lbl">庞大注意力矩阵</div>
                <div class="mm-sub">序列翻倍 → 读写暴增 4×</div>
              </div>
            </div>
          </div>
          <div class="s2-warn-row">
            <div class="warn-card"><div class="wc-num">O(n²)</div><div class="wc-lbl">中间矩阵读写爆炸</div></div>
            <div class="warn-card"><div class="wc-num">反复搬砖</div><div class="wc-lbl">算力只能干等带宽</div></div>
          </div>
        </div>""",

        "s03": """        <div class="stage-panel s3-panel">
          <div class="panel-hdr hdr-lime">
            <span class="ph-dot lime"></span>
            <span>FlashAttention · 分块驻留流水线</span>
            <span class="ph-tag lime">IO-AWARE</span>
          </div>
          <div class="s3-arch">
            <div class="s3-hbm">
              <div class="s3-col-lbl c-muted">HBM 慢显存</div>
              <div class="tile-stack">
                <div class="qkv-tile t-q" id="s3-tq">Qᵢ<small>小块</small></div>
                <div class="qkv-tile t-k" id="s3-tk">Kⱼ<small>小块</small></div>
                <div class="qkv-tile t-v" id="s3-tv">Vⱼ<small>小块</small></div>
              </div>
              <div class="s3-col-note">切分成小块<br/>顺序送入</div>
            </div>
            <div class="s3-arrow-col">
              <svg width="72" height="64" viewBox="0 0 72 64" fill="none">
                <path id="s3-in-line" d="M 4 32 L 58 32" stroke="#38BDF8" stroke-width="6" stroke-dasharray="60" stroke-dashoffset="60" stroke-linecap="round"/>
                <polygon id="s3-in-head" points="68,32 48,18 48,46" fill="#38BDF8" opacity="0"/>
              </svg>
              <div class="arr-cap c-cyan">加载一次</div>
            </div>
            <div class="s3-sram">
              <div class="sram-hdr">
                <span class="sram-title">片上 SRAM 高速缓存</span>
                <span class="sram-badge">极速融合计算</span>
              </div>
              <div class="fusion-node" id="s3-fn1">
                <span class="fn-num">01</span>
                <div class="fn-txt"><div class="fn-main">接收 Qᵢ · Kⱼ · Vⱼ 小块</div><div class="fn-sub">尺寸刚好装进片上高速缓存</div></div>
              </div>
              <div class="fusion-link">↓</div>
              <div class="fusion-node fn-hi" id="s3-fn2">
                <span class="fn-num">02</span>
                <div class="fn-txt"><div class="fn-main">QKᵀ → 在线 Softmax → ×V</div><div class="fn-sub">动态更新最大值 m 与归一化因子 l</div></div>
              </div>
              <div class="fusion-link">↓</div>
              <div class="fusion-node fn-out" id="s3-fn3">
                <span class="fn-num">03</span>
                <div class="fn-txt"><div class="fn-main">直接输出最终 Oᵢ</div><div class="fn-sub">中间 N×N 大表彻底不落地</div></div>
              </div>
            </div>
          </div>
          <div class="s3-block-bar" id="s3-zero-bar">
            <span class="zb-x">✕</span>
            <span class="zb-txt">禁止写回中间 S / P 矩阵到慢速 HBM</span>
            <span class="zb-tag">ZERO WRITEBACK</span>
          </div>
          <div class="step-row">
            <div class="step-card" id="st-1"><span class="sn">01</span><span>数据切进高速片上缓存 SRAM</span></div>
            <div class="step-card" id="st-2"><span class="sn">02</span><span>融合在线 Softmax 归一化算子</span></div>
            <div class="step-card" id="st-3"><span class="sn">03</span><span>中间结果彻底零写回慢显存</span></div>
          </div>
        </div>""",

        "s04": """        <div class="stage-panel s4-panel">
          <div class="panel-hdr hdr-gold">
            <span class="ph-dot gold"></span>
            <span>实测对比 · 不改公式的双爆发</span>
            <span class="ph-tag gold">BENCHMARK</span>
          </div>
          <div class="kpi-row">
            <div class="kpi-card" id="kp-1"><div class="kv c-lime">4×</div><div class="kl">训练提速</div></div>
            <div class="kpi-card" id="kp-2"><div class="kv c-cyan">-90%</div><div class="kl">显存占用</div></div>
            <div class="kpi-card" id="kp-3"><div class="kv c-gold">0</div><div class="kl">数学误差</div></div>
          </div>
          <div class="cmp-card">
            <div class="cmp-hdr"><span class="ch-title">训练整体速度</span><span class="ch-hint c-lime">越高越好 ↑</span></div>
            <div class="cmp-row"><span class="cr-lbl">标准方案</span><div class="cr-track"><div class="cr-bar bar-slate" id="s4-spd-base" style="width: 25%;"></div></div><span class="cr-val c-muted">1.0×</span></div>
            <div class="cmp-row"><span class="cr-lbl c-lime">FlashAttn</span><div class="cr-track"><div class="cr-bar bar-lime" id="s4-spd-fa" style="width: 100%;"></div></div><span class="cr-val c-lime">4.0×</span></div>
          </div>
          <div class="cmp-card">
            <div class="cmp-hdr"><span class="ch-title">中间矩阵显存占用</span><span class="ch-hint c-cyan">越低越好 ↓</span></div>
            <div class="cmp-row"><span class="cr-lbl">标准 O(n²)</span><div class="cr-track"><div class="cr-bar bar-red" id="s4-mem-base" style="width: 100%;"></div></div><span class="cr-val c-red">100%</span></div>
            <div class="cmp-row"><span class="cr-lbl c-cyan">Flash O(n)</span><div class="cr-track"><div class="cr-bar bar-cyan" id="s4-mem-fa" style="width: 10%;"></div></div><span class="cr-val c-cyan">10%</span></div>
          </div>
          <div class="eq-seal" id="s4-eq">
            <div class="eq-math">Softmax(QKᵀ / √d) · V <span class="eq-sym">≡</span> FlashAttention(Q, K, V)</div>
            <div class="eq-badge">✓ 严格数学等价 · 输出零偏差</div>
          </div>
        </div>""",

        "s05": """        <div class="stage-panel s5-panel">
          <div class="panel-hdr">
            <span class="ph-dot cyan"></span>
            <span>底层逻辑总结</span>
            <span class="ph-tag">TAKEAWAY</span>
          </div>
          <div class="term-card" id="s5-term">
            <div class="term-dots"><i class="r"></i><i class="y"></i><i class="g"></i><span>core_insight.md</span></div>
            <div class="term-body">
              <div class="tb-dim" id="s5-l1">$ 传统思路：盲目堆算力 · 扩显存</div>
              <div class="tb-hi" id="s5-l2">&gt; FlashAttention：分块驻留片上 SRAM</div>
              <div class="tb-ok" id="s5-l3">✓ 减少数据搬运，才是性能倍增器</div>
            </div>
          </div>
          <div class="s5-vs-flow" id="s5-vs">
            <div class="vs-box vs-old"><div class="vs-tag">旧思维</div><div class="vs-big">堆 FLOPs</div><div class="vs-sub">依然卡在显存墙</div></div>
            <div class="vs-arrow">→</div>
            <div class="vs-box vs-new"><div class="vs-tag">IO-Aware</div><div class="vs-big">少搬运</div><div class="vs-sub">真实算力释放 4×</div></div>
          </div>
          <div class="s5-cta" id="s5-cta"><span class="cta-dot"></span><span>点赞 · 收藏 · 关注下期拆解更多硬核 AI</span></div>
        </div>""",
    }

    overlays_html = "\n".join(
        f"""      <div id="ov-{sc["id"]}" class="scene-ov" data-scene="{sc["id"]}">
        <div class="top-kicker"><span class="k-pill">{html.escape(sc["kicker"])}</span></div>
        <div class="hero-title">
          <div class="ht-l1">{html.escape(sc["title_l1"])}</div>
          <div class="ht-l2">{html.escape(sc["title_l2"])}<span class="ht-acc acc-{sc["id"]}">{html.escape(sc["title_accent"])}</span></div>
        </div>
        <div class="stage-2d">
{scene_stage_map[sc["id"]]}
        </div>
        <div class="stage-chip-wrap"><span class="stage-chip">{html.escape(sc["chip"])}</span></div>
      </div>"""
        for sc in SCENES
    )

    bpm_txt = f"{timeline['bpm']:.1f} BPM · BEAT-LOCKED"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=1080, height=1920, initial-scale=1.0" />
  <title>FlashAttention 2D · 升级配音 + 节拍卡点版</title>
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
      background: #050911; font-family: 'NotoSansSC', sans-serif; color: #F8FAFC;
    }}
    #root {{
      position: relative; width: 1080px; height: 1920px; overflow: hidden;
      background: radial-gradient(ellipse at 50% 34%, #0E1F38 0%, #070C17 58%, #03060C 100%);
    }}
    .bg-grid {{
      position: absolute; inset: 0; z-index: 1; pointer-events: none; opacity: 0.42;
      background-image:
        linear-gradient(rgba(56,189,248,0.08) 1px, transparent 1px),
        linear-gradient(90deg, rgba(56,189,248,0.08) 1px, transparent 1px);
      background-size: 54px 54px;
    }}
    .bg-glow {{
      position: absolute; left: 50%; top: 44%; width: 920px; height: 920px;
      margin-left: -460px; margin-top: -460px; border-radius: 50%;
      z-index: 2; pointer-events: none;
      background: radial-gradient(circle, rgba(56,189,248,0.16) 0%, transparent 66%);
    }}
    .vignette {{
      position: absolute; inset: 0; z-index: 6; pointer-events: none;
      background: radial-gradient(ellipse at 50% 48%, transparent 56%, rgba(2,4,8,0.52) 100%);
    }}
    .progress-track {{
      position: absolute; left: 0; right: 0; top: 0; height: 7px; z-index: 50;
      background: rgba(255,255,255,0.08);
    }}
    #progress-bar {{
      width: 100%; height: 100%; transform-origin: left center; transform: scaleX(0);
      background: linear-gradient(90deg, #38BDF8, #A3E635, #FBBF24);
      box-shadow: 0 0 14px rgba(56,189,248,0.55);
    }}
    .hud-tag {{
      position: absolute; right: 48px; top: 42px; z-index: 30;
      display: flex; align-items: center; gap: 10px;
      padding: 6px 14px; border-radius: 999px;
      background: rgba(6,11,20,0.72); border: 1px solid rgba(56,189,248,0.34);
      font-size: 19px; font-weight: 800; letter-spacing: 0.10em; color: rgba(226,232,240,0.88);
    }}
    #beat-dot {{
      width: 10px; height: 10px; border-radius: 50%; background: #A3E635;
      box-shadow: 0 0 10px #A3E635;
    }}
    .scene-ov {{ position: absolute; inset: 0; z-index: 20; pointer-events: none; opacity: 0; }}
    .top-kicker {{ position: absolute; left: 0; right: 0; top: 120px; display: flex; justify-content: center; }}
    .k-pill {{
      padding: 10px 28px; border-radius: 999px; font-size: 26px; font-weight: 800;
      letter-spacing: 0.08em; color: #38BDF8;
      background: rgba(12,26,44,0.88); border: 1.5px solid rgba(56,189,248,0.52);
    }}
    #ov-s02 .k-pill {{ color: #FB7185; border-color: rgba(251,113,133,0.55); background: rgba(42,14,22,0.88); }}
    #ov-s03 .k-pill {{ color: #A3E635; border-color: rgba(163,230,53,0.55); background: rgba(14,32,22,0.88); }}
    #ov-s04 .k-pill {{ color: #FBBF24; border-color: rgba(251,191,36,0.55); background: rgba(34,26,10,0.88); }}
    .hero-title {{
      position: absolute; left: 56px; right: 56px; top: 200px; text-align: center;
      text-shadow: 0 8px 28px rgba(0,0,0,0.62);
    }}
    .ht-l1 {{ font-size: 60px; font-weight: 900; line-height: 1.15; color: #F8FAFC; }}
    .ht-l2 {{ font-size: 68px; font-weight: 900; line-height: 1.18; color: #F8FAFC; margin-top: 6px; }}
    .acc-s01 {{ color: #38BDF8; text-shadow: 0 0 28px rgba(56,189,248,0.48); }}
    .acc-s02 {{ color: #FB7185; text-shadow: 0 0 28px rgba(251,113,133,0.48); }}
    .acc-s03 {{ color: #A3E635; text-shadow: 0 0 28px rgba(163,230,53,0.46); }}
    .acc-s04 {{ color: #FBBF24; text-shadow: 0 0 28px rgba(251,191,36,0.46); }}
    .acc-s05 {{ color: #38BDF8; text-shadow: 0 0 28px rgba(56,189,248,0.46); }}

    .stage-2d {{
      position: absolute; left: 64px; right: 64px; top: 404px; height: 770px;
      display: flex; align-items: stretch; justify-content: center;
    }}
    .stage-panel {{
      width: 100%; height: 100%; padding: 30px 32px; border-radius: 30px;
      display: flex; flex-direction: column; justify-content: space-between;
      background: linear-gradient(165deg, rgba(11,20,36,0.92) 0%, rgba(7,13,24,0.95) 100%);
      border: 1.5px solid rgba(56,189,248,0.34);
      box-shadow: 0 28px 68px rgba(0,0,0,0.58), inset 0 1px 0 rgba(255,255,255,0.08);
    }}
    .s2-panel {{ border-color: rgba(251,113,133,0.40); }}
    .s3-panel {{ padding: 24px 28px; gap: 12px; border-color: rgba(163,230,53,0.40); }}
    .s3-panel .panel-hdr {{ padding-bottom: 12px; }}
    .s4-panel {{ border-color: rgba(251,191,36,0.40); }}

    .panel-hdr {{
      display: flex; align-items: center; gap: 12px; padding-bottom: 18px;
      border-bottom: 1px solid rgba(255,255,255,0.10);
      font-size: 27px; font-weight: 800; color: #E2E8F0;
    }}
    .ph-dot {{ width: 14px; height: 14px; border-radius: 50%; flex-shrink: 0; }}
    .ph-dot.cyan {{ background: #38BDF8; box-shadow: 0 0 12px #38BDF8; }}
    .ph-dot.red {{ background: #FB7185; box-shadow: 0 0 12px #FB7185; }}
    .ph-dot.lime {{ background: #A3E635; box-shadow: 0 0 12px #A3E635; }}
    .ph-dot.gold {{ background: #FBBF24; box-shadow: 0 0 12px #FBBF24; }}
    .ph-tag {{
      margin-left: auto; padding: 5px 14px; border-radius: 8px;
      font-size: 20px; font-weight: 800; letter-spacing: 0.1em;
      color: #38BDF8; background: rgba(56,189,248,0.14); border: 1px solid rgba(56,189,248,0.36);
    }}
    .ph-tag.red {{ color: #FB7185; background: rgba(251,113,133,0.14); border-color: rgba(251,113,133,0.36); }}
    .ph-tag.lime {{ color: #A3E635; background: rgba(163,230,53,0.14); border-color: rgba(163,230,53,0.36); }}
    .ph-tag.gold {{ color: #FBBF24; background: rgba(251,191,36,0.14); border-color: rgba(251,191,36,0.36); }}

    .c-cyan {{ color: #38BDF8; }} .c-lime {{ color: #A3E635; }} .c-gold {{ color: #FBBF24; }} .c-red {{ color: #FB7185; }} .c-muted {{ color: #94A3B8; }}

    .meter-block {{ display: flex; flex-direction: column; gap: 10px; }}
    .meter-row {{ display: flex; align-items: flex-end; justify-content: space-between; }}
    .meter-label {{ display: flex; flex-direction: column; gap: 3px; }}
    .ml-title {{ font-size: 31px; font-weight: 900; color: #F8FAFC; }}
    .ml-sub {{ font-size: 22px; font-weight: 600; color: #94A3B8; }}
    .ml-val {{ font-size: 34px; font-weight: 900; }}
    .meter-track {{
      position: relative; height: 50px; border-radius: 14px; overflow: hidden;
      background: rgba(255,255,255,0.06); border: 1.5px solid rgba(255,255,255,0.12);
    }}
    .meter-fill {{ position: absolute; left: 0; top: 0; bottom: 0; width: 100%; transform-origin: left center; transform: scaleX(0); }}
    .mf-low {{ width: 28%; border-radius: 12px 4px 4px 12px; background: linear-gradient(90deg, #0284C7, #38BDF8); box-shadow: 0 0 20px rgba(56,189,248,0.45); }}
    .mf-full {{ width: 100%; background: linear-gradient(90deg, #E11D48, #FB7185, #F97316); box-shadow: 0 0 24px rgba(251,113,133,0.45); }}
    .meter-mark {{ position: absolute; top: 0; bottom: 0; width: 3px; background: #FBBF24; }}
    .meter-idle-zone {{ position: absolute; left: 30%; right: 16px; top: 0; bottom: 0; display: flex; align-items: center; justify-content: center; font-size: 22px; font-weight: 800; letter-spacing: 0.08em; color: rgba(251,191,36,0.88); }}
    .meter-stripe {{ position: absolute; inset: 0; pointer-events: none; background: repeating-linear-gradient(-45deg, transparent, transparent 16px, rgba(0,0,0,0.18) 16px, rgba(0,0,0,0.18) 28px); }}
    .s1-bypass-wrap {{ height: 138px; display: flex; align-items: center; justify-content: center; }}
    .s1-arc-svg {{ width: 100%; height: 130px; overflow: visible; }}
    .s1-result-card {{
      display: flex; align-items: center; justify-content: space-between; padding: 24px 32px; border-radius: 22px;
      background: linear-gradient(135deg, rgba(16,38,26,0.92), rgba(10,24,42,0.92));
      border: 1.5px solid rgba(163,230,53,0.52); box-shadow: 0 18px 40px rgba(0,0,0,0.42);
    }}
    .sr-kicker {{ font-size: 24px; font-weight: 800; color: #A3E635; letter-spacing: 0.06em; }}
    .sr-desc {{ font-size: 29px; font-weight: 800; color: #F8FAFC; margin-top: 6px; }}
    .sr-right {{ text-align: right; }}
    .sr-big {{ display: block; font-size: 92px; font-weight: 900; line-height: 0.95; color: #FBBF24; }}
    .sr-unit {{ font-size: 23px; font-weight: 800; color: #CBD5E1; letter-spacing: 0.1em; }}
    .s1-mini-flow {{ display: flex; align-items: center; justify-content: center; gap: 16px; padding-top: 4px; }}
    .mf-chip {{ padding: 12px 24px; border-radius: 14px; font-size: 26px; font-weight: 800; background: rgba(255,255,255,0.06); border: 1.5px solid rgba(255,255,255,0.18); }}
    .mf-chip.c-b {{ color: #38BDF8; border-color: rgba(56,189,248,0.48); background: rgba(12,32,54,0.82); }}
    .mf-chip.c-g {{ color: #A3E635; border-color: rgba(163,230,53,0.48); background: rgba(14,34,22,0.82); }}
    .mf-chip.c-y {{ color: #FBBF24; border-color: rgba(251,191,36,0.48); background: rgba(38,28,10,0.82); }}
    .mf-arr {{ font-size: 32px; font-weight: 900; color: #64748B; }}

    .s2-compute-box {{ padding: 22px 26px; border-radius: 20px; background: rgba(14,28,48,0.92); border: 1.5px solid rgba(56,189,248,0.45); }}
    .box-title-row {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; }}
    .bt-main {{ font-size: 30px; font-weight: 900; color: #F8FAFC; }}
    .bt-badge {{ padding: 6px 16px; border-radius: 999px; font-size: 22px; font-weight: 800; }}
    .bt-badge.wait {{ color: #FBBF24; background: rgba(251,191,36,0.16); border: 1px solid rgba(251,191,36,0.48); }}
    .bt-badge.red {{ color: #FDA4AF; background: rgba(251,113,133,0.18); border: 1px solid rgba(251,113,133,0.55); }}
    .box-spec {{ font-size: 23px; font-weight: 600; color: #94A3B8; margin-top: 8px; }}
    .s2-pipe-zone {{ display: grid; grid-template-columns: 1fr 220px 1fr; gap: 16px; align-items: stretch; height: 192px; padding: 2px 0; }}
    .pipe-rail {{ position: relative; border-radius: 16px; padding: 8px 8px 10px; display: flex; flex-direction: column; align-items: center; gap: 6px; background: rgba(38,14,22,0.58); border: 1.5px dashed rgba(251,113,133,0.52); overflow: hidden; }}
    .pipe-dir {{ font-size: 20px; font-weight: 800; color: #FDA4AF; z-index: 4; flex-shrink: 0; }}
    .pipe-lanes {{ position: relative; width: 100%; flex: 1; display: grid; grid-template-columns: 1fr 1fr; gap: 6px; overflow: hidden; }}
    .pipe-lane {{ position: relative; display: flex; align-items: center; justify-content: center; border-radius: 10px; background: rgba(0,0,0,0.22); overflow: hidden; }}
    .pkt {{ padding: 6px 8px; border-radius: 9px; font-size: 18px; font-weight: 900; color: #FFF; box-shadow: 0 6px 18px rgba(0,0,0,0.4); z-index: 3; white-space: nowrap; }}
    .p-red {{ background: #E11D48; border: 1px solid #FDA4AF; }}
    .p-org {{ background: #EA580C; border: 1px solid #FDBA74; }}
    .pipe-center-wall {{ border-radius: 18px; display: flex; flex-direction: column; align-items: center; justify-content: center; background: linear-gradient(180deg, rgba(127,29,29,0.92), rgba(69,10,10,0.95)); border: 2px solid #FB7185; box-shadow: 0 0 28px rgba(251,113,133,0.32); text-align: center; gap: 4px; }}
    .wall-icon {{ font-size: 38px; line-height: 1; }} .wall-t1 {{ font-size: 28px; font-weight: 900; color: #FFE4E6; }} .wall-t2 {{ font-size: 23px; font-weight: 800; color: #FB7185; }}
    .s2-hbm-box {{ padding: 20px 26px; border-radius: 20px; background: rgba(34,12,18,0.88); border: 1.5px solid rgba(251,113,133,0.48); }}
    .mx-wrap {{ display: flex; align-items: center; gap: 28px; margin-top: 14px; }}
    .mx-grid {{ display: grid; grid-template-columns: repeat(4, 58px); gap: 6px; }}
    .mx-cell {{ height: 36px; border-radius: 7px; display: flex; align-items: center; justify-content: center; font-size: 16px; font-weight: 800; color: rgba(255,228,230,0.75); background: rgba(127,29,29,0.55); border: 1px solid rgba(251,113,133,0.38); }}
    .mx-cell.hot {{ background: rgba(225,29,72,0.75); color: #FFF; border-color: #FDA4AF; }}
    .mx-meta {{ display: flex; flex-direction: column; gap: 6px; }} .mm-big {{ font-size: 56px; font-weight: 900; color: #FB7185; line-height: 1; }} .mm-lbl {{ font-size: 29px; font-weight: 800; color: #FFE4E6; }} .mm-sub {{ font-size: 23px; font-weight: 700; color: #FDA4AF; }}
    .s2-warn-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
    .warn-card {{ padding: 18px 20px; border-radius: 18px; text-align: center; background: rgba(42,14,22,0.86); border: 1.5px solid rgba(251,113,133,0.52); }}
    .wc-num {{ font-size: 46px; font-weight: 900; color: #FB7185; line-height: 1.08; }} .wc-lbl {{ font-size: 24px; font-weight: 700; color: #FFE4E6; margin-top: 4px; }}

    .s3-arch {{ display: grid; grid-template-columns: 186px 76px 1fr; gap: 8px; align-items: stretch; height: 416px; }}
    .s3-hbm {{ height: 100%; padding: 14px 12px; border-radius: 20px; display: flex; flex-direction: column; align-items: center; justify-content: space-between; background: rgba(16,24,38,0.88); border: 1.5px dashed rgba(148,163,184,0.42); text-align: center; }}
    .s3-col-lbl {{ font-size: 24px; font-weight: 900; }}
    .tile-stack {{ display: flex; flex-direction: column; gap: 12px; width: 100%; align-items: center; }}
    .qkv-tile {{ width: 128px; padding: 12px 10px; border-radius: 14px; font-size: 30px; font-weight: 900; display: flex; align-items: baseline; justify-content: center; gap: 8px; box-shadow: 0 10px 24px rgba(0,0,0,0.35); }}
    .qkv-tile small {{ font-size: 18px; font-weight: 700; opacity: 0.85; }}
    .t-q {{ background: rgba(14,116,144,0.35); border: 2px solid #38BDF8; color: #BAE6FD; }}
    .t-k {{ background: rgba(77,124,15,0.35); border: 2px solid #A3E635; color: #ECFCCB; }}
    .t-v {{ background: rgba(161,98,7,0.35); border: 2px solid #FBBF24; color: #FEF3C7; }}
    .s3-col-note {{ font-size: 20px; font-weight: 700; color: #94A3B8; line-height: 1.3; }}
    .s3-arrow-col {{ display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; }}
    .arr-cap {{ font-size: 18px; font-weight: 800; white-space: nowrap; }}
    .s3-sram {{ height: 100%; padding: 14px 18px; border-radius: 22px; overflow: hidden; display: flex; flex-direction: column; justify-content: space-between; gap: 4px; background: linear-gradient(160deg, rgba(6,54,40,0.72), rgba(10,28,36,0.92)); border: 2px solid rgba(163,230,53,0.62); box-shadow: 0 0 34px rgba(163,230,53,0.16); }}
    .sram-hdr {{ display: flex; align-items: center; justify-content: space-between; }}
    .sram-title {{ font-size: 25px; font-weight: 900; color: #ECFCCB; }}
    .sram-badge {{ padding: 4px 12px; border-radius: 999px; font-size: 18px; font-weight: 800; color: #A3E635; background: rgba(163,230,53,0.16); border: 1px solid rgba(163,230,53,0.45); }}
    .fusion-node {{ display: flex; align-items: center; gap: 12px; padding: 9px 14px; border-radius: 14px; background: rgba(5,16,24,0.82); border: 1.5px solid rgba(56,189,248,0.38); }}
    .fusion-node.fn-hi {{ border-color: rgba(163,230,53,0.58); background: rgba(10,32,24,0.90); }}
    .fusion-node.fn-out {{ border-color: rgba(251,191,36,0.55); background: rgba(34,26,10,0.86); }}
    .fn-num {{ padding: 3px 10px; border-radius: 9px; font-size: 22px; font-weight: 900; background: rgba(163,230,53,0.18); color: #A3E635; flex-shrink: 0; }}
    .fn-main {{ font-size: 23px; font-weight: 900; color: #F8FAFC; line-height: 1.15; }} .fn-sub {{ font-size: 18px; font-weight: 600; color: #CBD5E1; margin-top: 2px; }}
    .fusion-link {{ text-align: center; font-size: 19px; font-weight: 900; color: #A3E635; line-height: 1; }}
    .s3-block-bar {{ display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 20px; border-radius: 13px; background: rgba(48,14,22,0.84); border: 1.5px solid rgba(251,113,133,0.58); }}
    .zb-x {{ font-size: 24px; font-weight: 900; color: #FB7185; }} .zb-txt {{ font-size: 22px; font-weight: 800; color: #FFE4E6; }}
    .zb-tag {{ padding: 3px 10px; border-radius: 8px; font-size: 17px; font-weight: 900; color: #FDA4AF; background: rgba(225,29,72,0.28); }}
    .step-row {{ display: grid; gap: 8px; }}
    .step-card {{ display: flex; align-items: center; gap: 14px; padding: 9px 20px; border-radius: 13px; background: rgba(10,22,34,0.86); border: 1.5px solid rgba(56,189,248,0.38); font-size: 24px; font-weight: 800; color: #F8FAFC; }}
    .sn {{ padding: 3px 12px; border-radius: 9px; background: rgba(163,230,53,0.18); color: #A3E635; font-size: 23px; font-weight: 900; }}

    .kpi-row {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }}
    .kpi-card {{ padding: 20px 12px; border-radius: 20px; text-align: center; background: rgba(14,24,40,0.90); border: 1.5px solid rgba(255,255,255,0.16); box-shadow: 0 14px 30px rgba(0,0,0,0.40); }}
    .kv {{ font-size: 62px; font-weight: 900; line-height: 1.02; }} .kl {{ font-size: 26px; font-weight: 700; color: #CBD5E1; margin-top: 6px; }}
    .cmp-card {{ padding: 22px 26px; border-radius: 20px; display: flex; flex-direction: column; gap: 16px; background: rgba(12,22,38,0.82); border: 1px solid rgba(255,255,255,0.12); }}
    .cmp-hdr {{ display: flex; align-items: center; justify-content: space-between; }} .ch-title {{ font-size: 29px; font-weight: 900; color: #F8FAFC; }} .ch-hint {{ font-size: 22px; font-weight: 800; }}
    .cmp-row {{ display: grid; grid-template-columns: 152px 1fr 94px; gap: 16px; align-items: center; }} .cr-lbl {{ font-size: 25px; font-weight: 800; color: #CBD5E1; }}
    .cr-track {{ height: 38px; border-radius: 10px; overflow: hidden; background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10); }}
    .cr-bar {{ height: 100%; border-radius: 9px; transform-origin: left center; transform: scaleX(0); }}
    .bar-slate {{ background: linear-gradient(90deg, #475569, #64748B); }} .bar-lime {{ background: linear-gradient(90deg, #65A30D, #A3E635); box-shadow: 0 0 18px rgba(163,230,53,0.45); }}
    .bar-red {{ background: linear-gradient(90deg, #BE123C, #FB7185); }} .bar-cyan {{ background: linear-gradient(90deg, #0284C7, #38BDF8); box-shadow: 0 0 18px rgba(56,189,248,0.48); }}
    .cr-val {{ font-size: 30px; font-weight: 900; text-align: right; }}
    .eq-seal {{ padding: 20px 26px; border-radius: 20px; text-align: center; background: linear-gradient(135deg, rgba(16,32,54,0.92), rgba(34,26,10,0.88)); border: 1.5px solid rgba(251,191,36,0.52); }}
    .eq-math {{ font-size: 31px; font-weight: 900; color: #F8FAFC; letter-spacing: 0.02em; }} .eq-sym {{ color: #FBBF24; padding: 0 10px; font-size: 38px; }}
    .eq-badge {{ font-size: 24px; font-weight: 800; color: #A3E635; margin-top: 8px; }}

    .term-card {{ border-radius: 22px; overflow: hidden; background: rgba(6,11,20,0.95); border: 1.5px solid rgba(56,189,248,0.48); box-shadow: 0 22px 54px rgba(0,0,0,0.55); }}
    .term-dots {{ display: flex; align-items: center; gap: 10px; padding: 16px 24px; background: rgba(255,255,255,0.05); border-bottom: 1px solid rgba(255,255,255,0.08); font-size: 23px; color: #94A3B8; font-weight: 700; }}
    .term-dots i {{ width: 14px; height: 14px; border-radius: 50%; display: inline-block; }} .term-dots .r {{ background: #FB7185; }} .term-dots .y {{ background: #FBBF24; }} .term-dots .g {{ background: #34D399; }} .term-dots span {{ margin-left: 10px; }}
    .term-body {{ padding: 30px 34px; display: grid; gap: 22px; font-size: 34px; font-weight: 800; }}
    .tb-dim {{ color: #94A3B8; text-decoration: line-through; }} .tb-hi {{ color: #38BDF8; }} .tb-ok {{ color: #A3E635; }}
    .s5-vs-flow {{ display: grid; grid-template-columns: 1fr 64px 1fr; gap: 12px; align-items: center; }}
    .vs-box {{ padding: 28px 22px; border-radius: 22px; text-align: center; }}
    .vs-old {{ background: rgba(42,16,24,0.72); border: 1.5px solid rgba(251,113,133,0.42); }}
    .vs-new {{ background: rgba(14,38,24,0.86); border: 2px solid rgba(163,230,53,0.62); box-shadow: 0 0 28px rgba(163,230,53,0.18); }}
    .vs-tag {{ font-size: 22px; font-weight: 800; color: #94A3B8; letter-spacing: 0.08em; }} .vs-new .vs-tag {{ color: #A3E635; }}
    .vs-big {{ font-size: 48px; font-weight: 900; color: #F8FAFC; margin: 10px 0 6px; }} .vs-old .vs-big {{ color: #FDA4AF; text-decoration: line-through; opacity: 0.85; }} .vs-new .vs-big {{ color: #A3E635; }}
    .vs-sub {{ font-size: 24px; font-weight: 700; color: #CBD5E1; }} .vs-arrow {{ text-align: center; font-size: 46px; font-weight: 900; color: #FBBF24; }}
    .s5-cta {{ display: flex; align-items: center; justify-content: center; gap: 14px; padding: 20px 26px; border-radius: 18px; background: rgba(12,30,52,0.88); border: 1.5px solid rgba(56,189,248,0.45); font-size: 29px; font-weight: 900; color: #E0F2FE; }}
    .cta-dot {{ width: 14px; height: 14px; border-radius: 50%; background: #A3E635; box-shadow: 0 0 12px #A3E635; }}

    .stage-chip-wrap {{ position: absolute; left: 0; right: 0; top: 1206px; display: flex; justify-content: center; }}
    .stage-chip {{ display: inline-block; padding: 10px 28px; border-radius: 999px; background: rgba(6,11,20,0.84); border: 1px solid rgba(255,255,255,0.16); font-size: 26px; font-weight: 800; color: #E2E8F0; letter-spacing: 0.04em; white-space: nowrap; }}

    #cap-wrap {{ position: absolute; left: 56px; right: 56px; top: 1324px; height: 168px; z-index: 40; display: flex; align-items: center; justify-content: center; }}
    .cap-item {{ position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; opacity: 0; pointer-events: none; }}
    .cap-pill {{ display: inline-block; padding: 20px 38px; border-radius: 22px; text-align: center; font-size: 50px; font-weight: 900; line-height: 1.25; color: #F8FAFC; background: rgba(6,11,20,0.92); border: 1.5px solid rgba(255,255,255,0.16); box-shadow: 0 18px 46px rgba(0,0,0,0.58); max-width: 960px; }}
    .hl-cyan {{ color: #38BDF8; }} .hl-lime {{ color: #A3E635; }} .hl-orange {{ color: #FB7185; }}

    .hud-corner {{ position: absolute; width: 34px; height: 34px; z-index: 25; opacity: 0.35; pointer-events: none; }}
    .hc-tl {{ left: 34px; top: 44px; border-left: 2px solid #38BDF8; border-top: 2px solid #38BDF8; }}
    .hc-tr {{ right: 34px; top: 96px; border-right: 2px solid #A3E635; border-top: 2px solid #A3E635; }}
    .hc-bl {{ left: 34px; bottom: 52px; border-left: 2px solid #A3E635; border-bottom: 2px solid #A3E635; }}
    .hc-br {{ right: 34px; bottom: 52px; border-right: 2px solid #38BDF8; border-bottom: 2px solid #38BDF8; }}
  </style>
</head>
<body>
  <div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1920">
    <div class="bg-grid" data-layout-allow-overflow></div>
    <div class="bg-glow" id="bg-glow" data-layout-allow-overflow></div>
    <div class="vignette" data-layout-allow-overflow></div>
    <div class="hud-corner hc-tl" data-layout-allow-overflow></div>
    <div class="hud-corner hc-tr" data-layout-allow-overflow></div>
    <div class="hud-corner hc-bl" data-layout-allow-overflow></div>
    <div class="hud-corner hc-br" data-layout-allow-overflow></div>
    <div class="hud-tag"><span id="beat-dot"></span><span>{bpm_txt}</span></div>
    <div class="progress-track" data-layout-allow-overflow><div id="progress-bar"></div></div>

{overlays_html}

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

    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});

    tl.fromTo('#progress-bar', {{ scaleX: 0 }}, {{ scaleX: 1, duration: TOTAL, ease: 'none' }}, 0);

    // Subtle element-only kick breathing dot (R4 safe: never shakes full screen!)
    for (const kp of TL_DATA.kick_pulses) {{
      const s = kp.kick >= 1.0 ? 1.7 : 1.38;
      tl.fromTo('#beat-dot', {{ scale: s, opacity: 1 }}, {{ scale: 1.0, opacity: 0.55, duration: 0.24, ease: 'power2.out' }}, kp.t);
    }}

    // Ambient glow mood per act (hard cut on real beat!)
    const glowColors = {{
      s01: 'radial-gradient(circle, rgba(56,189,248,0.18) 0%, transparent 66%)',
      s02: 'radial-gradient(circle, rgba(251,113,133,0.19) 0%, transparent 66%)',
      s03: 'radial-gradient(circle, rgba(163,230,53,0.17) 0%, transparent 66%)',
      s04: 'radial-gradient(circle, rgba(251,191,36,0.16) 0%, transparent 66%)',
      s05: 'radial-gradient(circle, rgba(56,189,248,0.16) 0%, transparent 66%)',
    }};
    for (const sid of ['s01', 's02', 's03', 's04', 's05']) {{
      tl.set('#bg-glow', {{ background: glowColors[sid] }}, SCENES[sid].start);
    }}

    // Beat-locked clean hard cuts across all 5 acts
    for (const sid of ['s01', 's02', 's03', 's04', 's05']) {{
      const s = SCENES[sid];
      const el = '#ov-' + sid;
      tl.set(el, {{ opacity: 0 }}, 0);
      tl.fromTo(el, {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.24, ease: 'expo.out' }}, s.start);
      if (sid !== 's05') {{
        tl.to(el, {{ opacity: 0, y: -10, duration: 0.10, ease: 'power2.in' }}, Math.max(s.start + 0.3, s.end - 0.10));
      }}
    }}

    // 3 signature beat-locked slams ONLY (video-shotcraft R4 <=3!)
    tl.fromTo('#s1-result', {{ scale: 1.07 }}, {{ scale: 1.0, duration: 0.26, ease: 'expo.out' }}, TL_DATA.s1_res_beat);
    tl.fromTo('#ov-s02 .stage-2d', {{ scale: 1.032 }}, {{ scale: 1.0, duration: 0.22, ease: 'expo.out' }}, SCENES.s02.start);
    tl.fromTo('#ov-s04 .stage-2d', {{ scale: 1.032 }}, {{ scale: 1.0, duration: 0.22, ease: 'expo.out' }}, SCENES.s04.start);

    // === S01: GPU Utilization vs HBM Wall (beat-locked!) ===
    {{
      const s = SCENES.s01;
      tl.fromTo('#s1-bar-gpu', {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.72, ease: 'power3.out' }}, s.start + 0.15);
      tl.fromTo('#s1-bar-hbm', {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.85, ease: 'power3.out' }}, s.start + 0.30);
      tl.fromTo('#s1-result', {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.30, ease: 'back.out(1.4)' }}, TL_DATA.s1_res_beat);
      tl.fromTo('#s1-bypass-path', {{ strokeDashoffset: 860 }}, {{ strokeDashoffset: 0, duration: 1.15, ease: 'power2.inOut' }}, TL_DATA.s1_arc_beat);
      tl.to('#s1-bypass-arrow', {{ opacity: 1, duration: 0.15 }}, TL_DATA.s1_arc_beat + 1.05);
      tl.to(['#s1-arc-badge', '#s1-arc-txt'], {{ opacity: 1, duration: 0.24 }}, TL_DATA.s1_arc_beat + 0.45);
      tl.fromTo('#s1-ribbon', {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: 'expo.out' }}, TL_DATA.s1_arc_beat + 1.15);
    }}

    // === S02: HBM Round-Trip & O(n^2) Grid ===
    {{
      const s = SCENES.s02;
      tl.fromTo('#s2-wall', {{ x: -7 }}, {{ x: 7, duration: 0.05, repeat: 5, yoyo: true, ease: 'none' }}, s.start + 0.04);
      tl.set('#s2-wall', {{ x: 0 }}, s.start + 0.36);
      // Finite ping-pong trips locked to beat interval!
      const stepT = TL_DATA.beat_interval * 4;
      for (let t0 = s.start + 0.4; t0 < s.end - 1.2; t0 += stepT) {{
        tl.fromTo('#s2-pkt-w1', {{ y: -15, opacity: 0.45 }}, {{ y: 15, opacity: 1, duration: TL_DATA.beat_interval * 1.4, ease: 'power1.inOut' }}, t0);
        tl.fromTo('#s2-pkt-w2', {{ y: -15, opacity: 0.45 }}, {{ y: 15, opacity: 1, duration: TL_DATA.beat_interval * 1.4, ease: 'power1.inOut' }}, t0 + TL_DATA.beat_interval * 0.5);
        tl.fromTo('#s2-pkt-r1', {{ y: 15, opacity: 0.45 }}, {{ y: -15, opacity: 1, duration: TL_DATA.beat_interval * 1.4, ease: 'power1.inOut' }}, t0 + TL_DATA.beat_interval * 1.5);
        tl.fromTo('#s2-pkt-r2', {{ y: 15, opacity: 0.45 }}, {{ y: -15, opacity: 1, duration: TL_DATA.beat_interval * 1.4, ease: 'power1.inOut' }}, t0 + TL_DATA.beat_interval * 2.0);
      }}
      tl.fromTo('#s2-grid .mx-cell', {{ scale: 0.65, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.25, stagger: 0.035, ease: 'back.out(1.4)' }}, s.start + 0.85);
      tl.fromTo('#s2-wait-badge', {{ scale: 1 }}, {{ scale: 1.09, duration: TL_DATA.beat_interval * 0.5, repeat: 9, yoyo: true, ease: 'sine.inOut' }}, s.start + 1.0);
    }}

    // === S03: SRAM Tiled Fusion (steps locked to real beats!) ===
    {{
      const s = SCENES.s03;
      const [b1, b2, b3] = TL_DATA.s3_step_beats;
      tl.fromTo(['#s3-tq', '#s3-tk', '#s3-tv'], {{ x: -22, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.30, stagger: 0.12, ease: 'expo.out' }}, s.start + 0.18);
      tl.fromTo('#s3-in-line', {{ strokeDashoffset: 60 }}, {{ strokeDashoffset: 0, duration: 0.36, ease: 'power2.out' }}, s.start + 0.55);
      tl.to('#s3-in-head', {{ opacity: 1, duration: 0.12 }}, s.start + 0.82);

      tl.fromTo('#s3-fn1', {{ opacity: 0, x: -22, scale: 0.95 }}, {{ opacity: 1, x: 0, scale: 1, duration: 0.30, ease: 'back.out(1.4)' }}, b1);
      tl.fromTo('#st-1', {{ opacity: 0, x: -22 }}, {{ opacity: 1, x: 0, duration: 0.28, ease: 'expo.out' }}, b1);
      tl.fromTo('#s3-fn2', {{ opacity: 0, x: -22, scale: 0.95 }}, {{ opacity: 1, x: 0, scale: 1, duration: 0.30, ease: 'back.out(1.4)' }}, b2);
      tl.fromTo('#st-2', {{ opacity: 0, x: -22 }}, {{ opacity: 1, x: 0, duration: 0.28, ease: 'expo.out' }}, b2);
      tl.fromTo('#s3-fn3', {{ opacity: 0, x: -22, scale: 0.95 }}, {{ opacity: 1, x: 0, scale: 1, duration: 0.30, ease: 'back.out(1.4)' }}, b3);
      tl.fromTo('#st-3', {{ opacity: 0, x: -22 }}, {{ opacity: 1, x: 0, duration: 0.28, ease: 'expo.out' }}, b3);
      tl.fromTo('#s3-zero-bar', {{ opacity: 0, scale: 0.92 }}, {{ opacity: 1, scale: 1, duration: 0.32, ease: 'back.out(1.5)' }}, b3 + 0.25);
    }}

    // === S04: Paired Comparison Bars (KPIs locked to real beats!) ===
    {{
      const [k1, k2, k3] = TL_DATA.s4_kpi_beats;
      const eqT = TL_DATA.s4_eq_beat;
      tl.fromTo('#kp-1', {{ opacity: 0, y: 18, scale: 0.90 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.30, ease: 'back.out(1.5)' }}, k1);
      tl.fromTo('#s4-spd-base', {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.40, ease: 'power3.out' }}, k1);
      tl.fromTo('#s4-spd-fa', {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.72, ease: 'expo.out' }}, k1 + 0.14);

      tl.fromTo('#kp-2', {{ opacity: 0, y: 18, scale: 0.90 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.30, ease: 'back.out(1.5)' }}, k2);
      tl.fromTo('#s4-mem-base', {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.45, ease: 'power3.out' }}, k2);
      tl.fromTo('#s4-mem-fa', {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.36, ease: 'expo.out' }}, k2 + 0.18);

      tl.fromTo('#kp-3', {{ opacity: 0, y: 18, scale: 0.90 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.30, ease: 'back.out(1.5)' }}, k3);
      tl.fromTo('#s4-eq', {{ opacity: 0, y: 16, scale: 0.95 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.36, ease: 'back.out(1.4)' }}, eqT);
    }}

    // === S05: Takeaway + Music-Only Outro Swell ===
    {{
      const s = SCENES.s05;
      tl.fromTo('#s5-term', {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: 'expo.out' }}, s.start + 0.10);
      tl.fromTo('#s5-l1', {{ opacity: 0, x: -16 }}, {{ opacity: 1, x: 0, duration: 0.30, ease: 'power2.out' }}, s.start + 0.45);
      tl.fromTo('#s5-l2', {{ opacity: 0, x: -16 }}, {{ opacity: 1, x: 0, duration: 0.30, ease: 'power2.out' }}, s.start + 1.05);
      tl.fromTo('#s5-l3', {{ opacity: 0, x: -16 }}, {{ opacity: 1, x: 0, duration: 0.32, ease: 'power2.out' }}, s.start + 1.75);
      tl.fromTo('#s5-vs', {{ opacity: 0, y: 20, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.38, ease: 'back.out(1.3)' }}, s.start + 2.45);
      tl.fromTo('#s5-cta', {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: 'expo.out' }}, s.start + 3.45);
    }}

    // Crisp lower safe-zone captions
    for (let i = 0; i < TL_DATA.captions.length; i++) {{
      const c = TL_DATA.captions[i];
      const id = '#cap-' + i;
      const end = c.start + c.duration;
      tl.set(id, {{ opacity: 0 }}, 0);
      tl.fromTo(id, {{ opacity: 0, y: 16, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.20, ease: 'back.out(1.4)' }}, c.start);
      tl.to(id, {{ opacity: 0, y: -10, duration: 0.12, ease: 'power2.in' }}, Math.max(c.start + 0.22, end - 0.12));
    }}

    window.__timelines['main'] = tl;
  </script>
</body>
</html>
"""


def build_cover_html() -> str:
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=1080, height=1440, initial-scale=1.0" />
  <style>
    @font-face {
      font-family: 'NotoSansSC';
      src: url('assets/fonts/NotoSansSC-VF.ttf') format('truetype');
      font-weight: 100 900;
      font-display: block;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body {
      width: 1080px; height: 1440px; overflow: hidden;
      background: #050911; font-family: 'NotoSansSC', sans-serif; color: #F8FAFC;
    }
    #root {
      position: relative; width: 1080px; height: 1440px; overflow: hidden;
      background: radial-gradient(circle at 75% 24%, rgba(56,189,248,0.22) 0%, transparent 45%),
                  radial-gradient(circle at 22% 76%, rgba(163,230,53,0.18) 0%, transparent 46%),
                  linear-gradient(160deg, #091322 0%, #050911 65%, #030509 100%);
      padding: 86px 76px;
    }
    .wm { position: absolute; right: -20px; top: 340px; font-size: 380px; font-weight: 900; color: rgba(56,189,248,0.06); letter-spacing: -0.04em; }
    .badge { display: inline-block; padding: 12px 28px; border-radius: 999px; background: rgba(56,189,248,0.16); border: 1.5px solid rgba(56,189,248,0.55); color: #38BDF8; font-size: 28px; font-weight: 800; letter-spacing: 0.08em; }
    .l1 { font-size: 132px; font-weight: 900; line-height: 1.06; margin-top: 52px; color: #FBBF24; }
    .l2 { font-size: 104px; font-weight: 900; line-height: 1.12; margin-top: 12px; color: #F8FAFC; }
    .l3 { font-size: 86px; font-weight: 900; line-height: 1.16; margin-top: 12px; color: #A3E635; }
    .sub { margin-top: 38px; font-size: 40px; font-weight: 700; color: #CBD5E1; line-height: 1.4; border-left: 8px solid #38BDF8; padding-left: 26px; }
    .bento { position: absolute; left: 76px; right: 76px; bottom: 88px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 22px; }
    .bc { padding: 34px 20px; border-radius: 26px; text-align: center; background: rgba(11,20,35,0.88); border: 1.5px solid rgba(255,255,255,0.16); box-shadow: 0 22px 54px rgba(0,0,0,0.55); }
    .bv { font-size: 74px; font-weight: 900; line-height: 1.05; }
    .bl { font-size: 30px; font-weight: 700; color: #CBD5E1; margin-top: 10px; }
  </style>
</head>
<body>
  <div id="root" data-composition-id="cover" data-start="0" data-duration="1" data-width="1080" data-height="1440">
    <div class="wm">4×</div>
    <div class="badge">2026 · 节拍卡点硬核拆解</div>
    <div class="l1">提速 4 倍</div>
    <div class="l2">不改公式</div>
    <div class="l3">绕开显存墙</div>
    <div class="sub">拆解 FlashAttention<br />为什么懂硬件搬运比猛堆算力更管用</div>
    <div class="bento">
      <div class="bc"><div class="bv" style="color:#A3E635;">4×</div><div class="bl">训练提速</div></div>
      <div class="bc"><div class="bv" style="color:#38BDF8;">-90%</div><div class="bl">显存占用</div></div>
      <div class="bc"><div class="bv" style="color:#FBBF24;">0</div><div class="bl">数学误差</div></div>
    </div>
  </div>
  <script>window.__timelines = window.__timelines || {};</script>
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
    """Master BOTH versions (video-shotcraft §2):
      1. BGM version: native-tempo drop-window BGM + automatic sidechain ducking under VO + beat SFX + -14 LUFS
      2. No-BGM version: studio VO + beat SFX + -14 LUFS (for easy custom music swapping)
    """
    dur = float(timeline["total_duration"])
    bgm_ss = float(timeline["bgm_start_sec"])
    fade_out_st = max(0.5, dur - 1.4)

    # 1. With BGM + sidechaincompress auto-ducking!
    fc_bgm = (
        f"[1:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=1.0,asplit=2[vo_mix][vo_sc];"
        f"[2:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume={SFX_VOL:.2f}[sfx];"
        f"[3:a]aresample=48000,atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,"
        f"volume={BGM_BASE_VOL:.2f},afade=t=in:st=0:d=0.35,afade=t=out:st={fade_out_st:.3f}:d=1.40[bgm_raw];"
        f"[bgm_raw][vo_sc]sidechaincompress=threshold=0.045:ratio=4.5:attack=18:release=260:makeup=1.0[bgm_duck];"
        f"[vo_mix][sfx][bgm_duck]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,"
        f"loudnorm=I=-14:TP=-1.0:LRA=8[a]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(raw_mp4),
            "-i", str(vo_wav),
            "-i", str(sfx_wav),
            "-ss", f"{bgm_ss:.4f}", "-i", str(SHARED_BGM),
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

    # 2. Clean No-BGM version (VO + SFX only)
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
    """Measure output AAC audio priming offset & cut-to-beat error (music-beat-sync §5b)."""
    tmp_wav = OUT_DIR / "_verify_audio.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(final_mp4), "-vn", "-ac", "1", "-ar", "22050", "-c:a", "pcm_s16le", str(tmp_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    checker = (
        "import json, numpy as np, librosa, pathlib; "
        f"y, sr = librosa.load(r'{tmp_wav}', sr=22050, mono=True); "
        f"b_ref, _ = librosa.load(r'{SHARED_BGM}', sr=22050, mono=True, offset={timeline['bgm_start_sec']}, duration=10.0); "
        "seg = y[:len(b_ref)]; "
        "n = min(len(seg), len(b_ref)); "
        "c = np.correlate((seg[:n]-seg[:n].mean())/(seg[:n].std()+1e-9), (b_ref[:n]-b_ref[:n].mean())/(b_ref[:n].std()+1e-9), mode='full'); "
        "lag = int(np.argmax(c) - (n - 1)); "
        "lag_ms = lag / sr * 1000.0; "
        "print(f'SYNC_LAG_SAMPLES={lag} ({lag_ms:+.2f} ms = {lag_ms/33.333:+.2f} frames @30fps)')"
    )
    res = subprocess.run(
        ["uv", "run", "--with", "numpy", "--with", "scipy", "--with", "librosa", "--python", "3.11", "python", "-c", checker],
        capture_output=True, text=True,
    )
    print("[VERIFY] " + (res.stdout.strip() or res.stderr.strip()[-200:]))
    tmp_wav.unlink(missing_ok=True)


def main() -> None:
    for d in (OUT_DIR, AUDIO_DIR, BUILD_DIR / "assets" / "fonts", BUILD_DIR / "assets" / "js", COVER_DIR / "assets" / "fonts"):
        d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SHARED_FONT, BUILD_DIR / "assets" / "fonts" / "NotoSansSC-VF.ttf")
    shutil.copy2(SHARED_GSAP, BUILD_DIR / "assets" / "js" / "gsap.min.js")
    shutil.copy2(SHARED_FONT, COVER_DIR / "assets" / "fonts" / "NotoSansSC-VF.ttf")

    beat_json = AUDIO_DIR / "beat_data.json"
    beat_data = ensure_beat_data(beat_json, target_dur=44.0)
    timeline = generate_beat_locked_audio(beat_data)
    sfx_wav = synthesize_beat_sfx(timeline)

    (BUILD_DIR / "index.html").write_text(build_index_html(timeline), encoding="utf-8")
    (COVER_DIR / "index.html").write_text(build_cover_html(), encoding="utf-8")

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
                    print(f"    - [error] {f.get('code')}: {f.get('message','')[:120]}")
    except Exception:
        print("[CHECK] tail:", chk.stdout[-400:])

    if "--check-only" in sys.argv:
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
    print("[RENDER] Rendering raw beat-locked 2D HyperFrames MP4 ...")
    subprocess.run(_hf_cmd("render", "--output", str(raw_mp4)), cwd=str(BUILD_DIR), check=True)

    master_dual_outputs(raw_mp4, AUDIO_DIR / "narration_master.wav", sfx_wav, timeline, out_bgm, out_nobgm)
    raw_mp4.unlink(missing_ok=True)

    # Verification probes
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
