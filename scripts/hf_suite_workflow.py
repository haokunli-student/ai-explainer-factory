#!/usr/bin/env python3
"""Standalone HyperFrames 4-Piece Suite Workflow.

Orchestrates the 4 companion HyperFrames skills as an independent pipeline
(separate from the classic 5-act video_factory.py workflow):
  1. style-sampling      -> 5 editorial/documentary visual style blueprints
  2. hyperframes-registry -> offline search of 452 local motion blocks
  3. media-use           -> voiceover (edge-tts), local BGM, and .media/ledger.json
  4. reverse-any-video   -> optional reference video scene-cut pacing probe

Usage:
  python scripts/hf_suite_workflow.py --topic "..." --metric "..." \
    [--style animated-science-explainer] [--registry-query kinetic] \
    [--ref-video path.mp4] [--voice zh-CN-YunxiNeural] \
    [--speed 1.1] [--bgm-volume 0.30] [--reuse-audio] [--check-only]
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import pathlib
import re
import shutil
import subprocess
import sys
import time

FACTORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import horizon_pipeline  # noqa: E402
SKILLS_DIR = pathlib.Path(r"C:\Users\Haokun LI\.gemini\config\skills")
HF_CLI = str(SKILLS_DIR / "hyperframes" / "scripts" / "plugin-cli.mjs")
SHARED_FONT = FACTORY_ROOT / "assets" / "fonts" / "NotoSansSC-VF.ttf"
SHARED_GSAP = FACTORY_ROOT / "assets" / "js" / "gsap.min.js"
GSAP_PLUGINS = [
    "ScrambleTextPlugin.min.js",
    "DrawSVGPlugin.min.js",
    "CustomEase.min.js",
    "EasePack.min.js",
]

STYLE_TEMPLATES: dict[str, dict] = {
    "animated-science-explainer": {
        "id": "animated-science-explainer",
        "name": "动画科普风",
        "series": "science-explainer",
        "desc": "高对比深海蓝 + 青柠能量色，强缓动几何卡片与清晰科普层级",
        "bg": "#07111E",
        "bg_alt": "#0D1E34",
        "card": "rgba(13, 28, 48, 0.88)",
        "primary": "#38BDF8",
        "primary_rgb": "56, 189, 248",
        "secondary": "#A3E635",
        "secondary_rgb": "163, 230, 53",
        "text": "#F8FAFC",
        "muted": "#94A3B8",
        "uses_3d": False,
    },
    "collage-explainer": {
        "id": "collage-explainer",
        "name": "杂志拼贴风",
        "series": "editorial-collage",
        "desc": "暖炭墨纸感底色 + 琥珀珊瑚撞色，杂志边框与拼贴层次",
        "bg": "#121110",
        "bg_alt": "#1F1B18",
        "card": "rgba(31, 26, 23, 0.92)",
        "primary": "#F59E0B",
        "primary_rgb": "245, 158, 11",
        "secondary": "#FB7185",
        "secondary_rgb": "251, 113, 133",
        "text": "#FAF5EE",
        "muted": "#C4B5A5",
        "uses_3d": False,
    },
    "finance-explainer": {
        "id": "finance-explainer",
        "name": "财经深度风",
        "series": "deep-dive",
        "desc": "曜石黑底 + 翡翠金指标卡，高密度数据看板节奏",
        "bg": "#090C12",
        "bg_alt": "#111A24",
        "card": "rgba(15, 23, 34, 0.92)",
        "primary": "#34D399",
        "primary_rgb": "52, 211, 153",
        "secondary": "#FBBF24",
        "secondary_rgb": "251, 191, 36",
        "text": "#F8FAFC",
        "muted": "#9CA3AF",
        "uses_3d": False,
    },
    "3d-brand-explainer": {
        "id": "3d-brand-explainer",
        "name": "3D 品牌暗调风",
        "series": "brand-explained",
        "desc": "石墨灰暗调 + 冰蓝紫光 + Sculta 3D 建筑舞台背景辅助",
        "bg": "#0B0D14",
        "bg_alt": "#151A28",
        "card": "rgba(18, 22, 36, 0.84)",
        "primary": "#60A5FA",
        "primary_rgb": "96, 165, 250",
        "secondary": "#A78BFA",
        "secondary_rgb": "167, 139, 250",
        "text": "#F8FAFC",
        "muted": "#A1A1AA",
        "uses_3d": True,
    },
    "3d-true-crime": {
        "id": "3d-true-crime",
        "name": "暗黑档案风",
        "series": "dossier-hunt",
        "desc": "冷黑档案底色 + 绯红警示 + 扫描线机密印章质感",
        "bg": "#0A0809",
        "bg_alt": "#1B1014",
        "card": "rgba(24, 16, 19, 0.92)",
        "primary": "#F43F5E",
        "primary_rgb": "244, 63, 94",
        "secondary": "#CBD5E1",
        "secondary_rgb": "203, 213, 225",
        "text": "#F8FAFC",
        "muted": "#94A3B8",
        "uses_3d": False,
    },
}


def _clean_text(s: str) -> str:
    return re.sub(r"horizon", "", str(s or ""), flags=re.IGNORECASE).strip()


def select_suite_style_and_query(topic: str, metric: str = "", category: str = "") -> dict:
    """Adaptively pick style-sampling blueprint and hyperframes-registry English query."""
    rules: dict[str, list[str]] = {
        "3d-brand-explainer": ["3d", "硬件", "芯片", "显卡", "架构", "模型", "引擎", "本地", "端侧", "flash", "mcp"],
        "finance-explainer": ["成本", "省", "暴降", "%", "倍", "算力", "商业", "效率", "提速", "stars", "安装"],
        "collage-explainer": ["审美", "设计", "封面", "排版", "杂志", "视觉", "taste", "baoyu", "skill", "技能"],
        "3d-true-crime": ["安全", "漏洞", "攻防", "黑客", "越狱", "护栏", "风险", "危机", "拦截", "翻车", "真相"],
        "animated-science-explainer": ["原理", "科普", "拆解", "论文", "算法", "世界", "物理", "扩散", "视频", "注意"],
    }
    reg_map = {
        "3d-true-crime": "glitch",
        "finance-explainer": "chart",
        "collage-explainer": "title",
        "3d-brand-explainer": "reveal",
        "animated-science-explainer": "kinetic",
    }
    blob = f"{topic} {metric} {category}".lower()
    last_style = None
    hist_file = FACTORY_ROOT / "state" / "usage_history.json"
    if hist_file.is_file():
        try:
            hist = json.loads(hist_file.read_text(encoding="utf-8"))
            if isinstance(hist, list):
                for entry in reversed(hist):
                    if entry.get("hf_suite_style"):
                        last_style = entry["hf_suite_style"]
                        break
        except Exception:
            pass

    best_style = "animated-science-explainer"
    best_score = -1e9
    best_hits: list[str] = []
    for st_id, kws in rules.items():
        hits = [kw for kw in kws if kw in blob]
        score = len(hits) * 1.15
        if st_id == last_style:
            score -= 1.5
        if score > best_score:
            best_score = score
            best_style = st_id
            best_hits = hits

    reason = f"命中: {', '.join(best_hits[:3])}" if best_hits else "自适应优选"
    if best_style == last_style:
        reason += " (含防重惩罚)"
    return {
        "style": best_style,
        "style_name": STYLE_TEMPLATES[best_style]["name"],
        "registry_query": reg_map[best_style],
        "reason": reason,
    }


def _record_suite_style_history(slug: str, style_id: str) -> None:
    hist_file = FACTORY_ROOT / "state" / "usage_history.json"
    hist_file.parent.mkdir(parents=True, exist_ok=True)
    hist = []
    if hist_file.is_file():
        try:
            loaded = json.loads(hist_file.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                hist = loaded
        except Exception:
            hist = []
    hist.append({"slug": slug, "hf_suite_style": style_id})
    hist_file.write_text(json.dumps(hist[-16:], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def probe_duration(media_path: pathlib.Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(media_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(res.stdout.strip())


def resolve_bgm_path() -> pathlib.Path | None:
    bgm_dir = FACTORY_ROOT / "assets" / "bgm"
    if not bgm_dir.is_dir():
        return None
    exts = {".mp3", ".wav", ".m4a", ".flac", ".ogg"}
    files = sorted([p for p in bgm_dir.iterdir() if p.is_file() and p.suffix.lower() in exts])
    if not files:
        return None
    pref = [p for p in files if re.search(r"we.*never|初见", p.name, re.IGNORECASE)]
    return pref[0] if pref else files[0]


def query_registry_blocks(query: str) -> list[dict]:
    """Stage 2 (hyperframes-registry): Search the local 452-block catalog offline."""
    q = re.sub(r"[^\w\s-]", " ", str(query or "kinetic")).strip() or "kinetic"
    try:
        res = subprocess.run(
            ["node", HF_CLI, "catalog", "--query", q, "--json"],
            cwd=str(FACTORY_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
        )
        if res.returncode == 0:
            data = json.loads(res.stdout)
            return list(data.get("results") or [])[:6]
    except Exception:
        pass
    return []


def probe_reference_video(ref_path: pathlib.Path | None, out_dir: pathlib.Path) -> dict | None:
    """Stage 4 (reverse-any-video): Probe reference video metadata & scene cuts."""
    if not ref_path or not ref_path.is_file():
        return None
    info: dict = {"source": ref_path.name, "path": str(ref_path), "cuts": [], "duration": 0.0}
    try:
        r = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate:format=duration",
                "-of", "json", str(ref_path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if r.returncode == 0:
            meta = json.loads(r.stdout)
            st = (meta.get("streams") or [{}])[0]
            info["width"] = int(st.get("width") or 0)
            info["height"] = int(st.get("height") or 0)
            info["fps"] = st.get("r_frame_rate") or ""
            info["duration"] = round(float((meta.get("format") or {}).get("duration") or 0.0), 2)
    except Exception:
        pass

    try:
        cut_proc = subprocess.run(
            [
                "ffmpeg", "-i", str(ref_path),
                "-filter:v", "select='gt(scene,0.35)',showinfo",
                "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=25,
        )
        cuts = []
        for m in re.finditer(r"pts_time:([0-9.]+)", cut_proc.stderr or ""):
            t = round(float(m.group(1)), 2)
            if not cuts or (t - cuts[-1] >= 0.8):
                cuts.append(t)
            if len(cuts) >= 6:
                break
        info["cuts"] = cuts
    except Exception:
        pass

    probe_file = out_dir / "reverse_probe.json"
    probe_file.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return info


def build_topic_beats(ep_data: dict) -> list[dict]:
    """Map the actual 5-act topic script into 5 clean visual beats (zero tool meta-talk)."""
    s1 = ep_data.get("s01") or {}
    s2 = ep_data.get("s02") or {}
    s3 = ep_data.get("s03") or {}
    s4 = ep_data.get("s04") or {}
    s5 = ep_data.get("s05") or {}
    cards = s4.get("cards") or []
    return [
        {
            "id": "beat_01",
            "tag": _clean_text(s1.get("badge") or "01 · 核心看点"),
            "kpi": _clean_text(s1.get("winner_label") or ep_data.get("title", "")[:6]),
            "headline": _clean_text(s1.get("title_line1") or ep_data.get("title", "")),
            "subline": _clean_text(f"{s1.get('title_line2_prefix', '')}{s1.get('title_line2_accent', '')}"),
            "chips": [_clean_text(x) for x in (s1.get("tags") or [])[:3]],
            "narration": _clean_text(s1.get("narration") or ""),
        },
        {
            "id": "beat_02",
            "tag": _clean_text(s2.get("badge") or "02 · 瓶颈痛点"),
            "kpi": _clean_text(s2.get("warn_badge") or "关键瓶颈"),
            "headline": _clean_text(f"{s2.get('title_prefix', '')}{s2.get('title_accent', '')}"),
            "subline": _clean_text(f"{s2.get('funnel_top', '')} → {s2.get('funnel_neck', '')}"),
            "chips": [_clean_text(x) for x in (s2.get("lost_tags") or [])[:2]],
            "narration": _clean_text(s2.get("narration") or ""),
        },
        {
            "id": "beat_03",
            "tag": _clean_text(s3.get("badge") or "03 · 核心机制"),
            "kpi": _clean_text(s3.get("output_label") or ""),
            "headline": _clean_text(f"{s3.get('title_prefix', '')}{s3.get('title_accent', '')}"),
            "subline": _clean_text(" · ".join(str(x) for x in (s3.get("layers") or [])[:3])),
            "chips": [_clean_text(x) for x in (s3.get("streams") or [])[:2]],
            "narration": _clean_text(s3.get("narration") or ""),
        },
        {
            "id": "beat_04",
            "tag": _clean_text(s4.get("badge") or "04 · 实测对比"),
            "kpi": _clean_text(s4.get("banner_val") or ""),
            "headline": _clean_text(s4.get("banner_title") or "核心指标全面对比"),
            "subline": _clean_text(s4.get("banner_sub") or ""),
            "chips": [_clean_text(f"{c.get('title', '')} {c.get('badge', '')}").strip() for c in cards[:3]],
            "narration": _clean_text(s4.get("narration") or ""),
        },
        {
            "id": "beat_05",
            "tag": _clean_text(s5.get("badge") or "05 · 总结"),
            "kpi": _clean_text(s5.get("cta") or "关注看更多硬核科普"),
            "headline": _clean_text(f"{s5.get('new_thesis_line1', '')} · {s5.get('new_thesis_accent', '')}"),
            "subline": _clean_text(f"告别：{s5.get('old_thesis', '')}"),
            "chips": [],
            "narration": _clean_text(s5.get("narration") or ""),
        },
    ]


def stage_suite_audio(beats: list[dict], voice: str, build_dir: pathlib.Path, reuse_audio: bool = False) -> tuple[list[dict], float]:
    audio_dir = build_dir / "assets" / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    tl_file = audio_dir / "suite_timeline.json"
    final_mp3 = audio_dir / "narration.mp3"
    if reuse_audio and tl_file.is_file() and final_mp3.is_file():
        cached = json.loads(tl_file.read_text(encoding="utf-8"))
        return cached["beats"], float(cached["total_duration"])

    seg_wavs = []
    cursor = 0.0
    out_beats = []
    for i, b in enumerate(beats):
        seg_mp3 = audio_dir / f"{b['id']}.mp3"
        seg_wav = audio_dir / f"{b['id']}.wav"
        print(f"[HF-TTS] {b['id']} ...")
        subprocess.run(
            [
                "uvx", "--from", "edge-tts", "edge-tts",
                "--voice", voice, "--rate=+8%",
                "--text", b["narration"],
                "--write-media", str(seg_mp3),
            ],
            check=True,
        )
        pad = 0.50 if i == len(beats) - 1 else 0.22
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(seg_mp3), "-ar", "48000", "-ac", "1", "-af", f"apad=pad_dur={pad:.3f}", str(seg_wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        dur = round(probe_duration(seg_wav), 3)
        seg_wavs.append(seg_wav)
        nb = dict(b)
        nb["start"] = round(cursor, 3)
        nb["duration"] = dur
        out_beats.append(nb)
        cursor += dur

    concat_txt = audio_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{w.as_posix()}'" for w in seg_wavs), encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "libmp3lame", "-b:a", "192k", str(final_mp3)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    total = round(probe_duration(final_mp3), 3)
    tl_file.write_text(json.dumps({"beats": out_beats, "total_duration": total}, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_beats, total


def align_beats_to_probe(beats: list[dict], total: float, probe: dict | None) -> list[dict]:
    """Use detected reference video scene cut ratios when available for gentle pacing alignment."""
    if not probe or not probe.get("cuts") or float(probe.get("duration") or 0) <= 1.0:
        return beats
    ref_dur = float(probe["duration"])
    cuts = [c for c in probe["cuts"] if 0.08 * ref_dur < c < 0.92 * ref_dur]
    if len(cuts) < 3:
        return beats
    # Attach detected cut marker metadata without cutting off TTS speech
    for idx, b in enumerate(beats):
        if idx < len(cuts):
            b["ref_cut_sec"] = cuts[idx]
    return beats


def write_media_ledger(build_dir: pathlib.Path, total: float, bgm_path: pathlib.Path | None, ref_probe: dict | None, has_3d: bool) -> dict:
    media_dir = build_dir / ".media"
    media_dir.mkdir(parents=True, exist_ok=True)
    ledger = {
        "schema": "hyperframes.media-use.ledger.v1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "assets": [
            {"id": "vo_main", "type": "voice", "path": "assets/audio/narration.mp3", "duration": total, "provider": "edge-tts"},
            {"id": "font_sc", "type": "font", "path": "assets/fonts/NotoSansSC-VF.ttf", "provider": "local"},
        ],
    }
    if bgm_path:
        ledger["assets"].append({"id": "bgm_main", "type": "bgm", "path": str(bgm_path), "provider": "local"})
    if has_3d:
        ledger["assets"].append({"id": "stage_3d", "type": "3d-stage", "path": "assets/models/stage_plinth_arch.glb", "provider": "sculta-local"})
    if ref_probe:
        ledger["assets"].append({"id": "ref_video", "type": "reference", "path": ref_probe["path"], "cuts": ref_probe.get("cuts", [])})
    (media_dir / "ledger.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    return ledger


def build_suite_html(ep_data: dict, style: dict, beats: list[dict], total: float) -> str:
    p, s, pr, sr = style["primary"], style["secondary"], style["primary_rgb"], style["secondary_rgb"]
    topic = _clean_text(ep_data.get("title") or "")
    hdr_left = _clean_text((ep_data.get("s01") or {}).get("badge") or "AI 硬核科普")
    hdr_right = _clean_text((ep_data.get("s01") or {}).get("winner_label") or f"{len(beats)} 幕拆解")
    cards_html = []
    js_lines = []

    for i, b in enumerate(beats):
        st = b["start"]
        du = b["duration"]
        en = round(st + du, 3)
        chips = b.get("chips") or []
        chips_html = ""
        if chips:
            chips_html = '<div class="beat-chips">' + "".join(
                f'<span class="chip-pill">{html.escape(c)}</span>' for c in chips if c
            ) + "</div>"
        kpi_cls = "beat-kpi beat-kpi-sm" if len(b.get("kpi") or "") > 10 else "beat-kpi"
        cards_html.append(f"""      <section id="{b['id']}" class="beat-card" style="opacity:0;">
        <div class="beat-top">
          <div class="beat-tag" data-layout-ignore>{html.escape(b['tag'])}</div>
          <div class="beat-idx" data-layout-ignore>{i + 1:02d} / {len(beats):02d}</div>
        </div>
        <div class="{kpi_cls}">{html.escape(b['kpi'])}</div>
        <h2 class="beat-title">{html.escape(b['headline'])}</h2>
        <p class="beat-sub">{html.escape(b['subline'])}</p>
        {chips_html}
        <div class="beat-cap">{html.escape(b['narration'])}</div>
      </section>""")
        js_lines.append(f"""      tl.fromTo("#{b['id']}", {{ opacity: 0, y: 42, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.48, ease: "expo.out" }}, {st});""")
        if i < len(beats) - 1:
            js_lines.append(f"""      tl.to("#{b['id']}", {{ opacity: 0, y: -28, scale: 0.97, duration: 0.30, ease: "power2.in" }}, {round(max(st + 0.6, en - 0.32), 3)});""")

    importmap_html = ""
    canvas3d_html = ""
    script3d_html = ""
    if style.get("uses_3d"):
        p_hex = p.replace("#", "0x")
        s_hex = s.replace("#", "0x")
        importmap_html = """    <script type="importmap">
      {"imports": {"three": "./assets/js/three.module.min.js"}}
    </script>"""
        canvas3d_html = '      <canvas id="global-3d" width="1080" height="1920" style="position:absolute; inset:0; width:1080px; height:1920px; z-index:2; pointer-events:none; opacity:0.55;"></canvas>'
        script3d_html = f"""    <script type="module">
      import * as THREE from 'three';
      import {{ GLTFLoader }} from './assets/js/GLTFLoader.js';
      const canvas = document.getElementById('global-3d');
      const renderer = new THREE.WebGLRenderer({{ canvas, alpha: true, antialias: true, preserveDrawingBuffer: true }});
      renderer.setPixelRatio(1); renderer.setSize(1080, 1920, false);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(40, 1080 / 1920, 0.1, 100);
      camera.position.set(0, 0.9, 9.6); camera.lookAt(0, -0.1, -1.2);
      scene.add(new THREE.HemisphereLight(0xf8f5ec, 0x0b111c, 1.35));
      const keyL = new THREE.DirectionalLight({p_hex}, 2.8); keyL.position.set(4.5, 5.5, 5.0); scene.add(keyL);
      const rimL = new THREE.DirectionalLight({s_hex}, 2.2); rimL.position.set(-4.8, 2.8, -3.5); scene.add(rimL);
      const loader = new GLTFLoader();
      const gltf = await loader.loadAsync('./assets/models/stage_plinth_arch.glb');
      const obj = gltf.scene;
      const box = new THREE.Box3().setFromObject(obj);
      const sz = box.getSize(new THREE.Vector3());
      const ctr = box.getCenter(new THREE.Vector3());
      const k = 5.4 / (Math.max(sz.x, sz.y, sz.z) || 1);
      obj.scale.setScalar(k); obj.position.sub(ctr.multiplyScalar(k));
      const grp = new THREE.Group(); grp.add(obj); grp.position.set(0, -0.25, -1.6); scene.add(grp);
      const proxy = {{ t: 0 }};
      renderer.setClearColor(0x000000, 0);
      function draw() {{
        const prog = Math.min(1, Math.max(0, proxy.t / {max(0.1, total)}));
        grp.rotation.set(0.18, -0.24 + prog * 0.48, 0);
        renderer.clear(true, true, true);
        renderer.render(scene, camera);
      }}
      draw();
      window.__timelines["main"].fromTo(proxy, {{ t: 0 }}, {{ t: {total}, duration: {total}, ease: "none", onUpdate: draw }}, 0);
    </script>"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920, initial-scale=1.0" />
    <title>{html.escape(_clean_text(topic))}</title>
    <style>
      @font-face {{ font-family: 'NotoSansSC'; src: url('assets/fonts/NotoSansSC-VF.ttf') format('truetype'); font-weight: 100 900; font-display: block; }}
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: {style['bg']}; font-family: 'NotoSansSC', sans-serif; color: {style['text']}; }}
      #root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; background: radial-gradient(circle at 50% 38%, {style['bg_alt']} 0%, {style['bg']} 70%); }}
      .grid-bg {{ position: absolute; inset: 0; z-index: 1; background-image: linear-gradient(rgba({pr}, 0.06) 1px, transparent 1px), linear-gradient(90deg, rgba({pr}, 0.06) 1px, transparent 1px); background-size: 72px 72px; pointer-events: none; }}
      .top-bar {{ position: absolute; left: 0; right: 0; top: 0; height: 6px; background: rgba(255,255,255,0.08); z-index: 30; }}
      #progress-fill {{ width: 100%; height: 100%; transform-origin: left center; transform: scaleX(0); background: linear-gradient(90deg, {p}, {s}); }}
      .suite-hdr {{ position: absolute; left: 72px; right: 72px; top: 150px; display: flex; justify-content: space-between; align-items: center; z-index: 20; font-size: 28px; color: {style['muted']}; font-weight: 700; }}
      .suite-pill {{ padding: 10px 24px; border-radius: 999px; border: 1.5px solid rgba({pr}, 0.55); background: rgba({pr}, 0.14); color: {p}; }}
      .beat-card {{ position: absolute; left: 72px; right: 72px; top: 390px; padding: 56px 52px; border-radius: 38px; background: {style['card']}; border: 2px solid rgba({pr}, 0.36); box-shadow: 0 32px 84px rgba(0,0,0,0.52); z-index: 18; display: flex; flex-direction: column; align-items: flex-start; gap: 24px; }}
      .beat-top {{ width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 16px; }}
      .beat-tag {{ padding: 10px 22px; border-radius: 999px; background: rgba({sr}, 0.16); border: 1.5px solid rgba({sr}, 0.55); color: {s}; font-size: 28px; font-weight: 800; }}
      .beat-idx {{ font-size: 28px; font-weight: 900; color: {style['muted']}; letter-spacing: 0.08em; }}
      .beat-kpi {{ font-size: 76px; font-weight: 900; line-height: 1.08; color: {p}; letter-spacing: -0.02em; }}
      .beat-kpi-sm {{ font-size: 46px; line-height: 1.2; }}
      .beat-title {{ font-size: 58px; font-weight: 900; line-height: 1.2; color: {style['text']}; }}
      .beat-sub {{ font-size: 34px; font-weight: 700; line-height: 1.4; color: {style['muted']}; }}
      .beat-chips {{ display: flex; flex-wrap: wrap; gap: 14px; margin-top: 4px; }}
      .chip-pill {{ padding: 10px 22px; border-radius: 14px; background: rgba({pr}, 0.14); border: 1.5px solid rgba({pr}, 0.42); color: {style['text']}; font-size: 28px; font-weight: 800; }}
      .beat-cap {{ margin-top: 20px; padding: 26px 32px; border-radius: 24px; width: 100%; background: rgba(0,0,0,0.42); border-left: 6px solid {s}; font-size: 34px; font-weight: 800; line-height: 1.45; color: {style['text']}; }}
      .suite-ftr {{ position: absolute; left: 72px; right: 72px; bottom: 180px; text-align: center; font-size: 28px; font-weight: 700; color: {style['muted']}; z-index: 20; }}
    </style>
{importmap_html}
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1920">
      <div class="grid-bg" data-layout-allow-overflow></div>
{canvas3d_html}
      <div class="top-bar" data-layout-allow-overflow><div id="progress-fill"></div></div>
      <div class="suite-hdr" data-layout-ignore>
        <span class="suite-pill">{html.escape(hdr_left)}</span>
        <span>{html.escape(hdr_right)}</span>
      </div>
{chr(10).join(cards_html)}
      <div class="suite-ftr" data-layout-ignore>{html.escape(topic[:28])}</div>
      <audio id="voiceover" class="clip" src="assets/audio/narration.mp3" data-start="0" data-duration="{total}" data-track-index="3" data-volume="1.0"></audio>
    </div>
    <script src="assets/js/gsap.min.js"></script>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#progress-fill", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {total}, ease: "none" }}, 0);
{chr(10).join(js_lines)}
      window.__timelines["main"] = tl;
    </script>
{script3d_html}
  </body>
</html>
"""


def build_suite_cover_html(ep_data: dict, style: dict) -> str:
    p, s, pr, sr = style["primary"], style["secondary"], style["primary_rgb"], style["secondary_rgb"]
    cov = ep_data.get("cover_3x4") or {}
    badge = _clean_text(cov.get("badge") or (ep_data.get("s01") or {}).get("badge") or "AI 硬核科普")
    kpi = _clean_text(f"{cov.get('line1_accent', '')}{cov.get('line1_rest', '')}") or _clean_text(ep_data.get("title", "")[:6])
    title = _clean_text(f"{cov.get('line2_prefix', '')}{cov.get('line2_accent', '')}") or _clean_text(ep_data.get("title", "")[:22])
    sub = _clean_text(f"{cov.get('sub_prefix', '')}{cov.get('sub_accent', '')}{cov.get('sub_suffix', '')}")
    chips = cov.get("chips") or []
    chips_html = "\n        ".join(
        f'<span class="pill">{html.escape(_clean_text(f"{c[0]} {c[1]}" if isinstance(c, list) and len(c) >= 2 else str(c)))}</span>'
        for c in chips[:3]
    ) or '<span class="pill">一分钟看懂</span>'
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1440, initial-scale=1.0" />
    <title>{html.escape(title)}</title>
    <style>
      @font-face {{ font-family: 'NotoSansSC'; src: url('assets/fonts/NotoSansSC-VF.ttf') format('truetype'); font-weight: 100 900; font-display: block; }}
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body {{ width: 1080px; height: 1440px; overflow: hidden; background: {style['bg']}; font-family: 'NotoSansSC', sans-serif; color: {style['text']}; }}
      #root {{ position: relative; width: 1080px; height: 1440px; padding: 110px 88px; display: flex; flex-direction: column; justify-content: space-between; background: radial-gradient(circle at 20% 25%, rgba({pr}, 0.22) 0%, transparent 55%), radial-gradient(circle at 80% 78%, rgba({sr}, 0.16) 0%, transparent 55%), {style['bg']}; }}
      .tag {{ align-self: flex-start; padding: 14px 30px; border-radius: 999px; background: rgba({pr}, 0.16); border: 2px solid {p}; color: {p}; font-size: 34px; font-weight: 900; }}
      .kpi {{ font-size: 136px; font-weight: 900; color: {s}; line-height: 1.04; margin: 22px 0; }}
      .title {{ font-size: 84px; font-weight: 900; line-height: 1.18; color: {style['text']}; }}
      .sub {{ font-size: 38px; font-weight: 700; color: {style['muted']}; margin-top: 28px; line-height: 1.35; }}
      .ftr {{ display: flex; flex-wrap: wrap; gap: 20px; font-size: 32px; font-weight: 800; color: {style['muted']}; }}
      .pill {{ padding: 12px 26px; border-radius: 16px; background: {style['card']}; border: 1.5px solid rgba({pr}, 0.42); color: {style['text']}; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="cover" data-start="0" data-duration="1" data-width="1080" data-height="1440">
      <div class="tag">{html.escape(badge)}</div>
      <div>
        <div class="kpi">{html.escape(kpi[:12])}</div>
        <h1 class="title">{html.escape(title[:24])}</h1>
        <p class="sub">{html.escape(sub[:36])}</p>
      </div>
      <div class="ftr">
        {chips_html}
      </div>
    </div>
    <script>window.__timelines = {{ cover: {{ seek() {{}} }} }};</script>
  </body>
</html>
"""


def post_process_video(src_mp4: pathlib.Path, speed: float, bgm_path: pathlib.Path | None, bgm_volume: float) -> None:
    if not src_mp4.is_file():
        return
    if abs(speed - 1.0) < 1e-3 and bgm_path is None:
        return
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
        cmd.extend(["-filter_complex", f"[0:v]setpts=PTS/{speed:.4f}[vout];{af}", "-map", "[vout]", "-map", "[aout]"])
    else:
        cmd.extend(["-filter:v", f"setpts=PTS/{speed:.4f}", "-filter:a", f"atempo={speed:.4f},loudnorm=I=-14:TP=-1.2:LRA=9"])
    cmd.extend(["-r", "30", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp_out)])
    subprocess.run(cmd, check=True)
    shutil.move(str(tmp_out), str(src_mp4))


def main() -> None:
    parser = argparse.ArgumentParser(description="Standalone HyperFrames 4-Piece Suite Workflow")
    parser.add_argument("--topic", required=True)
    parser.add_argument("--metric", default="效率提升 3 倍")
    parser.add_argument("--slug", default=None)
    parser.add_argument("--style", default="auto", choices=["auto", *STYLE_TEMPLATES.keys()])
    parser.add_argument("--registry-query", default="auto")
    parser.add_argument("--episode-json", default=None, help="Full topic episode JSON generated by horizon_pipeline")
    parser.add_argument("--ref-video", default=None)
    parser.add_argument("--voice", default="zh-CN-YunxiNeural")
    parser.add_argument("--speed", type=float, default=1.1)
    parser.add_argument("--bgm-volume", type=float, default=0.30)
    parser.add_argument("--reuse-audio", action="store_true")
    parser.add_argument("--no-history", action="store_true")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()

    topic = _clean_text(args.topic)
    metric = _clean_text(args.metric)
    auto_pick = select_suite_style_and_query(topic, metric)
    style_id = auto_pick["style"] if args.style == "auto" else args.style
    reg_query = auto_pick["registry_query"] if args.registry_query == "auto" else args.registry_query
    style = STYLE_TEMPLATES[style_id]
    slug = args.slug or f"hfsuite_{hashlib.md5(f'{topic}_{style_id}'.encode('utf-8')).hexdigest()[:8]}"

    build_dir = FACTORY_ROOT / "builds" / slug
    out_dir = build_dir / "output"
    cover_dir = build_dir / "cover_3x4"
    for d in (out_dir, build_dir / "assets" / "fonts", build_dir / "assets" / "js", build_dir / "assets" / "utils", build_dir / "assets" / "models", cover_dir / "assets" / "fonts"):
        d.mkdir(parents=True, exist_ok=True)

    shutil.copy2(SHARED_FONT, build_dir / "assets" / "fonts" / "NotoSansSC-VF.ttf")
    shutil.copy2(SHARED_FONT, cover_dir / "assets" / "fonts" / "NotoSansSC-VF.ttf")
    shutil.copy2(SHARED_GSAP, build_dir / "assets" / "js" / "gsap.min.js")
    for pl in GSAP_PLUGINS:
        src = FACTORY_ROOT / "assets" / "js" / pl
        if src.is_file():
            shutil.copy2(src, build_dir / "assets" / "js" / pl)

    has_3d = False
    stage_src = FACTORY_ROOT / "assets" / "models" / "stage_plinth_arch.glb"
    if style.get("uses_3d") and stage_src.is_file():
        for extra in ("three.module.min.js", "GLTFLoader.js"):
            p_ex = FACTORY_ROOT / "assets" / "js" / extra
            if p_ex.is_file():
                shutil.copy2(p_ex, build_dir / "assets" / "js" / extra)
        bgu = FACTORY_ROOT / "assets" / "js" / "BufferGeometryUtils.js"
        if bgu.is_file():
            shutil.copy2(bgu, build_dir / "assets" / "utils" / "BufferGeometryUtils.js")
        shutil.copy2(stage_src, build_dir / "assets" / "models" / "stage_plinth_arch.glb")
        has_3d = True

    # 1. Load real topic script + style-sampling blueprint (behind the scenes)
    if args.episode_json and pathlib.Path(args.episode_json).is_file():
        ep_data = json.loads(pathlib.Path(args.episode_json).read_text(encoding="utf-8"))
        topic = _clean_text(ep_data.get("title") or topic)
    else:
        ep_data = horizon_pipeline.build_episode_json(
            {"title": topic, "metric": metric, "keyword": topic[:6], "summary": topic},
            voice=args.voice,
        )
    print(f"[1/4 style-sampling] style={style['id']} ({style['name']}) [{auto_pick['reason'] if args.style == 'auto' else 'manual'}]")
    raw_beats = build_topic_beats(ep_data)

    # 2. hyperframes-registry
    reg_blocks = query_registry_blocks(reg_query)
    print(f"[2/4 hyperframes-registry] query='{reg_query}' -> {len(reg_blocks)} blocks")

    # 3. media-use
    beats, total = stage_suite_audio(raw_beats, args.voice, build_dir, reuse_audio=args.reuse_audio)
    bgm_path = resolve_bgm_path()
    print(f"[3/4 media-use] voice={total:.2f}s | bgm={bgm_path.name if bgm_path else 'none'}")

    # 4. reverse-any-video (optional reference probe)
    ref_path = pathlib.Path(args.ref_video) if args.ref_video else None
    ref_probe = probe_reference_video(ref_path, build_dir)
    if ref_probe:
        beats = align_beats_to_probe(beats, total, ref_probe)
        print(f"[4/4 reverse-any-video] probed {ref_probe['source']} ({len(ref_probe.get('cuts', []))} cuts)")
    else:
        print("[4/4 reverse-any-video] skipped (no reference video)")

    write_media_ledger(build_dir, total, bgm_path, ref_probe, has_3d)
    manifest = {
        "workflow": "hyperframes-4piece-suite",
        "slug": slug,
        "topic": topic,
        "metric": metric,
        "style": style["id"],
        "registry_query": reg_query,
        "adaptive_reason": auto_pick["reason"],
        "registry_blocks": [b.get("name") for b in reg_blocks],
        "duration_sec": total,
        "bgm": bgm_path.name if bgm_path else None,
        "uses_3d_stage": has_3d,
        "reverse_probe": ref_probe,
        "beats": beats,
    }
    (build_dir / "hf_suite_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (build_dir / "index.html").write_text(build_suite_html(ep_data, style, beats, total), encoding="utf-8")
    (cover_dir / "index.html").write_text(build_suite_cover_html(ep_data, style), encoding="utf-8")

    print("[CHECK] Running hyperframes check --json ...")
    chk = subprocess.run(["node", HF_CLI, "check", "--json"], cwd=str(build_dir), capture_output=True, text=True, encoding="utf-8", errors="ignore")
    try:
        payload = json.loads(chk.stdout)
        print(f"[CHECK] ok={payload.get('ok')}")
        for k, v in (payload.get("checks") or payload.get("phases") or {}).items():
            if isinstance(v, dict):
                print(f"  {k}: errors={v.get('errors', 0)} warnings={v.get('warnings', 0)}")
        if not payload.get("ok"):
            print(chk.stdout[:1200], file=sys.stderr)
            sys.exit(1)
    except Exception:
        print(f"[CHECK] rc={chk.returncode}\n{chk.stdout[:800]}\n{chk.stderr[:400]}")
        if chk.returncode != 0:
            sys.exit(chk.returncode)

    if args.check_only:
        print(f"[DONE] check-only slug={slug}")
        return

    if not args.no_history:
        _record_suite_style_history(slug, style["id"])

    cov_png = out_dir / f"{slug}_cover_3x4.png"
    subprocess.run(["node", HF_CLI, "snapshot", "--at", "0", "--out", str(cov_png)], cwd=str(cover_dir), check=True)
    dst_mp4 = out_dir / f"{slug}.mp4"
    subprocess.run(["node", HF_CLI, "render", "--output", str(dst_mp4)], cwd=str(build_dir), check=True)
    post_process_video(dst_mp4, speed=args.speed, bgm_path=bgm_path, bgm_volume=args.bgm_volume)
    print(f"[DONE] mp4={dst_mp4} cover={cov_png}")


if __name__ == "__main__":
    main()
