---
title: AI 实践矩阵 · MarkBrief 简报
markmap:
  initialExpandLevel: 2
  maxWidth: 680
  spacingHorizontal: 64
  colorFreezeLevel: 2
  color: ['#0891b2', '#e11d48', '#d97706', '#059669', '#7c3aed', '#db2777', '#2563eb', '#0d9488', '#65a30d', '#ea580c']
---

# AI 实践矩阵

## 怎么读

- 每个方法一行：总览对比里每个方法占一行，下面各有一节展开；当前共 11 个方法、29 个来源、186 条主张。
- 四类来源：ai-vendor、kol、global-company、china-company。
- 证据分级：first-party、company-official、product、secondary；product 只说明产品能做什么，不证明团队实际怎么做。
- 点图看大图：点击导图中的图片可打开原始 PNG。
- 配图范围：总览图覆盖全部 11 个方法；初始六项各有单方法图，新增五项的方法图待补。
- 计数口径：只反映已收集样本的覆盖情况，不是全行业统计。

## 总览对比

| 排名 | 方法 | 来源 | 主张 | 证据构成 |
|---|---|---|---|---|
| 1 | verify-inside-loop · 在循环里自测并修正 | 23 | 31 | first-party 23 · product 5 · secondary 3 |
| 2 | align-goal-before-building · 先对齐目标再动手 | 22 | 27 | first-party 15 · company-official 3 · product 6 · secondary 3 |
| 3 | human-owns-direction · 人把握方向，Agent 承担执行 | 22 | 30 | first-party 18 · company-official 4 · product 5 · secondary 3 |
| 4 | provide-project-context · 给够用且可维护的上下文 | 21 | 28 | first-party 14 · company-official 3 · product 8 · secondary 3 |
| 5 | measure-outcomes-not-usage · 看交付结果，不追使用量 | 15 | 19 | first-party 12 · company-official 3 · secondary 4 |
| 6 | parallelize-after-boundaries · 在任务可拆、结果可验后再并行 | 14 | 17 | first-party 12 · product 3 · secondary 2 |
| 7 | encode-lessons-in-guardrails · 把教训固化进规则与护栏 | 8 | 8 | first-party 6 · product 1 · secondary 1 |
| 8 | cross-model-review · 让第二个独立模型审查 | 6 | 6 | first-party 6 |
| 9 | context-economy · 主动管理上下文预算 | 9 | 9 | first-party 7 · product 2 |
| 10 | small-verifiable-increments · 一次只做一个可验证的小步 | 7 | 7 | first-party 6 · product 1 |
| 11 | sample-multiple-and-select · 并行采样多个候选再择优 | 4 | 4 | first-party 2 · company-official 1 · product 1 |

## 总览图

![AI 实践矩阵总览图（11 个方法）](diagrams/matrix-overview.png)

## 1. verify-inside-loop · 在循环里自测并修正

### 核心

- 共同问题：生成结果无法确认是否真的可用。
- 归并方法：让代理在循环里自测并修正：跑测试、构建、浏览器或其他可观察检查，再交给人审。

### 方法图

![verify-inside-loop 方法图](diagrams/verify-inside-loop.png)

### 覆盖与证据

- 来源 23 · 类别 4 · 主张 31
- 证据构成：first-party 23 · product 5 · secondary 3
- 看点：来源数与主张数都是 11 项最高，一手证据 23 条。

### 代表说法

| 来源 | 类别 | 证据 | 摘录 |
|---|---|---|---|
| [anthropic-sdlc-playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf) | ai-vendor | first-party | 始终给 Claude 一种验证自己工作的方式，不管是测试、构建还是截图对比。 |
| [poteto-pstack](https://github.com/cursor/plugins/tree/main/pstack) | kol | first-party | 验证每个产出都要直接检查真实产物：运行功能、读取真实值、检查 diff。 |
| [meta-forum-ai-native](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/) | global-company | first-party | 编译通过不是终点——只有自动化测试和视觉检查都通过，任务才算完成。 |
| [kuaishou-ai-delivery-salon](https://www.lukeji.com.cn/news/zx/66751.html) | china-company | secondary | 再驱动两台真机逐条对比，发现不一致就回到代码里修改、复跑 |
| [google-cloud-code-samples](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale) | global-company | first-party | 生成的代码由校验子系统评估：混合使用“模型作为评审”和确定性工具（如 linter） |

### 适用条件

- 任务有能在本地运行的测试、构建，或有可观察的界面结果。
- 成功标准能写成测试、断言、类型检查或截图对比。
- 改动需要在真机或接近真实环境中验收。
- 准备先让 Agent 自测并修正，再交人审。

### 代价与反例

- 测试和构建要能用一条命令在本地运行；界面任务还需要浏览器或截图工具。
- 没有测试时 Agent 可能直接假设“都很好”；需要先定义可信的测试与预期结果。
- 独立检查必须可信；Meta 承认验证是最难的部分，最终仍需工程师签字确认。
- 反压或检查链太慢会拖垮循环；禁用或删除测试是作弊信号。

### 可执行方法卡

- 完整方法卡：[verify-inside-loop 方法卡](docs/method-cards/verify-inside-loop.md)
- 先陈述目标并把它变得可量化，让 agent 不用追问就能检查工作，例如 "All tests in test_status.py pass"、"the screenshot matches the attached mock" 或 "the endpoint returns 200 with the new field"。（claim `anthropic-quantifiable-target`）
- 把测试当作清晰目标：让 agent 做出改动、评估结果，并逐步改进直到成功。（claim `cursor-iterate-tests`）
- 把完成标准定在验证上：自动化测试和视觉检查都通过，任务才算完成；让 agent 在工程师看到之前先检查自己的工作。（claim `meta-forum-ai-native-verification-bar`）
- 把工具链包进可重复循环：investigate → implement → verify → repeat；由独立检查而不是模型自报决定工作何时完成。（claim `kol-addy-outer-independent-check`）

## 2. align-goal-before-building · 先对齐目标再动手

### 核心

- 共同问题：Agent 不清楚要做什么，容易直接写偏。
- 归并方法：先对齐目标再动手：写清意图、规格、边界和验收条件；大任务先拆阶段或出计划。

### 方法图

![align-goal-before-building 方法图](diagrams/align-goal-before-building.png)

### 覆盖与证据

- 来源 22 · 类别 4 · 主张 27
- 证据构成：first-party 15 · company-official 3 · product 6 · secondary 3
- 看点：KOL 10 条与 AI 厂商 7 条贡献最多主张，四类来源齐全。

### 代表说法

| 来源 | 类别 | 证据 | 摘录 |
|---|---|---|---|
| [openai-codex-usage](https://openai.com/business/learn/how-openai-uses-codex/) | ai-vendor | company-official | 对于较大的改动，先在 Ask 模式里让 Codex 给出实施计划 |
| [anthropic-sdlc-playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf) | ai-vendor | first-party | 提出者与 Claude 一起头脑风暴，把结果写成 intent.md，一份用提出者自己的话写的准规格文档。 |
| [matt-pocock-workflow](https://www.youtube.com/watch?v=kZ-zzHVUrO4) | kol | first-party | 每当我开始一件大工作时，我总会想着先做一份计划。 |
| [tencent-codebuddy](https://www.tencent.com/en-us/articles/2202350.html) | china-company | company-official | 姚顺雨表示，AI 正进入新阶段，重点正从寻找正确的方法转向确定要解决的正确问题。 |
| [google-cloud-code-samples](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale) | global-company | first-party | 提示要具体，把隐含要求明确说出来。 |

### 适用条件

- 改动跨文件、范围较大，或 Agent 容易一开始就写偏。
- 需求来自业务方或产品方，需要先澄清目标、边界与验收条件。
- 大任务可以拆成范围明确、能逐步检查的小步。
- 长会话自主执行容易偏离目标。

### 代价与反例

- Boris Cherny 的反例：他说“我不和 Claude 做规划，只是宽泛地告诉它要做什么”，过去详细的前置规格“现在这些都没了”。
- 他能这样做依赖强模型和自动审查、安全/隐私扫描、另一 Claude 批准等检查链；缺这类系统的团队不能直接照搬。
- Poteto 也说“我不信规划。最好的规格就是代码”；熟悉的小改动直接交给 Agent 可能更快。
- 规格写错会让整个构建走偏；有人因一条错误规格浪费了一个月；规格每轮还消耗上下文。

### 可执行方法卡

- 完整方法卡：[align-goal-before-building 方法卡](docs/method-cards/align-goal-before-building.md)
- 提出者与 Claude 头脑风暴，把结果写成 intent.md，一份用提出者自己的话写的准规格。（claim `anthropic-intent-artifact`）
- 大改动先在 Ask 模式让 Codex 给出实施计划，再切到 Code 模式，以该计划作为后续提示的输入。（claim `openai-ask-mode-plan`）
- 始终遵循 plan.md 的指令；当人说“go”时，找到下一个未标记测试，实现该测试，然后只写让该测试通过的最小代码。（claim `kol-kent-plan-md-go`）
- 执行前确认：多步计划已提交审批。（claim `google-gemini-code-assist-plan-approval`）

## 3. human-owns-direction · 人把握方向，Agent 承担执行

### 核心

- 共同问题：代理能执行，但不掌握用户需求和产品取舍。
- 归并方法：人把握方向，Agent 承担执行：人补充场景、优先级和验收判断，Agent 完成可检查的工作。

### 方法图

![human-owns-direction 方法图](diagrams/human-owns-direction.png)

### 覆盖与证据

- 来源 22 · 类别 4 · 主张 30
- 证据构成：first-party 18 · company-official 4 · product 5 · secondary 3
- 看点：来源 22、主张 30；一手 18 条，company-official 4 条为 11 项最多。

### 代表说法

| 来源 | 类别 | 证据 | 摘录 |
|---|---|---|---|
| [anthropic-sdlc-playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf) | ai-vendor | first-party | 人的注意力上移一层，转向判断改动是否实现了计划的意图，以及风险是否可以接受。 |
| [openai-codex-usage](https://openai.com/business/learn/how-openai-uses-codex/) | ai-vendor | company-official | “如果我看到一个顺手能修的问题，我会派一个 Codex 任务，而不是切换分支，等有空时再审查它的 PR。” |
| [addy-osmani-outer-loop](https://addyosmani.com/blog/own-the-outer-loop/) | kol | first-party | 模型可以写这一行代码，但最终裁决是我的。 |
| [meta-forum-ai-native](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/) | global-company | first-party | 我们刻意保留给人决定的是目标——什么算好结果是产品判断，不该由系统自己定义。 |
| [kuaishou-ai-delivery-salon](https://www.lukeji.com.cn/news/zx/66751.html) | china-company | secondary | 前期以高注意力做意图澄清与方案设计，后期以少量注意力做最终验收，中间执行尽量交给AI。 |

### 适用条件

- 任务可以异步执行或以可检查产出交付，人能在关键节点审查。
- 方案需要负责人确认，或组织要求阶段审批。
- 产品方向、优先级与验收判断需要人补充。
- 多 Agent 流程中需要明确哪些节点必须由人确认。

### 代价与反例

- 需要人持续盯着过程的任务不适合实时干预；异步 PR 审查依赖人方便时查看。
- 人工审阅可能成为瓶颈：逐行确认、风险分级、审批流都会增加时间。
- 责任留在人，不等于每个决定都要人逐项审批；检查频率与范围需要设计。
- 方向判断依赖人的上下文优势，但 AI 已在辅助收集用户反馈与产品判断。

## 4. provide-project-context · 给够用且可维护的上下文

### 核心

- 共同问题：Agent 不懂项目的约定和隐性知识。
- 归并方法：给够用且可维护的上下文：代码导航、关键约定、依赖关系和领域知识按需提供。

### 方法图

![provide-project-context 方法图](diagrams/provide-project-context.png)

### 覆盖与证据

- 来源 21 · 类别 4 · 主张 28
- 证据构成：first-party 14 · company-official 3 · product 8 · secondary 3
- 看点：四类来源各有 7 条主张，分布最均衡；产品材料 8 条为 11 项最多。

### 代表说法

| 来源 | 类别 | 证据 | 摘录 |
|---|---|---|---|
| [anthropic-sdlc-playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf) | ai-vendor | first-party | CLAUDE.md 给 Claude 提供一名新成员所需要的上下文，涵盖约定、命令、架构，以及团队最常看到的错误。 |
| [openai-codex-usage](https://openai.com/business/learn/how-openai-uses-codex/) | ai-vendor | company-official | 维护一个 AGENTS.md 文件，让 Codex 在仓库中跨多次提示更有效地工作。 |
| [poteto-pstack](https://github.com/cursor/plugins/tree/main/pstack) | kol | first-party | Agent 通常有两种失败方式：误读你的意图，或缺少完成工作所需的正确上下文。 |
| [meta-forum-ai-native](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/) | global-company | first-party | 提升质量的不是更好的提示，而是上下文。 |
| [bytedance-bitsai-cr](https://arxiv.org/html/2501.15134v1) | china-company | first-party | BitsAI-CR 的基础是一套全面的代码评审规则分类体系，它把代码风格指南与实际评审经验结合起来。 |

### 适用条件

- 改动依赖现有代码结构、约定或可参照的模块。
- 项目存在隐性约定、业务规则或依赖关系，单靠读代码无法推断。
- 团队有稳定的约定、命令和架构知识，需要跨会话复用。
- 需要先让 Agent 理解历史需求、相似案例和模块边界。

### 代价与反例

- 上下文要筛选而非倾倒；堆砌无关材料反而会干扰 Agent。
- 上下文会过期：Meta 说“会过期的上下文比没有上下文更糟”。
- 规则、CLAUDE.md、知识库都需要持续维护与评审；建库本身有成本。
- 专有代码库更需要上下文文件；Meta 提到模型熟悉的开源仓库未必受益。

## 5. measure-outcomes-not-usage · 看交付结果，不追使用量

### 核心

- 共同问题：团队把使用量误当成实际收益。
- 归并方法：看交付结果，不追使用量本身：结合质量、交付和业务影响判断是否有效。

### 方法图

![measure-outcomes-not-usage 方法图](diagrams/measure-outcomes-not-usage.png)

### 覆盖与证据

- 来源 15 · 类别 4 · 主张 19
- 证据构成：first-party 12 · company-official 3 · secondary 4
- 看点：没有产品材料；二手来源 4 条为 11 项最多。

### 代表说法

| 来源 | 类别 | 证据 | 摘录 |
|---|---|---|---|
| [anthropic-sdlc-playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf) | ai-vendor | first-party | 滞后指标：合并前发现并修复的缺陷与漏洞数量，对照逃逸到生产环境的缺陷与漏洞数量 |
| [poteto-pstack](https://github.com/cursor/plugins/tree/main/pstack) | kol | first-party | 没有质量的吞吐量不是我的目标。想快，先做深。 |
| [meta-forum-ai-native](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/) | global-company | first-party | 这项实验需要定义成功，而我们的成功标准不是代码量。 |
| [kuaishou-ai-delivery-salon](https://www.lukeji.com.cn/news/zx/66751.html) | china-company | secondary | 编码耗时明显下降，但端到端交付周期却没有同比改善，编码省下来的时间，被验证和交接环节重新吃掉了。 |
| [tencent-codebuddy](https://www.tencent.com/en-us/articles/2202350.html) | china-company | company-official | CodeBuddy 帮助重塑了腾讯的软件开发流程，支持了超过 95% 的腾讯工程师，并把整体编码时间减少了 40%。 |

### 适用条件

- 评估某个 AI 编码或审查环节是否真正改善交付质量。
- 团队已有 CI、部署或事故数据，想判断端到端交付变化。
- 准备用使用率、代码量或节省时间作为指标时。
- 升级模型、Agent 或规则，担心旧场景退步。

### 代价与反例

- 快手观察：编码耗时明显下降，但端到端交付周期没有同比改善，省下的时间被验证和交接环节重新吃掉。
- 腾讯自报：CodeBuddy 支持了超过 95% 的腾讯工程师，并把整体编码时间减少了 40%；这是公司自报数据，未经独立验证，且是覆盖率与编码时间，不是端到端交付、缺陷率或业务结果。
- 长期结果滞后、难衡量、难归因；只看代码量或故事点会偏离知识工作的本质。
- Token、调用量、采纳率等指标可作参考，但不能单独当成效证据。

## 6. parallelize-after-boundaries · 在任务可拆、结果可验后再并行

### 核心

- 共同问题：单个 Agent 处理复杂任务慢，或越做越乱。
- 归并方法：在任务可拆、结果可验后再并行：按角色或模块分工，用独立检查提高吞吐。

### 方法图

![parallelize-after-boundaries 方法图](diagrams/parallelize-after-boundaries.png)

### 覆盖与证据

- 来源 14 · 类别 4 · 主张 17
- 证据构成：first-party 12 · product 3 · secondary 2
- 看点：在最初六项中覆盖面最小（全部 11 项里最小的是 sample-multiple-and-select，4 个来源、4 条主张）；一手 12 条，其余为产品材料 3 条与二手 2 条。

### 代表说法

| 来源 | 类别 | 证据 | 摘录 |
|---|---|---|---|
| [anthropic-sdlc-playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf) | ai-vendor | first-party | 把工作拆成触及不同文件的任务，看清哪些工作相互独立。共享文件的任务放在同一个会话里依次执行。 |
| [poteto-pstack](https://github.com/cursor/plugins/tree/main/pstack) | kol | first-party | 当你把一个问题做深，并相信一个 agent 能写出好的、可验证的代码时，你才能真正放心地并行。 |
| [boris-cherny-lex-507](https://lexfridman.com/boris-cherny-katelyn-lesse-transcript/) | kol | first-party | 对多数问题这其实不成立。除非问题足够难，否则它只需要一个 agent，不需要 10 个。 |
| [meta-forum-ai-native](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/) | global-company | first-party | 当工程师只做监督时，工作不再严格串行。过去一次只跑一轮的循环可以重叠 |
| [alibaba-qoder-docs](https://www.alibabacloud.com/help/en/lingma/introduction-of-lingma) | china-company | product | 批量并行执行：提交一次任务，在多个实例中并行运行。 |

### 适用条件

- 计划已把工作拆开，且并行任务不会修改同一批文件。
- 多个 Agent 处理彼此独立的改动，或需要并行尝试方案。
- 批量代码评审、文档生成、合规扫描等各实例互不依赖的任务。
- 每条并行循环的结果都可验证、可审查。

### 代价与反例

- 在最初六项中覆盖面最低：只有 14 个来源、17 条主张，少于其余五条；放到全部 11 项里，新增的 5 条方法都更小，结论需谨慎，部分来源是产品说明或二手报道。
- 共享文件的任务必须串行；文件隔离不等于依赖或外部资源隔离。
- 并行受人的认知带宽约束：有编排税，盯多条线程很耗神；多数问题一个 Agent 就够。
- 只有结果可信时并行才成立；缺少验证时，未确认的代码会把负担转移到评审。

## 7. encode-lessons-in-guardrails · 把教训固化进规则与护栏

### 核心

- 共同问题：同一类 Agent 错误反复出现，靠口头提醒改不掉。
- 归并方法：把错误教训固化进结构：写进 AGENTS.md、rules、lint、类型、脚本或 hook，让同类错误不再发生。

### 方法图

- 方法图待补：当前只有总览图与初始六项的单方法图。

### 覆盖与证据

- 来源 8 · 类别 4 · 主张 8
- 证据构成：first-party 6 · product 1 · secondary 1
- 看点：四类来源齐全，KOL 4 条贡献最多；8 条主张里一手 6 条。

### 代表说法

| 来源 | 类别 | 证据 | 摘录 |
|---|---|---|---|
| [poteto-pstack](https://github.com/cursor/plugins/tree/main/pstack) | kol | first-party | 操作者总在这个仓库里纠正 Agent 犯的同类错误。改仓库，让下一个 Agent 犯不了这些错。 |
| [meta-forum-ai-native](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/) | global-company | first-party | 规则是永久的项目指令。当 Agent 重复犯错超过两次，我们就把纠正一次性编码下来，对所有人都生效。 |
| [anthropic-sdlc-playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf) | ai-vendor | first-party | 一条必须始终成立的政策，不能只靠技能提示，而需要背后有确定性机制，例如阻止该动作的 hook，或在 PR 上重新检查政策的审查环节。 |
| [kuaishou-ai-delivery-salon](https://www.lukeji.com.cn/news/zx/66751.html) | china-company | secondary | 从Agent的执行轨迹中发现共性问题，推动Harness持续自进化。 |

### 适用条件

- 同类 Agent 错误已经出现两次以上，或人工反复纠正同一类问题时。
- 团队或个人在代码审查中反复指出同类问题时。
- 长循环或重复会话中，Agent 反复用错命令、找不到正确运行方式时。
- 安全、合规、权限或不可越过的工程约束，需要确定性 hook 或 PR 复查兜底时。

### 代价与反例

- 结构性修复可能比加一条提示成本高；作者要求先用架构、类型和自动检查，文档/规则放最后，并先确认错误可复用。
- 规则变多后仍需维护，否则会变成空泛说教；hook 只覆盖匹配到的动作，太重或太慢的检查应放到提交或 PR 阶段。
- Meta 的“超过两次”是团队自己的门槛；其自述实践没有给出规则数量、维护成本或效果对照。
- 快手来源是媒体报道（secondary），只讲方向性做法，没有给出落地机制、频率或效果数据；Cursor 来源为产品文档总结，未规定次数或验证方式。

## 8. cross-model-review · 让第二个独立模型审查

### 核心

- 共同问题：只让写代码的模型自查，容易放过自己的盲区。
- 归并方法：让第二个独立模型或检查者审第一份产出：换模型或开新上下文做审查、批判和验证，不把作者自评当结论。

### 方法图

- 方法图待补：当前只有总览图与初始六项的单方法图。

### 覆盖与证据

- 来源 6 · 类别 4 · 主张 6
- 证据构成：first-party 6
- 看点：6 条主张全部是一手材料，四类来源齐全（KOL 3 条，其余各 1 条）。

### 代表说法

| 来源 | 类别 | 证据 | 摘录 |
|---|---|---|---|
| [poteto-pstack](https://github.com/cursor/plugins/tree/main/pstack) | kol | first-party | 交回之前，启动一个与干活模型不同厂商的子代理。自我审查不能替代这一步。 |
| [anthropic-sdlc-playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf) | ai-vendor | first-party | 当会话认为工作已经完成时，用一个全新上下文窗口运行验证。 |
| [google-cloud-code-samples](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale) | global-company | first-party | 生成器—评估器模式之所以有效，是因为——和我们人类类似——LLM 通常更擅长评估内容，而不是创造要被评估的内容。 |
| [bytedance-bitsai-cr](https://arxiv.org/html/2501.15134v1) | china-company | first-party | 该组件通过处理 RuleChecker 输出中的幻觉和事实错误来提高流水线精度。 |

### 适用条件

- 代码看似合理但风险较高，或想获得不同模型的盲区检查时。
- 长任务、无人值守运行，或需要向人提交可信任决策记录时。
- 主会话已完成实现、需要在交付前做一次独立判断时。
- 单 Agent 执行质量不稳，需要独立评估或更强模型指导时；或有明确评估标准、可把生成和评审分开的流程。

### 代价与反例

- 第二模型不能替代人：作者同时强调人工逐行审查和测试；Poteto 把它限定为“扫描风险与次优”，不是重做实现，也可能产生误报。
- 需要能调度另一个厂商的模型；手册没有把不同模型设为硬性要求，独立子代理仍可能漏检。
- Boris/Katelyn 的评审 Agent 与顾问思路是访谈中的实验方向，说实验有收益但未给出可核对的数据。
- Google Cloud 发现 LLM 评判存在“flaky”问题，必须评估评估器本身；ByteDance 的 ReviewFilter 是代码审查专用模型，不是通用做法。

## 9. context-economy · 主动管理上下文预算

### 核心

- 共同问题：上下文越长越杂，Agent 反而更容易跑偏。
- 归并方法：主动管理上下文预算：只给当前任务需要的内容，明确告诉它不必关注什么，按需加载技能，必要时清空重开。

### 方法图

- 方法图待补：当前只有总览图与初始六项的单方法图。

### 覆盖与证据

- 来源 9 · 类别 3 · 主张 9
- 证据构成：first-party 7 · product 2
- 看点：KOL 6 条贡献最多，global-company 2 条、ai-vendor 1 条；没有 company-official 与 secondary。

### 代表说法

| 来源 | 类别 | 证据 | 摘录 |
|---|---|---|---|
| [poteto-pstack](https://github.com/cursor/plugins/tree/main/pstack) | kol | first-party | 当上下文正在被填满时适用：大输出、长文件、重复读取、扇出规划。把批量内容交给子代理；主线程只保留摘要，不放原始负载。 |
| [karpathy-how-i-use-llms](https://www.youtube.com/watch?v=EWvNQjAaOHw) | kol | first-party | 把上下文窗口里的 token 想成一种宝贵资源，把它当成模型的工作记忆；不要用无关信息把它塞满，尽量保持简短，这样它会跑得更快、效果也略好。 |
| [cursor-agent-best-practices](https://cursor.com/blog/agent-best-practices) | ai-vendor | product | 长对话会让 Agent 失去焦点。经过多轮对话和摘要压缩后，上下文会积累噪声，Agent 可能分心或切换到无关任务。 |
| [meta-tribal-knowledge](https://engineering.fb.com/2026/04/06/developer-tools/how-meta-used-ai-to-map-tribal-knowledge-in-large-scale-data-pipelines/) | global-company | first-party | 没有废话，每一行都要有价值。59 个文件加起来占现代模型上下文窗口不到 0.1%。 |

### 适用条件

- 长循环、多轮工具调用或上下文接近上限的 Agent 会话。
- 上下文被无关内容污染、同一问题绕圈或需要切换任务时。
- 仓库大、任务只涉及部分模块，或上下文里混有容易分散注意力的内容时。
- 为代码库编写 AGENTS.md、模块地图或上下文文件，或需要排除构建产物、依赖目录和敏感配置时。

### 代价与反例

- 重置上下文会丢失已有推理与约束，需要先把关键结论或规格写到外部文件；清空后 Agent 还要重新读取外部计划。
- 选择性给料的前提是判断哪些信息确实相关；原文同时提醒不要让 AI 基于不完整信息工作，否则会漏掉必要上下文。
- 交给子代理也要整理摘要，且子代理自身仍消耗上下文与 token；170k 是作者使用 Claude 3.7 时观察到的有效窗口，不同模型与版本会变。
- Google 的 .aiignore 是产品功能说明，不是团队实践或效果数据；排除规则需要维护，且只控制可见范围，不解决上下文组织问题。

## 10. small-verifiable-increments · 一次只做一个可验证的小步

### 核心

- 共同问题：一次让 Agent 做太大一块，出错后难定位、难回退。
- 归并方法：把工作拆成一个个可验证的小单元：每完成一个先跑检查确认通过，再进入下一个。

### 方法图

- 方法图待补：当前只有总览图与初始六项的单方法图。

### 覆盖与证据

- 来源 7 · 类别 3 · 主张 7
- 证据构成：first-party 6 · product 1
- 看点：KOL 5 条贡献最多，global-company 与 ai-vendor 各 1 条；没有 company-official 与 secondary。

### 代表说法

| 来源 | 类别 | 证据 | 摘录 |
|---|---|---|---|
| [poteto-pstack](https://github.com/cursor/plugins/tree/main/pstack) | kol | first-party | 把工作排成一个个小单元，每个单元结束时都处于可检查的状态；当前单元没变绿之前不进入下一个。 |
| [addy-osmani-ai-coding-workflow](https://addyosmani.com/blog/ai-coding-workflow/) | kol | first-party | LLM 在聚焦的提示下表现最好：一次实现一个函数、修一个 bug、加一个功能。 |
| [google-cloud-code-samples](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale) | global-company | first-party | 把样例拆成这些有意义的部分，再为每一部分分别使用生成提示，显著减少了 LLM 的幻觉和对指令的偏离。 |
| [cursor-agent-best-practices](https://cursor.com/blog/agent-best-practices) | ai-vendor | product | /update-deps：检查过时的依赖，逐项更新，每次更新后运行测试。 |

### 适用条件

- 多步骤改动、批量迁移、连续相似编辑，或需要连续提交与交付的 PR。
- 多文件功能或较长实现计划，模型容易在一次性大输出里跑偏时。
- TDD 式开发，或无人值守循环中需要每轮留下可检查结果时。
- 目标产物可按结构或关注点拆成多段，且每段要求较细时。

### 代价与反例

- 强调小步与逐步检查，会增加检查频率和提交次数；探索性原型阶段，作者在 prototype 流程里明确反过来优先速度。
- 切得太碎会增加人工协调与上下文切换成本；部分来源是个人工作流经验，没有对照数据。
- “一次只写一个测试”等写法是指令或提示，不是强制机制；需要盯着 Agent 是否跳过或删改测试。
- 无人值守循环里每个循环只做一件事会拉长墙钟时间；Google Cloud 来源讲的是拆分分别生成，验证由系统级 validation 子系统按整体反馈执行，未说明每部分必须先单独验收。

## 11. sample-multiple-and-select · 并行采样多个候选再择优

### 核心

- 共同问题：只生成一个方案时，质量不稳，也看不到其他解法。
- 归并方法：同一任务并行生成多个候选（可跨模型），按明确标准比较，选出最佳或合并各自强项。

### 方法图

- 方法图待补：当前只有总览图与初始六项的单方法图。

### 覆盖与证据

- 来源 4 · 类别 2 · 主张 4
- 证据构成：first-party 2 · company-official 1 · product 1
- 看点：全部 11 项中覆盖面最小，只有 ai-vendor 与 kol 两类来源。

### 代表说法

| 来源 | 类别 | 证据 | 摘录 |
|---|---|---|---|
| [openai-codex-usage](https://openai.com/business/learn/how-openai-uses-codex/) | ai-vendor | company-official | Best-of-N 功能让你针对同一个任务同时生成多个回复，快速探索多种解法并挑出最好的一个。 |
| [cursor-agent-best-practices](https://cursor.com/blog/agent-best-practices) | ai-vendor | product | 一个强大的模式是用同一个提示同时跑多个模型。从下拉菜单选择多个模型，提交提示，并排比较结果。 |
| [poteto-pstack](https://github.com/cursor/plugins/tree/main/pstack) | kol | first-party | 针对同一个任务并行生成 N 个候选，选出一个基础版本，再把落选者里最强的部分嫁接进去。 |
| [addy-osmani-ai-coding-workflow](https://addyosmani.com/blog/ai-coding-workflow/) | kol | first-party | 有时，同时尝试两个或更多 LLM 来交叉检查它们会如何以不同方式处理同一个问题，会很有价值。 |

### 适用条件

- 解法空间大、单次输出质量不稳，或有明确标准可比较候选时。
- 难题、需要比较不同模型族风格，或想找单个模型漏掉的边界情况时。
- 一次尝试就可能锁死错误方案的非平凡设计或实现任务。
- 模型卡住、输出平庸，或想降低单一模型盲区风险时。

### 代价与反例

- 候选越多，生成与审阅成本越高；N 份产出与评审时间，简单任务不划算。
- OpenAI 官方指南只描述功能与用法，没有给出质量提升数据；Cursor 的产品说明提醒并行跑很多 Agent 时要配置通知和声音，比较仍需人来判断，推荐不是保证。
- Poteto 要求先定评分标准并用独立裁判；作者也强调成本与评审时间。
- 来源只有 ai-vendor 与 kol 两类、4 个来源 4 条主张，是全部方法中覆盖面最小的，结论需谨慎。

## 来源与证据构成

### 来源类别

| 类别 | 来源数 | 主张数 | 代表组织 |
|---|---|---|---|
| ai-vendor | 3 | 40 | OpenAI · Anthropic · Cursor |
| kol | 13 | 74 | Independent（5）· Google（2）· Cursor · AI Hero · Snowflake · DeepLearning.AI · Anthropic · Zed |
| global-company | 6 | 38 | Meta（2）· Google · Google Cloud · Amazon · Amazon Web Services |
| china-company | 7 | 34 | 阿里云（2）· 腾讯（2）· 快手 · 爱奇艺 · 字节跳动 |

### 证据分级

| 分级 | 来源数 | 主张数 | 含义 |
|---|---|---|---|
| first-party | 19 | 121 | 本人或团队的一手材料：本人文章、演讲、视频、仓库，公司工程团队博客 |
| company-official | 3 | 14 | 公司官方公告、官方博客、领导层公开备忘录、官方案例 |
| product | 4 | 32 | 产品文档、能力说明或宣传材料；只说明产品能做什么，不证明团队实际怎么做 |
| secondary | 3 | 19 | 媒体或第三方转述；找不到一手来源时才使用 |

## 新增 5 条方法与待补图

- 新增的 5 条方法（small-verifiable-increments、encode-lessons-in-guardrails、context-economy、cross-model-review、sample-multiple-and-select）已进入矩阵；总览图覆盖全部 11 条方法。
- 单方法图目前只覆盖初始六项，新增五项的方法图待补，各节「方法图」只写待补说明。
- 新增主张来自 data/claims/extended-methods.yaml；计数、代表说法与来源链接由 tests/test_brief.py 对照 data/ 与 derive 核对。

## 深入阅读

- [完整矩阵 MATRIX.md](MATRIX.md)：原话、译文、来源链接与定位。
- [仓库说明 README.md](README.md)：数据口径、命令与新增来源步骤。
