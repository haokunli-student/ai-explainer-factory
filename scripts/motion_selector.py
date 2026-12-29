"""Anti-homogenization planner for AI explainer videos.

Provides deterministic yet varied selection of:
- Scene motion profiles (easing, camera motion, transition, kinetic text)
- Layout archetypes & cover framing variants
- Copy/narration diversity rules & hook/ending rotation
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
    },
    {
        "id": "parallax_editorial",
        "easing": "cubic-bezier(0.16, 1, 0.3, 1)",
        "camera": "pan_left_parallax",
        "transition": "directional_wipe",
        "text_anim": "mask_slide_up",
        "energy": "medium",
        "intents": ["analogy", "mechanism", "overview"],
    },
    {
        "id": "blueprint_scan",
        "easing": "cubic-bezier(0.4, 0, 0.2, 1)",
        "camera": "step_focus_right",
        "transition": "grid_snap",
        "text_anim": "type_reveal_cursor",
        "energy": "medium",
        "intents": ["mechanism", "architecture", "comparison"],
    },
    {
        "id": "breath_ken_burns",
        "easing": "ease-in-out",
        "camera": "pull_back_breathe",
        "transition": "soft_crossfade",
        "text_anim": "fade_lift_gentle",
        "energy": "low",
        "intents": ["reflection", "takeaway", "context"],
    },
    {
        "id": "split_contrast_flip",
        "easing": "cubic-bezier(0.65, 0, 0.35, 1)",
        "camera": "split_shift",
        "transition": "hard_cut_beat",
        "text_anim": "badge_flip_in",
        "energy": "high",
        "intents": ["comparison", "hook", "myth_bust"],
    },
]

DEFAULT_LAYOUT_ARCHETYPES: list[str] = [
    "hero_statement",
    "split_comparison",
    "node_flow_diagram",
    "stacked_cards",
    "terminal_callout",
]

HOOK_ARCHETYPES: list[str] = [
    "counter_intuitive",
    "cost_of_inaction",
    "before_after_gap",
    "timeline_turning_point",
    "common_misconception",
]

ENDING_MODES: list[str] = [
    "action_checklist",
    "provocative_question",
    "rule_of_thumb",
    "silent_pause_echo",
]

BANNED_CLICHES: tuple[str, ...] = (
    "在当今这个飞速发展的时代",
    "众所周知",
    "总而言之",
    "让我们拭目以待",
    "颠覆认知",
    "YYDS",
    "家人们",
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


@dataclass
class EpisodeAntiHomogenizationPlan:
    episode_id: str
    seed: int
    hook_archetype: str
    ending_mode: str
    cover_variant: str
    scenes: list[SceneMotionPlan]
    copy_warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "episode_id": self.episode_id,
            "seed": self.seed,
            "hook_archetype": self.hook_archetype,
            "ending_mode": self.ending_mode,
            "cover_variant": self.cover_variant,
            "scenes": [asdict(s) for s in self.scenes],
            "copy_warnings": list(self.copy_warnings),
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


def audit_copy_diversity(
    scenes: Sequence[dict[str, Any]],
    *,
    max_chars_per_scene: int = 90,
) -> list[str]:
    """Check narration/copy for clichés, repetitive openers, and density."""
    warnings: list[str] = []
    openers: list[str] = []

    for idx, scene in enumerate(scenes):
        narration = str(
            scene.get("narration")
            or scene.get("voiceover")
            or scene.get("script")
            or scene.get("text")
            or ""
        ).strip()
        if not narration:
            continue

        for phrase in BANNED_CLICHES:
            if phrase.lower() in narration.lower():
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


def plan_episode_variety(
    episode: dict[str, Any],
    *,
    channel_profile: dict[str, Any] | None = None,
    recent_history: Sequence[dict[str, Any]] | None = None,
    max_chars_per_scene: int = 90,
) -> EpisodeAntiHomogenizationPlan:
    """Build a non-repetitive motion, layout, and copy-audit plan for an episode."""
    profile = channel_profile or {}
    anti_cfg = profile.get("anti_homogenization") or {}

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
    cover_pool = anti_cfg.get("cover_variants") or [
        "contrast_split_3x4",
        "bold_metric_badge",
        "diagram_spotlight",
        "editorial_quote_card",
    ]
    char_limit = int(anti_cfg.get("max_chars_per_scene", max_chars_per_scene))

    recent_hooks = [str(h.get("hook_archetype", "")) for h in history]
    recent_endings = [str(h.get("ending_mode", "")) for h in history]
    recent_covers = [str(h.get("cover_variant", "")) for h in history]
    recent_layouts = [
        str(item)
        for h in history
        for item in (h.get("used_layouts") or [])
    ]

    hook_archetype = _pick_avoiding_recent(hook_pool, base_seed, recent_hooks)
    ending_mode = _pick_avoiding_recent(ending_pool, base_seed >> 3, recent_endings)
    cover_variant = _pick_avoiding_recent(cover_pool, base_seed >> 7, recent_covers)

    raw_scenes = episode.get("scenes")
    scenes: list[dict[str, Any]] = raw_scenes if isinstance(raw_scenes, list) else []

    planned_scenes: list[SceneMotionPlan] = []
    prev_profile_id = ""
    prev_layout = ""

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

        duration_scale = round(0.92 + ((scene_seed % 17) / 100.0), 2)  # 0.92 .. 1.08
        jitter_px = (scene_seed % 9) - 4  # -4 .. +4

        prev_profile_id = str(chosen_profile.get("id", "default"))
        prev_layout = chosen_layout

        planned_scenes.append(
            SceneMotionPlan(
                scene_index=idx,
                intent=intent,
                profile_id=prev_profile_id,
                layout_archetype=chosen_layout,
                easing=str(chosen_profile.get("easing", "ease-out")),
                camera=str(chosen_profile.get("camera", "push_in_subtle")),
                transition=str(chosen_profile.get("transition", "soft_crossfade")),
                text_anim=str(chosen_profile.get("text_anim", "mask_slide_up")),
                duration_scale=duration_scale,
                jitter_px=jitter_px,
            )
        )

    copy_warnings = audit_copy_diversity(scenes, max_chars_per_scene=char_limit)

    return EpisodeAntiHomogenizationPlan(
        episode_id=episode_id,
        seed=base_seed,
        hook_archetype=hook_archetype,
        ending_mode=ending_mode,
        cover_variant=cover_variant,
        scenes=planned_scenes,
        copy_warnings=copy_warnings,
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
    }
    updated = (existing + [entry])[-max_entries:]
    path.write_text(
        json.dumps({"episodes": updated}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
