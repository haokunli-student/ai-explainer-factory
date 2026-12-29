"""Procedural canvas & SVG animation presets and renderers for AI explainer videos.

Defines deterministic, zero-external-asset drawing and motion specs (24 presets)
plus procedural SVG and Canvas2D JS code generators so renderers (Canvas / SVG /
Python / HyperFrames / Studio) can draw genuinely varied visual animations across
episodes and scenes without relying on repetitive templates.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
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
    # --- Original 12 presets (preserved for backwards compatibility) ---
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
    # --- 12 new procedural presets (v2 anti-homogenization pack) ---
    "diffusion_denoise_grid": {
        "category": "generative",
        "renderer": "canvas2d",
        "duration_ms": 2600,
        "easing": "cubic-bezier(0.22, 1, 0.36, 1)",
        "loop_mode": "pingpong",
        "params": {"grid": 12, "noise_decay": 0.85, "reveal_wave": "diagonal"},
    },
    "moe_router_switchboard": {
        "category": "architecture",
        "renderer": "svg_canvas",
        "duration_ms": 2100,
        "easing": "cubic-bezier(0.34, 1.56, 0.64, 1)",
        "loop_mode": "loop",
        "params": {"experts": 6, "active_k": 2, "pulse_speed": 1.3},
    },
    "agent_tool_call_graph": {
        "category": "workflow",
        "renderer": "svg_canvas",
        "duration_ms": 2500,
        "easing": "cubic-bezier(0.16, 1, 0.3, 1)",
        "loop_mode": "loop",
        "params": {"nodes": 5, "hops": 4, "packet_glow": True},
    },
    "context_window_sliding_lens": {
        "category": "mechanism",
        "renderer": "canvas2d",
        "duration_ms": 2400,
        "easing": "cubic-bezier(0.4, 0, 0.2, 1)",
        "loop_mode": "loop",
        "params": {"tape_tokens": 20, "window_size": 6, "evict_alpha": 0.22},
    },
    "rag_retrieval_beam": {
        "category": "data",
        "renderer": "canvas2d",
        "duration_ms": 2200,
        "easing": "cubic-bezier(0.19, 1, 0.22, 1)",
        "loop_mode": "loop",
        "params": {"shards": 9, "top_k": 3, "beam_width": 2.5},
    },
    "transformer_layer_stack": {
        "category": "architecture",
        "renderer": "svg_canvas",
        "duration_ms": 2700,
        "easing": "cubic-bezier(0.25, 1, 0.5, 1)",
        "loop_mode": "loop",
        "params": {"layers": 5, "skip_arcs": True, "iso_skew": 18},
    },
    "rlhf_reward_pendulum": {
        "category": "metaphor",
        "renderer": "canvas2d",
        "duration_ms": 2300,
        "easing": "cubic-bezier(0.34, 1.56, 0.64, 1)",
        "loop_mode": "pingpong",
        "params": {"target_zone": 0.16, "damping": 0.78, "needle_glow": True},
    },
    "loss_landscape_wave": {
        "category": "math",
        "renderer": "canvas2d",
        "duration_ms": 2900,
        "easing": "ease-in-out",
        "loop_mode": "loop",
        "params": {"ribs": 10, "amp": 26, "marble_trail": 12},
    },
    "kinetic_shockwave_ring": {
        "category": "beat_sync",
        "renderer": "canvas2d",
        "duration_ms": 1500,
        "easing": "cubic-bezier(0.22, 1, 0.36, 1)",
        "loop_mode": "loop",
        "params": {"rings": 5, "sparks": 24, "beat_gain": 1.45},
    },
    "cyber_hud_reticle": {
        "category": "editorial",
        "renderer": "svg_canvas",
        "duration_ms": 2800,
        "easing": "linear",
        "loop_mode": "loop",
        "params": {"ticks": 24, "brackets": 4, "spin_deg": 90},
    },
    "split_screen_benchmark_bars": {
        "category": "comparison",
        "renderer": "canvas2d",
        "duration_ms": 2000,
        "easing": "cubic-bezier(0.34, 1.56, 0.64, 1)",
        "loop_mode": "once_hold",
        "params": {"pairs": 4, "delta_badge": True, "spring_overshoot": 0.14},
    },
    "typewriter_diff_terminal": {
        "category": "code",
        "renderer": "svg_canvas",
        "duration_ms": 2400,
        "easing": "steps(24, end)",
        "loop_mode": "once_hold",
        "params": {"rows": 7, "cursor_blink_ms": 520, "status_pill": "PASS"},
    },
}

INTENT_TO_ANIMATIONS: dict[str, list[str]] = {
    "hook": [
        "neural_token_stream",
        "sparse_mask_matrix",
        "bezier_morph_ribbon",
        "kinetic_shockwave_ring",
        "diffusion_denoise_grid",
        "cyber_hud_reticle",
    ],
    "analogy": [
        "pendulum_tradeoff_balance",
        "vector_orbit_clusters",
        "bezier_morph_ribbon",
        "rlhf_reward_pendulum",
        "context_window_sliding_lens",
    ],
    "mechanism": [
        "kv_cache_ring_buffer",
        "speculative_draft_verify",
        "gradient_descent_contour",
        "context_window_sliding_lens",
        "moe_router_switchboard",
        "loss_landscape_wave",
    ],
    "architecture": [
        "kv_cache_ring_buffer",
        "sparse_mask_matrix",
        "diff_hunk_highlighter",
        "moe_router_switchboard",
        "transformer_layer_stack",
        "agent_tool_call_graph",
    ],
    "workflow": [
        "agent_tool_call_graph",
        "speculative_draft_verify",
        "rag_retrieval_beam",
        "typewriter_diff_terminal",
    ],
    "comparison": [
        "quantization_staircase",
        "pendulum_tradeoff_balance",
        "diff_hunk_highlighter",
        "split_screen_benchmark_bars",
        "rlhf_reward_pendulum",
    ],
    "proof": [
        "attention_heatmap_pulse",
        "radar_metric_sweep",
        "quantization_staircase",
        "split_screen_benchmark_bars",
        "rag_retrieval_beam",
    ],
    "myth_bust": [
        "kinetic_shockwave_ring",
        "split_screen_benchmark_bars",
        "rlhf_reward_pendulum",
        "cyber_hud_reticle",
    ],
    "beat_drop": [
        "kinetic_shockwave_ring",
        "neural_token_stream",
        "diffusion_denoise_grid",
        "cyber_hud_reticle",
    ],
    "reflection": [
        "bezier_morph_ribbon",
        "loss_landscape_wave",
        "vector_orbit_clusters",
        "pendulum_tradeoff_balance",
    ],
    "overview": [
        "transformer_layer_stack",
        "agent_tool_call_graph",
        "vector_orbit_clusters",
        "radar_metric_sweep",
    ],
    "takeaway": [
        "bezier_morph_ribbon",
        "radar_metric_sweep",
        "gradient_descent_contour",
        "cyber_hud_reticle",
        "typewriter_diff_terminal",
    ],
}


def list_animation_ids() -> list[str]:
    return list(ANIMATION_CATALOG.keys())


def get_animation_spec(anim_id: str) -> CanvasAnimationSpec:
    entry = ANIMATION_CATALOG[anim_id]
    return CanvasAnimationSpec(
        anim_id=anim_id,
        category=str(entry["category"]),
        renderer=str(entry["renderer"]),
        duration_ms=int(entry["duration_ms"]),
        easing=str(entry["easing"]),
        loop_mode=str(entry["loop_mode"]),
        params=dict(entry["params"]),
    )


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
    return get_animation_spec(chosen_id)


def select_episode_animations(
    intents: Sequence[str],
    *,
    episode_id: str = "episode",
    recent_ids: Sequence[str] | None = None,
) -> list[CanvasAnimationSpec]:
    """Select a full sequence of animations for an episode with zero intra-episode repeats."""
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


def render_svg_animation(
    spec: CanvasAnimationSpec,
    *,
    width: int = 640,
    height: int = 360,
    accent: str = "#38bdf8",
    secondary: str = "#f59e0b",
    bg: str = "transparent",
) -> str:
    """Generate a self-contained procedural animated SVG snippet for the given spec."""
    dur = max(0.8, spec.duration_ms / 1000.0)
    cx, cy = width / 2.0, height / 2.0
    uid = f"anim_{hashlib.md5(spec.anim_id.encode('utf-8')).hexdigest()[:8]}"

    body = ""
    extra_css = ""

    if spec.anim_id == "kv_cache_ring_buffer":
        slots = int(spec.params.get("slots", 12))
        radius = min(width, height) * 0.30
        items = []
        for i in range(slots):
            angle = (2 * math.pi * i) / slots - math.pi / 2
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            delay = round((dur / slots) * i, 2)
            items.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="{accent}" opacity="0.25">'
                f'<animate attributeName="opacity" values="0.2;1;0.2" dur="{dur:.2f}s" '
                f'begin="{delay}s" repeatCount="indefinite"/></circle>'
            )
        body = (
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" fill="none" '
            f'stroke="{accent}" stroke-opacity="0.25" stroke-width="3" stroke-dasharray="8 6"/>'
            + "".join(items)
        )
    elif spec.anim_id == "moe_router_switchboard":
        experts = int(spec.params.get("experts", 6))
        sx = width * 0.18
        ex = width * 0.80
        lines = []
        for i in range(experts):
            ey = height * (0.16 + 0.68 * (i / max(1, experts - 1)))
            active = i in (1, 4)
            color = secondary if active else accent
            op = "0.95" if active else "0.28"
            lines.append(
                f'<path d="M {sx:.1f} {cy:.1f} C {cx:.1f} {cy:.1f}, {cx:.1f} {ey:.1f}, {ex:.1f} {ey:.1f}" '
                f'fill="none" stroke="{color}" stroke-width="{"3" if active else "1.5"}" '
                f'stroke-opacity="{op}" stroke-dasharray="10 8">'
                f'<animate attributeName="stroke-dashoffset" from="36" to="0" '
                f'dur="{dur * (0.7 if active else 1.5):.2f}s" repeatCount="indefinite"/></path>'
                f'<rect x="{ex:.1f}" y="{ey - 12:.1f}" width="64" height="24" rx="6" '
                f'fill="{color}" fill-opacity="{"0.25" if active else "0.10"}" stroke="{color}"/>'
            )
        body = (
            f'<circle cx="{sx:.1f}" cy="{cy:.1f}" r="22" fill="{accent}" fill-opacity="0.2" '
            f'stroke="{accent}" stroke-width="2.5"/>' + "".join(lines)
        )
    elif spec.anim_id == "agent_tool_call_graph":
        nodes = [
            (width * 0.20, cy, "PLAN"),
            (width * 0.45, height * 0.26, "SEARCH"),
            (width * 0.45, height * 0.74, "CODE"),
            (width * 0.76, cy, "VERIFY"),
        ]
        edges = [(0, 1), (0, 2), (1, 3), (2, 3), (3, 0)]
        parts = []
        for idx, (a, b) in enumerate(edges):
            x1, y1, _ = nodes[a]
            x2, y2, _ = nodes[b]
            parts.append(
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                f'stroke="{accent}" stroke-opacity="0.45" stroke-width="2" stroke-dasharray="6 6">'
                f'<animate attributeName="stroke-dashoffset" from="24" to="0" '
                f'dur="{dur:.2f}s" begin="{idx * 0.18:.2f}s" repeatCount="indefinite"/></line>'
            )
        for x, y, label in nodes:
            parts.append(
                f'<rect x="{x - 42:.1f}" y="{y - 18:.1f}" width="84" height="36" rx="10" '
                f'fill="#0f172a" stroke="{secondary}" stroke-width="2"/>'
                f'<text x="{x:.1f}" y="{y + 5:.1f}" fill="#e2e8f0" font-size="12" '
                f'font-family="monospace" text-anchor="middle">{label}</text>'
            )
        body = "".join(parts)
    elif spec.anim_id == "transformer_layer_stack":
        layers = int(spec.params.get("layers", 5))
        parts = []
        for i in range(layers):
            y = height * 0.76 - i * (height * 0.13)
            delay = round(i * 0.22, 2)
            parts.append(
                f'<polygon points="{cx - 120:.1f},{y:.1f} {cx:.1f},{y - 26:.1f} '
                f'{cx + 120:.1f},{y:.1f} {cx:.1f},{y + 26:.1f}" '
                f'fill="{accent}" fill-opacity="0.14" stroke="{accent}" stroke-width="2">'
                f'<animate attributeName="fill-opacity" values="0.10;0.38;0.10" '
                f'dur="{dur:.2f}s" begin="{delay}s" repeatCount="indefinite"/></polygon>'
            )
        parts.append(
            f'<path d="M {cx + 126:.1f} {height * 0.76:.1f} C {cx + 190:.1f} {cy:.1f}, '
            f'{cx + 190:.1f} {cy:.1f}, {cx + 126:.1f} {height * 0.24:.1f}" '
            f'fill="none" stroke="{secondary}" stroke-width="2.5" stroke-dasharray="8 6">'
            f'<animate attributeName="stroke-dashoffset" from="28" to="0" dur="{dur:.2f}s" repeatCount="indefinite"/></path>'
        )
        body = "".join(parts)
    elif spec.anim_id == "cyber_hud_reticle":
        r1 = min(width, height) * 0.30
        r2 = min(width, height) * 0.20
        body = (
            f'<g transform="translate({cx:.1f},{cy:.1f})">'
            f'<circle r="{r1:.1f}" fill="none" stroke="{accent}" stroke-width="2" stroke-dasharray="18 10">'
            f'<animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="{dur * 2:.2f}s" repeatCount="indefinite"/></circle>'
            f'<circle r="{r2:.1f}" fill="none" stroke="{secondary}" stroke-width="2" stroke-dasharray="6 8">'
            f'<animateTransform attributeName="transform" type="rotate" from="360" to="0" dur="{dur * 1.4:.2f}s" repeatCount="indefinite"/></circle>'
            f'<line x1="-22" y1="0" x2="22" y2="0" stroke="{secondary}" stroke-width="2"/>'
            f'<line x1="0" y1="-22" x2="0" y2="22" stroke="{secondary}" stroke-width="2"/>'
            f'</g>'
        )
    elif spec.anim_id in ("diff_hunk_highlighter", "typewriter_diff_terminal"):
        add_c = str(spec.params.get("add_color", "#22c55e"))
        del_c = str(spec.params.get("del_color", "#ef4444"))
        rows = int(spec.params.get("rows", spec.params.get("lines", 7)))
        parts = [
            f'<rect x="{width * 0.12:.1f}" y="{height * 0.14:.1f}" width="{width * 0.76:.1f}" '
            f'height="{height * 0.72:.1f}" rx="12" fill="#0b1220" stroke="{accent}" stroke-opacity="0.4"/>'
        ]
        for i in range(rows):
            ry = height * 0.22 + i * (height * 0.085)
            kind = "+" if i % 3 == 1 else ("-" if i % 3 == 2 else " ")
            bar_c = add_c if kind == "+" else (del_c if kind == "-" else accent)
            bar_w = width * (0.34 + ((i * 19) % 28) / 100.0)
            parts.append(
                f'<rect x="{width * 0.17:.1f}" y="{ry:.1f}" width="{bar_w:.1f}" height="12" rx="4" '
                f'fill="{bar_c}" fill-opacity="0.75">'
                f'<animate attributeName="width" from="0" to="{bar_w:.1f}" dur="{dur * 0.45:.2f}s" '
                f'begin="{i * 0.16:.2f}s" fill="freeze"/></rect>'
            )
        body = "".join(parts)
    else:
        # Procedural concentric + ribbon fallback for any canvas2d spec exported as SVG
        rings = []
        for i in range(1, 5):
            r = min(width, height) * (0.09 * i)
            color = accent if i % 2 else secondary
            rings.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" stroke="{color}" '
                f'stroke-width="2" stroke-opacity="{0.9 - i * 0.16:.2f}" stroke-dasharray="12 8">'
                f'<animateTransform attributeName="transform" type="rotate" '
                f'from="0 {cx:.1f} {cy:.1f}" to="{360 if i % 2 else -360} {cx:.1f} {cy:.1f}" '
                f'dur="{dur + i * 0.5:.2f}s" repeatCount="indefinite"/></circle>'
            )
        body = "".join(rings)

    bg_rect = (
        ""
        if bg == "transparent"
        else f'<rect width="{width}" height="{height}" fill="{bg}"/>'
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" data-anim-id="{spec.anim_id}" id="{uid}">'
        f"<style>{extra_css}</style>{bg_rect}{body}</svg>"
    )


def render_canvas2d_runtime_js(spec: CanvasAnimationSpec) -> str:
    """Return a self-contained JS snippet exposing drawFrame(ctx, w, h, t, beatPulse)."""
    cfg_json = json.dumps(spec.to_dict(), ensure_ascii=False)
    return f"""// Auto-generated procedural Canvas2D renderer for {spec.anim_id}
export const SPEC = {cfg_json};

export function drawFrame(ctx, w, h, t, beatPulse = 0) {{
  const cx = w * 0.5;
  const cy = h * 0.5;
  const pulse = 1 + beatPulse * 0.18;
  ctx.save();
  ctx.clearRect(0, 0, w, h);

  const accent = '#38bdf8';
  const secondary = '#f59e0b';
  const emerald = '#22c55e';
  const id = SPEC.anim_id;

  if (id === 'kinetic_shockwave_ring') {{
    const rings = SPEC.params.rings || 5;
    for (let i = 0; i < rings; i++) {{
      const p = ((t * 0.9 + i / rings) % 1);
      const r = p * Math.min(w, h) * 0.44 * pulse;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.strokeStyle = i % 2 === 0 ? accent : secondary;
      ctx.globalAlpha = (1 - p) * 0.85;
      ctx.lineWidth = 3 * (1 - p) + 1;
      ctx.stroke();
    }}
  }} else if (id === 'diffusion_denoise_grid') {{
    const g = SPEC.params.grid || 12;
    const size = Math.min(w, h) * 0.64;
    const cell = size / g;
    const ox = cx - size / 2;
    const oy = cy - size / 2;
    const wave = (Math.sin(t * 2.1) + 1) * 0.5;
    for (let r = 0; r < g; r++) {{
      for (let c = 0; c < g; c++) {{
        const diag = (r + c) / (2 * g);
        const clean = Math.max(0, Math.min(1, (wave * 1.4 - diag) * 2.2));
        const jitter = (1 - clean) * Math.sin(r * 13.7 + c * 7.3 + t * 9) * 5;
        ctx.fillStyle = clean > 0.5 ? accent : secondary;
        ctx.globalAlpha = 0.22 + clean * 0.72;
        ctx.fillRect(ox + c * cell + 2 + jitter, oy + r * cell + 2, cell - 4, cell - 4);
      }}
    }}
  }} else if (id === 'context_window_sliding_lens') {{
    const n = SPEC.params.tape_tokens || 20;
    const win = SPEC.params.window_size || 6;
    const cellW = (w * 0.82) / n;
    const startX = w * 0.09;
    const head = (t * 2.8) % (n - win + 1);
    for (let i = 0; i < n; i++) {{
      const inside = i >= head && i <= head + win;
      ctx.fillStyle = inside ? accent : '#64748b';
      ctx.globalAlpha = inside ? 0.92 : 0.22;
      const bh = inside ? 56 * pulse : 34;
      ctx.fillRect(startX + i * cellW + 2, cy - bh / 2, cellW - 4, bh);
    }}
    ctx.strokeStyle = secondary;
    ctx.globalAlpha = 0.95;
    ctx.lineWidth = 2.5;
    ctx.strokeRect(startX + head * cellW, cy - 42, win * cellW, 84);
  }} else if (id === 'rag_retrieval_beam') {{
    const shards = SPEC.params.shards || 9;
    const qx = w * 0.16;
    ctx.fillStyle = secondary;
    ctx.beginPath();
    ctx.arc(qx, cy, 14 * pulse, 0, Math.PI * 2);
    ctx.fill();
    for (let i = 0; i < shards; i++) {{
      const sx = w * 0.78;
      const sy = h * (0.14 + 0.72 * (i / (shards - 1)));
      const score = (Math.sin(t * 2.4 + i * 1.3) + 1) * 0.5;
      const hit = score > 0.68;
      ctx.beginPath();
      ctx.moveTo(qx + 14, cy);
      ctx.lineTo(sx - 18, sy);
      ctx.strokeStyle = hit ? accent : '#475569';
      ctx.globalAlpha = hit ? 0.85 : 0.18;
      ctx.lineWidth = hit ? 2.5 : 1;
      ctx.stroke();
      ctx.fillStyle = hit ? emerald : '#334155';
      ctx.globalAlpha = hit ? 0.95 : 0.4;
      ctx.fillRect(sx - 16, sy - 8, 44, 16);
    }}
  }} else if (id === 'split_screen_benchmark_bars') {{
    const pairs = SPEC.params.pairs || 4;
    const p = Math.min(1, (t % 2.4) / 1.4);
    const ease = 1 - Math.pow(1 - p, 3);
    for (let i = 0; i < pairs; i++) {{
      const y = h * (0.24 + i * 0.16);
      const leftW = w * (0.16 + 0.12 * ((i + 1) % 3)) * ease;
      const rightW = w * (0.28 + 0.08 * ((i + 2) % 3)) * ease * pulse;
      ctx.fillStyle = '#64748b';
      ctx.fillRect(cx - leftW - 10, y, leftW, 20);
      ctx.fillStyle = accent;
      ctx.fillRect(cx + 10, y, rightW, 20);
    }}
  }} else if (id === 'loss_landscape_wave') {{
    const ribs = SPEC.params.ribs || 10;
    const amp = SPEC.params.amp || 26;
    for (let r = 0; r < ribs; r++) {{
      ctx.beginPath();
      const baseY = h * (0.26 + r * 0.055);
      for (let x = w * 0.12; x <= w * 0.88; x += 8) {{
        const nx = (x - cx) / (w * 0.35);
        const y = baseY + Math.sin(nx * 3 + t * 1.8 + r * 0.5) * amp * Math.exp(-nx * nx * 0.4);
        if (x === w * 0.12) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }}
      ctx.strokeStyle = r % 2 === 0 ? accent : secondary;
      ctx.globalAlpha = 0.25 + (r / ribs) * 0.65;
      ctx.lineWidth = 1.8;
      ctx.stroke();
    }}
  }} else {{
    const count = SPEC.params.particles || 28;
    for (let i = 0; i < count; i++) {{
      const a = (i / count) * Math.PI * 2 + t * 0.9;
      const rad = Math.min(w, h) * (0.18 + 0.14 * Math.sin(t * 1.7 + i)) * pulse;
      ctx.fillStyle = i % 3 === 0 ? secondary : accent;
      ctx.globalAlpha = 0.78;
      ctx.beginPath();
      ctx.arc(cx + Math.cos(a) * rad, cy + Math.sin(a) * rad, 4.5, 0, Math.PI * 2);
      ctx.fill();
    }}
  }}

  ctx.restore();
}}
"""


def export_catalog_json(output_path: str | Path) -> Path:
    """Write the full animation catalog and intent map to JSON for Studio / external tools."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 2,
        "count": len(ANIMATION_CATALOG),
        "catalog": ANIMATION_CATALOG,
        "intent_map": INTENT_TO_ANIMATIONS,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    print(f"Loaded {len(ANIMATION_CATALOG)} procedural animations across {len(INTENT_TO_ANIMATIONS)} intents.")
