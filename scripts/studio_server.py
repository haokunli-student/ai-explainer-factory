#!/usr/bin/env python3
"""Lightweight local web server for the AI Explainer Factory One-Click Studio.

Zero third-party dependencies (stdlib http.server + threading + subprocess).
Connects Horizon topic selection -> script generation -> anti-homogeneity
motion/theme selection -> HyperFrames MP4 + 3:4 cover render -> viral titles
and direct browser downloads.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import pathlib
import re
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FACTORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
EPISODES_DIR = FACTORY_ROOT / "episodes"
BUILDS_DIR = FACTORY_ROOT / "builds"
BGM_DIR = FACTORY_ROOT / "assets" / "bgm"
MODELS_DIR = FACTORY_ROOT / "assets" / "models"
HERO_MODEL_DIR = MODELS_DIR / "hero"
REF_VIDEO_DIR = FACTORY_ROOT / "assets" / "references"
HF_SUITE_SCRIPT = FACTORY_ROOT / "scripts" / "hf_suite_workflow.py"
SKILLS_DIR = pathlib.Path(r"C:\Users\Haokun LI\.gemini\config\skills")
HF_CLI = SKILLS_DIR / "hyperframes" / "scripts" / "plugin-cli.mjs"
HF_SUITE_NAMES = [
    "hyperframes-registry",
    "style-sampling",
    "media-use",
    "reverse-any-video",
]
STATE_FILE = FACTORY_ROOT / "state" / "usage_history.json"
BGM_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".ogg"}
STUDIO_DIR = FACTORY_ROOT / "studio"
VIDEO_FACTORY = FACTORY_ROOT / "scripts" / "video_factory.py"

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bgm_collector  # noqa: E402
import channels_ops  # noqa: E402
import hf_suite_workflow  # noqa: E402
import horizon_pipeline  # noqa: E402
import motion_selector  # noqa: E402

JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()

COVER_STYLES = ["split_vs", "editorial_magazine", "bento_cards", "spotlight_ring"]
VOICES = [
    "zh-CN-YunxiNeural",
    "zh-CN-XiaoxiaoNeural",
    "zh-CN-YunjianNeural",
    "zh-CN-YunyangNeural",
]


def load_history() -> list[dict]:
    if not STATE_FILE.exists():
        return []
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def check_no_horizon(raw_text: str) -> bool:
    return re.search(r"horizon", raw_text, re.IGNORECASE) is None


def get_existing_rendered_slugs() -> set[str]:
    slugs: set[str] = set()
    if not BUILDS_DIR.exists():
        return slugs
    for d in BUILDS_DIR.iterdir():
        if d.is_dir() and (d / "output" / f"{d.name}.mp4").exists():
            slugs.add(d.name)
    return slugs


def get_episode_meta(ep_path: pathlib.Path, history_map: dict[str, dict]) -> dict:
    slug = ep_path.stem
    try:
        data = json.loads(ep_path.read_text(encoding="utf-8"))
    except Exception:
        data = {"slug": slug, "title": slug}
    out_dir = BUILDS_DIR / slug / "output"
    mp4_path = out_dir / f"{slug}.mp4"
    nobgm_path = out_dir / f"{slug}_nobgm.mp4"
    cover_3x4 = out_dir / f"{slug}_cover_3x4.png"
    cover_9x16 = out_dir / f"{slug}_cover_9x16.png"
    tl_file = BUILDS_DIR / slug / "assets" / "audio" / "timeline_data.json"
    bgm_meta = None
    if tl_file.exists():
        try:
            tl_d = json.loads(tl_file.read_text(encoding="utf-8"))
            if tl_d.get("bgm_title"):
                bgm_meta = {
                    "title": tl_d.get("bgm_title"),
                    "license": tl_d.get("bgm_license"),
                    "source": tl_d.get("bgm_source"),
                    "bpm": tl_d.get("bpm"),
                }
        except Exception:
            pass
    cover_url = None
    if cover_3x4.exists():
        cover_url = f"/builds/{slug}/output/{slug}_cover_3x4.png"
    elif cover_9x16.exists():
        cover_url = f"/builds/{slug}/output/{slug}_cover_9x16.png"
    return {
        "slug": slug,
        "title": data.get("title", slug),
        "has_mp4": mp4_path.exists(),
        "mp4_url": f"/builds/{slug}/output/{slug}.mp4" if mp4_path.exists() else None,
        "mp4_download_url": f"/api/download/{slug}/mp4" if mp4_path.exists() else None,
        "nobgm_url": f"/builds/{slug}/output/{slug}_nobgm.mp4" if nobgm_path.exists() else None,
        "nobgm_download_url": f"/api/download/{slug}/nobgm" if nobgm_path.exists() else None,
        "mp4_size_mb": round(mp4_path.stat().st_size / (1024 * 1024), 2) if mp4_path.exists() else 0,
        "has_cover": cover_url is not None,
        "cover_url": cover_url,
        "cover_download_url": f"/api/download/{slug}/cover" if cover_url else None,
        "cover_ratio": "3:4" if cover_3x4.exists() else ("9:16" if cover_9x16.exists() else None),
        "bgm_meta": bgm_meta,
        "history": history_map.get(slug),
    }


def generate_viral_titles(topic: str, key_metric: str = "", keyword: str = "", ep_data: dict | None = None) -> dict:
    return channels_ops.generate_channels_pack(
        topic=topic,
        ep_data=ep_data,
        key_metric=key_metric,
        keyword=keyword,
    )


def get_hf_suite_status() -> dict:
    suite = []
    ready = 0
    for name in HF_SUITE_NAMES:
        ok = (SKILLS_DIR / name / "SKILL.md").is_file()
        if ok:
            ready += 1
        suite.append({"name": name, "installed": ok})
    return {
        "ready_count": ready,
        "total": len(HF_SUITE_NAMES),
        "suite": suite,
        "hyperframes_core": (SKILLS_DIR / "hyperframes" / "SKILL.md").is_file(),
        "hyperframes_cli": (SKILLS_DIR / "hyperframes-cli" / "SKILL.md").is_file(),
        "find_skills_installed": (SKILLS_DIR / "find-skills" / "SKILL.md").is_file(),
    }


def list_ref_videos() -> list[dict]:
    REF_VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    exts = {".mp4", ".mov", ".webm"}
    files = sorted([p for p in REF_VIDEO_DIR.iterdir() if p.is_file() and p.suffix.lower() in exts], key=lambda x: x.stat().st_mtime, reverse=True)
    return [{"name": p.name, "size_mb": round(p.stat().st_size / (1024 * 1024), 2)} for p in files]


def fetch_hf_suite_topics(source: str = "all", include_live: bool = False) -> list[dict]:
    rendered = get_existing_rendered_slugs()
    src = (source or "all").lower()
    raw: list[dict] = []
    if src == "horizon":
        raw = horizon_pipeline.fetch_horizon_candidates(rendered, include_live=include_live)
    elif src == "infogap":
        raw = horizon_pipeline.fetch_awesome_infogap_candidates(rendered, include_live=include_live)
    elif src == "findskills":
        raw = horizon_pipeline.fetch_findskills_candidates(rendered, include_live=include_live, limit=6)
    else:
        ig = horizon_pipeline.fetch_awesome_infogap_candidates(rendered, include_live=include_live)[:2]
        fs = horizon_pipeline.fetch_findskills_candidates(rendered, include_live=include_live, limit=2)
        hz = horizon_pipeline.fetch_horizon_candidates(rendered, include_live=include_live)[:2]
        seen: set[str] = set()
        for item in ig + fs + hz:
            tid = str(item.get("id") or "")
            if tid and tid not in seen:
                seen.add(tid)
                raw.append(item)
        raw.sort(key=lambda x: (0 if not x.get("rendered") else 1, -float(x.get("weighted_score", 0.0))))

    out: list[dict] = []
    for item in raw[:6]:
        c = dict(item)
        pick = hf_suite_workflow.select_suite_style_and_query(
            str(c.get("title") or ""),
            str(c.get("metric") or ""),
            str(c.get("category") or ""),
        )
        c["auto_style"] = pick["style"]
        c["auto_style_name"] = pick["style_name"]
        c["auto_registry_query"] = pick["registry_query"]
        c["auto_reason"] = pick["reason"]
        out.append(c)
    return out


def start_hf_suite_job(options: dict) -> dict:
    import hashlib as _hashlib
    source = str(options.get("source") or "all").strip()
    topic_id = str(options.get("topic_id") or "").strip()
    explicit_topic = str(options.get("topic") or "").strip()

    picked = None
    if not explicit_topic:
        need_live = topic_id.startswith(("hn_", "gh_", "hf_", "sk_"))
        pool = fetch_hf_suite_topics(source=source, include_live=need_live)
        if not pool:
            raise ValueError("当前选题池为空，请刷新重试")
        picked = next((c for c in pool if c.get("id") == topic_id), pool[0]) if topic_id else pool[0]
        topic = str(picked.get("title") or "").strip()
        metric = str(picked.get("metric") or "效率提升 3 倍").strip()
        category = str(picked.get("category") or "").strip()
        keyword = str(picked.get("keyword") or topic[:6]).strip()
    else:
        topic = explicit_topic
        metric = str(options.get("metric") or "效率提升 3 倍").strip()
        category = ""
        keyword = topic[:6]

    auto_pick = hf_suite_workflow.select_suite_style_and_query(topic, metric, category)
    style = str(options.get("style") or "auto").strip()
    if style in ("", "auto") or style not in hf_suite_workflow.STYLE_TEMPLATES:
        style = auto_pick["style"]
    reg_q = str(options.get("registry_query") or "auto").strip()
    if reg_q in ("", "auto"):
        reg_q = auto_pick["registry_query"]
    style_name = hf_suite_workflow.STYLE_TEMPLATES[style]["name"]

    voice = str(options.get("voice") or "zh-CN-YunxiNeural").strip()
    speed = float(options.get("speed") or 1.1)
    bgm_vol = float(options.get("bgm_volume") if options.get("bgm_volume") is not None else 0.30)
    ref_name = str(options.get("ref_video") or "").strip()
    slug = f"hfsuite_{_hashlib.md5(f'{topic}_{style}'.encode('utf-8')).hexdigest()[:8]}"

    job_id = f"hfsuite_{int(time.time() * 1000)}"
    job: dict = {
        "id": job_id,
        "slug": slug,
        "status": "running",
        "stage": "horizon",
        "stage_label": f"1. 自适应选中「{style_name}」+ 动效 {reg_q}...",
        "started_at": time.strftime("%H:%M:%S"),
        "finished_at": None,
        "returncode": None,
        "selected_styles": {"style_template": style, "registry_query": reg_q},
        "logs": f"[Stage 1] 四件套选中选题: {topic} | 核心数据: {metric} | 自适应风格: {style_name} | 动效词: {reg_q}\n",
        "result": None,
    }
    with JOBS_LOCK:
        JOBS[job_id] = job

    def worker() -> None:
        try:
            cmd = [
                sys.executable, str(HF_SUITE_SCRIPT),
                "--topic", topic,
                "--metric", metric,
                "--slug", slug,
                "--style", style,
                "--registry-query", reg_q,
                "--voice", voice,
                "--speed", str(speed),
                "--bgm-volume", str(bgm_vol),
            ]
            if ref_name:
                ref_p = (REF_VIDEO_DIR / pathlib.Path(ref_name).name).resolve()
                if ref_p.is_file() and str(ref_p).startswith(str(REF_VIDEO_DIR.resolve())):
                    cmd.extend(["--ref-video", str(ref_p)])
            ep_data = horizon_pipeline.build_episode_json(
                picked if picked else {"title": topic, "metric": metric, "keyword": keyword, "summary": topic},
                voice=voice,
            )
            ep_dir = BUILDS_DIR / slug
            ep_dir.mkdir(parents=True, exist_ok=True)
            ep_path = ep_dir / "episode_input.json"
            ep_path.write_text(json.dumps(ep_data, ensure_ascii=False, indent=2), encoding="utf-8")
            cmd.extend(["--episode-json", str(ep_path)])
            _update_job(job, stage="render", stage_label="正在用四件套引擎渲染当前选题...")
            _append_log(job, f"> {' '.join(cmd)}\n")
            proc = subprocess.Popen(
                cmd,
                cwd=str(FACTORY_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                _append_log(job, line)
            proc.wait()
            if proc.returncode != 0:
                raise RuntimeError(f"四件套渲染退出码异常: {proc.returncode}")

            _update_job(job, stage="titles", stage_label="生成视频号标题与运营体检...")
            titles_pkg = generate_viral_titles(topic, metric, keyword, ep_data=ep_data)
            out_dir = BUILDS_DIR / slug / "output"
            mp4_path = out_dir / f"{slug}.mp4"
            cov_path = out_dir / f"{slug}_cover_3x4.png"
            result = {
                "slug": slug,
                "title": topic,
                "mp4_url": f"/builds/{slug}/output/{slug}.mp4" if mp4_path.exists() else None,
                "cover_url": f"/builds/{slug}/output/{slug}_cover_3x4.png" if cov_path.exists() else None,
                "mp4_download_url": f"/api/download/{slug}/mp4" if mp4_path.exists() else None,
                "cover_download_url": f"/api/download/{slug}/cover" if cov_path.exists() else None,
                "selected_styles": {"skill_workflow": "hyperframes-4piece", "theme": style, "bg_motion": reg_q},
                **titles_pkg,
            }
            _update_job(
                job,
                status="done",
                stage="done",
                stage_label="HyperFrames 四件套一键成片已完成！",
                returncode=0,
                finished_at=time.strftime("%H:%M:%S"),
                result=result,
            )
        except Exception as exc:
            _append_log(job, f"\n[ERROR] {exc}\n")
            _update_job(job, status="error", stage="error", stage_label=f"出错：{exc}", returncode=-1, finished_at=time.strftime("%H:%M:%S"))

    threading.Thread(target=worker, daemon=True).start()
    return job


def list_models() -> dict:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    HERO_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    stages = [{"name": p.name, "size_kb": round(p.stat().st_size / 1024, 1)} for p in sorted(MODELS_DIR.glob("stage_*.glb"))]
    heroes = sorted(HERO_MODEL_DIR.glob("*.glb"), key=lambda x: x.stat().st_mtime, reverse=True)
    return {
        "stage_models": stages,
        "scene_models": stages,
        "hero_models": [{"name": p.name, "size_mb": round(p.stat().st_size / (1024 * 1024), 2)} for p in heroes],
        "active_hero": heroes[0].name if heroes else None,
    }


def list_bgm_files() -> list[dict]:
    BGM_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for p in sorted(BGM_DIR.iterdir()):
        if p.is_file() and p.suffix.lower() in BGM_EXTS:
            is_pref = bool(re.search(r"we.*never|初见", p.name, re.IGNORECASE))
            items.append({
                "name": p.name,
                "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                "preferred": is_pref,
            })
    items.sort(key=lambda x: (0 if x["preferred"] else 1, x["name"]))
    return items


def _update_job(job: dict, **kwargs) -> None:
    with JOBS_LOCK:
        job.update(kwargs)


def _append_log(job: dict, text: str) -> None:
    with JOBS_LOCK:
        job["logs"] += text


def start_oneclick_job(options: dict) -> dict:
    job_id = f"oneclick_{int(time.time() * 1000)}"
    job: dict = {
        "id": job_id,
        "slug": None,
        "status": "running",
        "stage": "horizon",
        "stage_label": "1. Horizon 智能选题中...",
        "started_at": time.strftime("%H:%M:%S"),
        "finished_at": None,
        "returncode": None,
        "selected_styles": {},
        "logs": "",
        "result": None,
    }
    with JOBS_LOCK:
        JOBS[job_id] = job

    def worker() -> None:
        try:
            mode = str(options.get("mode", "horizon"))
            voice = str(options.get("voice") or "zh-CN-YunxiNeural")
            skill_workflow = str(options.get("skill_workflow") or "").strip() if mode == "findskills" else ""
            topic: dict

            # Stage 1: Topic Selection
            if mode == "custom":
                custom_title = str(options.get("custom_topic") or "").strip()
                if not custom_title:
                    raise ValueError("请输入自定义主题")
                topic = {
                    "title": custom_title,
                    "metric": str(options.get("custom_metric") or "").strip(),
                    "keyword": custom_title[:6],
                    "summary": custom_title,
                }
                _append_log(job, f"[Stage 1] 使用自定义主题: {custom_title}\n")
            elif mode == "findskills":
                topic_id = str(options.get("topic_id") or "").strip()
                q = str(options.get("skill_query") or "").strip()
                need_live = bool(q) or topic_id.startswith("sk_")
                skill_page = int(options.get("skill_page") or 0)
                candidates = horizon_pipeline.fetch_findskills_candidates(
                    get_existing_rendered_slugs(), query=q, include_live=need_live, page=skill_page, limit=12
                )
                if topic_id:
                    topic = next((c for c in candidates if c["id"] == topic_id), candidates[0])
                else:
                    topic = candidates[0]
                raw_wf = str(options.get("skill_workflow") or "auto").strip()
                if raw_wf in ("", "auto"):
                    skill_workflow, wf_reason = horizon_pipeline.select_skill_workflow(topic)
                    wf_name = horizon_pipeline.SKILL_WORKFLOWS[skill_workflow]["name"]
                    _append_log(
                        job,
                        f"[Stage 1] Find-Skills 榜 #{topic.get('rank', '-')} 选中: {topic['title']} | 自适应工作流: {wf_name} ({wf_reason})\n",
                    )
                else:
                    skill_workflow = raw_wf
                    _append_log(
                        job,
                        f"[Stage 1] Find-Skills 榜 #{topic.get('rank', '-')} 选中: {topic['title']} | 手动工作流: {skill_workflow}\n",
                    )
            elif mode == "infogap":
                topic_id = str(options.get("topic_id") or "").strip()
                need_live = topic_id.startswith(("gh_", "hf_"))
                candidates = horizon_pipeline.fetch_awesome_infogap_candidates(
                    get_existing_rendered_slugs(), include_live=need_live
                )
                if topic_id:
                    topic = next((c for c in candidates if c["id"] == topic_id), candidates[0])
                else:
                    topic = candidates[0]
                _append_log(
                    job,
                    f"[Stage 1] Awesome 信息差选中: {topic['title']} ({topic.get('info_gap_angle', '')})\n",
                )
            else:
                candidates = horizon_pipeline.fetch_horizon_candidates(get_existing_rendered_slugs())
                topic_id = str(options.get("topic_id") or "").strip()
                if topic_id:
                    topic = next((c for c in candidates if c["id"] == topic_id), candidates[0])
                else:
                    topic = candidates[0]
                _append_log(
                    job,
                    f"[Stage 1] 雷达选中: {topic['title']} (评分 {topic.get('weighted_score', '-')})\n",
                )

            # Stage 2: Script Generation
            _update_job(job, stage="script", stage_label="2. 自动生成五幕脚本...")
            ep_data = horizon_pipeline.build_episode_json(
                topic, voice=voice, workflow=(skill_workflow or None)
            )
            slug = ep_data["slug"]
            EPISODES_DIR.mkdir(parents=True, exist_ok=True)
            ep_path = EPISODES_DIR / f"{slug}.json"
            ep_path.write_text(json.dumps(ep_data, ensure_ascii=False, indent=2), encoding="utf-8")
            _update_job(job, slug=slug)
            _append_log(job, f"[Stage 2] 已生成脚本: episodes/{slug}.json\n")

            # Stage 3: Anti-homogeneity selection preview
            _update_job(job, stage="select", stage_label="3. 反同质化智能选型...")
            resolved, report = motion_selector.select_for_episode(ep_data, force_auto=(not skill_workflow))
            styles = {
                "theme": resolved.get("theme"),
                "bg_motion": resolved.get("bg_motion"),
                "caption_style": resolved.get("caption_style"),
                "cover_style": resolved.get("cover_style"),
                "fx_preset": resolved.get("fx_preset"),
                "scene_3d_stage": resolved.get("scene_3d_stage"),
                "skill_workflow": ep_data.get("skill_workflow"),
                "s01": resolved.get("s01", {}).get("variant"),
                "s02": resolved.get("s02", {}).get("variant"),
                "s03": resolved.get("s03", {}).get("variant"),
                "s04": resolved.get("s04", {}).get("variant"),
                "s05": resolved.get("s05", {}).get("variant"),
                "canvas_anims": resolved.get("canvas_anims"),
                "beat_sync_hook": (resolved.get("anti_homogenization_plan") or {}).get("hook_archetype"),
            }
            _update_job(job, selected_styles=styles)
            _append_log(job, f"[Stage 3] 选定防重组合: {json.dumps(styles, ensure_ascii=False)}\n")
            for row in report:
                _append_log(job, f"   - {row['slot']}: {row['chosen']} ({row['reason']})\n")

            # Save resolved styles back? Keep "auto" in JSON? Actually pass --auto-select to video_factory
            # so video_factory records it cleanly in usage_history.json.
            # Stage 4: Render video & 3:4 cover
            speed = float(options.get("speed") or 1.0)
            bgm_arg = str(options.get("bgm") or "auto")
            bgm_mood = str(options.get("bgm_mood") or "tech_electro")
            bgm_vol = float(options.get("bgm_volume") if options.get("bgm_volume") is not None else 0.30)
            visual_mode = str(options.get("visual_mode") or "kinetic_2d")
            punch = str(options.get("punch") or "explosive")
            voice_mode = str(options.get("voice_mode") or "upgraded")
            _update_job(job, stage="render", stage_label=f"4. 渲染视频与封面（{visual_mode} / {punch} / {bgm_mood}）...")
            cmd = [
                sys.executable,
                str(VIDEO_FACTORY),
                str(ep_path),
            ]
            if not skill_workflow:
                cmd.append("--auto-select")
            cmd.extend([
                "--check",
                "--cover",
                "--render",
                "--visual-mode", visual_mode,
                "--punch", punch,
                "--voice-mode", voice_mode,
                "--bgm-mood", bgm_mood,
                "--speed", str(speed),
                "--bgm", bgm_arg,
                "--bgm-volume", str(bgm_vol),
            ])
            if options.get("scene_3d", options.get("prefer_3d")):
                cmd.append("--scene-3d")
            _append_log(job, f"[Stage 4] 执行: {' '.join(cmd)}\n")
            proc = subprocess.Popen(
                cmd,
                cwd=str(FACTORY_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                _append_log(job, line)
            proc.wait()
            if proc.returncode != 0:
                raise RuntimeError(f"渲染进程退出码异常: {proc.returncode}")

            # Stage 5: Generate viral titles & copy
            _update_job(job, stage="titles", stage_label="5. 生成爆款标题与标签...")
            titles_pkg = generate_viral_titles(
                ep_data["title"],
                str(topic.get("metric") or ""),
                str(topic.get("keyword") or ""),
                ep_data=ep_data,
            )
            out_dir = BUILDS_DIR / slug / "output"
            mp4_path = out_dir / f"{slug}.mp4"
            nobgm_path = out_dir / f"{slug}_nobgm.mp4"
            cover_path = out_dir / f"{slug}_cover_3x4.png"
            size_mb = round(mp4_path.stat().st_size / (1024 * 1024), 2) if mp4_path.exists() else 0

            bgm_meta = None
            tl_file = BUILDS_DIR / slug / "assets" / "audio" / "timeline_data.json"
            if tl_file.exists():
                try:
                    tl_d = json.loads(tl_file.read_text(encoding="utf-8"))
                    bgm_meta = {
                        "title": tl_d.get("bgm_title"),
                        "license": tl_d.get("bgm_license"),
                        "source": tl_d.get("bgm_source"),
                        "bpm": tl_d.get("bpm"),
                        "punch": tl_d.get("punch_level", punch),
                    }
                except Exception:
                    pass

            result = {
                "slug": slug,
                "title": ep_data["title"],
                "mp4_url": f"/builds/{slug}/output/{slug}.mp4" if mp4_path.exists() else None,
                "nobgm_url": f"/builds/{slug}/output/{slug}_nobgm.mp4" if nobgm_path.exists() else None,
                "cover_url": f"/builds/{slug}/output/{slug}_cover_3x4.png" if cover_path.exists() else None,
                "mp4_download_url": f"/api/download/{slug}/mp4" if mp4_path.exists() else None,
                "nobgm_download_url": f"/api/download/{slug}/nobgm" if nobgm_path.exists() else None,
                "cover_download_url": f"/api/download/{slug}/cover" if cover_path.exists() else None,
                "mp4_size_mb": size_mb,
                "bgm_meta": bgm_meta,
                "selected_styles": styles,
                **titles_pkg,
            }
            _update_job(
                job,
                status="done",
                stage="done",
                stage_label="全部完成，可直接下载与复制发布！",
                returncode=0,
                finished_at=time.strftime("%H:%M:%S"),
                result=result,
            )
        except Exception as exc:
            _append_log(job, f"\n[ERROR] {exc}\n")
            _update_job(
                job,
                status="error",
                stage="error",
                stage_label=f"出错：{exc}",
                returncode=-1,
                finished_at=time.strftime("%H:%M:%S"),
            )

    threading.Thread(target=worker, daemon=True).start()
    return job


def start_postprocess_job(slug: str, speed: float = 1.1, bgm: str = "auto", bgm_volume: float = 0.30) -> dict:
    ep_path = EPISODES_DIR / f"{slug}.json"
    if not ep_path.exists():
        raise FileNotFoundError(f"找不到 episodes/{slug}.json")
    job_id = f"post_{slug}_{int(time.time() * 1000)}"
    job: dict = {
        "id": job_id,
        "slug": slug,
        "status": "running",
        "stage": "render",
        "stage_label": f"正在母带处理：{speed}x 倍速 + {int(bgm_volume * 100)}% BGM...",
        "started_at": time.strftime("%H:%M:%S"),
        "finished_at": None,
        "returncode": None,
        "selected_styles": {},
        "logs": "",
        "result": None,
    }
    with JOBS_LOCK:
        JOBS[job_id] = job

    def worker() -> None:
        try:
            cmd = [
                sys.executable,
                str(VIDEO_FACTORY),
                str(ep_path),
                "--post-only",
                "--speed", str(speed),
                "--bgm", bgm,
                "--bgm-volume", str(bgm_volume),
            ]
            _append_log(job, f"> {' '.join(cmd)}\n")
            proc = subprocess.Popen(
                cmd,
                cwd=str(FACTORY_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                _append_log(job, line)
            proc.wait()
            if proc.returncode != 0:
                raise RuntimeError(f"后处理失败 (code {proc.returncode})")
            _update_job(
                job,
                status="done",
                stage="done",
                stage_label=f"已完成 {speed}x 加速与 BGM 混音",
                returncode=0,
                finished_at=time.strftime("%H:%M:%S"),
                result={
                    "slug": slug,
                    "mp4_url": f"/builds/{slug}/output/{slug}.mp4",
                    "mp4_download_url": f"/api/download/{slug}/mp4",
                },
            )
        except Exception as exc:
            _append_log(job, f"\n[ERROR] {exc}\n")
            _update_job(
                job,
                status="error",
                stage="error",
                stage_label=f"出错：{exc}",
                returncode=-1,
                finished_at=time.strftime("%H:%M:%S"),
            )

    threading.Thread(target=worker, daemon=True).start()
    return job


def start_restyle_cover_job(slug: str) -> dict:
    ep_path = EPISODES_DIR / f"{slug}.json"
    if not ep_path.exists():
        raise FileNotFoundError(f"找不到 episodes/{slug}.json")
    history = load_history()
    cur = next((h.get("cover_style") for h in reversed(history) if h.get("slug") == slug), None)
    if cur in COVER_STYLES:
        next_style = COVER_STYLES[(COVER_STYLES.index(cur) + 1) % len(COVER_STYLES)]
    else:
        next_style = COVER_STYLES[1]

    job_id = f"restyle_{slug}_{int(time.time() * 1000)}"
    job: dict = {
        "id": job_id,
        "slug": slug,
        "status": "running",
        "stage": "render",
        "stage_label": f"正在切换封面风格 → {next_style}...",
        "started_at": time.strftime("%H:%M:%S"),
        "finished_at": None,
        "returncode": None,
        "selected_styles": {"cover_style": next_style},
        "logs": "",
        "result": None,
    }
    with JOBS_LOCK:
        JOBS[job_id] = job

    def worker() -> None:
        try:
            cmd = [
                sys.executable,
                str(VIDEO_FACTORY),
                str(ep_path),
                "--reuse-audio",
                "--no-history",
                "--cover",
                "--cover-style",
                next_style,
            ]
            _append_log(job, f"> {' '.join(cmd)}\n")
            proc = subprocess.Popen(
                cmd,
                cwd=str(FACTORY_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                _append_log(job, line)
            proc.wait()
            if proc.returncode != 0:
                raise RuntimeError(f"封面渲染失败 (code {proc.returncode})")
            _update_job(
                job,
                status="done",
                stage="done",
                stage_label=f"封面已更新为 {next_style}",
                returncode=0,
                finished_at=time.strftime("%H:%M:%S"),
                result={
                    "slug": slug,
                    "cover_style": next_style,
                    "cover_url": f"/builds/{slug}/output/{slug}_cover_3x4.png",
                    "cover_download_url": f"/api/download/{slug}/cover",
                },
            )
        except Exception as exc:
            _append_log(job, f"\n[ERROR] {exc}\n")
            _update_job(
                job,
                status="error",
                stage="error",
                stage_label=f"出错：{exc}",
                returncode=-1,
                finished_at=time.strftime("%H:%M:%S"),
            )

    threading.Thread(target=worker, daemon=True).start()
    return job


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return

    def _cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Filename")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Access-Control-Max-Age", "600")

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self._cors_headers()
        self.end_headers()

    def send_json(self, payload: dict | list, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def read_body_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        return json.loads(raw)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            index_file = STUDIO_DIR / "index.html"
            if not index_file.exists():
                self.send_error(404, "studio/index.html not found")
                return
            body = index_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/health":
            self.send_json({
                "ok": True,
                "service": "ai-explainer-studio",
                "port": self.server.server_port,
                "ts": int(time.time()),
            })
            return

        if path == "/api/meta":
            self.send_json({"voices": VOICES, "cover_styles": COVER_STYLES})
            return

        if path == "/api/animations":
            try:
                import canvas_animations
                catalog = canvas_animations.ANIMATION_CATALOG
                intents = canvas_animations.INTENT_TO_ANIMATIONS
            except Exception:
                catalog, intents = {}, {}
            self.send_json({
                "canvas_count": len(catalog),
                "canvas_catalog": catalog,
                "intent_map": intents,
                "motion_profiles": motion_selector.DEFAULT_MOTION_POOL,
                "layout_archetypes": motion_selector.DEFAULT_LAYOUT_ARCHETYPES,
            })
            return

        if path == "/api/bgm":
            self.send_json({"files": list_bgm_files()})
            return

        if path == "/api/bgm/ledger":
            self.send_json(bgm_collector.get_bgm_library())
            return

        if path.startswith("/assets/bgm/"):
            rel = urllib.parse.unquote(path[len("/assets/bgm/"):])
            target = (BGM_DIR / rel).resolve()
            if not str(target).startswith(str(BGM_DIR.resolve())) or not target.is_file():
                self.send_error(404, "BGM file not found")
                return
            ctype, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype or "audio/mpeg")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-store")
            self._cors_headers()
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/models":
            self.send_json(list_models())
            return

        if path == "/api/channels/profile":
            self.send_json(channels_ops.load_profile())
            return

        if path == "/api/hf-suite/status":
            self.send_json(get_hf_suite_status())
            return

        if path == "/api/hf-suite/workflows":
            self.send_json({
                "styles": list(hf_suite_workflow.STYLE_TEMPLATES.values()),
                "status": get_hf_suite_status(),
                "ref_videos": list_ref_videos(),
            })
            return

        if path == "/api/hf-suite/topics":
            qs = urllib.parse.parse_qs(parsed.query)
            source = (qs.get("source", ["all"])[0] or "all").strip()
            live = qs.get("live", ["0"])[0] != "0"
            topics = fetch_hf_suite_topics(source=source, include_live=live)
            self.send_json({
                "topics": topics,
                "source": source,
                "status": get_hf_suite_status(),
                "ref_videos": list_ref_videos(),
            })
            return

        if path == "/api/hf-suite/catalog":
            qs = urllib.parse.parse_qs(parsed.query)
            q = (qs.get("q", [""])[0] or "").strip()
            if not q:
                self.send_json({"error": "请提供英文检索词 q，例如 ?q=glitch"}, 400)
                return
            try:
                res = subprocess.run(
                    ["node", str(HF_CLI), "catalog", "--query", q, "--json"],
                    cwd=str(FACTORY_ROOT),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=8,
                )
                if res.returncode != 0:
                    self.send_json({"error": (res.stderr or res.stdout or "catalog failed")[:400]}, 500)
                    return
                self.send_json(json.loads(res.stdout))
            except Exception as exc:
                self.send_json({"error": str(exc)}, 500)
            return

        if path == "/api/findskills/topics":
            qs = urllib.parse.parse_qs(parsed.query)
            q = (qs.get("q", [""])[0] or "").strip()
            live = qs.get("live", ["0"])[0] != "0"
            try:
                page = max(0, int(qs.get("page", ["0"])[0] or "0"))
            except ValueError:
                page = 0
            try:
                limit = min(12, max(4, int(qs.get("limit", ["8"])[0] or "8")))
            except ValueError:
                limit = 8
            topics = horizon_pipeline.fetch_findskills_candidates(
                get_existing_rendered_slugs(), query=q, include_live=live, page=page, limit=limit
            )
            live_count = sum(1 for t in topics if t.get("source") == "GitHub Skills")
            self.send_json({
                "topics": topics,
                "workflows": list(horizon_pipeline.SKILL_WORKFLOWS.values()),
                "page": page,
                "total_pool": len(horizon_pipeline.FIND_SKILLS_POOL),
                "live_count": live_count,
            })
            return

        if path == "/api/horizon/topics":
            qs = urllib.parse.parse_qs(parsed.query)
            live = qs.get("live", ["1"])[0] != "0"
            topics = horizon_pipeline.fetch_horizon_candidates(
                get_existing_rendered_slugs(), include_live=live
            )
            self.send_json({"topics": topics})
            return

        if path == "/api/infogap/topics":
            qs = urllib.parse.parse_qs(parsed.query)
            live = qs.get("live", ["1"])[0] != "0"
            topics = horizon_pipeline.fetch_awesome_infogap_candidates(
                get_existing_rendered_slugs(), include_live=live
            )
            sources = channels_ops.load_profile().get("awesome_info_gap", {}).get("first_hand_sources", [])
            self.send_json({"topics": topics, "sources": sources})
            return

        if path == "/api/episodes":
            history = load_history()
            history_map = {item["slug"]: item for item in history if "slug" in item}
            items = [
                get_episode_meta(p, history_map)
                for p in sorted(EPISODES_DIR.glob("*.json"))
            ]
            # Sort rendered first
            items.sort(key=lambda x: (0 if x["has_mp4"] else 1, x["slug"]))
            self.send_json({"episodes": items, "history": history})
            return

        if path.startswith("/api/episodes/"):
            slug = path.replace("/api/episodes/", "").strip("/")
            ep_path = EPISODES_DIR / f"{slug}.json"
            if not ep_path.exists():
                self.send_json({"error": "Episode not found"}, 404)
                return
            data = json.loads(ep_path.read_text(encoding="utf-8"))
            titles_pkg = generate_viral_titles(data.get("title", slug), "", "", ep_data=data)
            history = load_history()
            hist = next((h for h in reversed(history) if h.get("slug") == slug), None)
            self.send_json({"episode": data, "history": hist, **titles_pkg})
            return

        if path.startswith("/api/download/"):
            parts = [p for p in path.split("/") if p]
            # /api/download/<slug>/<kind>
            if len(parts) != 4:
                self.send_error(400, "Invalid download path")
                return
            slug, kind = parts[2], parts[3]
            if not re.match(r"^[a-zA-Z0-9_-]+$", slug):
                self.send_error(400, "Invalid slug")
                return
            out_dir = (BUILDS_DIR / slug / "output").resolve()
            if kind == "mp4":
                target = out_dir / f"{slug}.mp4"
                ctype = "video/mp4"
            elif kind == "nobgm":
                target = out_dir / f"{slug}_nobgm.mp4"
                ctype = "video/mp4"
            elif kind == "cover":
                c34 = out_dir / f"{slug}_cover_3x4.png"
                c916 = out_dir / f"{slug}_cover_9x16.png"
                target = c34 if c34.exists() else c916
                ctype = "image/png"
            else:
                self.send_error(400, "Unknown kind")
                return
            if not target.is_file():
                self.send_error(404, "File not found")
                return
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Disposition", f'attachment; filename="{target.name}"')
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self._cors_headers()
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/jobs":
            with JOBS_LOCK:
                jobs_list = sorted(JOBS.values(), key=lambda x: x["id"], reverse=True)[:10]
            self.send_json({"jobs": jobs_list})
            return

        if path.startswith("/builds/"):
            rel = path[len("/builds/"):]
            target = (BUILDS_DIR / rel).resolve()
            if not str(target).startswith(str(BUILDS_DIR.resolve())) or not target.is_file():
                self.send_error(404, "File not found")
                return
            ctype, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self._cors_headers()
            self.end_headers()
            self.wfile.write(data)
            return

        self.send_error(404, "Not found")

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/hf-suite/upload-ref":
            try:
                raw_name = urllib.parse.unquote(self.headers.get("X-Filename", "ref.mp4"))
                safe_name = re.sub(r'[\\/:*?"<>|]+', "_", pathlib.Path(raw_name).name).strip()
                ext = pathlib.Path(safe_name).suffix.lower()
                if ext not in (".mp4", ".mov", ".webm"):
                    self.send_json({"error": "仅支持 .mp4 / .mov / .webm 参考视频"}, 400)
                    return
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 100 * 1024 * 1024:
                    self.send_json({"error": "视频为空或超过 100MB"}, 400)
                    return
                data = self.rfile.read(length)
                REF_VIDEO_DIR.mkdir(parents=True, exist_ok=True)
                (REF_VIDEO_DIR / safe_name).write_bytes(data)
                self.send_json({"ok": True, "name": safe_name, "ref_videos": list_ref_videos()})
            except Exception as exc:
                self.send_json({"error": str(exc)}, 400)
            return

        if path == "/api/hf-suite/run":
            try:
                body = self.read_body_json()
                job = start_hf_suite_job(body)
                self.send_json({"ok": True, "job": job})
            except Exception as exc:
                self.send_json({"error": str(exc)}, 400)
            return

        if path == "/api/oneclick":
            try:
                body = self.read_body_json()
                job = start_oneclick_job(body)
                self.send_json({"ok": True, "job": job})
            except Exception as exc:
                self.send_json({"error": str(exc)}, 400)
            return

        if path == "/api/restyle-cover":
            try:
                body = self.read_body_json()
                slug = str(body.get("slug") or "").strip()
                job = start_restyle_cover_job(slug)
                self.send_json({"ok": True, "job": job})
            except Exception as exc:
                self.send_json({"error": str(exc)}, 400)
            return

        if path == "/api/postprocess":
            try:
                body = self.read_body_json()
                slug = str(body.get("slug") or "").strip()
                speed = float(body.get("speed") or 1.1)
                bgm = str(body.get("bgm") or "auto")
                bgm_vol = float(body.get("bgm_volume") if body.get("bgm_volume") is not None else 0.30)
                job = start_postprocess_job(slug, speed=speed, bgm=bgm, bgm_volume=bgm_vol)
                self.send_json({"ok": True, "job": job})
            except Exception as exc:
                self.send_json({"error": str(exc)}, 400)
            return

        if path == "/api/bgm/collect":
            try:
                body = self.read_body_json()
                mood = str(body.get("mood") or "tech_electro").strip()
                source = str(body.get("source") or "auto").strip()
                allow_online = bool(body.get("allow_online", True))
                entry = bgm_collector.collect_bgm(
                    mood=mood,
                    min_dur_sec=38.0,
                    allow_online=allow_online,
                    prefer_fresh=True,
                    source=source,
                    fast_ui=True,
                )
                lp = pathlib.Path(entry.get("local_path", ""))
                preview_url = None
                if lp.is_file():
                    try:
                        rel = lp.resolve().relative_to(BGM_DIR.resolve()).as_posix()
                        preview_url = "/assets/bgm/" + "/".join(urllib.parse.quote(seg) for seg in rel.split("/"))
                    except Exception:
                        preview_url = None
                self.send_json({"ok": True, "track": {**entry, "url": preview_url}})
            except Exception as exc:
                self.send_json({"error": str(exc)}, 500)
            return

        if path == "/api/bgm/upload":
            try:
                raw_name = urllib.parse.unquote(self.headers.get("X-Filename", "bgm.mp3"))
                safe_name = re.sub(r'[\\/:*?"<>|]+', "_", pathlib.Path(raw_name).name).strip()
                if not safe_name:
                    safe_name = f"bgm_{int(time.time())}.mp3"
                ext = pathlib.Path(safe_name).suffix.lower()
                if ext not in BGM_EXTS:
                    self.send_json({"error": f"不支持的音频格式: {ext}"}, 400)
                    return
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 50 * 1024 * 1024:
                    self.send_json({"error": "音频文件为空或超过 50MB"}, 400)
                    return
                data = self.rfile.read(length)
                BGM_DIR.mkdir(parents=True, exist_ok=True)
                dst = BGM_DIR / safe_name
                dst.write_bytes(data)
                self.send_json({"ok": True, "name": safe_name, "files": list_bgm_files()})
            except Exception as exc:
                self.send_json({"error": str(exc)}, 400)
            return

        if path == "/api/model/upload":
            try:
                raw_name = urllib.parse.unquote(self.headers.get("X-Filename", "tripo_hero.glb"))
                safe_name = re.sub(r'[\\/:*?"<>|]+', "_", pathlib.Path(raw_name).name).strip()
                if not safe_name.lower().endswith(".glb"):
                    self.send_json({"error": "仅支持 .glb 3D 模型文件"}, 400)
                    return
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 80 * 1024 * 1024:
                    self.send_json({"error": "模型文件为空或超过 80MB"}, 400)
                    return
                data = self.rfile.read(length)
                HERO_MODEL_DIR.mkdir(parents=True, exist_ok=True)
                (HERO_MODEL_DIR / safe_name).write_bytes(data)
                self.send_json({"ok": True, "name": safe_name, **list_models()})
            except Exception as exc:
                self.send_json({"error": str(exc)}, 400)
            return

        if path == "/api/generate-titles":
            try:
                body = self.read_body_json()
                res = generate_viral_titles(
                    str(body.get("topic", "")),
                    str(body.get("metric", "")),
                    str(body.get("keyword", "")),
                )
                self.send_json(res)
            except Exception as exc:
                self.send_json({"error": str(exc)}, 400)
            return

        if path == "/api/episodes":
            try:
                data = self.read_body_json()
                slug = str(data.get("slug", "")).strip()
                if not slug or not re.match(r"^[a-zA-Z0-9_-]+$", slug):
                    self.send_json({"error": "无效的 slug"}, 400)
                    return
                raw_text = json.dumps(data, ensure_ascii=False, indent=2)
                if not check_no_horizon(raw_text):
                    self.send_json({"error": "检测到违禁词 Horizon，已拦截。"}, 400)
                    return
                EPISODES_DIR.mkdir(parents=True, exist_ok=True)
                (EPISODES_DIR / f"{slug}.json").write_text(raw_text, encoding="utf-8")
                self.send_json({"ok": True, "slug": slug})
            except Exception as exc:
                self.send_json({"error": str(exc)}, 400)
            return

        self.send_error(404, "Not found")


class StudioServer(ThreadingHTTPServer):
    allow_reuse_address = True


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Explainer Factory One-Click Studio Server")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = StudioServer(("127.0.0.1", args.port), StudioHandler)
    print(f"AI Explainer One-Click Studio running at http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
