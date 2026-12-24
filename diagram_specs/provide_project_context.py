"""Spec for the provide-project-context single-method sheet.

Numbers and quote texts are verified against data/methods.yaml,
data/claims/*.yaml, data/sources/*.yaml and matrix.derive.
"""

SPEC = {
    "slug": "provide-project-context",
    "document_title": "provide-project-context · AI 实践矩阵",
    "header": {
        "eyebrow": "Method 04 / 06",
        "top_note": "AI 实践矩阵 · 单方法图解",
        "slug": "provide-project-context",
        "title_zh": "给够用且可维护的上下文",
        "stats": [
            {"value": "21", "label": "来源"},
            {"value": "28", "label": "主张"},
            {"value": "4", "label": "类来源全覆盖"},
            {"value": "14", "label": "一手证据"},
        ],
        "mix": {
            "label": "证据构成",
            "summary": "一手 14 · 官方 3 · 产品 8 · 二手 3",
            "segments": [
                {"tone": "accent", "count": 14},
                {"tone": "muted", "count": 3},
                {"tone": "secondary", "count": 8},
                {"tone": "neutral", "count": 3},
            ],
        },
    },
    "problem_method": {
        "problem": {
            "kicker": "共同问题",
            "text": "Agent 不懂项目的约定和隐性知识。",
        },
        "method": {
            "kicker": "归并方法",
            "text": (
                "给够用且可维护的上下文：代码导航、关键约定、依赖关系和领域知识按需提供。"
            ),
        },
    },
    "sections": [
        {
            "kind": "pipeline",
            "section": {
                "index": "01",
                "kicker": "上下文如何进入",
                "en": "CONTEXT FLOW",
            },
            "nodes": [
                {
                    "kind": "list",
                    "slot": "inputs",
                    "title": "项目输入",
                    "en": "INPUTS",
                    "icon": "layers",
                    "wide": True,
                    "rows": [
                        "代码库导航与模块索引",
                        "CLAUDE.md / AGENTS.md：约定、命令、架构、常见错误（一页以内）",
                        "示例查询与设计文档",
                        "领域知识与历史需求",
                        "错误经验 → 规则或工具",
                    ],
                },
                {
                    "kind": "card",
                    "slot": "context",
                    "title": "按需上下文",
                    "en": "ON-DEMAND CONTEXT",
                    "icon": "doc",
                    "subtitle": "按任务需要加载，而不是一次倾倒全部内容",
                    "tone": "accent",
                },
                {
                    "kind": "agent",
                    "slot": "agent",
                    "title": "Agent",
                    "subtitle": "在可用上下文中工作",
                },
            ],
            "arrows": [{"label": "整理"}, {"label": "读取"}],
        },
        {
            "kind": "card_grid",
            "section": {
                "index": "02",
                "kicker": "三条原则",
                "en": "THREE PRINCIPLES",
            },
            "columns": 3,
            "cards": [
                {
                    "title": "简洁",
                    "en": "CONCISE",
                    "icon": "doc",
                    "tone": "accent",
                    "text": "只放每次会话都该知道的内容，控制在一页以内。",
                },
                {
                    "title": "按需加载",
                    "en": "ON-DEMAND",
                    "icon": "layers",
                    "text": "规则、技能与上下文按任务需要加载，而不是每次全量读取。",
                },
                {
                    "title": "持续维护",
                    "en": "MAINTAINED",
                    "icon": "wrench",
                    "text": "随错误重复出现持续更新，并像代码一样评审。",
                },
            ],
        },
        {
            "kind": "quotes",
            "section": {
                "index": "03",
                "kicker": "代表原话",
                "en": "SELECTED QUOTES · 5",
            },
            "items": [
                {
                    "claim_id": "anthropic-claude-md-context",
                    "text": (
                        "CLAUDE.md gives Claude the context a new joiner would need, "
                        "covering conventions, commands, architecture, and the "
                        "mistakes the team sees most often."
                    ),
                    "lang": "en",
                    "who": "Anthropic",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "The AI-Native SDLC Playbook · p. 23",
                },
                {
                    "claim_id": "meta-tribal-knowledge-context-files",
                    "text": (
                        "We fixed this by building a pre-compute engine: a swarm of "
                        "50+ specialized AI agents that systematically read every "
                        "file and produced 59 concise context files encoding tribal "
                        "knowledge that previously lived only in engineers’ heads."
                    ),
                    "lang": "en",
                    "who": "Meta",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "How Meta Used AI to Map Tribal Knowledge · 引言",
                    "note": "团队自报：每任务工具调用约减少 40%，未独立验证。",
                },
                {
                    "claim_id": "kol-mitchell-harness-agents-md",
                    "text": (
                        "anytime you find an agent makes a mistake, you take the "
                        "time to engineer a solution such that the agent never "
                        "makes that mistake again."
                    ),
                    "lang": "en",
                    "who": "Mitchell Hashimoto",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "My AI Adoption Journey · Engineer the Harness",
                    "note": "AGENTS.md 中每一行对应一次真实错误行为。",
                },
                {
                    "claim_id": "kol-simon-context-craft",
                    "text": (
                        "Most of the craft of getting good results out of an LLM "
                        "comes down to managing its context—the text that is part "
                        "of your current conversation."
                    ),
                    "lang": "en",
                    "who": "Simon Willison",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "How I use LLMs to help me write code · Context is king",
                },
                {
                    "claim_id": "kol-addy-workflow-full-context",
                    "text": (
                        "The principle is: don’t make the AI operate on partial "
                        "information. If a bug fix requires understanding four "
                        "different modules, show it those four modules."
                    ),
                    "lang": "en",
                    "who": "Addy Osmani",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "My LLM coding workflow going into 2026",
                    "wide": True,
                },
            ],
        },
        {
            "kind": "limits",
            "section": {
                "index": "04",
                "kicker": "适用边界",
                "en": "LIMITS & SIGNALS",
            },
            "conditions": {
                "title": "适用条件",
                "en": "WHEN IT WORKS",
                "items": [
                    "代码库有相对稳定的约定、命令与模块边界",
                    "上下文可以按需加载，而不是每次全量读取",
                    "有人持续维护文档，并像代码一样评审",
                ],
            },
            "failures": {
                "title": "失效信号",
                "en": "FAILURE SIGNALS",
                "items": [
                    "过期或过大的文档挤占上下文，比没有上下文更糟",
                    "product 证据 8 条只说明产品能力，不证明团队实际做法",
                    "规则只增不减，每次会话全量读取",
                    "上下文与代码不一致，Agent 基于旧信息工作",
                ],
            },
        },
    ],
    "footer": {
        "left": "数据：ai-practice-matrix · 计数只反映当前已收集样本的覆盖情况，不是全行业统计",
        "right": "generated by diagram_kit",
    },
}
