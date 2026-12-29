"""Procedural canvas & SVG animation presets for AI explainer videos.

Defines deterministic, zero-external-asset drawing and motion specs so
renderers (Canvas / SVG / Python / Studio) can vary visual animations across
episodes and scenes without relying on repetitive templates.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import asdict, dataclass
from typing import Any, Sequence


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
    "moe_expert_router": {
        "category": "architecture",
        "renderer": "svg_canvas",
        "duration_ms": 2400,
        "easing": "cubic-bezier(0.22, 1, 0.36, 1)",
        "loop_mode": "loop",
        "params": {"experts": 8, "active_k": 2, "pulse_speed": 1.25},
    },
    "diffusion_denoise_field": {
        "category": "flow",
        "renderer": "canvas2d",
        "duration_ms": 2900,
        "easing": "cubic-bezier(0.16, 1, 0.3, 1)",
        "loop_mode": "pingpong",
        "params": {"dots": 140, "target_shape": "ring", "noise_decay": 0.85},
    },
    "world_model_physics_grid": {
        "category": "geometry",
        "renderer": "canvas2d",
        "duration_ms": 2600,
        "easing": "ease-in-out",
        "loop_mode": "loop",
        "params": {"cols": 14, "rows": 8, "gravity_wells": 2, "warp_amp": 22},
    },
    "agent_swarm_consensus": {
        "category": "flow",
        "renderer": "canvas2d",
        "duration_ms": 2700,
        "easing": "cubic-bezier(0.19, 1, 0.22, 1)",
        "loop_mode": "loop",
        "params": {"agents": 22, "link_radius": 110, "leader_pulse": True},
    },
    "rlhf_reward_landscape": {
        "category": "math",
        "renderer": "svg_canvas",
        "duration_ms": 2500,
        "easing": "cubic-bezier(0.4, 0, 0.2, 1)",
        "loop_mode": "pingpong",
        "params": {"ridges": 6, "sample_paths": 3, "peak_glow": True},
    },
    "tree_of_thought_branching": {
        "category": "architecture",
        "renderer": "svg_canvas",
        "duration_ms": 2400,
        "easing": "cubic-bezier(0.22, 1, 0.36, 1)",
        "loop_mode": "once_hold",
        "params": {"depth": 4, "branch_factor": 2, "prune_fade": 0.25},
    },
    "memory_hierarchy_pyramid": {
        "category": "comparison",
        "renderer": "svg_canvas",
        "duration_ms": 2200,
        "easing": "cubic-bezier(0.34, 1.56, 0.64, 1)",
        "loop_mode": "once_hold",
        "params": {"tiers": 4, "packet_flow": True, "labels": ["SRAM", "HBM", "RAM", "NVMe"]},
    },
    "latency_waterfall_bars": {
        "category": "proof",
        "renderer": "canvas2d",
        "duration_ms": 2000,
        "easing": "cubic-bezier(0.25, 1, 0.5, 1)",
        "loop_mode": "once_hold",
        "params": {"stages": 6, "baseline_scale": 1.0, "optimized_scale": 0.38},
    },
    "context_window_sliding": {
        "category": "timeline",
        "renderer": "canvas2d",
        "duration_ms": 2300,
        "easing": "linear",
        "loop_mode": "loop",
        "params": {"total_blocks": 18, "window_blocks": 6, "sink_blocks": 2},
    },
    "circuit_board_signal_trace": {
        "category": "code",
        "renderer": "svg_canvas",
        "duration_ms": 2100,
        "easing": "cubic-bezier(0.83, 0, 0.17, 1)",
        "loop_mode": "loop",
        "params": {"traces": 7, "nodes": 12, "packet_glow": 8},
    },
    "fourier_harmonic_synth": {
        "category": "math",
        "renderer": "canvas2d",
        "duration_ms": 3000,
        "easing": "linear",
        "loop_mode": "loop",
        "params": {"harmonics": 5, "base_radius": 52, "wave_samples": 180},
    },
    "cyber_shield_firewall": {
        "category": "metaphor",
        "renderer": "canvas2d",
        "duration_ms": 2200,
        "easing": "cubic-bezier(0.65, 0, 0.35, 1)",
        "loop_mode": "loop",
        "params": {"rings": 3, "threats": 10, "deflect_flash": True},
    },
}

INTENT_TO_ANIMATIONS: dict[str, list[str]] = {
    "hook": [
        "neural_token_stream",
        "sparse_mask_matrix",
        "bezier_morph_ribbon",
        "diffusion_denoise_field",
        "cyber_shield_firewall",
    ],
    "analogy": [
        "pendulum_tradeoff_balance",
        "vector_orbit_clusters",
        "bezier_morph_ribbon",
        "world_model_physics_grid",
        "fourier_harmonic_synth",
    ],
    "mechanism": [
        "kv_cache_ring_buffer",
        "speculative_draft_verify",
        "gradient_descent_contour",
        "moe_expert_router",
        "tree_of_thought_branching",
        "context_window_sliding",
    ],
    "architecture": [
        "kv_cache_ring_buffer",
        "sparse_mask_matrix",
        "diff_hunk_highlighter",
        "moe_expert_router",
        "memory_hierarchy_pyramid",
        "circuit_board_signal_trace",
    ],
    "comparison": [
        "quantization_staircase",
        "pendulum_tradeoff_balance",
        "diff_hunk_highlighter",
        "memory_hierarchy_pyramid",
        "latency_waterfall_bars",
    ],
    "proof": [
        "attention_heatmap_pulse",
        "radar_metric_sweep",
        "quantization_staircase",
        "latency_waterfall_bars",
        "rlhf_reward_landscape",
    ],
    "takeaway": [
        "bezier_morph_ribbon",
        "radar_metric_sweep",
        "gradient_descent_contour",
        "agent_swarm_consensus",
        "fourier_harmonic_synth",
    ],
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


def select_episode_animations(
    intents: Sequence[str],
    *,
    episode_id: str = "episode",
    recent_ids: Sequence[str] | None = None,
) -> list[CanvasAnimationSpec]:
    """Select a non-repeating sequence of procedural animations for an entire episode."""
    used: list[str] = list(recent_ids or [])
    result: list[CanvasAnimationSpec] = []
    for idx, intent in enumerate(intents):
        spec = select_canvas_animation(
            intent,
            episode_id=episode_id,
            scene_index=idx,
            used_ids=used,
        )
        used.append(spec.anim_id)
        result.append(spec)
    return result


def render_svg_snippet(
    spec: CanvasAnimationSpec | str,
    *,
    width: int = 720,
    height: int = 420,
    accent: str = "#38bdf8",
    secondary: str = "#f59e0b",
) -> str:
    """Emit a self-contained animated SVG graphic for pure-HTML/Studio/video rendering."""
    anim_id = spec.anim_id if isinstance(spec, CanvasAnimationSpec) else str(spec)
    entry = ANIMATION_CATALOG.get(anim_id) or ANIMATION_CATALOG["bezier_morph_ribbon"]
    dur = max(1.2, round(int(entry["duration_ms"]) / 1000.0, 2))
    cx, cy = width // 2, height // 2

    if anim_id == "moe_expert_router":
        experts = int(entry["params"].get("experts", 8))
        lines: list[str] = []
        for i in range(experts):
            ey = int(48 + i * ((height - 96) / max(1, experts - 1)))
            active = i in (1, 4)
            color = accent if active else "rgba(148,163,184,0.28)"
            sw = 3.2 if active else 1.4
            dash = f'stroke-dasharray="10 6"><animate attributeName="stroke-dashoffset" from="32" to="0" dur="{dur}s" repeatCount="indefinite"/></path>' if active else "/>"
            lines.append(
                f'<path d="M 110 {cy} C 260 {cy}, 320 {ey}, 560 {ey}" fill="none" stroke="{color}" stroke-width="{sw}" {dash}'
            )
            lines.append(
                f'<rect x="560" y="{ey - 14}" width="110" height="28" rx="8" fill="rgba(15,23,42,0.85)" stroke="{color}" stroke-width="1.8"/>'
            )
        body = (
            f'<circle cx="90" cy="{cy}" r="28" fill="{accent}" fill-opacity="0.2" stroke="{accent}" stroke-width="2.5"/>'
            + "".join(lines)
        )
    elif anim_id == "tree_of_thought_branching":
        nodes = [
            (90, cy, True),
            (250, cy - 95, True),
            (250, cy + 95, False),
            (440, cy - 135, False),
            (440, cy - 45, True),
            (440, cy + 60, False),
            (620, cy - 45, True),
        ]
        edges = [(0, 1, True), (0, 2, False), (1, 3, False), (1, 4, True), (2, 5, False), (4, 6, True)]
        parts = []
        for a, b, ok in edges:
            x1, y1, _ = nodes[a]
            x2, y2, _ = nodes[b]
            col = accent if ok else "rgba(148,163,184,0.3)"
            parts.append(
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="{3 if ok else 1.5}" '
                f'stroke-dasharray="220" stroke-dashoffset="0"><animate attributeName="stroke-dashoffset" from="220" to="0" dur="{dur}s" repeatCount="indefinite"/></line>'
            )
        for x, y, ok in nodes:
            col = secondary if (x == 620) else (accent if ok else "rgba(148,163,184,0.35)")
            parts.append(f'<circle cx="{x}" cy="{y}" r="{14 if ok else 9}" fill="rgba(15,23,42,0.9)" stroke="{col}" stroke-width="2.5"/>')
        body = "".join(parts)
    elif anim_id == "memory_hierarchy_pyramid":
        labels = entry["params"].get("labels", ["SRAM", "HBM", "RAM", "NVMe"])
        parts = []
        tier_h = 62
        start_y = 65
        for i, label in enumerate(labels):
            w = 150 + i * 110
            x = cx - w // 2
            y = start_y + i * (tier_h + 12)
            col = accent if i == 0 else (secondary if i == 1 else "rgba(148,163,184,0.55)")
            parts.append(
                f'<rect x="{x}" y="{y}" width="{w}" height="{tier_h}" rx="12" fill="rgba(15,23,42,0.82)" stroke="{col}" stroke-width="2.2">'
                f'<animate attributeName="opacity" values="0.65;1;0.65" begin="{round(i * 0.25, 2)}s" dur="{dur}s" repeatCount="indefinite"/></rect>'
                f'<text x="{cx}" y="{y + 38}" text-anchor="middle" fill="#f8fafc" font-family="monospace" font-size="18" font-weight="700">{label}</text>'
            )
        body = "".join(parts)
    elif anim_id == "circuit_board_signal_trace":
        traces = [
            f"M 40 90 H 210 L 250 130 H 470 L 510 90 H {width - 40}",
            f"M 40 {cy} H 180 L 220 {cy - 40} H 490 L 540 {cy} H {width - 40}",
            f"M 40 {height - 90} H 240 L 290 {height - 135} H 450 L 500 {height - 90} H {width - 40}",
        ]
        parts = []
        for idx, d in enumerate(traces):
            col = accent if idx % 2 == 0 else secondary
            parts.append(f'<path d="{d}" fill="none" stroke="rgba(148,163,184,0.22)" stroke-width="2"/>')
            parts.append(
                f'<path d="{d}" fill="none" stroke="{col}" stroke-width="3.2" stroke-dasharray="48 160">'
                f'<animate attributeName="stroke-dashoffset" from="208" to="0" dur="{round(dur * (0.85 + idx * 0.15), 2)}s" repeatCount="indefinite"/></path>'
            )
        body = "".join(parts)
    elif anim_id == "kv_cache_ring_buffer":
        slots = int(entry["params"].get("slots", 12))
        r = min(width, height) * 0.34
        parts = [f'<circle cx="{cx}" cy="{cy}" r="{r:.1f}" fill="none" stroke="rgba(148,163,184,0.22)" stroke-width="2"/>']
        for i in range(slots):
            ang = (2 * math.pi * i) / slots - math.pi / 2
            x = cx + math.cos(ang) * r
            y = cy + math.sin(ang) * r
            col = secondary if i == 0 else accent
            parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="{col}" fill-opacity="0.25" stroke="{col}" stroke-width="2">'
                f'<animate attributeName="fill-opacity" values="0.15;0.9;0.15" begin="{round(i * (dur / slots), 2)}s" dur="{dur}s" repeatCount="indefinite"/></circle>'
            )
        body = "".join(parts)
    else:
        # Clean procedural wave / contour fallback usable for any preset
        parts = []
        for i in range(4):
            y0 = cy - 60 + i * 38
            amp = 26 + i * 8
            col = accent if i % 2 == 0 else secondary
            d1 = f"M 30 {y0} Q {width * 0.25:.0f} {y0 - amp} {cx} {y0} T {width - 30} {y0}"
            d2 = f"M 30 {y0} Q {width * 0.25:.0f} {y0 + amp} {cx} {y0} T {width - 30} {y0}"
            parts.append(
                f'<path d="{d1}" fill="none" stroke="{col}" stroke-width="2.6" stroke-opacity="{0.85 - i * 0.14:.2f}">'
                f'<animate attributeName="d" values="{d1};{d2};{d1}" dur="{round(dur + i * 0.35, 2)}s" repeatCount="indefinite"/></path>'
            )
        body = "".join(parts)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" data-anim-id="{anim_id}">'
        f'<rect width="100%" height="100%" fill="transparent"/>'
        f"{body}</svg>"
    )
