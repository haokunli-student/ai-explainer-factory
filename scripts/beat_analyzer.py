#!/usr/bin/env python3
"""BGM Beat-Grid & Drum Transient Analyzer.

Implements the beat-sync methodology from video-shotcraft/references/music-beat-sync.md:
  1. HPSS percussive stem extraction (prevents vocal/bass masking of drum transients).
  2. Least-squares uniform grid fitting t_i = t0 + i*T (never trusts raw tempo scalar).
  3. 0.5x / 1x / 2x octave ambiguity check scored by kick transient energy coverage.
  4. 3-band drum classification: kick (40-160 Hz), snare (150-500 * 1-3k Hz), hihat (6-14 kHz).
  5. RMS energy profiling to pick the strongest bar-aligned downbeat window for short video.
"""

from __future__ import annotations

import argparse
import json
import pathlib

import librosa
import numpy as np
from scipy.signal import butter, sosfilt


def band_env(sig: np.ndarray, sr: int, lo: float, hi: float) -> tuple[np.ndarray, np.ndarray]:
    hi_clamped = min(hi, sr * 0.49)
    sos = butter(4, [lo, hi_clamped], btype="band", fs=sr, output="sos")
    env = librosa.onset.onset_strength(y=sosfilt(sos, sig), sr=sr)
    return env, librosa.times_like(env, sr=sr)


def analyze_bgm(audio_path: pathlib.Path, target_dur: float = 44.0) -> dict:
    y, sr = librosa.load(str(audio_path), sr=22050, mono=True)
    dur = float(len(y) / sr)

    _, y_perc = librosa.effects.hpss(y)
    raw_tempo, raw_beats = librosa.beat.beat_track(y=y_perc, sr=sr, tightness=400, units="time")
    raw_bpm = float(np.atleast_1d(raw_tempo)[0])

    # Least-squares uniform grid fit on detected beat times
    idx = np.arange(len(raw_beats))
    A = np.vstack([idx, np.ones_like(idx)]).T
    (T_fit, t0_fit), *_ = np.linalg.lstsq(A, raw_beats, rcond=None)
    T_fit = float(T_fit)
    t0_fit = float(t0_fit)
    residuals = raw_beats - (t0_fit + idx * T_fit)

    # 3-band drum onset envelopes
    kick_env, k_t = band_env(y_perc, sr, 40, 160)
    sn_body, _ = band_env(y_perc, sr, 150, 500)
    sn_snap, _ = band_env(y_perc, sr, 1000, 3000)
    snare_env = sn_body * sn_snap
    hihat_env, _ = band_env(y_perc, sr, 6000, 10500)

    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]
    r_t = librosa.times_like(rms, sr=sr, hop_length=512)

    # Normalize envelopes for clean scoring
    k_norm = kick_env / (float(np.percentile(kick_env, 99)) + 1e-9)
    sn_norm = snare_env / (float(np.percentile(snare_env, 99)) + 1e-9)
    hh_norm = hihat_env / (float(np.percentile(hihat_env, 99)) + 1e-9)

    # Octave ambiguity check (0.5x / 1x / 2x) by mean kick energy on grid beats vs off-beats
    candidates = []
    for mult in (0.5, 1.0, 2.0):
        T_c = T_fit / mult
        bpm_c = 60.0 / T_c
        if bpm_c < 70 or bpm_c > 190:
            continue
        n_c = int((dur - t0_fit) / T_c)
        on_vals, off_vals = [], []
        for n in range(1, max(2, n_c - 1)):
            t_on = t0_fit + n * T_c
            t_off = t_on + 0.5 * T_c
            on_vals.append(float(k_norm[np.argmin(np.abs(k_t - t_on))]))
            off_vals.append(float(k_norm[np.argmin(np.abs(k_t - t_off))]))
        ratio = float(np.mean(on_vals) / (np.mean(off_vals) + 1e-6))
        # Match rate: fraction of grid beats with kick peak within +-45ms
        hit_cnt = 0
        for n in range(n_c):
            t_on = t0_fit + n * T_c
            mask = (k_t >= t_on - 0.045) & (k_t <= t_on + 0.045)
            if mask.any() and float(k_norm[mask].max()) > 0.28:
                hit_cnt += 1
        match_rate = hit_cnt / max(1, n_c)
        candidates.append({
            "mult": mult,
            "bpm": round(bpm_c, 3),
            "T": round(T_c, 5),
            "on_off_kick_ratio": round(ratio, 3),
            "kick_match_rate": round(match_rate, 3),
        })

    # Prefer candidate with highest kick on/off separation in sweet spot 85-145 BPM
    winner = max(
        candidates,
        key=lambda c: c["on_off_kick_ratio"] * (1.08 if 85 <= c["bpm"] <= 145 else 0.92),
    )
    T = float(winner["T"])
    bpm = float(winner["bpm"])
    t0 = t0_fit

    # Collect full beat grid with drum intensities + local RMS
    n_beats = int((dur - t0) / T)
    beats = []
    for n in range(n_beats):
        t = t0 + n * T
        ki = int(np.argmin(np.abs(k_t - t)))
        ri = int(np.argmin(np.abs(r_t - t)))
        # Max energy within +-35ms window around grid point
        mask = (k_t >= t - 0.035) & (k_t <= t + 0.035)
        k_val = float(k_norm[mask].max()) if mask.any() else float(k_norm[ki])
        sn_val = float(sn_norm[mask].max()) if mask.any() else float(sn_norm[ki])
        hh_val = float(hh_norm[mask].max()) if mask.any() else float(hh_norm[ki])
        beats.append({
            "n": n,
            "t": round(t, 4),
            "kick": round(k_val, 3),
            "snare": round(sn_val, 3),
            "hihat": round(hh_val, 3),
            "rms": round(float(rms[ri]), 4),
        })

    # Find highest-energy bar-aligned start beat (avoid dead intro, align to kick downbeat)
    win_beats = max(8, int(target_dur / T))
    max_start = max(1, n_beats - win_beats)
    bar_starts = [s for s in range(0, max_start, 4)] or [0]
    best_start = max(
        bar_starts,
        key=lambda s: float(np.mean([b["rms"] for b in beats[s:s + win_beats]]))
        + 0.04 * float(beats[s]["kick"]),
    )
    best_sec = float(beats[best_start]["t"])

    # Compute local beat metrics relative to best_start
    rel_beats = []
    for b in beats[best_start:best_start + win_beats + 8]:
        rel_beats.append({
            "rel_n": b["n"] - best_start,
            "rel_t": round(b["t"] - best_sec, 4),
            "src_t": b["t"],
            "kick": b["kick"],
            "snare": b["snare"],
            "hihat": b["hihat"],
            "rms": b["rms"],
        })

    top_kicks = sorted(rel_beats[:win_beats], key=lambda x: x["kick"], reverse=True)[:12]

    # RMS summary per 10s
    rms_sections = []
    for sec in range(0, int(dur), 10):
        vals = [b["rms"] for b in beats if sec <= b["t"] < sec + 10]
        if vals:
            rms_sections.append({
                "range": f"{sec}-{sec+10}s",
                "mean_rms": round(float(np.mean(vals)), 4),
                "max_rms": round(float(max(vals)), 4),
            })

    return {
        "file": str(audio_path),
        "duration_sec": round(dur, 3),
        "raw_bpm": round(raw_bpm, 3),
        "bpm": bpm,
        "T": round(T, 5),
        "t0": round(t0, 4),
        "grid_max_residual_ms": round(float(np.abs(residuals).max() * 1000), 2),
        "grid_med_residual_ms": round(float(np.median(np.abs(residuals)) * 1000), 2),
        "candidates": candidates,
        "winner": winner,
        "best_start_beat": best_start,
        "best_start_sec": round(best_sec, 4),
        "rms_sections": rms_sections,
        "top_kicks_in_window": top_kicks,
        "window_beats": rel_beats,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("audio", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--target-dur", type=float, default=44.0)
    args = ap.parse_args()

    res = analyze_bgm(args.audio, args.target_dur)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[BEAT] {args.audio.name} | dur={res['duration_sec']}s")
    print(f"[GRID] raw={res['raw_bpm']} -> fit={res['bpm']} BPM (T={res['T']}s, t0={res['t0']}s)")
    print(f"[RES ] max=+-{res['grid_max_residual_ms']}ms  med=+-{res['grid_med_residual_ms']}ms")
    print(f"[CAND] {res['candidates']}")
    print(f"[WIN ] mult={res['winner']['mult']} bpm={res['winner']['bpm']} ratio={res['winner']['on_off_kick_ratio']} match={res['winner']['kick_match_rate']}")
    print(f"[DROP] best_start_beat={res['best_start_beat']} (t={res['best_start_sec']}s)")
    print("[RMS ] " + " | ".join(f"{s['range']}:{s['mean_rms']}" for s in res["rms_sections"]))
    print("[TOP KICKS] " + ", ".join(f"b{k['rel_n']}@{k['rel_t']}s({k['kick']})" for k in res["top_kicks_in_window"][:8]))


if __name__ == "__main__":
    main()
