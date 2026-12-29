"""Anti-homogenization planner for AI explainer videos.

Provides deterministic yet varied selection of:
- Scene motion profiles (easing, camera motion, transition, kinetic text, beat-sync cues)
- Layout archetypes & cover framing variants
- Copy/narration diversity rules, hook/ending/transition/CTA rotation & templates
- Recent-episode history deduplication
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Iterable, Sequence


DEFAULT_MOTION_POOL: list[dict[str, Any]] = [
    {
        "id": "kinetic_zoom_snap",
        "easing": "cubic-bezier(0.22, 1, 0.36, 1)",
        "camera": "push_in_subtle",
        "transition": "match_cut_scale",
        "text_anim": "word_pop_stagger",
        "energy": "high",
        "intents": ["hook", "proof", "takeaway"],
        "beat_sync": {
            "mode": "downbeat_snap",
            "pre_roll_ms": 40,
            "hold_ratio": 0.72,
            "micro_shake_px": 3,
            "accent_on_peak": "scale_pulse",
        },
    },
    {
        "id": "parallax_editorial",
        "easing": "cubic-bezier(0.16, 1, 0.3, 1)",
        "camera": "pan_left_parallax",
        "transition": "directional_wipe",
        "text_anim": "mask_slide_up",
        "energy": "medium",
        "intents": ["analogy", "mechanism", "overview"],
        "beat_sync": {
            "mode": "phrase_glide",
            "pre_roll_ms": 80,
            "hold_ratio": 0.80,
            "micro_shake_px": 0,
            "accent_on_peak": "layer_drift",
        },
    },
    {
        "id": "blueprint_scan",
        "easing": "cubic-bezier(0.4, 0, 0.2, 1)",
        "camera": "step_focus_right",
        "transition": "grid_snap",
        "text_anim": "type_reveal_cursor",
        "energy": "medium",
        "intents": ["mechanism", "architecture", "comparison"],
        "beat_sync": {
            "mode": "cadence_tick",
            "pre_roll_ms": 30,
            "hold_ratio": 0.76,
            "micro_shake_px": 1,
            "accent_on_peak": "node_highlight",
        },
    },
    {
        "id": "breath_ken_burns",
        "easing": "ease-in-out",
        "camera": "pull_back_breathe",
        "transition": "soft_crossfade",
        "text_anim": "fade_lift_gentle",
        "energy": "low",
        "intents": ["reflection", "takeaway", "context"],
        "beat_sync": {
            "mode": "breath_swell",
            "pre_roll_ms": 120,
            "hold_ratio": 0.88,
            "micro_shake_px": 0,
            "accent_on_peak": "glow_breathe",
        },
    },
    {
        "id": "split_contrast_flip",
        "easing": "cubic-bezier(0.65, 0, 0.35, 1)",
        "camera": "split_shift",
        "transition": "hard_cut_beat",
        "text_anim": "badge_flip_in",
        "energy": "high",
        "intents": ["comparison", "hook", "myth_bust"],
        "beat_sync": {
            "mode": "hard_accent_cut",
            "pre_roll_ms": 20,
            "hold_ratio": 0.70,
            "micro_shake_px": 4,
            "accent_on_peak": "divider_flash",
        },
    },
    {
        "id": "orbit_focus_drift",
        "easing": "cubic-bezier(0.19, 1, 0.22, 1)",
        "camera": "diagonal_drift_in",
        "transition": "iris_expand",
        "text_anim": "line_wipe_highlight",
        "energy": "medium",
        "intents": ["analogy", "context", "overview"],
        "beat_sync": {
            "mode": "arc_sweep",
            "pre_roll_ms": 60,
            "hold_ratio": 0.78,
            "micro_shake_px": 1,
            "accent_on_peak": "underline_draw",
        },
    },
    {
        "id": "staccato_card_rack",
        "easing": "cubic-bezier(0.34, 1.56, 0.64, 1)",
        "camera": "rack_focus_snap",
        "transition": "slide_stack_over",
        "text_anim": "counter_tick_in",
        "energy": "high",
        "intents": ["proof", "comparison", "takeaway"],
        "beat_sync": {
            "mode": "staccato_bar_hit",
            "pre_roll_ms": 25,
            "hold_ratio": 0.74,
            "micro_shake_px": 2,
            "accent_on_peak": "card_detent",
        },
    },
    {
        "id": "ink_reveal_editorial",
        "easing": "cubic-bezier(0.25, 1, 0.5, 1)",
        "camera": "slow_tilt_up",
        "transition": "mask_curtain_wipe",
        "text_anim": "underline_sweep",
        "energy": "low",
        "intents": ["reflection", "myth_bust", "context"],
        "beat_sync": {
            "mode": "caesura_reveal",
            "pre_roll_ms": 90,
            "hold_ratio": 0.85,
            "micro_shake_px": 0,
            "accent_on_peak": "ink_spread",
        },
    },
    {
        "id": "telemetry_zoom_cut",
        "easing": "cubic-bezier(0.83, 0, 0.17, 1)",
        "camera": "macro_crop_shift",
        "transition": "glitch_slice_brief",
        "text_anim": "mono_tag_drop",
        "energy": "high",
        "intents": ["architecture", "proof", "hook"],
        "beat_sync": {
            "mode": "transient_slice",
            "pre_roll_ms": 15,
            "hold_ratio": 0.68,
            "micro_shake_px": 5,
            "accent_on_peak": "scanline_snap",
        },
    },
    {
        "id": "glass_prism_dolly",
        "easing": "cubic-bezier(0.16, 1, 0.3, 1)",
        "camera": "dolly_depth_tilt",
        "transition": "prism_blur_dissolve",
        "text_anim": "kern_expand_settle",
        "energy": "medium",
        "intents": ["hook", "architecture", "takeaway"],
        "beat_sync": {
            "mode": "harmonic_drop",
            "pre_roll_ms": 50,
            "hold_ratio": 0.81,
            "micro_shake_px": 1,
            "accent_on_peak": "specular_sweep",
        },
    },
    {
        "id": "pendulum_callout_swing",
        "easing": "cubic-bezier(0.32, 1.28, 0.56, 1)",
        "camera": "arc_pan_settle",
        "transition": "pendulum_wipe",
        "text_anim": "bracket_lock_in",
        "energy": "medium",
        "intents": ["comparison", "analogy", "proof"],
        "beat_sync": {
            "mode": "meter_swing",
            "pre_roll_ms": 35,
            "hold_ratio": 0.77,
            "micro_shake_px": 2,
            "accent_on_peak": "bracket_ping",
        },
    },
    {
        "id": "velvet_spotlight_focus",
        "easing": "cubic-bezier(0.2, 0.9, 0.3, 1)",
        "camera": "vignette_push_hold",
        "transition": "spotlight_iris_cut",
        "text_anim": "editorial_fade_rise",
        "energy": "low",
        "intents": ["myth_bust", "reflection", "takeaway"],
        "beat_sync": {
            "mode": "silence_drop_hit",
            "pre_roll_ms": 70,
            "hold_ratio": 0.86,
            "micro_shake_px": 0,
            "accent_on_peak": "rim_light_pulse",
        },
    },
]

DEFAULT_LAYOUT_ARCHETYPES: list[str] = [
    "hero_statement",
    "split_comparison",
    "node_flow_diagram",
    "stacked_cards",
    "terminal_callout",
    "timeline_rail",
    "metric_spotlight_grid",
    "quote_and_footnote",
    "bento_asymmetric",
    "focus_ring_diagram",
]

HOOK_ARCHETYPES: list[str] = [
    "counter_intuitive",
    "cost_of_inaction",
    "before_after_gap",
    "timeline_turning_point",
    "common_misconception",
    "stress_test_failure",
    "analogy_inversion",
    "silent_metric_shock",
]

ENDING_MODES: list[str] = [
    "action_checklist",
    "provocative_question",
    "rule_of_thumb",
    "silent_pause_echo",
    "one_line_tradeoff",
    "next_episode_tease",
    "counter_check_prompt",
]

DEFAULT_COVER_VARIANTS: list[str] = [
    "contrast_split_3x4",
    "bold_metric_badge",
    "diagram_spotlight",
    "editorial_quote_card",
    "terminal_diff_poster",
    "dual_axis_callout",
    "swiss_grid_headline",
    "spotlight_ring_3x4",
]

DEFAULT_TRANSITION_POOL: list[str] = [
    "match_cut_scale",
    "directional_wipe",
    "grid_snap",
    "soft_crossfade",
    "hard_cut_beat",
    "iris_expand",
    "slide_stack_over",
    "mask_curtain_wipe",
    "glitch_slice_brief",
    "prism_blur_dissolve",
    "pendulum_wipe",
    "spotlight_iris_cut",
]

DEFAULT_COPY_TEMPLATES: dict[str, list[str]] = {
    "hook": [
        "别再按默认参数跑{topic}了，真正决定上限的往往是{anchor}。",
        "如果只看表层指标，{topic}看起来很稳；但一旦遇到{anchor}，差距立刻拉满。",
        "多数人理解{topic}时漏掉了最关键的一步：{anchor}。",
        "把{topic}拆开来看，最反直觉的不是算力，而是{anchor}。",
        "卡点前先看一个残酷事实：{topic}的瓶颈常在{anchor}。",
    ],
    "bridge": [
        "换个角度看，这就像把{anchor}从黑盒搬到了台面上。",
        "先别急着下结论，我们用一组{anchor}看看它到底卡在哪。",
        "上一层讲完动机，接下来看执行层怎么处理{anchor}。",
        "节拍切到下一段：把视线锁在{anchor}的跳变点。",
    ],
    "proof": [
        "实测里最扎眼的变化在{anchor}，不是线性提升，而是阶跃。",
        "去掉噪音后只留{anchor}，结论会干净很多。",
        "对齐时间轴再看{anchor}，峰值和拐点几乎同时出现。",
    ],
    "ending": [
        "下次做{topic}选型时，先问自己一句：{anchor}能不能扛住极限？",
        "记住一条底线：先守住{anchor}，再谈花哨优化。",
        "一句话收尾：{topic}的护城河，藏在{anchor}的取舍里。",
        "留一个拍点给你：如果只改{anchor}，你会先动哪一刀？",
    ],
}

BANNED_CLICHES: tuple[str, ...] = (
    "在当今这个飞速发展的时代",
    "众所周知",
    "总而言之",
    "让我们拭目以待",
    "颠覆认知",
    "YYDS",
    "家人们",
    "不得不说",
    "划时代",
    "史诗级突破",
    "一文看懂",
    "保姆级教程",
)


@dataclass
class SceneMotionPlan:
    scene_index: int
    intent: str
    profile_id: str
    layout_archetype: str
    easing: str
    camera: str
    transition: str
    text_anim: str
    duration_scale: float
    jitter_px: int
    copy_prompt_hint: str = ""
    beat_sync: dict[str, Any] | None = None


@dataclass
class EpisodeAntiHomogenizationPlan:
    episode_id: str
    seed: int
    hook_archetype: str
    ending_mode: str
    cover_variant: str
    scenes: list[SceneMotionPlan]
    copy_warnings: list[str]
    copy_suggestions: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "episode_id": self.episode_id,
            "seed": self.seed,
            "hook_archetype": self.hook_archetype,
            "ending_mode": self.ending_mode,
            "cover_variant": self.cover_variant,
            "scenes": [asdict(s) for s in self.scenes],
            "copy_warnings": list(self.copy_warnings),
            "copy_suggestions": list(self.copy_suggestions),
        }


def _stable_seed(key: str) -> int:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


def _infer_intent(scene: dict[str, Any], index: int, total: int) -> str:
    explicit = scene.get("visual_intent") or scene.get("intent")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip().lower()
    if index == 0:
        return "hook"
    if index == total - 1:
        return "takeaway"
    text = f"{scene.get('title', '')} {scene.get('narration', '')} {scene.get('text', '')}".lower()
    if any(k in text for k in ("vs", "对比", "区别", "差距", "差异", "比")):
        return "comparison"
    if any(k in text for k in ("比如", "好比", "像", "类比", "相当于")):
        return "analogy"
    if any(k in text for k in ("数据", "基准", "指标", "%", "延迟", "吞吐")):
        return "proof"
    return "mechanism"


def _extract_narration(scene: dict[str, Any]) -> str:
    return str(
        scene.get("narration")
        or scene.get("voiceover")
        or scene.get("script")
        or scene.get("text")
        or ""
    ).strip()


def audit_copy_diversity(
    scenes: Sequence[dict[str, Any]],
    *,
    max_chars_per_scene: int = 90,
    banned_phrases: Sequence[str] = BANNED_CLICHES,
) -> list[str]:
    """Check narration/copy for clichés, repetitive openers, and density."""
    warnings: list[str] = []
    openers: list[str] = []
    phrase_pool = tuple(banned_phrases) if banned_phrases else BANNED_CLICHES

    for idx, scene in enumerate(scenes):
        narration = _extract_narration(scene)
        if not narration:
            continue

        for phrase in phrase_pool:
            if phrase and phrase.lower() in narration.lower():
                warnings.append(f"scene[{idx}] contains cliché '{phrase}'")

        compact = re.sub(r"\s+", "", narration)
        if len(compact) > max_chars_per_scene:
            warnings.append(
                f"scene[{idx}] narration length {len(compact)} exceeds {max_chars_per_scene} chars"
            )

        prefix = compact[:6]
        if prefix:
            openers.append(prefix)

    for i in range(1, len(openers)):
        if openers[i] == openers[i - 1]:
            warnings.append(f"scene[{i}] repeats opening prefix '{openers[i]}'")

    return warnings


def build_copy_suggestions(
    episode: dict[str, Any],
    *,
    hook_archetype: str,
    ending_mode: str,
    copy_templates: dict[str, Sequence[str]] | None = None,
) -> list[str]:
    """Generate non-repetitive copy/narration suggestions for an episode."""
    topic = str(episode.get("title") or episode.get("topic") or "这个机制").strip()
    anchor = str(episode.get("anchor") or episode.get("key_metric") or "关键约束").strip()
    templates = copy_templates or DEFAULT_COPY_TEMPLATES
    seed = _stable_seed(f"{topic}:{hook_archetype}:{ending_mode}")

    suggestions: list[str] = []
    for bucket, label in (("hook", "开场备选"), ("bridge", "过渡备选"), ("ending", "收口备选")):
        pool = list(templates.get(bucket) or DEFAULT_COPY_TEMPLATES.get(bucket) or [])
        if not pool:
            continue
        tpl = pool[seed % len(pool)]
        suggestions.append(f"{label}：{tpl.format(topic=topic, anchor=anchor)}")
        seed >>= 2
    return suggestions


def load_recent_history(history_path: str | Path | None, limit: int = 5) -> list[dict[str, Any]]:
    if not history_path:
        return []
    path = Path(history_path)
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(raw, list):
        return [item for item in raw[-limit:] if isinstance(item, dict)]
    if isinstance(raw, dict) and isinstance(raw.get("episodes"), list):
        return [item for item in raw["episodes"][-limit:] if isinstance(item, dict)]
    return []


def _pick_avoiding_recent(
    candidates: Sequence[str],
    seed: int,
    recent_values: Iterable[str],
) -> str:
    pool = list(candidates)
    if not pool:
        return "default"
    recent_set = {v for v in recent_values if v}
    filtered = [c for c in pool if c not in recent_set]
    choices = filtered if filtered else pool
    return choices[seed % len(choices)]


def _build_beat_sync(
    profile: dict[str, Any],
    scene: dict[str, Any],
    duration_scale: float,
    beat_cfg: dict[str, Any],
) -> dict[str, Any]:
    base_sync = dict(profile.get("beat_sync") or {})
    bpm = float(beat_cfg.get("default_bpm", 120.0))
    beats_per_scene = max(1, int(scene.get("beat_count") or beat_cfg.get("beats_per_scene") or 2))
    beat_interval_ms = round((60000.0 / max(bpm, 1.0)) / duration_scale, 1)
    cut_on_beat = bool(scene.get("cut_on_beat", beat_cfg.get("cut_on_beat", True)))
    anchor_cue = str(scene.get("beat_cue") or base_sync.get("mode") or "downbeat_snap")

    return {
        "mode": anchor_cue,
        "bpm": bpm,
        "beats_per_scene": beats_per_scene,
        "beat_interval_ms": beat_interval_ms,
        "cut_on_beat": cut_on_beat,
        "pre_roll_ms": int(base_sync.get("pre_roll_ms", 40)),
        "hold_ratio": float(base_sync.get("hold_ratio", 0.78)),
        "micro_shake_px": int(base_sync.get("micro_shake_px", 1)),
        "accent_on_peak": str(base_sync.get("accent_on_peak", "scale_pulse")),
    }


def plan_episode_variety(
    episode: dict[str, Any],
    *,
    channel_profile: dict[str, Any] | None = None,
    recent_history: Sequence[dict[str, Any]] | None = None,
    max_chars_per_scene: int = 90,
) -> EpisodeAntiHomogenizationPlan:
    """Build a non-repetitive motion, layout, beat-sync, and copy-audit plan."""
    profile = channel_profile or {}
    anti_cfg = profile.get("anti_homogenization") or {}
    beat_cfg = anti_cfg.get("beat_sync") or {}

    episode_id = str(
        episode.get("episode_id")
        or episode.get("id")
        or episode.get("slug")
        or episode.get("title")
        or "episode"
    )
    history = list(recent_history or [])
    base_seed = _stable_seed(f"{episode_id}:{len(history)}")

    motion_pool = anti_cfg.get("motion_pool") or DEFAULT_MOTION_POOL
    layouts = anti_cfg.get("layout_archetypes") or DEFAULT_LAYOUT_ARCHETYPES
    hook_pool = anti_cfg.get("hook_archetypes") or HOOK_ARCHETYPES
    ending_pool = anti_cfg.get("ending_modes") or ENDING_MODES
    cover_pool = anti_cfg.get("cover_variants") or DEFAULT_COVER_VARIANTS
    transition_pool = anti_cfg.get("transition_pool") or DEFAULT_TRANSITION_POOL
    copy_templates = anti_cfg.get("copy_templates") or DEFAULT_COPY_TEMPLATES
    banned_phrases = anti_cfg.get("banned_cliches") or BANNED_CLICHES
    char_limit = int(anti_cfg.get("max_chars_per_scene", max_chars_per_scene))

    recent_hooks = [str(h.get("hook_archetype", "")) for h in history]
    recent_endings = [str(h.get("ending_mode", "")) for h in history]
    recent_covers = [str(h.get("cover_variant", "")) for h in history]
    recent_layouts = [
        str(item)
        for h in history
        for item in (h.get("used_layouts") or [])
    ]
    recent_transitions = [
        str(item)
        for h in history
        for item in (h.get("used_transitions") or [])
    ]

    hook_archetype = _pick_avoiding_recent(hook_pool, base_seed, recent_hooks)
    ending_mode = _pick_avoiding_recent(ending_pool, base_seed >> 3, recent_endings)
    cover_variant = _pick_avoiding_recent(cover_pool, base_seed >> 7, recent_covers)

    raw_scenes = episode.get("scenes")
    scenes: list[dict[str, Any]] = raw_scenes if isinstance(raw_scenes, list) else []

    planned_scenes: list[SceneMotionPlan] = []
    prev_profile_id = ""
    prev_layout = ""
    prev_transition = ""

    for idx, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            continue
        scene_seed = _stable_seed(f"{episode_id}:{idx}:{base_seed}")
        intent = _infer_intent(scene, idx, len(scenes))

        preferred = [
            p for p in motion_pool if intent in (p.get("intents") or [])
        ]
        pool_for_scene = preferred if preferred else list(motion_pool)
        candidates = [
            p for p in pool_for_scene if str(p.get("id")) != prev_profile_id
        ] or pool_for_scene
        chosen_profile = candidates[scene_seed % len(candidates)]

        layout_candidates = [
            l
            for l in layouts
            if l != prev_layout and l not in recent_layouts[-len(layouts) :]
        ] or [l for l in layouts if l != prev_layout] or list(layouts)
        chosen_layout = layout_candidates[(scene_seed >> 5) % len(layout_candidates)]

        profile_transition = str(chosen_profile.get("transition", "soft_crossfade"))
        trans_candidates = [
            t
            for t in transition_pool
            if t != prev_transition and t not in recent_transitions[-len(transition_pool) :]
        ] or [t for t in transition_pool if t != prev_transition]
        chosen_transition = (
            trans_candidates[(scene_seed >> 9) % len(trans_candidates)]
            if trans_candidates
            else profile_transition
        )

        duration_scale = round(0.90 + ((scene_seed % 21) / 100.0), 2)  # 0.90 .. 1.10
        jitter_px = (scene_seed % 13) - 6  # -6 .. +6
        beat_sync = _build_beat_sync(chosen_profile, scene, duration_scale, beat_cfg)

        prev_profile_id = str(chosen_profile.get("id", "default"))
        prev_layout = chosen_layout
        prev_transition = chosen_transition

        copy_hint = (
            f"intent={intent}; hook={hook_archetype}; "
            f"layout={chosen_layout}; beat={beat_sync['mode']}; pacing={duration_scale}x"
        )

        planned_scenes.append(
            SceneMotionPlan(
                scene_index=idx,
                intent=intent,
                profile_id=prev_profile_id,
                layout_archetype=chosen_layout,
                easing=str(chosen_profile.get("easing", "ease-out")),
                camera=str(chosen_profile.get("camera", "push_in_subtle")),
                transition=chosen_transition,
                text_anim=str(chosen_profile.get("text_anim", "mask_slide_up")),
                duration_scale=duration_scale,
                jitter_px=jitter_px,
                copy_prompt_hint=copy_hint,
                beat_sync=beat_sync,
            )
        )

    copy_warnings = audit_copy_diversity(
        scenes,
        max_chars_per_scene=char_limit,
        banned_phrases=banned_phrases,
    )
    copy_suggestions = build_copy_suggestions(
        episode,
        hook_archetype=hook_archetype,
        ending_mode=ending_mode,
        copy_templates=copy_templates,
    )

    return EpisodeAntiHomogenizationPlan(
        episode_id=episode_id,
        seed=base_seed,
        hook_archetype=hook_archetype,
        ending_mode=ending_mode,
        cover_variant=cover_variant,
        scenes=planned_scenes,
        copy_warnings=copy_warnings,
        copy_suggestions=copy_suggestions,
    )


def record_episode_history(
    history_path: str | Path,
    plan: EpisodeAntiHomogenizationPlan,
    *,
    max_entries: int = 30,
) -> None:
    path = Path(history_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = load_recent_history(path, limit=max_entries)
    entry = {
        "episode_id": plan.episode_id,
        "seed": plan.seed,
        "hook_archetype": plan.hook_archetype,
        "ending_mode": plan.ending_mode,
        "cover_variant": plan.cover_variant,
        "used_layouts": [s.layout_archetype for s in plan.scenes],
        "used_profiles": [s.profile_id for s in plan.scenes],
        "used_transitions": [s.transition for s in plan.scenes],
        "used_beat_modes": [
            (s.beat_sync or {}).get("mode", "") for s in plan.scenes
        ],
    }
    updated = (existing + [entry])[-max_entries:]
    path.write_text(
        json.dumps({"episodes": updated}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Backward-compatibility adapter + PR #2/#3/#4 procedural animation integration
# Bridges plan_episode_variety() (12 beat-sync editorial profiles) and
# canvas_animations (24 procedural Canvas2D/SVG presets) with video_factory.py
# and studio_server.py (select_for_episode / record_usage / print_report).
# ---------------------------------------------------------------------------

import copy

try:
    import canvas_animations as _canvas_anims
except Exception:
    _canvas_anims = None

FACTORY_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_HISTORY = FACTORY_ROOT / "state" / "usage_history.json"
DEFAULT_VARIETY_HISTORY = FACTORY_ROOT / "state" / "variety_history.json"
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
        "signal_spectrum": (1.12, ["频率", "波形", "信号", "采样", "压缩", "推理", "吞吐", "延迟"]),
        "matrix_cascade": (1.12, ["token", "代码", "序列", "上下文", "窗口", "文本", "生成", "编译"]),
        "constellation_mesh": (1.10, ["连接", "图", "关系", "记忆", "知识", "检索", "协同", "智能体"]),
        "pulse_rings": (1.08, ["真相", "拐点", "突破", "发布", "核心", "原理", "科普", "趋势"]),
    },
    "s02": {
        "dense_grid": (1.0, ["全员", "稠密", "矩阵", "代码", "排查", "压力", "过载", "逐行"]),
        "pipeline_jam": (1.0, ["管线", "抽帧", "串行", "转字", "延迟", "拼接", "事后", "翻ppt"]),
        "funnel_choke": (1.2, ["显存", "内存", "塞不下", "瓶颈", "带宽", "压缩", "爆显存", "容量", "塞进", "漏斗", "门槛", "卡死"]),
        "overload_meter": (1.18, ["算力", "成本", "压力", "爆炸", "平方", "功耗", "延迟", "翻倍", "空转", "翻车", "暴涨"]),
        "memory_stack_overflow": (1.15, ["栈", "溢出", "oom", "缓存", "kv", "记忆", "长文", "爆满", "显存"]),
        "domino_chain_fail": (1.14, ["连锁", "误差", "幻觉", "失误", "滚雪球", "崩溃", "翻车", "串行"]),
        "queue_spiral": (1.12, ["排队", "并发", "拥堵", "阻塞", "请求", "等待", "吞吐", "高并发"]),
        "crack_fracture": (1.12, ["脆弱", "失真", "损耗", "红线", "安全", "漏洞", "越狱", "失效"]),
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
    "cover_style": {
        "split_vs": (1.0, ["vs", "对比", "传统", "旧架构", "进化", "前后", "取代"]),
        "editorial_magazine": (1.15, ["真相", "为什么", "千万", "揭秘", "拆解", "如何", "怎么", "拐点", "塞进", "趋势", "必看"]),
        "bento_cards": (1.2, ["%", "占比", "数据", "三大", "提速", "省下", "实测", "量化", "显存", "参数", "倍", "98%", "73%"]),
        "spotlight_ring": (1.15, ["旗舰", "上线", "登顶", "发布", "核心", "护栏", "安全", "原生", "星环", "cyber", "astra", "opus"]),
    },
    "scene_3d_stage": {
        "stage_plinth_arch": (1.1, ["核心", "硬件", "芯片", "架构", "发布", "旗舰", "本地"]),
        "stage_orbital_frame": (1.1, ["未来", "星环", "生态", "多模态", "扩散", "网络", "世界"]),
        "stage_gallery_pillars": (1.1, ["原理", "拆解", "对比", "推理", "效率", "安全", "量化"]),
    },
    "rhythm_skin": {
        "minimal_hairline": (1.12, ["真相", "拆解", "逻辑", "哲学", "论文", "原理", "科普"]),
        "waveform_whisper": (1.10, ["多模态", "视频", "视觉", "声音", "扩散", "自然", "流畅"]),
        "dot_matrix_pulse": (1.10, ["矩阵", "芯片", "参数", "稀疏", "量化", "压缩", "算力", "内存", "显存"]),
        "studio_meter": (1.08, ["提速", "延迟", "吞吐", "实测", "对比", "工程", "架构", "推理"]),
    },
    "frame_style": {
        "editorial_left": (1.05, ["拆解", "原理", "实测", "架构"]),
        "centered_magazine": (1.12, ["为什么", "真相", "拐点", "未来", "科普", "趋势"]),
        "bracket_mono": (1.10, ["代码", "终端", "量化", "显存", "编译", "部署", "参数"]),
    },
}


def load_history(path: Path = DEFAULT_HISTORY) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _load_channel_profile(profile_path: Path | None = None) -> dict[str, Any]:
    path = profile_path or (FACTORY_ROOT / "config" / "channels_profile.json")
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if isinstance(raw, dict) and isinstance(raw.get("channels"), dict):
        default_ch = str(raw.get("default_channel") or "ai_science_shorts")
        ch = raw["channels"].get(default_ch)
        if isinstance(ch, dict):
            return ch
    return raw if isinstance(raw, dict) else {}


def _text_of(obj: Any) -> str:
    if isinstance(obj, str):
        return obj.lower()
    if isinstance(obj, dict):
        return " ".join(_text_of(v) for k, v in obj.items() if k not in ("variant", "theme", "bg_motion", "caption_style"))
    if isinstance(obj, list):
        return " ".join(_text_of(v) for v in obj)
    return str(obj).lower()


def _recency_penalty(slot: str, candidate: str, history: list[dict[str, Any]], current_slug: str | None) -> float:
    recent = [h for h in history if h.get("slug") != current_slug][-len(RECENCY_PENALTIES):]
    recent_rev = list(reversed(recent))
    penalty = 0.0
    for idx, entry in enumerate(recent_rev):
        if entry.get(slot) == candidate:
            penalty += RECENCY_PENALTIES[idx]
    return penalty


def _pick_best(slot: str, text: str, history: list[dict[str, Any]], current_slug: str | None) -> tuple[str, float, float, str]:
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

    hit_txt = f"命中:{','.join(best_hits[:4])}" if best_hits else "默认契合"
    reason = f"{hit_txt} | 惩罚:-{best_pen:.1f}" if best_pen > 0 else f"{hit_txt} (近期未使用)"
    return best_key, best_sem, best_pen, reason


def select_for_episode(
    ep: dict[str, Any],
    history_path: Path = DEFAULT_HISTORY,
    force_auto: bool = False,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    resolved = copy.deepcopy(ep)
    history = load_history(history_path)
    slug = str(resolved.get("slug") or resolved.get("episode_id") or "episode")
    full_text = _text_of(resolved)

    # 1) PR #1 + PR #3 anti-homogenization plan (12 beat-sync editorial profiles)
    plan_input = dict(resolved)
    if "scenes" not in plan_input:
        plan_input["scenes"] = [
            resolved[k] for k in ("s01", "s02", "s03", "s04", "s05") if isinstance(resolved.get(k), dict)
        ]
    try:
        channel_profile = _load_channel_profile()
        recent_variety = load_recent_history(DEFAULT_VARIETY_HISTORY)
        anti_plan = plan_episode_variety(
            plan_input,
            channel_profile=channel_profile,
            recent_history=recent_variety,
        )
        resolved["anti_homogenization_plan"] = anti_plan.to_dict()
    except Exception:
        anti_plan = None

    # 2) PR #2 + PR #4 procedural Canvas2D/SVG animation catalog (24 presets)
    selected_canvas: dict[str, str] = {}
    if _canvas_anims is not None:
        recent_canvas: list[str] = []
        for h in [x for x in history if x.get("slug") != slug][-3:]:
            ca = h.get("canvas_anims")
            if isinstance(ca, dict):
                recent_canvas.extend(str(v) for v in ca.values() if v)
            elif isinstance(ca, list):
                recent_canvas.extend(str(v) for v in ca if v)
        act_keys = ["s01", "s02", "s03", "s04", "s05"]
        default_intents = ["hook", "comparison", "mechanism", "proof", "takeaway"]
        intents = [
            (anti_plan.scenes[i].intent if anti_plan and i < len(anti_plan.scenes) else default_intents[i])
            for i in range(len(act_keys))
        ]
        existing_ca = resolved.get("canvas_anims") if isinstance(resolved.get("canvas_anims"), dict) else {}
        specs = _canvas_anims.select_episode_animations(intents, episode_id=slug, recent_ids=recent_canvas)
        for key, spec in zip(act_keys, specs):
            if not force_auto and existing_ca.get(key) in _canvas_anims.ANIMATION_CATALOG:
                selected_canvas[key] = str(existing_ca[key])
            else:
                selected_canvas[key] = spec.anim_id
        resolved["canvas_anims"] = selected_canvas

    slot_specs = [
        ("theme", full_text, lambda v: resolved.__setitem__("theme", v), lambda: resolved.get("theme")),
        ("bg_motion", full_text, lambda v: resolved.__setitem__("bg_motion", v), lambda: resolved.get("bg_motion")),
        ("caption_style", full_text, lambda v: resolved.__setitem__("caption_style", v), lambda: resolved.get("caption_style")),
        ("s01", _text_of(resolved.get("s01", {})) + " " + str(resolved.get("title", "")).lower(), lambda v: resolved["s01"].__setitem__("variant", v), lambda: resolved.get("s01", {}).get("variant")),
        ("s02", _text_of(resolved.get("s02", {})), lambda v: resolved["s02"].__setitem__("variant", v), lambda: resolved.get("s02", {}).get("variant")),
        ("s03", _text_of(resolved.get("s03", {})), lambda v: resolved["s03"].__setitem__("variant", v), lambda: resolved.get("s03", {}).get("variant")),
        ("s04", _text_of(resolved.get("s04", {})), lambda v: resolved["s04"].__setitem__("variant", v), lambda: resolved.get("s04", {}).get("variant")),
        ("s05", _text_of(resolved.get("s05", {})), lambda v: resolved["s05"].__setitem__("variant", v), lambda: resolved.get("s05", {}).get("variant")),
        ("cover_style", full_text, lambda v: resolved.__setitem__("cover_style", v), lambda: resolved.get("cover_style")),
        ("fx_preset", full_text, lambda v: resolved.__setitem__("fx_preset", v), lambda: resolved.get("fx_preset")),
        ("scene_3d_stage", full_text, lambda v: resolved.__setitem__("scene_3d_stage", v), lambda: resolved.get("scene_3d_stage")),
        ("rhythm_skin", full_text, lambda v: resolved.__setitem__("rhythm_skin", v), lambda: resolved.get("rhythm_skin")),
        ("frame_style", full_text, lambda v: resolved.__setitem__("frame_style", v), lambda: resolved.get("frame_style")),
    ]

    report: list[dict[str, Any]] = []
    for slot, text, setter, getter in slot_specs:
        current = getter()
        if force_auto or not current or current == "auto":
            chosen, sem, pen, reason = _pick_best(slot, text, history, slug)
            setter(chosen)
            report.append({"slot": slot, "chosen": chosen, "mode": "auto", "semantic": sem, "penalty": pen, "reason": reason})
        else:
            report.append({"slot": slot, "chosen": current, "mode": "pinned", "semantic": 0.0, "penalty": 0.0, "reason": "JSON 手动指定"})

    if anti_plan is not None:
        beat_modes = [((s.beat_sync or {}).get("mode", "")) for s in anti_plan.scenes]
        report.append({
            "slot": "hook_archetype",
            "chosen": anti_plan.hook_archetype,
            "mode": "variety",
            "semantic": 0.0,
            "penalty": 0.0,
            "reason": f"ending={anti_plan.ending_mode}, cover={anti_plan.cover_variant}, beat={','.join(b for b in beat_modes[:3] if b)}",
        })
    if selected_canvas:
        report.append({
            "slot": "canvas_anims",
            "chosen": f"{len(selected_canvas)}/24 presets",
            "mode": "procedural",
            "semantic": 0.0,
            "penalty": 0.0,
            "reason": " -> ".join(f"{k}:{v}" for k, v in selected_canvas.items()),
        })
    return resolved, report


def record_usage(slug: str, ep: dict[str, Any], history_path: Path = DEFAULT_HISTORY) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history = [h for h in load_history(history_path) if h.get("slug") != slug]
    history.append({
        "slug": slug,
        "theme": ep.get("theme"),
        "bg_motion": ep.get("bg_motion"),
        "caption_style": ep.get("caption_style"),
        "s01": ep.get("s01", {}).get("variant"),
        "s02": ep.get("s02", {}).get("variant"),
        "s03": ep.get("s03", {}).get("variant"),
        "s04": ep.get("s04", {}).get("variant"),
        "s05": ep.get("s05", {}).get("variant"),
        "cover_style": ep.get("cover_style"),
        "fx_preset": ep.get("fx_preset"),
        "scene_3d_stage": ep.get("scene_3d_stage"),
        "rhythm_skin": ep.get("rhythm_skin"),
        "frame_style": ep.get("frame_style"),
        "copy_style": ep.get("copy_style"),
        "canvas_anims": ep.get("canvas_anims"),
    })
    history_path.write_text(json.dumps(history[-12:], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Persist beat-sync editorial variety history too
    try:
        plan_dict = ep.get("anti_homogenization_plan")
        if isinstance(plan_dict, dict) and plan_dict.get("scenes"):
            scenes = [
                SceneMotionPlan(
                    scene_index=int(s.get("scene_index", i)),
                    intent=str(s.get("intent", "mechanism")),
                    profile_id=str(s.get("profile_id", "default")),
                    layout_archetype=str(s.get("layout_archetype", "hero_statement")),
                    easing=str(s.get("easing", "ease-out")),
                    camera=str(s.get("camera", "push_in_subtle")),
                    transition=str(s.get("transition", "soft_crossfade")),
                    text_anim=str(s.get("text_anim", "mask_slide_up")),
                    duration_scale=float(s.get("duration_scale", 1.0)),
                    jitter_px=int(s.get("jitter_px", 0)),
                    copy_prompt_hint=str(s.get("copy_prompt_hint", "")),
                    beat_sync=s.get("beat_sync"),
                )
                for i, s in enumerate(plan_dict["scenes"])
            ]
            plan = EpisodeAntiHomogenizationPlan(
                episode_id=str(plan_dict.get("episode_id") or slug),
                seed=int(plan_dict.get("seed", 0)),
                hook_archetype=str(plan_dict.get("hook_archetype", "")),
                ending_mode=str(plan_dict.get("ending_mode", "")),
                cover_variant=str(plan_dict.get("cover_variant", "")),
                scenes=scenes,
                copy_warnings=list(plan_dict.get("copy_warnings") or []),
                copy_suggestions=list(plan_dict.get("copy_suggestions") or []),
            )
            record_episode_history(DEFAULT_VARIETY_HISTORY, plan)
    except Exception:
        pass


def print_report(report: list[dict[str, Any]]) -> None:
    print("[SELECTOR] 智能防同质化动画选择结果：")
    for row in report:
        print(f"  - {row['slot']:<14} => {row['chosen']:<22} [{row['mode']}] {row['reason']}")
