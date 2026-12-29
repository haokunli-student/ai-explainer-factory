#!/usr/bin/env python3
"""Auto-BGM Collector for AI Explainer Factory.

Collects fresh, royalty-free / commercial-safe instrumental BGM on every workflow run,
rotating automatically via history to avoid homogenization across episodes.

Source priority:
  1. Live Openverse Audio API (CC0 / PDM / CC-BY, commercial-safe, >= min_dur_sec)
     — downloaded to assets/bgm/auto_collected/ with attribution saved in bgm_ledger.json.
  2. Installed skill BGM pack (video-shotcraft Mixkit Stock Music Free License tracks):
     house-vibez.mp3, cat-walk.mp3, bgm-tech-house.mp3, tonight-hiphop.mp3, g-eazy-nba-type.mp3.
  3. Local workspace fallback: assets/bgm/we_never_若如初见.mp3.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import time
import urllib.parse
import urllib.request

FACTORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
AUTO_DIR = FACTORY_ROOT / "assets" / "bgm" / "auto_collected"
LEDGER_PATH = AUTO_DIR / "bgm_ledger.json"
HISTORY_PATH = AUTO_DIR / "history.json"
LOCAL_FALLBACK = FACTORY_ROOT / "assets" / "bgm" / "we_never_若如初见.mp3"
SHOTCRAFT_BGM_DIR = pathlib.Path(r"C:\Users\Haokun LI\.gemini\config\skills\video-shotcraft\assets\audio\bgm")

MOOD_QUERIES = {
    "tech_electro": [
        "electronic beat instrumental",
        "synthwave instrumental loop",
        "tech house beat",
        "cyberpunk electronic beat",
    ],
    "editorial_chill": [
        "lofi hip hop instrumental beat",
        "chill electronic groove",
        "ambient beat instrumental",
    ],
    "cinematic_tension": [
        "cinematic electronic pulse",
        "dark synth beat instrumental",
        "tension electronic loop",
    ],
}

# Indexed metadata from video-shotcraft/assets/audio/ATTRIBUTION.md (Mixkit Free License)
SHOTCRAFT_POOL = [
    {"file": "house-vibez.mp3", "title": "House Vibez", "creator": "Lily J", "bpm": 123, "moods": ["tech_electro"], "license": "Mixkit Free License", "source_url": "https://assets.mixkit.co/music/745/745.mp3"},
    {"file": "cat-walk.mp3", "title": "Cat Walk", "creator": "Arulo", "bpm": 129, "moods": ["tech_electro"], "license": "Mixkit Free License", "source_url": "https://assets.mixkit.co/music/371/371.mp3"},
    {"file": "bgm-tech-house.mp3", "title": "Tech House Groove", "creator": "Mixkit", "bpm": 124, "moods": ["tech_electro", "cinematic_tension"], "license": "Mixkit Free License", "source_url": "Mixkit stock library"},
    {"file": "tonight-hiphop.mp3", "title": "Tonight", "creator": "Michael Ramir C.", "bpm": 103, "moods": ["editorial_chill", "tech_electro"], "license": "Mixkit Free License", "source_url": "https://assets.mixkit.co/music/841/841.mp3"},
    {"file": "g-eazy-nba-type.mp3", "title": "G Eazy NBA Type", "creator": "Arulo", "bpm": 86, "moods": ["editorial_chill", "cinematic_tension"], "license": "Mixkit Free License", "source_url": "https://assets.mixkit.co/music/403/403.mp3"},
]

BANNED_TITLE_WORDS = ("spooky", "horror", "scream", "voice", "speech", "talk", "podcast", "vocal", "bell", "alarm", "sfx", "rain")


def _slugify(text: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return (clean[:36] or "track")


def _load_json(path: pathlib.Path, default):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return default
    return default


def _save_json(path: pathlib.Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _probe_audio(path: pathlib.Path, min_dur_sec: float) -> tuple[bool, float, float]:
    """Validate audio stream, duration, and non-silent mean volume (dB)."""
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-select_streams", "a:0",
                "-show_entries", "stream=codec_name:format=duration",
                "-of", "json", str(path),
            ],
            text=True, timeout=15,
        )
        info = json.loads(out)
        if not info.get("streams"):
            return False, 0.0, -99.0
        dur = float(info.get("format", {}).get("duration", 0.0))
        if dur < min_dur_sec:
            return False, dur, -99.0
        vd = subprocess.run(
            ["ffmpeg", "-i", str(path), "-t", "20", "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=20,
        )
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vd.stderr)
        mean_db = float(m.group(1)) if m else -99.0
        return (mean_db > -38.0), dur, mean_db
    except Exception:
        return False, 0.0, -99.0


def _record_selection(entry: dict) -> dict:
    AUTO_DIR.mkdir(parents=True, exist_ok=True)
    hist = _load_json(HISTORY_PATH, [])
    key = pathlib.Path(entry["local_path"]).name
    hist = [h for h in hist if h != key] + [key]
    _save_json(HISTORY_PATH, hist[-5:])

    ledger = _load_json(LEDGER_PATH, [])
    # Deduplicate by local_path while updating timestamp
    ledger = [it for it in ledger if it.get("local_path") != entry["local_path"]]
    entry_copy = dict(entry)
    entry_copy["selected_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    ledger.append(entry_copy)
    _save_json(LEDGER_PATH, ledger[-50:])
    return entry_copy


def _try_openverse(
    mood: str,
    min_dur_sec: float,
    recent: set[str],
    prefer_fresh: bool,
    max_queries: int = 4,
    query_timeout: int = 12,
    download_timeout: int = 25,
    max_total_sec: float = 45.0,
) -> dict | None:
    t_start = time.monotonic()
    queries = MOOD_QUERIES.get(mood, MOOD_QUERIES["tech_electro"])[:max(1, max_queries)]
    for q in queries:
        if time.monotonic() - t_start >= max_total_sec:
            break
        url = (
            "https://api.openverse.org/v1/audio/?q="
            + urllib.parse.quote(q)
            + "&license_type=commercial&page_size=15"
        )
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ai-explainer-factory/1.0"})
            with urllib.request.urlopen(req, timeout=query_timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            print(f"[BGM ] Openverse query '{q}' skipped: {e}")
            continue

        cands = []
        for it in data.get("results", []):
            lic = (it.get("license") or "").lower()
            audio_url = it.get("url") or ""
            dur_ms = int(it.get("duration") or 0)
            title = (it.get("title") or "").strip()
            tl = title.lower()
            if lic not in ("cc0", "pdm", "by"):
                continue
            if not audio_url.lower().split("?")[0].endswith((".mp3", ".wav")):
                continue
            if dur_ms < int(min_dur_sec * 1000):
                continue
            if any(b in tl for b in BANNED_TITLE_WORDS):
                continue
            # Prefer clear rhythm / longer tracks (45s–210s) and CC0
            ext = ".wav" if audio_url.lower().split("?")[0].endswith(".wav") else ".mp3"
            h8 = hashlib.sha1(audio_url.encode("utf-8")).hexdigest()[:8]
            fname = f"ov_{_slugify(title)}_{h8}{ext}"
            if prefer_fresh and fname in recent:
                continue
            score = (
                (2.0 if lic == "cc0" else 1.0)
                + (1.5 if any(w in tl for w in ("electro", "synth", "house", "beat", "groove", "techno", "bass", "drive", "pulse")) else 0.0)
                + (0.8 if 45000 <= dur_ms <= 220000 else 0.0)
            )
            cands.append((score, fname, it))

        cands.sort(key=lambda x: x[0], reverse=True)
        for _, fname, it in cands[:4]:
            if time.monotonic() - t_start >= max_total_sec:
                break
            dst = AUTO_DIR / fname
            AUTO_DIR.mkdir(parents=True, exist_ok=True)
            audio_url = it["url"]
            try:
                if not dst.exists():
                    dl_req = urllib.request.Request(audio_url, headers={"User-Agent": "ai-explainer-factory/1.0"})
                    with urllib.request.urlopen(dl_req, timeout=download_timeout) as r:
                        blob = r.read()
                    if len(blob) < 80_000:
                        continue
                    dst.write_bytes(blob)
                ok, dur, mean_db = _probe_audio(dst, min_dur_sec)
                if not ok:
                    print(f"[BGM ] Rejected {fname}: dur={dur:.1f}s mean_db={mean_db:.1f}")
                    dst.unlink(missing_ok=True)
                    continue
                entry = {
                    "source": "openverse",
                    "mood": mood,
                    "title": it.get("title") or fname,
                    "creator": it.get("creator") or "Openverse artist",
                    "license": (it.get("license") or "cc0").upper(),
                    "source_url": it.get("foreign_landing_url") or audio_url,
                    "audio_url": audio_url,
                    "local_path": str(dst),
                    "duration_sec": round(dur, 2),
                    "mean_volume_db": round(mean_db, 2),
                }
                return _record_selection(entry)
            except Exception as e:
                print(f"[BGM ] Download failed for {fname}: {e}")
                dst.unlink(missing_ok=True)
    return None


def _try_shotcraft_pack(
    mood: str,
    min_dur_sec: float,
    recent_list: list[str],
    prefer_fresh: bool,
) -> dict | None:
    def _recency_rank(fname: str) -> int:
        return recent_list.index(fname) if fname in recent_list else -1

    ordered = [t for t in SHOTCRAFT_POOL if mood in t["moods"]] + [t for t in SHOTCRAFT_POOL if mood not in t["moods"]]
    if prefer_fresh:
        ordered.sort(key=lambda t: (0 if mood in t["moods"] else 1 if _recency_rank(t["file"]) < 0 else 2, _recency_rank(t["file"])))
        # Ensure we never repeat the very last played track if another exists
        if recent_list and len(ordered) > 1 and ordered[0]["file"] == recent_list[-1]:
            ordered = ordered[1:] + ordered[:1]
    for item in ordered:
        AUTO_DIR.mkdir(parents=True, exist_ok=True)
        dst = AUTO_DIR / item["file"]
        src = SHOTCRAFT_BGM_DIR / item["file"]
        if not dst.exists():
            if src.exists():
                shutil.copy2(src, dst)
            elif str(item.get("source_url", "")).startswith("http"):
                try:
                    dl_req = urllib.request.Request(item["source_url"], headers={"User-Agent": "ai-explainer-factory/1.0"})
                    with urllib.request.urlopen(dl_req, timeout=25) as r:
                        blob = r.read()
                    if len(blob) < 80_000:
                        continue
                    dst.write_bytes(blob)
                except Exception as e:
                    print(f"[BGM ] Mixkit URL fallback failed for {item['file']}: {e}")
                    dst.unlink(missing_ok=True)
                    continue
            else:
                continue
        ok, dur, mean_db = _probe_audio(dst, min_dur_sec)
        if not ok:
            print(f"[BGM ] Rejected pack track {item['file']}: dur={dur:.1f}s mean_db={mean_db:.1f}")
            continue
        entry = {
            "source": "video-shotcraft-mixkit",
            "mood": mood,
            "title": item["title"],
            "creator": item["creator"],
            "license": item["license"],
            "source_url": item["source_url"],
            "hint_bpm": item["bpm"],
            "local_path": str(dst),
            "duration_sec": round(dur, 2),
            "mean_volume_db": round(mean_db, 2),
        }
        return _record_selection(entry)
    return None


def get_bgm_library() -> dict:
    """Return collected BGM ledger, rotation history, and local asset files."""
    ledger = _load_json(LEDGER_PATH, [])
    history = _load_json(HISTORY_PATH, [])
    bgm_root = FACTORY_ROOT / "assets" / "bgm"
    exts = {".mp3", ".wav", ".m4a", ".flac", ".ogg"}
    local_files = []
    if bgm_root.exists():
        for p in sorted(bgm_root.iterdir()):
            if p.is_file() and p.suffix.lower() in exts:
                local_files.append({
                    "name": p.name,
                    "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                    "preferred": bool(re.search(r"we.*never|初见", p.name, re.IGNORECASE)),
                    "url": "/assets/bgm/" + urllib.parse.quote(p.name),
                })
    # Enrich ledger entries with preview URL if present on disk
    enriched = []
    for it in reversed(ledger[-20:]):
        lp = pathlib.Path(it.get("local_path", ""))
        item = dict(it)
        if lp.is_file():
            try:
                rel = lp.resolve().relative_to(bgm_root.resolve()).as_posix()
                item["url"] = "/assets/bgm/" + "/".join(urllib.parse.quote(seg) for seg in rel.split("/"))
            except Exception:
                item["url"] = None
        enriched.append(item)
    return {
        "ledger": enriched,
        "history": history,
        "local_files": local_files,
        "moods": list(MOOD_QUERIES.keys()),
    }


def collect_bgm(
    mood: str = "tech_electro",
    min_dur_sec: float = 38.0,
    allow_online: bool = True,
    prefer_fresh: bool = True,
    source: str = "auto",
    fast_ui: bool = False,
) -> dict:
    """Select/download a fresh royalty-free BGM matching mood."""
    hist = _load_json(HISTORY_PATH, [])
    recent = set(hist[-5:])

    if source in ("auto", "openverse") and allow_online:
        picked = _try_openverse(
            mood, min_dur_sec, recent, prefer_fresh,
            max_queries=1 if fast_ui else 4,
            query_timeout=4 if fast_ui else 12,
            download_timeout=6 if fast_ui else 25,
            max_total_sec=7.0 if fast_ui else 45.0,
        )
        if picked:
            print(f"[BGM ] Auto-collected ONLINE ({picked['source']} | {picked['license']}): {picked['title']} -> {pathlib.Path(picked['local_path']).name} ({picked['duration_sec']}s, {picked['mean_volume_db']} dB)")
            return picked

    if source in ("auto", "shotcraft"):
        picked = _try_shotcraft_pack(mood, min_dur_sec, hist, prefer_fresh)
        if picked:
            print(f"[BGM ] Auto-collected PACK ({picked['source']} | {picked['license']}): {picked['title']} -> {pathlib.Path(picked['local_path']).name} ({picked['duration_sec']}s, {picked['mean_volume_db']} dB)")
            return picked

    if LOCAL_FALLBACK.exists():
        ok, dur, mean_db = _probe_audio(LOCAL_FALLBACK, 10.0)
        entry = {
            "source": "local-fallback",
            "mood": mood,
            "title": LOCAL_FALLBACK.stem,
            "creator": "local",
            "license": "local-provided",
            "source_url": "",
            "local_path": str(LOCAL_FALLBACK),
            "duration_sec": round(dur, 2),
            "mean_volume_db": round(mean_db, 2),
        }
        print(f"[BGM ] Fallback LOCAL: {LOCAL_FALLBACK.name} ({entry['duration_sec']}s)")
        return _record_selection(entry)

    raise RuntimeError("No valid BGM source available.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Auto-collect fresh royalty-free BGM")
    ap.add_argument("--mood", default="tech_electro", choices=list(MOOD_QUERIES.keys()))
    ap.add_argument("--offline", action="store_true", help="Skip Openverse online API")
    ap.add_argument("--source", default="auto", choices=("auto", "openverse", "shotcraft"))
    ap.add_argument("--min-dur", type=float, default=38.0)
    ap.add_argument("--no-fresh", action="store_true")
    args = ap.parse_args()

    res = collect_bgm(
        mood=args.mood,
        min_dur_sec=args.min_dur,
        allow_online=not args.offline,
        prefer_fresh=not args.no_fresh,
        source=args.source,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
