"""Procedural canvas & SVG animation presets for AI explainer videos.

Defines deterministic, zero-external-asset drawing and motion specs (24 presets)
plus standalone animated SVG snippet generation so renderers (Canvas2D / SVG /
Python / Studio / HyperFrames) can vary visual animations across episodes and
scenes without relying on repetitive templates.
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
    # --- Expanded procedural animation pack (12 new presets) ---
    "moe_router_gate": {
        "category": "architecture",
        "renderer": "canvas2d",
        "duration_ms": 2200,
        "easing": "cubic-bezier(0.22, 1, 0.36, 1)",
        "loop_mode": "loop",
        "params": {"experts": 8, "active_top_k": 2, "pulse_speed": 1.3},
    },
    "diffusion_denoise_grid": {
        "category": "flow",
        "renderer": "canvas2d",
        "duration_ms": 2800,
        "easing": "cubic-bezier(0.16, 1, 0.3, 1)",
        "loop_mode": "pingpong",
        "params": {"cells": 14, "noise_steps": 6, "target_shape": "diamond"},
    },
    "mcp_tool_handshake": {
        "category": "architecture",
        "renderer": "svg_canvas",
        "duration_ms": 2400,
        "easing": "cubic-bezier(0.4, 0, 0.2, 1)",
        "loop_mode": "loop",
        "params": {"servers": 4, "packet_speed": 1.2, "bidirectional": True},
    },
    "rlhf_reward_wave": {
        "category": "math",
        "renderer": "canvas2d",
        "duration_ms": 2600,
        "easing": "ease-in-out",
        "loop_mode": "pingpong",
        "params": {"kl_bound": 0.35, "peaks": 2, "samples": 48},
    },
    "context_window_sliding": {
        "category": "timeline",
        "renderer": "canvas2d",
        "duration_ms": 2100,
        "easing": "cubic-bezier(0.25, 1, 0.5, 1)",
        "loop_mode": "loop",
        "params": {"total_tokens": 16, "window_size": 6, "fade_evicted": True},
    },
    "agent_swarm_mesh": {
        "category": "flow",
        "renderer": "canvas2d",
        "duration_ms": 2900,
        "easing": "linear",
        "loop_mode": "loop",
        "params": {"agents": 10, "link_radius": 0.36, "broadcast_rings": 3},
    },
    "gpu_tensor_systolic": {
        "category": "architecture",
        "renderer": "canvas2d",
        "duration_ms": 1800,
        "easing": "cubic-bezier(0.83, 0, 0.17, 1)",
        "loop_mode": "loop",
        "params": {"grid": 6, "wave_diagonal": True, "mac_flash": True},
    },
    "rag_retrieval_beam": {
        "category": "data",
        "renderer": "svg_canvas",
        "duration_ms": 2300,
        "easing": "cubic-bezier(0.22, 1, 0.36, 1)",
        "loop_mode": "loop",
        "params": {"chunks": 10, "top_k": 3, "beam_glow": True},
    },
    "guardrail_shield_filter": {
        "category": "metaphor",
        "renderer": "svg_canvas",
        "duration_ms": 2100,
        "easing": "cubic-bezier(0.34, 1.56, 0.64, 1)",
        "loop_mode": "loop",
        "params": {"streams": 7, "block_ratio": 0.4, "hex_shield": True},
    },
    "scaling_law_log_curve": {
        "category": "proof",
        "renderer": "svg_canvas",
        "duration_ms": 2500,
        "easing": "cubic-bezier(0.16, 1, 0.3, 1)",
        "loop_mode": "once_hold",
        "params": {"exponent": -0.34, "milestones": 4, "show_grid": True},
    },
    "tree_of_thought_branch": {
        "category": "mechanism",
        "renderer": "svg_canvas",
        "duration_ms": 2700,
        "easing": "cubic-bezier(0.19, 1, 0.22, 1)",
        "loop_mode": "once_hold",
        "params": {"depth": 3, "branch_factor": 3, "prune_dead_ends": True},
    },
    "audio_fft_kinetic_bars": {
        "category": "editorial",
        "renderer": "canvas2d",
        "duration_ms": 1600,
        "easing": "cubic-bezier(0.34, 1.56, 0.64, 1)",
        "loop_mode": "loop",
        "params": {"bars": 28, "peak_hold": True, "bass_halo": True},
    },
}

INTENT_TO_ANIMATIONS: dict[str, list[str]] = {
    "hook": [
        "neural_token_stream",
        "sparse_mask_matrix",
        "bezier_morph_ribbon",
        "diffusion_denoise_grid",
        "audio_fft_kinetic_bars",
        "agent_swarm_mesh",
    ],
    "analogy": [
        "pendulum_tradeoff_balance",
        "vector_orbit_clusters",
        "bezier_morph_ribbon",
        "guardrail_shield_filter",
        "context_window_sliding",
    ],
    "mechanism": [
        "kv_cache_ring_buffer",
        "speculative_draft_verify",
        "gradient_descent_contour",
        "moe_router_gate",
        "tree_of_thought_branch",
        "rlhf_reward_wave",
    ],
    "architecture": [
        "kv_cache_ring_buffer",
        "sparse_mask_matrix",
        "diff_hunk_highlighter",
        "moe_router_gate",
        "mcp_tool_handshake",
        "gpu_tensor_systolic",
    ],
    "comparison": [
        "quantization_staircase",
        "pendulum_tradeoff_balance",
        "diff_hunk_highlighter",
        "rlhf_reward_wave",
        "context_window_sliding",
    ],
    "proof": [
        "attention_heatmap_pulse",
        "radar_metric_sweep",
        "quantization_staircase",
        "scaling_law_log_curve",
        "rag_retrieval_beam",
    ],
    "takeaway": [
        "bezier_morph_ribbon",
        "radar_metric_sweep",
        "gradient_descent_contour",
        "scaling_law_log_curve",
        "audio_fft_kinetic_bars",
    ],
    "myth_bust": [
        "guardrail_shield_filter",
        "pendulum_tradeoff_balance",
        "quantization_staircase",
        "diff_hunk_highlighter",
    ],
    "reflection": [
        "bezier_morph_ribbon",
        "vector_orbit_clusters",
        "rlhf_reward_wave",
    ],
    "overview": [
        "agent_swarm_mesh",
        "mcp_tool_handshake",
        "neural_token_stream",
        "rag_retrieval_beam",
    ],
    "context": [
        "context_window_sliding",
        "diffusion_denoise_grid",
        "tree_of_thought_branch",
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


def render_svg_snippet(
    anim_id: str,
    *,
    width: int = 1080,
    height: int = 640,
    accent: str = "#38bdf8",
    secondary: str = "#f59e0b",
) -> str:
    """Generate a self-contained animated SVG snippet for Python/HTML renderers."""
    spec = ANIMATION_CATALOG.get(anim_id) or ANIMATION_CATALOG["neural_token_stream"]
    dur_s = max(0.8, round(int(spec["duration_ms"]) / 1000.0, 2))
    cx, cy = width // 2, height // 2

    if anim_id == "mcp_tool_handshake":
        nodes = [
            (int(width * 0.8), int(height * 0.22), "GitHub"),
            (int(width * 0.8), int(height * 0.42), "Drive"),
            (int(width * 0.8), int(height * 0.62), "Search"),
            (int(width * 0.8), int(height * 0.82), "Code"),
        ]
        host_x, host_y = int(width * 0.22), cy
        lines = []
        for idx, (nx, ny, label) in enumerate(nodes):
            delay = round(idx * 0.25, 2)
            lines.append(
                f'<path d="M {host_x} {host_y} C {cx} {host_y}, {cx} {ny}, {nx} {ny}" '
                f'fill="none" stroke="{accent}" stroke-opacity="0.35" stroke-width="3" '
                f'stroke-dasharray="10 8">'
                f'<animate attributeName="stroke-dashoffset" from="36" to="0" '
                f'dur="{dur_s}s" begin="{delay}s" repeatCount="indefinite"/></path>'
                f'<circle cx="{nx}" cy="{ny}" r="22" fill="#0f172a" stroke="{secondary}" stroke-width="3"/>'
                f'<text x="{nx}" y="{ny + 5}" text-anchor="middle" fill="#e2e8f0" font-size="13" font-family="monospace">{label}</text>'
            )
        body = "".join(lines) + (
            f'<circle cx="{host_x}" cy="{host_y}" r="42" fill="#0f172a" stroke="{accent}" stroke-width="4">'
            f'<animate attributeName="r" values="40;46;40" dur="{dur_s}s" repeatCount="indefinite"/></circle>'
            f'<text x="{host_x}" y="{host_y + 6}" text-anchor="middle" fill="#f8fafc" font-size="16" font-weight="700">MCP</text>'
        )
    elif anim_id == "scaling_law_log_curve":
        path_d = (
            f"M {int(width*0.14)} {int(height*0.18)} "
            f"Q {int(width*0.36)} {int(height*0.56)} {int(width*0.88)} {int(height*0.82)}"
        )
        body = (
            f'<line x1="{int(width*0.12)}" y1="{int(height*0.85)}" x2="{int(width*0.9)}" y2="{int(height*0.85)}" stroke="#475569" stroke-width="2"/>'
            f'<line x1="{int(width*0.12)}" y1="{int(height*0.12)}" x2="{int(width*0.12)}" y2="{int(height*0.85)}" stroke="#475569" stroke-width="2"/>'
            f'<path d="{path_d}" fill="none" stroke="{accent}" stroke-width="5" stroke-dasharray="1200" stroke-dashoffset="1200">'
            f'<animate attributeName="stroke-dashoffset" from="1200" to="0" dur="{dur_s}s" fill="freeze"/></path>'
            f'<circle cx="{int(width*0.52)}" cy="{int(height*0.64)}" r="10" fill="{secondary}">'
            f'<animate attributeName="r" values="8;14;8" dur="1.4s" repeatCount="indefinite"/></circle>'
        )
    elif anim_id == "guardrail_shield_filter":
        hex_r = min(width, height) // 5
        pts = " ".join(
            f"{int(cx + hex_r * x)},{int(cy + hex_r * y)}"
            for x, y in ((0, -1), (0.87, -0.5), (0.87, 0.5), (0, 1), (-0.87, 0.5), (-0.87, -0.5))
        )
        body = (
            f'<polygon points="{pts}" fill="{accent}" fill-opacity="0.14" stroke="{accent}" stroke-width="4">'
            f'<animate attributeName="stroke-opacity" values="0.45;1;0.45" dur="{dur_s}s" repeatCount="indefinite"/></polygon>'
            f'<line x1="60" y1="{cy - 40}" x2="{cx - hex_r}" y2="{cy - 10}" stroke="#ef4444" stroke-width="4" stroke-dasharray="12 8">'
            f'<animate attributeName="stroke-dashoffset" from="40" to="0" dur="1.1s" repeatCount="indefinite"/></line>'
            f'<line x1="{cx + hex_r}" y1="{cy + 10}" x2="{width - 60}" y2="{cy + 10}" stroke="#22c55e" stroke-width="4" stroke-dasharray="12 8">'
            f'<animate attributeName="stroke-dashoffset" from="40" to="0" dur="1.1s" repeatCount="indefinite"/></line>'
        )
    elif anim_id == "tree_of_thought_branch":
        root_x, root_y = cx, int(height * 0.14)
        mid_xs = [int(width * 0.26), cx, int(width * 0.74)]
        mid_y = int(height * 0.48)
        leaf_y = int(height * 0.82)
        parts = [f'<circle cx="{root_x}" cy="{root_y}" r="16" fill="{accent}"/>']
        for i, mx in enumerate(mid_xs):
            col = secondary if i == 1 else "#64748b"
            parts.append(
                f'<line x1="{root_x}" y1="{root_y}" x2="{mx}" y2="{mid_y}" stroke="{col}" stroke-width="{4 if i == 1 else 2}"/>'
                f'<circle cx="{mx}" cy="{mid_y}" r="13" fill="{col}"/>'
            )
            for dx in (-70, 70):
                lx = mx + dx
                win = i == 1 and dx > 0
                lcol = "#22c55e" if win else "#334155"
                parts.append(
                    f'<line x1="{mx}" y1="{mid_y}" x2="{lx}" y2="{leaf_y}" stroke="{lcol}" stroke-width="{4 if win else 2}"/>'
                    f'<circle cx="{lx}" cy="{leaf_y}" r="{14 if win else 9}" fill="{lcol}"/>'
                )
        body = "".join(parts)
    else:
        rings = []
        for i in range(4):
            r = 54 + i * 52
            rings.append(
                f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{accent if i % 2 == 0 else secondary}" '
                f'stroke-opacity="{round(0.75 - i * 0.14, 2)}" stroke-width="3" stroke-dasharray="18 14">'
                f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" '
                f'to="{360 if i % 2 == 0 else -360} {cx} {cy}" dur="{round(dur_s * (1.2 + i * 0.4), 2)}s" repeatCount="indefinite"/>'
                f'</circle>'
            )
        body = "".join(rings) + f'<circle cx="{cx}" cy="{cy}" r="14" fill="{secondary}"/>'

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" data-anim-id="{anim_id}">'
        f'<rect width="100%" height="100%" fill="#020617" rx="16"/>'
        f'{body}</svg>'
    )
