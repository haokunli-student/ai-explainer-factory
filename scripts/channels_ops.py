#!/usr/bin/env python3
"""WeChat Channels ops, Easel Quality Gate / Hook / SEO, and ViMax pacing helper.

Zero third-party dependencies (stdlib only) and zero extra LLM tokens.
Extracts structured workflows from:
  - ZJU-REAL/Easel (skill-channels-upload, skill-hook-generator, skill-quality-gate, skill-seo-quality)
  - HKUDS/ViMax (5-act storyboard pacing & visual continuity checks)
  - Awesome 信息差 / Awesome-AI-Sources (first-hand info-gap angles)

Standalone usage:
  python scripts/channels_ops.py episodes/<slug>.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re

FACTORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
PROFILE_PATH = FACTORY_ROOT / "config" / "channels_profile.json"

DEFAULT_PROFILE: dict = {
    "account": {
        "platform": "weixin-channels",
        "niche": "AI 硬核科普短视频",
        "short_title_max_chars": 22,
        "hook_line_max_chars": 40,
        "aspect_video": "9:16",
        "aspect_cover": "3:4",
        "target_speed": 1.1,
        "target_duration_sec": [35, 68],
    },
    "easel_compliance": {
        "forbidden_terms": ["horizon"],
        "absolute_risk_words": [
            {"word": "最", "suggest": "更/极"},
            {"word": "全网之最", "suggest": "行业前列"},
            {"word": "唯一", "suggest": "少见/代表性"},
            {"word": "第一", "suggest": "领先/头部"},
            {"word": "顶级", "suggest": "高阶/旗舰"},
            {"word": "绝对有效", "suggest": "实测有效"},
            {"word": "没有之一", "suggest": "极具代表性"},
            {"word": "无人能比", "suggest": "表现突出"},
            {"word": "根治", "suggest": "显著改善"},
            {"word": "保证", "suggest": "大概率/实测"},
        ],
        "medical_risk_words": ["治愈", "根治", "药效", "处方"],
    },
    "easel_seo": {
        "core_hashtags": ["#AI科普", "#人工智能", "#硬核科技", "#大模型", "#前沿技术"],
        "search_boost_suffixes": ["原理解析", "一分钟看懂", "实测对比", "底层逻辑"],
        "rules": {
            "keyword_front_chars": 12,
            "require_keyword_in_cover": True,
            "hashtag_range": [3, 5],
        },
    },
    "vimax_pacing": {
        "acts": ["s01_hook", "s02_pain", "s03_mech", "s04_compare", "s05_takeaway"],
        "hook_max_chars": 48,
        "max_narration_chars_per_scene": 115,
        "require_distinct_variants": True,
    },
    "awesome_info_gap": {
        "angles": [],
        "first_hand_sources": [],
    },
}


def load_profile(path: pathlib.Path = PROFILE_PATH) -> dict:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return DEFAULT_PROFILE


def _clean_text(text: str) -> str:
    return re.sub(r"horizon", "", str(text or ""), flags=re.IGNORECASE).strip()


def social_char_count(text: str) -> int:
    """Deterministic Easel-style social count (CJK=1, ASCII word/number=1, non-space punct=1)."""
    s = str(text or "").strip()
    if not s:
        return 0
    # Match CJK chars, ASCII words/numbers, or visible non-whitespace punctuation
    tokens = re.findall(r"[\u4e00-\u9fff]|[A-Za-z0-9]+(?:[.%×x+-][A-Za-z0-9]+)*|[^\s\u4e00-\u9fffA-Za-z0-9]", s)
    return len(tokens)


def _clamp_short_title(text: str, limit: int = 22) -> str:
    s = re.sub(r"\s+", "", _clean_text(text))
    if len(s) <= limit:
        return s
    # Trim gently at limit while dropping trailing dangling punctuation
    return s[:limit].rstrip("，、：；·—-")


def _infer_keyword_and_metric(topic: str, ep_data: dict | None, keyword: str, key_metric: str) -> tuple[str, str]:
    kw = _clean_text(keyword)
    met = _clean_text(key_metric)
    if not kw and ep_data:
        cov = ep_data.get("cover_3x4") or ep_data.get("cover_9x16") or {}
        kw = _clean_text(cov.get("line1_accent") or ep_data.get("s03", {}).get("core_label") or "")
    if not kw:
        clean_t = _clean_text(topic)
        # Prefer part before colon/punctuation, capped to 6 chars
        kw = re.split(r"[：:？?！!，,｜|]", clean_t)[0][:6].strip() or "AI新突破"
    kw = kw[:8]

    if not met and ep_data:
        cov = ep_data.get("cover_3x4") or ep_data.get("cover_9x16") or {}
        chips = cov.get("chips") or []
        if chips and isinstance(chips[0], list) and len(chips[0]) == 2:
            met = f"{chips[0][0]}{chips[0][1]}"
        elif ep_data.get("s04", {}).get("banner_val"):
            met = str(ep_data["s04"]["banner_val"])
    if not met:
        met = "效率提升3倍"
    met = met[:10]
    return kw, met


def _flatten_episode_text(ep_data: dict | None) -> tuple[str, str, str]:
    """Return (narration_text, cover_text, full_text)."""
    if not ep_data:
        return "", "", ""
    narr_parts = []
    for k in ("s01", "s02", "s03", "s04", "s05"):
        sc = ep_data.get(k) or {}
        if sc.get("narration"):
            narr_parts.append(str(sc["narration"]))
    cov = ep_data.get("cover_3x4") or ep_data.get("cover_9x16") or {}
    cov_text = " ".join(str(v) for v in cov.values() if isinstance(v, (str, int, float)))
    full_text = json.dumps(ep_data, ensure_ascii=False)
    return " ".join(narr_parts), cov_text, full_text


def _audit_quality_gate(
    profile: dict,
    titles: list[dict],
    ep_data: dict | None,
    raw_topic: str,
) -> dict:
    comp = profile.get("easel_compliance", {})
    max_len = int(profile.get("account", {}).get("short_title_max_chars", 22))
    forbidden = [str(w).lower() for w in comp.get("forbidden_terms", ["horizon"])]
    abs_words = comp.get("absolute_risk_words", [])
    med_words = comp.get("medical_risk_words", [])

    narr_text, cov_text, full_text = _flatten_episode_text(ep_data)
    scan_text = " ".join([raw_topic, narr_text, cov_text, " ".join(t["text"] for t in titles)])
    issues: list[dict] = []
    passed: list[str] = []

    # 1. Forbidden brand/internal terms
    lower_all = (full_text + " " + scan_text).lower()
    found_forbidden = [w for w in forbidden if w and w in lower_all]
    if found_forbidden:
        issues.append({
            "type": "forbidden_term",
            "severity": "high",
            "text": ", ".join(found_forbidden),
            "reason": "检测到禁用词，严禁出现在视频、字幕或封面中",
            "suggestion": "立即删除或替换为中性科普表述",
        })
    else:
        passed.append("零禁用词（已清零内部词）")

    # 2. Absolute / exaggerated words (avoid false positive on common '最后'/'最新'/'最终')
    safe_abs_exceptions = {"最": ["最后", "最新", "最终", "最近", "最大", "最小", "最多", "最少", "最初"]}
    hit_abs = []
    for item in abs_words:
        w = item.get("word", "")
        if not w or w not in scan_text:
            continue
        if w in safe_abs_exceptions:
            masked = scan_text
            for exc in safe_abs_exceptions[w]:
                masked = masked.replace(exc, "")
            if w not in masked:
                continue
        hit_abs.append(item)
    if hit_abs:
        for item in hit_abs[:3]:
            issues.append({
                "type": "absolute_word",
                "severity": "medium",
                "text": item["word"],
                "reason": "易触发视频号绝对化用语审核提示",
                "suggestion": f"建议改为「{item.get('suggest', '更稳妥表述')}」",
            })
    else:
        passed.append("无高风险绝对化用语")

    # 3. Medical risk words
    hit_med = [w for w in med_words if w and w in scan_text]
    if hit_med:
        issues.append({
            "type": "medical_term",
            "severity": "medium",
            "text": ", ".join(hit_med),
            "reason": "非医疗内容应避免医疗词汇",
            "suggestion": "改用技术指标或效果描述",
        })
    else:
        passed.append("无医疗敏感词")

    # 4. Short title length check
    over_titles = [t for t in titles if len(t["text"]) > max_len]
    if over_titles:
        issues.append({
            "type": "title_length",
            "severity": "low",
            "text": f"{len(over_titles)} 条超 {max_len} 字",
            "reason": "视频号短标题建议 ≤22 字以防折叠",
            "suggestion": "精简副词并保留核心关键词",
        })
    else:
        passed.append(f"全部短标题 ≤{max_len} 字")

    # 5. Format spec confirmation
    acct = profile.get("account", {})
    passed.append(f"格式规范：{acct.get('aspect_video', '9:16')} 成片 / {acct.get('aspect_cover', '3:4')} 封面")

    has_high = any(i["severity"] == "high" for i in issues)
    has_med = any(i["severity"] == "medium" for i in issues)
    if has_high:
        verdict, risk_level = "❌ 阻塞", "high"
    elif has_med or issues:
        verdict, risk_level = "⚠️ 需微调", "medium"
    else:
        verdict, risk_level = "✅ 可发布", "low"

    return {
        "verdict": verdict,
        "risk_level": risk_level,
        "issues": issues,
        "passed": passed,
    }


def _audit_seo(
    profile: dict,
    titles: list[dict],
    keyword: str,
    hashtags: list[str],
    ep_data: dict | None,
) -> dict:
    rules = profile.get("easel_seo", {}).get("rules", {})
    front_chars = int(rules.get("keyword_front_chars", 12))
    tag_min, tag_max = rules.get("hashtag_range", [3, 5])
    narr_text, cov_text, _ = _flatten_episode_text(ep_data)

    checks: list[dict] = []
    top_fixes: list[str] = []

    kw_lower = keyword.lower()
    front_hits = sum(1 for t in titles if kw_lower in t["text"][:front_chars].lower())
    if front_hits >= 3:
        checks.append({"item": "标题关键词前置", "status": "✅", "note": f"{front_hits}/{len(titles)} 条前 {front_chars} 字命中「{keyword}」"})
    else:
        checks.append({"item": "标题关键词前置", "status": "⚠️", "note": f"仅 {front_hits}/{len(titles)} 条前置命中"})
        top_fixes.append(f"把核心搜索词「{keyword}」尽量放到标题前 {front_chars} 字")

    if ep_data:
        cov_hit = kw_lower in cov_text.lower() or kw_lower[:2] in cov_text.lower()
        checks.append({
            "item": "封面 OCR 关键词",
            "status": "✅" if cov_hit else "⚠️",
            "note": f"封面文案{'已包含' if cov_hit else '缺少'}「{keyword}」相关词",
        })
        if not cov_hit:
            top_fixes.append(f"在 3:4 封面大字中补充「{keyword}」便于微信搜一搜 OCR 索引")

        narr_hit = kw_lower in narr_text.lower() or kw_lower[:2] in narr_text.lower()
        checks.append({
            "item": "字幕/旁白词命中",
            "status": "✅" if narr_hit else "⚠️",
            "note": f"旁白脚本{'已命中' if narr_hit else '未命中'}核心词",
        })
        if not narr_hit:
            top_fixes.append(f"在 s01 开场旁白补入「{keyword}」强化搜索匹配")

    tag_ok = tag_min <= len(hashtags) <= tag_max
    checks.append({
        "item": "搜索话题标签数量",
        "status": "✅" if tag_ok else "⚠️",
        "note": f"当前 {len(hashtags)} 个（推荐 {tag_min}-{tag_max} 个）",
    })
    if not tag_ok:
        top_fixes.append(f"将话题标签控制在 {tag_min}-{tag_max} 个精准词")

    score = "✅ 优秀" if all(c["status"] == "✅" for c in checks) else "⚠️ 可优化"
    return {"score": score, "checks": checks, "top_fixes": top_fixes[:3]}


def _audit_vimax_pacing(profile: dict, ep_data: dict | None) -> dict:
    vp = profile.get("vimax_pacing", {})
    hook_max = int(vp.get("hook_max_chars", 48))
    scene_max = int(vp.get("max_narration_chars_per_scene", 115))
    if not ep_data:
        return {"score": "✅ 紧凑", "notes": ["未提供脚本明细，跳过五幕节拍体检"]}

    notes: list[str] = []
    warnings = 0
    scene_keys = ["s01", "s02", "s03", "s04", "s05"]
    missing = [k for k in scene_keys if k not in ep_data]
    if missing:
        warnings += 1
        notes.append(f"缺少分幕：{', '.join(missing)}")
    else:
        notes.append("五幕分镜结构完整（Hook → 痛点 → 机制 → 对比 → 总结）")

    s01_len = len(str((ep_data.get("s01") or {}).get("narration", "")))
    if s01_len > hook_max:
        warnings += 1
        notes.append(f"s01 钩子偏长（{s01_len} 字 > 建议 {hook_max} 字），前 3-5 秒节奏可能拖慢")
    else:
        notes.append(f"s01 黄金开头紧凑（{s01_len} 字 ≤ {hook_max} 字）")

    over_scenes = []
    variants = []
    for k in scene_keys:
        sc = ep_data.get(k) or {}
        ln = len(str(sc.get("narration", "")))
        if ln > scene_max:
            over_scenes.append(f"{k}({ln}字)")
        v = sc.get("variant")
        if v and v != "auto":
            variants.append(v)

    if over_scenes:
        warnings += 1
        notes.append(f"单幕旁白偏长：{', '.join(over_scenes)}（建议 ≤{scene_max} 字）")
    else:
        notes.append(f"全部单幕时长可控（≤{scene_max} 字/幕）")

    if vp.get("require_distinct_variants", True) and variants:
        if len(variants) != len(set(variants)):
            warnings += 1
            notes.append("存在重复镜头动效变体，建议启用防重轮换")
        else:
            notes.append("五幕视觉动效各不相同（无同质化镜头）")

    return {"score": "✅ 紧凑" if warnings == 0 else "⚠️ 偏长", "notes": notes}


def generate_channels_pack(
    topic: str,
    ep_data: dict | None = None,
    key_metric: str = "",
    keyword: str = "",
) -> dict:
    profile = load_profile()
    clean_topic = _clean_text(topic or (ep_data or {}).get("title") or "AI新突破")
    max_len = int(profile.get("account", {}).get("short_title_max_chars", 22))
    hook_limit = int(profile.get("account", {}).get("hook_line_max_chars", 40))

    kw, met = _infer_keyword_and_metric(clean_topic, ep_data, keyword, key_metric)
    # Remove spaces inside short keyword for tight WeChat Channels titles
    kw_tight = kw.replace(" ", "")
    met_tight = met.replace(" ", "")

    data_title = (
        f"{met_tight}实测解析，到底强在哪？"
        if kw_tight.lower() in met_tight.lower()
        else f"{kw_tight}实测{met_tight}，到底强在哪？"
    )
    raw_titles = [
        ("反常识", f"{kw_tight}：别再硬堆算力了，秘诀就3步"),
        ("数据冲击", data_title),
        ("悬念提问", f"{kw_tight}凭什么火？底层逻辑讲透"),
        ("痛点直击", f"{kw_tight}怎么打破卡死瓶颈？一分钟看懂"),
        ("趋势拆解", f"{kw_tight}原理解析：普通人也能听懂"),
    ]
    titles = []
    for hook_name, raw_t in raw_titles:
        txt = _clamp_short_title(raw_t, limit=max_len)
        titles.append({
            "hook": hook_name,
            "text": txt,
            "chars": len(txt),
            "within_limit": len(txt) <= max_len,
        })

    # Easel 6-formula Hook variants (line1 has NO question mark, each <= 40 social chars)
    raw_hooks = [
        ("数字领衔", f"不用死堆算力，{kw}直接跑出{met}。", "很多人以为靠烧钱，其实底层换了打法。"),
        ("逆向认知", f"大家都在卷参数，{kw}却在反着做减法。", "越懂取舍的架构，跑起来反而又快又稳。"),
        ("痛点直击", f"以前一跑长任务就卡死，硬件根本扛不住。", f"拆开{kw}才发现，瓶颈其实早就能绕开。"),
        ("权威借势", f"今年一线 AI 团队都在盯{kw}这条新曲线。", "不是跟风炒概念，实测数据已经摆在那。"),
        ("自我坦白", f"刚开始看{kw}论文，我也被一堆公式劝退。", "画成五幕动态拆解后，一分钟彻底看懂。"),
        ("未来冲击", f"照{kw}这个演化速度，旧方案很快会被淘汰。", "现在看懂底层逻辑，比追十条新闻管用。"),
    ]
    hooks_6 = []
    for formula, l1, l2 in raw_hooks:
        l1_clean = _clean_text(l1).replace("？", "。").replace("?", ".")
        l2_clean = _clean_text(l2)
        hooks_6.append({
            "formula": formula,
            "line1": l1_clean,
            "line2": l2_clean,
            "chars_ok": social_char_count(l1_clean) <= hook_limit and social_char_count(l2_clean) <= hook_limit,
        })

    cover_lines = [
        {"style": "数字对比型", "line1": kw, "line2": "底层原理解密", "line3": met},
        {"style": "悬念痛点型", "line1": f"都在聊{kw}？", "line2": "打破旧瓶颈", "line3": "一分钟看懂"},
        {"style": "硬核趋势型", "line1": "AI 硬核科普", "line2": kw, "line3": f"实测：{met}"},
    ]

    # Build 5 focused WeChat Search SEO hashtags
    kw_tag = f"#{kw_tight}"
    seo_tags = [kw_tag]
    for t in profile.get("easel_seo", {}).get("core_hashtags", []):
        if t not in seo_tags and len(seo_tags) < 5:
            seo_tags.append(t)
    hashtags_str = " ".join(seo_tags[:5])

    # Ready-to-paste WeChat Channels description
    lead_hook = hooks_6[0]["line1"]
    takeaway = _clean_text(
        (ep_data or {}).get("s04", {}).get("banner_title")
        or f"{kw}的核心亮点是{met}，用更少资源跑出稳定效果。"
    )
    channels_desc = (
        f"{lead_hook}\n"
        f"核心拆解：{takeaway}\n"
        f"想看哪项硬核 AI 原理？评论区留言，下期拆给你看。\n"
        f"{hashtags_str}"
    )

    quality_gate = _audit_quality_gate(profile, titles, ep_data, clean_topic)
    seo_audit = _audit_seo(profile, titles, kw, seo_tags[:5], ep_data)
    pacing_check = _audit_vimax_pacing(profile, ep_data)

    return {
        "keyword": kw,
        "metric": met,
        "titles": titles,
        "cover_lines": cover_lines,
        "hashtags": hashtags_str,
        "hooks_6": hooks_6,
        "channels_desc": channels_desc,
        "quality_gate": quality_gate,
        "seo_audit": seo_audit,
        "pacing_check": pacing_check,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run WeChat Channels ops audit & copy pack for an episode JSON")
    parser.add_argument("episode", help="Path to episodes/<slug>.json")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print raw JSON output")
    args = parser.parse_args()

    ep_path = pathlib.Path(args.episode)
    ep_data = json.loads(ep_path.read_text(encoding="utf-8"))
    pack = generate_channels_pack(ep_data.get("title", ep_path.stem), ep_data=ep_data)

    if args.as_json:
        print(json.dumps(pack, ensure_ascii=False, indent=2))
        return

    print(f"[OPS] {ep_data.get('slug', ep_path.stem)} | 关键词={pack['keyword']} | 指标={pack['metric']}")
    print(f"  合规门禁 (Easel): {pack['quality_gate']['verdict']} (risk={pack['quality_gate']['risk_level']})")
    print(f"  搜一搜SEO (Easel): {pack['seo_audit']['score']}")
    print(f"  五幕节拍 (ViMax): {pack['pacing_check']['score']}")
    print("  短标题 (<=22字):")
    for t in pack["titles"]:
        print(f"    - [{t['hook']}] ({t['chars']}字) {t['text']}")
    print(f"  6大黄金钩子 (Easel): {len(pack['hooks_6'])} 条")
    print(f"  话题标签: {pack['hashtags']}")


if __name__ == "__main__":
    main()
