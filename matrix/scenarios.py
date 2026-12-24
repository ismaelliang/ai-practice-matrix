"""Provisional scenario taxonomy derived from ``Claim.applies_when``.

Scenario is not a data field. The rules below are the provisional taxonomy
agreed for the prototype views: each rule carries Chinese keyword patterns in
priority order. A claim takes the first matching pattern of each rule it
matches, up to :data:`MAX_TAGS_PER_CLAIM` tags. A claim that matches no rule
stays untagged. The owner still needs to validate the taxonomy before it can
become stored data.
"""

import re
from typing import Dict, List, Tuple

MAX_TAGS_PER_CLAIM = 2

PROVISIONAL_NOTE = (
    "场景维度不是数据中的字段。它是临时分类，由每条主张的 applies_when 按关键词规则"
    "打最多 2 个标签生成，待负责人确认。"
)

SCENARIO_RULES: Tuple[Dict[str, object], ...] = (
    {
        "key": "new-project-0to1",
        "label": "新项目 0 到 1",
        "description": "从零搭建或启动新项目时适用",
        "patterns": (
            r"0\s*到\s*1", r"新项目", r"新产品", r"个人应用", r"原型", r"从零",
            r"启动.{0,8}项目",
        ),
    },
    {
        "key": "migration-batch",
        "label": "迁移重构与批量改造",
        "description": "代码迁移、重构、依赖升级或批量处理时适用",
        "patterns": (
            r"迁移", r"重构", r"现代化", r"批量", r"大规模", r"依赖升级|版本升级",
            r"复制到其他平台", r"跨端", r"多端", r"跨多个平台",
        ),
    },
    {
        "key": "parallel-autonomy",
        "label": "多 Agent 并行与长时自治",
        "description": "多个 Agent 并行分工或长时间自治运行时适用",
        "patterns": (
            r"并行", r"多\s*Agent", r"子代理", r"worker", r"fan-?out", r"长时间",
            r"长时", r"自治", r"后台", r"自主执行", r"自动分派", r"同时运行",
            r"多阶段", r"编排", r"循环", r"自动迭代", r"多个\s*Agent",
        ),
    },
    {
        "key": "agent-workflow-setup",
        "label": "搭建与配置 Agent 工作流",
        "description": "设计、配置或维护 Agent 系统本身时适用",
        "patterns": (
            r"设计\s*agent", r"编写\s*agent", r"为\s*agent\s*配置", r"设置\s*LLM",
            r"设置\s*agent", r"监控中间产出", r"配置项目工具", r"生成可重复执行的验证技能",
            r"维护\s*AI\s*上下文文件", r"复用团队技能", r"提示与资源约束", r"生成或维护",
            r"harness", r"agents\.md", r"重复犯同类错误", r"agent\s*循环",
        ),
    },
    {
        "key": "outcome-metrics",
        "label": "团队度量与采用评估",
        "description": "评估 AI 成效、制定指标或决定采用范围时适用",
        "patterns": (
            r"评估", r"指标", r"度量", r"成效", r"收益", r"采用", r"生产力",
            r"投入产出", r"成本", r"节省", r"完成标准", r"是否有效", r"引入\s*AI",
            r"何时引入", r"推动\s*AI", r"能力组合", r"退步|盲评", r"比较.{0,8}方案",
        ),
    },
    {
        "key": "review-production",
        "label": "代码审查与合入生产",
        "description": "代码审查、方案批准或合入生产时适用",
        "patterns": (
            r"审查", r"评审", r"合入", r"上线", r"生产(?!力)", r"进入生产", r"进入依赖",
            r"PR\b", r"diff", r"误报", r"批准", r"采纳", r"产品方向",
            r"产品取舍", r"工程师决策", r"高风险", r"难以回滚",
        ),
    },
    {
        "key": "verify-testing",
        "label": "测试与构建验证",
        "description": "有测试、构建、界面或真机可观察结果时适用",
        "patterns": (
            r"测试(?!智能体)", r"构建(?!的)", r"验证", r"检查(?!规则)", r"可观察", r"真机", r"回归",
            r"断言", r"lint", r"编译", r"类型检查", r"运行功能", r"真实环境", r"真实设备",
            r"运行.{0,4}代码", r"真实产物", r"接受任何模型生成的代码", r"契约清晰",
            r"界面.{0,8}(?:结果|改动|检查|匹配|设计稿|验证|测试)", r"可观察的界面",
        ),
    },
    {
        "key": "context-codebase",
        "label": "不熟悉的代码库与上下文",
        "description": "Agent 缺少项目约定、代码库结构或领域上下文时适用",
        "patterns": (
            r"上下文", r"代码库", r"不熟悉", r"约定", r"规范", r"知识", r"仓库", r"文档",
            r"记忆", r"风格", r"前人", r"子系统", r"跨模块", r"内部资料",
            r"既有做法", r"模板", r"约束内执行", r"项目背景", r"历史",
        ),
    },
    {
        "key": "complex-change-planning",
        "label": "复杂改动与新功能规划",
        "description": "跨文件、多步骤的复杂改动或新功能需要规划时适用",
        "patterns": (
            r"跨(?:多个)?文件", r"多文件", r"多步骤", r"大任务", r"复杂", r"新功能",
            r"需求", r"计划", r"规划", r"规格", r"意图", r"范围", r"拆",
            r"方案(?:需要明确|确认|评审|调整|判断|取舍|审批)", r"提出方案", r"做方案",
            r"架构方案", r"实现方案", r"设计方案",
            r"非平凡", r"开发任务", r"改动", r"边界条件", r"设计敏感", r"完整功能|整份文件",
        ),
    },
)

_COMPILED_RULES = tuple(
    (rule, tuple(re.compile(pattern, re.I) for pattern in rule["patterns"]))
    for rule in SCENARIO_RULES
)

RULE_ORDER = {rule["key"]: index for index, rule in enumerate(SCENARIO_RULES)}


def tag_applies_when(applies_when: str) -> List[Dict[str, str]]:
    """Return up to ``MAX_TAGS_PER_CLAIM`` provisional scenario tags.

    Each tag is ``{"id": rule_key, "matched": pattern_source}``. The result
    follows rule priority and is deterministic for the same input text.
    """
    text = applies_when or ""
    tags = []
    for rule, regexes in _COMPILED_RULES:
        for regex in regexes:
            if regex.search(text):
                tags.append({"id": rule["key"], "matched": regex.pattern})
                break
        if len(tags) == MAX_TAGS_PER_CLAIM:
            break
    return tags
