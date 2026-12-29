#!/usr/bin/env python3
"""Horizon topic radar + schema-complete episode script generator (stdlib only).

Scores fresh AI science-explainer topics using the Horizon editorial rubric:
  science_depth (0.30) + visual_explainability (0.30) + data_concreteness (0.25) + timeliness (0.15)

Produces complete episode JSON dicts compatible with every animation variant and
3:4 cover layout in scripts/video_factory.py, with strict zero-'Horizon' sanitization.
"""

from __future__ import annotations

import hashlib
import json
import math
import pathlib
import re
import time
import urllib.request

FACTORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
LEGACY_HORIZON_FILE = pathlib.Path(
    r"C:\Users\Haokun LI\.gemini\antigravity\scratch\horizon-moe-explainer\output\horizon_analysis.json"
)
CHANNELS_PROFILE_FILE = FACTORY_ROOT / "config" / "channels_profile.json"

FALLBACK_INFO_GAP_ANGLES: list[dict] = [
    {"id": "paper_decode", "label": "一手论文拆解", "keywords": ["论文", "paper", "arxiv", "原理", "架构", "注意力", "扩散", "量化"], "bonus": 0.45},
    {"id": "oss_dividend", "label": "海外开源红利", "keywords": ["开源", "本地", "端侧", "消费级", "免费", "部署", "30b"], "bonus": 0.50},
    {"id": "counter_intuitive", "label": "反常识实测", "keywords": ["提速", "省", "暴降", "不堆参数", "慢思考", "无损", "%", "倍"], "bonus": 0.40},
]


def _load_info_gap_angles() -> list[dict]:
    if CHANNELS_PROFILE_FILE.exists():
        try:
            data = json.loads(CHANNELS_PROFILE_FILE.read_text(encoding="utf-8"))
            angles = data.get("awesome_info_gap", {}).get("angles")
            if isinstance(angles, list) and angles:
                return angles
        except Exception:
            pass
    return FALLBACK_INFO_GAP_ANGLES


def _apply_info_gap_score(item: dict, angles: list[dict]) -> dict:
    blob = " ".join(str(item.get(k) or "") for k in ("title", "keyword", "metric", "summary", "category")).lower()
    best_label = "前沿技术速递"
    best_bonus = 0.0
    for ang in angles:
        kws = ang.get("keywords") or []
        hits = sum(1 for kw in kws if str(kw).lower() in blob)
        if hits > 0:
            raw_b = float(ang.get("bonus", 0.35)) + (hits - 1) * 0.05
            if raw_b > best_bonus:
                best_bonus = min(0.50, round(raw_b, 2))
                best_label = str(ang.get("label") or best_label)
    base_score = float(item.get("weighted_score", 8.0))
    item["info_gap_angle"] = best_label
    item["info_gap_bonus"] = best_bonus
    item["weighted_score"] = round(min(10.0, base_score + best_bonus), 2)
    return item

RUBRIC_WEIGHTS = {
    "science_depth": 0.30,
    "visual_explainability": 0.30,
    "data_concreteness": 0.25,
    "timeliness": 0.15,
}

# Rich curated pool of concrete, visually explainable AI science topics
CURATED_POOL: list[dict] = [
    {
        "id": "speculative_decoding_speedup",
        "slug": "speculative_decoding_speedup",
        "title": "大模型推理提速 3 倍：投机解码怎么做到不掉精度？",
        "keyword": "投机解码",
        "metric": "提速 3.2 倍",
        "category": "Inference",
        "summary": "用一个小草稿模型先快速猜出 5 个 token，再让大模型一次并行验证，输出分布与原模型严格一致。",
        "scores": {"science_depth": 9.3, "visual_explainability": 9.5, "data_concreteness": 9.2, "timeliness": 8.9},
        "source": "Curated Radar",
        "script_seed": {
            "badge": "2026.12 · 推理加速科普",
            "t1": "大模型吐字慢", "t2p": "怎么做到", "t2a": "提速 3 倍？",
            "tags": ["草稿小模型", "并行验证", "零精度损失", "KV 复用"],
            "winner_label": "投机解码",
            "old_title_p": "逐字串行，", "old_title_a": "算力严重空转",
            "old_input_tag": "GPU", "old_input": "“每吐一个字，都要读一遍千亿权重？”",
            "funnel_top": "千亿参数逐词读取", "funnel_neck": "显存带宽严重瓶颈",
            "lost_tags": ["算力空转", "延迟拉长"],
            "old_bl": "一次只算一个 Token", "old_br": "带宽吃满 · 算力闲置",
            "new_title_p": "草稿先跑：", "new_title_a": "一次批验 5 个词",
            "streams": ["小模型快速起草", "大模型并行验卷"],
            "layers": ["草稿预测 5 词", "大模型一次打分", "数学无损回退"],
            "pods": ["草稿生成", "候选词栈", "并行打分", "概率对齐", "拒绝采样", "前缀复用", "权重常驻", "流畅吐字"],
            "output_label": "提速 3.2 倍且无损",
            "stat_label": "单句生成耗时", "stat_from": "3.2s", "stat_num_from": 32, "stat_num_to": 10, "stat_unit": "0ms", "stat_note": "· 提速 3.2x",
            "cards": [
                {"title": "推理生成速度", "badge": "3.2x", "old_label": "逐词", "old_val": "35 tok/s", "new_label": "投机", "new_val": "112 tok/s", "old_scale": 0.31, "new_scale": 1.0, "gauge_pct": 92},
                {"title": "输出精度保留", "badge": "100%", "old_label": "基准", "old_val": "原分布", "new_label": "投机", "new_val": "数学无损", "old_scale": 1.0, "new_scale": 1.0, "gauge_pct": 100},
                {"title": "显存带宽利用", "badge": "拉满", "old_label": "逐词", "old_val": "频繁读取", "new_label": "投机", "new_val": "批处理复用", "old_scale": 0.36, "new_scale": 0.90, "gauge_pct": 88},
            ],
            "banner_title": "不改权重也能把推理拉快 3 倍", "banner_sub": "小模型打草稿 · 大模型一次批验", "banner_val": "3.2x",
            "old_thesis": "大象搬砖 · 一字一读", "new_thesis_1": "小车先探路", "new_thesis_a": "大车一次全校验",
            "cover_l1a": "提速3倍", "cover_l1r": "秘诀", "cover_l2p": "小模型打草稿", "cover_l2a": "零损失？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "投机解码", "cover_sub_s": "：数学严格无损加速",
            "cover_lnodes": ["逐字预测", "反复读权重", "带宽堵死", "算力空转"],
            "cover_chips": [["速度", "3.2x"], ["精度", "100%"], ["零改", "权重"]],
        },
    },
    {
        "id": "kv_cache_compression",
        "slug": "kv_cache_compression",
        "title": "百万长上下文不爆显存：KV Cache 压缩到底省了什么？",
        "keyword": "KV压缩",
        "metric": "显存省 80%",
        "category": "Memory",
        "summary": "随着对话变长，注意力历史缓存会迅速撑爆显存。MLA 低秩压缩与滑动窗口可以把缓存直接砍掉约 80%。",
        "scores": {"science_depth": 9.4, "visual_explainability": 9.2, "data_concreteness": 9.1, "timeliness": 9.0},
        "source": "Curated Radar",
        "script_seed": {
            "badge": "2026.12 · 长上下文科普",
            "t1": "对话越聊越长", "t2p": "显存怎么", "t2a": "直接省 80%？",
            "tags": ["百万上下文", "KV 缓存", "MLA 压缩", "显存减负"],
            "winner_label": "KV 压缩",
            "old_title_p": "历史记忆，", "old_title_a": "越存越爆满",
            "old_input_tag": "MEM", "old_input": "“读完一整本书，记忆表格比模型还大？”",
            "funnel_top": "完整 KV 历史矩阵", "funnel_neck": "显存容量瞬间触顶",
            "lost_tags": ["缓存暴涨", "并发骤降"],
            "old_bl": "每多一个词就存两份向量", "old_br": "长文本直接 OOM",
            "new_title_p": "三层瘦身：", "new_title_a": "只存关键摘要",
            "streams": ["低秩投影压缩", "关键 Token 留存"],
            "layers": ["MLA 低秩压缩", "INT8 缓存量化", "冷热窗口驱逐"],
            "pods": ["历史笔记", "低秩矩阵", "语义聚焦", "窗口滑移", "向量量化", "按需还原", "高并发槽", "长文流畅"],
            "output_label": "显存直降 80%",
            "stat_label": "KV 缓存占用", "stat_from": "100%", "stat_num_from": 100, "stat_num_to": 20, "stat_unit": "%", "stat_note": "· 省下 80%",
            "cards": [
                {"title": "缓存显存节省", "badge": "省 80%", "old_label": "原版", "old_val": "完整矩阵", "new_label": "压缩", "new_val": "仅剩 20%", "old_scale": 1.0, "new_scale": 0.20, "gauge_pct": 80},
                {"title": "长文召回精度", "badge": "97%", "old_label": "原版", "old_val": "基准 100%", "new_label": "压缩", "new_val": "几乎无损", "old_scale": 1.0, "new_scale": 0.97, "gauge_pct": 97},
                {"title": "并发用户容量", "badge": "扩 4x", "old_label": "原版", "old_val": "单机少数", "new_label": "压缩", "new_val": "吞吐飙升", "old_scale": 0.25, "new_scale": 0.95, "gauge_pct": 90},
            ],
            "banner_title": "长文本真正卡脖子的不是参数", "banner_sub": "压缩历史笔记 · 百万上下文稳跑", "banner_val": "省 80%",
            "old_thesis": "把整本书一字不漏抄十遍", "new_thesis_1": "提炼高密度摘要", "new_thesis_a": "长记忆轻松装进显存",
            "cover_l1a": "省80%", "cover_l1r": "显存", "cover_l2p": "百万长文", "cover_l2a": "为什么不卡？",
            "cover_sub_p": "揭秘 ", "cover_sub_a": "KV Cache 压缩", "cover_sub_s": "：并发直接翻 4 倍",
            "cover_lnodes": ["完整记忆表", "显存被吃光", "并发骤降", "长文卡死"],
            "cover_chips": [["显存", "-80%"], ["召回", "97%"], ["并发", "4x"]],
        },
    },
    {
        "id": "test_time_compute_scaling",
        "slug": "test_time_compute_scaling",
        "title": "不堆参数也能变聪明？拆解「思考时间换智商」新法则",
        "keyword": "慢思考",
        "metric": "推理提升 2.6x",
        "category": "Reasoning",
        "summary": "与其盲目扩大训练规模，让模型在回答前多做搜索、验证与自我纠错，正在成为新的能力增长曲线。",
        "scores": {"science_depth": 9.5, "visual_explainability": 9.1, "data_concreteness": 8.8, "timeliness": 9.3},
        "source": "Curated Radar",
        "script_seed": {
            "badge": "2026.12 · 推理范式科普",
            "t1": "参数不动了", "t2p": "AI 靠什么", "t2a": "越想越聪明？",
            "tags": ["测试时计算", "思维链搜索", "自我验证", "推理 Scaling"],
            "winner_label": "慢思考引擎",
            "old_title_p": "张口就答，", "old_title_a": "一遇难题就翻车",
            "old_input_tag": "FAST", "old_input": "“复杂数学证明，一秒直觉蒙答案？”",
            "funnel_top": "单路直觉前向输出", "funnel_neck": "错一步后面全跑偏",
            "lost_tags": ["幻觉放大", "无法回溯"],
            "old_bl": "没有打草稿与复盘机会", "old_br": "复杂任务正确率骤降",
            "new_title_p": "双轨思考：", "new_title_a": "多路径搜索校验",
            "streams": ["候选推理树展开", "过程奖励打分剪枝"],
            "layers": ["拆解子问题", "多路草稿验证", "错误分支回溯"],
            "pods": ["问题拆解", "草稿树", "反例检查", "步骤打分", "剪枝回溯", "交叉核验", "结论收敛", "稳健输出"],
            "output_label": "复杂题正确率飙升",
            "stat_label": "难题解出率", "stat_from": "32%", "stat_num_from": 32, "stat_num_to": 84, "stat_unit": "%", "stat_note": "· 提升 2.6x",
            "cards": [
                {"title": "数学推理得分", "badge": "84%", "old_label": "直答", "old_val": "约 32%", "new_label": "慢想", "new_val": "高达 84%", "old_scale": 0.32, "new_scale": 0.84, "gauge_pct": 84},
                {"title": "错误自我拦截", "badge": "强检出", "old_label": "直答", "old_val": "错到底", "new_label": "慢想", "new_val": "自动回溯", "old_scale": 0.25, "new_scale": 0.90, "gauge_pct": 90},
                {"title": "训练成本增量", "badge": "省预算", "old_label": "堆参", "old_val": "指数暴涨", "new_label": "慢想", "new_val": "按需分配", "old_scale": 0.95, "new_scale": 0.35, "gauge_pct": 78},
            ],
            "banner_title": "AI 增长第二曲线：用思考换智商", "banner_sub": "简单题秒回 · 难题自动多想几步", "banner_val": "2.6x",
            "old_thesis": "只能靠猛堆预训练参数", "new_thesis_1": "回答前打草稿验算", "new_thesis_a": "小模型也能解大难题",
            "cover_l1a": "慢思考", "cover_l1r": "爆发", "cover_l2p": "不堆参数", "cover_l2a": "怎么变更强？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "测试时计算", "cover_sub_s": "：难题解出率暴涨 2.6 倍",
            "cover_lnodes": ["单路直觉", "错一步全偏", "无法回溯", "难题翻车"],
            "cover_chips": [["解出", "84%"], ["提升", "2.6x"], ["自动", "回溯"]],
        },
    },
    {
        "id": "sparse_attention_longctx",
        "slug": "sparse_attention_longctx",
        "title": "注意力算力暴降 90%：稀疏注意力如何读完百万字？",
        "keyword": "稀疏注意",
        "metric": "计算省 90%",
        "category": "Architecture",
        "summary": "传统全局注意力计算量随长度平方爆炸，稀疏注意力通过全局锚点加局部窗口，只看真正相关的词。",
        "scores": {"science_depth": 9.2, "visual_explainability": 9.6, "data_concreteness": 9.0, "timeliness": 8.7},
        "source": "Curated Radar",
        "script_seed": {
            "badge": "2026.12 · 架构原理解密",
            "t1": "读百万字代码", "t2p": "算力怎么", "t2a": "直接省 90%？",
            "tags": ["平方爆炸", "全局锚点", "块稀疏", "超长上下文"],
            "winner_label": "稀疏注意力",
            "old_title_p": "全员互盯，", "old_title_a": "长度翻倍算力翻四倍",
            "old_input_tag": "O(n²)", "old_input": "“十万字每个词都要跟其他十万词算一遍？”",
            "funnel_top": "全连接注意力矩阵", "funnel_neck": "计算量呈平方级炸裂",
            "lost_tags": ["算力爆表", "首字极慢"],
            "old_bl": "90% 权重接近零却照算", "old_br": "长文推理贵到用不起",
            "new_title_p": "精准聚焦：", "new_title_a": "只连关键语义块",
            "streams": ["局部窗口精读", "全局锚点直连"],
            "layers": ["块级重要性打分", "动态跳过无关块", "局部+全局融合"],
            "pods": ["段落分块", "粗略筛查", "全局锚点", "局部滑窗", "高分激活", "低分跳过", "上下文齐", "极速响应"],
            "output_label": "算力直降 90%",
            "stat_label": "无效注意力计算", "stat_from": "100%", "stat_num_from": 100, "stat_num_to": 10, "stat_unit": "%", "stat_note": "· 省下 90%",
            "cards": [
                {"title": "无效计算削减", "badge": "省 90%", "old_label": "稠密", "old_val": "全矩阵算", "new_label": "稀疏", "new_val": "仅算 10%", "old_scale": 1.0, "new_scale": 0.12, "gauge_pct": 90},
                {"title": "关键信息保留", "badge": "96%", "old_label": "稠密", "old_val": "基准 100%", "new_label": "稀疏", "new_val": "精准命中", "old_scale": 1.0, "new_scale": 0.96, "gauge_pct": 96},
                {"title": "长文首字延迟", "badge": "快 6x", "old_label": "稠密", "old_val": "等待漫长", "new_label": "稀疏", "new_val": "秒级响应", "old_scale": 0.95, "new_scale": 0.18, "gauge_pct": 86},
            ],
            "banner_title": "像人眼一样跳过废话只盯重点", "banner_sub": "动态分块筛选 · 百万字秒级首响", "banner_val": "省 90%",
            "old_thesis": "每个词都和全篇两两连线", "new_thesis_1": "局部精读 + 全局锚点", "new_thesis_a": "算力省 90% 照样懂",
            "cover_l1a": "省90%", "cover_l1r": "算力", "cover_l2p": "稀疏注意力", "cover_l2a": "怎么做到的？",
            "cover_sub_p": "告别 ", "cover_sub_a": "O(n²) 爆炸", "cover_sub_s": "：长文首字提速 6 倍",
            "cover_lnodes": ["全员两两连线", "平方级爆炸", "无效计算 90%", "首字极慢"],
            "cover_chips": [["算力", "-90%"], ["保留", "96%"], ["首字", "6x"]],
        },
    },
    {
        "id": "diffusion_transformer_video",
        "slug": "diffusion_transformer_video",
        "title": "视频生成为什么突然连贯了？拆解 DiT 扩散架构",
        "keyword": "DiT架构",
        "metric": "一致性 94%",
        "category": "Multimodal",
        "summary": "从卷积 UNet 切换到 Diffusion Transformer，把时间、空间和文字切成统一 Token，让长镜头物理连贯度质变。",
        "scores": {"science_depth": 9.1, "visual_explainability": 9.7, "data_concreteness": 8.6, "timeliness": 9.0},
        "source": "Curated Radar",
        "script_seed": {
            "badge": "2026.12 · 视频生成科普",
            "t1": "AI 生成视频", "t2p": "凭什么不再", "t2a": "画面崩坏？",
            "tags": ["DiT 架构", "时空补丁", "统一 Token", "长镜头一致"],
            "winner_label": "DiT 扩散",
            "old_title_p": "逐帧乱猜，", "old_title_a": "三秒后人物就变脸",
            "old_input_tag": "VID", "old_input": "“为什么老模型生成视频像闪烁幻灯片？”",
            "funnel_top": "局部卷积视野受限", "funnel_neck": "前后帧缺乏全局联系",
            "lost_tags": ["人物变形", "物理穿模"],
            "old_bl": "只顾眼前一帧 · 忘了上一秒", "old_br": "长镜头连贯性极差",
            "new_title_p": "时空统一：", "new_title_a": "把视频切成积木块",
            "streams": ["空间补丁编码", "时间轴全局对齐"],
            "layers": ["视频切分时空块", "文字+画面同空间", "全局去噪成片"],
            "pods": ["画面分块", "时间位置", "文字指令", "联合注意", "去噪迭代", "光影一致", "运动平滑", "高清成片"],
            "output_label": "连贯度高达 94%",
            "stat_label": "跨帧一致评分", "stat_from": "51%", "stat_num_from": 51, "stat_num_to": 94, "stat_unit": "%", "stat_note": "· 质变飞跃",
            "cards": [
                {"title": "角色一致性", "badge": "94%", "old_label": "旧版", "old_val": "易变脸", "new_label": "DiT", "new_val": "全程稳", "old_scale": 0.51, "new_scale": 0.94, "gauge_pct": 94},
                {"title": "物理运动自然", "badge": "提升", "old_label": "旧版", "old_val": "易穿模", "new_label": "DiT", "new_val": "顺滑连贯", "old_scale": 0.44, "new_scale": 0.89, "gauge_pct": 89},
                {"title": "算力扩展效率", "badge": "高扩展", "old_label": "UNet", "old_val": "触及天花板", "new_label": "DiT", "new_val": "规模持续涨", "old_scale": 0.48, "new_scale": 0.92, "gauge_pct": 92},
            ],
            "banner_title": "像拼乐高一样统一理解时间与空间", "banner_sub": "DiT 成为下一代视频生成基石", "banner_val": "94%",
            "old_thesis": "靠卷积一帧一帧硬拼", "new_thesis_1": "时空统一切块去噪", "new_thesis_a": "长镜头丝滑不崩坏",
            "cover_l1a": "DiT", "cover_l1r": "破局", "cover_l2p": "AI 视频怎么", "cover_l2a": "不崩坏？",
            "cover_sub_p": "揭秘 ", "cover_sub_a": "Diffusion Transformer", "cover_sub_s": "：连贯度飙至 94%",
            "cover_lnodes": ["卷积视野小", "前后帧失联", "人物乱变脸", "物理穿模"],
            "cover_chips": [["一致", "94%"], ["时空", "分块"], ["全局", "对齐"]],
        },
    },
    {
        "id": "world_model_physics",
        "slug": "world_model_physics",
        "title": "AI 开始懂重力与因果？一分钟看懂世界模型底层原理",
        "keyword": "世界模型",
        "metric": "预测准度 91%",
        "category": "World Model",
        "summary": "世界模型不只预测像素，而是在潜空间里推演物体状态、重力与碰撞，提前模拟未来几秒的演化。",
        "scores": {"science_depth": 9.2, "visual_explainability": 9.4, "data_concreteness": 8.4, "timeliness": 9.4},
        "source": "Curated Radar",
        "script_seed": {
            "badge": "2026.12 · 前沿科学科普",
            "t1": "AI 不只画画面", "t2p": "开始学会", "t2a": "推演物理？",
            "tags": ["世界模型", "潜空间模拟", "因果预测", "具身智能"],
            "winner_label": "世界模型",
            "old_title_p": "只记像素，", "old_title_a": "根本不懂因果规律",
            "old_input_tag": "SIM", "old_input": "“杯子掉到地上为什么会碎，而不是飘起来？”",
            "funnel_top": "像素表层概率拼贴", "funnel_neck": "缺少内部物理状态",
            "lost_tags": ["重力失效", "碰撞穿帮"],
            "old_bl": "只模仿长什么样", "old_br": "不会推演下一步发生什么",
            "new_title_p": "潜空间沙盘：", "new_title_a": "先在脑海里预演",
            "streams": ["当前状态编码", "动作因果推演"],
            "layers": ["抽象状态压缩", "潜空间动力学", "未来帧解码"],
            "pods": ["视觉感知", "状态压缩", "物理引擎", "重力约束", "动作注入", "碰撞推演", "风险预判", "决策输出"],
            "output_label": "提前预演未来轨迹",
            "stat_label": "物理预测准度", "stat_from": "46%", "stat_num_from": 46, "stat_num_to": 91, "stat_unit": "%", "stat_note": "· 大幅跃迁",
            "cards": [
                {"title": "因果推演准度", "badge": "91%", "old_label": "像素", "old_val": "约 46%", "new_label": "世界", "new_val": "高达 91%", "old_scale": 0.46, "new_scale": 0.91, "gauge_pct": 91},
                {"title": "规划安全余量", "badge": "高安全", "old_label": "试错", "old_val": "真机硬撞", "new_label": "世界", "new_val": "先模拟后动", "old_scale": 0.32, "new_scale": 0.93, "gauge_pct": 93},
                {"title": "计算压缩倍率", "badge": "极轻量", "old_label": "像素", "old_val": "逐点计算", "new_label": "潜空", "new_val": "抽象推演", "old_scale": 0.92, "new_scale": 0.28, "gauge_pct": 85},
            ],
            "banner_title": "给 AI 装上脑内物理沙盘", "banner_sub": "自动驾驶与机器人的下一块拼图", "banner_val": "91%",
            "old_thesis": "只在像素表面做填空题", "new_thesis_1": "在潜空间预演未来", "new_thesis_a": "真正学会理解因果",
            "cover_l1a": "世界模型", "cover_l1r": "", "cover_l2p": "AI 终于懂", "cover_l2a": "物理因果了？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "潜空间沙盘", "cover_sub_s": "：预测准度达 91%",
            "cover_lnodes": ["像素拼贴", "不懂重力", "动作乱猜", "容易穿帮"],
            "cover_chips": [["准度", "91%"], ["潜空间", "沙盘"], ["具身", "智能"]],
        },
    },
]


def _score(scores: dict[str, float]) -> float:
    total = sum(scores.get(k, 8.0) * w for k, w in RUBRIC_WEIGHTS.items())
    return round(total, 2)


def _strip_forbidden(obj):
    if isinstance(obj, str):
        return re.sub(r"horizon", "", obj, flags=re.IGNORECASE).strip()
    if isinstance(obj, list):
        return [_strip_forbidden(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _strip_forbidden(v) for k, v in obj.items()}
    return obj


def _try_fetch_hn_hot() -> list[dict]:
    url = "https://hn.algolia.com/api/v1/search?query=AI+LLM+inference+quantization+model&tags=story&hitsPerPage=5"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        out = []
        for hit in data.get("hits", [])[:3]:
            raw_title = (hit.get("title") or "").strip()
            if not raw_title or len(raw_title) < 12:
                continue
            clean = re.sub(r"horizon", "", raw_title, flags=re.IGNORECASE).strip()
            short_hash = hashlib.md5(clean.encode("utf-8")).hexdigest()[:6]
            out.append({
                "id": f"hn_{short_hash}",
                "slug": f"hn_ai_{short_hash}",
                "title": f"热点速递：{clean[:42]}",
                "keyword": clean.split()[0][:8],
                "metric": f"{hit.get('points', 120)}+ 热度",
                "category": "Live HN",
                "summary": f"来自实时科技热榜：{clean}",
                "scores": {"science_depth": 8.2, "visual_explainability": 8.1, "data_concreteness": 8.0, "timeliness": 9.6},
                "source": "HN Live",
            })
        return out
    except Exception:
        return []


# Curated Awesome 信息差 topic pool (high information-gap AI explainer topics)
AWESOME_INFO_GAP_POOL: list[dict] = [
    {
        "id": "mcp_agent_protocol_gap",
        "slug": "mcp_agent_protocol_gap",
        "title": "MCP 协议凭什么统一 AI 工具接口？一条标准接管全网软件",
        "keyword": "MCP协议",
        "metric": "开发省 80%",
        "category": "OSS Dividend",
        "summary": "告别每接一个软件就写一套胶水代码，MCP 用统一标准让任意大模型即插即用地调用本地文件、数据库与开源工具。",
        "scores": {"science_depth": 9.1, "visual_explainability": 9.4, "data_concreteness": 9.0, "timeliness": 9.5},
        "source": "Awesome 信息差",
        "script_seed": {
            "badge": "2026.12 · 开源协议拆解",
            "t1": "AI 接工具太乱", "t2p": "MCP 怎么", "t2a": "一条标准全打通？",
            "tags": ["MCP 协议", "开源红利", "即插即用", "Agent 生态"],
            "winner_label": "MCP 协议",
            "old_title_p": "M×N 胶水代码，", "old_title_a": "换个模型就得重写",
            "old_input_tag": "DEV", "old_input": "“5 个模型接 10 个软件，要维护 50 套接口？”",
            "funnel_top": "私有接口反复适配", "funnel_neck": "跨工具调用门槛极高",
            "lost_tags": ["重复造轮子", "生态割裂"],
            "old_bl": "每加一个插件全线返工", "old_br": "维护成本指数爆炸",
            "new_title_p": "统一插座：", "new_title_a": "一次开发全模型通用",
            "streams": ["统一 JSON-RPC 通道", "动态工具能力发现"],
            "layers": ["客户端标准握手", "工具列表自动暴露", "沙箱安全调用"],
            "pods": ["统一协议", "能力清单", "权限确认", "本地文件", "数据库查", "代码仓库", "浏览器控", "即插即用"],
            "output_label": "开发量直降 80%",
            "stat_label": "接口适配工作量", "stat_from": "100%", "stat_num_from": 100, "stat_num_to": 20, "stat_unit": "%", "stat_note": "· 省下 80%",
            "cards": [
                {"title": "适配开发量", "badge": "省 80%", "old_label": "私有", "old_val": "M×N 套", "new_label": "MCP", "new_val": "M+N 套", "old_scale": 1.0, "new_scale": 0.22, "gauge_pct": 80},
                {"title": "工具复用率", "badge": "95%", "old_label": "私有", "old_val": "绑定单模型", "new_label": "MCP", "new_val": "全平台通用", "old_scale": 0.30, "new_scale": 0.95, "gauge_pct": 95},
                {"title": "开源插件数", "badge": "爆发", "old_label": "私有", "old_val": "各自为战", "new_label": "MCP", "new_val": "社区共享", "old_scale": 0.28, "new_scale": 0.92, "gauge_pct": 90},
            ],
            "banner_title": "AI 时代的 USB-C 通用接口", "banner_sub": "写一次插件 · 所有 Agent 都能用", "banner_val": "省 80%",
            "old_thesis": "每个软件单独写私有胶水代码", "new_thesis_1": "一套 MCP 开源标准", "new_thesis_a": "即插即用接管全网工具",
            "cover_l1a": "MCP", "cover_l1r": "统一", "cover_l2p": "怎么省下", "cover_l2a": "80%开发？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "MCP 协议", "cover_sub_s": "：AI 时代的 USB-C",
            "cover_lnodes": ["私有接口多", "换模型重写", "生态割裂", "维护爆炸"],
            "cover_chips": [["开发", "-80%"], ["复用", "95%"], ["开源", "标准"]],
        },
    },
    {
        "id": "grpo_rl_without_critic",
        "slug": "grpo_rl_without_critic",
        "title": "砍掉半个网络反而更强？拆解 GRPO 强化学习省显存秘诀",
        "keyword": "GRPO算法",
        "metric": "显存砍半",
        "category": "Paper Decode",
        "summary": "传统 PPO 要同时养一个同等大小的 Critic 裁判模型，GRPO 改为让同一题生成一组答案互相比较，直接省下一半显存。",
        "scores": {"science_depth": 9.4, "visual_explainability": 9.3, "data_concreteness": 9.1, "timeliness": 9.3},
        "source": "Awesome 信息差",
        "script_seed": {
            "badge": "2026.12 · 一手论文拆解",
            "t1": "砍掉裁判模型", "t2p": "训练显存", "t2a": "直接省一半？",
            "tags": ["GRPO 算法", "省显存", "组内打分", "推理训练"],
            "winner_label": "GRPO",
            "old_title_p": "双倍身板：", "old_title_a": "养个裁判一样吃显存",
            "old_input_tag": "PPO", "old_input": "“训练一个 70B 模型，还要再塞一个 70B 裁判？”",
            "funnel_top": "策略模型 + 价值裁判", "funnel_neck": "显存开销直接翻倍",
            "lost_tags": ["显存告急", "训练极贵"],
            "old_bl": "两份大模型权重常驻显存", "old_br": "中小团队根本玩不起",
            "new_title_p": "组内赛马：", "new_title_a": "让一组答案互相对比",
            "streams": ["同题并发采一组解", "组内均值算相对优势"],
            "layers": ["去除独立 Critic", "组内奖励归一化", "轻量策略更新"],
            "pods": ["问题输入", "多路采样", "规则验算", "组内均值", "优势打分", "KL 约束", "权重更新", "推理变强"],
            "output_label": "显存直接砍半",
            "stat_label": "训练显存占用", "stat_from": "100%", "stat_num_from": 100, "stat_num_to": 50, "stat_unit": "%", "stat_note": "· 砍掉 50%",
            "cards": [
                {"title": "训练显存占用", "badge": "省 50%", "old_label": "PPO", "old_val": "双模型常驻", "new_label": "GRPO", "new_val": "单模型轻跑", "old_scale": 1.0, "new_scale": 0.50, "gauge_pct": 50},
                {"title": "推理得分表现", "badge": "更高", "old_label": "PPO", "old_val": "裁判易漂移", "new_label": "GRPO", "new_val": "客观规则稳", "old_scale": 0.72, "new_scale": 0.94, "gauge_pct": 94},
                {"title": "部署硬件门槛", "badge": "腰斩", "old_label": "PPO", "old_val": "集群起跳", "new_label": "GRPO", "new_val": "单机可复现", "old_scale": 0.95, "new_scale": 0.45, "gauge_pct": 82},
            ],
            "banner_title": "去掉裁判反而跑出更强推理能力", "banner_sub": "组内相对打分 · 训练门槛直接腰斩", "banner_val": "省 50%",
            "old_thesis": "非得再养一个同等大裁判模型", "new_thesis_1": "同题多解组内赛马", "new_thesis_a": "省一半显存还更稳",
            "cover_l1a": "GRPO", "cover_l1r": "砍半", "cover_l2p": "去掉裁判", "cover_l2a": "怎么更强？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "GRPO 算法", "cover_sub_s": "：训练显存直接省 50%",
            "cover_lnodes": ["额外养裁判", "显存翻倍", "易奖励漂移", "成本高昂"],
            "cover_chips": [["显存", "-50%"], ["得分", "更高"], ["单机", "可跑"]],
        },
    },
    {
        "id": "local_whisper_asr_realtime",
        "slug": "local_whisper_asr_realtime",
        "title": "零 API 费离线转写：端侧语音模型怎么做到比实时快 10 倍？",
        "keyword": "端侧转写",
        "metric": "提速 10 倍",
        "category": "OSS Dividend",
        "summary": "通过 INT8 量化、VAD 静音跳过与 C++ 推理加速，消费级笔记本也能零费用本地完成高精度语音转字幕。",
        "scores": {"science_depth": 8.9, "visual_explainability": 9.3, "data_concreteness": 9.3, "timeliness": 9.1},
        "source": "Awesome 信息差",
        "script_seed": {
            "badge": "2026.12 · 端侧开源红利",
            "t1": "一小时录音", "t2p": "本地离线", "t2a": "6 分钟转完？",
            "tags": ["端侧转写", "零 API 费", "INT8 量化", "VAD 跳过"],
            "winner_label": "端侧转写",
            "old_title_p": "云端付费：", "old_title_a": "慢还担心隐私外泄",
            "old_input_tag": "ASR", "old_input": "“会议录音动辄两小时，上传云端既贵又慢？”",
            "funnel_top": "完整静音波形逐秒算", "funnel_neck": "网络上传与计费门槛",
            "lost_tags": ["按分钟烧钱", "隐私风险"],
            "old_bl": "大量静音段被无效识别", "old_br": "离线环境完全不可用",
            "new_title_p": "本地引擎：", "new_title_a": "剪掉静音再量化飙车",
            "streams": ["VAD 静音片段跳过", "INT8 权重极速解码"],
            "layers": ["音频端点检测", "量化模型加载", "并行时间轴对齐"],
            "pods": ["本地录音", "静音剪除", "特征提取", "INT8 量化", "束搜索解", "标点恢复", "词级时间", "导出字幕"],
            "output_label": "比实时快 10 倍",
            "stat_label": "1小时转写耗时", "stat_from": "60m", "stat_num_from": 60, "stat_num_to": 6, "stat_unit": "min", "stat_note": "· 提速 10x",
            "cards": [
                {"title": "转写推理速度", "badge": "10x", "old_label": "原版", "old_val": "1x 实时", "new_label": "优化", "new_val": "10x 飞速", "old_scale": 0.12, "new_scale": 1.0, "gauge_pct": 95},
                {"title": "API 调用成本", "badge": "0 元", "old_label": "云端", "old_val": "按时计费", "new_label": "本地", "new_val": "永久免费", "old_scale": 0.90, "new_scale": 0.05, "gauge_pct": 100},
                {"title": "数据隐私安全", "badge": "全离线", "old_label": "云端", "old_val": "需上传音频", "new_label": "本地", "new_val": "不出本机", "old_scale": 0.35, "new_scale": 0.98, "gauge_pct": 98},
            ],
            "banner_title": "把语音转写变成笔记本原生能力", "banner_sub": "零费用 · 全离线 · 准确率比肩云端", "banner_val": "10x",
            "old_thesis": "每段录音都得上传云端付费", "new_thesis_1": "量化加静音跳过", "new_thesis_a": "本机离线快 10 倍",
            "cover_l1a": "快10倍", "cover_l1r": "免费", "cover_l2p": "端侧转写", "cover_l2a": "零API费？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "离线语音引擎", "cover_sub_s": "：隐私安全还省钱",
            "cover_lnodes": ["上传耗时", "按分钟付费", "静音空算", "隐私担忧"],
            "cover_chips": [["速度", "10x"], ["费用", "0元"], ["隐私", "离线"]],
        },
    },
    {
        "id": "flash_attention_hbm_sram",
        "slug": "flash_attention_hbm_sram",
        "title": "不改数学公式却提速 4 倍：FlashAttention 怎么绕开显存墙？",
        "keyword": "FlashAttn",
        "metric": "提速 4 倍",
        "category": "Paper Decode",
        "summary": "大模型瓶颈往往不是算力不够，而是显存搬运太慢。FlashAttention 用分块驻留片上 SRAM，几乎不写回大矩阵。",
        "scores": {"science_depth": 9.5, "visual_explainability": 9.6, "data_concreteness": 9.2, "timeliness": 8.9},
        "source": "Awesome 信息差",
        "script_seed": {
            "badge": "2026.12 · 经典论文必看",
            "t1": "算力明明没满", "t2p": "怎么绕开", "t2a": "显卡显存墙？",
            "tags": ["FlashAttn", "SRAM 分块", "零数学损失", "显存省 90%"],
            "winner_label": "FlashAttn",
            "old_title_p": "反复搬砖：", "old_title_a": "算得快却等在读写上",
            "old_input_tag": "HBM", "old_input": "“GPU 算术单元吃不饱，全卡死在来回读显存？”",
            "funnel_top": "完整注意力矩阵写回", "funnel_neck": "HBM 显存带宽堵塞",
            "lost_tags": ["读写爆炸", "带宽堵死"],
            "old_bl": "算一步写回慢速显存一次", "old_br": "长序列显存直接爆表",
            "new_title_p": "分块驻留：", "new_title_a": "只在高速缓存里算完",
            "streams": ["QKV 小块切分加载", "片上在线 Softmax 融合"],
            "layers": ["按块切进 SRAM", "算子融合不落地", "反向按需重算"],
            "pods": ["块级切分", "高速驻留", "在线归一", "算子融合", "免写回库", "低显存峰", "无损输出", "训练飙车"],
            "output_label": "训练提速 4 倍",
            "stat_label": "显存读写次数", "stat_from": "100%", "stat_num_from": 100, "stat_num_to": 12, "stat_unit": "%", "stat_note": "· 锐减 88%",
            "cards": [
                {"title": "训练整体速度", "badge": "4x", "old_label": "标准", "old_val": "频繁读写", "new_label": "Flash", "new_val": "片上融合", "old_scale": 0.25, "new_scale": 1.0, "gauge_pct": 92},
                {"title": "中间显存占用", "badge": "省 90%", "old_label": "标准", "old_val": "O(n²)", "new_label": "Flash", "new_val": "O(n) 线性", "old_scale": 1.0, "new_scale": 0.14, "gauge_pct": 90},
                {"title": "数学结果一致", "badge": "100%", "old_label": "标准", "old_val": "原公式", "new_label": "Flash", "new_val": "严格等价", "old_scale": 1.0, "new_scale": 1.0, "gauge_pct": 100},
            ],
            "banner_title": "不改算法公式 · 靠懂硬件赢 4 倍", "banner_sub": "减少搬运比猛堆算力更管用", "banner_val": "4x",
            "old_thesis": "把中间大表一遍遍搬回慢显存", "new_thesis_1": "分块锁在高速 SRAM", "new_thesis_a": "严格等价提速 4 倍",
            "cover_l1a": "提速4倍", "cover_l1r": "秘诀", "cover_l2p": "不改公式", "cover_l2a": "绕开显存墙？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "FlashAttention", "cover_sub_s": "：显存占用暴降 90%",
            "cover_lnodes": ["大矩阵落地", "反复搬运", "算力饥饿", "显存爆满"],
            "cover_chips": [["速度", "4x"], ["显存", "-90%"], ["误差", "0"]],
        },
    },
    {
        "id": "rag_vs_long_context_gap",
        "slug": "rag_vs_long_context_gap",
        "title": "长上下文百万字了，为什么一线团队还在死磕混合检索 RAG？",
        "keyword": "混合RAG",
        "metric": "成本降 90%",
        "category": "Counter-Intuitive",
        "summary": "每次提问都把百万字塞进长上下文又贵又容易丢重点；向量加关键词混合检索配合重排，成本降 90% 且更准。",
        "scores": {"science_depth": 9.0, "visual_explainability": 9.2, "data_concreteness": 9.2, "timeliness": 9.2},
        "source": "Awesome 信息差",
        "script_seed": {
            "badge": "2026.12 · 反常识实测",
            "t1": "都有百万窗口", "t2p": "为什么还要", "t2a": "用混合 RAG？",
            "tags": ["混合 RAG", "成本降 90%", "大海捞针", "精准重排"],
            "winner_label": "混合 RAG",
            "old_title_p": "全量硬塞：", "old_title_a": "贵且中间信息易失忆",
            "old_input_tag": "COST", "old_input": "“每次问一句话，都要把整座图书馆再读一遍？”",
            "funnel_top": "百万 Token 全量喂入", "funnel_neck": "账单爆炸与中段遗忘",
            "lost_tags": ["Token 烧钱", "延迟翻倍"],
            "old_bl": "98% 背景文本与当前提问无关", "old_br": "生产环境根本扛不住",
            "new_title_p": "先筛后答：", "new_title_a": "关键词加向量双路召回",
            "streams": ["BM25 精准词匹配", "向量语义相似度"],
            "layers": ["双路混合粗召回", "Rerank 精细重排", "证据引用防幻觉"],
            "pods": ["问题改写", "精确词检", "语义向量", "多路合并", "重排打分", "去重截断", "溯源引用", "稳准快答"],
            "output_label": "成本直降 90%",
            "stat_label": "单次调用成本", "stat_from": "100%", "stat_num_from": 100, "stat_num_to": 10, "stat_unit": "%", "stat_note": "· 省下 90%",
            "cards": [
                {"title": "单问 Token 成本", "badge": "省 90%", "old_label": "硬塞", "old_val": "百万全读", "new_label": "RAG", "new_val": "精选 3 千字", "old_scale": 1.0, "new_scale": 0.12, "gauge_pct": 90},
                {"title": "答案可溯源度", "badge": "高可信", "old_label": "硬塞", "old_val": "难定位出处", "new_label": "RAG", "new_val": "段落级引用", "old_scale": 0.42, "new_scale": 0.96, "gauge_pct": 96},
                {"title": "端到端响应速", "badge": "快 5x", "old_label": "硬塞", "old_val": "首字极慢", "new_label": "RAG", "new_val": "毫秒级首响", "old_scale": 0.88, "new_scale": 0.20, "gauge_pct": 86},
            ],
            "banner_title": "长窗口不是万金油 · 混合检索才是降本利器", "banner_sub": "双路召回 + 重排 = 省钱又精准", "banner_val": "省 90%",
            "old_thesis": "有长窗口就把整库文档全塞进去", "new_thesis_1": "精确检索加语义重排", "new_thesis_a": "成本降 90% 还带出处",
            "cover_l1a": "省90%", "cover_l1r": "成本", "cover_l2p": "百万窗口下", "cover_l2a": "为何还用RAG？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "混合检索 RAG", "cover_sub_s": "：响应快 5 倍带出处",
            "cover_lnodes": ["全库硬塞", "账单爆炸", "中段遗忘", "首字极慢"],
            "cover_chips": [["成本", "-90%"], ["溯源", "96%"], ["响应", "5x"]],
        },
    },
    {
        "id": "small_vlm_edge_ocr",
        "slug": "small_vlm_edge_ocr",
        "title": "不到 2B 参数秒懂复杂表格：轻量视觉模型正在替代传统 OCR",
        "keyword": "轻量VLM",
        "metric": "准确率 96%",
        "category": "OSS Dividend",
        "summary": "传统 OCR 遇到合并单元格、公式和印章就乱码；开源 2B 级多模态小模型直接端到端输出 Markdown，单卡轻松跑。",
        "scores": {"science_depth": 8.9, "visual_explainability": 9.4, "data_concreteness": 9.1, "timeliness": 9.3},
        "source": "Awesome 信息差",
        "script_seed": {
            "badge": "2026.12 · 开源视觉红利",
            "t1": "不到 2B 小模型", "t2p": "为什么完胜", "t2a": "老牌 OCR？",
            "tags": ["轻量 VLM", "复杂表格", "公式直出", "单卡本地"],
            "winner_label": "轻量 VLM",
            "old_title_p": "流水线拼装：", "old_title_a": "一遇复杂排版就错行",
            "old_input_tag": "OCR", "old_input": "“跨页表格、手写批注加数学公式，识别完还要手改？”",
            "funnel_top": "切框识别后强行拼字", "funnel_neck": "版面语义彻底丢失",
            "lost_tags": ["表格错列", "公式乱码"],
            "old_bl": "检测与识别脱节 · 误差累加", "old_br": "复杂 PDF 返工率很高",
            "new_title_p": "端到端看懂：", "new_title_a": "直接吐出结构化文档",
            "streams": ["高清视觉分块编码", "版面语义联合解码"],
            "layers": ["动态分辨率切图", "图文统一对齐", "直出 Markdown"],
            "pods": ["高清切块", "版面理解", "表格还原", "公式转写", "印章过滤", "阅读排序", "结构输出", "知识入库"],
            "output_label": "准确率飙至 96%",
            "stat_label": "表格公式准确率", "stat_from": "68%", "stat_num_from": 68, "stat_num_to": 96, "stat_unit": "%", "stat_note": "· 大幅跃迁",
            "cards": [
                {"title": "复杂表格还原", "badge": "96%", "old_label": "旧OCR", "old_val": "易错行 68%", "new_label": "VLM", "new_val": "结构完整 96%", "old_scale": 0.68, "new_scale": 0.96, "gauge_pct": 96},
                {"title": "部署显存需求", "badge": "约 4GB", "old_label": "大模型", "old_val": "需多张卡", "new_label": "2B小模", "new_val": "笔记本可跑", "old_scale": 0.95, "new_scale": 0.22, "gauge_pct": 88},
                {"title": "流水线复杂度", "badge": "极简", "old_label": "旧OCR", "old_val": "5 段串联", "new_label": "VLM", "new_val": "1 步直出", "old_scale": 0.90, "new_scale": 0.20, "gauge_pct": 92},
            ],
            "banner_title": "开源视觉小模型重塑文档解析", "banner_sub": "2B 体量 · 4GB 显存 · 一键转结构化", "banner_val": "96%",
            "old_thesis": "切框识别后人工修表格", "new_thesis_1": "2B 轻量视觉小模型", "new_thesis_a": "一步直出精准排版",
            "cover_l1a": "轻量VLM", "cover_l1r": "逆袭", "cover_l2p": "2B小模型", "cover_l2a": "完胜老OCR？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "端侧文档解析", "cover_sub_s": "：表格准确率高达 96%",
            "cover_lnodes": ["切框易错", "表格乱列", "公式乱码", "人工返工"],
            "cover_chips": [["准度", "96%"], ["显存", "4GB"], ["开源", "免费"]],
        },
    },
]


def _try_fetch_awesome_live() -> list[dict]:
    """Best-effort live fetcher from GitHub Trending AI repos & HuggingFace Daily Papers."""
    out: list[dict] = []
    # 1. GitHub recently updated high-star AI/Agent/LLM repos
    try:
        gh_url = "https://api.github.com/search/repositories?q=AI+agent+OR+LLM+stars:>200&sort=updated&per_page=3"
        req = urllib.request.Request(gh_url, headers={"User-Agent": "Antigravity-Studio"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        for repo in data.get("items", [])[:2]:
            name = str(repo.get("name") or "").strip()
            full_name = str(repo.get("full_name") or name).strip()
            desc = str(repo.get("description") or "").strip()
            stars = int(repo.get("stargazers_count") or 0)
            if not name:
                continue
            h = hashlib.md5(full_name.encode("utf-8")).hexdigest()[:6]
            out.append(_strip_forbidden({
                "id": f"gh_{h}",
                "slug": f"gh_oss_{h}",
                "title": f"开源热榜：{name} 为什么突然火了？",
                "keyword": name[:8],
                "metric": f"{stars} Stars",
                "category": "GitHub AI",
                "summary": desc[:80] or f"GitHub 开源热榜项目 {full_name}",
                "scores": {"science_depth": 8.4, "visual_explainability": 8.6, "data_concreteness": 8.5, "timeliness": 9.6},
                "source": "GitHub 开源热榜",
            }))
    except Exception:
        pass

    # 2. HuggingFace Daily Papers
    try:
        hf_url = "https://huggingface.co/api/daily_papers?limit=2"
        req = urllib.request.Request(hf_url, headers={"User-Agent": "Antigravity-Studio"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            papers = json.loads(resp.read().decode("utf-8", errors="ignore"))
        for entry in (papers if isinstance(papers, list) else [])[:2]:
            p = entry.get("paper") or {}
            title = str(p.get("title") or entry.get("title") or "").strip()
            summary = str(p.get("summary") or "").strip()
            upvotes = int(p.get("upvotes") or entry.get("numComments") or 20)
            if not title:
                continue
            h = hashlib.md5(title.encode("utf-8")).hexdigest()[:6]
            short_t = title[:36]
            out.append(_strip_forbidden({
                "id": f"hf_{h}",
                "slug": f"hf_paper_{h}",
                "title": f"一手论文：{short_t}",
                "keyword": title.split()[0][:8],
                "metric": f"{upvotes}+ 赞",
                "category": "HF Papers",
                "summary": summary[:80] or title,
                "scores": {"science_depth": 9.1, "visual_explainability": 8.4, "data_concreteness": 8.2, "timeliness": 9.7},
                "source": "HF 一手论文",
            }))
    except Exception:
        pass
    return out


# 4 dedicated workflows tailored specifically for find-skills Agent-Skill videos
SKILL_WORKFLOWS: dict[str, dict] = {
    "skill_teardown": {
        "id": "skill_teardown",
        "name": "硬核拆解流",
        "desc": "Hook → 手写痛点 → Skill 规则与触发机制 → 效率对比 → 一句话总结",
        "presets": {"s03": "layered_shield", "s04": "bar_cards", "fx_preset": "laser_draw_frame"},
    },
    "skill_install_demo": {
        "id": "skill_install_demo",
        "name": "实操上手流",
        "desc": "3秒效果钩子 → 没装 Skill 翻车现场 → npx skills add 三步上手 → 省时实测 → 抄作业 CTA",
        "presets": {"s03": "step_cascade", "s04": "radial_gauges", "caption_style": "type_reveal", "fx_preset": "cyber_scramble_surge"},
    },
    "skill_vs_battle": {
        "id": "skill_vs_battle",
        "name": "横评对比流",
        "desc": "热门 Skill 同赛道对决 → 传统提示词局限 → 架构差异 → 矩阵横评 → 选型 Verdict",
        "presets": {"s03": "dual_stream_fusion", "s04": "versus_matrix", "s05": "split_verdict", "caption_style": "slam_shock"},
    },
    "skill_combo_stack": {
        "id": "skill_combo_stack",
        "name": "全家桶组合流",
        "desc": "一人顶一团队钩子 → 单兵作战瓶颈 → 多 Skill 串联闭环 → 产能跃迁 → 一键抄配置",
        "presets": {"s03": "router_pods", "s04": "split_metrics", "s05": "orbital_thesis", "fx_preset": "light_sweep_wipe"},
    },
}

# Curated high-value Agent Skill topics from skills.sh / GitHub
FIND_SKILLS_POOL: list[dict] = [
    {
        "id": "find_skills_meta_cli",
        "slug": "find_skills_meta_cli",
        "title": "find-skills：让 AI 自动全网找技能装插件的「元技能」",
        "keyword": "FindSkills",
        "metric": "提效 5 倍",
        "category": "Agent Skills",
        "install_cmd": "npx skills add vercel-labs/skills",
        "installs": 95000,
        "summary": "只需告诉 Agent 你想做什么，find-skills 自动去 skills.sh 排行榜搜索、评估安装量并一键安装对应技能包。",
        "scores": {"science_depth": 8.9, "visual_explainability": 9.3, "data_concreteness": 9.0, "timeliness": 9.6},
        "source": "skills.sh 精选",
        "script_seed": {
            "badge": "2026.12 · 元技能拆解",
            "t1": "别再手写长提示词", "t2p": "让 AI 自己", "t2a": "全网装技能？",
            "tags": ["find-skills", "skills.sh", "npx 一键装", "Agent 生态"],
            "winner_label": "FindSkills",
            "old_title_p": "每次开新项目，", "old_title_a": "都得重新调教规则",
            "old_input_tag": "PROM", "old_input": "“写几百行 Prompt 教 AI 干活，换个项目全废？”",
            "funnel_top": "人工到处翻教程抄规则", "funnel_neck": "提示词散乱难以复用",
            "lost_tags": ["重复踩坑", "能力上限低"],
            "old_bl": "好经验只留在聊天记录", "old_br": "Agent 越用越笨重",
            "new_title_p": "技能包管理：", "new_title_a": "像 npm 一样装能力",
            "streams": ["skills.sh 榜单检索", "npx skills 一键挂载"],
            "layers": ["识别任务缺口", "CLI 搜索高星技能", "核验来源并安装"],
            "pods": ["需求解析", "榜单匹配", "关键词搜", "安装量检", "规则校验", "本地挂载", "自动触发", "版本更新"],
            "output_label": "配置效率提速 5 倍",
            "stat_label": "新能力接入耗时", "stat_from": "60m", "stat_num_from": 60, "stat_num_to": 12, "stat_unit": "min", "stat_note": "· 提效 5x",
            "cards": [
                {"title": "技能发现速度", "badge": "5x", "old_label": "手找", "old_val": "翻半天文档", "new_label": "CLI", "new_val": "1 条命令搜", "old_scale": 0.22, "new_scale": 0.96, "gauge_pct": 92},
                {"title": "规则复用率", "badge": "95%", "old_label": "手写", "old_val": "散落各对话", "new_label": "Skill", "new_val": "标准化复用", "old_scale": 0.28, "new_scale": 0.95, "gauge_pct": 95},
                {"title": "安全可信筛选", "badge": "高可信", "old_label": "盲抄", "old_val": "质量难辨", "new_label": "榜单", "new_val": "千次+验证", "old_scale": 0.35, "new_scale": 0.90, "gauge_pct": 90},
            ],
            "banner_title": "给 AI 装上技能应用商店", "banner_sub": "npx skills find → add → check", "banner_val": "5x",
            "old_thesis": "靠人工反复粘贴长段系统提示词", "new_thesis_1": "find-skills 元技能", "new_thesis_a": "缺什么能力自动装什么",
            "cover_l1a": "FindSkills", "cover_l1r": "神器", "cover_l2p": "AI 自动", "cover_l2a": "全网装技能？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "vercel-labs/skills", "cover_sub_s": "：配置效率翻 5 倍",
            "cover_lnodes": ["长Prompt易乱", "跨项目难复用", "人工搜教程", "踩坑成本高"],
            "cover_chips": [["提效", "5x"], ["复用", "95%"], ["一键", "安装"]],
        },
    },
    {
        "id": "hyperframes_four_piece_suite",
        "slug": "hyperframes_four_piece_suite",
        "title": "HyperFrames 四件套：用 HTML 代码直接渲染电影级短视频",
        "keyword": "HyperFrames",
        "metric": "450+ 动效块",
        "category": "Video Skills",
        "install_cmd": "npx skills add heygen-com/hyperframes",
        "installs": 48000,
        "summary": "registry 组件库、style-sampling 风格模板、media-use 免费素材混音、reverse-any-video 逐帧复刻，四件套补齐代码出片全链路。",
        "scores": {"science_depth": 9.2, "visual_explainability": 9.7, "data_concreteness": 9.3, "timeliness": 9.7},
        "source": "skills.sh 精选",
        "script_seed": {
            "badge": "2026.12 · 视频四件套",
            "t1": "写网页就能出片", "t2p": "HyperFrames", "t2a": "四件套有多强？",
            "tags": ["Registry 450+", "风格采样", "Media Use", "逐帧复刻"],
            "winner_label": "四件套",
            "old_title_p": "手搓动效太累，", "old_title_a": "AI 写视频总像 PPT",
            "old_input_tag": "VID", "old_input": "“每次从零写 CSS 动画，缺音效缺转场还易穿帮？”",
            "funnel_top": "孤立手写零散关键帧", "funnel_neck": "缺乏组件与素材闭环",
            "lost_tags": ["模板感重", "返工率高"],
            "old_bl": "特效靠硬凑 · 素材靠手找", "old_br": "成片质感卡在入门线",
            "new_title_p": "官方四件套：", "new_title_a": "从复刻到混音全打通",
            "streams": ["450+ 现成动效块", "风格采样与逐帧复刻"],
            "layers": ["Registry 检索动效", "MediaUse 配音配乐", "Style/Reverse 定调"],
            "pods": ["Registry", "风格采样", "MediaUse", "逐帧复刻", "字幕对齐", "调色LUT", "校验门禁", "确定渲染"],
            "output_label": "450+ 组件开箱即用",
            "stat_label": "现成动效组件数", "stat_from": "0", "stat_num_from": 0, "stat_num_to": 450, "stat_unit": "+", "stat_note": "· 源码可改",
            "cards": [
                {"title": "官方动效组件库", "badge": "450+", "old_label": "手写", "old_val": "从零造轮子", "new_label": "套件", "new_val": "即搜即装", "old_scale": 0.12, "new_scale": 1.0, "gauge_pct": 96},
                {"title": "出片像素确定性", "badge": "100%", "old_label": "抽卡", "old_val": "每次随机变", "new_label": "代码", "new_val": "逐帧稳定", "old_scale": 0.36, "new_scale": 1.0, "gauge_pct": 100},
                {"title": "制作管线提速", "badge": "4x", "old_label": "剪辑", "old_val": "逐轨手拉", "new_label": "Agent", "new_val": "自动合成", "old_scale": 0.25, "new_scale": 0.92, "gauge_pct": 90},
            ],
            "banner_title": "AI 代码出片的完整四件套装备", "banner_sub": "组件库 · 风格采样 · 媒体管理 · 逆向复刻", "banner_val": "450+",
            "old_thesis": "靠人工拉时间轴或盲目抽卡", "new_thesis_1": "HyperFrames 四件套", "new_thesis_a": "代码级精准渲染大片",
            "cover_l1a": "450+组件", "cover_l1r": "开源", "cover_l2p": "HyperFrames", "cover_l2a": "四件套全解析",
            "cover_sub_p": "武装你的 ", "cover_sub_a": "代码视频工厂", "cover_sub_s": "：告别廉价 PPT 感",
            "cover_lnodes": ["从零手搓动画", "缺音效转场", "风格单一", "返工耗时"],
            "cover_chips": [["动效", "450+"], ["确定", "100%"], ["提速", "4x"]],
        },
    },
    {
        "id": "taste_skill_anti_slop",
        "slug": "taste_skill_anti_slop",
        "title": "Taste-Skill：一行配置干掉 AI 前端塑料感，直接拉满高级审美",
        "keyword": "TasteSkill",
        "metric": "质感跃升",
        "category": "Design Skills",
        "install_cmd": "npx skills add Leonxlnx/taste-skill",
        "installs": 134000,
        "summary": "通过克制配色、字体层级、留白节奏和真实浏览器对照规则，彻底告别廉价紫蓝渐变与模板感 UI。",
        "scores": {"science_depth": 8.6, "visual_explainability": 9.6, "data_concreteness": 8.6, "timeliness": 9.4},
        "source": "skills.sh 精选",
        "script_seed": {
            "badge": "2026.12 · 审美规范 Skill",
            "t1": "AI 页面一眼假？", "t2p": "一行配置", "t2a": "干掉塑料感",
            "tags": ["Taste-Skill", "反模板化", "高级排版", "浏览器验收"],
            "winner_label": "TasteSkill",
            "old_title_p": "默认审美灾难：", "old_title_a": "紫蓝渐变加满屏卡片",
            "old_input_tag": "SLOP", "old_input": "“为什么 AI 做的网页和封面，一眼就能认出来？”",
            "funnel_top": "盲目套用默认高饱和模板", "funnel_neck": "缺少字重与留白约束",
            "lost_tags": ["视觉廉价", "同质化严重"],
            "old_bl": "霓虹光晕泛滥 · 层次混乱", "old_br": "用户三秒划走不愿停留",
            "new_title_p": "美术指导约束：", "new_title_a": "克制留白加真实比例",
            "streams": ["反塑料配色与字阶", "响应视口对比检查"],
            "layers": ["禁用廉价渐变堆砌", "确立主次排版层级", "截图验收微调对比"],
            "pods": ["排版比例", "克制色板", "留白呼吸", "描边细节", "层级锚点", "图标收敛", "动效阻尼", "视觉验收"],
            "output_label": "高级编辑感质感",
            "stat_label": "审美一致评分", "stat_from": "48%", "stat_num_from": 48, "stat_num_to": 93, "stat_unit": "%", "stat_note": "· 质感跃升",
            "cards": [
                {"title": "视觉高级感", "badge": "93%", "old_label": "默认", "old_val": "塑料感强", "new_label": "约束", "new_val": "杂志级质感", "old_scale": 0.48, "new_scale": 0.93, "gauge_pct": 93},
                {"title": "信息可读性", "badge": "高清晰", "old_label": "默认", "old_val": "文字拥挤", "new_label": "约束", "new_val": "主次分明", "old_scale": 0.45, "new_scale": 0.92, "gauge_pct": 92},
                {"title": "返工修改轮数", "badge": "减 70%", "old_label": "默认", "old_val": "反复微调", "new_label": "约束", "new_val": "首版即稳", "old_scale": 0.90, "new_scale": 0.28, "gauge_pct": 85},
            ],
            "banner_title": "审美其实是可以写进规则的", "banner_sub": "给 AI 一位严苛的美术总监", "banner_val": "质感↑",
            "old_thesis": "靠碰运气抽好看的网页界面", "new_thesis_1": "装上 Taste-Skill 规范", "new_thesis_a": "首版就出高级编辑感",
            "cover_l1a": "TasteSkill", "cover_l1r": "实测", "cover_l2p": "一行干掉", "cover_l2a": "AI塑料感？",
            "cover_sub_p": "告别 ", "cover_sub_a": "廉价紫蓝模板", "cover_sub_s": "：高级质感直接拉满",
            "cover_lnodes": ["高饱和渐变", "卡片乱堆", "缺乏留白", "一眼模板"],
            "cover_chips": [["审美", "93%"], ["返工", "-70%"], ["一键", "安装"]],
        },
    },
    {
        "id": "easel_social_media_ops",
        "slug": "easel_social_media_ops",
        "title": "Easel 113 技能库：从热点发现到视频号合规发布的全自动运营 Agent",
        "keyword": "Easel运营",
        "metric": "113 个技能",
        "category": "Ops Skills",
        "install_cmd": "git clone https://github.com/ZJU-REAL/Easel",
        "installs": 36000,
        "summary": "浙大开源的社媒内容工作台，覆盖热点雷达、6大黄金钩子、合规门禁、搜一搜 SEO 和多平台发布检查。",
        "scores": {"science_depth": 8.8, "visual_explainability": 9.1, "data_concreteness": 9.4, "timeliness": 9.5},
        "source": "GitHub 开源精选",
        "script_seed": {
            "badge": "2026.12 · 运营 Skill 矩阵",
            "t1": "一个人做视频号", "t2p": "怎么拥有", "t2a": "113 个运营技能？",
            "tags": ["Easel", "视频号合规", "6大黄金钩子", "搜一搜SEO"],
            "winner_label": "Easel运营",
            "old_title_p": "发完就沉底：", "old_title_a": "踩中违禁词还不自知",
            "old_input_tag": "OPS", "old_input": "“视频辛苦剪完，标题超字折叠、还没被搜到？”",
            "funnel_top": "凭感觉写标题硬发", "funnel_neck": "缺少合规与搜索校验",
            "lost_tags": ["流量限流", "搜不到内容"],
            "old_bl": "标题冗长 · 关键词靠后", "old_br": "缺数据复盘很难起量",
            "new_title_p": "全链路运营：", "new_title_a": "钩子合规 SEO 三重把关",
            "streams": ["6 大钩子 + ≤22字短标题", "违禁词与 SEO 体检"],
            "layers": ["选题评分定方向", "黄金钩子抓前3秒", "合规SEO门禁放行"],
            "pods": ["热点雷达", "账号画像", "钩子生成", "短标题限", "违禁词扫", "搜一搜SEO", "封面OCR", "发布复盘"],
            "output_label": "113 技能全流程闭环",
            "stat_label": "内置运营技能数", "stat_from": "0", "stat_num_from": 0, "stat_num_to": 113, "stat_unit": "个", "stat_note": "· 全链路覆盖",
            "cards": [
                {"title": "覆盖运营技能", "badge": "113个", "old_label": "手动", "old_val": "全靠经验试", "new_label": "Easel", "new_val": "模块化调用", "old_scale": 0.15, "new_scale": 1.0, "gauge_pct": 95},
                {"title": "视频号标题合格", "badge": "100%", "old_label": "随写", "old_val": "易超字折叠", "new_label": "门禁", "new_val": "严控≤22字", "old_scale": 0.42, "new_scale": 1.0, "gauge_pct": 100},
                {"title": "发布前自检速度", "badge": "秒级", "old_label": "人工", "old_val": "逐项查漏", "new_label": "自动", "new_val": "一键出报告", "old_scale": 0.30, "new_scale": 0.94, "gauge_pct": 94},
            ],
            "banner_title": "把专业运营团队装进本地工作台", "banner_sub": "发现 · 策划 · 创作 · 合规 · SEO", "banner_val": "113个",
            "old_thesis": "凭感觉起标题、盲目发布", "new_thesis_1": "Easel 运营技能库", "new_thesis_a": "发前秒过三重体检",
            "cover_l1a": "113技能", "cover_l1r": "开源", "cover_l2p": "视频号运营", "cover_l2a": "一键全自动？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "ZJU-REAL/Easel", "cover_sub_s": "：合规+SEO+钩子闭环",
            "cover_lnodes": ["标题过长折叠", "绝对化词限流", "搜一搜没权重", "缺乏复盘"],
            "cover_chips": [["技能", "113个"], ["标题", "≤22字"], ["开源", "免费"]],
        },
    },
    {
        "id": "vimax_director_agent",
        "slug": "vimax_director_agent",
        "title": "ViMax 多智能体导演：剧本分镜与镜头一致性的开源工作流",
        "keyword": "ViMax导演",
        "metric": "全自动分镜",
        "category": "Director Skills",
        "install_cmd": "git clone https://github.com/HKUDS/ViMax",
        "installs": 32000,
        "summary": "港大开源的智能体视频框架，让编剧、分镜师、摄影与制片协同工作，解决长视频跳戏与节奏拖沓。",
        "scores": {"science_depth": 9.1, "visual_explainability": 9.4, "data_concreteness": 8.7, "timeliness": 9.4},
        "source": "GitHub 开源精选",
        "script_seed": {
            "badge": "2026.12 · 导演工作流",
            "t1": "AI 视频总跳戏？", "t2p": "看 ViMax", "t2a": "怎么当全能导演",
            "tags": ["ViMax", "五幕分镜", "镜头一致", "多 Agent 协同"],
            "winner_label": "ViMax导演",
            "old_title_p": "单提示词生成：", "old_title_a": "换个镜头就变脸跳戏",
            "old_input_tag": "DIR", "old_input": "“一句 prompt 扔进去，出来的镜头根本接不上？”",
            "funnel_top": "无分镜直接生成片段", "funnel_neck": "缺乏全局状态与节奏",
            "lost_tags": ["前后割裂", "节奏拖沓"],
            "old_bl": "改一个镜头得整段重跑", "old_br": "完播率被前 5 秒劝退",
            "new_title_p": "剧组式分工：", "new_title_a": "先分镜定节拍再渲染",
            "streams": ["编剧+分镜状态跟踪", "独立镜头并行渲染"],
            "layers": ["五幕节拍拆解", "参考一致性锚定", "单镜头局部返修"],
            "pods": ["创意简报", "剧本打磨", "分镜拆解", "机位规划", "视觉锚点", "节拍校验", "并行出片", "成片合成"],
            "output_label": "分镜连贯且可局部改",
            "stat_label": "分镜结构完整率", "stat_from": "45%", "stat_num_from": 45, "stat_num_to": 96, "stat_unit": "%", "stat_note": "· 剧组级可控",
            "cards": [
                {"title": "跨镜头一致性", "badge": "96%", "old_label": "盲抽", "old_val": "易变脸穿帮", "new_label": "ViMax", "new_val": "状态全跟踪", "old_scale": 0.45, "new_scale": 0.96, "gauge_pct": 96},
                {"title": "单镜头返修成本", "badge": "省 80%", "old_label": "整段", "old_val": "牵一发动全身", "new_label": "解耦", "new_val": "只重绘单镜", "old_scale": 0.92, "new_scale": 0.22, "gauge_pct": 88},
                {"title": "黄金开头控字", "badge": "≤48字", "old_label": "拖沓", "old_val": "半天进不了题", "new_label": "紧凑", "new_val": "3秒锁注意", "old_scale": 0.85, "new_scale": 0.35, "gauge_pct": 90},
            ],
            "banner_title": "像真剧组一样先规划再开拍", "banner_sub": "编剧 · 导演 · 摄影 · 制片分工闭环", "banner_val": "96%",
            "old_thesis": "靠一句大长提示词硬抽成片", "new_thesis_1": "ViMax 多智能体导演", "new_thesis_a": "分镜可控节奏拉满",
            "cover_l1a": "ViMax", "cover_l1r": "导演", "cover_l2p": "多Agent", "cover_l2a": "自动拍大片？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "HKUDS/ViMax", "cover_sub_s": "：告别跳戏与拖沓节奏",
            "cover_lnodes": ["无分镜盲抽", "镜头易变脸", "节奏太拖沓", "返工要重来"],
            "cover_chips": [["一致", "96%"], ["返修", "-80%"], ["开源", "免费"]],
        },
    },
    {
        "id": "vercel_agent_skills_pack",
        "slug": "vercel_agent_skills_pack",
        "title": "Vercel 官方 Agent Skills：10 万+ 安装量的前端性能与架构规范",
        "keyword": "AgentSkills",
        "metric": "10万+ 安装",
        "category": "Frontend Skills",
        "install_cmd": "npx skills add vercel-labs/agent-skills",
        "installs": 120000,
        "summary": "把顶级工程团队的最佳实践沉淀成可安装的 SKILL.md，让 AI 写代码时天然遵循高性能与低耦合约束。",
        "scores": {"science_depth": 8.7, "visual_explainability": 8.9, "data_concreteness": 9.3, "timeliness": 9.2},
        "source": "skills.sh 榜首",
        "script_seed": {
            "badge": "2026.12 · 榜首技能包",
            "t1": "10 万+ 次安装", "t2p": "官方 Skill", "t2a": "到底厉害在哪？",
            "tags": ["Vercel 官方", "10万+ 安装", "性能规范", "零心智负担"],
            "winner_label": "AgentSkills",
            "old_title_p": "AI 写代码隐患：", "old_title_a": "能跑但性能漏洞一堆",
            "old_input_tag": "CODE", "old_input": "“功能跑通了，一上线首屏卡成幻灯片？”",
            "funnel_top": "默认生成冗余渲染代码", "funnel_neck": "缺乏工程规范约束",
            "lost_tags": ["瀑布请求", "内存泄漏"],
            "old_bl": "边界细节漏掉 · 重构费劲", "old_br": "上线才暴露性能瓶颈",
            "new_title_p": "经验即插件：", "new_title_a": "按需触发官方清单",
            "streams": ["渐进式上下文加载", "命中场景自动审查"],
            "layers": ["任务自动匹配规范", "写入前排查反模式", "精简 Token 高效输出"],
            "pods": ["按需加载", "性能红线", "并发优化", "渲染减负", "规范检查", "代码审查", "边界兜底", "稳健上线"],
            "output_label": "一线工程标准即装即用",
            "stat_label": "社区累计安装量", "stat_from": "0", "stat_num_from": 0, "stat_num_to": 100, "stat_unit": "K+", "stat_note": "· 实战验证",
            "cards": [
                {"title": "社区验证安装", "badge": "10万+", "old_label": "野路子", "old_val": "各自瞎写", "new_label": "官方", "new_val": "高星背书", "old_scale": 0.15, "new_scale": 1.0, "gauge_pct": 98},
                {"title": "Token 消耗控制", "badge": "更省", "old_label": "全塞", "old_val": "上下文爆炸", "new_label": "渐进", "new_val": "按需加载", "old_scale": 0.88, "new_scale": 0.30, "gauge_pct": 88},
                {"title": "代码一次通过", "badge": "大幅升", "old_label": "盲写", "old_val": "反复修Bug", "new_label": "规范", "new_val": "提前避坑", "old_scale": 0.44, "new_scale": 0.92, "gauge_pct": 92},
            ],
            "banner_title": "把工程最佳实践打包成可插拔技能", "banner_sub": "一行命令 · 给 AI 装上资深架构师视角", "banner_val": "10万+",
            "old_thesis": "把规范全塞进超长系统提示词", "new_thesis_1": "官方 SKILL.md 插件", "new_thesis_a": "按需触发省 Token 又稳",
            "cover_l1a": "10万+安装", "cover_l1r": "榜首", "cover_l2p": "官方Skill", "cover_l2a": "强在哪里？",
            "cover_sub_p": "拆解 ", "cover_sub_a": "vercel-labs/agent-skills", "cover_sub_s": "：工程规范即装即用",
            "cover_lnodes": ["能跑但卡顿", "重复修Bug", "Prompt过长", "经验难沉淀"],
            "cover_chips": [["安装", "10万+"], ["省Token", "渐进"], ["官方", "开源"]],
        },
    },
    {
        "id": "mattpocock_skills",
        "slug": "mattpocock_skills",
        "title": "mattpocock/skills：35 万星工程师实战 Agent 技能库",
        "keyword": "工程Skill",
        "metric": "35.9万 Stars",
        "category": "Engineering Skills",
        "install_cmd": "npx skills add mattpocock/skills",
        "installs": 359000,
        "summary": "来自资深 TypeScript 工程师日常 .agents 目录的实战技能合集，覆盖需求拆解、架构重构与代码审查。",
        "scores": {"science_depth": 9.0, "visual_explainability": 8.9, "data_concreteness": 9.4, "timeliness": 9.6},
        "source": "GitHub 总榜",
    },
    {
        "id": "obra_superpowers",
        "slug": "obra_superpowers",
        "title": "Superpowers：34 万星 Agentic 全流程开发技能框架",
        "keyword": "Superpowers",
        "metric": "34.4万 Stars",
        "category": "Agent Framework",
        "install_cmd": "npx skills add obra/superpowers",
        "installs": 344000,
        "summary": "把计划、TDD、子智能体并行执行与代码验收沉淀为强约束工作流，让 AI 写大项目不再跑偏。",
        "scores": {"science_depth": 9.1, "visual_explainability": 9.2, "data_concreteness": 9.3, "timeliness": 9.6},
        "source": "GitHub 总榜",
    },
    {
        "id": "affaan_ecc_harness",
        "slug": "affaan_ecc_harness",
        "title": "ECC Agent Harness：33 万星性能调优与记忆直觉技能系统",
        "keyword": "ECC引擎",
        "metric": "33万 Stars",
        "category": "Performance Skills",
        "install_cmd": "npx skills add affaan-m/ECC",
        "installs": 330000,
        "summary": "集成技能包、跨会话本能记忆与上下文压缩优化，系统性降低 Agent 幻觉和 Token 浪费。",
        "scores": {"science_depth": 9.2, "visual_explainability": 9.0, "data_concreteness": 9.1, "timeliness": 9.5},
        "source": "GitHub 总榜",
    },
    {
        "id": "anthropics_official_skills",
        "slug": "anthropics_official_skills",
        "title": "Anthropic 官方 Skills：21 万星前端设计与工作流规范库",
        "keyword": "官方Skills",
        "metric": "21.3万 Stars",
        "category": "Official Skills",
        "install_cmd": "npx skills add anthropics/skills",
        "installs": 213000,
        "summary": "Anthropic 官方维护的开放 Agent Skills 示例与规范仓库，涵盖文档处理、前端设计与自动化工作流。",
        "scores": {"science_depth": 9.0, "visual_explainability": 9.1, "data_concreteness": 9.2, "timeliness": 9.5},
        "source": "skills.sh 榜首",
    },
    {
        "id": "awesome_llm_apps_skills",
        "slug": "awesome_llm_apps_skills",
        "title": "Awesome LLM Apps：15 万星 100+ AI Agent 与技能实战合集",
        "keyword": "LLMApps",
        "metric": "14.9万 Stars",
        "category": "Skill Hub",
        "install_cmd": "git clone https://github.com/Shubhamsaboo/awesome-llm-apps",
        "installs": 149000,
        "summary": "一站式开源 100+ 可运行 AI Agent、RAG 应用与多智能体技能模板，新手直接抄作业落地。",
        "scores": {"science_depth": 8.7, "visual_explainability": 9.1, "data_concreteness": 9.4, "timeliness": 9.4},
        "source": "GitHub 总榜",
    },
    {
        "id": "remotion_motion_skills",
        "slug": "remotion_motion_skills",
        "title": "Remotion 官方 Skills：React 代码生成商业级动态视频技能",
        "keyword": "Remotion",
        "metric": "6.2万 热度",
        "category": "Video Skills",
        "install_cmd": "npx skills add remotion-dev/skills",
        "installs": 62000,
        "summary": "让编程 Agent 精通 React 关键帧、弹簧物理与音画同步，用代码稳定输出商业级动效短视频。",
        "scores": {"science_depth": 8.9, "visual_explainability": 9.6, "data_concreteness": 9.0, "timeliness": 9.3},
        "source": "skills.sh 精选",
    },
    {
        "id": "chrome_devtools_mcp_skill",
        "slug": "chrome_devtools_mcp_skill",
        "title": "Chrome DevTools MCP 技能套件：LCP 优化、内存泄漏与无障碍排查",
        "keyword": "DevTools",
        "metric": "5.4万 热度",
        "category": "Debug Skills",
        "install_cmd": "npx skills add ChromeDevTools/chrome-devtools-mcp",
        "installs": 54000,
        "summary": "直连浏览器 DevTools 性能与内存面板，自动诊断首屏加载慢、Cookie 鉴权与内存泄漏。",
        "scores": {"science_depth": 9.1, "visual_explainability": 9.0, "data_concreteness": 9.2, "timeliness": 9.2},
        "source": "skills.sh 精选",
    },
    {
        "id": "baoyu_visual_skills",
        "slug": "baoyu_visual_skills",
        "title": "Baoyu 视觉技能套件：爆款封面与 21 种高密度信息图一键出图",
        "keyword": "Baoyu视觉",
        "metric": "4.1万 热度",
        "category": "Visual Skills",
        "install_cmd": "npx skills add JimLiu/baoyu-skills",
        "installs": 41000,
        "summary": "内置多维封面美学公式与 21 套专业信息图布局，专为中文公众号、小红书与科普视频号优化。",
        "scores": {"science_depth": 8.6, "visual_explainability": 9.5, "data_concreteness": 9.0, "timeliness": 9.4},
        "source": "中文社区精选",
    },
]


def _try_fetch_findskills_live(query: str = "", page: int = 0) -> list[dict]:
    """Best-effort rotating live GitHub search for SKILL.md / agent-skills repositories."""
    q_clean = re.sub(r"[^\w\s-]", " ", str(query or "")).strip()
    rotating_queries = [
        "agent skills OR claude skills stars:>500",
        "SKILL.md OR cursor skills OR codex skills stars:>100",
        "ai video skill OR mcp server agent stars:>200",
        "awesome agent skills OR llm workflow stars:>200",
    ]
    search_term = f"{q_clean} agent skill" if q_clean else rotating_queries[page % len(rotating_queries)]
    known_cmds = " ".join(str(x.get("install_cmd") or "").lower() for x in FIND_SKILLS_POOL)
    try:
        import urllib.parse
        url = f"https://api.github.com/search/repositories?q={urllib.parse.quote(search_term)}&sort=stars&per_page=8"
        req = urllib.request.Request(url, headers={"User-Agent": "Antigravity-Studio"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        out: list[dict] = []
        for repo in data.get("items", []):
            name = str(repo.get("name") or "").strip()
            full_name = str(repo.get("full_name") or name).strip()
            desc = str(repo.get("description") or "").strip()
            stars = int(repo.get("stargazers_count") or 0)
            if not name or full_name.lower() in known_cmds:
                continue
            h = hashlib.md5(full_name.encode("utf-8")).hexdigest()[:6]
            out.append(_strip_forbidden({
                "id": f"sk_{h}",
                "slug": f"skill_{h}",
                "title": f"Skill 热榜：{full_name}（{stars:,} Stars）",
                "keyword": name[:8],
                "metric": f"{stars:,} Stars",
                "category": "GitHub Skills",
                "install_cmd": f"npx skills add {full_name}",
                "installs": max(stars, 1000),
                "summary": desc[:90] or f"GitHub 开源 Agent Skill 仓库 {full_name}",
                "scores": {"science_depth": 8.6, "visual_explainability": 8.7, "data_concreteness": 8.8, "timeliness": 9.6},
                "source": "GitHub Skills",
            }))
            if len(out) >= 4:
                break
        return out
    except Exception:
        return []


def _format_popularity(pop: int) -> str:
    val = max(0, int(pop or 0))
    if val >= 10000:
        w = val / 10000
        return f"{int(w)}万+ 热度" if abs(w - int(w)) < 0.05 else f"{w:.1f}万+ 热度"
    return f"{val}+ 热度"


def _leaderboard_score(item: dict) -> float:
    pop = max(10, int(item.get("installs") or item.get("stars") or 1000))
    pop_score = min(10.0, 4.2 + math.log10(pop) * 1.12)
    base_score = _score(item.get("scores", {}))
    timeliness = float(item.get("scores", {}).get("timeliness", 9.0))
    return round(min(10.0, pop_score * 0.55 + base_score * 0.35 + timeliness * 0.10), 2)


def select_skill_workflow(topic: dict) -> tuple[str, str]:
    """Adaptively select the best Find-Skills workflow with light anti-homogeneity penalty."""
    rules: dict[str, list[str]] = {
        "skill_install_demo": ["npx", "安装", "上手", "cli", "一键", "find-skills", "meta", "配置"],
        "skill_combo_stack": ["四件套", "全家桶", "113", "矩阵", "串联", "全链路", "闭环", "组合", "多智能体", "套件"],
        "skill_vs_battle": ["vs", "对比", "横评", "完胜", "替代", "干掉", "告别", "审美", "塑料感"],
        "skill_teardown": ["原理", "拆解", "规范", "架构", "官方", "性能", "底层", "规则", "导演"],
    }
    blob = " ".join(
        str(topic.get(k) or "") for k in ("title", "keyword", "summary", "category", "install_cmd")
    ).lower()

    last_wf = None
    hist_path = FACTORY_ROOT / "state" / "usage_history.json"
    if hist_path.exists():
        try:
            hist = json.loads(hist_path.read_text(encoding="utf-8"))
            if isinstance(hist, list):
                for entry in reversed(hist):
                    if entry.get("skill_workflow"):
                        last_wf = entry["skill_workflow"]
                        break
        except Exception:
            pass

    best_wf = "skill_teardown"
    best_score = -1e9
    best_hits: list[str] = []
    for wf_id, kws in rules.items():
        hits = [kw for kw in kws if kw in blob]
        score = len(hits) * 1.1
        if wf_id == last_wf:
            score -= 1.2
        if score > best_score:
            best_score = score
            best_wf = wf_id
            best_hits = hits

    reason = f"命中关键词: {', '.join(best_hits[:3])}" if best_hits else "综合自适应匹配"
    if best_wf == last_wf:
        reason += " (含防重惩罚)"
    return best_wf, reason


def fetch_findskills_candidates(
    existing_slugs: set[str] | None = None,
    query: str = "",
    include_live: bool = False,
    page: int = 0,
    limit: int = 8,
) -> list[dict]:
    existing_slugs = existing_slugs or set()
    q_low = str(query or "").strip().lower()
    info_angles = _load_info_gap_angles()

    def _enrich(item: dict) -> dict:
        c = dict(item)
        c["rendered"] = c["slug"] in existing_slugs
        lb = _leaderboard_score(c)
        c["leaderboard_score"] = lb
        c["weighted_score"] = lb
        c["popularity_label"] = _format_popularity(int(c.get("installs") or 1000))
        rec_wf, rec_reason = select_skill_workflow(c)
        c["recommended_workflow"] = rec_wf
        c["recommended_workflow_name"] = SKILL_WORKFLOWS[rec_wf]["name"]
        c["recommended_workflow_reason"] = rec_reason
        orig_w = c["weighted_score"]
        _apply_info_gap_score(c, info_angles)
        c["weighted_score"] = orig_w
        blob = f"{c['title']} {c['keyword']} {c['summary']} {c.get('install_cmd', '')} {c['category']}".lower()
        c["_q_match"] = 1 if (q_low and q_low in blob) else 0
        return c

    curated_ranked = [_enrich(it) for it in FIND_SKILLS_POOL]
    curated_ranked.sort(key=lambda x: (-x.get("_q_match", 0), -float(x.get("leaderboard_score", 0.0))))

    live_items: list[dict] = []
    if include_live or q_low:
        for it in _try_fetch_findskills_live(q_low, page=page):
            ec = _enrich(it)
            if q_low:
                ec["_q_match"] = 1
            live_items.append(ec)

    merged: list[dict] = []
    seen: set[str] = set()
    if not q_low and page > 0 and curated_ranked:
        offset = (page * 4) % len(curated_ranked)
        rotated = curated_ranked[offset:] + curated_ranked[:offset]
        # Reserve room for live items when available so refresh always feels fresh
        curated_take = max(4, limit - len(live_items))
        for item in rotated[:curated_take] + live_items:
            if item["id"] not in seen:
                seen.add(item["id"])
                merged.append(item)
        merged.sort(key=lambda x: -float(x.get("leaderboard_score", 0.0)))
    else:
        for item in curated_ranked + live_items:
            if item["id"] not in seen:
                seen.add(item["id"])
                merged.append(item)
        merged.sort(key=lambda x: (-x.get("_q_match", 0), -float(x.get("leaderboard_score", 0.0))))

    top = merged[:limit]
    for idx, c in enumerate(top, 1):
        c["rank"] = idx
        c.pop("_q_match", None)
    return top


def fetch_awesome_infogap_candidates(existing_slugs: set[str] | None = None, include_live: bool = True) -> list[dict]:
    existing_slugs = existing_slugs or set()
    candidates: list[dict] = []

    for item in AWESOME_INFO_GAP_POOL:
        c = dict(item)
        c["weighted_score"] = _score(c["scores"])
        c["rendered"] = c["slug"] in existing_slugs
        candidates.append(c)

    if include_live:
        for item in _try_fetch_awesome_live():
            item["weighted_score"] = _score(item["scores"])
            item["rendered"] = item["slug"] in existing_slugs
            candidates.append(item)

    info_angles = _load_info_gap_angles()
    for c in candidates:
        _apply_info_gap_score(c, info_angles)

    candidates.sort(key=lambda x: (0 if not x["rendered"] else 1, -float(x["weighted_score"])))
    return candidates[:6]


def fetch_horizon_candidates(existing_slugs: set[str] | None = None, include_live: bool = True) -> list[dict]:
    existing_slugs = existing_slugs or set()
    candidates: list[dict] = []

    for item in CURATED_POOL:
        c = dict(item)
        c["weighted_score"] = _score(c["scores"])
        c["rendered"] = c["slug"] in existing_slugs
        candidates.append(c)

    if LEGACY_HORIZON_FILE.exists():
        try:
            legacy = json.loads(LEGACY_HORIZON_FILE.read_text(encoding="utf-8"))
            for t in legacy.get("ranked_topics", []):
                tid = str(t.get("id", ""))
                slug_guess = tid.replace("-", "_")[:28]
                # Skip topics already rendered in factory
                if any(s in slug_guess for s in ("moe", "gpt63", "claude", "agent", "muse")):
                    continue
                candidates.append({
                    "id": tid,
                    "slug": slug_guess,
                    "title": t.get("title", tid),
                    "keyword": (t.get("title", "AI")[:6]),
                    "metric": "热门趋势",
                    "category": t.get("category", "AI"),
                    "summary": t.get("summary", ""),
                    "scores": t.get("scores", {}),
                    "weighted_score": round(float(t.get("weighted_score", 8.5)), 2),
                    "source": "Radar Archive",
                    "rendered": slug_guess in existing_slugs,
                })
        except Exception:
            pass

    if include_live:
        for item in _try_fetch_hn_hot():
            item["weighted_score"] = _score(item["scores"])
            item["rendered"] = item["slug"] in existing_slugs
            candidates.append(item)

    # Apply Awesome 信息差 scoring boost
    info_angles = _load_info_gap_angles()
    for c in candidates:
        _apply_info_gap_score(c, info_angles)

    # Sort: unrendered first, then highest weighted score
    candidates.sort(key=lambda x: (0 if not x["rendered"] else 1, -float(x["weighted_score"])))
    return candidates[:6]


def _make_generic_seed(title: str, keyword: str, metric: str, summary: str) -> dict:
    kw = (keyword or title[:6] or "AI新突破").strip()
    met = (metric or "效率提升 3 倍").strip()
    return {
        "badge": "2026.12 · 硬核 AI 科普",
        "t1": kw, "t2p": "到底是怎么", "t2a": "做到的？",
        "tags": [kw, met, "核心机制", "前沿实测"],
        "winner_label": kw,
        "old_title_p": "旧方案痛点：", "old_title_a": "效率低、成本高",
        "old_input_tag": "OLD", "old_input": f"“面对 {kw}，传统方法为什么总是卡住？”",
        "funnel_top": "传统全量串行处理", "funnel_neck": "算力与带宽瓶颈",
        "lost_tags": ["耗时拉长", "成本飙升"],
        "old_bl": "冗余步骤多 · 资源浪费", "old_br": "很难大规模落地",
        "new_title_p": "新架构破局：", "new_title_a": f"实现 {met}",
        "streams": ["关键信号提取", "并行加速引擎"],
        "layers": ["输入结构拆解", "核心模块压缩", "高速并发输出"],
        "pods": ["信号采样", "特征筛选", "核心路由", "轻量计算", "缓存复用", "结果校验", "边界防护", "稳定输出"],
        "output_label": f"实测达成 {met}",
        "stat_label": "综合效率跃迁", "stat_from": "1.0x", "stat_num_from": 10, "stat_num_to": 32, "stat_unit": "x", "stat_note": f"· {met}",
        "cards": [
            {"title": "关键指标突破", "badge": met, "old_label": "旧版", "old_val": "基准水平", "new_label": "新版", "new_val": met, "old_scale": 0.35, "new_scale": 0.95, "gauge_pct": 90},
            {"title": "核心精度保持", "badge": "96%", "old_label": "旧版", "old_val": "基准 100%", "new_label": "新版", "new_val": "几乎无损", "old_scale": 1.0, "new_scale": 0.96, "gauge_pct": 96},
            {"title": "综合部署成本", "badge": "显著下降", "old_label": "旧版", "old_val": "资源吃紧", "new_label": "新版", "new_val": "轻松扩容", "old_scale": 0.92, "new_scale": 0.30, "gauge_pct": 82},
        ],
        "banner_title": f"{kw} 正在改写效率天花板", "banner_sub": (summary[:24] if summary else "拆解底层逻辑 · 看清真实拐点"), "banner_val": met[:8],
        "old_thesis": "只能靠死堆算力硬扛", "new_thesis_1": f"抓准 {kw} 关键机制", "new_thesis_a": "用更少资源跑出强效果",
        "cover_l1a": kw[:6], "cover_l1r": "破局", "cover_l2p": "怎么做到", "cover_l2a": f"{met[:6]}？",
        "cover_sub_p": "一分钟拆解 ", "cover_sub_a": kw, "cover_sub_s": f"：{met}",
        "cover_lnodes": ["全量硬算", "瓶颈卡死", "成本飙高", "效率低下"],
        "cover_chips": [["核心", kw[:4]], ["亮点", met[:5]], ["硬核", "科普"]],
    }


def build_episode_json(topic: dict, voice: str = "zh-CN-YunxiNeural", workflow: str | None = None) -> dict:
    raw_title = str(topic.get("title") or "AI 新突破底层原理解析").strip()
    keyword = str(topic.get("keyword") or raw_title[:6]).strip()
    metric = str(topic.get("metric") or "提速 3 倍").strip()
    summary = str(topic.get("summary") or "").strip()
    install_cmd = str(topic.get("install_cmd") or "").strip()

    raw_slug = str(topic.get("slug") or "").strip()
    if raw_slug and re.match(r"^[a-zA-Z0-9_-]+$", raw_slug):
        slug = raw_slug
    else:
        digest = hashlib.md5(f"{raw_title}_{int(time.time())}".encode("utf-8")).hexdigest()[:6]
        slug = f"ai_topic_{digest}"

    seed = topic.get("script_seed") or _make_generic_seed(raw_title, keyword, metric, summary)
    short_kw = keyword[:14]
    if workflow == "auto" or (workflow is None and topic.get("install_cmd")):
        resolved_wf, _ = select_skill_workflow(topic)
        wf_cfg = SKILL_WORKFLOWS.get(resolved_wf)
    else:
        wf_cfg = SKILL_WORKFLOWS.get(workflow or "") if workflow else None

    # Rotate copy archetypes deterministically and avoid recent duplicates from usage_history.json
    copy_archetypes = ["contrarian", "cold_metric", "story_pain", "insider_teardown", "question_hook", "evolution_shift"]
    recent_styles: list[str] = []
    hist_path = FACTORY_ROOT / "state" / "usage_history.json"
    if hist_path.is_file():
        try:
            hist_data = json.loads(hist_path.read_text(encoding="utf-8"))
            if isinstance(hist_data, list):
                recent_styles = [str(x.get("copy_style") or "") for x in hist_data[-3:] if x.get("copy_style")]
        except Exception:
            pass
    cands = [a for a in copy_archetypes if a not in recent_styles] or copy_archetypes
    c_hash = int(hashlib.md5(f"{slug}:{raw_title}".encode("utf-8")).hexdigest()[:8], 16)
    copy_style = cands[c_hash % len(cands)]

    c0_t, c0_b = seed["cards"][0]["title"], seed["cards"][0]["badge"]
    c1_t, c1_b = seed["cards"][1]["title"], seed["cards"][1]["badge"]
    c2_t = seed["cards"][2]["title"]
    l0, l1, l2 = seed["layers"][0], seed["layers"][1], seed["layers"][2]
    f_top, f_neck, lost0 = seed["funnel_top"], seed["funnel_neck"], seed["lost_tags"][0]
    w_lbl, out_lbl = seed["winner_label"], seed["output_label"]
    old_th, new_th1, new_tha = seed["old_thesis"], seed["new_thesis_1"], seed["new_thesis_a"]

    copy_pack = {
        "contrarian": {
            "s01_nar": f"先别急着堆显卡，{short_kw}最反直觉的地方，是用更巧的结构直接做到{metric}。",
            "s01_cap": [[f"别急着堆显卡", ["堆显卡"], "orange"], [f"{short_kw}破局", [short_kw[:6]], "cyan"], [f"居然做到{metric}", [metric[:6]], "lime"], ["靠的是底层结构", ["底层结构"], "lime"]],
            "s02_nar": f"传统做法一跑{f_top}，很快撞上{f_neck}，最后卡死在{lost0}。",
            "s02_cap": [[f"传统跑{f_top[:5]}", [f_top[:4]], "orange"], [f"撞上{f_neck[:5]}", [f_neck[:4]], "orange"], [f"卡死在{lost0}", [lost0], "orange"], ["硬堆根本解不了", ["解不了"], "orange"]],
            "s03_nar": f"{w_lbl}换了个思路：先{l0}，紧接着{l1}，最后{l2}，直接拉出{out_lbl}。",
            "s04_nar": f"实测对比很扎眼：{c0_t}干到{c0_b}，{c1_t}稳在{c1_b}，{c2_t}也同步降下来。",
            "s05_nar": f"说到底，与其{old_th}，不如切到{new_th1}，{new_tha}。下次选型先记住这一条。",
        },
        "cold_metric": {
            "s01_nar": f"{metric}。{short_kw}把过去不敢想的效率，塞进了一套极简机制里。",
            "s01_cap": [[f"直接{metric}", [metric[:6]], "lime"], [f"主角是{short_kw}", [short_kw[:6]], "cyan"], ["极简机制破局", ["极简机制"], "cyan"], ["看清关键取舍", ["关键取舍"], "lime"]],
            "s02_nar": f"为什么旧方案办不到？{f_top}把流量全挤进{f_neck}，结果就是{lost0}。",
            "s02_cap": [["旧方案为何慢", ["为何慢"], "orange"], [f"全挤进{f_neck[:5]}", [f_neck[:4]], "orange"], [f"导致{lost0}", [lost0], "orange"], ["瓶颈越来越明显", ["瓶颈"], "orange"]],
            "s03_nar": f"拆成三个关键动作：{l0}、{l1}、{l2}，把{out_lbl}变成默认能力。",
            "s04_nar": f"数据说话：{c0_t}冲到{c0_b}，{c1_t}保持{c1_b}，整体效率拉开代差。",
            "s05_nar": f"记住这条铁律：{new_th1}，{new_tha}。比盲目{old_th}划算得多。",
        },
        "story_pain": {
            "s01_nar": f"你是不是也总被{f_neck}拖慢节奏？{short_kw}刚用一套新办法，把性能做到{metric}。",
            "s01_cap": [[f"也被{f_neck[:5]}卡住", [f_neck[:4]], "orange"], [f"{short_kw}新办法", [short_kw[:6]], "cyan"], [f"拉到{metric}", [metric[:6]], "lime"], ["一招绕开老坑", ["老坑"], "lime"]],
            "s02_nar": f"根源就在这里：{f_top}看似稳妥，规模一涨就触发{f_neck}，连带{lost0}。",
            "s02_cap": [[f"{f_top[:6]}看似稳", [f_top[:4]], "orange"], ["规模一涨就崩", ["就崩"], "orange"], [f"触发{f_neck[:5]}", [f_neck[:4]], "orange"], [f"连带{lost0}", [lost0], "orange"]],
            "s03_nar": f"新机制绕开了死胡同：第一步{l0}，第二步{l1}，再由{l2}收口，跑出{out_lbl}。",
            "s04_nar": f"落地效果摆在这：{c0_t}{c0_b}，{c1_t}{c1_b}，连{c2_t}压力也轻了一大截。",
            "s05_nar": f"别再靠{old_th}硬扛了，换成{new_th1}，{new_tha}，省下来的都是真金白银。",
        },
        "insider_teardown": {
            "s01_nar": f"扒开{short_kw}的工程细节，核心只有一句话：用{l0}，换来了{metric}。",
            "s01_cap": [[f"扒开{short_kw[:6]}", [short_kw[:6]], "cyan"], [f"核心就靠{l0[:5]}", [l0[:4]], "cyan"], [f"换来{metric}", [metric[:6]], "lime"], ["直看工程本质", ["工程本质"], "lime"]],
            "s02_nar": f"旧管线死在结构开销上：{f_top}反复穿过{f_neck}，{lost0}自然越滚越大。",
            "s02_cap": [["死在结构开销", ["结构开销"], "orange"], [f"反复过{f_neck[:5]}", [f_neck[:4]], "orange"], [f"{lost0}越滚越大", [lost0], "orange"], ["调参救不了", ["救不了"], "orange"]],
            "s03_nar": f"它把链路压成三段：{l0}负责减负，{l1}精准计算，{l2}直出{out_lbl}。",
            "s04_nar": f"看核心基准：{c0_t}{c0_b}，{c1_t}{c1_b}，{c2_t}同步拉开差距。",
            "s05_nar": f"技术演进的真相很朴素：{new_th1}，{new_tha}。而不是继续{old_th}。",
        },
        "question_hook": {
            "s01_nar": f"同样是跑大模型，为什么{short_kw}能直接{metric}？答案藏在底层设计里。",
            "s01_cap": [[f"同样跑模型", ["跑模型"], "cyan"], [f"为何能{metric[:6]}", [metric[:6]], "lime"], [f"看{short_kw[:6]}", [short_kw[:6]], "cyan"], ["关键在底层设计", ["底层设计"], "lime"]],
            "s02_nar": f"对比旧方案一目了然：{f_top}一上量就撞墙{f_neck}，代价就是{lost0}。",
            "s02_cap": [["对比一目了然", ["一目了然"], "orange"], [f"{f_top[:5]}上量", [f_top[:4]], "orange"], [f"直接撞墙{f_neck[:4]}", [f_neck[:4]], "orange"], [f"代价是{lost0}", [lost0], "orange"]],
            "s03_nar": f"破局只靠三步流水：{l0}、{l1}、{l2}，稳稳交付{out_lbl}。",
            "s04_nar": f"结果摆在台面上：{c0_t}达到{c0_b}，{c1_t}维持{c1_b}，{c2_t}体验明显跃升。",
            "s05_nar": f"下一次做架构决策时，问自己一句：要{old_th}，还是{new_th1}？",
        },
        "evolution_shift": {
            "s01_nar": f"从{old_th}转向{new_th1}，{short_kw}这波升级，直接把指标推到{metric}。",
            "s01_cap": [["范式正在切换", ["切换"], "cyan"], [f"告别{old_th[:5]}", [old_th[:4]], "orange"], [f"{short_kw[:6]}登场", [short_kw[:6]], "cyan"], [f"指标达{metric[:6]}", [metric[:6]], "lime"]],
            "s02_nar": f"上一代方案受限于{f_top}，碰到{f_neck}就暴露{lost0}的短板。",
            "s02_cap": [["受限于旧结构", ["旧结构"], "orange"], [f"卡在{f_top[:5]}", [f_top[:4]], "orange"], [f"碰到{f_neck[:5]}", [f_neck[:4]], "orange"], [f"暴露{lost0}短板", [lost0], "orange"]],
            "s03_nar": f"新一代做法更干脆：{l0}打底，{l1}提效，最后{l2}锁定{out_lbl}。",
            "s04_nar": f"三项数据验证拐点：{c0_t}{c0_b}，{c1_t}{c1_b}，{c2_t}门槛显著下探。",
            "s05_nar": f"趋势已经清晰：{new_th1}，{new_tha}。留个关注，持续看懂新拐点。",
        },
    }[copy_style]

    episode = {
        "slug": slug,
        "title": raw_title,
        "voice": voice or "zh-CN-YunxiNeural",
        "rate": "+8%",
        "copy_style": copy_style,
        "theme": "auto",
        "bg_motion": "auto",
        "caption_style": "auto",
        "cover_style": "auto",
        "fx_preset": "auto",
        "s01": {
            "variant": "auto",
            "badge": seed["badge"],
            "title_line1": seed["t1"],
            "title_line2_prefix": seed["t2p"],
            "title_line2_accent": seed["t2a"],
            "tags": seed["tags"],
            "winner_badge": "HOT",
            "winner_label": seed["winner_label"],
            "narration": copy_pack["s01_nar"],
            "captions": copy_pack["s01_cap"],
        },
        "s02": {
            "variant": "auto",
            "badge": "旧瓶颈 · 传统方案痛点",
            "title_prefix": seed["old_title_p"],
            "title_accent": seed["old_title_a"],
            "input_tag": seed["old_input_tag"],
            "input_text": seed["old_input"],
            "funnel_top": seed["funnel_top"],
            "funnel_neck": seed["funnel_neck"],
            "lost_tags": seed["lost_tags"],
            "meter_label": "系统压力",
            "warn_badge": "⚠ 瓶颈凸显",
            "bottom_left": seed["old_bl"],
            "bottom_right": seed["old_br"],
            "narration": copy_pack["s02_nar"],
            "captions": copy_pack["s02_cap"],
        },
        "s03": {
            "variant": "auto",
            "badge": f"新魔法 · {seed['winner_label']}",
            "title_prefix": seed["new_title_p"],
            "title_accent": seed["new_title_a"],
            "streams": seed["streams"],
            "output_label": seed["output_label"],
            "input_text": "原始输入任务",
            "core_label": seed["winner_label"][:4],
            "core_sub": "CORE ENGINE",
            "layers": seed["layers"],
            "pods": seed["pods"],
            "active_indices": [1, 5],
            "stat_label": seed["stat_label"],
            "stat_from": seed["stat_from"],
            "stat_num_from": seed["stat_num_from"],
            "stat_num_to": seed["stat_num_to"],
            "stat_unit": seed["stat_unit"],
            "stat_note": seed["stat_note"],
            "narration": copy_pack["s03_nar"],
            "captions": [
                [f"第一步：{seed['layers'][0]}", [seed["layers"][0][:4]], "cyan"],
                [f"第二步：{seed['layers'][1]}", [seed["layers"][1][:4]], "cyan"],
                [f"最后：{seed['layers'][2]}", [seed["layers"][2][:4]], "lime"],
                [
                    seed["output_label"] if ("达成" in seed["output_label"] or "实测" in seed["output_label"]) else f"达成{seed['output_label']}",
                    [seed["output_label"][:4]],
                    "lime",
                ],
            ],
        },
        "s04": {
            "variant": "auto",
            "badge": "2026.12 实测对比",
            "title_prefix": "核心指标",
            "title_accent": "全面对比",
            "cards": seed["cards"],
            "banner_title": seed["banner_title"],
            "banner_sub": seed["banner_sub"],
            "banner_val": seed["banner_val"],
            "narration": copy_pack["s04_nar"],
            "captions": [
                [f"{seed['cards'][0]['title']}{seed['cards'][0]['badge']}", [seed["cards"][0]["badge"]], "cyan"],
                [f"{seed['cards'][1]['title']}{seed['cards'][1]['badge']}", [seed["cards"][1]["badge"]], "lime"],
                [f"{seed['cards'][2]['title']}明显改善", [seed["cards"][2]["title"][:4]], "cyan"],
                ["整体门槛彻底打下来", ["打下来"], "lime"],
            ],
        },
        "s05": {
            "variant": "auto",
            "badge": "2026.12 · 科普总结",
            "old_thesis": seed["old_thesis"],
            "new_thesis_line1": seed["new_thesis_1"],
            "new_thesis_accent": seed["new_thesis_a"],
            "cta": "关注我 · 解锁更多硬核 AI",
            "narration": copy_pack["s05_nar"],
            "captions": [
                [f"不再{seed['old_thesis'][:6]}", [seed["old_thesis"][:4]], "orange"],
                [seed["new_thesis_a"], [seed["new_thesis_a"][:4]], "lime"],
                ["关注我", ["关注我"], "cyan"],
                ["带你拆解更多硬核AI", ["硬核AI"], "lime"],
            ],
        },
        "cover_3x4": {
            "badge": seed["badge"],
            "line1_accent": seed["cover_l1a"],
            "line1_rest": seed["cover_l1r"],
            "line2_prefix": seed["cover_l2p"],
            "line2_accent": seed["cover_l2a"],
            "sub_prefix": seed["cover_sub_p"],
            "sub_accent": seed["cover_sub_a"],
            "sub_suffix": seed["cover_sub_s"],
            "left_title": "旧方案 · 瓶颈明显",
            "left_nodes": seed["cover_lnodes"],
            "left_pill": "成本高 · 效率低",
            "right_title": f"{seed['winner_label']} · 新范式",
            "right_inputs": seed["streams"],
            "right_core": seed["winner_label"][:4],
            "right_core_sub": "NEW PARADIGM",
            "right_pill": seed["output_label"],
            "chips": seed["cover_chips"],
        },
    }
    if wf_cfg:
        wf_id = wf_cfg["id"]
        episode["skill_workflow"] = wf_id
        episode["s01"]["badge"] = f"{wf_cfg['name']} · {seed['badge']}"
        if wf_id == "skill_install_demo":
            cmd_hint = install_cmd or f"npx skills add {short_kw}"
            episode["s02"]["badge"] = "翻车现场 · 没装 Skill"
            episode["s03"]["badge"] = "三步安装触发"
            episode["s03"]["narration"] = f"只需三步：先运行 {cmd_hint} 安装，再自动匹配触发规则，最后直接跑出{seed['output_label']}。"
            episode["s05"]["cta"] = f"评论区回复领取：{cmd_hint[:24]}"
        elif wf_id == "skill_vs_battle":
            episode["s02"]["badge"] = "传统提示词局限"
            episode["s03"]["badge"] = "架构与规则对决"
            episode["s04"]["badge"] = "核心维度横评"
            episode["s05"]["badge"] = "选型 Verdict"
            episode["s05"]["narration"] = f"结论很明确：与其继续{seed['old_thesis']}，不如切换{seed['new_thesis_1']}，{seed['new_thesis_a']}。关注我，少走弯路。"
        elif wf_id == "skill_combo_stack":
            episode["s01"]["narration"] = f"一个人怎么顶一支AI小团队？靠的就是{short_kw}串联工作流，直接做到{metric}，今天带你一键抄作业。"
            episode["s02"]["badge"] = "单兵作战瓶颈"
            episode["s03"]["badge"] = "多 Skill 串联闭环"
            episode["s05"]["cta"] = "关注收藏 · 一键抄完整组合配置"
        else:  # skill_teardown
            episode["s03"]["badge"] = f"规则拆解 · {seed['winner_label']}"
            episode["s05"]["badge"] = "硬核拆解总结"

        for slot, preset_val in (wf_cfg.get("presets") or {}).items():
            if slot in ("s01", "s02", "s03", "s04", "s05"):
                episode[slot]["variant"] = preset_val
            else:
                episode[slot] = preset_val

    return _strip_forbidden(episode)
