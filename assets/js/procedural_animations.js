/**
 * Procedural Canvas2D Animation Library for AI Explainer Factory.
 * Zero external dependencies. Renders all 24 presets in scripts/canvas_animations.py
 * with deterministic seeds so episodes look distinct and never visually repetitive.
 *
 * Usage:
 *   const handle = window.ProceduralAnimations.mount(canvasEl, "moe_expert_router", {
 *     accent: "#38bdf8",
 *     secondary: "#f59e0b",
 *     seed: 42
 *   });
 *   // later: handle.destroy();
 */
(function (global) {
  "use strict";

  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function hashStr(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  function drawGridBg(ctx, w, h, alpha) {
    ctx.save();
    ctx.strokeStyle = `rgba(148, 163, 184, ${alpha || 0.08})`;
    ctx.lineWidth = 1;
    const step = 36;
    for (let x = 0; x < w; x += step) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
    for (let y = 0; y < h; y += step) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }
    ctx.restore();
  }

  const RENDERERS = {
    neural_token_stream(ctx, w, h, t, o) {
      const rand = mulberry32(o.seed);
      const count = 34;
      for (let i = 0; i < count; i++) {
        const lane = (i % 7) + 1;
        const baseY = (h / 8) * lane + Math.sin(t * 2 + i) * 8;
        const speed = 70 + rand() * 110;
        const x = ((t * speed + rand() * w) % (w + 80)) - 40;
        const len = 18 + rand() * 34;
        const col = i % 3 === 0 ? o.secondary : o.accent;
        ctx.strokeStyle = col;
        ctx.globalAlpha = 0.25 + (i % 4) * 0.18;
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(x - len, baseY);
        ctx.lineTo(x, baseY);
        ctx.stroke();
        ctx.fillStyle = col;
        ctx.globalAlpha = 0.9;
        ctx.beginPath();
        ctx.arc(x, baseY, 3.2, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    },

    attention_heatmap_pulse(ctx, w, h, t, o) {
      const rows = 8;
      const cols = 8;
      const size = Math.min(w, h) * 0.72;
      const cell = size / cols;
      const ox = (w - size) / 2;
      const oy = (h - size) / 2;
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const dist = Math.abs(r - c) / cols;
          const wave = 0.5 + 0.5 * Math.sin(t * 2.6 - r * 0.55 - c * 0.35);
          const v = Math.max(0.08, (1 - dist * 0.9) * wave);
          ctx.fillStyle = v > 0.65 ? o.secondary : o.accent;
          ctx.globalAlpha = v * 0.85;
          ctx.fillRect(ox + c * cell + 3, oy + r * cell + 3, cell - 6, cell - 6);
        }
      }
      ctx.globalAlpha = 1;
    },

    kv_cache_ring_buffer(ctx, w, h, t, o) {
      const slots = 12;
      const cx = w / 2;
      const cy = h / 2;
      const r = Math.min(w, h) * 0.33;
      const head = Math.floor(t * 4) % slots;
      ctx.strokeStyle = "rgba(148,163,184,0.22)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.stroke();
      for (let i = 0; i < slots; i++) {
        const ang = (i / slots) * Math.PI * 2 - Math.PI / 2;
        const x = cx + Math.cos(ang) * r;
        const y = cy + Math.sin(ang) * r;
        const active = i === head;
        ctx.fillStyle = active ? o.secondary : o.accent;
        ctx.globalAlpha = active ? 0.95 : 0.25 + ((i + slots - head) % slots) / (slots * 1.8);
        ctx.beginPath();
        ctx.arc(x, y, active ? 13 : 9, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    },

    vector_orbit_clusters(ctx, w, h, t, o) {
      const centers = [
        [w * 0.28, h * 0.34, o.accent],
        [w * 0.72, h * 0.34, o.secondary],
        [w * 0.32, h * 0.68, o.secondary],
        [w * 0.68, h * 0.68, o.accent],
      ];
      centers.forEach(([cx, cy, col], idx) => {
        for (let i = 0; i < 14; i++) {
          const ang = t * (0.9 + idx * 0.15) + (i * Math.PI * 2) / 14;
          const rad = 18 + (i % 4) * 11;
          const x = cx + Math.cos(ang) * rad;
          const y = cy + Math.sin(ang) * rad * 0.72;
          ctx.fillStyle = col;
          ctx.globalAlpha = 0.75;
          ctx.beginPath();
          ctx.arc(x, y, 3.2, 0, Math.PI * 2);
          ctx.fill();
        }
      });
      ctx.globalAlpha = 1;
    },

    gradient_descent_contour(ctx, w, h, t, o) {
      const cx = w * 0.56;
      const cy = h * 0.52;
      for (let i = 1; i <= 7; i++) {
        ctx.strokeStyle = i <= 2 ? o.secondary : o.accent;
        ctx.globalAlpha = 0.16 + (7 - i) * 0.08;
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.ellipse(cx, cy, i * 38, i * 22, -0.25, 0, Math.PI * 2);
        ctx.stroke();
      }
      const p = (t * 0.45) % 1;
      const radius = (1 - p) * 210;
      const ang = p * Math.PI * 3.5;
      const px = cx + Math.cos(ang) * radius;
      const py = cy + Math.sin(ang) * radius * 0.6;
      ctx.globalAlpha = 1;
      ctx.fillStyle = o.secondary;
      ctx.beginPath();
      ctx.arc(px, py, 7, 0, Math.PI * 2);
      ctx.fill();
    },

    speculative_draft_verify(ctx, w, h, t, o) {
      const tokens = 6;
      const bw = (w * 0.78) / tokens;
      const ox = w * 0.11;
      const cy = h * 0.5;
      const phase = (t * 1.4) % 2;
      for (let i = 0; i < tokens; i++) {
        const x = ox + i * bw + 6;
        const verified = phase > 1.0;
        const accepted = i < 4;
        ctx.fillStyle = verified ? (accepted ? o.accent : "#ef4444") : o.secondary;
        ctx.globalAlpha = verified ? 0.9 : 0.45 + 0.35 * Math.sin(t * 6 + i);
        ctx.fillRect(x, cy - 22, bw - 12, 44);
      }
      ctx.globalAlpha = 1;
    },

    quantization_staircase(ctx, w, h, t, o) {
      const ox = w * 0.12;
      const oy = h * 0.78;
      const spanW = w * 0.76;
      const spanH = h * 0.56;
      const levels = 4 + Math.floor((Math.sin(t * 1.3) + 1) * 4);
      ctx.strokeStyle = "rgba(148,163,184,0.4)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      for (let i = 0; i <= 80; i++) {
        const u = i / 80;
        const x = ox + u * spanW;
        const y = oy - (0.5 + 0.45 * Math.sin(u * Math.PI * 2)) * spanH;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.strokeStyle = o.accent;
      ctx.lineWidth = 3;
      ctx.beginPath();
      for (let i = 0; i <= 80; i++) {
        const u = i / 80;
        const raw = 0.5 + 0.45 * Math.sin(u * Math.PI * 2);
        const q = Math.round(raw * levels) / levels;
        const x = ox + u * spanW;
        const y = oy - q * spanH;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
    },

    sparse_mask_matrix(ctx, w, h, t, o) {
      const n = 10;
      const size = Math.min(w, h) * 0.74;
      const cell = size / n;
      const ox = (w - size) / 2;
      const oy = (h - size) / 2;
      const scanY = oy + ((t * 120) % size);
      for (let r = 0; r < n; r++) {
        for (let c = 0; c < n; c++) {
          const keep = r === c || Math.abs(r - c) === 1 || (r + c) % 5 === 0;
          ctx.fillStyle = keep ? o.accent : "rgba(148,163,184,0.12)";
          ctx.globalAlpha = keep ? 0.82 : 0.4;
          ctx.fillRect(ox + c * cell + 2, oy + r * cell + 2, cell - 4, cell - 4);
        }
      }
      ctx.globalAlpha = 0.85;
      ctx.fillStyle = o.secondary;
      ctx.fillRect(ox, scanY, size, 3);
      ctx.globalAlpha = 1;
    },

    bezier_morph_ribbon(ctx, w, h, t, o) {
      for (let r = 0; r < 4; r++) {
        ctx.strokeStyle = r % 2 === 0 ? o.accent : o.secondary;
        ctx.globalAlpha = 0.8 - r * 0.14;
        ctx.lineWidth = 3;
        ctx.beginPath();
        const baseY = h * 0.36 + r * 28;
        for (let x = 24; x <= w - 24; x += 12) {
          const u = x / w;
          const y = baseY + Math.sin(u * Math.PI * 3 + t * 2 + r) * (24 + r * 7);
          if (x === 24) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
    },

    radar_metric_sweep(ctx, w, h, t, o) {
      const cx = w / 2;
      const cy = h / 2;
      const maxR = Math.min(w, h) * 0.36;
      for (let ring = 1; ring <= 4; ring++) {
        ctx.strokeStyle = "rgba(148,163,184,0.22)";
        ctx.lineWidth = 1.4;
        ctx.beginPath();
        ctx.arc(cx, cy, (maxR * ring) / 4, 0, Math.PI * 2);
        ctx.stroke();
      }
      const sweep = (t * 1.8) % (Math.PI * 2);
      ctx.fillStyle = o.accent;
      ctx.globalAlpha = 0.22;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, maxR, sweep - 0.55, sweep);
      ctx.closePath();
      ctx.fill();
      ctx.globalAlpha = 1;
    },

    diff_hunk_highlighter(ctx, w, h, t, o) {
      const lines = 8;
      const ox = w * 0.14;
      const oy = h * 0.18;
      const lh = (h * 0.64) / lines;
      const active = Math.floor(t * 2.5) % lines;
      for (let i = 0; i < lines; i++) {
        const y = oy + i * lh;
        const kind = i === 2 || i === 5 ? "del" : i === 3 || i === 6 ? "add" : "ctx";
        ctx.fillStyle = kind === "add" ? "#22c55e" : kind === "del" ? "#ef4444" : o.accent;
        ctx.globalAlpha = i === active ? 0.55 : kind === "ctx" ? 0.15 : 0.28;
        ctx.fillRect(ox, y + 4, w * (0.45 + ((i * 19) % 30) / 100), lh - 10);
      }
      ctx.globalAlpha = 1;
    },

    pendulum_tradeoff_balance(ctx, w, h, t, o) {
      const cx = w / 2;
      const cy = h * 0.56;
      const tilt = Math.sin(t * 2.1) * 0.2;
      const arm = Math.min(w, h) * 0.34;
      ctx.strokeStyle = o.accent;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(cx - Math.cos(tilt) * arm, cy - Math.sin(tilt) * arm);
      ctx.lineTo(cx + Math.cos(tilt) * arm, cy + Math.sin(tilt) * arm);
      ctx.stroke();
      ctx.fillStyle = o.secondary;
      ctx.beginPath();
      ctx.arc(cx, cy, 10, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = o.accent;
      ctx.beginPath();
      ctx.arc(cx - Math.cos(tilt) * arm, cy - Math.sin(tilt) * arm, 14, 0, Math.PI * 2);
      ctx.arc(cx + Math.cos(tilt) * arm, cy + Math.sin(tilt) * arm, 14, 0, Math.PI * 2);
      ctx.fill();
    },

    moe_expert_router(ctx, w, h, t, o) {
      const experts = 8;
      const sx = w * 0.16;
      const sy = h * 0.5;
      const ex = w * 0.78;
      const activeA = Math.floor(t * 1.6) % experts;
      const activeB = (activeA + 3) % experts;
      for (let i = 0; i < experts; i++) {
        const ey = h * 0.14 + (i * (h * 0.72)) / (experts - 1);
        const on = i === activeA || i === activeB;
        ctx.strokeStyle = on ? o.accent : "rgba(148,163,184,0.2)";
        ctx.lineWidth = on ? 3.2 : 1.3;
        ctx.beginPath();
        ctx.moveTo(sx, sy);
        ctx.bezierCurveTo(w * 0.38, sy, w * 0.48, ey, ex, ey);
        ctx.stroke();
        ctx.fillStyle = on ? o.secondary : "rgba(148,163,184,0.35)";
        ctx.fillRect(ex, ey - 10, 54, 20);
      }
      ctx.fillStyle = o.accent;
      ctx.beginPath();
      ctx.arc(sx, sy, 16, 0, Math.PI * 2);
      ctx.fill();
    },

    diffusion_denoise_field(ctx, w, h, t, o) {
      const rand = mulberry32(o.seed + 7);
      const p = 0.5 - 0.5 * Math.cos(t * 1.6);
      const cx = w / 2;
      const cy = h / 2;
      const r = Math.min(w, h) * 0.3;
      for (let i = 0; i < 120; i++) {
        const ang = (i / 120) * Math.PI * 2;
        const tx = cx + Math.cos(ang) * r;
        const ty = cy + Math.sin(ang) * r;
        const nx = rand() * w;
        const ny = rand() * h;
        const x = nx + (tx - nx) * p;
        const y = ny + (ty - ny) * p;
        ctx.fillStyle = i % 4 === 0 ? o.secondary : o.accent;
        ctx.globalAlpha = 0.35 + p * 0.6;
        ctx.beginPath();
        ctx.arc(x, y, 2.8, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    },

    world_model_physics_grid(ctx, w, h, t, o) {
      const cols = 12;
      const rows = 7;
      const gx = w * 0.5 + Math.cos(t * 1.4) * w * 0.16;
      const gy = h * 0.5 + Math.sin(t * 1.8) * h * 0.14;
      ctx.strokeStyle = o.accent;
      ctx.globalAlpha = 0.55;
      ctx.lineWidth = 1.4;
      for (let r = 0; r <= rows; r++) {
        ctx.beginPath();
        for (let c = 0; c <= cols; c++) {
          let x = (c / cols) * w;
          let y = (r / rows) * h;
          const dx = x - gx;
          const dy = y - gy;
          const d = Math.hypot(dx, dy) + 35;
          const pull = 1200 / (d * d);
          x -= dx * pull;
          y -= dy * pull;
          if (c === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
      ctx.fillStyle = o.secondary;
      ctx.beginPath();
      ctx.arc(gx, gy, 10, 0, Math.PI * 2);
      ctx.fill();
    },

    agent_swarm_consensus(ctx, w, h, t, o) {
      const pts = [];
      for (let i = 0; i < 18; i++) {
        const ang = t * 0.7 + i * 1.7;
        const rx = w * 0.34 * Math.cos(ang * 0.7 + i);
        const ry = h * 0.32 * Math.sin(ang * 0.9 + i * 0.5);
        pts.push([w * 0.5 + rx, h * 0.5 + ry]);
      }
      ctx.strokeStyle = o.accent;
      for (let i = 0; i < pts.length; i++) {
        for (let j = i + 1; j < pts.length; j++) {
          const d = Math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]);
          if (d < 120) {
            ctx.globalAlpha = (1 - d / 120) * 0.45;
            ctx.beginPath();
            ctx.moveTo(pts[i][0], pts[i][1]);
            ctx.lineTo(pts[j][0], pts[j][1]);
            ctx.stroke();
          }
        }
      }
      ctx.globalAlpha = 1;
      pts.forEach(([x, y], idx) => {
        ctx.fillStyle = idx % 5 === 0 ? o.secondary : o.accent;
        ctx.beginPath();
        ctx.arc(x, y, idx % 5 === 0 ? 5.5 : 3.5, 0, Math.PI * 2);
        ctx.fill();
      });
    },

    rlhf_reward_landscape(ctx, w, h, t, o) {
      for (let row = 0; row < 6; row++) {
        ctx.strokeStyle = row === 2 ? o.secondary : o.accent;
        ctx.globalAlpha = 0.28 + row * 0.11;
        ctx.lineWidth = 2.2;
        ctx.beginPath();
        const baseY = h * 0.25 + row * (h * 0.1);
        for (let x = 20; x <= w - 20; x += 10) {
          const u = (x - w * 0.5) / (w * 0.28);
          const peak = Math.exp(-u * u) * (58 + Math.sin(t * 2 + row) * 14);
          const y = baseY - peak;
          if (x === 20) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
    },

    tree_of_thought_branching(ctx, w, h, t, o) {
      const nodes = [
        [w * 0.14, h * 0.5, true],
        [w * 0.38, h * 0.28, true],
        [w * 0.38, h * 0.72, false],
        [w * 0.64, h * 0.18, false],
        [w * 0.64, h * 0.4, true],
        [w * 0.64, h * 0.74, false],
        [w * 0.86, h * 0.4, true],
      ];
      const edges = [[0, 1, true], [0, 2, false], [1, 3, false], [1, 4, true], [2, 5, false], [4, 6, true]];
      edges.forEach(([a, b, ok]) => {
        ctx.strokeStyle = ok ? o.accent : "rgba(148,163,184,0.28)";
        ctx.lineWidth = ok ? 3 : 1.5;
        ctx.beginPath();
        ctx.moveTo(nodes[a][0], nodes[a][1]);
        ctx.lineTo(nodes[b][0], nodes[b][1]);
        ctx.stroke();
      });
      const pulse = 0.5 + 0.5 * Math.sin(t * 3.5);
      nodes.forEach(([x, y, ok], i) => {
        ctx.fillStyle = i === 6 ? o.secondary : ok ? o.accent : "rgba(148,163,184,0.35)";
        ctx.beginPath();
        ctx.arc(x, y, ok ? 8 + pulse * 3 : 6, 0, Math.PI * 2);
        ctx.fill();
      });
    },

    memory_hierarchy_pyramid(ctx, w, h, t, o) {
      const tiers = 4;
      const active = Math.floor(t * 1.8) % tiers;
      for (let i = 0; i < tiers; i++) {
        const tw = w * (0.24 + i * 0.16);
        const th = h * 0.14;
        const x = (w - tw) / 2;
        const y = h * 0.14 + i * (th + 14);
        ctx.fillStyle = i === active ? o.secondary : o.accent;
        ctx.globalAlpha = i === active ? 0.88 : 0.25 + (tiers - i) * 0.1;
        ctx.fillRect(x, y, tw, th);
      }
      ctx.globalAlpha = 1;
    },

    latency_waterfall_bars(ctx, w, h, t, o) {
      const stages = 6;
      const p = Math.min(1, ((t * 0.65) % 1.4));
      for (let i = 0; i < stages; i++) {
        const y = h * 0.14 + i * (h * 0.12);
        const baseW = w * (0.28 + ((i * 17) % 38) / 100);
        const optW = baseW * 0.42;
        ctx.fillStyle = "rgba(148,163,184,0.25)";
        ctx.fillRect(w * 0.12, y, baseW, 14);
        ctx.fillStyle = i % 2 === 0 ? o.accent : o.secondary;
        ctx.fillRect(w * 0.12, y + 18, optW * p, 14);
      }
    },

    context_window_sliding(ctx, w, h, t, o) {
      const total = 14;
      const bw = (w * 0.82) / total;
      const ox = w * 0.09;
      const winStart = 2 + (Math.floor(t * 2.5) % (total - 6));
      for (let i = 0; i < total; i++) {
        const isSink = i < 2;
        const inWin = i >= winStart && i < winStart + 5;
        ctx.fillStyle = isSink ? o.secondary : inWin ? o.accent : "rgba(148,163,184,0.22)";
        ctx.globalAlpha = isSink || inWin ? 0.9 : 0.4;
        ctx.fillRect(ox + i * bw + 3, h * 0.42, bw - 6, h * 0.18);
      }
      ctx.globalAlpha = 1;
    },

    circuit_board_signal_trace(ctx, w, h, t, o) {
      const lanes = [h * 0.25, h * 0.5, h * 0.75];
      lanes.forEach((y, idx) => {
        ctx.strokeStyle = "rgba(148,163,184,0.24)";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(20, y);
        ctx.lineTo(w - 20, y);
        ctx.stroke();
        const px = ((t * (140 + idx * 35)) % (w - 40)) + 20;
        ctx.fillStyle = idx % 2 === 0 ? o.accent : o.secondary;
        ctx.beginPath();
        ctx.arc(px, y, 6.5, 0, Math.PI * 2);
        ctx.fill();
      });
    },

    fourier_harmonic_synth(ctx, w, h, t, o) {
      const cx = w * 0.28;
      const cy = h * 0.5;
      let x = cx;
      let y = cy;
      for (let k = 0; k < 4; k++) {
        const n = k * 2 + 1;
        const r = (56 * 4) / (n * Math.PI);
        ctx.strokeStyle = "rgba(148,163,184,0.25)";
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.stroke();
        x += r * Math.cos(n * t * 1.6);
        y += r * Math.sin(n * t * 1.6);
      }
      ctx.strokeStyle = o.secondary;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(w * 0.52, y);
      ctx.stroke();
      ctx.strokeStyle = o.accent;
      ctx.lineWidth = 2.6;
      ctx.beginPath();
      for (let i = 0; i <= 90; i++) {
        const wx = w * 0.52 + (i / 90) * (w * 0.42);
        const tt = t * 1.6 - i * 0.06;
        let wy = cy;
        for (let k = 0; k < 4; k++) {
          const n = k * 2 + 1;
          wy += ((56 * 4) / (n * Math.PI)) * Math.sin(n * tt);
        }
        if (i === 0) ctx.moveTo(wx, wy);
        else ctx.lineTo(wx, wy);
      }
      ctx.stroke();
    },

    cyber_shield_firewall(ctx, w, h, t, o) {
      const cx = w / 2;
      const cy = h / 2;
      for (let i = 1; i <= 3; i++) {
        ctx.strokeStyle = i === 1 ? o.secondary : o.accent;
        ctx.globalAlpha = 0.35 + i * 0.18;
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.arc(cx, cy, i * 36 + Math.sin(t * 3 + i) * 3, 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
      for (let i = 0; i < 8; i++) {
        const ang = (i / 8) * Math.PI * 2 + t * 0.6;
        const dist = 115 + Math.abs(Math.sin(t * 2.5 + i)) * 55;
        const x = cx + Math.cos(ang) * dist;
        const y = cy + Math.sin(ang) * dist;
        ctx.fillStyle = "#ef4444";
        ctx.beginPath();
        ctx.arc(x, y, 4, 0, Math.PI * 2);
        ctx.fill();
      }
    },
  };

  function renderFrame(ctx, w, h, animId, t, options) {
    if (!ctx) return;
    const opts = Object.assign(
      {
        accent: "#38bdf8",
        secondary: "#f59e0b",
        seed: hashStr(String(animId || "default")),
        showGrid: false,
      },
      options || {}
    );
    const drawFn = RENDERERS[animId] || RENDERERS.bezier_morph_ribbon;
    ctx.save();
    if (opts.showGrid) drawGridBg(ctx, w, h, 0.06);
    drawFn(ctx, w, h, t, opts);
    ctx.restore();
  }

  function mount(canvas, animId, options) {
    if (!canvas || !canvas.getContext) return { destroy() {} };
    const ctx = canvas.getContext("2d");
    const opts = Object.assign(
      {
        accent: "#38bdf8",
        secondary: "#f59e0b",
        seed: hashStr(String(animId || "default")),
        showGrid: true,
      },
      options || {}
    );
    let rafId = 0;
    let alive = true;
    const start = performance.now();

    function frame(now) {
      if (!alive) return;
      const w = canvas.width || 720;
      const h = canvas.height || 420;
      const t = (now - start) / 1000;
      ctx.clearRect(0, 0, w, h);
      renderFrame(ctx, w, h, animId, t, opts);
      rafId = requestAnimationFrame(frame);
    }

    rafId = requestAnimationFrame(frame);
    return {
      animId,
      destroy() {
        alive = false;
        if (rafId) cancelAnimationFrame(rafId);
      },
    };
  }

  global.ProceduralAnimations = {
    list() {
      return Object.keys(RENDERERS);
    },
    renderFrame,
    mount,
  };
})(typeof window !== "undefined" ? window : globalThis);
