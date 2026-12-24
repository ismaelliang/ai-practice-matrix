"""Spec for the verify-inside-loop single-method sheet.

Content and numbers are verified against data/methods.yaml, data/claims/*.yaml
and MATRIX.md by tests/test_diagram_kit.py. Flow geometry sits on the 8px
rhythm used by diagram_kit/tokens.py and fits the 1440px content width.
"""

SPEC = {
    "slug": "verify-inside-loop",
    "document_title": "verify-inside-loop · AI 实践矩阵",
    "header": {
        "eyebrow": "Method 01 / 06",
        "eyebrow_note": "覆盖第一",
        "top_note": "AI 实践矩阵 · 单方法图解",
        "slug": "verify-inside-loop",
        "title_zh": "让代理在循环里自测并修正",
        "stats": [
            {"value": "23", "label": "来源"},
            {"value": "31", "label": "主张"},
            {"value": "4", "label": "类来源全覆盖"},
            {"value": "23", "label": "一手证据", "tag": "6 条中覆盖第一"},
        ],
        "mix": {
            "label": "证据构成",
            "summary": "一手 23 · 产品 5 · 二手 3",
            "segments": [
                {"tone": "accent", "count": 23},
                {"tone": "secondary", "count": 5},
                {"tone": "neutral", "count": 3},
            ],
        },
    },
    "problem_method": {
        "problem": {
            "kicker": "共同问题",
            "text": "生成结果无法确认是否真的可用。",
        },
        "method": {
            "kicker": "归并方法",
            "text": (
                "让代理在循环里自测并修正：跑测试、构建、浏览器或其他可观察检查，"
                "再交给人审。"
            ),
        },
    },
    "flow": {
        "section": {"index": "01", "kicker": "验证闭环", "en": "The Verify Loop"},
        "layout": {
            "width": 1440,
            "height": 480,
            "main_y": 176,
            "arrow_gap": 8,
            "arrow_head": 8,
            "loop_x": 536,
            "nodes": {
                "agent": {"left": 16, "top": 112, "width": 256, "height": 128},
                "run": {"left": 344, "top": 56, "width": 384, "height": 240},
                "review": {"left": 1040, "top": 112, "width": 384, "height": 128},
                "fix": {"left": 720, "top": 352, "width": 320, "height": 112},
            },
            "diamond": {"cx": 880, "cy": 176, "radius": 80},
            "labels": {
                "yes": {"left": 976, "top": 144},
                "no": {"left": 896, "top": 272},
                "back": {"left": 552, "top": 360},
            },
        },
        "nodes": [
            {"kind": "agent", "slot": "agent", "step": "1", "title": "Agent 写代码"},
            {
                "kind": "run",
                "slot": "run",
                "step": "2",
                "title": "运行验证",
                "en": "RUN & CHECK",
                "rows": ["测试", "构建", "浏览器截图"],
            },
            {
                "kind": "review",
                "slot": "review",
                "step": "3",
                "title": "人审阅或合并",
                "subtitle": "人做最终验收",
            },
            {"kind": "fix", "slot": "fix", "step": "4", "title": "自己修复"},
        ],
        "diamond": {"label": "通过？"},
        "labels": [
            {"slot": "yes", "text": "是"},
            {"slot": "no", "text": "否"},
            {"slot": "back", "text": "回到运行验证"},
        ],
        "note": {
            "title": "独立检查",
            "text": "完成与否由独立检查决定，不采信模型自报。",
        },
        "legend": [
            {"kind": "person", "label": "人 / 审阅"},
            {"kind": "agent", "label": "Agent"},
            {"kind": "flow", "label": "主流程"},
            {"kind": "loop", "label": "失败回环"},
            {"kind": "diamond", "label": "判定"},
        ],
    },
    "quotes": {
        "section": {
            "index": "02",
            "kicker": "代表原话",
            "en": "Selected Quotes · 5",
        },
        "items": [
            {
                "claim_id": "cursor-iterate-tests",
                "text": (
                    "Agents perform best when they have a clear target to iterate "
                    "against. Tests allow the agent to make changes, evaluate results, "
                    "and incrementally improve until it succeeds."
                ),
                "lang": "en",
                "who": "Cursor",
                "tier": "产品",
                "tier_kind": "product",
                "source": "Best practices for coding with agents · cursor.com/blog",
            },
            {
                "claim_id": "anthropic-feedback-loop",
                "text": (
                    "Always give Claude a way to verify its own work, whether tests, "
                    "a build, or a screenshot diff."
                ),
                "lang": "en",
                "who": "Anthropic",
                "tier": "一手",
                "tier_kind": "first",
                "source": "The AI-Native SDLC Playbook · p. 31",
            },
            {
                "claim_id": "kol-addy-workflow-test-loop",
                "text": (
                    "This kind of tight feedback loop (write code → run tests → fix) "
                    "is something AI excels at as long as the tests exist."
                ),
                "lang": "en",
                "who": "Addy Osmani",
                "tier": "一手",
                "tier_kind": "first",
                "source": "My LLM coding workflow going into 2026",
            },
            {
                "claim_id": "meta-forum-ai-native-verification-bar",
                "text": "编译通过不是终点——只有自动化测试和视觉检查都通过，任务才算完成。",
                "lang": "zh",
                "who": "Meta Forum",
                "tier": "一手",
                "tier_kind": "first",
                "source": "How Meta Built Forum With AI-Native Engineering · 译文",
            },
            {
                "claim_id": "kol-poteto-pstack-verify",
                "text": "验证每个产出都要直接检查真实产物：运行功能、读取真实值、检查 diff。",
                "lang": "zh",
                "who": "Poteto",
                "tier": "一手",
                "tier_kind": "first",
                "source": "pstack · principle-prove-it-works · 译文",
                "wide": True,
            },
        ],
    },
    "limits": {
        "section": {"index": "03", "kicker": "适用边界", "en": "Limits & Signals"},
        "conditions": {
            "title": "适用条件",
            "en": "WHEN IT WORKS",
            "items": [
                "测试和构建能用一条命令在本地跑",
                "成功标准可写成测试、断言或截图对比",
                "界面任务有浏览器或截图工具",
            ],
        },
        "failures": {
            "title": "失效信号",
            "en": "FAILURE SIGNALS",
            "items": [
                "没有测试时 Agent 直接说“都很好”",
                "禁用或删除测试是作弊信号",
                "检查链太慢会拖垮循环",
                "测试本身不可信时只是假信心",
            ],
        },
    },
    "footer": {
        "left": "数据：ai-practice-matrix · 计数只反映当前已收集样本的覆盖情况，不是全行业统计",
        "right": "generated by diagram_kit",
    },
}
