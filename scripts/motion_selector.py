#!/usr/bin/env python3
"""Semantic + anti-homogeneity motion & theme selector for ai-explainer-factory.

Scores each color theme, background motion FX, scene visual variant, and caption
animation against the episode's actual topic/narration keywords, then applies
recency penalties from state/usage_history.json so consecutive videos never feel
repetitive or templated.

Standalone preview:
  python scripts/motion_selector.py episodes/<slug>.json [--force]
"""

from __future__ import annotations

import argparse
import copy
import json
import pathlib

FACTORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_HISTORY = FACTORY_ROOT / "state" / "usage_history.json"

# Recency penalties: last episode (-4.0), 2 back (-2.0), 3 back (-1.0)
RECENCY_PENALTIES = [4.0, 2.0, 1.0]

RULES: dict[str, dict[str, tuple[float, list[str]]]] = {
    "theme": {
        "cyber_cyan": (1.0, ["moe", "稀疏", "参数", "算力", "多模态", "astra", "数据", "推理", "芯片"]),
        "violet_pulse": (1.0, ["宪法", "护栏", "安全", "opus", "claude", "伦理", "审查", "隐私", "对齐"]),
        "amber_forge": (1.0, ["漏洞", "攻防", "cyber", "蜂群", "agent", "防御", "沙箱", "终端", "黑客"]),
        "emerald_matrix": (1.0, ["本地", "端侧", "消费级", "量化", "显卡", "压缩", "省电", "部署", "30b", "节能", "轻量"]),
        "crimson_pulse": (1.0, ["警告", "危机", "越狱", "失控", "红线", "攻击", "封锁", "风险", "拦截", "爆发"]),
        "cobalt_aurora": (1.0, ["未来", "开源", "生态", "协作", "星环", "世界模型", "宇宙", "云端", "内存", "显存"]),
        "editorial_obsidian": (1.18, ["真相", "拆解", "原理", "思考", "慢思考", "哲学", "逻辑", "拐点", "深度"]),
        "linear_graphite": (1.18, ["推理", "提速", "架构", "编译", "代码", "工程", "效率", "缓存", "延迟"]),
        "nordic_slate": (1.15, ["科学", "物理", "世界", "模型", "视频", "视觉", "研究", "实验", "预测"]),
    },
    "bg_motion": {
        "grid_drift": (1.0, ["矩阵", "代码", "数据", "架构", "参数", "管线"]),
        "radial_breathe": (1.0, ["声音", "呼吸", "感知", "情绪", "节奏", "能量"]),
        "scanline_sweep": (1.0, ["扫描", "安全", "护栏", "审查", "漏洞", "拦截", "检查"]),
        "starfield_parallax": (1.1, ["本地", "轻盈", "量化", "部署", "端侧", "飞跃", "显卡", "开源", "生态", "压缩"]),
        "aurora_waves": (1.1, ["多模态", "世界", "未来", "视觉", "视频", "扩散", "流畅", "连贯", "生态"]),
        "cyber_hex_drift": (1.1, ["芯片", "矩阵", "量化", "算力", "神经", "稀疏", "架构", "内核"]),
    },
    "caption_style": {
        "spring_pop": (1.0, ["科普", "简单", "拆解", "一眼", "轻松"]),
        "kinetic_slide": (1.0, ["速度", "毫秒", "运动", "连续", "流", "同步"]),
        "neon_flip": (1.0, ["护栏", "刹车", "翻转", "防线", "升级", "确认"]),
        "zoom_punch": (1.0, ["爆发", "蜂群", "十倍", "提速", "漏洞", "震撼"]),
        "type_reveal": (1.1, ["本地", "量化", "bit", "压缩", "显卡", "命令", "代码", "显存", "终端", "部署"]),
        "slam_shock": (1.15, ["暴降", "提速", "爆", "3倍", "90%", "80%", "炸裂", "直接", "彻底", "颠覆"]),
        "glitch_pop": (1.15, ["漏洞", "攻防", "cyber", "越狱", "护栏", "拦截", "黑客", "安全", "警告"]),
        "whip_snap": (1.18, ["极速", "秒级", "提速", "流畅", "快", "丝滑", "响应"]),
        "electric_rough": (1.18, ["硬核", "底层", "原理", "算力", "架构", "冲击", "爆发"]),
    },
    "fx_preset": {
        "kinetic_slam": (1.15, ["提速", "暴降", "突破", "3倍", "爆发", "重构", "颠覆", "冲击"]),
        "rgb_glitch_cut": (1.15, ["安全", "漏洞", "护栏", "cyber", "代码", "越狱", "风险", "拦截"]),
        "light_sweep_wipe": (1.1, ["未来", "旗舰", "原生", "扩散", "视频", "视觉", "多模态", "世界"]),
        "iris_zoom_pulse": (1.1, ["雷达", "扫描", "聚焦", "注意", "压缩", "量化", "显微镜", "拆解"]),
        "laser_draw_frame": (1.2, ["架构", "框架", "模型", "矩阵", "芯片", "量化", "压缩", "双轨", "分层"]),
        "cyber_scramble_surge": (1.2, ["解密", "代码", "算法", "推理", "解码", "路由", "加密", "蜂群", "token"]),
    },
    "s01": {
        "radar": (1.0, ["扫", "漏洞", "攻防", "cyber", "热点", "监测", "追踪"]),
        "waveform_burst": (1.0, ["声音", "音频", "运动", "视频", "声学", "语音", "听懂", "频谱"]),
        "orbit_nodes": (1.0, ["护栏", "生态", "多智能体", "协作", "opus", "安全刹车", "网络"]),
        "hex_pulse_grid": (1.15, ["本地", "量化", "显卡", "30b", "压缩", "参数", "芯片", "权重", "矩阵", "神经元", "端侧"]),
    },
    "s02": {
        "dense_grid": (1.0, ["全员", "稠密", "矩阵", "代码", "排查", "压力", "过载", "逐行"]),
        "pipeline_jam": (1.0, ["管线", "抽帧", "串行", "转字", "延迟", "拼接", "事后", "翻ppt"]),
        "funnel_choke": (1.2, ["显存", "内存", "塞不下", "瓶颈", "带宽", "压缩", "爆显存", "容量", "塞进", "漏斗", "门槛", "卡死"]),
        "overload_meter": (1.18, ["算力", "成本", "压力", "爆炸", "平方", "功耗", "延迟", "翻倍", "空转", "翻车", "暴涨"]),
    },
    "s03": {
        "router_pods": (1.0, ["路由", "专家", "唤醒", "门控", "分支", "确认", "审查", "选择"]),
        "dual_stream_fusion": (1.0, ["双流", "双轨", "融合", "同步", "音画", "扫描", "沙箱", "闭环"]),
        "layered_shield": (1.2, ["量化", "分层", "逐层", "精度", "解压", "保护", "盾", "三层", "核心权重", "蒸馏", "压缩", "剪枝"]),
        "step_cascade": (1.18, ["三步", "第一步", "步骤", "流程", "拆解", "草稿", "验算", "推演", "回溯", "迭代", "阶段"]),
    },
    "s04": {
        "bar_cards": (1.0, ["提速", "倍", "耗时", "对比", "规模", "参数", "效率"]),
        "split_metrics": (1.0, ["进化", "跃迁", "从", "变成", "升级", "前后", "机制"]),
        "radial_gauges": (1.2, ["占比", "%", "压缩率", "省下", "下降", "保留", "显存占用", "精度保留", "节省", "百分比"]),
        "versus_matrix": (1.18, ["全面", "指标", "实测", "综合", "清单", "能力", "自然", "一致", "安全", "成本", "门槛"]),
    },
    "s05": {
        "orbital_thesis": (1.05, ["未来", "生态", "星环", "世界", "云端", "本地", "时代", "拐点", "智能"]),
        "editorial_quote": (1.18, ["底层", "逻辑", "思考", "因果", "原理", "理解", "聪明", "拆解", "秘诀"]),
        "split_verdict": (1.18, ["不再", "告别", "取代", "不是", "而是", "旧", "死磕", "硬扛", "人海"]),
    },
    "scene_3d_stage": {
        "stage_plinth_arch": (1.1, ["核心", "硬件", "芯片", "架构", "发布", "旗舰", "本地"]),
        "stage_orbital_frame": (1.1, ["未来", "星环", "生态", "多模态", "扩散", "网络", "世界"]),
        "stage_gallery_pillars": (1.1, ["原理", "拆解", "对比", "推理", "效率", "安全", "量化"]),
    },
    "cover_style": {
        "split_vs": (1.0, ["vs", "对比", "传统", "旧架构", "进化", "前后", "取代"]),
        "editorial_magazine": (1.15, ["真相", "为什么", "千万", "揭秘", "拆解", "如何", "怎么", "拐点", "塞进", "趋势", "必看"]),
        "bento_cards": (1.2, ["%", "占比", "数据", "三大", "提速", "省下", "实测", "量化", "显存", "参数", "倍", "98%", "73%"]),
        "spotlight_ring": (1.15, ["旗舰", "上线", "登顶", "发布", "核心", "护栏", "安全", "原生", "星环", "cyber", "astra", "opus"]),
    },
}


def load_history(path: pathlib.Path = DEFAULT_HISTORY) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _text_of(obj: object) -> str:
    if isinstance(obj, str):
        return obj.lower()
    if isinstance(obj, dict):
        return " ".join(_text_of(v) for k, v in obj.items() if k not in ("variant", "theme", "bg_motion", "caption_style"))
    if isinstance(obj, list):
        return " ".join(_text_of(v) for v in obj)
    return str(obj).lower()


def _recency_penalty(slot: str, candidate: str, history: list[dict], current_slug: str | None) -> float:
    recent = [h for h in history if h.get("slug") != current_slug][-len(RECENCY_PENALTIES):]
    recent_rev = list(reversed(recent))  # index 0 = most recent
    penalty = 0.0
    for idx, entry in enumerate(recent_rev):
        if entry.get(slot) == candidate:
            penalty += RECENCY_PENALTIES[idx]
    return penalty


def _pick_best(slot: str, text: str, history: list[dict], current_slug: str | None) -> tuple[str, float, float, str]:
    table = RULES[slot]
    best_key = ""
    best_final = -1e9
    best_sem = 0.0
    best_pen = 0.0
    best_hits: list[str] = []

    for candidate, (base, keywords) in table.items():
        hits = [kw for kw in keywords if kw in text]
        sem = round(base + len(hits) * 1.15, 2)
        pen = _recency_penalty(slot, candidate, history, current_slug)
        final = round(sem - pen, 2)
        if final > best_final:
            best_final = final
            best_key = candidate
            best_sem = sem
            best_pen = pen
            best_hits = hits

    if best_hits:
        reason = f"命中关键词: {', '.join(best_hits[:4])}"
    else:
        reason = "综合低重复度优选"
    if best_pen > 0:
        reason += f" (含重复惩罚 -{best_pen:.1f})"
    else:
        reason += " (近期未使用)"
    return best_key, best_sem, best_pen, reason


def select_for_episode(ep: dict, history_path: pathlib.Path = DEFAULT_HISTORY, force_auto: bool = False) -> tuple[dict, list[dict]]:
    resolved = copy.deepcopy(ep)
    history = load_history(history_path)
    slug = resolved.get("slug")
    full_text = _text_of(resolved)

    slot_specs = [
        ("theme", full_text, lambda v: resolved.__setitem__("theme", v), lambda: resolved.get("theme")),
        ("bg_motion", full_text, lambda v: resolved.__setitem__("bg_motion", v), lambda: resolved.get("bg_motion")),
        ("caption_style", full_text, lambda v: resolved.__setitem__("caption_style", v), lambda: resolved.get("caption_style")),
        ("s01", _text_of(resolved.get("s01", {})) + " " + resolved.get("title", "").lower(), lambda v: resolved["s01"].__setitem__("variant", v), lambda: resolved["s01"].get("variant")),
        ("s02", _text_of(resolved.get("s02", {})), lambda v: resolved["s02"].__setitem__("variant", v), lambda: resolved["s02"].get("variant")),
        ("s03", _text_of(resolved.get("s03", {})), lambda v: resolved["s03"].__setitem__("variant", v), lambda: resolved["s03"].get("variant")),
        ("s04", _text_of(resolved.get("s04", {})), lambda v: resolved["s04"].__setitem__("variant", v), lambda: resolved["s04"].get("variant")),
        ("s05", _text_of(resolved.get("s05", {})), lambda v: resolved["s05"].__setitem__("variant", v), lambda: resolved["s05"].get("variant")),
        ("cover_style", full_text, lambda v: resolved.__setitem__("cover_style", v), lambda: resolved.get("cover_style")),
        ("fx_preset", full_text, lambda v: resolved.__setitem__("fx_preset", v), lambda: resolved.get("fx_preset")),
        ("scene_3d_stage", full_text, lambda v: resolved.__setitem__("scene_3d_stage", v), lambda: resolved.get("scene_3d_stage")),
    ]

    report: list[dict] = []
    for slot, text, setter, getter in slot_specs:
        current = getter()
        if force_auto or not current or current == "auto":
            chosen, sem, pen, reason = _pick_best(slot, text, history, slug)
            setter(chosen)
            report.append({"slot": slot, "chosen": chosen, "mode": "auto", "semantic": sem, "penalty": pen, "reason": reason})
        else:
            report.append({"slot": slot, "chosen": current, "mode": "pinned", "semantic": 0.0, "penalty": 0.0, "reason": "JSON 手动指定"})
    return resolved, report


def record_usage(slug: str, ep: dict, history_path: pathlib.Path = DEFAULT_HISTORY) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history = [h for h in load_history(history_path) if h.get("slug") != slug]
    history.append({
        "slug": slug,
        "theme": ep.get("theme"),
        "bg_motion": ep.get("bg_motion"),
        "caption_style": ep.get("caption_style"),
        "s01": ep["s01"].get("variant"),
        "s02": ep["s02"].get("variant"),
        "s03": ep["s03"].get("variant"),
        "s04": ep["s04"].get("variant"),
        "s05": ep["s05"].get("variant"),
        "cover_style": ep.get("cover_style"),
        "fx_preset": ep.get("fx_preset"),
        "scene_3d_stage": ep.get("scene_3d_stage"),
    })
    history_path.write_text(json.dumps(history[-12:], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def print_report(report: list[dict]) -> None:
    print("[SELECTOR] 智能防同质化动画选择结果：")
    for row in report:
        print(f"  - {row['slot']:<13} => {row['chosen']:<18} [{row['mode']}] {row['reason']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview smart motion & theme selection for an episode JSON")
    parser.add_argument("episode")
    parser.add_argument("--force", action="store_true", help="Ignore pinned values and auto-select all slots")
    parser.add_argument("--history", default=str(DEFAULT_HISTORY))
    args = parser.parse_args()

    ep = json.loads(pathlib.Path(args.episode).read_text(encoding="utf-8"))
    _, report = select_for_episode(ep, pathlib.Path(args.history), force_auto=args.force)
    print_report(report)


if __name__ == "__main__":
    main()
