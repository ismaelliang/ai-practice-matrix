"""Spec for the AI 实践矩阵 overview sheet.

Source groups, method coverage cards and notes are verified against
data/sources/*.yaml, data/methods.yaml and matrix.derive by
tests/test_diagram_kit.py.
"""

SPEC = {
    "slug": "matrix-overview",
    "document_title": "AI 实践矩阵 · 总览",
    "header": {
        "eyebrow": "OVERVIEW",
        "eyebrow_note": "总览",
        "top_note": "AI 实践矩阵 · 总览",
        "slug": "AI 实践矩阵",
        "stats": [
            {"value": "6", "label": "方法"},
            {"value": "29", "label": "来源"},
            {"value": "152", "label": "主张"},
        ],
        "mix": {
            "label": "来源证据构成",
            "summary": "一手 19 · 官方 3 · 产品 4 · 二手 3",
            "segments": [
                {"tone": "accent", "count": 19},
                {"tone": "muted", "count": 3},
                {"tone": "secondary", "count": 4},
                {"tone": "neutral", "count": 3},
            ],
        },
    },
    "sections": [
        {
            "kind": "card_grid",
            "section": {"index": "01", "kicker": "四类来源", "en": "SOURCE GROUPS"},
            "columns": 2,
            "cards": [
                {
                    "title": "AI 厂商",
                    "en": "AI Vendors",
                    "badge": "3 来源",
                    "icon": "building",
                    "tone": "accent",
                    "text": "模型厂商与编码工具的一手实践、官方指南与产品文档。",
                    "chips": ["OpenAI", "Anthropic", "Cursor"],
                },
                {
                    "title": "KOL / 实践者",
                    "en": "KOLs",
                    "badge": "13 来源",
                    "icon": "person",
                    "text": "个人实践者的一手文章、演讲与视频。",
                    "chips": [
                        "Poteto",
                        "Matt Pocock",
                        "Karpathy",
                        "吴恩达",
                        "Boris Cherny",
                        "Simon Willison",
                        "Addy Osmani",
                        "Kent Beck",
                        "Geoffrey Huntley",
                        "Thorsten Ball",
                        "Mitchell Hashimoto",
                    ],
                },
                {
                    "title": "海外大厂",
                    "en": "Global Companies",
                    "badge": "6 来源",
                    "icon": "building",
                    "text": "海外科技公司的工程博客、官方备忘录与产品说明。",
                    "chips": ["Google", "Meta", "Amazon"],
                },
                {
                    "title": "国内大厂",
                    "en": "China Companies",
                    "badge": "7 来源",
                    "icon": "building",
                    "text": "国内科技公司的实践分享、产品文档与媒体报道。",
                    "chips": ["阿里", "腾讯", "快手", "爱奇艺", "字节等"],
                },
            ],
        },
        {
            "kind": "card_grid",
            "section": {
                "index": "02",
                "kicker": "六条方法 · 按覆盖排序",
                "en": "Methods by Coverage",
            },
            "columns": 3,
            "cards": [
                {
                    "title": "verify-inside-loop",
                    "badge": "01",
                    "tone": "accent",
                    "value": "23 / 31",
                    "value_label": "来源 / 主张",
                    "text": "让代理在循环里自测并修正：跑测试、构建、浏览器或其他可观察检查，再交给人审。",
                    "chips": ["4 类来源全覆盖"],
                },
                {
                    "title": "align-goal-before-building",
                    "badge": "02",
                    "value": "22 / 27",
                    "value_label": "来源 / 主张",
                    "text": "先对齐目标再动手：写清意图、规格、边界和验收条件；大任务先拆阶段或出计划。",
                    "chips": ["4 类来源全覆盖"],
                },
                {
                    "title": "human-owns-direction",
                    "badge": "03",
                    "value": "22 / 30",
                    "value_label": "来源 / 主张",
                    "text": "人把握方向，Agent 承担执行：人补充场景、优先级和验收判断，Agent 完成可检查的工作。",
                    "chips": ["4 类来源全覆盖"],
                },
                {
                    "title": "provide-project-context",
                    "badge": "04",
                    "value": "21 / 28",
                    "value_label": "来源 / 主张",
                    "text": "给够用且可维护的上下文：代码导航、关键约定、依赖关系和领域知识按需提供。",
                    "chips": ["4 类来源全覆盖"],
                },
                {
                    "title": "measure-outcomes-not-usage",
                    "badge": "05",
                    "value": "15 / 19",
                    "value_label": "来源 / 主张",
                    "text": "看交付结果，不追使用量本身：结合质量、交付和业务影响判断是否有效。",
                    "chips": ["4 类来源全覆盖"],
                },
                {
                    "title": "parallelize-after-boundaries",
                    "badge": "06",
                    "value": "14 / 17",
                    "value_label": "来源 / 主张",
                    "text": "在任务可拆、结果可验后再并行：按角色或模块分工，用独立检查提高吞吐。",
                    "chips": ["4 类来源全覆盖"],
                },
            ],
        },
        {
            "kind": "callouts",
            "section": {"index": "03", "kicker": "读图提示", "en": "Notes"},
            "columns": 2,
            "items": [
                {
                    "title": "共识最强",
                    "en": "Strongest Consensus",
                    "icon": "check",
                    "tone": "accent",
                    "text": "verify-inside-loop：23 来源 · 31 主张，6 条中覆盖第一。",
                },
                {
                    "title": "覆盖最低",
                    "en": "Lowest Coverage",
                    "icon": "alert",
                    "tone": "warn",
                    "text": "parallelize-after-boundaries：14 来源 · 17 主张，谨慎使用。",
                },
                {
                    "title": "来源覆盖",
                    "en": "Four Groups",
                    "icon": "layers",
                    "tone": "neutral",
                    "text": "6 条方法都覆盖 4 类来源。",
                },
                {
                    "title": "口径提示",
                    "en": "Scope",
                    "icon": "info",
                    "tone": "neutral",
                    "text": "计数是样本覆盖不是全行业统计。",
                },
            ],
        },
    ],
    "footer": {
        "left": "数据：ai-practice-matrix · 计数只反映当前已收集样本的覆盖情况，不是全行业统计",
        "right": "generated by diagram_kit",
    },
}
