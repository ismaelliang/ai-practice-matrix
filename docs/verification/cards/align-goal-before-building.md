# align-goal-before-building 方法卡回源核对日志

- 核对对象：`data/method_cards/align-goal-before-building.yaml`（渲染结果 `docs/method-cards/align-goal-before-building.md`）
- 卡内引用：11 个来源、15 条 claim、21 个 entry、4 个 shared point、15 个 comparison
- 核对日期：2026-12-24（URL 抓取时间约 2026-12-24T08:50Z–08:59Z）
- 代码基线：`main` / `db62f23`（PR-1、PR-2 已合入；PR-3 尚未合入，本卡为仓库数据中的第一张方法卡）
- 抓取工具：`curl -sS -L -A 'Mozilla/5.0 ... Chrome/124'`；PDF 用 `pypdf` 按页提取文本，HTML 用 `BeautifulSoup` 去掉脚本/样式后提取文本与标题标签；`poteto-pstack` 另取 `raw.githubusercontent.com` 的 README.md 交叉确认；`boris-cherny-lex-507` 核对带时间戳的访谈 transcript HTML。
- 比对方式：把原文与 claim quote 都做 Unicode 标点归一（弯引号/破折号/不间断空格）并压缩空白后做整句子串匹配，再人工核对 locator 所在标题/页码/时间点。

## 1. URL 实时状态（全部被引用来源）

| source_id | URL | HTTP | Content-Type | 下载字节 | 最终 URL |
|---|---|---:|---|---:|---|
| anthropic-sdlc-playbook | https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf | 200 | application/pdf | 1577031 | 同左 |
| cursor-agent-best-practices | https://cursor.com/blog/agent-best-practices | 200 | text/html; charset=utf-8 | 212656 | 同左 |
| openai-codex-usage | https://openai.com/business/learn/how-openai-uses-codex/ | 200 | text/html; charset=utf-8 | 510563 | 同左 |
| meta-forum-ai-native | https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/ | 200 | text/html; UTF-8 | 105445 | 同左 |
| google-gemini-code-assist | https://developers.googleblog.com/unleash-your-development-superpowers-refining-the-core-coding-experience/ | 200 | text/html; charset=utf-8 | 52670 | 同左 |
| addy-osmani-ai-coding-workflow | https://addyosmani.com/blog/ai-coding-workflow/ | 200 | text/html; UTF-8 | 217060 | 同左 |
| kent-beck-augmented-coding | https://newsletter.kentbeck.com/p/augmented-coding-beyond-the-vibes | 200 | text/html; charset=utf-8 | 210998 | 同左 |
| geoffrey-huntley-ralph | https://ghuntley.com/ralph | 200 | text/html; charset=utf-8 | 87100 | https://ghuntley.com/ralph/ |
| mitchell-hashimoto-ai-adoption | https://mitchellh.com/writing/my-ai-adoption-journey | 200 | text/html; charset=utf-8 | 64556 | 同左 |
| poteto-pstack | https://github.com/cursor/plugins/tree/main/pstack | 200 | text/html; charset=utf-8 | 311310 | 同左 |
| boris-cherny-lex-507 | https://lexfridman.com/boris-cherny-katelyn-lesse-transcript/ | 200 | text/html; UTF-8 | 348115 | 同左 |

全部被引用 URL 返回 200（满足 200–299）。`geoffrey-huntley-ralph` 的 URL 会 301 到带尾斜杠的地址，`curl -L` 最终 200。

## 2. 逐 claim 回源结果（15 条被引用 claim）

结论均为“匹配”：quote 逐字存在于抓取内容，locator 指向的位置可确认。

| claim_id | source_id | quote 匹配 | locator 核对细节 | 结论 |
|---|---|---|---|---|
| anthropic-intent-artifact | anthropic-sdlc-playbook | 是（PDF 第 11 页） | 第 11 页页眉 “STAGE 1 · PLAN / Capture as intent.md”；引文在 “AI-NATIVE” 栏内 | 匹配 |
| anthropic-plan-mode-default | anthropic-sdlc-playbook | 是（PDF 第 19 页） | 第 19 页页眉 “STAGE 3 · BUILD / Claude Code plan mode as the default starting point”；引文是该节首段 | 匹配 |
| cursor-plan-before-coding | cursor-agent-best-practices | 是 | `h2` “Start with plans” 下首段 | 匹配 |
| cursor-plan-mode-review | cursor-agent-best-practices | 是 | “Start with plans” 节的 `h3` “Using Plan Mode” 小节，位于 “Plans open as Markdown files...” 段 | 匹配 |
| cursor-specific-prompts | cursor-agent-best-practices | 是 | `h2` “Developing your workflow” 下 “They write specific prompts.” 段 | 匹配 |
| openai-ask-mode-plan | openai-codex-usage | 是 | 页面 “Best practices / Start with Ask Mode” 小节首句与第二句 | 匹配 |
| openai-well-scoped-tasks | openai-codex-usage | 是 | 同一 “Best practices / Start with Ask Mode” 小节，紧接上一条之后 | 匹配 |
| meta-forum-ai-native-planning-spec | meta-forum-ai-native | 是 | `h2` “From Human-In-The-Loop to Human-On-The-Loop” 下 “Planning as technical specification:” 段 | 匹配 |
| google-gemini-code-assist-plan-approval | google-gemini-code-assist | 是 | 功能列表条目 “Agent Mode with Auto Approve” 下首句（同段还有 Auto Approve 说明，但 quote 只取首句，卡内条目也只复述 quote 内容） | 匹配 |
| kol-addy-workflow-spec-first | addy-osmani-ai-coding-workflow | 是 | `h2` “Start with a clear plan (specs before code)” 下 “For a new project...” 段 | 匹配 |
| kol-kent-plan-md-go | kent-beck-augmented-coding | 是 | `h2` “Appendix 1: System Prompt” 下首段 | 匹配 |
| kol-huntley-spec-conversation | geoffrey-huntley-ralph | 是 | `h2` “first some fundamentals” 节内 “Specs are formed...” 段（位于下一个 `h2` “one item per loop” 之前） | 匹配 |
| kol-mitchell-small-tasks | mitchell-hashimoto-ai-adoption | 是 | “Step 2: Reproduce Your Own Work” 节内 “Break down sessions...” 段 | 匹配 |
| kol-poteto-pstack-align-goal | poteto-pstack | 是 | GitHub 页面含 README；另取 `raw.githubusercontent.com/cursor/plugins/main/pstack/README.md`（HTTP 200），`## why are there no planning skills?` 节第 271–273 行含原文 | 匹配 |
| kol-boris-no-planning-limit | boris-cherny-lex-507 | 是 | transcript 中 Boris Cherny 发言轮次时间戳 `(00:24:16)`，该轮文字即引文（上一轮为 Lex 00:24:14，下一轮 00:24:48） | 匹配 |

被引用 claim 没有“不匹配”或“剔除”项。

## 3. 未纳入本卡的 claim 及原因（未修改 claims 数据）

本方法的 27 条 claim 中，15 条进入卡片；以下 12 条未引用。所有未引用 claim 均保持 `data/claims/` 原样。

| claim_id | 状态 | 未纳入原因 |
|---|---|---|
| google-cloud-code-samples-specific-prompts | 已抓取并核对 quote 与 locator，匹配 | 与 `cursor-specific-prompts` 的“写具体提示”重叠；本次不纳入以控制卡片来源数量 |
| google-cloud-code-samples-decompose | 已抓取并核对 quote 与 locator，匹配 | 与任务拆分/范围类条目重叠；本次不纳入 |
| kol-simon-production-instructions | 已抓取并核对 quote 与 locator，匹配 | 讲生产代码的详细指令风格，与 prompt/范围条目重叠；本次不纳入 |
| lingma-ai-programmer-understand-and-split | 未抓取 | 产品能力演示文章，未提供具体模板或人工检查步骤，未选为操作来源 |
| qoder-quest-breakdown | 未抓取 | 产品文档描述自动拆解能力，未提供人工对齐目标的具体做法，未选 |
| tencent-identify-right-problem | 未抓取 | 高管战略判断，不是操作步骤，未选 |
| kuaishou-goal-driven-agent | 未抓取 | 媒体转述的沙龙经验，“目标驱动”只给方向，未选 |
| iqiyi-analysis-acceptance-cases | 未抓取 | 第三方转载，验收 Case 提及未展开为模板/检查，未选 |
| testmate-specified-input | 未抓取 | 第三方总结，主题是回归测试的规格化输入，与方法卡主线相邻但未选 |
| kol-matt-pocock-plan-first | 未抓取（视频时间点未确认） | 来源是 YouTube 视频，locator 为 `00:50–00:55`；本次未取得可信 transcript 来确认引文与时间点，按规则不纳入卡片。后续若需要，应补抓 transcript 后再核对 |
| kol-ng-snowflake-planner | 未抓取 | 描述 agent 内部自动 planner，不是人先对齐目标的做法，未选 |
| kol-ng-loops-spec-evals | 未抓取 | 规格 + evals 的自治循环，更贴近 verify-inside-loop 卡，未选 |

## 4. 卡片结构与校验检查

- `python3 -m matrix validate --data data` → `OK: 29 sources, 186 claims, 11 methods`
- `python3 -m matrix cards validate --data data` → `OK: 1 cards, 21 entries, 11 sources, 15 comparisons`
- `python3 -m matrix cards build --data data` → `已生成 1 张方法卡到 docs/method-cards`
- `python3 -m matrix cards build --check --data data` → `OK: 1 张方法卡与当前数据一致`
- `python3 -m pytest -q` → 全绿（见 PR 验证记录）
- 每个 entry / shared_point / comparison 都绑定属于 `align-goal-before-building` 的 `quote_kind: direct` claim，且 quote 与 locator 非空；无【推断】条目。

## 5. 性能实测（5 次取中位数）

探针：在仓库根目录对当前 `data` 运行命令 5 次（Python `time.perf_counter` 包住子进程，含解释器与 PyYAML 加载开销），记录毫秒。

| 命令 | 阶段 | 5 次耗时（ms） | 中位数（ms） | 失败线 | 结论 |
|---|---|---|---:|---|---|
| `python3 -m matrix cards validate --data data` | 改动前 trunk（db62f23，0 张卡） | 137.28, 120.71, 189.09, 116.38, 102.01 | 120.71 | > 500 或 > 2×120.71 = 241.42 | — |
| `python3 -m matrix cards validate --data data` | 改动后（1 张卡） | 109.11, 111.54, 118.62, 111.78, 117.90 | 111.78 | 同上 | 通过（0.93× trunk） |
| `python3 -m matrix cards build --check --data data` | 改动前 trunk（0 张卡） | 110.00, 111.27, 113.86, 112.39, 105.87 | 111.27 | > 500 或 > 2×111.27 = 222.54 | — |
| `python3 -m matrix cards build --check --data data` | 改动后（1 张卡） | 107.07, 122.65, 111.74, 134.10, 96.04 | 111.74 | 同上 | 通过（1.00× trunk） |
| 两条命令串联合计 | 改动后（1 张卡） | 241.73, 237.46, 216.65, 223.82, 234.46 | 234.46 | > 500（仅参考） | 通过 |

说明：计划要求基线在 PR-3 合入后的 main 上先测；本次 PR-3 尚未合入，trunk 基线（0 张卡）是较低的下界。改动后中位数仍远低于 500 ms，且不高于 trunk 中位数的 2 倍（两条单命令分别约 0.93× 与 1.00×）。

## 6. 未证明与限制

- 回源只证明 2026-12-24 抓取时页面/PDF/transcript 可访问，且引文出现在 locator 指向位置；来源后续更新或版式变化不在此保证内。
- 视频/音频类来源除 `boris-cherny-lex-507` 的带时间戳 transcript 外未纳入；`kol-matt-pocock-plan-first` 因时间点未确认未纳入。
- 卡片状态为 `draft`，只整理原文支撑的做法；nstack 候选是待验证的接入草案，未声称已在 nstack fork 落地或经过 trial。
- 证据等级差异（first-party / company-official / product）已按 `data/sources/` 原样渲染与对比，未重新评级。
