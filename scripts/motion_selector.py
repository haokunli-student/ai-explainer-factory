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
