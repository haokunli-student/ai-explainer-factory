# AI Explainer Factory (`ai-explainer-factory`)

纯代码驱动、低 Token 消耗的 AI 科普短视频与 3:4 封面自动化生产工坊（`1080×1920`, `30fps`），附带零依赖本地 Web 一键工坊（`http://127.0.0.1:8765`）。

## 目录结构

```text
ai-explainer-factory/
├── assets/
│   ├── css/           # 动效样式库 (animate.min.css, magic.min.css)
│   ├── js/            # GSAP 3.13 插件与 Three.js / GLTFLoader
│   ├── models/        # Sculta 3D 场景辅助舞台 (.glb)
│   │   └── hero/      # 预留：手动上传 Tripo C 端 .glb 主角模型（已 gitignore）
│   ├── fonts/         # 需自行放置 NotoSansSC-VF.ttf（已 gitignore）
│   └── bgm/           # 已内置默认 BGM（we_never_若如初见.mp3）
├── config/
│   └── channels_profile.json   # 视频号运营画像、合规词库、SEO 与节拍阈值
├── episodes/          # 五幕科普剧集 JSON
├── scripts/
│   ├── studio_server.py        # 本地一键工坊后端 (stdlib HTTP)
│   ├── video_factory.py        # HyperFrames + GSAP + edge-tts + ffmpeg 渲染引擎
│   ├── motion_selector.py      # 语义 + 反同质化动效与主题选择器
│   ├── horizon_pipeline.py     # 热点雷达 / Awesome 信息差 / Find-Skills 选题池
│   ├── channels_ops.py         # 视频号短标题、6 大黄金钩子、合规/SEO/节拍体检
│   └── hf_suite_workflow.py    # HyperFrames 套件工作流辅助脚本
├── state/
│   └── usage_history.json      # 近期风格/动效轮换记录
├── studio/
│   └── index.html              # 极简深色一键工坊前端
├── start_studio.bat            # Windows 一键启动脚本
└── WORKFLOW.md                 # 工作流说明
```

## 手机端云端出片（GitHub Actions）

打开仓库 → **Actions** → **Generate AI Explainer Video** → **Run workflow**：
- 在 `topic_choice` 下拉菜单中直接预览并选择 18 个热门中文主题（或选 `auto` 按 `mode` 自动选题 / 配合 `custom_topic`）
- 默认 `speed=1.1` + `use_bgm=true` + `bgm_volume=0.30`，加速后自动混入 `assets/bgm/we_never_若如初见.mp3`
- 跑完后在运行页 **Summary** 直接复制短标题与完整发布文案，底部 **Artifacts** 下载 MP4 成片与 3:4 封面

## 快速启动

1. **补齐被忽略的大文件**（未提交至仓库）：
   - 字体：将 `NotoSansSC-VF.ttf` 放入 `assets/fonts/`
   - 背景音乐（可选）：将 `.mp3` 放入 `assets/bgm/`（或在前端页面直接上传）
2. **启动本地一键工坊**：
   ```powershell
   python scripts/studio_server.py --port 8765
   ```
   或直接双击 `start_studio.bat`，然后访问 `http://127.0.0.1:8765`。
3. **命令行直接渲染**：
   ```powershell
   python scripts/video_factory.py episodes/<slug>.json --auto-select --check --cover --render --speed 1.1 --bgm auto --bgm-volume 0.30
   ```
4. **视频号运营体检**：
   ```powershell
   python scripts/channels_ops.py episodes/<slug>.json
   ```

## 环境依赖

- Python 3.10+（`edge-tts`、`ffmpeg`）
- Node.js + HyperFrames CLI
- 零 Tripo API 依赖：3D 主角模型仅支持通过前端上传 C 端 `.glb` 文件
