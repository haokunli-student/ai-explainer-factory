"""Procedural canvas & SVG animation presets for AI explainer videos.

Defines deterministic, zero-external-asset drawing and motion specs so
renderers (Canvas / SVG / Python / Studio) can vary visual animations across
episodes and scenes without relying on repetitive templates.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class CanvasAnimationSpec:
    anim_id: str
    category: str
    renderer: str
    duration_ms: int
    easing: str
    loop_mode: str
    params: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


ANIMATION_CATALOG: dict[str, dict[str, Any]] = {
    "neural_token_stream": {
        "category": "flow",
        "renderer": "canvas2d",
        "duration_ms": 2400,
        "easing": "cubic-bezier(0.22, 1, 0.36, 1)",
        "loop_mode": "loop",
        "params": {"particles": 36, "trail": 0.25, "speed": 1.1, "color_scheme": "cyan_amber"},
    },
    "attention_heatmap_pulse": {
        "category": "data",
        "renderer": "canvas2d",
        "duration_ms": 2000,
        "easing": "ease-in-out",
        "loop_mode": "pingpong",
        "params": {"rows": 8, "cols": 8, "peak_decay": 0.72, "grid_gap": 4},
    },
    "kv_cache_ring_buffer": {
        "category": "architecture",
        "renderer": "svg_canvas",
        "duration_ms": 2600,
        "easing": "cubic-bezier(0.4, 0, 0.2, 1)",
        "loop_mode": "loop",
        "params": {"slots": 12, "evict_flash": True, "stroke_width": 3},
    },
    "vector_orbit_clusters": {
        "category": "geometry",
        "renderer": "canvas2d",
        "duration_ms": 3000,
        "easing": "linear",
        "loop_mode": "loop",
        "params": {"clusters": 4, "points_per_cluster": 18, "drift_radius": 28},
    },
    "gradient_descent_contour": {
        "category": "math",
        "renderer": "svg_canvas",
        "duration_ms": 2800,
        "easing": "cubic-bezier(0.16, 1, 0.3, 1)",
        "loop_mode": "once_hold",
        "params": {"contours": 7, "steps": 14, "overshoot": 0.12},
    },
    "speculative_draft_verify": {
        "category": "timeline",
        "renderer": "canvas2d",
        "duration_ms": 1800,
        "easing": "cubic-bezier(0.34, 1.56, 0.64, 1)",
        "loop_mode": "loop",
        "params": {"draft_tokens": 5, "accepted_ratio": 0.8, "bar_height": 18},
    },
    "quantization_staircase": {
        "category": "comparison",
        "renderer": "canvas2d",
        "duration_ms": 2200,
        "easing": "cubic-bezier(0.65, 0, 0.35, 1)",
        "loop_mode": "pingpong",
        "params": {"levels": 8, "smooth_overlay": True, "snap_jitter": 2},
    },
    "sparse_mask_matrix": {
        "category": "data",
        "renderer": "canvas2d",
        "duration_ms": 1900,
        "easing": "cubic-bezier(0.83, 0, 0.17, 1)",
        "loop_mode": "loop",
        "params": {"block_size": 16, "sparsity": 0.65, "scan_line": True},
    },
    "bezier_morph_ribbon": {
        "category": "editorial",
        "renderer": "svg_canvas",
        "duration_ms": 2700,
        "easing": "cubic-bezier(0.19, 1, 0.22, 1)",
        "loop_mode": "pingpong",
        "params": {"ribbons": 3, "wave_amp": 42, "blur_glow": 6},
    },
    "radar_metric_sweep": {
        "category": "proof",
        "renderer": "canvas2d",
        "duration_ms": 2300,
        "easing": "cubic-bezier(0.25, 1, 0.5, 1)",
        "loop_mode": "once_hold",
        "params": {"axes": 5, "sweep_angle_deg": 360, "ring_count": 4},
    },
    "diff_hunk_highlighter": {
        "category": "code",
        "renderer": "svg_canvas",
        "duration_ms": 2100,
        "easing": "cubic-bezier(0.22, 1, 0.36, 1)",
        "loop_mode": "once_hold",
        "params": {"lines": 9, "add_color": "#22c55e", "del_color": "#ef4444"},
    },
    "pendulum_tradeoff_balance": {
        "category": "metaphor",
        "renderer": "canvas2d",
        "duration_ms": 2500,
        "easing": "ease-in-out",
        "loop_mode": "pingpong",
        "params": {"max_tilt_deg": 11, "fulcrum_glow": True, "tick_marks": 9},
    },
}

INTENT_TO_ANIMATIONS: dict[str, list[str]] = {
    "hook": ["neural_token_stream", "sparse_mask_matrix", "bezier_morph_ribbon"],
    "analogy": ["pendulum_tradeoff_balance", "vector_orbit_clusters", "bezier_morph_ribbon"],
    "mechanism": ["kv_cache_ring_buffer", "speculative_draft_verify", "gradient_descent_contour"],
    "architecture": ["kv_cache_ring_buffer", "sparse_mask_matrix", "diff_hunk_highlighter"],
    "comparison": ["quantization_staircase", "pendulum_tradeoff_balance", "diff_hunk_highlighter"],
    "proof": ["attention_heatmap_pulse", "radar_metric_sweep", "quantization_staircase"],
    "takeaway": ["bezier_morph_ribbon", "radar_metric_sweep", "gradient_descent_contour"],
}


def list_animation_ids() -> list[str]:
    return list(ANIMATION_CATALOG.keys())


def select_canvas_animation(
    intent: str,
    *,
    episode_id: str = "episode",
    scene_index: int = 0,
    used_ids: list[str] | None = None,
) -> CanvasAnimationSpec:
    """Pick a procedural canvas/SVG animation spec avoiding recent duplicates."""
    normalized = (intent or "mechanism").strip().lower()
    candidates = INTENT_TO_ANIMATIONS.get(normalized) or list_animation_ids()
    recent = set(used_ids or [])

    filtered = [anim_id for anim_id in candidates if anim_id not in recent]
    if not filtered:
        filtered = [anim_id for anim_id in ANIMATION_CATALOG if anim_id not in recent]
    pool = filtered or list(ANIMATION_CATALOG.keys())

    digest = hashlib.sha256(f"{episode_id}:{scene_index}:{normalized}".encode("utf-8")).hexdigest()
    chosen_id = pool[int(digest[:10], 16) % len(pool)]
    entry = ANIMATION_CATALOG[chosen_id]

    return CanvasAnimationSpec(
        anim_id=chosen_id,
        category=str(entry["category"]),
        renderer=str(entry["renderer"]),
        duration_ms=int(entry["duration_ms"]),
        easing=str(entry["easing"]),
        loop_mode=str(entry["loop_mode"]),
        params=dict(entry["params"]),
    )
