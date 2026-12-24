# 方法卡：align-goal-before-building

本页由 `python3 -m matrix cards build` 从 `data/method_cards/` 生成，请勿手工编辑。

## 概要

- **方法 id**：`align-goal-before-building`
- **状态**：草稿（`draft`）
- **共同问题**：Agent 不清楚要做什么，容易直接写偏。
- **归并方法**：先对齐目标再动手：写清意图、规格、边界和验收条件；大任务先拆阶段或出计划。
- **覆盖**：来源 11 · 类别 3 · 条目 21

## 来源与原文

### addy-osmani-ai-coding-workflow

- **标题**：My LLM coding workflow going into 2026
- **组织**：Google
- **作者**：Addy Osmani
- **类别**：`kol`
- **证据分级**：`first-party`
- **链接**：https://addyosmani.com/blog/ai-coding-workflow/

- **主张**：`kol-addy-workflow-spec-first`
  - **原文**：For a new project, I’ll describe the idea and ask the LLM to iteratively ask me questions until we’ve fleshed out requirements and edge cases. By the end, we compile this into a comprehensive spec.md - containing requirements, architecture decisions, data models, and even a testing strategy.
  - **译文**：新项目里，我会描述想法，让 LLM 反复向我提问，直到需求与边界情况都被厘清。最后我们把它整理成一份完整的 spec.md，包含需求、架构决策、数据模型，甚至测试策略。
  - **引用方式**：`direct`
  - **定位**：Start with a clear plan (specs before code)

### anthropic-sdlc-playbook

- **标题**：The AI-Native SDLC Playbook
- **组织**：Anthropic
- **作者**：Louis Claxton
- **类别**：`ai-vendor`
- **证据分级**：`first-party`
- **链接**：https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf

- **主张**：`anthropic-intent-artifact`
  - **原文**：The originator brainstorms with Claude and writes the result down as intent.md, a proto-spec in the originator's own terms. The artifact contains what is wanted, why, and under which constraints.
  - **译文**：提出者与 Claude 一起头脑风暴，把结果写成 intent.md，一份用提出者自己的话写的准规格文档。这份文档包含想要什么、为什么，以及在哪些约束下完成。
  - **引用方式**：`direct`
  - **定位**：Stage 1: Plan — Capture as intent.md (AI-native), p. 11
- **主张**：`anthropic-plan-mode-default`
  - **原文**：Engineers start Claude Code sessions in plan mode, give Claude the approved spec.md from Stage 2: Design, and let it interview them, iterating on the plan until the engineer is happy with it.
  - **译文**：工程师在 plan mode 下启动 Claude Code 会话，把 Stage 2 设计阶段批准的 spec.md 交给 Claude，让它向自己提问，并不断迭代计划，直到工程师满意。
  - **引用方式**：`direct`
  - **定位**：Stage 3: Build — Claude Code plan mode as the default starting point, p. 19

### boris-cherny-lex-507

- **标题**：Anthropic, Claude, Claude Code, AI Agents & the Future of Programming \| Lex Fridman Podcast #507
- **组织**：Anthropic
- **作者**：Boris Cherny
- **类别**：`kol`
- **证据分级**：`first-party`
- **链接**：https://lexfridman.com/boris-cherny-katelyn-lesse-transcript/

- **主张**：`kol-boris-no-planning-limit`
  - **原文**：We spend all this time planning and making these really detailed specs up front. And now this is all gone. I don’t do planning with Claude. I just tell it broadly to do stuff.
  - **译文**：过去我们花大量时间做规划、写非常详细的前置规格。现在这些都没了。我不和 Claude 做规划，只是宽泛地告诉它要做什么。
  - **引用方式**：`direct`
  - **定位**：(00:24:16)

### cursor-agent-best-practices

- **标题**：Best practices for coding with agents
- **组织**：Cursor
- **作者**：Lee Robinson
- **类别**：`ai-vendor`
- **证据分级**：`product`
- **链接**：https://cursor.com/blog/agent-best-practices

- **主张**：`cursor-plan-before-coding`
  - **原文**：The most impactful change you can make is planning before coding.
  - **译文**：你能做的最有影响的改变，是在编码之前先做计划。
  - **引用方式**：`direct`
  - **定位**：Start with plans
- **主张**：`cursor-specific-prompts`
  - **原文**：The agent's success rate improves significantly with specific instructions. Compare "add tests for auth.ts" with "Write a test case for auth.ts covering the logout edge case, using the patterns in __tests__/ and avoiding mocks."
  - **译文**：指令越具体，Agent 的成功率提升越显著。比较“给 auth.ts 加测试”和“参照 __tests__/ 里现有的写法、避免 mock，为 auth.ts 写一个覆盖登出边界场景的测试用例”。
  - **引用方式**：`direct`
  - **定位**：Developing your workflow — They write specific prompts
- **主张**：`cursor-plan-mode-review`
  - **原文**：Plans open as Markdown files you can edit directly to remove unnecessary steps, adjust the approach, or add context the agent missed.
  - **译文**：计划会以 Markdown 文件打开，你可以直接编辑，删掉不必要的步骤、调整方案，或补充 Agent 漏掉的上下文。
  - **引用方式**：`direct`
  - **定位**：Start with plans — Using Plan Mode

### geoffrey-huntley-ralph

- **标题**：Ralph
- **组织**：Independent
- **作者**：Geoffrey Huntley
- **类别**：`kol`
- **证据分级**：`first-party`
- **链接**：https://ghuntley.com/ralph

- **主张**：`kol-huntley-spec-conversation`
  - **原文**：Specs are formed through a conversation with the agent at the beginning phase of a project. Instead of asking the agent to implement the project, what you want to do is have a long conversation with the LLM about your requirements for what you're about to implement. Once your agent has a decent understanding of the task to be done, it's at that point that you issue a prompt to write the specifications out, one per file, in the specifications folder.
  - **译文**：规格来自项目开始时与 agent 的对话。先别让 agent 实现项目，而是就你要做的事与 LLM 长谈需求；等它足够理解任务后，再让它把规格按文件写进 specifications 目录。
  - **引用方式**：`direct`
  - **定位**：first some fundamentals

### google-gemini-code-assist

- **标题**：Unleash Your Development Superpowers: Refining the Core Coding Experience
- **组织**：Google
- **作者**：Divyansh Chaturvedi, Nikhil Kapoor
- **类别**：`global-company`
- **证据分级**：`product`
- **链接**：https://developers.googleblog.com/unleash-your-development-superpowers-refining-the-core-coding-experience/

- **主张**：`google-gemini-code-assist-plan-approval`
  - **原文**：The agent analyzes your request, proposes a multi-step plan for your approval and then executes it.
  - **译文**：代理会分析你的请求，提出一份多步计划供你批准，然后再执行。
  - **引用方式**：`direct`
  - **定位**：正文功能列表 / Agent Mode with Auto Approve 条目

### kent-beck-augmented-coding

- **标题**：Augmented Coding: Beyond the Vibes
- **组织**：Independent
- **作者**：Kent Beck
- **类别**：`kol`
- **证据分级**：`first-party`
- **链接**：https://newsletter.kentbeck.com/p/augmented-coding-beyond-the-vibes

- **主张**：`kol-kent-plan-md-go`
  - **原文**：Always follow the instructions in plan.md. When I say "go", find the next unmarked test in plan.md, implement the test, then implement only enough code to make that test pass.
  - **译文**：始终遵循 plan.md 中的指令。当我说“go”时，在 plan.md 里找到下一个未标记的测试，实现该测试，然后只写让该测试通过的最小代码。
  - **引用方式**：`direct`
  - **定位**：Appendix 1: System Prompt

### meta-forum-ai-native

- **标题**：How Meta Built Forum With AI-Native Engineering
- **组织**：Meta
- **作者**：Shengbo Guo, Bohou Luo, Shubhojeet Sarkar, Vivian Qu, Max (Xiangjun) Fan, Prerna Jain, Mike Plumpe, Chinmay Abhyankar, Rish Tandon
- **类别**：`global-company`
- **证据分级**：`first-party`
- **链接**：https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/

- **主张**：`meta-forum-ai-native-planning-spec`
  - **原文**：Planning as technical specification: Agentic execution requires extreme precision. Ambiguity that an engineer might resolve through intuition results in agent failure. We invested in rigorous upstream decomposition and machine-readable context, which tightened the engineering loop for engineers and agents alike.
  - **译文**：把计划当作技术规格：代理执行需要极高的精确度。人类工程师可以靠直觉消解的二义性，会导致代理失败。我们投入做严格的上游分解和机器可读的上下文，让工程师和代理的循环都更紧凑。
  - **引用方式**：`direct`
  - **定位**：From Human-In-The-Loop to Human-On-The-Loop / Planning as technical specification 段

### mitchell-hashimoto-ai-adoption

- **标题**：My AI Adoption Journey
- **组织**：Independent
- **作者**：Mitchell Hashimoto
- **类别**：`kol`
- **证据分级**：`first-party`
- **链接**：https://mitchellh.com/writing/my-ai-adoption-journey

- **主张**：`kol-mitchell-small-tasks`
  - **原文**：Break down sessions into separate clear, actionable tasks. Don't try to "draw the owl" in one mega session.
  - **译文**：把会话拆成一个个清晰、可执行的任务。别想在一个巨型会话里“一步画出猫头鹰”。
  - **引用方式**：`direct`
  - **定位**：Step 2: Reproduce Your Own Work

### openai-codex-usage

- **标题**：How OpenAI uses Codex
- **组织**：OpenAI
- **作者**：未提供
- **类别**：`ai-vendor`
- **证据分级**：`company-official`
- **链接**：https://openai.com/business/learn/how-openai-uses-codex/

- **主张**：`openai-ask-mode-plan`
  - **原文**：For large changes, start by prompting Codex for an implementation plan using Ask mode, which then becomes the input for follow-up prompts when you switch to Code Mode. This two-step flow keeps Codex grounded and helps avoid errors in its output.
  - **译文**：对于较大的改动，先在 Ask 模式里让 Codex 给出实施计划，这个计划再作为切换到 Code 模式后继续提问的输入。这个两步流程让 Codex 有据可依，帮助减少输出中的错误。
  - **引用方式**：`direct`
  - **定位**：Best practices — Start with Ask Mode
- **主张**：`openai-well-scoped-tasks`
  - **原文**：Codex works best with well-scoped tasks that would take you or a teammate about an hour to complete or a few hundred lines of code to implement.
  - **译文**：Codex 最适合范围清晰的任务：工作量大约相当于你或同事一小时能完成，或实现代码约几百行。
  - **引用方式**：`direct`
  - **定位**：Best practices — Start with Ask Mode

### poteto-pstack

- **标题**：pstack
- **组织**：Cursor
- **作者**：Lauren Tan (Poteto)
- **类别**：`kol`
- **证据分级**：`first-party`
- **链接**：https://github.com/cursor/plugins/tree/main/pstack

- **主张**：`kol-poteto-pstack-align-goal`
  - **原文**：personally, i don't believe in planning. the best spec is code.
  - **译文**：就个人而言，我不信规划。最好的规格就是代码。
  - **引用方式**：`direct`
  - **定位**：README.md, section 'why are there no planning skills?'

## 可执行条目

### step

- **step-intent-md**：提出者与 Claude 头脑风暴，把结果写成 intent.md，一份用提出者自己的话写的准规格。
  - **claim_id**：`anthropic-intent-artifact`
  - **来源**：`anthropic-sdlc-playbook`
  - **定位**：Stage 1: Plan — Capture as intent.md (AI-native), p. 11
- **step-plan-mode-interview**：工程师在 plan mode 下启动 Claude Code 会话，把已批准的 spec.md 交给 Claude，让它向自己提问，并迭代计划直到工程师满意。
  - **claim_id**：`anthropic-plan-mode-default`
  - **来源**：`anthropic-sdlc-playbook`
  - **定位**：Stage 3: Build — Claude Code plan mode as the default starting point, p. 19
- **step-plan-before-coding**：把“编码前先做计划”当作你能做出的影响最大的改变。
  - **claim_id**：`cursor-plan-before-coding`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Start with plans
- **step-ask-mode-plan**：大改动先在 Ask 模式让 Codex 给出实施计划，再切到 Code 模式，以该计划作为后续提示的输入。
  - **claim_id**：`openai-ask-mode-plan`
  - **来源**：`openai-codex-usage`
  - **定位**：Best practices — Start with Ask Mode
- **step-plan-approval**：让 Agent 分析请求、提出多步计划供人批准，然后再执行。
  - **claim_id**：`google-gemini-code-assist-plan-approval`
  - **来源**：`google-gemini-code-assist`
  - **定位**：正文功能列表 / Agent Mode with Auto Approve 条目
- **step-plan-md-go**：始终遵循 plan.md 的指令；当人说“go”时，找到下一个未标记测试，实现该测试，然后只写让该测试通过的最小代码。
  - **claim_id**：`kol-kent-plan-md-go`
  - **来源**：`kent-beck-augmented-coding`
  - **定位**：Appendix 1: System Prompt
- **step-spec-conversation**：项目开始时先就需求与 Agent 长谈，而不是让它实现项目；等它足够理解任务后，再提示把规格按文件写进 specifications 目录，一个文件一份。
  - **claim_id**：`kol-huntley-spec-conversation`
  - **来源**：`geoffrey-huntley-ralph`
  - **定位**：first some fundamentals
- **step-technical-spec**：把计划当作技术规格：Agent 执行需要极高精确度，因此投入严格的上游分解和机器可读的上下文。
  - **claim_id**：`meta-forum-ai-native-planning-spec`
  - **来源**：`meta-forum-ai-native`
  - **定位**：From Human-In-The-Loop to Human-On-The-Loop / Planning as technical specification 段

### prompt

- **prompt-specific-instructions**：指令越具体，Agent 成功率提升越显著：例如写“参照 __tests__/ 的写法、避免 mock，为 auth.ts 写覆盖登出边界场景的测试用例”，而不是“给 auth.ts 加测试”。
  - **claim_id**：`cursor-specific-prompts`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Developing your workflow — They write specific prompts
- **prompt-iterative-questions**：先描述想法，请 LLM 反复向你提问，直到需求和边界情况都被厘清。
  - **claim_id**：`kol-addy-workflow-spec-first`
  - **来源**：`addy-osmani-ai-coding-workflow`
  - **定位**：Start with a clear plan (specs before code)

### template

- **template-intent-md**：intent.md 包含：想要什么、为什么，以及在哪些约束下完成。
  - **claim_id**：`anthropic-intent-artifact`
  - **来源**：`anthropic-sdlc-playbook`
  - **定位**：Stage 1: Plan — Capture as intent.md (AI-native), p. 11
- **template-markdown-plan**：计划以可直接编辑的 Markdown 文件打开：删掉不必要的步骤、调整方案，或补充 Agent 漏掉的上下文。
  - **claim_id**：`cursor-plan-mode-review`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Start with plans — Using Plan Mode
- **template-spec-md**：spec.md 包含：需求、架构决策、数据模型，甚至测试策略。
  - **claim_id**：`kol-addy-workflow-spec-first`
  - **来源**：`addy-osmani-ai-coding-workflow`
  - **定位**：Start with a clear plan (specs before code)
- **template-plan-md**：plan.md 是执行依据：指令写在 plan.md 里，未标记测试也在其中，执行时找下一个未标记测试。
  - **claim_id**：`kol-kent-plan-md-go`
  - **来源**：`kent-beck-augmented-coding`
  - **定位**：Appendix 1: System Prompt

### check

- **check-plan-approval**：执行前确认：多步计划已提交审批。
  - **claim_id**：`google-gemini-code-assist-plan-approval`
  - **来源**：`google-gemini-code-assist`
  - **定位**：正文功能列表 / Agent Mode with Auto Approve 条目
- **check-test-pass-boundary**：单步完成检查：下一个未标记测试已实现，并且只写了让它通过所需的最小代码。
  - **claim_id**：`kol-kent-plan-md-go`
  - **来源**：`kent-beck-augmented-coding`
  - **定位**：Appendix 1: System Prompt

### failure_signal

- **failure-ambiguity**：规格里留有工程师靠直觉才能消解的二义性，会导致 Agent 失败。
  - **claim_id**：`meta-forum-ai-native-planning-spec`
  - **来源**：`meta-forum-ai-native`
  - **定位**：From Human-In-The-Loop to Human-On-The-Loop / Planning as technical specification 段
- **failure-mega-session**：试图在一个巨型会话里“一步画出猫头鹰”，而不是把会话拆成清晰、可执行的任务。
  - **claim_id**：`kol-mitchell-small-tasks`
  - **来源**：`mitchell-hashimoto-ai-adoption`
  - **定位**：Step 2: Reproduce Your Own Work

### applies_when

- **applies-well-scoped-task**：任务范围清晰、约一人一小时可完成，或代码量约几百行时，Codex 表现最好。
  - **claim_id**：`openai-well-scoped-tasks`
  - **来源**：`openai-codex-usage`
  - **定位**：Best practices — Start with Ask Mode

### limit

- **limit-no-planning-poteto**：反例：pstack 作者个人不信规划，认为最好的规格就是代码。
  - **claim_id**：`kol-poteto-pstack-align-goal`
  - **来源**：`poteto-pstack`
  - **定位**：README.md, section 'why are there no planning skills?'
- **limit-no-planning-boris**：反例：Boris Cherny 说过去花大量时间做前置规划和详细规格，现在这些都没了；他不和 Claude 做规划，只是宽泛地告诉它要做什么。
  - **claim_id**：`kol-boris-no-planning-limit`
  - **来源**：`boris-cherny-lex-507`
  - **定位**：(00:24:16)

## 共同点

- 动手前先把目标写成可审阅的工件（intent.md、spec.md 或规格文件），而不是直接让 Agent 开写。
  - **claim_ids**：`anthropic-intent-artifact`, `kol-addy-workflow-spec-first`, `kol-huntley-spec-conversation`, `meta-forum-ai-native-planning-spec`
- 编码前的计划或规格由人审阅、编辑、批准，或通过问答迭代到人满意。
  - **claim_ids**：`anthropic-plan-mode-default`, `cursor-plan-mode-review`, `google-gemini-code-assist-plan-approval`
- 任务较大时先出实施计划或先缩小范围、拆分会话。
  - **claim_ids**：`cursor-plan-before-coding`, `openai-ask-mode-plan`, `openai-well-scoped-tasks`, `kol-mitchell-small-tasks`
- 开工前澄清歧义与边界情况：通过提问对话补齐需求，或把计划拆到无歧义、机器可读。
  - **claim_ids**：`anthropic-plan-mode-default`, `kol-addy-workflow-spec-first`, `kol-huntley-spec-conversation`, `meta-forum-ai-native-planning-spec`

## 对比

| 维度 | 差异 | claim_ids |
|---|---|---|
| `completion_judge` | 计划阶段的完成判据是人工认可或批准：Anthropic 迭代到工程师满意，Google Gemini 的计划须经批准才执行。 | `anthropic-plan-mode-default`, `google-gemini-code-assist-plan-approval` |
| `completion_judge` | Kent Beck 以人说“go”后下一个未标记测试通过为每一步的完成边界。 | `kol-kent-plan-md-go` |
| `completion_judge` | OpenAI 把 Ask 模式产出的实施计划直接作为后续 Code 模式提示的输入，未写人工批准环节。 | `openai-ask-mode-plan` |
| `loop_mechanism` | Anthropic 在 plan mode 里让 Claude 向工程师提问并迭代计划；Addy Osmani 让 LLM 迭代反问直到需求与边界清楚；Geoffrey Huntley 先长谈需求再让 Agent 把规格按文件写出。 | `anthropic-plan-mode-default`, `kol-addy-workflow-spec-first`, `kol-huntley-spec-conversation` |
| `loop_mechanism` | Cursor 的计划是可直接编辑的 Markdown 文件；Kent Beck 由人说“go”驱动下一个未标记测试的循环；Google Gemini 先给出多步计划待批准再执行。 | `cursor-plan-mode-review`, `kol-kent-plan-md-go`, `google-gemini-code-assist-plan-approval` |
| `verification_surface` | 可见的验证面不同：Kent Beck 用 plan.md 里的测试通过作为实现边界（只写让测试通过的最小代码）；Anthropic、Cursor、Google Gemini 用人对计划或规格的审阅、编辑和批准。 | `kol-kent-plan-md-go`, `anthropic-plan-mode-default`, `cursor-plan-mode-review`, `google-gemini-code-assist-plan-approval` |
| `verification_surface` | Meta 要求计划达到技术规格精度，强调严格上游分解与机器可读上下文；OpenAI 用计划作为后续提示输入来让 Codex 有据可依，未给出量化验收检查。 | `meta-forum-ai-native-planning-spec`, `openai-ask-mode-plan` |
| `target_form` | 文档工件不同：Anthropic 是 intent.md（想要什么、为什么、约束）与批准的 spec.md；Addy Osmani 是 spec.md（需求、架构决策、数据模型、测试策略）；Geoffrey Huntley 是 specifications 目录下每文件一份规格。 | `anthropic-intent-artifact`, `anthropic-plan-mode-default`, `kol-addy-workflow-spec-first`, `kol-huntley-spec-conversation` |
| `target_form` | 执行契约不同：Kent Beck 是带未标记测试的 plan.md；Cursor 是可编辑的 Markdown 计划；Google Gemini 是 Agent 提出的多步计划；OpenAI 是 Ask 模式产出的实施计划。 | `kol-kent-plan-md-go`, `cursor-plan-mode-review`, `google-gemini-code-assist-plan-approval`, `openai-ask-mode-plan` |
| `failure_signals_costs` | Meta 指出工程师靠直觉能消解的二义性会导致 Agent 失败，因此要投入严格上游分解和机器可读上下文。 | `meta-forum-ai-native-planning-spec` |
| `failure_signals_costs` | 反例：Poteto 个人不信规划，认为最好的规格是代码；Boris Cherny 说不再做前置详细规划，只宽泛告诉 Claude 要做什么。 | `kol-poteto-pstack-align-goal`, `kol-boris-no-planning-limit` |
| `failure_signals_costs` | Mitchell Hashimoto 警告不要在一个巨型会话里“一步画出猫头鹰”，要把会话拆成清晰、可执行的任务。 | `kol-mitchell-small-tasks` |
| `failure_signals_costs` | OpenAI 的经验是 Codex 最适合约一小时或几百行的清晰任务，更大的改动先出计划或控制范围。 | `openai-well-scoped-tasks`, `openai-ask-mode-plan` |
| `evidence_grade` | 一手实践记录（first-party）：Anthropic SDLC 手册、Meta 论坛工程博客，以及 Addy Osmani、Kent Beck、Geoffrey Huntley、Mitchell Hashimoto、Poteto、Boris Cherny 的本人文章、仓库或访谈。 | `anthropic-intent-artifact`, `meta-forum-ai-native-planning-spec`, `kol-addy-workflow-spec-first`, `kol-kent-plan-md-go`, `kol-huntley-spec-conversation`, `kol-mitchell-small-tasks`, `kol-poteto-pstack-align-goal`, `kol-boris-no-planning-limit` |
| `evidence_grade` | 产品与官方材料：OpenAI 的 Codex 使用说明属公司官方，Cursor 博客与 Google Gemini 功能说明属产品材料，只说明能力与建议，不证明团队实际效果。 | `openai-ask-mode-plan`, `cursor-plan-before-coding`, `google-gemini-code-assist-plan-approval` |

## nstack 候选

**目标路径**：`skills/poteto-mode/playbooks/feature.md`

**改动**：在 feature 流程开头、architect 与派工之前加入“先对齐目标再动手”步骤，并顺延后续编号：非平凡改动先写 intent/spec（想要什么、为什么、约束），大改动先经 Ask/Plan 模式产出可编辑计划并等人批准，指令写具体、任务控制在约一人一小时或几百行以内；一两个文件且做法显然的小改动按 multi-phase-plan.md step 1 跳过计划，强模型加自动验证链的场景按限制说明放宽。

**片段**：

```
2. Align the goal before building. For non-trivial work:
   - Write down what is wanted, why, and under which constraints (intent.md); for new or non-trivial work let the model interview you until requirements and edge cases are settled, then compile a spec.md.
   - For large changes, get an implementation plan first (Ask/Plan mode), edit the reviewable Markdown plan directly, and iterate until you approve it before code is written.
   - Name the file, edge case, and existing patterns in each prompt; keep each task near an hour of human work or a few hundred lines, or split it.
   - Keep plan.md as the shared contract: on "go", implement the next unmarked test, then only enough code to make it pass.
```

**验证**：在 nstack 干净 worktree（从 origin/main 新建分支）应用后检查：feature.md 步骤编号连续且内部引用有效；运行 UPSTREAM.md 列出的检查（node task-window/tools/verify-design.mjs、./bin/nat status、./bin/nat lifecycle 冒烟）；对一个非平凡任务干跑，确认 agent 在 architect/派工前先产出 intent/spec 或可编辑计划并等待批准，再进入实现；记录改动前后 feature.md 行数与字节数。
