"""Spec for the human-owns-direction single-method sheet.

Content and numbers are verified against data/methods.yaml, data/claims/*.yaml
and matrix.derive by tests/test_diagram_kit.py. Layout comes from the generic
swimlanes, timeline, callouts, quotes and limits blocks of diagram_kit.
"""

SPEC = {
    "slug": "human-owns-direction",
    "document_title": "human-owns-direction · AI 实践矩阵",
    "header": {
        "eyebrow": "Method 03 / 06",
        "top_note": "AI 实践矩阵 · 单方法图解",
        "slug": "human-owns-direction",
        "title_zh": "人把握方向，Agent 承担执行",
        "stats": [
            {"value": "22", "label": "来源"},
            {"value": "30", "label": "主张"},
            {"value": "4", "label": "类来源全覆盖"},
            {"value": "18", "label": "一手证据"},
        ],
        "mix": {
            "label": "证据构成",
            "summary": "一手 18 · 官方 4 · 产品 5 · 二手 3",
            "segments": [
                {"tone": "accent", "count": 18},
                {"tone": "muted", "count": 4},
                {"tone": "secondary", "count": 5},
                {"tone": "neutral", "count": 3},
            ],
        },
    },
    "problem_method": {
        "problem": {
            "kicker": "共同问题",
            "text": "代理能执行，但不掌握用户需求和产品取舍。",
        },
        "method": {
            "kicker": "归并方法",
            "text": (
                "人把握方向，Agent 承担执行：人补充场景、优先级和验收判断，"
                "Agent 完成可检查的工作。"
            ),
        },
    },
    "sections": [
        {
            "kind": "swimlanes",
            "section": {
                "index": "01",
                "kicker": "三方分工",
                "en": "Who Owns What",
            },
            "lanes": [
                {
                    "title": "人",
                    "en": "HUMAN",
                    "icon": "person",
                    "tone": "human",
                    "items": ["目标与需求", "优先级", "验收判断", "最终问责"],
                },
                {
                    "title": "Agent",
                    "en": "AGENT",
                    "icon": "agent",
                    "tone": "agent",
                    "items": ["实现", "自测与迭代", "产出可检查的 PR 与证据"],
                },
                {
                    "title": "独立检查",
                    "en": "INDEPENDENT CHECKS",
                    "icon": "shield",
                    "tone": "check",
                    "items": [
                        "测试 · 构建 · 类型检查",
                        "独立评审 · 安全/隐私扫描",
                        "自动检查链",
                    ],
                },
            ],
            "return_label": "继续 / 打回 / 上线",
        },
        {
            "kind": "timeline",
            "section": {
                "index": "02",
                "kicker": "注意力分配",
                "en": "Attention Timeline",
            },
            "steps": [
                {
                    "phase": "前期",
                    "en": "EARLY",
                    "title": "高注意力",
                    "text": "澄清意图与方案",
                    "level": 3,
                },
                {
                    "phase": "中间",
                    "en": "MIDDLE",
                    "title": "尽量交给 Agent",
                    "text": "执行、自测与迭代",
                    "level": 1,
                },
                {
                    "phase": "后期",
                    "en": "LATE",
                    "title": "少量注意力",
                    "text": "最终验收",
                    "level": 2,
                },
            ],
        },
        {
            "kind": "callouts",
            "items": [
                {
                    "title": "边界提示",
                    "en": "BOUNDARY NOTE",
                    "icon": "alert",
                    "tone": "accent",
                    "text": "不是每一步都要人批准，按风险分级。",
                    "note": (
                        "Anthropic 要求组织先划分风险等级并指定技术负责人；"
                        "风险分级不清时，审批可能流于形式或成为瓶颈。"
                    ),
                }
            ],
        },
        {
            "kind": "quotes",
            "section": {
                "index": "03",
                "kicker": "代表原话",
                "en": "Selected Quotes · 5",
            },
            "items": [
                {
                    "claim_id": "kol-addy-outer-verdict",
                    "text": (
                        "The model may write the line, but the Verdict is mine."
                    ),
                    "lang": "en",
                    "who": "Addy Osmani",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "Own the Outer Loop · Verdict definition",
                },
                {
                    "claim_id": "anthropic-human-accepts-spec",
                    "text": (
                        "A human team mate always makes this call, and accepting "
                        "the spec is what starts the plan mode play in Stage 3: "
                        "Build."
                    ),
                    "lang": "en",
                    "who": "Anthropic",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "The AI-Native SDLC Playbook · p. 16",
                },
                {
                    "claim_id": "kol-boris-human-ideas",
                    "text": (
                        "The thing that we haven’t really automated yet is "
                        "building new features, coming up with new ideas, and "
                        "that also happens to be the thing that’s the most fun "
                        "for me, and the thing that the model was the worst at. "
                        "So now that’s the way that engineers spend time."
                    ),
                    "lang": "en",
                    "who": "Boris Cherny",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "Lex Fridman Podcast #507 · 00:43:55",
                },
                {
                    "claim_id": "kuaishou-human-ai-division",
                    "text": (
                        "前期以高注意力做意图澄清与方案设计，"
                        "后期以少量注意力做最终验收，中间执行尽量交给AI。"
                    ),
                    "lang": "zh",
                    "who": "快手",
                    "tier": "二手",
                    "tier_kind": "secondary",
                    "source": "快手技术沙龙 · 编码快了，交付没快 · 李思分享段",
                    "note": "媒体报道 · 演讲者经验总结",
                },
                {
                    "claim_id": "kol-kent-propose-next-test",
                    "text": (
                        "I would look at the code & propose \"for the next test "
                        "add the keys in the reverse order\". Then I'd look at "
                        "the genie's work to see if it had done what I had "
                        "asked."
                    ),
                    "lang": "en",
                    "who": "Kent Beck",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "Augmented Coding · intruding on the design",
                    "note": "逐测试介入是为性能竞争的代价，普通任务未必需要如此细粒度。",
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
                    "需求、优先级和验收判断需要人拿主意",
                    "Agent 产出可检查的 PR、测试或证据",
                    "有独立评审与自动检查链做最终把关",
                ],
            },
            "failures": {
                "title": "失效信号",
                "en": "FAILURE SIGNALS",
                "items": [
                    "每一步都要人批准，人成为瓶颈",
                    "人对中间执行过度介入",
                    "验收只看自报，不核对真实产出",
                    "风险不分级，低风险也走重审批",
                ],
            },
        },
    ],
    "footer": {
        "left": "数据：ai-practice-matrix · 计数只反映当前已收集样本的覆盖情况，不是全行业统计",
        "right": "generated by diagram_kit",
    },
}
