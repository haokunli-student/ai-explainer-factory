# 省 Token 一体化 AI 科普短视频工作流 (`ai-explainer-factory`)

## 已集成的 GitHub 高星美化 Skill（本地安装目录：`~/.gemini/config/skills/`）
| Skill 名称 | 来源仓库 | 在本工作流中的职责 |
| :--- | :--- | :--- |
| **`baoyu-cover-image`** | `JimLiu/baoyu-skills` (28.7k★) | 5 维度封面美学（构图/留白 40–60%/配色/情绪）→ 指导 **`editorial_magazine`** 封面与配色体系 |
| **`baoyu-infographic`** | `JimLiu/baoyu-skills` (28.7k★) | 21 种结构化信息图排版 → 指导 **`bento_cards`** 非对称网格封面与科普分镜 |
| **`ah-xhs-cover-title`** | `ahang008/ah-xhs-cover-title` (193★) | 85 条爆款公式路由与封面三行文案结构 → 指导视频号/小红书高点击率标题与封面三行钩子 |
| **`remotion-motion-graphics`** | `haidrrrry/claude-remotion-skill` (2.0k★) | 五层景深背景 + 反廉价 AI 感节奏规范 → 指导 **`spotlight_ring`** 极简光环海报与暗角景深 |

## 智能防同质化选择器 (`scripts/motion_selector.py`)
- 任意字段写 `"auto"`（或留空 / 加 `--auto-select`），自动根据**各幕文案关键词 + `state/usage_history.json` 近 3 期重复惩罚**挑选最优且不雷同的组合（连 3:4 封面版式也自动轮换！）。

## 全量预设速查表
| 维度 | JSON 字段 | 可选值（均可填 `"auto"`） |
| :--- | :--- | :--- |
| 颜色主题 | `theme` | `cyber_cyan` / `violet_pulse` / `amber_forge` / `emerald_matrix` / `crimson_pulse` / `cobalt_aurora` |
| 背景氛围 | `bg_motion` | `grid_drift` / `radial_breathe` / `scanline_sweep` / `starfield_parallax` |
| **3:4 封面版式** | `cover_style` | **`split_vs`** / **`editorial_magazine`** / **`bento_cards`** / **`spotlight_ring`** |
| 第 1 幕开场 | `s01.variant` | `radar` / `waveform_burst` / `orbit_nodes` / `hex_pulse_grid` |
| 第 2 幕痛点 | `s02.variant` | `dense_grid` / `pipeline_jam` / `funnel_choke` |
| 第 3 幕原理 | `s03.variant` | `router_pods` / `dual_stream_fusion` / `layered_shield` |
| 第 4 幕对比 | `s04.variant` | `bar_cards` / `split_metrics` / `radial_gauges` |
| 字幕动效 | `caption_style` | `spring_pop` / `kinetic_slide` / `neon_flip` / `zoom_punch` / `type_reveal` |

## 常用命令
```powershell
cd "C:\Users\Haokun LI\.gemini\antigravity\scratch\ai-explainer-factory"

# 1. 仅预览智能选择结果（含封面版式 + 各幕动效 + 理由）
python scripts/motion_selector.py episodes/<slug>.json

# 2. 一键全自动选型 + 配音 + 检查 + 3:4 封面 + 渲染 MP4
python scripts/video_factory.py episodes/<slug>.json --check --cover --render

# 3. 单独指定/预览不同 3:4 封面版式（复用配音，极速出图）
python scripts/video_factory.py episodes/<slug>.json --reuse-audio --no-history --cover --cover-style editorial_magazine
```
