"""Spec for the parallelize-after-boundaries single-method sheet.

Content and numbers are verified against data/methods.yaml, data/claims/*.yaml
and matrix.derive. Graph geometry sits on the 8px rhythm used by
diagram_kit/tokens.py and fits the 1440px content width.
"""

SPEC = {
    "slug": "parallelize-after-boundaries",
    "document_title": "parallelize-after-boundaries · AI 实践矩阵",
    "header": {
        "eyebrow": "Method 06 / 06",
        "eyebrow_note": "覆盖最低",
        "top_note": "AI 实践矩阵 · 单方法图解",
        "slug": "parallelize-after-boundaries",
        "title_zh": "可拆可验后再并行",
        "stats": [
            {"value": "14", "label": "来源"},
            {"value": "17", "label": "主张"},
            {"value": "4", "label": "类来源全覆盖"},
            {
                "value": "12",
                "label": "一手证据",
                "tag": "6 条中覆盖最低 · 谨慎使用",
            },
        ],
        "mix": {
            "label": "证据构成",
            "summary": "一手 12 · 产品 3 · 二手 2",
            "segments": [
                {"tone": "accent", "count": 12},
                {"tone": "secondary", "count": 3},
                {"tone": "neutral", "count": 2},
            ],
        },
    },
    "problem_method": {
        "problem": {
            "kicker": "共同问题",
            "text": "单个 Agent 处理复杂任务慢，或越做越乱。",
        },
        "method": {
            "kicker": "归并方法",
            "text": (
                "在任务可拆、结果可验后再并行：按角色或模块分工，"
                "用独立检查提高吞吐。"
            ),
        },
    },
    "sections": [
        {
            "kind": "graph",
            "section": {
                "index": "01",
                "kicker": "决策流程",
                "en": "WHEN TO PARALLELIZE",
            },
            "layout": {
                "width": 1440,
                "height": 640,
                "arrow_head": 8,
                "nodes": {
                    "serial": {"left": 288, "top": 512, "width": 288, "height": 120},
                    "parallel": {
                        "left": 680,
                        "top": 224,
                        "width": 368,
                        "height": 112,
                    },
                    "check": {"left": 680, "top": 448, "width": 368, "height": 112},
                    "review": {
                        "left": 1128,
                        "top": 448,
                        "width": 296,
                        "height": 112,
                    },
                },
                "diamonds": {"decide": {"cx": 432, "cy": 280, "radius": 144}},
                "edges": [
                    {"from": "decide", "to": "serial"},
                    {"from": "decide", "to": "parallel"},
                    {"from": "parallel", "to": "check"},
                    {"from": "check", "to": "review"},
                ],
                "labels": [
                    {"text": "否", "left": 448, "top": 448},
                    {"text": "是", "left": 592, "top": 248},
                ],
            },
            "nodes": [
                {
                    "kind": "decision",
                    "slot": "decide",
                    "label": (
                        "任务能拆成独立边界\n（不同文件/模块）\n且结果可验？"
                    ),
                },
                {
                    "kind": "card",
                    "slot": "serial",
                    "icon": "search",
                    "title": "先单 Agent 做深",
                    "subtitle": "做深一个，再做下一个",
                },
                {
                    "kind": "card",
                    "slot": "parallel",
                    "step": "1",
                    "icon": "branch",
                    "title": "多个 Agent 并行",
                    "subtitle": "各自独立 worktree",
                },
                {
                    "kind": "card",
                    "slot": "check",
                    "step": "2",
                    "icon": "shield",
                    "title": "各自检查",
                    "subtitle": "独立验证自己的产出",
                },
                {
                    "kind": "card",
                    "slot": "review",
                    "step": "3",
                    "icon": "check",
                    "title": "汇总评审",
                    "subtitle": "人审阅所有结果",
                },
            ],
            "note": {
                "title": "拆解先行",
                "text": "先按文件/模块边界拆出独立任务，再决定是否并行。",
            },
            "legend": [
                {"kind": "diamond", "label": "判定"},
                {"kind": "card", "label": "执行步骤"},
                {"kind": "flow", "label": "流程"},
            ],
        },
        {
            "kind": "panel",
            "section": {
                "index": "02",
                "kicker": "串行车道",
                "en": "SERIAL LANE",
            },
            "tone": "warn",
            "columns": 1,
            "items": [
                {
                    "claim_id": "kol-huntley-subagent-resource-limit",
                    "title": "共享文件、共享构建与测试 → 串行，只给 1 个",
                    "meta": "Huntley · Ralph · 一手",
                    "text": (
                        "所有操作最多可以使用 500 个并行子代理，但 Rust 的构建/测试"
                        "只能由 1 个子代理执行。"
                    ),
                    "lang": "zh",
                    "note": (
                        "原文：You may use up to 500 parrallel subagents for all "
                        "operations but only 1 subagent for build/tests of rust."
                    ),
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
                    "claim_id": "kol-boris-parallel-decomposability",
                    "text": (
                        "That’s actually not true for probably most problems. "
                        "‘Cause unless a problem is hard enough, it just needs, "
                        "like, one agent. It doesn’t need 10 agents."
                    ),
                    "lang": "en",
                    "who": "Boris Cherny",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "Lex Fridman #507 · 00:58:47",
                },
                {
                    "claim_id": "kol-addy-outer-orchestration-tax",
                    "text": (
                        "And then there’s the orchestration tax ~ its easy to spin "
                        "up lots of agents now, but your cognitive bandwidth "
                        "doesn’t parallelize in the same way."
                    ),
                    "lang": "en",
                    "who": "Addy Osmani",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "Own the Outer Loop · Three hidden costs",
                },
                {
                    "claim_id": "kol-mitchell-triage-one-at-a-time",
                    "text": (
                        "I would start each day by taking the results of my prior "
                        "night's triage agents, filter them manually to find the "
                        "issues that an agent will almost certainly solve well, "
                        "and then keep them going in the background (one at a "
                        "time, not in parallel)."
                    ),
                    "lang": "en",
                    "who": "Mitchell Hashimoto",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "My AI Adoption Journey · Step 4",
                },
                {
                    "claim_id": "anthropic-parallel-worktrees",
                    "text": (
                        "The engineer splits the work into tasks that touch "
                        "different files, using the plan from the plan mode play "
                        "(Stage 3: Build) to see where the work is independent. "
                        "Tasks that share files run in a single session, one "
                        "after another."
                    ),
                    "lang": "en",
                    "who": "Anthropic",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "The AI-Native SDLC Playbook · p. 28",
                },
                {
                    "claim_id": "kol-poteto-pstack-parallel",
                    "text": (
                        "当你把一个问题做深，并相信一个 agent 能写出好的、"
                        "可验证的代码时，你才能真正放心地并行。"
                    ),
                    "lang": "zh",
                    "who": "Poteto",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "pstack · README · 译文",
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
                    "任务能拆成不同文件/模块的独立边界",
                    "每个部分有独立、可检查的验证",
                    "有独立 worktree/隔离环境，评审容量跟得上",
                ],
            },
            "failures": {
                "title": "失效信号",
                "en": "FAILURE SIGNALS",
                "items": [
                    "共享文件或共享构建/测试强行并行",
                    "没验证就并行，把评审负担转移给人",
                    "并行数量超过人能认真审查的上限",
                    "把并行当默认，多数问题一个 Agent 就够",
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
