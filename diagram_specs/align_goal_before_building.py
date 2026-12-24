"""Spec for the align-goal-before-building single-method sheet.

Content and numbers are verified against data/methods.yaml, data/claims/*.yaml
and matrix.derive. Graph geometry sits on the 8px rhythm used by
diagram_kit/tokens.py and fits the 1440px content width.
"""

SPEC = {
    "slug": "align-goal-before-building",
    "document_title": "align-goal-before-building · AI 实践矩阵",
    "header": {
        "eyebrow": "Method 02 / 06",
        "top_note": "AI 实践矩阵 · 单方法图解",
        "slug": "align-goal-before-building",
        "title_zh": "先对齐目标再动手",
        "stats": [
            {"value": "22", "label": "来源"},
            {"value": "27", "label": "主张"},
            {"value": "4", "label": "类来源全覆盖"},
            {"value": "15", "label": "一手证据"},
        ],
        "mix": {
            "label": "证据构成",
            "summary": "一手 15 · 官方 3 · 产品 6 · 二手 3",
            "segments": [
                {"tone": "accent", "count": 15},
                {"tone": "muted", "count": 3},
                {"tone": "secondary", "count": 6},
                {"tone": "neutral", "count": 3},
            ],
        },
    },
    "problem_method": {
        "problem": {
            "kicker": "共同问题",
            "text": "Agent 不清楚要做什么，容易直接写偏。",
        },
        "method": {
            "kicker": "归并方法",
            "text": (
                "先对齐目标再动手：写清意图、规格、边界和验收条件；"
                "大任务先拆阶段或出计划。"
            ),
        },
    },
    "sections": [
        {
            "kind": "graph",
            "section": {
                "index": "01",
                "kicker": "先对齐再动手",
                "en": "THE ALIGNMENT FLOW",
            },
            "layout": {
                "width": 1440,
                "height": 560,
                "arrow_head": 8,
                "nodes": {
                    "intent": {"left": 16, "top": 16, "width": 352, "height": 128},
                    "spec": {"left": 16, "top": 224, "width": 352, "height": 128},
                    "direct": {"left": 408, "top": 440, "width": 336, "height": 112},
                    "plan": {"left": 712, "top": 232, "width": 328, "height": 112},
                    "execute": {"left": 1096, "top": 232, "width": 328, "height": 112},
                },
                "diamonds": {"decide": {"cx": 576, "cy": 288, "radius": 72}},
                "edges": [
                    {"from": "intent", "to": "spec"},
                    {"from": "spec", "to": "decide"},
                    {"from": "decide", "to": "direct"},
                    {"from": "decide", "to": "plan"},
                    {"from": "plan", "to": "execute"},
                    {
                        "from": "execute",
                        "to": "plan",
                        "route": "below",
                        "offset": 64,
                        "style": "loop",
                        "dashed": True,
                    },
                ],
                "labels": [
                    {"text": "小改动", "left": 592, "top": 392},
                    {"text": "大任务", "left": 664, "top": 248},
                    {
                        "text": "不符合预期 → 回到计划重做",
                        "left": 984,
                        "top": 416,
                        "variant": "back",
                    },
                ],
            },
            "nodes": [
                {
                    "kind": "decision",
                    "slot": "decide",
                    "label": "改动大吗？",
                },
                {
                    "kind": "card",
                    "slot": "intent",
                    "step": "1",
                    "icon": "target",
                    "title": "意图与问题",
                    "en": "WHY",
                    "rows": ["为什么做、边界在哪"],
                },
                {
                    "kind": "card",
                    "slot": "spec",
                    "step": "2",
                    "icon": "doc",
                    "title": "规格与验收条件",
                    "en": "SPEC & ACCEPT",
                    "rows": ["验收条件可检查"],
                },
                {
                    "kind": "card",
                    "slot": "direct",
                    "tone": "dashed",
                    "icon": "bolt",
                    "title": "直接做",
                    "subtitle": "小改动 · 写完即验",
                },
                {
                    "kind": "card",
                    "slot": "plan",
                    "step": "3",
                    "icon": "layers",
                    "title": "计划 / 分阶段",
                    "en": "PLAN & STAGES",
                    "subtitle": "拆成可交付的阶段",
                },
                {
                    "kind": "card",
                    "slot": "execute",
                    "step": "4",
                    "icon": "play",
                    "title": "执行",
                    "en": "BUILD",
                    "subtitle": "按计划与验收条件做",
                },
            ],
            "note": {
                "title": "计划是契约",
                "text": "先写清意图、规格与验收条件；执行偏离时回到计划重做，而不是就地硬改。",
            },
            "legend": [
                {"kind": "card", "label": "步骤"},
                {"kind": "diamond", "label": "判定"},
                {"kind": "loop", "label": "不符合预期回环"},
            ],
        },
        {
            "kind": "panel",
            "section": {
                "index": "02",
                "kicker": "反例与边界",
                "en": "COUNTEREXAMPLES",
            },
            "tone": "warn",
            "columns": 2,
            "items": [
                {
                    "claim_id": "kol-boris-no-planning-limit",
                    "title": "Boris Cherny",
                    "meta": "00:24:16 · 一手",
                    "text": (
                        "I don’t do planning with Claude. "
                        "I just tell it broadly to do stuff."
                    ),
                    "note": "限制：依赖强模型 + 自动检查链。",
                },
                {
                    "claim_id": "kol-poteto-pstack-align-goal",
                    "title": "Poteto",
                    "meta": "Cursor · pstack · 一手",
                    "text": "就个人而言，我不信规划。最好的规格就是代码。",
                    "lang": "zh",
                    "note": "限制：不是否定目标对齐。",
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
                    "claim_id": "anthropic-intent-artifact",
                    "text": (
                        "The originator brainstorms with Claude and writes the "
                        "result down as intent.md, a proto-spec in the originator's "
                        "own terms."
                    ),
                    "lang": "en",
                    "who": "Anthropic",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "The AI-Native SDLC Playbook · p. 11",
                },
                {
                    "claim_id": "kol-addy-workflow-spec-first",
                    "text": (
                        "For a new project, I’ll describe the idea and ask the LLM "
                        "to iteratively ask me questions until we’ve fleshed out "
                        "requirements and edge cases. By the end, we compile this "
                        "into a comprehensive spec.md - containing requirements, "
                        "architecture decisions, data models, and even a testing "
                        "strategy."
                    ),
                    "lang": "en",
                    "who": "Addy Osmani",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": (
                        "My LLM coding workflow going into 2026 · Start with a "
                        "clear plan"
                    ),
                },
                {
                    "claim_id": "kol-kent-plan-md-go",
                    "text": (
                        'Always follow the instructions in plan.md. When I say '
                        '"go", find the next unmarked test in plan.md, implement '
                        "the test, then implement only enough code to make that "
                        "test pass."
                    ),
                    "lang": "en",
                    "who": "Kent Beck",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "Augmented Coding: Beyond the Vibes · Appendix 1",
                },
                {
                    "claim_id": "openai-ask-mode-plan",
                    "text": (
                        "For large changes, start by prompting Codex for an "
                        "implementation plan using Ask mode, which then becomes "
                        "the input for follow-up prompts when you switch to Code "
                        "Mode."
                    ),
                    "lang": "en",
                    "who": "OpenAI",
                    "tier": "官方",
                    "tier_kind": "official",
                    "source": "How OpenAI uses Codex · Ask Mode",
                },
                {
                    "claim_id": "kol-matt-pocock-plan-first",
                    "text": (
                        "Whenever I embark out on a big piece of work, I'm always "
                        "thinking about creating a plan first."
                    ),
                    "lang": "en",
                    "who": "Matt Pocock",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "How I use Claude Code for real engineering · 00:50",
                    "wide": True,
                },
            ],
        },
        {
            "kind": "limits",
            "section": {
                "index": "04",
                "kicker": "适用边界",
                "en": "Limits & Signals",
            },
            "conditions": {
                "title": "适用条件",
                "en": "WHEN IT WORKS",
                "items": [
                    "需求模糊或改动大，写偏代价高",
                    "验收条件能写清楚、可检查",
                    "计划可拆成阶段并随进展更新",
                ],
            },
            "failures": {
                "title": "失效信号",
                "en": "FAILURE SIGNALS",
                "items": [
                    "小改动也写长计划",
                    "只有计划，没有验收条件",
                    "计划不更新，没有回环",
                    "用计划替代理解代码",
                ],
            },
        },
    ],
    "footer": {
        "left": (
            "数据：ai-practice-matrix · 计数只反映当前已收集样本的覆盖情况，"
            "不是全行业统计"
        ),
        "right": "generated by diagram_kit",
    },
}
