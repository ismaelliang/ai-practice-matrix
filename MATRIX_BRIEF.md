---
title: AI 实践矩阵 · MarkBrief 简报
markmap:
  initialExpandLevel: 2
  maxWidth: 680
  spacingHorizontal: 64
  colorFreezeLevel: 2
  color: ['#2563eb', '#c2410c', '#0f766e', '#be123c', '#6d28d9', '#0e7490', '#a21caf', '#4d7c0f', '#4338ca', '#a16207']
---

# AI 实践矩阵

## 怎么读

- 每个方法一行：总览对比里每个方法占一行，下面各有一节展开。
- 四类来源：ai-vendor、kol、global-company、china-company。
- 证据分级：first-party、company-official、product、secondary；product 只说明产品能做什么，不证明团队实际怎么做。
- 点图看大图：点击导图中的图片可打开原始 PNG。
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

## 总览图

![AI 实践矩阵总览图](diagrams/matrix-overview.png)

## 1. verify-inside-loop · 在循环里自测并修正

### 核心

- 共同问题：生成结果无法确认是否真的可用。
- 归并方法：让代理在循环里自测并修正：跑测试、构建、浏览器或其他可观察检查，再交给人审。

### 方法图

![verify-inside-loop 方法图](diagrams/verify-inside-loop.png)

### 覆盖与证据

- 来源 23 · 类别 4 · 主张 31
- 证据构成：first-party 23 · product 5 · secondary 3
- 看点：来源数与主张数都是六项最高，一手证据 23 条。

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

## 3. human-owns-direction · 人把握方向，Agent 承担执行

### 核心

- 共同问题：代理能执行，但不掌握用户需求和产品取舍。
- 归并方法：人把握方向，Agent 承担执行：人补充场景、优先级和验收判断，Agent 完成可检查的工作。

### 方法图

![human-owns-direction 方法图](diagrams/human-owns-direction.png)

### 覆盖与证据

- 来源 22 · 类别 4 · 主张 30
- 证据构成：first-party 18 · company-official 4 · product 5 · secondary 3
- 看点：来源 22、主张 30；一手 18 条，company-official 4 条为六项最多。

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
- 看点：四类来源各有 7 条主张，分布最均衡；产品材料 8 条为六项最多。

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
- 看点：没有产品材料；二手来源 4 条为六项最多。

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
- 看点：覆盖面为六项最小；一手 12 条，其余为产品材料 3 条与二手 2 条。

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

- 覆盖面最低：只有 14 个来源、17 条主张，少于其余五条；结论需谨慎，部分来源是产品说明或二手报道。
- 共享文件的任务必须串行；文件隔离不等于依赖或外部资源隔离。
- 并行受人的认知带宽约束：有编排税，盯多条线程很耗神；多数问题一个 Agent 就够。
- 只有结果可信时并行才成立；缺少验证时，未确认的代码会把负担转移到评审。

## 来源与证据构成

### 来源类别

| 类别 | 来源数 | 主张数 | 代表组织 |
|---|---|---|---|
| ai-vendor | 3 | 33 | OpenAI · Anthropic · Cursor |
| kol | 13 | 54 | Independent（5）· Google（2）· Cursor · AI Hero · Snowflake · DeepLearning.AI · Anthropic · Zed |
| global-company | 6 | 33 | Meta（2）· Google · Google Cloud · Amazon · Amazon Web Services |
| china-company | 7 | 32 | 阿里云（2）· 腾讯（2）· 快手 · 爱奇艺 · 字节跳动 |

### 证据分级

| 分级 | 来源数 | 主张数 | 含义 |
|---|---|---|---|
| first-party | 19 | 94 | 本人或团队的一手材料：本人文章、演讲、视频、仓库，公司工程团队博客 |
| company-official | 3 | 13 | 公司官方公告、官方博客、领导层公开备忘录、官方案例 |
| product | 4 | 27 | 产品文档、能力说明或宣传材料；只说明产品能做什么，不证明团队实际怎么做 |
| secondary | 3 | 18 | 媒体或第三方转述；找不到一手来源时才使用 |

## 候选新方法未入矩阵

- encode-lessons-in-guardrails：把重复出现的错误固化为规则、检查或工具，避免同类错误再犯。
- small-verifiable-increments：一次只做一个可验证的小步，验证通过再继续。
- context-economy：主动筛选并限制进入上下文的材料。
- cross-model-review：用第二个模型审查第一个模型的输出。

## 深入阅读

- [完整矩阵 MATRIX.md](MATRIX.md)：原话、译文、来源链接与定位。
- [仓库说明 README.md](README.md)：数据口径、命令与新增来源步骤。
