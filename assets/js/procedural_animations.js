/* Procedural Canvas2D Animation Library (24 AI-Explainer Presets)
 * Zero external dependencies. Supports HiDPI canvases, deterministic seeding,
 * theme color overrides, and live beat-sync pulses via handle.triggerBeat(intensity).
 */
(function (global) {
  "use strict";

  const PALETTE_DEFAULT = {
    bg: "#070b14",
    accent: "#38bdf8",
    secondary: "#f59e0b",
    success: "#22c55e",
    danger: "#ef4444",
    muted: "#475569",
    text: "#e2e8f0",
  };

  function hashSeed(str) {
    let h = 2166136261 >>> 0;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  function mulberry32(a) {
    return function () {
      let t = (a += 0x6d2b79f5);
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function drawGridBg(ctx, w, h, alpha) {
    ctx.save();
    ctx.strokeStyle = `rgba(148, 163, 184, ${alpha || 0.08})`;
    ctx.lineWidth = 1;
    const step = 36;
    for (let x = step; x < w; x += step) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
    for (let y = step; y < h; y += step) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }
    ctx.restore();
  }

  const RENDERERS = {
    neural_token_stream(ctx, w, h, t, beat, pal, rand) {
      drawGridBg(ctx, w, h, 0.06);
      const count = 32;
      for (let i = 0; i < count; i++) {
        const lane = (i % 6) / 6;
        const speed = 0.22 + (i % 5) * 0.05;
        const x = ((t * speed + i * 0.13) % 1.2 - 0.1) * w;
        const y = h * (0.16 + lane * 0.68) + Math.sin(t * 2.4 + i) * (10 + beat * 8);
        const r = 3 + (i % 3) * 1.4 + beat * 2.2;
        ctx.fillStyle = i % 3 === 0 ? pal.secondary : pal.accent;
        ctx.globalAlpha = 0.85;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = ctx.fillStyle;
        ctx.globalAlpha = 0.28;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(x - 28, y);
        ctx.lineTo(x, y);
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
    },

    attention_heatmap_pulse(ctx, w, h, t, beat, pal) {
      const n = 8;
      const size = Math.min(w, h) * 0.72;
      const cell = size / n;
      const ox = (w - size) / 2;
      const oy = (h - size) / 2;
      const focusR = Math.floor(((Math.sin(t * 1.4) + 1) / 2) * (n - 1));
      const focusC = Math.floor(((Math.cos(t * 1.1) + 1) / 2) * (n - 1));
      for (let r = 0; r < n; r++) {
        for (let c = 0; c < n; c++) {
          const dist = Math.hypot(r - focusR, c - focusC);
          const v = Math.max(0.08, Math.exp(-dist * 0.55) + (r === c ? 0.22 : 0) + beat * 0.18);
          ctx.fillStyle = v > 0.65 ? pal.secondary : pal.accent;
          ctx.globalAlpha = Math.min(1, v);
          ctx.fillRect(ox + c * cell + 3, oy + r * cell + 3, cell - 6, cell - 6);
        }
      }
      ctx.globalAlpha = 1;
    },

    kv_cache_ring_buffer(ctx, w, h, t, beat, pal) {
      const cx = w / 2, cy = h / 2;
      const slots = 12;
      const r = Math.min(w, h) * 0.32;
      const active = Math.floor(t * 3.5) % slots;
      for (let i = 0; i < slots; i++) {
        const a0 = (i / slots) * Math.PI * 2 - Math.PI / 2;
        const a1 = ((i + 0.76) / slots) * Math.PI * 2 - Math.PI / 2;
        const isHead = i === active;
        const isEvict = i === (active + 1) % slots;
        ctx.strokeStyle = isHead ? pal.accent : isEvict ? pal.danger : pal.muted;
        ctx.lineWidth = isHead ? 14 + beat * 6 : 9;
        ctx.beginPath();
        ctx.arc(cx, cy, r, a0, a1);
        ctx.stroke();
      }
      ctx.fillStyle = pal.text;
      ctx.font = "700 16px monospace";
      ctx.textAlign = "center";
      ctx.fillText("KV RING", cx, cy + 5);
    },

    vector_orbit_clusters(ctx, w, h, t, beat, pal) {
      drawGridBg(ctx, w, h, 0.05);
      const centers = [
        [w * 0.3, h * 0.34, pal.accent],
        [w * 0.7, h * 0.32, pal.secondary],
        [w * 0.34, h * 0.7, pal.success],
        [w * 0.68, h * 0.68, "#a855f7"],
      ];
      centers.forEach(([cx, cy, col], ci) => {
        ctx.strokeStyle = col;
        ctx.globalAlpha = 0.25;
        ctx.beginPath();
        ctx.arc(cx, cy, 40 + beat * 8, 0, Math.PI * 2);
        ctx.stroke();
        ctx.fillStyle = col;
        ctx.globalAlpha = 0.9;
        for (let p = 0; p < 12; p++) {
          const ang = t * (0.8 + ci * 0.15) + (p / 12) * Math.PI * 2;
          const rad = 14 + (p % 3) * 11 + Math.sin(t * 2 + p) * 4;
          ctx.beginPath();
          ctx.arc(cx + Math.cos(ang) * rad, cy + Math.sin(ang) * rad, 3.2, 0, Math.PI * 2);
          ctx.fill();
        }
      });
      ctx.globalAlpha = 1;
    },

    gradient_descent_contour(ctx, w, h, t, beat, pal) {
      const cx = w * 0.56, cy = h * 0.54;
      for (let i = 1; i <= 7; i++) {
        ctx.strokeStyle = pal.accent;
        ctx.globalAlpha = 0.14 + (7 - i) * 0.05;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.ellipse(cx, cy, i * 32, i * 20, -0.35, 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
      const steps = 12;
      const prog = ((t * 0.45) % 1) * steps;
      let px = w * 0.16, py = h * 0.2;
      ctx.strokeStyle = pal.secondary;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(px, py);
      for (let s = 1; s <= Math.floor(prog); s++) {
        const k = s / steps;
        px = w * 0.16 + (cx - w * 0.16) * k + Math.sin(s * 2.1) * (1 - k) * 28;
        py = h * 0.2 + (cy - h * 0.2) * k + Math.cos(s * 1.9) * (1 - k) * 18;
        ctx.lineTo(px, py);
      }
      ctx.stroke();
      ctx.fillStyle = pal.secondary;
      ctx.beginPath();
      ctx.arc(px, py, 7 + beat * 3, 0, Math.PI * 2);
      ctx.fill();
    },

    speculative_draft_verify(ctx, w, h, t, beat, pal) {
      const tokens = 6;
      const bw = (w * 0.78) / tokens;
      const ox = w * 0.11;
      const phase = (t * 0.9) % 2;
      for (let i = 0; i < tokens; i++) {
        const x = ox + i * bw + 6;
        const accepted = i < 4;
        const verified = phase > 1.0 && i <= Math.floor((phase - 1) * tokens);
        ctx.fillStyle = verified ? (accepted ? pal.success : pal.danger) : pal.accent;
        ctx.globalAlpha = phase < 1 ? (i <= phase * tokens ? 0.9 : 0.18) : 0.92;
        ctx.fillRect(x, h * 0.42 - beat * 4, bw - 12, 44 + beat * 8);
      }
      ctx.globalAlpha = 1;
      ctx.fillStyle = pal.text;
      ctx.font = "600 13px monospace";
      ctx.textAlign = "center";
      ctx.fillText(phase < 1 ? "DRAFT TOKENS" : "VERIFY PARALLEL", w / 2, h * 0.76);
    },

    quantization_staircase(ctx, w, h, t, beat, pal) {
      drawGridBg(ctx, w, h, 0.07);
      const pad = 42;
      const levels = 6;
      ctx.strokeStyle = pal.accent;
      ctx.globalAlpha = 0.55;
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      for (let x = pad; x <= w - pad; x += 4) {
        const u = (x - pad) / (w - pad * 2);
        const y = h / 2 - Math.sin(u * Math.PI * 2 + t * 1.1) * (h * 0.3);
        if (x === pad) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();

      ctx.strokeStyle = pal.secondary;
      ctx.globalAlpha = 0.95;
      ctx.lineWidth = 3.5 + beat * 1.5;
      ctx.beginPath();
      for (let x = pad; x <= w - pad; x += 6) {
        const u = (x - pad) / (w - pad * 2);
        const raw = Math.sin(u * Math.PI * 2 + t * 1.1);
        const q = Math.round(raw * (levels / 2)) / (levels / 2);
        const y = h / 2 - q * (h * 0.3);
        if (x === pad) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.globalAlpha = 1;
    },

    sparse_mask_matrix(ctx, w, h, t, beat, pal) {
      const n = 10;
      const size = Math.min(w, h) * 0.74;
      const cell = size / n;
      const ox = (w - size) / 2, oy = (h - size) / 2;
      const scanY = oy + ((t * 0.5) % 1) * size;
      for (let r = 0; r < n; r++) {
        for (let c = 0; c < n; c++) {
          const keep = Math.abs(r - c) <= 1 || c === 0 || (r + c) % 5 === 0;
          ctx.fillStyle = keep ? pal.accent : pal.muted;
          ctx.globalAlpha = keep ? 0.85 : 0.16;
          ctx.fillRect(ox + c * cell + 2, oy + r * cell + 2, cell - 4, cell - 4);
        }
      }
      ctx.globalAlpha = 0.9;
      ctx.strokeStyle = pal.secondary;
      ctx.lineWidth = 3 + beat * 2;
      ctx.beginPath();
      ctx.moveTo(ox - 10, scanY);
      ctx.lineTo(ox + size + 10, scanY);
      ctx.stroke();
      ctx.globalAlpha = 1;
    },

    bezier_morph_ribbon(ctx, w, h, t, beat, pal) {
      for (let r = 0; r < 4; r++) {
        ctx.strokeStyle = r % 2 === 0 ? pal.accent : pal.secondary;
        ctx.globalAlpha = 0.75 - r * 0.14;
        ctx.lineWidth = 4 - r * 0.6 + beat * 2;
        ctx.beginPath();
        const yBase = h * (0.32 + r * 0.12);
        const amp = (34 + r * 10) * (1 + beat * 0.25);
        ctx.moveTo(0, yBase);
        ctx.bezierCurveTo(
          w * 0.33, yBase + Math.sin(t * 1.6 + r) * amp,
          w * 0.66, yBase - Math.cos(t * 1.4 + r) * amp,
          w, yBase
        );
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
    },

    radar_metric_sweep(ctx, w, h, t, beat, pal) {
      const cx = w / 2, cy = h / 2, maxR = Math.min(w, h) * 0.36;
      const axes = 5;
      for (let ring = 1; ring <= 4; ring++) {
        ctx.strokeStyle = pal.muted;
        ctx.globalAlpha = 0.3;
        ctx.beginPath();
        ctx.arc(cx, cy, (maxR * ring) / 4, 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.globalAlpha = 0.9;
      ctx.fillStyle = "rgba(56, 189, 248, 0.22)";
      ctx.strokeStyle = pal.accent;
      ctx.lineWidth = 3;
      ctx.beginPath();
      for (let i = 0; i < axes; i++) {
        const a = (i / axes) * Math.PI * 2 - Math.PI / 2;
        const val = 0.55 + 0.32 * Math.sin(t * 1.5 + i * 1.3) + beat * 0.08;
        const x = cx + Math.cos(a) * maxR * val;
        const y = cy + Math.sin(a) * maxR * val;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      const sweep = (t * 2.1) % (Math.PI * 2);
      ctx.strokeStyle = pal.secondary;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.cos(sweep) * maxR, cy + Math.sin(sweep) * maxR);
      ctx.stroke();
      ctx.globalAlpha = 1;
    },

    diff_hunk_highlighter(ctx, w, h, t, beat, pal) {
      const lines = 8;
      const lh = (h * 0.72) / lines;
      const oy = h * 0.14;
      const active = Math.floor(t * 2.5) % lines;
      for (let i = 0; i < lines; i++) {
        const y = oy + i * lh;
        const isAdd = i === 3 || i === 4 || i === 6;
        const isDel = i === 2;
        ctx.fillStyle = isAdd ? "rgba(34,197,94,0.22)" : isDel ? "rgba(239,68,68,0.22)" : "rgba(148,163,184,0.08)";
        ctx.fillRect(w * 0.12, y + 3, w * 0.76, lh - 6);
        ctx.fillStyle = isAdd ? pal.success : isDel ? pal.danger : pal.muted;
        const barW = w * (0.28 + ((i * 19) % 38) / 100);
        ctx.fillRect(w * 0.16, y + lh * 0.34, barW, lh * 0.32);
        if (i === active) {
          ctx.strokeStyle = pal.accent;
          ctx.lineWidth = 2 + beat;
          ctx.strokeRect(w * 0.12, y + 3, w * 0.76, lh - 6);
        }
      }
    },

    pendulum_tradeoff_balance(ctx, w, h, t, beat, pal) {
      const cx = w / 2, cy = h * 0.56;
      const tilt = Math.sin(t * 1.8) * (0.2 + beat * 0.06);
      const len = Math.min(w, h) * 0.34;
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(tilt);
      ctx.strokeStyle = pal.text;
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.moveTo(-len, 0);
      ctx.lineTo(len, 0);
      ctx.stroke();
      ctx.fillStyle = pal.accent;
      ctx.beginPath();
      ctx.arc(-len, 18, 18 + beat * 3, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = pal.secondary;
      ctx.beginPath();
      ctx.arc(len, 18, 18 + beat * 3, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      ctx.fillStyle = pal.muted;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx - 22, cy + 44);
      ctx.lineTo(cx + 22, cy + 44);
      ctx.closePath();
      ctx.fill();
    },

    moe_router_gate(ctx, w, h, t, beat, pal) {
      const experts = 6;
      const gx = w * 0.22, gy = h * 0.5;
      const top1 = Math.floor(t * 1.7) % experts;
      const top2 = (top1 + 2) % experts;
      for (let i = 0; i < experts; i++) {
        const ey = h * (0.14 + (i / (experts - 1)) * 0.72);
        const ex = w * 0.78;
        const on = i === top1 || i === top2;
        ctx.strokeStyle = on ? pal.secondary : pal.muted;
        ctx.globalAlpha = on ? 0.95 : 0.22;
        ctx.lineWidth = on ? 3.5 + beat * 2 : 1.5;
        ctx.beginPath();
        ctx.moveTo(gx, gy);
        ctx.bezierCurveTo(w * 0.5, gy, w * 0.5, ey, ex, ey);
        ctx.stroke();
        ctx.fillStyle = on ? pal.accent : "#1e293b";
        ctx.fillRect(ex - 26, ey - 14, 52, 28);
      }
      ctx.globalAlpha = 1;
      ctx.fillStyle = pal.secondary;
      ctx.beginPath();
      ctx.arc(gx, gy, 24 + beat * 5, 0, Math.PI * 2);
      ctx.fill();
    },

    diffusion_denoise_grid(ctx, w, h, t, beat, pal, rand) {
      const n = 12;
      const size = Math.min(w, h) * 0.72;
      const cell = size / n;
      const ox = (w - size) / 2, oy = (h - size) / 2;
      const clarity = (Math.sin(t * 1.3) + 1) / 2;
      for (let r = 0; r < n; r++) {
        for (let c = 0; c < n; c++) {
          const d = Math.abs(r - (n - 1) / 2) + Math.abs(c - (n - 1) / 2);
          const target = d < n * 0.42 ? 1 : 0.1;
          const noise = rand();
          const val = noise * (1 - clarity) + target * clarity;
          ctx.fillStyle = target > 0.5 ? pal.accent : pal.secondary;
          ctx.globalAlpha = Math.max(0.08, Math.min(1, val + beat * 0.12));
          ctx.fillRect(ox + c * cell + 2, oy + r * cell + 2, cell - 4, cell - 4);
        }
      }
      ctx.globalAlpha = 1;
    },

    mcp_tool_handshake(ctx, w, h, t, beat, pal) {
      const hx = w * 0.22, hy = h * 0.5;
      const servers = [0.2, 0.4, 0.6, 0.8];
      servers.forEach((fy, idx) => {
        const sx = w * 0.78, sy = h * fy;
        ctx.strokeStyle = pal.accent;
        ctx.globalAlpha = 0.35;
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(hx, hy);
        ctx.bezierCurveTo(w * 0.5, hy, w * 0.5, sy, sx, sy);
        ctx.stroke();
        const u = (t * 0.7 + idx * 0.23) % 1;
        const px = hx + (sx - hx) * u;
        const py = hy + (sy - hy) * u;
        ctx.globalAlpha = 1;
        ctx.fillStyle = idx % 2 === 0 ? pal.secondary : pal.success;
        ctx.beginPath();
        ctx.arc(px, py, 5 + beat * 2, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#0f172a";
        ctx.strokeStyle = pal.secondary;
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.arc(sx, sy, 16, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      });
      ctx.fillStyle = pal.accent;
      ctx.beginPath();
      ctx.arc(hx, hy, 26 + beat * 4, 0, Math.PI * 2);
      ctx.fill();
    },

    rlhf_reward_wave(ctx, w, h, t, beat, pal) {
      drawGridBg(ctx, w, h, 0.06);
      const shift = Math.sin(t * 1.2) * 0.16;
      const drawBell = (mu, sigma, color, fillAlpha) => {
        ctx.strokeStyle = color;
        ctx.lineWidth = 3;
        ctx.beginPath();
        for (let i = 0; i <= 60; i++) {
          const u = i / 60;
          const g = Math.exp(-Math.pow((u - mu) / sigma, 2));
          const x = w * (0.1 + u * 0.8);
          const y = h * 0.8 - g * h * (0.52 + beat * 0.06);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
        ctx.lineTo(w * 0.9, h * 0.8);
        ctx.lineTo(w * 0.1, h * 0.8);
        ctx.closePath();
        ctx.fillStyle = color;
        ctx.globalAlpha = fillAlpha;
        ctx.fill();
        ctx.globalAlpha = 1;
      };
      drawBell(0.42, 0.16, pal.muted, 0.12);
      drawBell(0.56 + shift, 0.12, pal.accent, 0.2);
    },

    context_window_sliding(ctx, w, h, t, beat, pal) {
      const total = 14, win = 5;
      const bw = (w * 0.84) / total;
      const ox = w * 0.08;
      const start = ((t * 2.2) % (total - win + 1));
      for (let i = 0; i < total; i++) {
        const inWin = i >= start && i < start + win;
        const evicted = i < start;
        ctx.fillStyle = inWin ? pal.accent : evicted ? pal.muted : pal.secondary;
        ctx.globalAlpha = inWin ? 0.95 : evicted ? 0.22 : 0.45;
        ctx.fillRect(ox + i * bw + 2, h * 0.4, bw - 4, 52);
      }
      ctx.globalAlpha = 1;
      ctx.strokeStyle = pal.secondary;
      ctx.lineWidth = 3 + beat * 2;
      ctx.strokeRect(ox + start * bw - 2, h * 0.36, win * bw + 4, 68);
    },

    agent_swarm_mesh(ctx, w, h, t, beat, pal) {
      const count = 10;
      const pts = [];
      for (let i = 0; i < count; i++) {
        const ang = (i / count) * Math.PI * 2 + t * 0.35;
        const rad = Math.min(w, h) * (0.22 + (i % 3) * 0.08);
        pts.push([w / 2 + Math.cos(ang) * rad, h / 2 + Math.sin(ang) * rad]);
      }
      ctx.strokeStyle = pal.accent;
      for (let i = 0; i < count; i++) {
        for (let j = i + 1; j < count; j++) {
          const d = Math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]);
          if (d < Math.min(w, h) * 0.38) {
            ctx.globalAlpha = (1 - d / (Math.min(w, h) * 0.38)) * 0.55;
            ctx.lineWidth = 1.6;
            ctx.beginPath();
            ctx.moveTo(pts[i][0], pts[i][1]);
            ctx.lineTo(pts[j][0], pts[j][1]);
            ctx.stroke();
          }
        }
      }
      ctx.globalAlpha = 1;
      pts.forEach(([x, y], i) => {
        ctx.fillStyle = i % 3 === 0 ? pal.secondary : pal.accent;
        ctx.beginPath();
        ctx.arc(x, y, 6 + beat * 2.5, 0, Math.PI * 2);
        ctx.fill();
      });
    },

    gpu_tensor_systolic(ctx, w, h, t, beat, pal) {
      const n = 6;
      const size = Math.min(w, h) * 0.68;
      const cell = size / n;
      const ox = (w - size) / 2, oy = (h - size) / 2;
      const wave = (t * 5.2) % (n * 2);
      for (let r = 0; r < n; r++) {
        for (let c = 0; c < n; c++) {
          const dist = Math.abs(r + c - wave);
          const hot = Math.max(0, 1 - dist * 0.65);
          ctx.fillStyle = hot > 0.55 ? pal.secondary : pal.accent;
          ctx.globalAlpha = 0.2 + hot * 0.8;
          const pad = 4 - hot * 2 - beat;
          ctx.fillRect(ox + c * cell + pad, oy + r * cell + pad, cell - pad * 2, cell - pad * 2);
        }
      }
      ctx.globalAlpha = 1;
    },

    rag_retrieval_beam(ctx, w, h, t, beat, pal) {
      const qx = w * 0.16, qy = h * 0.5;
      const chunks = 8;
      const topSet = [1, 4, 6];
      for (let i = 0; i < chunks; i++) {
        const cx = w * 0.78;
        const cy = h * (0.12 + (i / (chunks - 1)) * 0.76);
        const hit = topSet.includes(i);
        ctx.fillStyle = hit ? pal.success : "#1e293b";
        ctx.fillRect(cx - 28, cy - 10, 56, 20);
        if (hit) {
          ctx.strokeStyle = pal.accent;
          ctx.globalAlpha = 0.6 + 0.4 * Math.sin(t * 4 + i);
          ctx.lineWidth = 3 + beat * 2;
          ctx.beginPath();
          ctx.moveTo(qx, qy);
          ctx.lineTo(cx - 28, cy);
          ctx.stroke();
        }
      }
      ctx.globalAlpha = 1;
      ctx.fillStyle = pal.secondary;
      ctx.beginPath();
      ctx.arc(qx, qy, 20 + beat * 4, 0, Math.PI * 2);
      ctx.fill();
    },

    guardrail_shield_filter(ctx, w, h, t, beat, pal) {
      const cx = w * 0.52, cy = h * 0.5, r = Math.min(w, h) * 0.24;
      ctx.strokeStyle = pal.accent;
      ctx.fillStyle = "rgba(56, 189, 248, 0.14)";
      ctx.lineWidth = 3.5 + beat * 2;
      ctx.beginPath();
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2 - Math.PI / 2;
        const x = cx + Math.cos(a) * r;
        const y = cy + Math.sin(a) * r;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      for (let s = 0; s < 6; s++) {
        const u = (t * 0.8 + s * 0.17) % 1;
        const bad = s % 2 === 0;
        const y0 = h * (0.2 + s * 0.12);
        const x = u * w;
        if (bad && x > cx - r) {
          const bounce = (x - (cx - r)) * 0.8;
          ctx.fillStyle = pal.danger;
          ctx.beginPath();
          ctx.arc(cx - r - bounce * 0.5, y0 - bounce * 0.7, 5, 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.fillStyle = bad ? pal.danger : pal.success;
          ctx.beginPath();
          ctx.arc(x, y0, 5, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    },

    scaling_law_log_curve(ctx, w, h, t, beat, pal) {
      drawGridBg(ctx, w, h, 0.08);
      const pad = 44;
      const prog = Math.min(1, ((t * 0.45) % 1.25));
      ctx.strokeStyle = pal.muted;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(pad, pad);
      ctx.lineTo(pad, h - pad);
      ctx.lineTo(w - pad, h - pad);
      ctx.stroke();

      ctx.strokeStyle = pal.accent;
      ctx.lineWidth = 4;
      ctx.beginPath();
      const steps = Math.max(2, Math.floor(prog * 50));
      let lx = pad, ly = pad;
      for (let i = 0; i <= steps; i++) {
        const u = i / 50;
        const x = pad + u * (w - pad * 2);
        const y = pad + (1 - Math.pow(u + 0.08, -0.34) / Math.pow(0.08, -0.34)) * (h - pad * 2);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
        lx = x;
        ly = y;
      }
      ctx.stroke();
      ctx.fillStyle = pal.secondary;
      ctx.beginPath();
      ctx.arc(lx, ly, 7 + beat * 3, 0, Math.PI * 2);
      ctx.fill();
    },

    tree_of_thought_branch(ctx, w, h, t, beat, pal) {
      const root = [w * 0.5, h * 0.16];
      const mids = [[w * 0.24, h * 0.48], [w * 0.5, h * 0.48], [w * 0.76, h * 0.48]];
      const winMid = Math.floor(t * 0.6) % 3;
      mids.forEach(([mx, my], idx) => {
        const active = idx === winMid;
        ctx.strokeStyle = active ? pal.secondary : pal.muted;
        ctx.lineWidth = active ? 3.5 : 1.5;
        ctx.beginPath();
        ctx.moveTo(root[0], root[1]);
        ctx.lineTo(mx, my);
        ctx.stroke();
        [-42, 42].forEach((dx, li) => {
          const lx = mx + dx, ly = h * 0.82;
          const winLeaf = active && li === 1;
          ctx.strokeStyle = winLeaf ? pal.success : "#334155";
          ctx.lineWidth = winLeaf ? 3.5 + beat : 1.4;
          ctx.beginPath();
          ctx.moveTo(mx, my);
          ctx.lineTo(lx, ly);
          ctx.stroke();
          ctx.fillStyle = winLeaf ? pal.success : "#334155";
          ctx.beginPath();
          ctx.arc(lx, ly, winLeaf ? 9 + beat * 2 : 6, 0, Math.PI * 2);
          ctx.fill();
        });
        ctx.fillStyle = active ? pal.secondary : pal.muted;
        ctx.beginPath();
        ctx.arc(mx, my, 9, 0, Math.PI * 2);
        ctx.fill();
      });
      ctx.fillStyle = pal.accent;
      ctx.beginPath();
      ctx.arc(root[0], root[1], 12, 0, Math.PI * 2);
      ctx.fill();
    },

    audio_fft_kinetic_bars(ctx, w, h, t, beat, pal) {
      const bars = 24;
      const bw = (w * 0.84) / bars;
      const ox = w * 0.08;
      for (let i = 0; i < bars; i++) {
        const u = i / bars;
        const mag =
          0.22 +
          0.45 * Math.abs(Math.sin(t * 4.2 + i * 0.55)) +
          0.25 * Math.abs(Math.cos(t * 2.1 - i * 0.3)) +
          beat * (1 - Math.abs(u - 0.5)) * 0.45;
        const bh = Math.min(h * 0.72, mag * h * 0.65);
        ctx.fillStyle = i % 4 === 0 ? pal.secondary : pal.accent;
        ctx.fillRect(ox + i * bw + 2, h * 0.86 - bh, bw - 4, bh);
        ctx.fillStyle = pal.text;
        ctx.fillRect(ox + i * bw + 2, h * 0.86 - bh - 6, bw - 4, 3);
      }
    },
  };

  function mount(canvas, animId, opts) {
    const options = Object.assign({ palette: PALETTE_DEFAULT, seed: animId }, opts || {});
    const pal = Object.assign({}, PALETTE_DEFAULT, options.palette || {});
    const drawFn = RENDERERS[animId] || RENDERERS.neural_token_stream;
    const ctx = canvas.getContext("2d");
    let rafId = 0;
    let running = true;
    let beatEnergy = 0;
    const startMs = performance.now();

    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = canvas.getBoundingClientRect();
      const w = Math.max(120, Math.round(rect.width || canvas.width || 360));
      const h = Math.max(100, Math.round(rect.height || canvas.height || 220));
      if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
        canvas.width = Math.round(w * dpr);
        canvas.height = Math.round(h * dpr);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      return { w, h };
    }

    function frame(now) {
      if (!running) return;
      const { w, h } = resize();
      const t = (now - startMs) / 1000;
      beatEnergy *= 0.88;
      ctx.fillStyle = pal.bg;
      ctx.fillRect(0, 0, w, h);
      const rand = mulberry32(hashSeed(`${options.seed}:${Math.floor(t * 6)}`));
      drawFn(ctx, w, h, t, beatEnergy, pal, rand);
      rafId = requestAnimationFrame(frame);
    }

    rafId = requestAnimationFrame(frame);

    return {
      animId,
      triggerBeat(intensity) {
        beatEnergy = Math.min(1.5, Math.max(beatEnergy, Number(intensity || 1)));
      },
      destroy() {
        running = false;
        cancelAnimationFrame(rafId);
      },
    };
  }

  global.ProceduralAnimations = {
    list() {
      return Object.keys(RENDERERS);
    },
    mount,
    unmount(handle) {
      if (handle && typeof handle.destroy === "function") handle.destroy();
    },
    renderers: RENDERERS,
  };
})(typeof window !== "undefined" ? window : globalThis);
