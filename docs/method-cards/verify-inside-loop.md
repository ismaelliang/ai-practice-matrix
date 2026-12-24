# 方法卡：verify-inside-loop

本页由 `python3 -m matrix cards build` 从 `data/method_cards/` 生成，请勿手工编辑。

## 概要

- **方法 id**：`verify-inside-loop`
- **状态**：草稿（`draft`）
- **共同问题**：生成结果无法确认是否真的可用。
- **归并方法**：让代理在循环里自测并修正：跑测试、构建、浏览器或其他可观察检查，再交给人审。
- **覆盖**：来源 4 · 类别 3 · 条目 32

## 来源与原文

### addy-osmani-outer-loop

- **标题**：Own the Outer Loop
- **组织**：Google
- **作者**：Addy Osmani
- **类别**：`kol`
- **证据分级**：`first-party`
- **链接**：https://addyosmani.com/blog/own-the-outer-loop/

- **主张**：`kol-addy-outer-independent-check`
  - **原文**：Wrap that harness in a repeatable cycle - investigate, implement, verify, repeat - where an independent check, not the model’s own say-so, decides when the work is done.
  - **译文**：把工具链包进一个可重复的循环：调查、实现、验证、重复；由独立检查而不是模型自报来决定工作何时完成。
  - **引用方式**：`direct`
  - **定位**：Own the Outer Loop, opening section (harness and loop definition)

### anthropic-sdlc-playbook

- **标题**：The AI-Native SDLC Playbook
- **组织**：Anthropic
- **作者**：Louis Claxton
- **类别**：`ai-vendor`
- **证据分级**：`first-party`
- **链接**：https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf

- **主张**：`anthropic-quantifiable-target`
  - **原文**：State a target and make it quantifiable so Claude can check the work without asking you, for example: "All tests in test_status.py pass," "the screenshot matches the attached mock," or "the endpoint returns 200 with the new field".
  - **译文**：设定一个可量化的目标，让 Claude 不用问你就能检查工作，例如：“test_status.py 里的所有测试通过”“截图与附上的设计稿一致”或“端点返回 200 并包含新字段”。
  - **引用方式**：`direct`
  - **定位**：Stage 4: Test — How to execute it (step 3), p. 32
- **主张**：`anthropic-feedback-loop`
  - **原文**：Always give Claude a way to verify its own work, whether tests, a build, or a screenshot diff. A session checks its own work and fixes its own mistakes before an engineer sees them.
  - **译文**：始终给 Claude 一种验证自己工作的方式，不管是测试、构建还是截图对比。会话在工程师看到结果之前先检查并修正自己的错误。
  - **引用方式**：`direct`
  - **定位**：Stage 4: Test — Give Claude a feedback loop, p. 31

### cursor-agent-best-practices

- **标题**：Best practices for coding with agents
- **组织**：Cursor
- **作者**：Lee Robinson
- **类别**：`ai-vendor`
- **证据分级**：`product`
- **链接**：https://cursor.com/blog/agent-best-practices

- **主张**：`cursor-iterate-tests`
  - **原文**：Agents perform best when they have a clear target to iterate against. Tests allow the agent to make changes, evaluate results, and incrementally improve until it succeeds.
  - **译文**：当 Agent 有清晰的目标可以反复对照时表现最好。测试让 Agent 能做出改动、评估结果，并逐步改进直到成功。
  - **引用方式**：`direct`
  - **定位**：Common workflows — Test-driven development
- **主张**：`cursor-browser-verify`
  - **原文**：The agent can also control a browser to take its own screenshots, test applications, and verify visual changes.
  - **译文**：Agent 还可以控制浏览器，自己截图、测试应用并验证视觉改动。
  - **引用方式**：`direct`
  - **定位**：Including images — Visual debugging
- **主张**：`cursor-hook-until-tests-pass`
  - **原文**：One powerful pattern is using skills to create agents that run for extended periods, iterating until they achieve a goal. Here's how you might build a hook that keeps an agent working until all tests pass.
  - **译文**：一个强大的模式是用 Skills 创建运行时间较长的 Agent，持续迭代直到达成目标。下面展示如何构建一个 hook，让 Agent 一直工作到所有测试通过。
  - **引用方式**：`direct`
  - **定位**：Extending the agent — Skills: Dynamic capabilities and workflows — Example: Long-running agent loop
- **主张**：`cursor-verifiable-goals`
  - **原文**：Agents can't fix what they don't know about. Use typed languages, configure linters, and write tests. Give the agent clear signals for whether changes are correct.
  - **译文**：Agent 无法修复它不知道的问题。使用带类型的语言、配置 linter、编写测试，给 Agent 清晰的信号来判断改动是否正确。
  - **引用方式**：`direct`
  - **定位**：Developing your workflow — They provide verifiable goals

### meta-forum-ai-native

- **标题**：How Meta Built Forum With AI-Native Engineering
- **组织**：Meta
- **作者**：Shengbo Guo, Bohou Luo, Shubhojeet Sarkar, Vivian Qu, Max (Xiangjun) Fan, Prerna Jain, Mike Plumpe, Chinmay Abhyankar, Rish Tandon
- **类别**：`global-company`
- **证据分级**：`first-party`
- **链接**：https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/

- **主张**：`meta-forum-ai-native-verification-bar`
  - **原文**：Compiling isn’t the finish line — a task is complete only once automated tests and visual checks have passed. Agents check their own work before an engineer sees it, which means what reaches review is a smaller set of higher-confidence results rather than a pile of output to sift through.
  - **译文**：编译通过不是终点——只有自动化测试和视觉检查都通过，任务才算完成。代理在工程师看到之前先检查自己的工作，因此到达评审环节的是更少但置信度更高的结果，而不是一堆待筛选的产出。
  - **引用方式**：`direct`
  - **定位**：From Human-In-The-Loop to Human-On-The-Loop / So we set the bar at verification 段
- **主张**：`meta-forum-ai-native-stress-testing`
  - **原文**：Instead, we set up repeatable stress scenarios that mimic real user behavior (aggressive scrolling, random group browsing, rapid navigation, repeated media loading) and ran them routinely across builds. Because these runs produce consistent signals (crashes, memory growth, page faults, UI regressions), the agent can triage anomalies, narrow to the triggering sequence, and then investigate the root cause.
  - **译文**：相反，我们设置可重复的压力场景来模拟真实用户行为（快速滚动、随机浏览群组、快速跳转、反复加载媒体），并在各构建版本上例行运行。由于这些运行会产生一致信号（崩溃、内存增长、缺页、UI 回归），代理可以分流异常、缩小触发序列范围并调查根因。
  - **引用方式**：`direct`
  - **定位**：Finding Real Bugs With AI Stress Testing / 第 1 段

## 可执行条目

### step

- **step-quantify-target**：先陈述目标并把它变得可量化，让 agent 不用追问就能检查工作，例如 "All tests in test_status.py pass"、"the screenshot matches the attached mock" 或 "the endpoint returns 200 with the new field"。
  - **claim_id**：`anthropic-quantifiable-target`
  - **来源**：`anthropic-sdlc-playbook`
  - **定位**：Stage 4: Test — How to execute it (step 3), p. 32
- **step-give-verify-loop**：始终给 agent 一种验证自己工作的方式（测试、构建或截图对比），让会话在工程师看到之前检查自己的工作并修正自己的错误。
  - **claim_id**：`anthropic-feedback-loop`
  - **来源**：`anthropic-sdlc-playbook`
  - **定位**：Stage 4: Test — Give Claude a feedback loop, p. 31
- **step-iterate-against-tests**：把测试当作清晰目标：让 agent 做出改动、评估结果，并逐步改进直到成功。
  - **claim_id**：`cursor-iterate-tests`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Common workflows — Test-driven development
- **step-browser-check**：需要界面或视觉验证时，让 agent 控制浏览器自己截图、测试应用并验证视觉改动。
  - **claim_id**：`cursor-browser-verify`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Including images — Visual debugging
- **step-hook-until-tests-pass**：需要长循环时，用 skill 构建长时间运行的 agent，并配置 hook 让 agent 持续工作到所有测试通过。
  - **claim_id**：`cursor-hook-until-tests-pass`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Extending the agent — Skills: Dynamic capabilities and workflows — Example: Long-running agent loop
- **step-clear-signals**：使用带类型的语言、配置 linter 并编写测试，给 agent 判断改动是否正确的清晰信号。
  - **claim_id**：`cursor-verifiable-goals`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Developing your workflow — They provide verifiable goals
- **step-verification-bar**：把完成标准定在验证上：自动化测试和视觉检查都通过，任务才算完成；让 agent 在工程师看到之前先检查自己的工作。
  - **claim_id**：`meta-forum-ai-native-verification-bar`
  - **来源**：`meta-forum-ai-native`
  - **定位**：From Human-In-The-Loop to Human-On-The-Loop / So we set the bar at verification 段
- **step-stress-scenarios**：设置可重复的压力场景来模拟真实用户行为（快速滚动、随机浏览群组、快速跳转、反复加载媒体），在各构建版本上例行运行，让 agent 分流异常、缩小触发序列并调查根因。
  - **claim_id**：`meta-forum-ai-native-stress-testing`
  - **来源**：`meta-forum-ai-native`
  - **定位**：Finding Real Bugs With AI Stress Testing / 第 1 段
- **step-outer-loop**：把工具链包进可重复循环：investigate → implement → verify → repeat；由独立检查而不是模型自报决定工作何时完成。
  - **claim_id**：`kol-addy-outer-independent-check`
  - **来源**：`addy-osmani-outer-loop`
  - **定位**：Own the Outer Loop, opening section (harness and loop definition)

### prompt

- **prompt-target-examples**：把量化目标交给 agent 自检："All tests in test_status.py pass"、"the screenshot matches the attached mock"、"the endpoint returns 200 with the new field"。
  - **claim_id**：`anthropic-quantifiable-target`
  - **来源**：`anthropic-sdlc-playbook`
  - **定位**：Stage 4: Test — How to execute it (step 3), p. 32
- **prompt-clear-signals**：给 agent 清晰信号：使用带类型的语言、配置 linter、编写测试；agent 无法修复它不知道的问题。
  - **claim_id**：`cursor-verifiable-goals`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Developing your workflow — They provide verifiable goals
- **prompt-independent-check**：规定完成条件时写明：由独立检查而不是模型自己的说法（the model’s own say-so）决定工作何时完成。
  - **claim_id**：`kol-addy-outer-independent-check`
  - **来源**：`addy-osmani-outer-loop`
  - **定位**：Own the Outer Loop, opening section (harness and loop definition)

### template

- **template-iteration-loop**：迭代模板：目标 = 清晰目标（如测试）；每轮 = 做出改动 → 评估结果 → 逐步改进，直到成功。
  - **claim_id**：`cursor-iterate-tests`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Common workflows — Test-driven development
- **template-stress-scenario**：压力场景模板：行为 = 模拟真实用户的可重复操作（快速滚动 / 随机浏览群组 / 快速跳转 / 反复加载媒体）；运行 = 在各构建版本上例行执行；信号 = 崩溃 / 内存增长 / 缺页 / UI 回归；处理 = 分流异常 → 缩小触发序列 → 调查根因。
  - **claim_id**：`meta-forum-ai-native-stress-testing`
  - **来源**：`meta-forum-ai-native`
  - **定位**：Finding Real Bugs With AI Stress Testing / 第 1 段

### check

- **check-self-check-before-review**：交审前确认：会话已经在工程师看到结果之前检查自己的工作并修正自己的错误。
  - **claim_id**：`anthropic-feedback-loop`
  - **来源**：`anthropic-sdlc-playbook`
  - **定位**：Stage 4: Test — Give Claude a feedback loop, p. 31
- **check-tests-pass-loop**：长循环的退出检查：所有测试通过（hook 保持 agent 工作到所有测试通过）。
  - **claim_id**：`cursor-hook-until-tests-pass`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Extending the agent — Skills: Dynamic capabilities and workflows — Example: Long-running agent loop
- **check-completion-bar**：完成检查：编译通过不是终点；只有自动化测试和视觉检查都通过，任务才算完成。
  - **claim_id**：`meta-forum-ai-native-verification-bar`
  - **来源**：`meta-forum-ai-native`
  - **定位**：From Human-In-The-Loop to Human-On-The-Loop / So we set the bar at verification 段
- **check-independent-verdict**：完成检查：工作何时完成由独立检查决定，而不是模型的自我说法。
  - **claim_id**：`kol-addy-outer-independent-check`
  - **来源**：`addy-osmani-outer-loop`
  - **定位**：Own the Outer Loop, opening section (harness and loop definition)

### failure_signal

- **failure-compile-finish**：把编译通过当成终点（Compiling isn’t the finish line）。
  - **claim_id**：`meta-forum-ai-native-verification-bar`
  - **来源**：`meta-forum-ai-native`
  - **定位**：From Human-In-The-Loop to Human-On-The-Loop / So we set the bar at verification 段
- **failure-model-say-so**：由模型自己的说法（the model’s own say-so）宣布完成，而不是独立检查。
  - **claim_id**：`kol-addy-outer-independent-check`
  - **来源**：`addy-osmani-outer-loop`
  - **定位**：Own the Outer Loop, opening section (harness and loop definition)
- **failure-unknown-problem**：缺少类型检查、linter 或测试，导致 agent 看不到错误——它无法修复它不知道的问题（Agents can't fix what they don't know about）。
  - **claim_id**：`cursor-verifiable-goals`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Developing your workflow — They provide verifiable goals
- **failure-no-verify-way**：没有给 agent 任何验证自己工作的方式（测试、构建或截图对比），它就无法在交审前检查并修正自己的错误。
  - **claim_id**：`anthropic-feedback-loop`
  - **来源**：`anthropic-sdlc-playbook`
  - **定位**：Stage 4: Test — Give Claude a feedback loop, p. 31

### applies_when

- **applies-when-verify-way**：任务有测试、构建或截图对比可作为验证方式时适用。
  - **claim_id**：`anthropic-feedback-loop`
  - **来源**：`anthropic-sdlc-playbook`
  - **定位**：Stage 4: Test — Give Claude a feedback loop, p. 31
- **applies-when-test-target**：有清晰目标（通常是测试）可供 agent 反复对照、逐步改进时适用。
  - **claim_id**：`cursor-iterate-tests`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Common workflows — Test-driven development
- **applies-when-browser-ui**：任务涉及界面或视觉改动，可由 agent 控制浏览器截图并验证视觉变化时适用。
  - **claim_id**：`cursor-browser-verify`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Including images — Visual debugging
- **applies-when-repeatable-stress**：能为真实用户行为设置可重复的压力场景，并在各构建版本上例行运行时适用。
  - **claim_id**：`meta-forum-ai-native-stress-testing`
  - **来源**：`meta-forum-ai-native`
  - **定位**：Finding Real Bugs With AI Stress Testing / 第 1 段
- **applies-when-outer-loop**：能把工具链包进 investigate → implement → verify → repeat 的可重复循环，并有独立检查判定完成时适用。
  - **claim_id**：`kol-addy-outer-independent-check`
  - **来源**：`addy-osmani-outer-loop`
  - **定位**：Own the Outer Loop, opening section (harness and loop definition)

### limit

- **limit-quantifiable-target**：依赖可量化目标：目标必须能让 agent 自行检查（如测试通过、截图匹配附上的 mock、端点返回 200 并包含新字段）。
  - **claim_id**：`anthropic-quantifiable-target`
  - **来源**：`anthropic-sdlc-playbook`
  - **定位**：Stage 4: Test — How to execute it (step 3), p. 32
- **limit-long-running-loop**：面向长时间运行（run for extended periods）的 agent 循环，需持续迭代直到达成目标（所有测试通过）。
  - **claim_id**：`cursor-hook-until-tests-pass`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Extending the agent — Skills: Dynamic capabilities and workflows — Example: Long-running agent loop
- **limit-browser-control**：前提是 agent 能控制浏览器，才能自己截图、测试应用并验证视觉改动。
  - **claim_id**：`cursor-browser-verify`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Including images — Visual debugging
- **limit-clear-signals**：依赖带类型的语言、linter 与测试提供的清晰信号；否则无法判断改动是否正确。
  - **claim_id**：`cursor-verifiable-goals`
  - **来源**：`cursor-agent-best-practices`
  - **定位**：Developing your workflow — They provide verifiable goals
- **limit-stress-scenarios**：需事先设置模拟真实用户行为的可重复压力场景，并在各构建版本上例行运行。
  - **claim_id**：`meta-forum-ai-native-stress-testing`
  - **来源**：`meta-forum-ai-native`
  - **定位**：Finding Real Bugs With AI Stress Testing / 第 1 段

## 共同点

- 完成不靠“写完/能编译”，而靠可观察的通过结果：测试、构建、截图对比或自动化测试与视觉检查都通过。
  - **claim_ids**：`anthropic-feedback-loop`, `anthropic-quantifiable-target`, `cursor-iterate-tests`, `meta-forum-ai-native-verification-bar`, `kol-addy-outer-independent-check`
- agent 在交给人审之前先检查并修正自己的错误。
  - **claim_ids**：`anthropic-feedback-loop`, `cursor-iterate-tests`, `cursor-hook-until-tests-pass`, `meta-forum-ai-native-verification-bar`, `kol-addy-outer-independent-check`
- 测试是默认的第一验证信号，作为 agent 反复对照的清晰目标。
  - **claim_ids**：`anthropic-feedback-loop`, `anthropic-quantifiable-target`, `cursor-iterate-tests`, `cursor-verifiable-goals`, `meta-forum-ai-native-verification-bar`
- 目标必须可量化或可由独立检查判定，agent 或检查器才能判断是否达成。
  - **claim_ids**：`anthropic-quantifiable-target`, `cursor-iterate-tests`, `cursor-verifiable-goals`, `kol-addy-outer-independent-check`
- 界面或视觉改动需要测试之外的第二类可观察检查（截图对比、浏览器验证、视觉检查）。
  - **claim_ids**：`anthropic-feedback-loop`, `cursor-browser-verify`, `meta-forum-ai-native-verification-bar`
- 把检查包进可重复循环并反复运行，直到通过或定位到根因。
  - **claim_ids**：`cursor-iterate-tests`, `cursor-hook-until-tests-pass`, `meta-forum-ai-native-stress-testing`, `kol-addy-outer-independent-check`

## 对比

| 维度 | 差异 | claim_ids |
|---|---|---|
| `completion_judge` | Anthropic 让会话按量化目标自检并在工程师看到前修正错误；Cursor 让 agent 以测试为清晰目标迭代直到成功，hook 可把循环保持到所有测试通过；Meta 以自动化测试和视觉检查都通过为完成标准，agent 在工程师看到前先自检；Addy 要求由独立检查而不是模型自述决定完成。 | `anthropic-feedback-loop`, `anthropic-quantifiable-target`, `cursor-iterate-tests`, `cursor-hook-until-tests-pass`, `meta-forum-ai-native-verification-bar`, `kol-addy-outer-independent-check` |
| `loop_mechanism` | Anthropic 靠“给验证方式 + 把目标量化”；Cursor 靠测试目标迭代与 skill+hook 长循环；Meta 靠可重复压力场景跨构建例行运行并由 agent 分流异常、追根因；Addy 靠 investigate → implement → verify → repeat 的可重复循环。 | `anthropic-feedback-loop`, `anthropic-quantifiable-target`, `cursor-iterate-tests`, `cursor-hook-until-tests-pass`, `meta-forum-ai-native-stress-testing`, `kol-addy-outer-independent-check` |
| `verification_surface` | Anthropic 用 tests、build、screenshot diff 与端点返回；Cursor 用 tests、浏览器截图与视觉验证、类型与 linter 信号；Meta 用自动化测试、视觉检查与压力场景信号（崩溃、内存增长、缺页、UI 回归）；Addy 只规定 independent check，原文未限定具体检查面。 | `anthropic-feedback-loop`, `anthropic-quantifiable-target`, `cursor-iterate-tests`, `cursor-browser-verify`, `cursor-verifiable-goals`, `meta-forum-ai-native-verification-bar`, `meta-forum-ai-native-stress-testing`, `kol-addy-outer-independent-check` |
| `target_form` | Anthropic 给出可直接复用的量化目标示例（test_status.py 全部测试通过 / 截图匹配附上的 mock / 端点返回 200 并包含新字段）；Cursor 把测试与类型/linter 信号作为清晰目标；Meta 把完成门槛写成“自动化测试 + 视觉检查通过”并配可重复压力场景；Addy 把完成条件写成“独立检查决定”的循环规则。 | `anthropic-quantifiable-target`, `cursor-iterate-tests`, `cursor-verifiable-goals`, `meta-forum-ai-native-verification-bar`, `meta-forum-ai-native-stress-testing`, `kol-addy-outer-independent-check` |
| `failure_signals_costs` | Cursor 指出 agent 无法修复它不知道的问题，缺类型/linter/测试信号就看不到错误；Meta 指出编译通过不是终点；Anthropic 要求始终提供 tests/build/screenshot diff 作为验证方式；Addy 指出不能让模型自述决定完成，必须交给独立检查。 | `anthropic-feedback-loop`, `cursor-verifiable-goals`, `meta-forum-ai-native-verification-bar`, `kol-addy-outer-independent-check` |
| `failure_signals_costs` | Cursor 的 skill+hook 循环面向 run for extended periods 的长时间运行，迭代直到目标达成（所有测试通过）；Meta 的压力场景需要事先设置可重复场景并在各构建版本上例行运行。 | `cursor-hook-until-tests-pass`, `meta-forum-ai-native-stress-testing` |
| `evidence_grade` | 四个来源证据等级不同：Anthropic 手册与 Meta 工程博客为 first-party；Cursor 文章为 product（能力说明，不证明团队实际做法）；Addy 为 KOL 个人博客 first-party（非 Google 官方材料）。 | `anthropic-feedback-loop`, `cursor-iterate-tests`, `meta-forum-ai-native-verification-bar`, `kol-addy-outer-independent-check` |

## nstack 候选

**目标路径**：`skills/principle-prove-it-works/SKILL.md`

**改动**：在 principle-prove-it-works 增加“循环内验证”小节，把完成前验证扩展为循环内自检与修正（量化目标、测试/构建/截图检查、失败重跑、独立检查判定完成），并扩展 frontmatter description；在 skills/poteto-mode/playbooks/feature.md 第 5 步与 skills/nathan-mode/playbooks/feature.md 第 3–4 步各加一行引用，不复制正文。

**片段**：

```
## Inside the loop

1. State a quantifiable target the agent can check without asking: "All tests in <file> pass", "the screenshot matches the attached mock", or "the endpoint returns 200 with <field>".
2. Give the agent a way to verify its own work (tests, a build, or a screenshot diff); have it check and fix its own mistakes before an engineer sees them.
3. Iterate against tests as a clear target: make changes, evaluate results, improve until it succeeds. For UI work, let the agent control a browser to take screenshots and verify visual changes.
4. Use typed languages, linters, and tests to give the agent clear signals for whether changes are correct.
5. A task is complete only once automated tests and visual checks have passed; compiling is not the finish line. An independent check, not the model's own say-so, decides when the work is done.
```

**验证**：结构检查：在 nstack fork 上确认 skills/principle-prove-it-works/SKILL.md 的 frontmatter 含 name/description，grep 能找到“## Inside the loop”，两个 playbook 引用行存在且目标路径存在。行为干跑：临时仓库放一个故意失败的测试，只读更新后 skill 的 agent 须先给出可量化目标、观察到测试失败、修改后复跑通过并报告命令输出与证据位置；负向对照（不带该 skill）不得停在“构建通过”。
