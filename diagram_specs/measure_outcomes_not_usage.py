"""Spec for the measure-outcomes-not-usage single-method sheet.

Numbers and quote texts are verified against data/methods.yaml,
data/claims/*.yaml, data/sources/*.yaml and matrix.derive.
"""

SPEC = {
    "slug": "measure-outcomes-not-usage",
    "document_title": "measure-outcomes-not-usage · AI 实践矩阵",
    "header": {
        "eyebrow": "Method 05 / 06",
        "top_note": "AI 实践矩阵 · 单方法图解",
        "slug": "measure-outcomes-not-usage",
        "title_zh": "看交付结果，不追使用量",
        "stats": [
            {"value": "15", "label": "来源"},
            {"value": "19", "label": "主张"},
            {"value": "4", "label": "类来源全覆盖"},
            {"value": "12", "label": "一手证据"},
        ],
        "mix": {
            "label": "证据构成",
            "summary": "一手 12 · 官方 3 · 二手 4",
            "segments": [
                {"tone": "accent", "count": 12},
                {"tone": "muted", "count": 3},
                {"tone": "neutral", "count": 4},
            ],
        },
    },
    "problem_method": {
        "problem": {
            "kicker": "共同问题",
            "text": "团队把使用量误当成实际收益。",
        },
        "method": {
            "kicker": "归并方法",
            "text": (
                "看交付结果，不追使用量本身：结合质量、交付和业务影响判断是否有效。"
            ),
        },
    },
    "sections": [
        {
            "kind": "compare",
            "section": {
                "index": "01",
                "kicker": "过程用量 vs 交付结果",
                "en": "USAGE vs OUTCOMES",
            },
            "columns": [
                {
                    "title": "别把过程用量当结果",
                    "en": "USAGE IS NOT OUTCOME",
                    "tone": "muted",
                    "icon": "x",
                    "items": [
                        "token 消耗",
                        "代码行数",
                        "生成次数",
                        "调用量",
                        "只看编码耗时",
                    ],
                },
                {
                    "title": "看交付结果",
                    "en": "DELIVERED OUTCOMES",
                    "tone": "accent",
                    "icon": "check",
                    "items": [
                        "能运行的系统",
                        "通过测试与评审的改动",
                        "更少缺陷或事故",
                        "端到端交付周期",
                        "业务影响",
                    ],
                },
            ],
        },
        {
            "kind": "callouts",
            "section": {"index": "02", "kicker": "陷阱", "en": "THE TRAP"},
            "columns": 1,
            "items": [
                {
                    "claim_id": "tencent-codebuddy-self-reported-efficiency",
                    "title": "把公司自报的使用量当成结果",
                    "en": "SELF-REPORTED USAGE ≠ OUTCOME",
                    "icon": "alert",
                    "tone": "warn",
                    "text": (
                        "腾讯自报：「CodeBuddy 帮助重塑了腾讯的软件开发流程，支持了超过 "
                        "95% 的腾讯工程师，并把整体编码时间减少了 40%。」这是使用覆盖率与 "
                        "编码时间，不是交付结果。"
                    ),
                    "note": (
                        "公司自报，未经独立验证；指标是使用覆盖率与编码时间，不是端到端 "
                        "交付周期、缺陷率或业务结果，不能直接当作方法有效性的证据。"
                    ),
                },
            ],
        },
        {
            "kind": "panel",
            "section": {
                "index": "03",
                "kicker": "怎么量",
                "en": "HOW TO MEASURE",
            },
            "columns": 2,
            "items": [
                {
                    "claim_id": "anthropic-outcome-metrics",
                    "title": "PR 历史与事故跟踪",
                    "meta": "Anthropic · 一手",
                    "lang": "zh",
                    "text": (
                        "合并前发现并修复的缺陷与漏洞数量，对照逃逸到生产环境的缺陷与"
                        "漏洞数量，数据来自 PR 历史和事故跟踪系统。"
                    ),
                },
                {
                    "claim_id": "iqiyi-blind-switch-evaluation",
                    "title": "盲评",
                    "meta": "爱奇艺 · 二手",
                    "lang": "zh",
                    "text": (
                        "平台隐去双方配置名称，由负责人按同一套验收项盲评对比，确认代码"
                        "规范和边界处理没有退步，才正式切换上线。"
                    ),
                },
                {
                    "claim_id": "bitsai-cr-outdated-rate",
                    "title": "开发者是否真的修改被标记代码",
                    "meta": "字节跳动 · 一手",
                    "lang": "zh",
                    "text": (
                        "为解决这些局限，尤其是衡量开发者对评审意见的响应，我们引入"
                        "“Outdated Rate”指标，统计被 BitsAI-CR 标记后代码行被修改的比例。"
                    ),
                },
                {
                    "claim_id": "kuaishou-end-to-end-not-improved",
                    "title": "端到端交付周期",
                    "meta": "快手 · 二手 · Anthropic · 一手",
                    "lang": "zh",
                    "text": (
                        "编码耗时明显下降，但端到端交付周期却没有同比改善，编码省下来的"
                        "时间，被验证和交接环节重新吃掉了。"
                    ),
                    "note": "同时看 DORA 等端到端指标（Anthropic）。",
                },
            ],
        },
        {
            "kind": "quotes",
            "section": {
                "index": "04",
                "kicker": "代表原话",
                "en": "SELECTED QUOTES · 5",
            },
            "items": [
                {
                    "claim_id": "meta-forum-ai-native-outcomes",
                    "text": (
                        "That experiment needed a definition of success, and ours "
                        "wasn’t code volume. We measured verified, production-ready "
                        "outcomes — changes that build, pass tests, and survive "
                        "review."
                    ),
                    "lang": "en",
                    "who": "Meta",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "How Meta Built Forum With AI-Native Engineering · 引言",
                },
                {
                    "claim_id": "amazon-genai-dev-workflows-lines-of-code",
                    "text": (
                        "This mental model has led organizations to chase simplified "
                        "metrics like lines of code or story points, missing the true "
                        "nature of software development as knowledge work."
                    ),
                    "lang": "en",
                    "who": "Amazon",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": (
                        "How generative AI is transforming developer workflows at "
                        "Amazon · The Productivity Paradox"
                    ),
                },
                {
                    "claim_id": "kuaishou-end-to-end-not-improved",
                    "text": (
                        "编码耗时明显下降，但端到端交付周期却没有同比改善，编码省下来的"
                        "时间，被验证和交接环节重新吃掉了。"
                    ),
                    "lang": "zh",
                    "who": "快手",
                    "tier": "二手",
                    "tier_kind": "secondary",
                    "source": "快手技术沙龙探讨大前端 AI 交付实践 · 编码快了，交付没快",
                },
                {
                    "claim_id": "kol-poteto-pstack-outcomes",
                    "text": (
                        "throughput without quality is not a goal i aspire to. if "
                        "you want to go fast, go deep first."
                    ),
                    "lang": "en",
                    "who": "Poteto",
                    "tier": "一手",
                    "tier_kind": "first",
                    "source": "pstack · README",
                },
                {
                    "claim_id": "tencent-codebuddy-self-reported-efficiency",
                    "text": (
                        "CodeBuddy has helped reshape Tencent’s software "
                        "development workflow, supporting more than 95% of Tencent "
                        "engineers and reducing overall coding time by 40%."
                    ),
                    "lang": "en",
                    "who": "腾讯",
                    "tier": "官方",
                    "tier_kind": "official",
                    "source": "Tencent Cloud Debuts Productivity Agent Suite",
                    "note": "公司自报，未经独立验证。",
                    "wide": True,
                },
            ],
        },
        {
            "kind": "limits",
            "section": {
                "index": "05",
                "kicker": "适用边界",
                "en": "LIMITS & SIGNALS",
            },
            "conditions": {
                "title": "适用条件",
                "en": "WHEN IT WORKS",
                "items": [
                    "能定义可观察的交付结果与质量门槛",
                    "有 PR 历史、事故跟踪与端到端周期数据",
                    "愿意用对照、盲评或周期观察替代用量自报",
                ],
            },
            "failures": {
                "title": "失效信号",
                "en": "FAILURE SIGNALS",
                "items": [
                    "把 token、代码行数、生成次数当收益",
                    "只看编码时间，不看端到端周期",
                    "把公司自报使用覆盖率当效果证明",
                    "没有基线与独立验证",
                ],
            },
        },
    ],
    "footer": {
        "left": "数据：ai-practice-matrix · 计数只反映当前已收集样本的覆盖情况，不是全行业统计",
        "right": "generated by diagram_kit",
    },
}
