# 跨团队 AI 使用实践总矩阵实施计划

**目标**：把 AI 厂商、KOL、国内外大厂的公开 AI 编程实践，归并成一张可核对、可更新的矩阵。每个方法一行，展示它所回答的共同问题、不同来源里的相近说法、原话与出处、证据类型、适用条件与代价，让跨来源重复出现的做法一眼可见。

**本计划的交付物**：PR-1 到 PR-9 的可执行清单。本文档只做计划，不实现。执行从所有者明确说“开始”起。

## 仓库与产物

- 本地路径：`/home/lyc/ai-usage/ai-practice-matrix`
- 远端仓库：`github.com/ismaelliang/ai-practice-matrix`（private）
- 最终产物：
  - `data/methods.yaml`：归并后的方法与共同问题
  - `data/sources/<batch>.yaml`：来源登记，含证据分级与链接
  - `data/claims/<batch>.yaml`：每个来源对某个方法的说法、原话、适用条件与代价
  - `MATRIX.md`：从数据生成的总矩阵，可在 GitHub 直接阅读
  - `dist/index.html`：单文件交互矩阵页，支持搜索、来源类别筛选、证据分级筛选与展开原话
  - `matrix/`：Python 3.8+ 命令，只依赖 PyYAML；测试使用 pytest
- 不做：账号系统、数据库、前端框架、在线编辑。

## 数据口径

### 来源类别（矩阵的四列）

| 值 | 含义 | 首批来源 |
|---|---|---|
| `ai-vendor` | AI 厂商与实验室 | OpenAI、Anthropic、Cursor |
| `kol` | 个人实践者 | Poteto、Matt Pocock、Karpathy、吴恩达 |
| `global-company` | 海外科技大厂 | Google、Meta、Amazon |
| `china-company` | 国内科技大厂 | 阿里、腾讯，以及证据达标的其他公司 |

### 证据分级（写进每个来源，不靠读者猜）

| 值 | 含义 |
|---|---|
| `first-party` | 本人或团队的一手材料：本人文章、演讲、视频、仓库，公司工程团队博客 |
| `company-official` | 公司官方公告、官方博客、领导层公开备忘录、官方案例 |
| `product` | 产品文档、能力说明或宣传材料。只说明产品能做什么，不证明团队实际怎么做 |
| `secondary` | 媒体或第三方转述；找不到一手来源时才使用 |

### 字段

- `method`：`id`、`problem`（共同问题）、`method`（归并后的方法）
- `source`：`id`、`group`、`org`、`author`（可选）、`title`、`url`、`format`（`article | video | talk | repo | docs | pdf`）、`evidence`、`published`（可选，YYYY-MM-DD 或 YYYY）、`accessed`（YYYY-MM-DD）、`note`（可选）
- `claim`：`id`、`source_id`、`method_id`、`quote`（原文或忠实转述，保留原语言）、`quote_kind`（`direct | paraphrase`）、`translation`（可选中文译文）、`locator`（章节、页码或视频时间点）、`meaning`（这句话归并后的共同含义）、`applies_when`（适用条件）、`limits`（反例或代价）

### 派生统计（由代码计算，不手填）

- `source_count`：`method` 下不同 `source_id` 的数量；同一来源多条主张只算一次。
- `group_count`：`method` 下不同 `source.group` 的数量。
- `claim_count`：`method` 下的主张条数。
- `evidence_counts`：按来源证据分级统计主张条数。
- 不输出“高、中、低”之类主观标签。总览按 `group_count` 降序、`source_count` 降序、`methods.yaml` 中的顺序排列。

### 校验规则

- 三类记录各自 `id` 唯一；`claim.source_id` 必须存在；`claim.method_id` 必须存在。
- 必填字段非空；枚举字段只接受上表的值；`url` 只接受 `http` 或 `https` 链接。
- `quote_kind: direct` 时必须有非空 `locator`；`quote_kind: paraphrase` 的渲染结果必须显示“转述”标记。
- 允许来源暂时没有主张（新登记的来源），不阻断校验。
- 错误信息必须给出文件路径、记录 `id` 和字段名；有错误时退出码为 1。

## 已有研究输入

前几轮对话已初步归并出 6 条方法，并列出首批候选来源。它们作为种子，不作为已经核验的引文：

- 方法 1 到 6 的定义见 PR-2。
- 海外来源的候选 URL 见 PR-3 到 PR-5。视频来源需要核对字幕或文字稿；拿不到原话时只能写 `paraphrase` 或省略该主张。
- 国内大厂的研究摘要在 `/home/lyc/ai-usage/discussion.md`，文中只有公司名和做法，没有可直接引用的链接。PR-6 必须重新找到可打开的一手或可信来源，找不到就不登记。

## 环境与 GitHub 访问

- 运行时：Python 3.8，已装 PyYAML 6.0.3 与 pytest 8.3.5。
- 本地目录已 `git init`，远端已创建。`git` 的 HTTPS 凭据由 `credential.helper=store` 从 `~/.git-credentials` 提供，可直接 `git push`。
- `gh` 在 `~/.local/bin/gh`，没有做 `gh auth login`。调用时需要临时设置 `GH_TOKEN`：
  `GH_TOKEN=$(printf 'protocol=https\nhost=github.com\n\n' | git credential fill | sed -n 's/^password=//p') gh ...`
  也可以直接调用 GitHub REST API。任何地方都不要打印或提交 token。
- 所有链接必须实际访问并确认内容对得上再写主张；无法访问的链接在 PR 说明的“未验证项”里列出，不得标记为已验证。

## PR 总览与依赖

| PR | 标题 | 依赖 | 主要文件 | 审阅门 |
|---|---|---|---|---|
| PR-1 | 数据契约与校验器 | 无 | `README.md`、`.gitignore`、`matrix/`、`tests/` | 不需要 |
| PR-2 | 初始归并方法集 | PR-1 | `data/methods.yaml`、`tests/test_repo_data.py` | 不需要 |
| PR-3 | 海外 AI 厂商来源与主张 | PR-2 | `data/sources/ai-vendors.yaml`、`data/claims/ai-vendors.yaml` | 不需要 |
| PR-4 | KOL 来源与主张 | PR-2 | `data/sources/kols.yaml`、`data/claims/kols.yaml` | 不需要 |
| PR-5 | 海外大厂来源与主张 | PR-2 | `data/sources/global-companies.yaml`、`data/claims/global-companies.yaml` | 不需要 |
| PR-6 | 国内大厂来源与主张 | PR-2 | `data/sources/china-companies.yaml`、`data/claims/china-companies.yaml` | 不需要 |
| PR-7 | 派生统计与 Markdown 总矩阵 | PR-1 至 PR-6 | `matrix/derive.py`、`matrix/render_md.py`、`MATRIX.md`、`tests/` | 不需要 |
| PR-8 | 交互式 HTML 矩阵页 | PR-7 | `matrix/render_html.py`、`matrix/cli.py`、`tests/`、`docs/verification/pr-8.png` | 需要所有者审阅后合并 |
| PR-9 | CI 校验与站点产物 | PR-8 | `.github/workflows/ci.yml`、`README.md` | 不需要 |

```
PR-1 ── PR-2 ──┬── PR-3 ──┐
               ├── PR-4 ──┤
               ├── PR-5 ──┼── PR-7 ── PR-8 ── PR-9
               └── PR-6 ──┘
```

PR-3、PR-4、PR-5、PR-6 互不依赖，可以并行；每个只改自己的一对数据文件。每个 PR 在其依赖合入后从最新 `main` 开分支，不堆叠未合入的前置分支。

---

## PR-1 数据契约与校验器

- [ ] **依赖**：无。从 `main` 开分支。
- [ ] **改动文件**：`README.md`、`.gitignore`（忽略 `dist/`、`__pycache__/`、`.pytest_cache/`）、`matrix/__init__.py`、`matrix/__main__.py`、`matrix/model.py`、`matrix/loader.py`、`matrix/cli.py`、`tests/test_loader.py`、`tests/test_cli.py`、`tests/fixtures/`。
- [ ] **唯一变化**：定义方法、来源、主张三类 YAML 数据的结构与校验规则；提供 `python3 -m matrix validate [--data DIR]` 和 `python3 -m matrix show METHOD_ID [--data DIR]`；README 写清目标、证据分级、字段说明和新增来源的步骤。
- [ ] **看到的结果**：`python3 -m matrix validate --data tests/fixtures/minimal` 退出 0，输出 `OK: 1 sources, 1 claims, 1 methods`。`show align-goal-before-building --data tests/fixtures/minimal` 打印共同问题、方法、来源标题、链接、原话、含义、适用条件与代价。非法 fixture 退出 1，并指出文件路径、记录 id 与字段名。
- [ ] **验证 · 单元**：`python3 -m pytest -q` 通过。覆盖：合法最小数据可加载；每个非法 fixture 报出对应记录 id 与字段（缺必填字段、非法枚举、重复 id、悬空 `source_id`、悬空 `method_id`、非 http(s) URL、`direct` 缺 `locator`）；`show` 对存在的方法列出主张与来源，对不存在的方法退出 1。
- [ ] **验证 · 实时**：在仓库根目录运行 `python3 -m matrix validate --data tests/fixtures/minimal`（通过条件：退出 0 且首行为精确的 `OK: 1 sources, 1 claims, 1 methods`）；运行 `python3 -m matrix show align-goal-before-building --data tests/fixtures/minimal`（通过条件：输出包含 fixture 中的 `quote` 与来源 `url`）；运行一个非法 fixture（通过条件：退出 1 且 stderr 含该记录 id 与字段名）。
- [ ] **验证 · 性能**：探针：把 minimal fixture 扩展为 100 个方法、200 个来源、500 条主张的临时数据目录，运行 `validate` 5 次取中位数。基线：本 PR 新增命令，无 trunk 基线，在 PR 说明记录首次实测值。失败线：中位数 > 500 ms；后续数据 PR 以此为基线，超过 2 倍时失败。
- [ ] **审阅门**：不需要。

## PR-2 初始归并方法集

- [ ] **依赖**：PR-1 合入后，从最新 `main` 开分支。
- [ ] **改动文件**：`data/methods.yaml`、`tests/test_repo_data.py`。
- [ ] **唯一变化**：写入 6 条归并方法（`problem` 与 `method` 为中文一句话），并在 `tests/test_repo_data.py` 增加“仓库 `data/` 始终通过校验”的测试。
  1. `align-goal-before-building`：共同问题“Agent 不清楚要做什么，容易直接写偏。”方法“先对齐目标再动手：写清意图、规格、边界和验收条件；大任务先拆阶段或出计划。”
  2. `provide-project-context`：共同问题“Agent 不懂项目的约定和隐性知识。”方法“给够用且可维护的上下文：代码导航、关键约定、依赖关系和领域知识按需提供。”
  3. `verify-inside-loop`：共同问题“生成结果无法确认是否真的可用。”方法“让代理在循环里自测并修正：跑测试、构建、浏览器或其他可观察检查，再交给人审。”
  4. `human-owns-direction`：共同问题“代理能执行，但不掌握用户需求和产品取舍。”方法“人把握方向，Agent 承担执行：人补充场景、优先级和验收判断，Agent 完成可检查的工作。”
  5. `parallelize-after-boundaries`：共同问题“单个 Agent 处理复杂任务慢，或越做越乱。”方法“在任务可拆、结果可验后再并行：按角色或模块分工，用独立检查提高吞吐。”
  6. `measure-outcomes-not-usage`：共同问题“团队把使用量误当成实际收益。”方法“看交付结果，不追使用量本身：结合质量、交付和业务影响判断是否有效。”
- [ ] **看到的结果**：`python3 -m matrix validate --data data` 退出 0，输出 `OK: 0 sources, 0 claims, 6 methods`。`python3 -m matrix show verify-inside-loop --data data` 打印该方法的共同问题与方法，并说明暂无来源主张。
- [ ] **验证 · 单元**：`python3 -m pytest -q` 通过，`tests/test_repo_data.py` 校验仓库 `data/` 无错误；6 个方法 `problem` 与 `method` 非空且互不相同。
- [ ] **验证 · 实时**：运行 `python3 -m matrix validate --data data`，通过条件为退出 0 且首行为精确的 `OK: 0 sources, 0 claims, 6 methods`；逐个对 6 个 id 运行 `python3 -m matrix show <id> --data data`，通过条件为全部退出 0 且各自输出对应的问题与方法。
- [ ] **验证 · 性能**：探针同 PR-1：500 条主张的 scale fixture 上运行 `validate` 5 次取中位数，另记录 `validate --data data` 中位数。基线：PR-1 合入后的 `main` 上先测 scale fixture 中位数。失败线：任一超过基线 2 倍或 > 1 s。
- [ ] **审阅门**：不需要。

## PR-3 海外 AI 厂商来源与主张

- [ ] **依赖**：PR-2 合入后，从最新 `main` 开分支。
- [ ] **改动文件**：`data/sources/ai-vendors.yaml`、`data/claims/ai-vendors.yaml`。
- [ ] **唯一变化**：登记 3 个来源并抽取与 6 条方法对应的主张。
  - `openai-codex-usage`：OpenAI，《How OpenAI uses Codex》，https://openai.com/business/learn/how-openai-uses-codex/ ，`format: article`。
  - `anthropic-sdlc-playbook`：Anthropic，《The AI-native SDLC playbook》，https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf ，`format: pdf`。
  - `cursor-agent-best-practices`：Cursor，《Agent best practices》，https://cursor.com/blog/agent-best-practices ，`format: article`。
  - 证据分级按实际内容判断：官方公告与官方案例用 `company-official`，团队一手材料用 `first-party`，偏产品能力宣传的用 `product`。`quote_kind: direct` 必须是来源中真实出现的文字并带 `locator`；PDF 定位写章节或页码；不确定时用 `paraphrase` 并在 PR 说明原因。
  - 前几轮研究的候选对应：OpenAI 对应计划先行、任务拆小、自验构建、人审方案与结果；Anthropic 对应计划与审阅、意图与验收条件、反馈循环、人确认计划并检查产出；Cursor 对应给任务背景与目标、用测试和工具迭代、人审代码。逐条打开来源核对，对不上的不写。
- [ ] **看到的结果**：`python3 -m matrix validate --data data` 退出 0，输出 `OK: 3 sources, N claims, 6 methods`（N 为实际条数）。`python3 -m matrix show align-goal-before-building --data data` 等被映射方法的输出里出现对应厂商的原话、来源标题与链接。
- [ ] **验证 · 单元**：`python3 -m pytest -q` 通过（包含仓库数据校验）。
- [ ] **验证 · 实时**：对 3 个来源 URL 逐个执行 `curl -L -s -o /dev/null -w '%{http_code}'`，通过条件为均为 200 到 299；运行 `python3 -m matrix show <method_id> --data data`，通过条件为每条新增 claim 的 `quote` 与来源标题都出现在对应方法输出中。
- [ ] **验证 · 性能**：探针与失败线同 PR-2，基线取 PR-2 合入后的 `main` 实测值。
- [ ] **审阅门**：不需要。

## PR-4 KOL 来源与主张

- [ ] **依赖**：PR-2 合入后，从最新 `main` 开分支。可与 PR-3、PR-5、PR-6 并行。
- [ ] **改动文件**：`data/sources/kols.yaml`、`data/claims/kols.yaml`。
- [ ] **唯一变化**：登记 5 个来源并抽取与 6 条方法对应的主张。
  - `poteto-pstack`：Lauren Tan（Poteto），pstack 项目，https://github.com/cursor/plugins/tree/main/pstack ，`format: repo`。
  - `matt-pocock-workflow`：Matt Pocock，工作流演示视频，https://www.youtube.com/watch?v=kZ-zzHVUrO4 ，`format: video`。
  - `karpathy-how-i-use-llms`：Andrej Karpathy，《How I use LLMs》，https://www.youtube.com/watch?v=EWvNQjAaOHw ，`format: video`。这是个人日常用法，只有能与方法直接对应的内容才写 claim。
  - `andrew-ng-snowflake-talk`：吴恩达，Snowflake 演讲，https://www.youtube.com/watch?v=q1XFm21I-VQ ，`format: talk`。
  - `andrew-ng-three-key-loops`：吴恩达，《Three Key Loops for Building Great Software》，https://www.deeplearning.ai/the-batch/three-key-loops-for-building-great-software ，`format: article`。
  - 候选对应：Poteto 对应深入调查与设计、代码库上下文、可验证工作、并行代理；Matt Pocock 对应先探索与澄清、分阶段计划、实施后 QA；吴恩达对应规格驱动编码、编码与验证循环、人补充产品判断、多 Agent 协作、不同任务加速不同。逐条核对；视频拿不到字幕或文字稿时，不写 `direct`，只能写 `paraphrase` 或省略。
- [ ] **看到的结果**：`python3 -m matrix validate --data data` 退出 0，输出 `OK: 5 sources, N claims, 6 methods`（N 为实际条数）。被映射方法的 `show` 输出里出现对应 KOL 的原话与来源链接。
- [ ] **验证 · 单元**：`python3 -m pytest -q` 通过。
- [ ] **验证 · 实时**：对全部来源 URL 逐个 `curl -L -s -o /dev/null -w '%{http_code}'`，通过条件为 200 到 299；对至少一条来自视频的主张，运行 `show <method_id>` 并确认 `locator` 带时间点或章节。
- [ ] **验证 · 性能**：同 PR-2，基线取 PR-2 合入后的 `main` 实测值。
- [ ] **审阅门**：不需要。

## PR-5 海外大厂来源与主张

- [ ] **依赖**：PR-2 合入后，从最新 `main` 开分支。可与 PR-3、PR-4、PR-6 并行。
- [ ] **改动文件**：`data/sources/global-companies.yaml`、`data/claims/global-companies.yaml`。
- [ ] **唯一变化**：登记 6 个来源并抽取与 6 条方法对应的主张。
  - `google-gemini-code-assist`：Google 开发者博客，Gemini Code Assist 开发体验，https://developers.googleblog.com/unleash-your-development-superpowers-refining-the-core-coding-experience/ ，`format: article`。
  - `google-cloud-code-samples`：Google Cloud 博客，用 Gemini 扩规模生成代码样例的团队经验，https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale ，`format: article`。
  - `meta-tribal-knowledge`：Meta 工程博客，用 AI 梳理大型数据管线中的隐性知识，https://engineering.fb.com/2026/04/06/developer-tools/how-meta-used-ai-to-map-tribal-knowledge-in-large-scale-data-pipelines/ ，`format: article`。
  - `meta-forum-ai-native`：Meta 工程博客，AI 原生方式构建 Forum，https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/ ，`format: article`。
  - `amazon-sde-role-guideline`：Amazon，AI 时代的软件工程师职责指南，https://www.aboutamazon.com/news/company-news/amazon-software-engineer-role-guideline-ai ，`format: article`。
  - `amazon-genai-dev-workflows`：AWS DevOps 博客，生成式 AI 改造开发流程，https://aws.amazon.com/blogs/devops/how-generative-ai-is-transforming-developer-workflows-at-amazon/ ，`format: article`。
  - 候选对应：Google 对应结构化资料约束生成、自动化检查、代码审查交互；Meta 对应简短按需加载的上下文文件、专门 Agent 分阶段整理、调查 Agent 产出结构化发现；Amazon 对应结果与工程判断、不要以 token 或代码量当目标、迁移改造要配套正确性验证与测试。实际内容与候选对应不符时以原文为准。
- [ ] **看到的结果**：`python3 -m matrix validate --data data` 退出 0，输出 `OK: 6 sources, N claims, 6 methods`（N 为实际条数）；`show provide-project-context` 等方法输出里出现对应大厂主张与链接。
- [ ] **验证 · 单元**：`python3 -m pytest -q` 通过。
- [ ] **验证 · 实时**：对 6 个 URL 逐个 `curl -L -s -o /dev/null -w '%{http_code}'`，通过条件为 200 到 299；运行至少两个被映射方法的 `show` 并确认主张、来源、`locator` 都在输出中。
- [ ] **验证 · 性能**：同 PR-2，基线取 PR-2 合入后的 `main` 实测值。
- [ ] **审阅门**：不需要。

## PR-6 国内大厂来源与主张

- [ ] **依赖**：PR-2 合入后，从最新 `main` 开分支。可与 PR-3、PR-4、PR-5 并行。
- [ ] **改动文件**：`data/sources/china-companies.yaml`、`data/claims/china-companies.yaml`。
- [ ] **唯一变化**：登记至少 3 个国内大厂来源并抽取与 6 条方法对应的主张。
  - `alibaba-lingma-ai-programmer`：阿里云开发者社区，通义灵码 AI 程序员，https://developer.aliyun.com/article/1610941 ，`format: article`，产品文章，默认 `product`。
  - `alibaba-qoder-docs`：阿里云官方文档，Qoder CN 介绍，https://www.alibabacloud.com/help/en/lingma/introduction-of-lingma ，`format: docs`，默认 `product`。
  - `tencent-codebuddy`：腾讯官网，生产力 Agent 套件与 CodeBuddy，https://www.tencent.com/en-us/articles/2202350.html ，`format: article`，`company-official`。腾讯自报的使用率与编码时间数据属于公司自报，`limits` 或 `note` 要写明。
  - 扩展候选来自 `/home/lyc/ai-usage/discussion.md`：字节 BitsAI-CR、美团 CatPaw、百度文心快码、快手 L1/L2/L3 研发范式、爱奇艺 Kiwi Dev Hub、腾讯 TestMate、华为 CodeArts Doer。只有找到可直接打开的原始链接或可信报道链接时才登记；媒体报道标 `secondary`。每条主张同样核对原文，产品材料不能写成“内部实际做法”。
- [ ] **看到的结果**：`python3 -m matrix validate --data data` 退出 0，输出含至少 `3 sources`；`show` 输出中可见阿里或腾讯的主张，且产品材料在输出中带 `product` 证据标记。
- [ ] **验证 · 单元**：`python3 -m pytest -q` 通过。
- [ ] **验证 · 实时**：对登记的每个 URL 逐个 `curl -L -s -o /dev/null -w '%{http_code}'`，通过条件为全部 200 到 299；无法访问的候选不登记，或在 PR 说明的“未验证项”里列出并保持未登记状态。运行 `show <method_id>` 确认 product 来源的 `evidence` 文案出现在输出中。
- [ ] **验证 · 性能**：同 PR-2，基线取 PR-2 合入后的 `main` 实测值。
- [ ] **审阅门**：不需要。

## PR-7 派生统计与 Markdown 总矩阵

- [ ] **依赖**：PR-1 至 PR-6 全部合入后，从最新 `main` 开分支。
- [ ] **改动文件**：`matrix/derive.py`、`matrix/render_md.py`、`matrix/cli.py`、`tests/test_derive.py`、`tests/test_render_md.py`、`MATRIX.md`、`README.md`。
- [ ] **唯一变化**：新增 `python3 -m matrix build [--check] [--data data] [--out MATRIX.md]`。`derive.py` 按“数据口径”计算每个方法的 `source_count`、`group_count`、`claim_count`、`evidence_counts` 并排序；`render_md.py` 生成 `MATRIX.md`：顶部是总览表（共同问题、归并方法、来源覆盖、证据构成），下面每个方法一节，列出共同问题、方法、按来源类别分组的说法（原话、译文、转述标记、来源标题与链接、`locator`、证据分级、含义、适用条件、代价）。不带生成时间戳，输出可重复。`--check` 比对 `MATRIX.md` 与重新生成结果，不一致退出 1。
- [ ] **看到的结果**：`python3 -m matrix build` 生成 `MATRIX.md`；`python3 -m matrix build --check` 退出 0；总览表 6 行，按 `group_count` 降序、`source_count` 降序排列；每个方法下每个 claim 的原话与链接都可读。
- [ ] **验证 · 单元**：`python3 -m pytest -q` 通过。覆盖：同一来源多条主张时 `source_count` 只加 1；`group_count` 按不同来源类别计数；`evidence_counts` 按证据分级计数；方法排序符合规则；Markdown 表格字符 `|` 被转义；`paraphrase` 显示“转述”；重复生成结果逐字节相同；`build --check` 在 `MATRIX.md` 被手工改动后退出 1；仓库内 `MATRIX.md` 与当前数据一致。
- [ ] **验证 · 实时**：运行 `python3 -m matrix build --check`（通过条件：退出 0）；打开 `MATRIX.md`，通过条件：有 6 个方法章节，随机选 1 个方法，按 `data/claims/` 手工数出的 `source_count`、`group_count`、`claim_count` 与总览表一致，且该节包含至少一条来源链接。
- [ ] **验证 · 性能**：探针：对全量数据运行 `python3 -m matrix build --out /tmp/matrix-check.md` 5 次取中位数，并记录 `MATRIX.md` 字节数。基线：`main`（PR-6 合入后）没有 build 命令，在 PR 说明记录首次实测值。失败线：中位数 > 500 ms，或 `MATRIX.md` > 200 KB。
- [ ] **审阅门**：不需要。

## PR-8 交互式 HTML 矩阵页

- [ ] **依赖**：PR-7 合入后，从最新 `main` 开分支。
- [ ] **改动文件**：`matrix/render_html.py`、`matrix/cli.py`、`tests/test_render_html.py`、`README.md`、`docs/verification/pr-8.png`。
- [ ] **唯一变化**：`python3 -m matrix build` 同时输出 `dist/index.html`。单文件、内联 CSS 与 JS、不加载外部资源。页面包含：标题与统计；文本搜索；来源类别复选筛选；证据分级复选筛选；方法卡片按 PR-7 排序，卡片显示共同问题、方法、来源覆盖、证据构成，展开后按来源显示原话、译文、转述标记、含义、适用条件、代价、来源标题与链接、`locator`、`accessed`。筛选时只显示仍有至少一条匹配主张的方法，并在方法内只显示匹配的主张；无结果时显示空状态文案。展开按钮支持键盘操作，带 `aria-expanded`。
- [ ] **看到的结果**：`python3 -m matrix build` 后 `dist/index.html` 存在；本地打开可见 6 个方法卡片；搜索“验证”只剩包含该词的方法；勾选 `china-company` 后没有国内大厂主张的方法隐藏；展开任一方法可见原话与来源链接。
- [ ] **验证 · 单元**：`python3 -m pytest -q` 通过。覆盖：每个方法都有卡片；HTML 特殊字符被转义（fixture 中的 `<script>` 不以可执行标签出现）；页面不引用外部脚本或样式（扫描 `src=` 与 `href=` 的 http 链接只出现在来源链接）；筛选控件与空状态存在；所有 claim 的 `quote` 与来源 `url` 出现在可展开内容中。
- [ ] **验证 · 实时**：`python3 -m matrix build`，用 `python3 -m http.server 8765 --directory dist` 起服务，用无头浏览器（Windows Chrome 或 Playwright Chromium）打开 `http://localhost:8765/index.html`，执行并断言：(1) 初始可见方法卡片数为 6；(2) 搜索“验证”后可见卡片数与从数据算出的匹配数一致，且不包含无关方法；(3) 勾选 `china-company` 后可见方法都有至少一条该类别主张；(4) 清空筛选并展开 `verify-inside-loop`，页面文本包含其首条 claim 的 `quote`、`applies_when`、`limits` 与来源 `url`；(5) 截图保存为 `docs/verification/pr-8.png` 并在 PR 说明中给出。
- [ ] **验证 · 性能**：探针：`python3 -m matrix build` 5 次取中位数与 `stat -c %s dist/index.html`。基线：在 PR-7 合入后的 `main` 上先测 `build` 中位数并记录。失败线：`build` 中位数 > 2 倍基线或 > 1 s，或 `dist/index.html` > 300 KB。
- [ ] **审阅门**：需要。此 PR 改变交互，等所有者审阅通过后再合并。

## PR-9 CI 校验与站点产物

- [ ] **依赖**：PR-8 合入后，从最新 `main` 开分支。
- [ ] **改动文件**：`.github/workflows/ci.yml`、`README.md`。
- [ ] **唯一变化**：GitHub Actions 在 `push` 与 `pull_request` 时运行：Python 3.11，安装 PyYAML 与 pytest，依次执行 `python3 -m matrix validate --data data`、`python3 -m pytest -q`、`python3 -m matrix build --check`、`python3 -m matrix build`，并用 `actions/upload-artifact@v4` 上传 `dist/` 为 `matrix-site`。不发布 GitHub Pages（private 仓库在免费账户上不可用；公开部署等所有者决定）。
- [ ] **看到的结果**：PR 的检查列表出现该 workflow 且通过；Actions 运行里可下载 `matrix-site` 产物，解压后有 `index.html`。
- [ ] **验证 · 单元**：`python3 -c 'import yaml; yaml.safe_load(open(".github/workflows/ci.yml"))'` 退出 0；在本地按 workflow 顺序执行 `validate`、`pytest`、`build --check`，全部退出 0。
- [ ] **验证 · 实时**：推送分支后在 GitHub 上查看该次 workflow run；通过条件：运行结论为 success，且该次运行的 artifacts 列表包含名为 `matrix-site` 的产物。失败时把运行链接放进 PR 说明。
- [ ] **验证 · 性能**：探针：记录本地三条命令总耗时，以及该次 GitHub Actions run 的 wall time。基线：合入前 `main` 上本地三条命令总耗时先测。失败线：本地总耗时 > 2 倍基线，或 Actions 单次运行 > 5 min。
- [ ] **审阅门**：不需要。

## 未证明与不在范围

- 矩阵的“重复度”只是已收集样本内的覆盖情况，不是全行业统计。
- 视频来源的主张取决于能否拿到字幕或文字稿；拿不到就只能转述或省略。
- 公司自报指标（如腾讯公布的使用率与编码时间）未独立验证。
- 额外国内公司（字节、美团、百度、快手、爱奇艺等）是否有足够一手来源仍是未知。
- 矩阵是否真的帮助读者学习或改变做法，本计划不测量。
- 公开部署与自定义域名不在本计划内，需要所有者决定仓库是否公开。
