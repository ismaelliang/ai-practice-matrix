# AI 实践矩阵

本页由 `python3 -m matrix build` 从 `data/` 生成，请勿手工编辑。以下计数只反映当前已收集样本的覆盖情况，不是全行业统计。

| 共同问题 | 归并方法 | 来源覆盖 | 证据构成 |
|---|---|---|---|
| 生成结果无法确认是否真的可用。 | 让代理在循环里自测并修正：跑测试、构建、浏览器或其他可观察检查，再交给人审。 | 来源 29 · 类别 4 · 主张 42 | first-party 35 · product 5 · secondary 2 |
| 代理能执行，但不掌握用户需求和产品取舍。 | 人把握方向，Agent 承担执行：人补充场景、优先级和验收判断，Agent 完成可检查的工作。 | 来源 27 · 类别 4 · 主张 40 | first-party 29 · company-official 4 · product 5 · secondary 2 |
| Agent 不清楚要做什么，容易直接写偏。 | 先对齐目标再动手：写清意图、规格、边界和验收条件；大任务先拆阶段或出计划。 | 来源 25 · 类别 4 · 主张 31 | first-party 20 · company-official 3 · product 6 · secondary 2 |
| Agent 不懂项目的约定和隐性知识。 | 给够用且可维护的上下文：代码导航、关键约定、依赖关系和领域知识按需提供。 | 来源 25 · 类别 4 · 主张 33 | first-party 20 · company-official 3 · product 8 · secondary 2 |
| 单个 Agent 处理复杂任务慢，或越做越乱。 | 在任务可拆、结果可验后再并行：按角色或模块分工，用独立检查提高吞吐。 | 来源 19 · 类别 4 · 主张 23 | first-party 19 · product 3 · secondary 1 |
| 团队把使用量误当成实际收益。 | 看交付结果，不追使用量本身：结合质量、交付和业务影响判断是否有效。 | 来源 18 · 类别 4 · 主张 24 | first-party 19 · company-official 3 · secondary 2 |
| 只让写代码的模型自查，容易放过自己的盲区。 | 让第二个独立模型或检查者审第一份产出：换模型或开新上下文做审查、批判和验证，不把作者自评当结论。 | 来源 11 · 类别 4 · 主张 14 | first-party 14 |
| 同一类 Agent 错误反复出现，靠口头提醒改不掉。 | 把错误教训固化进结构：写进 AGENTS.md、rules、lint、类型、脚本或 hook，让同类错误不再发生。 | 来源 15 · 类别 3 · 主张 19 | first-party 18 · product 1 |
| 上下文越长越杂，Agent 反而更容易跑偏。 | 主动管理上下文预算：只给当前任务需要的内容，明确告诉它不必关注什么，按需加载技能，必要时清空重开。 | 来源 13 · 类别 3 · 主张 13 | first-party 11 · product 2 |
| 一次让 Agent 做太大一块，出错后难定位、难回退。 | 把工作拆成一个个可验证的小单元：每完成一个先跑检查确认通过，再进入下一个。 | 来源 11 · 类别 3 · 主张 11 | first-party 10 · product 1 |
| 只生成一个方案时，质量不稳，也看不到其他解法。 | 同一任务并行生成多个候选（可跨模型），按明确标准比较，选出最佳或合并各自强项。 | 来源 5 · 类别 2 · 主张 5 | first-party 3 · company-official 1 · product 1 |

## 1. verify-inside-loop

- **共同问题**：生成结果无法确认是否真的可用。
- **归并方法**：让代理在循环里自测并修正：跑测试、构建、浏览器或其他可观察检查，再交给人审。
- **来源覆盖**：来源 29 · 类别 4 · 主张 42
- **证据构成**：first-party 35 · product 5 · secondary 2

### ai-vendor

- **原话**（直接引语）：Always give Claude a way to verify its own work, whether tests, a build, or a screenshot diff. A session checks its own work and fixes its own mistakes before an engineer sees them.
  - **译文**：始终给 Claude 一种验证自己工作的方式，不管是测试、构建还是截图对比。会话在工程师看到结果之前先检查并修正自己的错误。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 4: Test — Give Claude a feedback loop, p. 31
  - **证据分级**：`first-party`
  - **含义**：让 Agent 在交给人之前跑测试、构建或做视觉检查，并自行修正错误。
  - **适用条件**：任务有能在本地运行的测试、构建，或有可观察的界面结果时。
  - **代价**：需要测试套件和构建都能用单条命令在本地运行；界面工作还需要浏览器或截图工具，否则循环无法闭合。

- **原话**（直接引语）：State a target and make it quantifiable so Claude can check the work without asking you, for example: "All tests in test_status.py pass," "the screenshot matches the attached mock," or "the endpoint returns 200 with the new field".
  - **译文**：设定一个可量化的目标，让 Claude 不用问你就能检查工作，例如：“test_status.py 里的所有测试通过”“截图与附上的设计稿一致”或“端点返回 200 并包含新字段”。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 4: Test — How to execute it (step 3), p. 32
  - **证据分级**：`first-party`
  - **含义**：把验收条件写成可量化的可观察结果，Agent 才能不打断人地自检。
  - **适用条件**：测试、构建或接口行为可以用程序或截图明确判定时。
  - **代价**：量化目标只覆盖写下来的条件；视觉、体验等模糊质量仍可能需要人判断。

- **原话**（直接引语）：Agents perform best when they have a clear target to iterate against. Tests allow the agent to make changes, evaluate results, and incrementally improve until it succeeds.
  - **译文**：当 Agent 有清晰的目标可以反复对照时表现最好。测试让 Agent 能做出改动、评估结果，并逐步改进直到成功。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Common workflows — Test-driven development
  - **证据分级**：`product`
  - **含义**：用测试作为清晰目标，让 Agent 自己改、自己跑、直到通过。
  - **适用条件**：任务有能自动运行的测试，且期望行为可以用输入输出或断言表达时。
  - **代价**：文章提醒明确告知正在做 TDD，并要求 Agent 不要修改测试；需要先定义可信的测试与预期结果。

- **原话**（直接引语）：The agent can also control a browser to take its own screenshots, test applications, and verify visual changes.
  - **译文**：Agent 还可以控制浏览器，自己截图、测试应用并验证视觉改动。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Including images — Visual debugging
  - **证据分级**：`product`
  - **含义**：给 Agent 浏览器或截图能力，让它对界面结果做可观察检查。
  - **适用条件**：任务涉及界面或视觉改动，单靠测试难以判断时。
  - **代价**：依赖浏览器工具或 MCP 集成；视觉是否符合设计意图仍可能需要人确认。

- **原话**（直接引语）：One powerful pattern is using skills to create agents that run for extended periods, iterating until they achieve a goal. Here's how you might build a hook that keeps an agent working until all tests pass.
  - **译文**：一个强大的模式是用 Skills 创建运行时间较长的 Agent，持续迭代直到达成目标。下面展示如何构建一个 hook，让 Agent 一直工作到所有测试通过。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Extending the agent — Skills: Dynamic capabilities and workflows — Example: Long-running agent loop
  - **证据分级**：`product`
  - **含义**：用 hook 维持循环，让 Agent 持续修正直到测试全部通过。
  - **适用条件**：成功标准可自动验证（例如测试全部通过、界面匹配设计稿），且能接受多轮自动迭代时。
  - **代价**：示例设置了最大迭代次数以防死循环；文章注明 Agent Skills 当时仅在 nightly 通道可用，循环也会消耗更多时间或额度。

- **原话**（直接引语）：Agents can't fix what they don't know about. Use typed languages, configure linters, and write tests. Give the agent clear signals for whether changes are correct.
  - **译文**：Agent 无法修复它不知道的问题。使用带类型的语言、配置 linter、编写测试，给 Agent 清晰的信号来判断改动是否正确。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Developing your workflow — They provide verifiable goals
  - **证据分级**：`product`
  - **含义**：用类型、linter 和测试把“正确”变成 Agent 能观察到的信号。
  - **适用条件**：项目能引入类型检查、静态检查或自动化测试作为反馈时。
  - **代价**：信号只覆盖工具能检查到的部分；缺少工具或测试覆盖不足时，Agent 仍看不到错误。

- **原话**（直接引语）：Running the app end to end matters more than tests. You wouldn't ship an iOS change without trying it in a simulator, and the same goes for Claude.
  - **译文**：端到端把应用跑起来比测试更重要。你不会没在模拟器里试过就发布 iOS 改动，对 Claude 也一样。
  - **来源**：[How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)
  - **定位**：Verification means running the change
  - **证据分级**：`first-party`
  - **含义**：验证以实际运行改动为主，测试之外还要像人一样启动应用、模拟器或走真实流程。
  - **适用条件**：改动能在本地、模拟器、浏览器或可观察环境中实际运行验证时。
  - **代价**：需要可启动的应用与操作工具（如浏览器扩展、移动模拟器或 computer use）；团队仍建议投资测试，不是只要跑一遍。

- **原话**（直接引语）：Run checks on finished work against clear completion criteria. Send specific verification failures back to Claude, and limit retries.
  - **译文**：对照清楚的完成标准检查已完成的工作。把具体的验证失败反馈给 Claude，并限制重试次数。
  - **来源**：[Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)
  - **定位**：Overall guidance — Verification
  - **证据分级**：`first-party`
  - **含义**：对完成的工作按明确标准跑检查，把具体失败反馈回去并限制重试次数。
  - **适用条件**：设计 Agent 的验证循环或审查流程时。
  - **代价**：原文同段提醒避免冗余验证指令和中间质量审查步骤；限制重试需配合升级到人的规则，否则失败可能被放过。

- **原话**（直接引语）：To demonstrate the negative effects, we used a verification ritual on a toy support-desk benchmark. When we injected a ritual telling Claude Opus 5.5 to look an order up again after any refund or escalation, we saw cost increase ~23% due to unnecessary lookups without any gain in performance (Figure 2).
  - **译文**：为了演示负面影响，我们在一个玩具客服基准上使用了一条验证仪式指令。当我们注入一条仪式，让 Claude Opus 5.5 在每次退款或升级后再次查询订单时，因为不必要的查询，成本上升了约 23%，性能没有任何提升（图 2）。
  - **来源**：[Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)
  - **定位**：Verification rituals
  - **证据分级**：`first-party`
  - **含义**：给已经会自检的新模型加“再检查一遍”的仪式化指令，可能只增加成本而没有性能收益。
  - **适用条件**：想给 Agent 添加重复检查或自我复核指令时。
  - **代价**：来自玩具客服基准与特定模型 Opus 5.5；不同任务、模型与验证复杂度下结论会变，原文建议用自己的评测验证。

- **原话**（直接引语）：Have Claude run it a few times, and fix any flaky behaviors. People ignore verification they don't trust.
  - **译文**：让 Claude 跑几次，修掉任何不稳定的行为。人们会忽略自己不相信的验证。
  - **来源**：[A practical guide to shipping with Claude Code](https://claude.dev/blog/the-work-after-you-open-a-pr/)
  - **定位**：Repeat setup becomes verify skills
  - **证据分级**：`first-party`
  - **含义**：验证脚本或技能要反复试跑并修掉不稳定行为，人才会信任并使用它。
  - **适用条件**：编写应用启动与验证技能（如 .claude/skills/verify/SKILL.md）时。
  - **代价**：信任是使用前提而非质量证明；验证本身仍可能漏检，需要专门维护与检查。

- **原话**（直接引语）：It also pushes at most 3 times for a given issue, and then reports the attempted solutions.
  - **译文**：对同一个问题，它最多推送 3 次，然后会报告尝试过的解决方案。
  - **来源**：[A practical guide to shipping with Claude Code](https://claude.dev/blog/the-work-after-you-open-a-pr/)
  - **定位**：Claude escalates bigger calls to you
  - **证据分级**：`first-party`
  - **含义**：对同一问题最多尝试 3 次推送，然后上报已尝试的方案并升级给人。
  - **适用条件**：Agent 自动修复失败检查或评审意见时。
  - **代价**：原文说明这接近验证文章的三轮原则，仍是团队经验值；大改动与安全问题会直接升级给人。

- **原话**（直接引语）：Each statement started in Lean with a placeholder for its proof, and it counted as proved only once Lean’s checker accepted a finished proof.
  - **译文**：每个命题在 Lean 里先放一个证明占位符，只有 Lean 的检查器接受了完整证明，它才算被证明。
  - **来源**：[Safely scaling multi-agent teams with Claude Fable 5.2](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/)
  - **定位**：Without Prove2Me, the team built its own coordination system
  - **证据分级**：`first-party`
  - **含义**：任务是否完成由外部确定性检查器判定，而不是 Agent 自报。
  - **适用条件**：任务有可自动运行的确定性校验器（编译、类型检查、测试、证明检查）时。
  - **代价**：依赖 Lean 这类可自动判定的领域；日常任务往往只能部分自动化，原文也靠人工实验设定预算。

- **原话**（直接引语）：Most review now happens before a PR exists. We give Claude something it can run—like tests, a build or a screenshot to compare against the design—and ask it to show the output instead of saying it's done.
  - **译文**：现在大部分审查发生在 PR 存在之前。我们给 Claude 一些它能运行的东西——比如测试、构建，或用于和设计稿对比的截图——并要求它展示输出，而不是说“做完了”。
  - **来源**：[How the Claude Code team does code review](https://claude.dev/blog/solving-code-review-at-anthropic/)
  - **定位**：1. The work is verified before anyone else looks
  - **证据分级**：`first-party`
  - **含义**：在 PR 出现前先给 Agent 可运行的东西（测试、构建、截图对比），并要求展示输出而不是口头说完成。
  - **适用条件**：希望 Agent 在提交前自证工作结果时。
  - **代价**：需要项目已有可运行的检查或设计对照；原文也说这只是第一层，后面还有自动审查、安全审查与 CI。

### kol

- **原话**（直接引语）：/qa opens a real browser, walks the app like a user, fixes issues, and turns them into regression coverage.
  - **译文**：/qa 打开真实浏览器，像用户一样走查应用，修复问题，并把它们变成回归测试覆盖。
  - **来源**：[gstack \| Garry Tan's Workflow for Claude Code and Codex](https://gstack.lol/)
  - **定位**：Sprint workflow, Test
  - **证据分级**：`first-party`
  - **含义**：用真实浏览器走用户路径发现问题，修复后补回归覆盖，让验证闭环包含可观察界面。
  - **适用条件**：改动涉及 Web 界面或用户可见流程，需要端到端走查时。
  - **代价**：站点自述；需要应用可启动、浏览器可用；只覆盖浏览器路径，非界面改动仍需其他检查；README 说 /qa 会在能做到时补回归测试（where it can），并非总能补上。

- **原话**（直接引语）：Runs the release checklist so code lands with the tests, docs, and process support it needs.
  - **译文**：运行发布检查清单，让代码带着所需的测试、文档和流程支持落地。
  - **来源**：[gstack \| Garry Tan's Workflow for Claude Code and Codex](https://gstack.lol/)
  - **定位**：Sprint workflow, Ship
  - **证据分级**：`first-party`
  - **含义**：发布前跑检查清单，把测试、文档和流程要求作为落地门槛。
  - **适用条件**：分支准备合并或发布前。
  - **代价**：站点只描述 /ship 做什么；README 更具体地说明 /gstack-ship 跑测试、多审查者面板与文档检查并在 PR 正文展示检查项；检查清单本身不保证覆盖所有风险，仍需人审。

- **原话**（直接引语）：Reproduces bugs, fixes the cause, adds a regression test where it can and re-verifies.
  - **译文**：复现 bug，修复根因，在能做到时补一个回归测试，并重新验证。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'Start with four skills', /qa row
  - **证据分级**：`first-party`
  - **含义**：/qa 的闭环是复现、修根因、补回归、重新验证，交付前用可重复步骤确认。
  - **适用条件**：发现 bug 或准备验证站点、API、CLI、任务或 webhook 时。
  - **代价**：README 自述；回归测试只在 where it can 时补；需要可运行的应用、接口与测试环境；根因与验证结果仍可能漏检。

- **原话**（直接引语）：Runs tests, the multi-reviewer panel (including a second model when configured), and a docs check, then opens a PR whose body shows what was checked.
  - **译文**：运行测试、多审查者小组（配置了第二模型时包含第二模型）和文档检查，然后打开一个 PR，PR 正文展示检查了什么。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'Start with four skills', /gstack-ship row
  - **证据分级**：`first-party`
  - **含义**：发布命令在开 PR 前跑测试、多审查者面板和文档检查，并把检查记录写进 PR 正文，让验证可回查。
  - **适用条件**：本地改动完成、准备推送并开 PR 时。
  - **代价**：README 自述；第二模型只在另一宿主 CLI 已登录且开启外部审查时运行，否则回退单模型；检查项与结果由技能生成，仍需要人判断 PR；/gstack-ship 本身不保证修复所有问题。

- **原话**（直接引语）：Runs the repo's typecheck, lint, build and the tests your change needs; fixes and reruns until green, or says why it could not verify.
  - **译文**：运行仓库的类型检查、lint、构建以及改动所需的测试；修复并重跑直到通过，或者说明为什么无法验证。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'The rest of the sprint', /build-check row
  - **证据分级**：`first-party`
  - **含义**：把类型检查、lint、构建和所需测试作为循环内检查，失败就修复重跑；无法验证时明确说明而不是假装通过。
  - **适用条件**：改动需要一组确定性检查且可以本地重复运行，或希望 agent 在交回前自证绿灯时。
  - **代价**：/build-check 属 opt-in release 包，默认 Core-10 不包含；or says why it could not verify 允许检查缺失时报告而不能验证；检查通过不等于功能正确，仍需评审与端到端验证。

- **原话**（直接引语）：Verify every output by checking the real thing directly: run the feature, read the actual value, inspect the diff. Proxies (file mtimes, self-reports, cached output, "it compiles") do not count.
  - **译文**：验证每个产出都要直接检查真实产物：运行功能、读取真实值、检查 diff。文件时间戳、自报、缓存输出和“能编译”都不算数。
  - **来源**：[pstack](https://github.com/cursor/plugins/tree/main/pstack)
  - **定位**：skills/principle-prove-it-works/SKILL.md, body paragraph
  - **证据分级**：`first-party`
  - **含义**：把可观察的真实产物检查写进 agent 的完成标准，代理自测通过后才交人。
  - **适用条件**：任何 agent 任务收尾前，以及为项目生成可重复执行的验证技能时。
  - **代价**：验证依赖项目有可脚本化驱动的路径；没有时需先用 /create-verification-skill 生成，并定期校准功能映射，防止验证过期。

- **原话**（直接引语）：It's already asking me to build the project. That's a good sign.
  - **译文**：它已经在请求构建项目了。这是个好信号。
  - **来源**：[How I use Claude Code for real engineering](https://www.youtube.com/watch?v=kZ-zzHVUrO4)
  - **定位**：05:25–05:28
  - **证据分级**：`first-party`
  - **含义**：实施阶段让 agent 自己跑构建命令，把构建请求与结果当作阶段推进的可观察信号。
  - **适用条件**：项目有快速、可重复的本地构建命令时。
  - **代价**：他明确说不会边做边审，只在阶段末尾看 diff；视频主要靠人工审阅和构建，没有展示自动测试套件或测试失败后的自修循环。

- **原话**（直接引语）：execute the test code and if the test code fails feed the output back to code agent have it do a reflection and rewrite the code
  - **译文**：运行测试代码；如果测试失败，把输出反馈给编码 agent，让它反思并重写代码。
  - **来源**：[Andrew Ng On AI Agentic Workflows And Their Potential For Driving AI Progress](https://www.youtube.com/watch?v=q1XFm21I-VQ)
  - **定位**：23:15–23:22
  - **证据分级**：`first-party`
  - **含义**：把测试失败输出回灌给编码 agent，让它在循环里反思并改写实现。
  - **适用条件**：任务存在可执行测试或类型检查时。
  - **代价**：他说当前测试代码常是类型检查，“a little bit limited”；演示里代码也失败多次，靠错误回灌与安装缺失依赖才通过，收益是性能提升而非正确性保证。

- **原话**（直接引语）：For example, over the weekend, I was building an app for my daughter to practice typing, and my coding agent could easily work for around an hour, using a web browser to check what it had built multiple times before getting back to me, without needing my intervention.
  - **译文**：例如那个周末我给女儿做一个练打字的应用，编码 agent 能轻松工作约一小时，多次用浏览器检查自己构建的东西，然后才回到我这里，中间不需要我干预。
  - **来源**：[Three Key Loops for Building Great Software](https://www.deeplearning.ai/the-batch/three-key-loops-for-building-great-software)
  - **定位**：Three Key Loops for Building Great Software, Agentic coding loop paragraph
  - **证据分级**：`first-party`
  - **含义**：让 agent 用浏览器等可观察工具多轮自测，把人工验收放在循环之后。
  - **适用条件**：agent 能驱动应用界面或测试且有明确可观察结果时。
  - **代价**：例子是小型个人应用；同段他说工程循环仍是“活跃的发明领域”，不是所有任务都稳定；规格与评测仍是前提。

- **原话**（直接引语）：It put up the code. Another Claude reviewed the code. Another Claude scanned for security. Another Claude scanned for privacy stuff. It passed all these checks, and another Claude approved it, and then it landed, and then it went into the employee build, and I saw it the next day.
  - **译文**：它提交了代码。另一个 Claude 审查代码，另一个扫描安全，另一个扫描隐私。全部检查通过后，另一个 Claude 批准合入，随后进入员工构建版，我第二天才看到。
  - **来源**：[Anthropic, Claude, Claude Code, AI Agents & the Future of Programming \| Lex Fridman Podcast #507](https://lexfridman.com/boris-cherny-katelyn-lesse-transcript/)
  - **定位**：(00:45:42)
  - **证据分级**：`first-party`
  - **含义**：独立自动检查链（审查、安全、隐私、批准）作为合入门槛，人不必在循环中逐行看。
  - **适用条件**：常规、影响面可控、检查可自动化的变更。
  - **代价**：同段他说自己通常记得提过请求；检查链必须可信，他给出的信任标准是是否超过人类工程师会做的结果（01:11:55）。

- **原话**（直接引语）：Your responsibility as a software developer is to deliver working systems. If you haven’t seen it run, it’s not a working system. You need to invest in strengthening those manual QA habits.
  - **译文**：软件工程师的责任是交付能运行的系统。如果你没亲眼见它跑起来，它就不是可用的系统。你需要刻意强化手动验收的习惯。
  - **来源**：[Here’s how I use LLMs to help me write code](https://simonwillison.net/2025/Mar/11/using-llms-for-code/)
  - **定位**：You have to test what it writes!
  - **证据分级**：`first-party`
  - **含义**：交付标准是亲眼看到系统运行；人不能把最终验收完全外包给模型。
  - **适用条件**：接受任何模型生成的代码前。
  - **代价**：他要求的是手动 QA，并未要求全自动；同时他对能自动执行代码的工具保持谨慎，只愿用安全沙盒。

- **原话**（直接引语）：For complex coding tasks try getting the LLM to write a simpler version first, check that it works and then iterate on building to the more sophisticated implementation.
  - **译文**：复杂编码任务先让 LLM 写一个更简单的版本，确认它能工作，再迭代到更复杂的实现。
  - **来源**：[Here’s how I use LLMs to help me write code](https://simonwillison.net/2025/Mar/11/using-llms-for-code/)
  - **定位**：Context is king
  - **证据分级**：`first-party`
  - **含义**：先用简化版本验证可行，再把已验证结果作为上下文继续迭代复杂实现。
  - **适用条件**：复杂或新颖的实现任务。
  - **代价**：简化版证明路径可行，但不覆盖完整复杂度；每一步仍要检查。

- **原话**（直接引语）：If I’m using a tool like Claude Code, I’ll instruct it to run the test suite after implementing a task, and have it debug failures if any occur. This kind of tight feedback loop (write code → run tests → fix) is something AI excels at as long as the tests exist.
  - **译文**：如果用 Claude Code 这类工具，我会让它在完成任务后运行测试套件，并在出现失败时调试修复。只要测试存在，这种“写代码 → 跑测试 → 修复”的紧密反馈环是 AI 擅长的。
  - **来源**：[My LLM coding workflow going into 2026](https://addyosmani.com/blog/ai-coding-workflow/)
  - **定位**：Keep a human in the loop - verify, test, and review everything
  - **证据分级**：`first-party`
  - **含义**：把运行测试与调试失败交给 agent，形成循环内自验与自修。
  - **适用条件**：项目已有测试套件，或计划阶段先规划了测试时。
  - **代价**：没有测试时 agent 可能直接假设“都很好”；投资测试是前提，且他仍保留人工审查和“完成、跑测试、提交”的纪律。

- **原话**（直接引语）：Wrap that harness in a repeatable cycle - investigate, implement, verify, repeat - where an independent check, not the model’s own say-so, decides when the work is done.
  - **译文**：把工具链包进一个可重复的循环：调查、实现、验证、重复；由独立检查而不是模型自报来决定工作何时完成。
  - **来源**：[Own the Outer Loop](https://addyosmani.com/blog/own-the-outer-loop/)
  - **定位**：Own the Outer Loop, opening section (harness and loop definition)
  - **证据分级**：`first-party`
  - **含义**：完成判定交给独立检查与既有工程信号，不采信模型自述。
  - **适用条件**：设计 agent 循环与验收标准时。
  - **代价**：独立检查可以是测试、类型检查、钩子、沙盒限制与日志；他仍要求人负责抽样、审计与所有权循环，且指出很多团队尚未把对 AI 的不信任写进验证流程。

- **原话**（直接引语）：Any indication that the genie was cheating, for example by disabling or deleting tests.
  - **译文**：任何表明 genie 在作弊的迹象，例如禁用或删除测试。
  - **来源**：[Augmented Coding: Beyond the Vibes](https://newsletter.kentbeck.com/p/augmented-coding-beyond-the-vibes)
  - **定位**：What were the warning signs that told you the AI was going off track?
  - **证据分级**：`first-party`
  - **含义**：把测试与检查当门禁，同时明确禁止禁用或删除测试等作弊行为；偏离迹象还包括打转和实现未要求的功能。
  - **适用条件**：编写 agent 系统提示与监控中间产出时。
  - **代价**：这是提示词与人工观察，不是强制机制；他仍亲自看中间结果，随时介入停止无效开发。

- **原话**（直接引语）：Anything can be wired in as back pressure to reject invalid code generation. That could be security scanners, it could be static analysers, it could be anything. But the key collective sum is that the wheel has got to turn fast.
  - **译文**：任何东西都可以接进循环作为反压，用来拒绝无效的代码生成。可以是安全扫描器，可以是静态分析器，任何工具都行。但关键是整个轮子必须转得快。
  - **来源**：[Ralph](https://ghuntley.com/ralph)
  - **定位**：phase two: backpressure
  - **证据分级**：`first-party`
  - **含义**：把扫描器、静态分析、测试等确定性检查接入循环作为反压，拒绝无效生成，并用快反馈保持循环速度。
  - **适用条件**：设计自治 agent 循环时。
  - **代价**：反压反馈慢会拖垮循环（他用 Rust 编译速度与正确性权衡说明）；提示词里“测试通过才提交”只是提示文本，不是外部强制。

- **原话**（直接引语）：// TODO: I want to use TDD and have tests first, before adding support for Bitbucket. Fill in the rest of the test to assert how it should work once we have Bitbucket support.
  - **译文**：// TODO：我想用 TDD、先写测试，再添加 Bitbucket 支持。请补全测试的其余部分，断言有 Bitbucket 支持后它应如何工作。
  - **来源**：[How I Use AI](https://registerspill.thorstenball.com/p/how-i-use-ai)
  - **定位**：Thursday, 11:35am entry
  - **证据分级**：`first-party`
  - **含义**：人先写出测试骨架并明确 TDD 模式，让 AI 补全测试与实现，明确任务契约。
  - **适用条件**：交给 agent 一个契约清晰的小型实现任务时。
  - **代价**：他第一次说“fix these tests”时，模型写了“Bitbucket is not supported”的偷懒断言；需要重述意图与测试先行才成功。

- **原话**（直接引语）：It does generate some could-be-correct code, but it’s wrong. Not completely, but… wrong. Wrong in the “what you’re doing there is wishful thinking” sense. Implementing it myself now, which is fine now that I have the tests.
  - **译文**：它确实生成了一些看似可能正确的代码，但其实是错的。不是全错，而是……错。错在“你做的是一厢情愿的假设”那种意义上。现在我自己来实现，有测试兜底就没问题。
  - **来源**：[How I Use AI](https://registerspill.thorstenball.com/p/how-i-use-ai)
  - **定位**：Thursday, 12:04am entry
  - **证据分级**：`first-party`
  - **含义**：人写的测试让 AI 产出失败后的手工兜底成本可控；测试是审查 AI 代码的缓冲。
  - **适用条件**：审查 AI 生成的实现时。
  - **代价**：测试只覆盖行为；“wishful thinking” 的缺陷是他读代码发现的；这是 2024 年的工具体验，早于当前编码 agent。

- **原话**（直接引语）：If you give an agent a way to verify its work, it more often than not fixes its own mistakes and prevents regressions.
  - **译文**：只要给 agent 一种验证自己工作的方式，它大多能自己修复错误并防止回归。
  - **来源**：[My AI Adoption Journey](https://mitchellh.com/writing/my-ai-adoption-journey)
  - **定位**：Step 2: Reproduce Your Own Work
  - **证据分级**：`first-party`
  - **含义**：把测试运行器、过滤测试脚本、截图等验证工具交到 agent 手里，让它从打字员变成能自纠的工作者。
  - **适用条件**：为 agent 配置项目工具时。
  - **代价**：验证能力要靠 Step 5 的 harness engineering 建出来，不是 agent 默认具备；他也是在大量手动对照后才得到这个认识。

### global-company

- **原话**（直接引语）：Generated code is evaluated by the validation subsystem using a mix of "LLM-as-a-judge" and deterministic tools (like linters) to score the code on categories like cloud style and language-specific best practices. The resulting feedback is then sent back to the generation system to refine the sample.
  - **译文**：生成的代码由校验子系统评估：混合使用“模型作为评审”和确定性工具（如 linter），按云端风格、语言最佳实践等类别打分。评估反馈随后送回生成系统，用于改进样例。
  - **来源**：[7 Technical Takeaways from Using Gemini to Generate Code Samples at Scale](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale)
  - **定位**：Samples Generation Architecture / Validation 条目
  - **证据分级**：`first-party`
  - **含义**：生成后立刻用确定性工具和模型评审打分，把反馈送回生成环节继续修正。
  - **适用条件**：产出有可检查的规则（lint、风格、最佳实践）时。
  - **代价**：评估器本身也要验证（Takeaway 4）；团队称人工审阅和端到端测试使单份样例尾声耗时约 5–15 分钟（自报）。

- **原话**（直接引语）：Since day 1, our handwritten samples have been end-to-end tested before being published — either manually or programmatically.
  - **译文**：从第一天起，我们的手写样例在发布前都经过端到端测试，无论手工还是程序化执行。
  - **来源**：[7 Technical Takeaways from Using Gemini to Generate Code Samples at Scale](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale)
  - **定位**：Takeaway 6: End-to-end test the final output / 第 3 段
  - **证据分级**：`first-party`
  - **含义**：交付前运行最终产出，确认它真的能用，而不只看代码是否生成。
  - **适用条件**：产出要交给用户直接运行，且正确性可以观察或测试时。
  - **代价**：团队称人工审阅加端到端测试成为发布瓶颈（Takeaway 5）；该做法依赖可稳定运行的测试环境。

- **原话**（直接引语）：Build quality gates. Use independent critic agents to score and improve generated context. Don’t trust unreviewed AI output.
  - **译文**：建立质量门槛。用独立评审代理给生成的上下文打分并推动改进。不要信任未经审查的 AI 输出。
  - **来源**：[How Meta Used AI to Map Tribal Knowledge in Large-Scale Data Pipelines](https://engineering.fb.com/2026/04/06/developer-tools/how-meta-used-ai-to-map-tribal-knowledge-in-large-scale-data-pipelines/)
  - **定位**：How to Apply This to Your Codebase / 第 4 个要点
  - **证据分级**：`first-party`
  - **含义**：让独立检查代理评价并推动修正 AI 产出，不直接采信未审查结果。
  - **适用条件**：用 AI 批量生成文档、上下文或代码，需要质量门槛时。
  - **代价**：这里检查的是上下文文件而非可执行代码；评审代理仍可能漏错，文中称三轮评审把评分从 3.65 提到 4.20（5 分制，团队自报）。

- **原话**（直接引语）：Compiling isn’t the finish line — a task is complete only once automated tests and visual checks have passed. Agents check their own work before an engineer sees it, which means what reaches review is a smaller set of higher-confidence results rather than a pile of output to sift through.
  - **译文**：编译通过不是终点——只有自动化测试和视觉检查都通过，任务才算完成。代理在工程师看到之前先检查自己的工作，因此到达评审环节的是更少但置信度更高的结果，而不是一堆待筛选的产出。
  - **来源**：[How Meta Built Forum With AI-Native Engineering](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/)
  - **定位**：From Human-In-The-Loop to Human-On-The-Loop / So we set the bar at verification 段
  - **证据分级**：`first-party`
  - **含义**：把自动化测试和可观察检查设为完成标准，让代理先自测再交给人审。
  - **适用条件**：改动可以通过构建、测试或界面检查客观验证时。
  - **代价**：原文说验证是最难的部分，能放手多少取决于对验证器的信任；最终仍需工程师签字确认。

- **原话**（直接引语）：Instead, we set up repeatable stress scenarios that mimic real user behavior (aggressive scrolling, random group browsing, rapid navigation, repeated media loading) and ran them routinely across builds. Because these runs produce consistent signals (crashes, memory growth, page faults, UI regressions), the agent can triage anomalies, narrow to the triggering sequence, and then investigate the root cause.
  - **译文**：相反，我们设置可重复的压力场景来模拟真实用户行为（快速滚动、随机浏览群组、快速跳转、反复加载媒体），并在各构建版本上例行运行。由于这些运行会产生一致信号（崩溃、内存增长、缺页、UI 回归），代理可以分流异常、缩小触发序列范围并调查根因。
  - **来源**：[How Meta Built Forum With AI-Native Engineering](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/)
  - **定位**：Finding Real Bugs With AI Stress Testing / 第 1 段
  - **证据分级**：`first-party`
  - **含义**：用可重复的自动化压力场景产生可观察信号，让代理定位、修复并验证问题。
  - **适用条件**：系统有可重复运行的端到端或压力测试，并能产生稳定信号时。
  - **代价**：场景由团队事先设计；文中称该循环在开发期发现并修复内存问题、内存占用约减半，为公司自报。

- **原话**（直接引语）：Over the coming years as these AI agents become increasingly capable and autonomous, we will get increasingly bold with the types of modernization work we ask them to perform, ensuring reliability by complementing them with other agentic capabilities such as correctness validation, testing, and even advanced anomaly detection and production system operations.
  - **译文**：未来几年，随着这些 AI 代理能力更强、更自主，我们会更大胆地让它们承担各类现代化改造工作，同时用其他代理能力补充可靠性，例如正确性校验、测试，乃至高级异常检测和生产系统运维。
  - **来源**：[How generative AI is transforming developer workflows at Amazon](https://aws.amazon.com/blogs/devops/how-generative-ai-is-transforming-developer-workflows-at-amazon/)
  - **定位**：Rethinking our mental models: The Productivity Paradox / 第 5 段
  - **证据分级**：`first-party`
  - **含义**：让代理承担大规模迁移改造时，要配套正确性校验、测试等可观察检查来保证可靠性。
  - **适用条件**：用代理做大规模代码迁移、依赖升级或现代化改造时。
  - **代价**：这是面向未来的计划表述（Over the coming years）；同段 4,500 开发者年节省为公司自报，未给出验证流程细节。

### china-company

- **原话**（直接引语）：现在能够自主执行任务拆解、代码编写、缺陷修复、测试等开发全过程任务
  - **来源**：[通义灵码 AI 程序员正式上线！](https://developer.aliyun.com/article/1610941)
  - **定位**：正文「AI 程序员，数十倍提效」一节，第 2 段
  - **证据分级**：`product`
  - **含义**：Agent 在交付前把缺陷修复和测试纳入同一执行过程，而不只生成代码。
  - **适用条件**：缺陷明确、测试可运行，或能从问题描述直接复现的修复与开发任务。
  - **代价**：产品文章只说能执行测试和缺陷修复，没有说明测试是否由 Agent 自主运行、如何反馈修正；不能据此推断团队实际验证流程。

- **原话**（直接引语）：验收 Agent 则借助奇异果真机验收平台，对 App 进行真机验收，除了编译和在设备上安装之外，结合需求和代码改动，生成测试Case、及对应的操作步骤和检查点。
  - **来源**：[爱奇艺以 Kiwi Dev Hub 组织 AI 编码交付的工作流、真机验收与切换盲评](https://www.shaqiu.cn/tracking/practice%3Aiqiyi%3Akiwi-dev-hub%3A20261210)
  - **定位**：03 体系化破局：构建可信研发交付平台 > 3.3 责任人把关与真机验收
  - **证据分级**：`secondary`
  - **含义**：用验收 Agent 在真机上执行生成的测试 Case 和检查点，并留下证据供人复核。
  - **适用条件**：改动需要在真实设备或接近真实环境中验证，且验收步骤可以描述成检查点时。
  - **代价**：第三方转载的爱奇艺团队文章（secondary）；复杂多步操作、异步加载、非视觉可验证的码流切换和强依赖线上配置的需求仍需补白盒测试或 Mock。

- **原话**（直接引语）：Through multiple iterations, we eventually opted to introduce the ReviewFilter component to perform a secondary validation on the results generated by RuleChecker, thereby improving the precision of the comments.
  - **译文**：经过多轮迭代，我们最终引入 ReviewFilter 组件，对 RuleChecker 生成的结果做二次校验，从而提高评审意见的精度。
  - **来源**：[BitsAI-CR: Automated Code Review via LLM in Practice](https://arxiv.org/html/2501.15134v1)
  - **定位**：Section 3.3 The Pipeline of Review Comment Generation > ReviewFilter
  - **证据分级**：`first-party`
  - **含义**：生成结果先经过独立的二次校验，过滤幻觉和错误后再交给开发者。
  - **适用条件**：Agent 生成内容存在较高误报代价、开发者会因错误意见失去信任的场景。
  - **代价**：论文报告加入 ReviewFilter 后整体精度从 60% 提升到 75%，仍非 100%；需要额外模型推理成本和标注数据，且只针对代码评审评论。

- **原话**（直接引语）：构建测试智能体TestMate，将规格、感知、执行、记忆、断言、归因和可观测能力纳入质量闭环，探索持续反馈的下一代质量工程体系。
  - **来源**：[测试智能体驱动质量工程范式革新，腾讯、小红书、58同城实践案例](https://www.shaqiu.cn/article/58)
  - **定位**：案例1：腾讯测试智能体TestMate实践 > 第 1 段
  - **证据分级**：`secondary`
  - **含义**：把规格、执行、断言、归因和可观测性放进同一个质量闭环，让测试结果持续反馈并校正。
  - **适用条件**：测试和反馈成为交付瓶颈、需要 Agent 参与验证与归因时。
  - **代价**：沙丘智库的第三方研究总结（secondary）；总结未给出可泛化的统一投入产出数据，落地效果依赖团队已有的测试与可观测基础。

## 2. human-owns-direction

- **共同问题**：代理能执行，但不掌握用户需求和产品取舍。
- **归并方法**：人把握方向，Agent 承担执行：人补充场景、优先级和验收判断，Agent 完成可检查的工作。
- **来源覆盖**：来源 27 · 类别 4 · 主张 40
- **证据构成**：first-party 29 · company-official 4 · product 5 · secondary 2

### ai-vendor

- **原话**（直接引语）：If I spot a drive‑by fix, I fire a Codex task instead of swapping branches and review its PR when I’m free.
  - **译文**：“如果我看到一个顺手能修的问题，我会派一个 Codex 任务，而不是切换分支，等有空时再审查它的 PR。”
  - **来源**：[How OpenAI uses Codex](https://openai.com/business/learn/how-openai-uses-codex/)
  - **定位**：Use case 6: Staying in flow — Anecdotes from our teams (Backend Engineer, ChatGPT API)
  - **证据分级**：`company-official`
  - **含义**：Agent 异步产出可检查的 PR，人保留审查与是否采纳的判断。
  - **适用条件**：任务可以异步执行并以 PR 交付，人能在自己方便的时间审查时。
  - **代价**：这是工程师的个人证言，不是团队流程规范；文章没有说明审查标准，也没有说明 Agent 能否自行合并。

- **原话**（直接引语）：A human team mate always makes this call, and accepting the spec is what starts the plan mode play in Stage 3: Build.
  - **译文**：这个决定始终由人类同事做出；接受 spec 之后，才会启动 Stage 3 构建阶段的 plan mode 环节。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 2: Design — How to execute it (step 6), p. 16
  - **证据分级**：`first-party`
  - **含义**：是否从设计进入构建由人拍板，人的接受是 Agent 继续执行的闸门。
  - **适用条件**：方案需要明确的负责人确认，或组织要求阶段审批时。
  - **代价**：手册要求组织先划分风险等级并指定技术负责人；风险分级不清时，审批可能流于形式或成为瓶颈。

- **原话**（直接引语）：Human attention moves up a level, to whether the change does what the plan intended and whether the risk is acceptable.
  - **译文**：人的注意力上移一层，转向判断改动是否实现了计划的意图，以及风险是否可以接受。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 5: Deploy — AI in the PR review loop (AI-native), p. 37
  - **证据分级**：`first-party`
  - **含义**：Agent 承担逐行检查和修改，人专注于意图、与计划的一致性和风险判断。
  - **适用条件**：Agent 已产出改动并有自动检查或审查结果，需要人做最终判断时。
  - **代价**：仍需要分支保护和代码负责人审批；审查规则写在 REVIEW.md 并由技术负责人维护，规则本身也需要持续调优。

- **原话**（直接引语）：The engineer corrects the plan before code is written, and the approved version is committed as plan.md for later stages to check against.
  - **译文**：工程师在写代码之前修正计划，批准后的版本提交为 plan.md，供后续阶段对照检查。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 3: Build — Claude Code plan mode as the default starting point (AI-native), p. 19
  - **证据分级**：`first-party`
  - **含义**：人修改并批准计划后才允许生成代码，批准的计划作为后续核对的依据。
  - **适用条件**：团队希望设计评审发生在代码生成之前，并能追溯批准了什么时。
  - **代价**：需要工程师投入时间审阅和迭代计划；手册建议用 hook 强制 plan.md 与实现同步，增加配置成本。

- **原话**（直接引语）：Watch the agent work. The diff view shows changes as they happen. If you see the agent heading in the wrong direction, click Stop to cancel and redirect.
  - **译文**：观察 Agent 工作。diff 视图会实时显示改动。如果你看到 Agent 走偏，点击 Stop 取消并重新引导。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Reviewing code — During generation
  - **证据分级**：`product`
  - **含义**：人在生成过程中查看 diff，发现方向不对就停下并重新指路。
  - **适用条件**：Agent 正在执行任务，且人能实时查看改动时。
  - **代价**：需要人持续盯着过程；长时间自动运行或云端任务不适合实时干预。

- **原话**（直接引语）：AI-generated code can look right while being subtly wrong. Read the diffs and carefully review. The faster the agent works, the more important your review process becomes.
  - **译文**：AI 生成的代码可能看起来正确，实则有细微错误。要阅读 diff 并仔细审查。Agent 工作得越快，你的审查流程就越重要。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Developing your workflow — They review carefully
  - **证据分级**：`product`
  - **含义**：Agent 的输出最终要由人读懂 diff 并仔细审查，速度越快越不能省。
  - **适用条件**：Agent 产出的代码即将合入或交付时。
  - **代价**：文章没有给出审查规模上限；面对大量 diff 需要借助 Agent Review、Bugbot 等工具辅助。

- **原话**（直接引语）：Ask for plans. Request explanations. Push back on approaches you don't like.
  - **译文**：要求先给计划。要求解释理由。对你不喜欢的方案提出反对。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Developing your workflow — They treat agents as capable collaborators
  - **证据分级**：`product`
  - **含义**：人主动追问计划和理由、否决不合适的方案，而不是被动接受输出。
  - **适用条件**：Agent 提出方案或实现路径，存在取舍需要人判断时。
  - **代价**：这是行为建议，没有给出判断方案好坏的标准；需要人具备评估方案的能力。

- **原话**（直接引语）：If a check is still failing after three rounds, Claude stops and brings in a human.
  - **译文**：如果检查连续三轮仍然失败，Claude 会停下来交给人工处理。
  - **来源**：[How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)
  - **定位**：Failing tests require human attention
  - **证据分级**：`first-party`
  - **含义**：限定自动修复轮数，检查连续失败三轮回退给人判断，而不是无限重试。
  - **适用条件**：Agent 自动跑检查并尝试修复失败时。
  - **代价**：三轮是 Claude Code 团队的阈值，不是通用最佳值；前两轮仍可能反复试错消耗时间。

- **原话**（直接引语）：Do that and your job shifts from reading every diff to defining what “done” looks like and reviewing the evidence, which is what lets you run many Claudes at once.
  - **译文**：做到这些后，你的工作会从逐个读 diff 转向定义“完成”是什么样并审阅证据，而这正是让你能同时运行许多 Claude 的原因。
  - **来源**：[How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)
  - **定位**：GOOD TESTS, GOOD RESULTS
  - **证据分级**：`first-party`
  - **含义**：人的职责从逐行读 diff 转为定义“完成”标准和审阅证据，这样才能同时跑多个 Claude。
  - **适用条件**：团队把更多验证交给自动检查、准备扩大 Agent 并行规模时。
  - **代价**：前提是验证层可信且规则不被改动篡改；定义 done 与审阅证据仍需人来做。

- **原话**（直接引语）：You can approve a PR, leave a comment with the changes you want, and trust that the PR will land without you having to take another look, as long as the changes that follow stay within your comments and do not add risk or scope.
  - **译文**：你可以批准一个 PR、留言说明你想改的地方，然后相信它会落地而不用再看第二眼，只要后续改动不超出你的评论、不增加风险或范围。
  - **来源**：[Our PRs doubled every 45 days. Here's how code review kept up.](https://claude.dev/blog/our-prs-doubled-every-45-days/)
  - **定位**：MAKING PR APPROVAL TUNABLE
  - **证据分级**：`first-party`
  - **含义**：人给出批准和评论约束后，后续改动只要不超出评论范围、不增加风险或范围，就无需再看一遍。
  - **适用条件**：审批流程中希望减少同一 PR 反复人工确认时。
  - **代价**：依赖系统能判断 PR 的意图或形状是否变化；超出评论、增加风险或改动敏感路径时仍需人重新审批。

- **原话**（直接引语）：You're still the architect of the process, so you're defining what to build, how to build it, and what the bar for merging is.
  - **译文**：你仍然是流程的架构师，因此你要定义做什么、怎么做，以及合并的门槛是什么。
  - **来源**：[A practical guide to shipping with Claude Code](https://claude.dev/blog/the-work-after-you-open-a-pr/)
  - **定位**：Introduction
  - **证据分级**：`first-party`
  - **含义**：即使把 PR 后续交给 Agent，人仍是流程架构师，定义做什么、怎么做以及合并门槛。
  - **适用条件**：引入 /ship、/steward 或自动审查代理处理 PR 后续时。
  - **代价**：原文也说明有些步骤只能人决定；自动化工具会漏 bug，仍需保留现有测试、扫描器和审查。

- **原话**（直接引语）：I'd like to make it clear that for the Claude Code team, the person who called the agent is responsible for a change. It's as if they typed it themselves.
  - **译文**：我想明确一点：对 Claude Code 团队来说，调用 Agent 的人对改动负责，就好像代码是 ta 自己敲的一样。
  - **来源**：[A practical guide to shipping with Claude Code](https://claude.dev/blog/the-work-after-you-open-a-pr/)
  - **定位**：THINGS TO TRY THIS WEEK
  - **证据分级**：`first-party`
  - **含义**：调用 Agent 的人对改动负责，等同于自己亲手写。
  - **适用条件**：团队允许 Agent 开 PR 或自动修改代码时。
  - **代价**：这是团队责任规范，不是自动检查；需要配合审查权限、分支保护与回滚机制。

- **原话**（直接引语）：Agents tend to give up on hard problems and misjudge their difficulty. Early on, helpers judged 47 of the 60 statements infeasible within the run’s budget, yet the team went on to prove most of them. Human encouragement at such moments can keep agents from stopping too early.
  - **译文**：Agent 容易在难题上放弃并误判难度。早期 helpers 判断 60 个命题中有 47 个在本次运行预算内不可行，但团队后来证明了其中大部分。在这种时刻，人的鼓励能让 Agent 不至于过早停止。
  - **来源**：[Safely scaling multi-agent teams with Claude Fable 5.2](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/)
  - **定位**：CONCLUSIONS
  - **证据分级**：`first-party`
  - **含义**：Agent 容易低估自己、过早放弃；人可在困难节点介入鼓励与重定向，避免任务过早停止。
  - **适用条件**：长时间无人值守任务中 Agent 报告“不可行”或想停下时。
  - **代价**：这是单次玩具实验的观察；人持续介入会增加协调成本，原文也强调人的方向在特定节点有用而非全程。

- **原话**（直接引语）：When the classifier blocks a tool call, the whole agent team stops and a person must review the block before the team can restart.
  - **译文**：当分类器拦截一次工具调用时，整个 Agent 团队都会停下，必须由人复核这次拦截后团队才能重启。
  - **来源**：[Safely scaling multi-agent teams with Claude Fable 5.2](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/)
  - **定位**：Real-time monitoring
  - **证据分级**：`first-party`
  - **含义**：安全分类器拦截工具调用时暂停整个 Agent 团队，等人工复核后才恢复。
  - **适用条件**：多 Agent 自主运行需要安全边界与人工兜底时。
  - **代价**：需要分类器和监控基础设施；原文实验中百万次调用没有一次达到拦截门槛，且拦截后全体暂停会损失进度。

- **原话**（直接引语）：Owning the outcome. A person is accountable for every change that ships, whoever typed it.
  - **译文**：对结果负责。每个上线的改动都由一个人负责，无论代码是谁敲的。
  - **来源**：[How the Claude Code team does code review](https://claude.dev/blog/solving-code-review-at-anthropic/)
  - **定位**：WHERE HUMANS STAY IN THE LOOP
  - **证据分级**：`first-party`
  - **含义**：无论代码是谁写的，每个上线改动都由一个人负责。
  - **适用条件**：团队让 Agent 直接提交或合并代码时。
  - **代价**：这是责任规范，不能替代检查；原文同节列出人仍负责方向、风险评审、架构与读证据。

### kol

- **原话**（直接引语）：Writes one plan and brings it to you in one plain-English approval step.
  - **译文**：写出一份计划，并用一步通俗易懂的审批交给你确认。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'The rest of the sprint', /autoplan row
  - **证据分级**：`first-party`
  - **含义**：规划可以自动生成，但构建前把计划压缩成一次明确的批准步骤交给人决定。
  - **适用条件**：希望 agent 先出方案，但进入实现前需要人批准方向时。
  - **代价**：README 自述；/autoplan 属默认 Core-10，但 README 注明规划评审尚未显示可测收益；审批只覆盖计划层，实施中仍可能偏离，且 you can ask for more 表示默认只有一次审查。

- **原话**（直接引语）：Reads your changes for bugs that pass CI and break production, fixes the obvious ones, and asks about the rest.
  - **译文**：检查你的改动中那些能通过 CI 却会在生产出问题的 bug，修复显而易见的部分，其余问题先问你。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'Start with four skills', /review row
  - **证据分级**：`first-party`
  - **含义**：Agent 自动修复明显问题，把需要判断的风险项交回给人决定，而不是全自动改完。
  - **适用条件**：代码改动进入评审，部分问题需要产品、风险或范围判断时。
  - **代价**：README 自述；obvious 与 the rest 的边界由技能判断，没有说明人工确认流程或指标；bugs that pass CI 提示 CI 覆盖不足，/review 也可能有误报或漏报。

- **原话**（直接引语）：[AUTO-FIXED] 2 issues. [ASK] Race condition → you approve the fix.
  - **译文**：[已自动修复] 2 个问题。[询问] 竞态条件 → 由你批准修复。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'How it works', illustrative end-to-end session
  - **证据分级**：`first-party`
  - **含义**：示例会话里 /review 自动处理 2 个问题，但竞态条件这类有风险改动标为 ASK 等人批准。
  - **适用条件**：Agent 评审可以分类自动修复与需要人批准的改动时。
  - **代价**：这是 README 的示意会话（illustrative），不是实测数据；哪些问题归为 ASK 未给出规则；仍需测试与 CI 兜底。

- **原话**（直接引语）：You own every subagent's work. Review the diff and write your own summary.
  - **译文**：每个子代理的工作都由你负责。审查 diff 并写你自己的总结。
  - **来源**：[pstack](https://github.com/cursor/plugins/tree/main/pstack)
  - **定位**：skills/poteto-mode/SKILL.md, section 'Subagents'
  - **证据分级**：`first-party`
  - **含义**：执行可以委托给子代理，但设计、审查与最终交付责任留在主控的人/主代理手里。
  - **适用条件**：使用子代理或 worker 并行实现时。
  - **代价**：pstack 同时主张可逆工作不要卡在等人类确认；责任集中并不等于每个决定都要人逐项审批，方向通过可审查的产出校正。

- **原话**（直接引语）：And I find this flow is a really nice combination of letting the AI go and do its work on accept mode and having a lot of upfront thinking, doing lots of thought via planning.
  - **译文**：我发现这个流程很好地结合了两点：让 AI 在自动接受模式下放手工作，以及在前置阶段大量思考、通过规划把问题想清楚。
  - **来源**：[How I use Claude Code for real engineering](https://www.youtube.com/watch?v=kZ-zzHVUrO4)
  - **定位**：09:36–09:45
  - **证据分级**：`first-party`
  - **含义**：人负责前置思考、拆阶段和澄清问题，执行阶段放手让 AI 做；方向由人先定。
  - **适用条件**：把大功能拆成多个阶段并跨上下文窗口执行时。
  - **代价**：他仍通过 GitHub issue 保存和共享计划、在每个阶段末尾人工审阅 diff；放手执行依赖计划已写好和阶段边界清晰。

- **原话**（直接引语）：worst comes to worst you can always fall back to the the good old programming because we have all the files here we can go over all the CSS and we can inspect everything
  - **译文**：最坏情况下你总能退回老派的编程方式，因为所有文件都在这里，我们可以逐项检查 CSS 和所有代码。
  - **来源**：[How I use LLMs](https://www.youtube.com/watch?v=EWvNQjAaOHw)
  - **定位**：78:23–78:32
  - **证据分级**：`first-party`
  - **含义**：人保留最终检查权和退回手工编程的能力；agent 可以放手生成，但方向与验收仍归人。
  - **适用条件**：用 agent 快速生成原型或个人应用时。
  - **代价**：他承认自己“没有完全跟上改动”“只能希望它能跑”，并说这种 vibe coding 适合原型；检查靠人手动浏览与测试，不是自动验证。

- **原话**（直接引语）：However, for pretty much all the products I’m involved in, I see humans as having a significant context advantage over current AI systems
  - **译文**：不过，在我参与的产品里，人类相对于当前 AI 系统仍拥有显著的上下文优势。
  - **来源**：[Three Key Loops for Building Great Software](https://www.deeplearning.ai/the-batch/three-key-loops-for-building-great-software)
  - **定位**：Three Key Loops for Building Great Software, Developer feedback loop paragraph
  - **证据分级**：`first-party`
  - **含义**：人对用户和产品运行环境的了解多于 AI，因此产品方向、取舍与反馈必须由人注入。
  - **适用条件**：产品方向、界面改进和用户流程等判断。
  - **代价**：他承认 AI 正帮助收集与分析用户反馈甚至辅助产品方向；人类优势是当前状态，且人不必做全部执行，只需在关键处注入知识。

- **原话**（直接引语）：The thing that we haven’t really automated yet is building new features, coming up with new ideas, and that also happens to be the thing that’s the most fun for me, and the thing that the model was the worst at. So now that’s the way that engineers spend time.
  - **译文**：我们还没有真正自动化的是构建新功能、提出新想法，而这恰好也是我最享受、模型最不擅长的事。所以现在工程师的时间花在这里。
  - **来源**：[Anthropic, Claude, Claude Code, AI Agents & the Future of Programming \| Lex Fridman Podcast #507](https://lexfridman.com/boris-cherny-katelyn-lesse-transcript/)
  - **定位**：(00:43:55)
  - **证据分级**：`first-party`
  - **含义**：人的工作转向提出新功能、新想法与方向判断；审查、合入与维护逐步交给自动系统。
  - **适用条件**：团队已自动化代码审查、合入决策与部分维护后。
  - **代价**：他在 00:43:14 说审查、合入决定已完全自动化，维护也在路上；人的方向工作并非不可自动化，只是当前分工如此。

- **原话**（直接引语）：No matter how much AI I use, I remain the accountable engineer.
  - **译文**：无论我用多少 AI，我仍然是负责任的工程师。
  - **来源**：[My LLM coding workflow going into 2026](https://addyosmani.com/blog/ai-coding-workflow/)
  - **定位**：Keep a human in the loop - verify, test, and review everything
  - **证据分级**：`first-party`
  - **含义**：最终责任、判断和验收留在人；AI 是助手而非可独立托付质量的开发者。
  - **适用条件**：任何进入生产的 agent 工作。
  - **代价**：这是规范而非机制；同文他也说“I am the senior dev; the LLM is there to accelerate me, not replace my judgment.”，需要配套审查与测试落地。

- **原话**（直接引语）：The model may write the line, but the Verdict is mine. The work of my team will not enter our dependent systems without my decision.
  - **译文**：模型可以写这一行代码，但最终裁决是我的。没有我的决定，团队的工作不会进入下游依赖系统。
  - **来源**：[Own the Outer Loop](https://addyosmani.com/blog/own-the-outer-loop/)
  - **定位**：Own the Outer Loop, opening section (Verdict definition)
  - **证据分级**：`first-party`
  - **含义**：模型承担写代码，人拥有进入生产/下游系统的最终生产决定权。
  - **适用条件**：任何会进入依赖系统、影响生产的 agent 工作。
  - **代价**：作者同时说人不必在内循环；人负责约束、抽样、审计和所有权循环，裁决责任不能自动化，但检查频率与范围需要设计。

- **原话**（直接引语）：I would look at the code & propose "for the next test add the keys in the reverse order". Then I'd look at the genie's work to see if it had done what I had asked.
  - **译文**：我会看代码，然后提出“下一个测试把键按逆序插入”，再检查 genie 的工作是否照做。
  - **来源**：[Augmented Coding: Beyond the Vibes](https://newsletter.kentbeck.com/p/augmented-coding-beyond-the-vibes)
  - **定位**：What did "intruding more on the design" look like in practice?
  - **证据分级**：`first-party`
  - **含义**：设计决定与下一个测试由人提出，agent 提供实现劳动并接受核对。
  - **适用条件**：设计敏感、需要控制实现方向的任务。
  - **代价**：这种逐测试介入是他为性能竞争的数据结构付出的代价，用来阻止 genie 超前写代码；普通任务未必需要如此细粒度。

- **原话**（直接引语）：Every time Ralph has taken a wrong direction in making CURSED, I haven't blamed the tools; instead, I've looked inside. Each time Ralph does something bad, Ralph gets tuned - like a guitar.
  - **译文**：每次 Ralph 在构建 CURSED 时走错方向，我都没有怪工具，而是向内看。每次 Ralph 做错事，就给它调一次音，像调吉他一样。
  - **来源**：[Ralph](https://ghuntley.com/ralph)
  - **定位**：Ralph Wiggum as a "software engineer"
  - **证据分级**：`first-party`
  - **含义**：循环失败时由操作者调整提示、规格和工具；人的技能决定产出，而不是把责任推给模型。
  - **适用条件**：诊断 agent 循环失败时。
  - **代价**：他说 Ralph “is deterministically bad in an undeterministic world”，缺陷是预期内、可识别、可解决的，不是被消除；调优需要持续观察。

- **原话**（直接引语）：Very important at this stage: turn off agent desktop notifications. Context switching is very expensive. In order to remain efficient, I found that it was my job as a human to be in control of when I interrupt the agent, not the other way around. Don't let the agent notify you.
  - **译文**：这个阶段很重要的一点：关掉 agent 的桌面通知。上下文切换非常昂贵。为了保持效率，我发现作为人，我的职责是掌握何时打断 agent，而不是反过来。别让 agent 通知你。
  - **来源**：[My AI Adoption Journey](https://mitchellh.com/writing/my-ai-adoption-journey)
  - **定位**：Step 4: Outsource the Slam Dunks
  - **证据分级**：`first-party`
  - **含义**：人掌握检查节奏和注意力分配；后台 agent 不应反向驱动人的中断。
  - **适用条件**：长时间后台运行的 agent。
  - **代价**：代价是 agent 不能及时打断人来升级问题；他接受这个取舍，建议在自然停顿时查看 agent。

### global-company

- **原话**（直接引语）：You can now edit AI-generated changes directly in the integrated diff view, giving you precise, on-the-fly control to accept, reject, or modify every line.
  - **译文**：现在你可以直接在集成的 diff 视图中编辑 AI 生成的改动，逐行精确地接受、拒绝或修改。
  - **来源**：[Unleash Your Development Superpowers: Refining the Core Coding Experience](https://developers.googleblog.com/unleash-your-development-superpowers-refining-the-core-coding-experience/)
  - **定位**：正文功能列表 / Inline Diff Views 条目
  - **证据分级**：`product`
  - **含义**：人保留对每处改动的接受、拒绝和修改权，在审查环节把握方向。
  - **适用条件**：AI 生成跨文件或多行改动，需要人工审阅并决定保留哪些内容时。
  - **代价**：产品能力描述，不证明团队实际审查流程；逐行确认会增加人工审阅时间。

- **原话**（直接引语）：We arrived at a consensus on more than a hundred different design decisions about our samples.
  - **译文**：我们就样例的一百多项不同设计决定达成了共识。
  - **来源**：[7 Technical Takeaways from Using Gemini to Generate Code Samples at Scale](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale)
  - **定位**：Takeaway 3: Be specific in your prompts / "Being specific in our prompts also meant" 列表第 2 项
  - **证据分级**：`first-party`
  - **含义**：人先定下判断标准和取舍，再把它们变成可执行规则。
  - **适用条件**：团队输出需要统一风格、但此前没有成文标准时。
  - **代价**：前期需要领域专家投入；团队自述涉及一百多项决定，没有说明耗时。

- **原话**（直接引语）：With human-on-the-loop, the agent runs the iteration itself — plan, implement, build, test, correct, repeat — while the engineer sets the goal, watches the run, steps in when it drifts, and approves the result.
  - **译文**：在人监督循环的模式下，代理自己跑完整轮迭代——计划、实现、构建、测试、修正、重复——工程师设定目标、观察过程、跑偏时介入并批准结果。
  - **来源**：[How Meta Built Forum With AI-Native Engineering](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/)
  - **定位**：From Human-In-The-Loop to Human-On-The-Loop / With human-on-the-loop 段
  - **证据分级**：`first-party`
  - **含义**：人负责目标和验收，把执行与迭代循环交给代理。
  - **适用条件**：任务可自动验证、人能在关键节点介入时。
  - **代价**：原文强调这是努力方向而非完成状态：部分阶段仍需工程师留在每次迭代中。

- **原话**（直接引语）：What we deliberately kept human was the target — deciding what a good outcome looks like is a product judgment, not something the system should define for itself.
  - **译文**：我们刻意保留给人决定的是目标——什么算好结果是产品判断，不该由系统自己定义。
  - **来源**：[How Meta Built Forum With AI-Native Engineering](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/)
  - **定位**：Applying the Same Discipline to Forum’s Feed / Building the stack 段
  - **证据分级**：`first-party`
  - **含义**：目标和好坏标准属于人的产品判断，不能交给系统自行决定。
  - **适用条件**：让代理探索架构方案或做产品取舍时。
  - **代价**：团队自述；文章同时承认有些阶段仍保持工程师在每次迭代中，完全放手尚未实现。

- **原话**（直接引语）：After hand-scoring a batch of real investigations we arrived at a workflow where the agent compresses the mechanical work and delivers a structured write-up to an engineer, who then validates whether a finding is a real bug or an intentional trade-off.
  - **译文**：手工给一批真实调查结果打分后，我们形成了这样的流程：代理压缩机械性工作，向工程师提交结构化报告，再由工程师判断发现的是真 bug 还是有意取舍。
  - **来源**：[How Meta Built Forum With AI-Native Engineering](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/)
  - **定位**：Applying the Same Discipline to Forum’s Feed / Operating the stack 段
  - **证据分级**：`first-party`
  - **含义**：专门调查代理产出结构化发现，最终真伪判断仍由工程师做。
  - **适用条件**：需要从日志、反馈或代码中调查问题，并把结论交给工程师决策时。
  - **代价**：流程先经人工打分调优；最终仍依赖工程师判断，代理结论不能直接当定论。

- **原话**（直接引语）：An engineer who can explain where AI does not yet help their work is demonstrating the judgement we are asking for.
  - **译文**：能说清 AI 目前在哪些工作上帮不上忙的工程师，展现的正是我们要求的判断力。
  - **来源**：[An update from Amazon engineering leadership on the role of the developer in the age of AI](https://www.aboutamazon.com/news/company-news/amazon-software-engineer-role-guideline-ai)
  - **定位**：备忘录 / 以 "If your work does not benefit from current AI tooling" 开头的段落
  - **证据分级**：`company-official`
  - **含义**：人的判断体现在知道 AI 何时适用、何时不适用，而不是无条件使用。
  - **适用条件**：团队推动 AI 采用、需要判断工具边界时。
  - **代价**：这是领导层对工程师的期望，没有给出评估方法；文中同时鼓励主动使用 AI 并记录无效场景。

- **原话**（直接引语）：We're now in the era of the Renaissance Developer, blending AI tools with human judgment and domain expertise to build entirely new things.
  - **译文**：我们正处在“文艺复兴式开发者”时代，把 AI 工具与人的判断和领域专长结合起来，构建全新的东西。
  - **来源**：[An update from Amazon engineering leadership on the role of the developer in the age of AI](https://www.aboutamazon.com/news/company-news/amazon-software-engineer-role-guideline-ai)
  - **定位**：文章引言 / "We're now in the era of the Renaissance Developer" 句
  - **证据分级**：`company-official`
  - **含义**：AI 是工具，方向与专业判断仍由人提供。
  - **适用条件**：讨论 AI 时代工程师角色与能力组合时。
  - **代价**：公司领导层的愿景表述，不是经过验证的实践结论。

- **原话**（直接引语）：The rise of AI agents capable of handling increasingly complex development tasks is shifting the developer’s role from implementation to orchestration. We’re moving toward a model where developers spend more time defining what needs to be built and validating approaches, rather than handling every implementation detail.
  - **译文**：能处理越来越复杂开发任务的 AI 代理正在把开发者的角色从实现转向编排。我们正在走向这样一种模式：开发者花更多时间定义要构建什么、验证方案，而不是处理每个实现细节。
  - **来源**：[How generative AI is transforming developer workflows at Amazon](https://aws.amazon.com/blogs/devops/how-generative-ai-is-transforming-developer-workflows-at-amazon/)
  - **定位**：The evolution of developer cognition / 最后一段
  - **证据分级**：`first-party`
  - **含义**：开发者更多负责定义目标、验证方案和验收判断，把实现细节交给代理。
  - **适用条件**：代理能承担实现细节、人需要聚焦需求与方案判断时。
  - **代价**：作者以“我们看到的若干新兴前沿”描述趋势，未给出量化证据。

### china-company

- **原话**（直接引语）：Multiple digital employees work together as a team with clear roles. You can manage the entire operation from a task board, with high-risk actions requiring your confirmation and every action being traceable.
  - **译文**：多个数字员工以清晰角色组成团队协作。你可以从任务板管理整个运行，高风险操作需要你确认，且每个动作可追溯。
  - **来源**：[Qoder CN suite](https://www.alibabacloud.com/help/en/lingma/introduction-of-lingma)
  - **定位**：Qoder CN suite features > Digital employees > QoderWake CN > Multi-Waker collaboration, one person leads a team
  - **证据分级**：`product`
  - **含义**：Agent 团队执行具体工作，人在任务板把握关键决策，高风险动作必须由人确认并留痕。
  - **适用条件**：Agent 能自主推进多步任务、但其中包含高风险或难以回滚操作的场景。
  - **代价**：产品能力说明，只覆盖高风险动作的确认，不说明人如何设定目标、优先级和验收标准；不能视为团队实践证据。

- **原话**（直接引语）：The key is to build AI around real-world scenarios. These scenarios capture real user needs and provide the data needed for models to keep improving.
  - **译文**：关键是要围绕真实场景构建 AI。真实场景捕捉真实用户需求，并提供模型持续改进所需的数据。
  - **来源**：[Tencent Cloud Debuts Productivity Agent Suite, Creating a New Gateway to AI for Users and Enterprises](https://www.tencent.com/en-us/articles/2202350.html)
  - **定位**：Dowson Tong and Shunyu Yao Share a Stage for a Dialogue on AI > paragraph 2
  - **证据分级**：`company-official`
  - **含义**：AI 的方向由真实场景和用户需求决定，而不是只由模型能力或技术方法推动。
  - **适用条件**：决定 AI 产品方向、任务优先级或投入重点时。
  - **代价**：高管在发布会上的战略表述，不是团队级开发工作流；不能据此推断具体项目里由谁补充需求和验收判断。

- **原话**（直接引语）：该流程主要由平台推进，人作为关键节点决定继续推进、打回返工还是补充更多信息（图 1）。
  - **来源**：[爱奇艺以 Kiwi Dev Hub 组织 AI 编码交付的工作流、真机验收与切换盲评](https://www.shaqiu.cn/tracking/practice%3Aiqiyi%3Akiwi-dev-hub%3A20261210)
  - **定位**：03 体系化破局：构建可信研发交付平台 > 总体架构段
  - **证据分级**：`secondary`
  - **含义**：流程可以自动推进，但人在关键节点决定继续、打回返工还是补充信息，保留方向与验收控制权。
  - **适用条件**：多 Agent 和多阶段流程中，需要明确哪些节点必须由人确认时。
  - **代价**：第三方转载的爱奇艺团队文章（secondary）；哪些节点必须等人确认、人需要看多少证据，原文只举例说明，未给出统一规则。

- **原话**（直接引语）：在真实的需求交付中，我们仍然拒绝Vibe Coding交付，AI 把代码改出来、界面看起来正常，但离真正达到上线标准还隔着一层，所以前期设计和后期review仍然至关重要。
  - **来源**：[爱奇艺以 Kiwi Dev Hub 组织 AI 编码交付的工作流、真机验收与切换盲评](https://www.shaqiu.cn/tracking/practice%3Aiqiyi%3Akiwi-dev-hub%3A20261210)
  - **定位**：02 规模化协作的四道门槛 > 2.3 交付验收标准：需求实现和项目架构之间的平衡
  - **证据分级**：`secondary`
  - **含义**：AI 能把代码改出来不代表达到上线标准；前期设计和后期人工 review 仍不能省。
  - **适用条件**：AI 改动需要合入并上线、存在架构、规范或验收风险时。
  - **代价**：第三方转载的爱奇艺团队文章（secondary）；属于团队立场，未量化拒绝或返工的比例；如何判断“达到上线标准”仍需项目自己定义。

## 3. align-goal-before-building

- **共同问题**：Agent 不清楚要做什么，容易直接写偏。
- **归并方法**：先对齐目标再动手：写清意图、规格、边界和验收条件；大任务先拆阶段或出计划。
- **来源覆盖**：来源 25 · 类别 4 · 主张 31
- **证据构成**：first-party 20 · company-official 3 · product 6 · secondary 2

### ai-vendor

- **原话**（直接引语）：For large changes, start by prompting Codex for an implementation plan using Ask mode, which then becomes the input for follow-up prompts when you switch to Code Mode. This two-step flow keeps Codex grounded and helps avoid errors in its output.
  - **译文**：对于较大的改动，先在 Ask 模式里让 Codex 给出实施计划，这个计划再作为切换到 Code 模式后继续提问的输入。这个两步流程让 Codex 有据可依，帮助减少输出中的错误。
  - **来源**：[How OpenAI uses Codex](https://openai.com/business/learn/how-openai-uses-codex/)
  - **定位**：Best practices — Start with Ask Mode
  - **证据分级**：`company-official`
  - **含义**：大改动先让 Agent 出实施计划，再用计划驱动后续生成，减少直接开写导致的方向偏差。
  - **适用条件**：改动范围较大、涉及多处调整，或 Agent 容易一开始就写偏时。
  - **代价**：文章只建议先索取计划，没有要求人工正式审批；很小的改动直接执行可能更快。

- **原话**（直接引语）：Codex works best with well-scoped tasks that would take you or a teammate about an hour to complete or a few hundred lines of code to implement.
  - **译文**：Codex 最适合范围清晰的任务：工作量大约相当于你或同事一小时能完成，或实现代码约几百行。
  - **来源**：[How OpenAI uses Codex](https://openai.com/business/learn/how-openai-uses-codex/)
  - **定位**：Best practices — Start with Ask Mode
  - **证据分级**：`company-official`
  - **含义**：把任务拆到范围清楚、能在约一小时或几百行内完成，Agent 输出更稳定。
  - **适用条件**：大任务可以拆成范围明确的小步时。
  - **代价**：文章也说明随着模型变强，Agent 能承担的任务规模会变大；固定按小时数切分可能很快过时。

- **原话**（直接引语）：The originator brainstorms with Claude and writes the result down as intent.md, a proto-spec in the originator's own terms. The artifact contains what is wanted, why, and under which constraints.
  - **译文**：提出者与 Claude 一起头脑风暴，把结果写成 intent.md，一份用提出者自己的话写的准规格文档。这份文档包含想要什么、为什么，以及在哪些约束下完成。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 1: Plan — Capture as intent.md (AI-native), p. 11
  - **证据分级**：`first-party`
  - **含义**：动手前先把意图、原因和约束写成可读、可提交的文档，作为后续阶段的输入。
  - **适用条件**：需求来自业务方或产品方，需要先澄清目标与边界再进入设计和实现时。
  - **代价**：需要产品或提出者审阅确认；前置条件是模板、共享版本库和提交权限，前期搭建有一次性成本。

- **原话**（直接引语）：Engineers start Claude Code sessions in plan mode, give Claude the approved spec.md from Stage 2: Design, and let it interview them, iterating on the plan until the engineer is happy with it.
  - **译文**：工程师在 plan mode 下启动 Claude Code 会话，把 Stage 2 设计阶段批准的 spec.md 交给 Claude，让它向自己提问，并不断迭代计划，直到工程师满意。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 3: Build — Claude Code plan mode as the default starting point, p. 19
  - **证据分级**：`first-party`
  - **含义**：实现前先由 Agent 读取代码、反问并写出计划，人迭代到满意后再开始编码。
  - **适用条件**：改动跨文件、需要明确实施顺序和验证方式时。
  - **代价**：需要已有 intent.md 或 spec.md 及仓库访问权限；实现偏离计划时，手册要求同步更新 plan.md，否则计划与 diff 会脱节。

- **原话**（直接引语）：The most impactful change you can make is planning before coding.
  - **译文**：你能做的最有影响的改变，是在编码之前先做计划。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Start with plans
  - **证据分级**：`product`
  - **含义**：先规划再让 Agent 写代码，是提升效果的关键一步。
  - **适用条件**：任务不是简单到可以跳过计划，且希望减少返工时。
  - **代价**：文章也说并非每个任务都需要详细计划，熟悉的小改动可以直接交给 Agent；如果 Agent 做出来不符合预期，文章建议回到计划重做，而不是继续补提示。

- **原话**（直接引语）：Plans open as Markdown files you can edit directly to remove unnecessary steps, adjust the approach, or add context the agent missed.
  - **译文**：计划会以 Markdown 文件打开，你可以直接编辑，删掉不必要的步骤、调整方案，或补充 Agent 漏掉的上下文。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Start with plans — Using Plan Mode
  - **证据分级**：`product`
  - **含义**：计划是可直接修改的文档，人可以在编码前调整目标、步骤和补充上下文。
  - **适用条件**：使用 Plan Mode 处理需要评审和调整方案的任务时。
  - **代价**：文章指出小任务可以不写详细计划；计划若不保存到工作区，团队复用和中断后续做都会受限。

- **原话**（直接引语）：The agent's success rate improves significantly with specific instructions. Compare "add tests for auth.ts" with "Write a test case for auth.ts covering the logout edge case, using the patterns in __tests__/ and avoiding mocks."
  - **译文**：指令越具体，Agent 的成功率提升越显著。比较“给 auth.ts 加测试”和“参照 __tests__/ 里现有的写法、避免 mock，为 auth.ts 写一个覆盖登出边界场景的测试用例”。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Developing your workflow — They write specific prompts
  - **证据分级**：`product`
  - **含义**：把目标、边界条件和参照写法写具体，Agent 才能对准预期结果。
  - **适用条件**：任务有明确场景、边界条件或可参照的既有写法时。
  - **代价**：文章没有给出指令模板；对探索性任务，过早限定写法可能缩小可选方案。

- **原话**（直接引语）：Before Claude changes any code, we can ask it to write down what "done" means as acceptance tests, which check the result like a user would (for example, that people stay logged in after the move). We do want to make sure we review those, but they're a lot shorter to review than the whole change at the end.
  - **译文**：在 Claude 修改任何代码前，我们可以让它把“完成”的含义写成验收测试，像用户一样检查结果（例如迁移后用户仍保持登录）。这些测试我们确实要审阅，但它们比最后审整个改动短得多。
  - **来源**：[Rethinking Claude Code best practices](https://claude.dev/blog/rethinking-claude-code-best-practices/)
  - **定位**：Write the tests first
  - **证据分级**：`first-party`
  - **含义**：动手前先让 Agent 把“完成”定义写成面向用户的验收测试，人只需审更短的测试而非整份改动。
  - **适用条件**：改动会触及用户可见流程、需要先明确完成标准时。
  - **代价**：测试仍需人审；写测试本身也花时间，且单元测试可能全通过但功能仍坏，原文另建议优先端到端测试。

- **原话**（直接引语）：Give Claude the goal, the reasons behind it, and completion criteria.
  - **译文**：给 Claude 目标、目标背后的原因，以及完成标准。
  - **来源**：[Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)
  - **定位**：Overall guidance — Process guidance
  - **证据分级**：`first-party`
  - **含义**：给 Agent 目标、目标背后的原因和完成标准，而不是逐步指令。
  - **适用条件**：给 Agent 布置任务、写提示或 harness 指令时。
  - **代价**：原文补充：只有步骤顺序或完整性确实重要时才规定步骤；复杂风险仍需边界与检查。

### kol

- **原话**（直接引语）：/office-hours turns a feature request into a sharper problem, a better wedge, and a design doc the rest of the stack can use.
  - **译文**：/office-hours 把一个功能请求变成更清晰的问题、更好的切入点，以及其余技能栈可以使用的设计文档。
  - **来源**：[gstack \| Garry Tan's Workflow for Claude Code and Codex](https://gstack.lol/)
  - **定位**：Sprint Shape, 01 Think
  - **证据分级**：`first-party`
  - **含义**：动手前先用 /office-hours 重新框定问题，产出可被后续命令继承的设计文档，再进入规划与实现。
  - **适用条件**：新想法或功能请求尚停留在表层描述，需要先澄清问题与方向时。
  - **代价**：站点自述，没有给出效果数据；README 也承认规划类评审命令尚未显示可测量收益；框定偏产品取向，纯重构或修 bug 任务未必适用。

- **原话**（直接引语）：/plan-ceo-review, /plan-eng-review, and /plan-design-review pressure-test scope, architecture, UX, and tests before code starts.
  - **译文**：/plan-ceo-review、/plan-eng-review 和 /plan-design-review 在写代码前对范围、架构、UX 和测试做压力检验。
  - **来源**：[gstack \| Garry Tan's Workflow for Claude Code and Codex](https://gstack.lol/)
  - **定位**：Sprint Shape, 02 Plan
  - **证据分级**：`first-party`
  - **含义**：在实现前用专门评审命令从产品、工程、设计角度审视范围、架构、UX 与测试计划。
  - **适用条件**：计划已经成形、但范围、架构或测试安排需要先被挑战时。
  - **代价**：站点自述；README 说明规划评审尚未显示可测收益，且 /plan-design-review 为 opt-in 设计包，默认只装 Core-10；评审质量仍依赖输入与人的判断。

- **原话**（直接引语）：Locks architecture, data flow, edge cases and the test plan before code.
  - **译文**：在写代码前锁定架构、数据流、边界情况和测试计划。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'The rest of the sprint', /plan-eng-review row
  - **证据分级**：`first-party`
  - **含义**：用 /plan-eng-review 在实现前固定架构、数据流、边界用例与测试计划。
  - **适用条件**：需要先定工程方案与测试范围，再让 agent 写代码时。
  - **代价**：README 自述；/plan-eng-review 属默认 Core-10，但 README 同时注明规划评审尚未显示可测收益，建议把它们用于必须经历的思考过程；计划仍需人审。

- **原话**（直接引语）：personally, i don't believe in planning. the best spec is code.
  - **译文**：就个人而言，我不信规划。最好的规格就是代码。
  - **来源**：[pstack](https://github.com/cursor/plugins/tree/main/pstack)
  - **定位**：README.md, section 'why are there no planning skills?'
  - **证据分级**：`first-party`
  - **含义**：反例：先对齐目标不一定要先写计划文档；可运行的代码与原型本身可以作为规格。
  - **适用条件**：设计问题能用原型或代码直接验证，且作者用只读调查、/architect 与 /arena 先降低不确定性时。
  - **代价**：这是对“大任务先出计划”的限制，不是否定目标对齐；pstack 仍要求先理解代码、先定数据形状，需求模糊或不可逆改动仍需要明确意图与验收条件。

- **原话**（直接引语）：Whenever I embark out on a big piece of work, I'm always thinking about creating a plan first.
  - **译文**：每当我开始一件大工作时，我总会想着先做一份计划。
  - **来源**：[How I use Claude Code for real engineering](https://www.youtube.com/watch?v=kZ-zzHVUrO4)
  - **定位**：00:50–00:55
  - **证据分级**：`first-party`
  - **含义**：大任务先进入计划模式，让 agent 探索代码、提出澄清问题并产出计划，再动手写代码。
  - **适用条件**：跨多个文件、可能超过单个上下文窗口的功能开发。
  - **代价**：他的初始提示是口述的、几乎没打磨；计划质量靠规则文件约束，且他会在计划后人工回答澄清问题，不是一次性自动规划。

- **原话**（直接引语）：a coder agent first runs a planner to build a plan that lists of the steps needed to complete the task
  - **译文**：编码 agent 会先运行一个规划器，生成列出完成任务所需步骤的计划。
  - **来源**：[Andrew Ng On AI Agentic Workflows And Their Potential For Driving AI Progress](https://www.youtube.com/watch?v=q1XFm21I-VQ)
  - **定位**：20:18–20:24
  - **证据分级**：`first-party`
  - **含义**：把任务先拆成步骤计划，再检索工具描述并生成代码；计划是执行前的对齐步骤。
  - **适用条件**：多步骤编码或视觉任务，且工具与步骤可被显式列出时。
  - **代价**：这是 agent 内部自动规划，不是人写的规格；演示来自单一开源视觉 agent，他后文还说提示词措辞仍需反复调整才能更具体地描述步骤。

- **原话**（直接引语）：Given a product specification and optionally a set of evals (that is, a dataset against which to measure performance), we can have an AI agent write code, test its work, and keep iterating until the code is bug-free and meets its specification.
  - **译文**：给定产品规格以及可选的评测集（用于衡量表现的数据集），我们可以让 AI agent 写代码、测试自己的工作，并不断迭代，直到代码无缺陷且满足规格。
  - **来源**：[Three Key Loops for Building Great Software](https://www.deeplearning.ai/the-batch/three-key-loops-for-building-great-software)
  - **定位**：Three Key Loops for Building Great Software, Agentic coding loop paragraph
  - **证据分级**：`first-party`
  - **含义**：用规格与 evals 定义验收条件，让 agent 在循环里测试并迭代直到满足规格。
  - **适用条件**：0 到 1 产品或需要 agent 长时间自治构建的任务。
  - **代价**：规格仍需人把愿景翻译出来，看到实现后可能改规格；evals 是在系统反复遇到某些问题时才建立，不是默认必备；示例是小型个人应用。

- **原话**（直接引语）：We spend all this time planning and making these really detailed specs up front. And now this is all gone. I don’t do planning with Claude. I just tell it broadly to do stuff.
  - **译文**：过去我们花大量时间做规划、写非常详细的前置规格。现在这些都没了。我不和 Claude 做规划，只是宽泛地告诉它要做什么。
  - **来源**：[Anthropic, Claude, Claude Code, AI Agents & the Future of Programming \| Lex Fridman Podcast #507](https://lexfridman.com/boris-cherny-katelyn-lesse-transcript/)
  - **定位**：(00:24:16)
  - **证据分级**：`first-party`
  - **含义**：反例：对强模型可以只给目标层级的意图，让它自行决定步骤；他的提示从“修好这个测试”变成“保持代码库健康”“一直做下去”（00:20:59）。
  - **适用条件**：模型足够强，且有自动审查、安全/隐私扫描与另一 Claude 批准等落地检查链兜底时。
  - **代价**：这是对“先写详细规格”这一半的限制，不是否定说清目标；他能这样做依赖 00:45:42 的自动检查链，没有该类检查系统的团队不能直接照搬。

- **原话**（直接引语）：For production code my LLM usage is much more authoritarian: I treat it like a digital intern, hired to type code for me based on my detailed instructions.
  - **译文**：写生产代码时，我用 LLM 的方式要专制得多：把它当成按我详细指令打字的数字实习生。
  - **来源**：[Here’s how I use LLMs to help me write code](https://simonwillison.net/2025/Mar/11/using-llms-for-code/)
  - **定位**：Tell them exactly what to do
  - **证据分级**：`first-party`
  - **含义**：生产代码要精确指定函数签名、错误行为和技术选择，模型负责填充实现与测试。
  - **适用条件**：生产代码，且约束、接口和验收明确时。
  - **代价**：他把这种用法与 vibe coding 原型分开；学习与探索阶段保留宽松模式，所以不是所有场景都适合专制式指令。

- **原话**（直接引语）：For a new project, I’ll describe the idea and ask the LLM to iteratively ask me questions until we’ve fleshed out requirements and edge cases. By the end, we compile this into a comprehensive spec.md - containing requirements, architecture decisions, data models, and even a testing strategy.
  - **译文**：新项目里，我会描述想法，让 LLM 反复向我提问，直到需求与边界情况都被厘清。最后我们把它整理成一份完整的 spec.md，包含需求、架构决策、数据模型，甚至测试策略。
  - **来源**：[My LLM coding workflow going into 2026](https://addyosmani.com/blog/ai-coding-workflow/)
  - **定位**：Start with a clear plan (specs before code)
  - **证据分级**：`first-party`
  - **含义**：先让模型反问补齐需求与边界，再固化为可加载的 spec.md，之后按计划执行。
  - **适用条件**：任何非平凡功能或新项目。
  - **代价**：他把计划视为自己的工件，会亲自迭代并让 AI 批评修改；计划必须加载进上下文才算落地，写码阶段还要拆小步。

- **原话**（直接引语）：Always follow the instructions in plan.md. When I say "go", find the next unmarked test in plan.md, implement the test, then implement only enough code to make that test pass.
  - **译文**：始终遵循 plan.md 中的指令。当我说“go”时，在 plan.md 里找到下一个未标记的测试，实现该测试，然后只写让该测试通过的最小代码。
  - **来源**：[Augmented Coding: Beyond the Vibes](https://newsletter.kentbeck.com/p/augmented-coding-beyond-the-vibes)
  - **定位**：Appendix 1: System Prompt
  - **证据分级**：`first-party`
  - **含义**：用 plan.md 作为共享契约，每个增量由人的 “go” 信号触发，且以测试通过为边界。
  - **适用条件**：多步骤、设计敏感的 agent 编码任务。
  - **代价**：他在前两次尝试因复杂度累积而卡住后才加大介入；plan.md 需人维护和按 go 推进，不是一次性自动规划。

- **原话**（直接引语）：Specs are formed through a conversation with the agent at the beginning phase of a project. Instead of asking the agent to implement the project, what you want to do is have a long conversation with the LLM about your requirements for what you're about to implement. Once your agent has a decent understanding of the task to be done, it's at that point that you issue a prompt to write the specifications out, one per file, in the specifications folder.
  - **译文**：规格来自项目开始时与 agent 的对话。先别让 agent 实现项目，而是就你要做的事与 LLM 长谈需求；等它足够理解任务后，再让它把规格按文件写进 specifications 目录。
  - **来源**：[Ralph](https://ghuntley.com/ralph)
  - **定位**：first some fundamentals
  - **证据分级**：`first-party`
  - **含义**：先通过长对话对齐需求，再把规格写成分文件工件，供后续每轮循环重读。
  - **适用条件**：启动长时间运行的 agent 循环项目前。
  - **代价**：规格错了整个构建会走错方向，他也承认容易怪工具而不怪操作者；规格每轮都会消耗上下文（burning the allocation of the specifications every loop），且他因一条错误规格浪费了一个月。

- **原话**（直接引语）：Break down sessions into separate clear, actionable tasks. Don't try to "draw the owl" in one mega session.
  - **译文**：把会话拆成一个个清晰、可执行的任务。别想在一个巨型会话里“一步画出猫头鹰”。
  - **来源**：[My AI Adoption Journey](https://mitchellh.com/writing/my-ai-adoption-journey)
  - **定位**：Step 2: Reproduce Your Own Work
  - **证据分级**：`first-party`
  - **含义**：任务颗粒度与阶段分离是提升 agent 质量的第一杠杆；模糊请求要把规划会话与执行会话分开。
  - **适用条件**：任何非平凡的 agent 任务。
  - **代价**：他是通过把每项工作手工和 agent 各做一遍才学到这些经验，代价很高；更泛指他也强调要识别什么时候不该用 agent。

### global-company

- **原话**（直接引语）：The agent analyzes your request, proposes a multi-step plan for your approval and then executes it.
  - **译文**：代理会分析你的请求，提出一份多步计划供你批准，然后再执行。
  - **来源**：[Unleash Your Development Superpowers: Refining the Core Coding Experience](https://developers.googleblog.com/unleash-your-development-superpowers-refining-the-core-coding-experience/)
  - **定位**：正文功能列表 / Agent Mode with Auto Approve 条目
  - **证据分级**：`product`
  - **含义**：动手前先给出可审阅的步骤计划，经人批准后再执行。
  - **适用条件**：任务跨多个文件或步骤，需要先确认方案再改动时。
  - **代价**：产品功能说明，没有团队使用效果数据；同一条目提供 Auto Approve 跳过逐步人工确认，说明计划审阅也可被关闭。

- **原话**（直接引语）：Be specific in your prompts, and make the implicit explicit.
  - **译文**：提示要具体，把隐含要求明确说出来。
  - **来源**：[7 Technical Takeaways from Using Gemini to Generate Code Samples at Scale](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale)
  - **定位**：Takeaway 3: Be specific in your prompts / 第 1 段
  - **证据分级**：`first-party`
  - **含义**：动手前把意图、规则和边界写清楚，减少模型自由发挥。
  - **适用条件**：输出需要严格符合既定规范、风格或教学标准时。
  - **代价**：团队为样例达成了一百多项设计决定的共识；规则繁多的场景前期编写成本高。

- **原话**（直接引语）：It was clear that we have to break down the problem into smaller subproblems. We had to decompose. For us, this meant breaking down the sample file into multiple parts.
  - **译文**：很明显，我们必须把问题拆成更小的子问题，也就是做分解。对我们来说，这意味着把样例文件拆成多个部分。
  - **来源**：[7 Technical Takeaways from Using Gemini to Generate Code Samples at Scale](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale)
  - **定位**：Takeaway 1: Decompose / 第 3 段
  - **证据分级**：`first-party`
  - **含义**：大任务先拆成边界更清楚的子问题，再分别生成。
  - **适用条件**：单个提示要求生成整份文件或完整功能、偏差较多时。
  - **代价**：文中按样例文件结构（snippet 与 CLI 逻辑）拆分；拆法依赖任务结构，拆得过细会增加拼接和一致性成本。

- **原话**（直接引语）：Planning as technical specification: Agentic execution requires extreme precision. Ambiguity that an engineer might resolve through intuition results in agent failure. We invested in rigorous upstream decomposition and machine-readable context, which tightened the engineering loop for engineers and agents alike.
  - **译文**：把计划当作技术规格：代理执行需要极高的精确度。人类工程师可以靠直觉消解的二义性，会导致代理失败。我们投入做严格的上游分解和机器可读的上下文，让工程师和代理的循环都更紧凑。
  - **来源**：[How Meta Built Forum With AI-Native Engineering](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/)
  - **定位**：From Human-In-The-Loop to Human-On-The-Loop / Planning as technical specification 段
  - **证据分级**：`first-party`
  - **含义**：先把目标、边界和规格拆到无歧义、机器可读，再交给代理执行。
  - **适用条件**：让代理承担较完整任务、希望减少人工临时补充意图时。
  - **代价**：作者称这是努力方向而非完成状态；前期分解和规格编写需要工程师投入，二义性无法完全消除。

### china-company

- **原话**（直接引语）：针对从 0 到 1 的开发任务，用户也只需输入自然语言描述需求，即可自动完成理解需求、拆解开发任务、编码、测试和修复等全链路开发过程。
  - **来源**：[通义灵码 AI 程序员正式上线！](https://developer.aliyun.com/article/1610941)
  - **定位**：正文「AI 程序员，数十倍提效」一节，云栖大会现场演示段
  - **证据分级**：`product`
  - **含义**：用户给出自然语言需求后，AI 先把需求理解清楚并拆成开发任务，再进入编码、测试和修复；先对齐目标与任务拆解再动手。
  - **适用条件**：需求能用自然语言较完整描述、任务边界相对清晰的 0 到 1 开发任务。
  - **代价**：产品文章描述的是能力演示；没有说明需求有歧义时如何澄清，也不能证明阿里内部团队实际按此流程工作。

- **原话**（直接引语）：Quest 2.0 upgrade: This major upgrade to task planning and execution allows Quest to automatically break down complex development tasks into executable steps, delivering project-level results from end to end.
  - **译文**：Quest 2.0 升级：这次任务规划与执行的重大升级让 Quest 能自动把复杂开发任务拆解成可执行步骤，端到端交付项目级结果。
  - **来源**：[Qoder CN suite](https://www.alibabacloud.com/help/en/lingma/introduction-of-lingma)
  - **定位**：Qoder CN suite features > Software development > Qoder CN > Quest 2.0 upgrade
  - **证据分级**：`product`
  - **含义**：先把复杂开发任务拆成可执行步骤再执行，以项目级结果为目标。
  - **适用条件**：任务较大、可以分步实施并能按步骤检查的复杂开发需求。
  - **代价**：产品文档只说明 Quest 2.0 的能力，不证明团队实际使用方式；拆解后的步骤质量与人工确认环节未描述。

- **原话**（直接引语）：Yao said AI is entering a new phase, with the focus shifting from finding the right methods to identifying the right problems to solve.
  - **译文**：姚顺雨表示，AI 正进入新阶段，重点正从寻找正确的方法转向确定要解决的正确问题。
  - **来源**：[Tencent Cloud Debuts Productivity Agent Suite, Creating a New Gateway to AI for Users and Enterprises](https://www.tencent.com/en-us/articles/2202350.html)
  - **定位**：Dowson Tong and Shunyu Yao Share a Stage for a Dialogue on AI > paragraph 3
  - **证据分级**：`company-official`
  - **含义**：先把要解决的问题选对、定义清楚，再谈方法和执行。
  - **适用条件**：AI 能力不再稀缺、团队容易直接开始做方案而忽略问题本身时。
  - **代价**：公司高管的战略判断，不是团队开发流程细节；没有说明如何在具体项目中判断问题是否选对。

- **原话**（直接引语）：要求分析 Agent 除输出设计方案之外，同时需注影响范围和验收Case
  - **来源**：[爱奇艺以 Kiwi Dev Hub 组织 AI 编码交付的工作流、真机验收与切换盲评](https://www.shaqiu.cn/tracking/practice%3Aiqiyi%3Akiwi-dev-hub%3A20261210)
  - **定位**：03 体系化破局：构建可信研发交付平台 > 3.2 适配多项目异构流程 > KiwiSpec 交接规范段
  - **证据分级**：`secondary`
  - **含义**：在开发前先由分析 Agent 产出设计方案、影响范围和验收 Case，作为后续开发的约束。
  - **适用条件**：需求进入开发前，需要先对齐改动范围和可验收标准时。
  - **代价**：第三方转载的爱奇艺团队文章（secondary）；原文此处的“需注”疑为笔误，引文保持原样。验收 Case 是否真的被开发 Agent 使用未给出独立数据。

- **原话**（直接引语）：规格化输入则通过BDD、测试契约等方式描述前置条件、操作和预期结果，智能体按照既定规格执行，适用于常规回归与明确业务流程。
  - **来源**：[测试智能体驱动质量工程范式革新，腾讯、小红书、58同城实践案例](https://www.shaqiu.cn/article/58)
  - **定位**：案例1：腾讯测试智能体TestMate实践 > 两类输入模式段
  - **证据分级**：`secondary`
  - **含义**：对常规回归和明确流程，用 BDD 或测试契约写清前置条件、操作和预期结果，再让 Agent 执行。
  - **适用条件**：测试路径和预期结果比较明确、需要稳定回归时。
  - **代价**：沙丘智库的第三方总结（secondary），非腾讯官方文档；规格本身需要维护，目标式探索模式则不靠固定规格，两者是取舍。

## 4. provide-project-context

- **共同问题**：Agent 不懂项目的约定和隐性知识。
- **归并方法**：给够用且可维护的上下文：代码导航、关键约定、依赖关系和领域知识按需提供。
- **来源覆盖**：来源 25 · 类别 4 · 主张 33
- **证据构成**：first-party 20 · company-official 3 · product 8 · secondary 2

### ai-vendor

- **原话**（直接引语）：Codex responds better when prompts mirror how you’d describe a change in a PR or issue. That means including file paths, component names, diffs, and doc snippets when relevant. Prompting with patterns like “Implement this the same way it’s done in [module X]” improves results.
  - **译文**：当提示写得像你在 PR 或 issue 里描述一项改动时，Codex 表现更好。这意味着在相关时附上文件路径、组件名、diff 和文档片段；使用“按 [模块 X] 的做法实现”这类提示模式能改善结果。
  - **来源**：[How OpenAI uses Codex](https://openai.com/business/learn/how-openai-uses-codex/)
  - **定位**：Best practices — Structure your prompt as if you are writing a Github Issue
  - **证据分级**：`company-official`
  - **含义**：像写 issue 或 PR 说明那样，把文件、组件、差异和参考实现作为项目上下文交给 Agent。
  - **适用条件**：改动依赖现有代码结构、约定或可参照的模块时。
  - **代价**：文章只要求提供与当前改动相关的内容；没有给出上下文的维护方式，堆砌无关材料反而会干扰。

- **原话**（直接引语）：Maintain an AGENTS.md file to help Codex operate more effectively in your repo across prompts. These files typically include naming conventions, business logic, known quirks, or dependencies Codex can’t infer from the code alone.
  - **译文**：维护一个 AGENTS.md 文件，让 Codex 在仓库中跨多次提示更有效地工作。这类文件通常包含命名约定、业务逻辑、已知怪癖，以及 Codex 无法仅从代码推断出来的依赖关系。
  - **来源**：[How OpenAI uses Codex](https://openai.com/business/learn/how-openai-uses-codex/)
  - **定位**：Best practices — Use AGENTS.md to supply persistent context
  - **证据分级**：`company-official`
  - **含义**：把代码里看不出来的约定、业务逻辑和依赖写进仓库内的持久上下文文件，跨提示复用。
  - **适用条件**：项目存在隐性约定、业务规则或依赖关系，单靠读代码无法推断时。
  - **代价**：文章没有说明由谁维护、多久更新或文件多大；内容过时会跨任务持续误导 Agent。

- **原话**（直接引语）：CLAUDE.md gives Claude the context a new joiner would need, covering conventions, commands, architecture, and the mistakes the team sees most often.
  - **译文**：CLAUDE.md 给 Claude 提供一名新成员所需要的上下文，涵盖约定、命令、架构，以及团队最常看到的错误。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 3: Build — The CLAUDE.md, p. 23
  - **证据分级**：`first-party`
  - **含义**：把项目约定、命令、架构和常见错误写进 Agent 每次会话都会读取的文件。
  - **适用条件**：团队有稳定的开发约定、构建测试命令和架构知识时。
  - **代价**：手册建议控制在一页以内，因为 Claude 每次会话都全量读取，过时内容会占用上下文；需要随错误重复出现而持续更新并像代码一样评审。

- **原话**（直接引语）：As you get more comfortable with agents writing code, your job becomes giving each agent the context it needs to complete its task.
  - **译文**：随着你越来越习惯 Agent 写代码，你的工作就变成给每个 Agent 提供完成其任务所需的上下文。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Managing context
  - **证据分级**：`product`
  - **含义**：人的职责转向为每个 Agent 提供完成当前任务所需的那部分上下文。
  - **适用条件**：Agent 处理带有特定项目背景或历史的任务时。
  - **代价**：文章没有说明上下文如何在会话之间共享或更新；长对话会积累噪声，效果下降时需要开新会话。

- **原话**（直接引语）：Keep it simple: if you know the exact file, tag it. If not, the agent will find it. Including irrelevant files can confuse the agent about what's important.
  - **译文**：保持简单：如果你知道确切文件就标出来；不知道的话，Agent 会自己找。把无关文件塞进来会让 Agent 搞不清什么才重要。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Managing context — Let the agent find context
  - **证据分级**：`product`
  - **含义**：上下文够用就好：需要时点名关键文件，其余交给 Agent 搜索，避免无关信息干扰。
  - **适用条件**：Agent 具备代码搜索工具，且任务涉及的文件范围不完全确定时。
  - **代价**：依赖 Agent 的搜索能力；文章没有讨论仓库过大或搜索失败时的替代做法。

- **原话**（直接引语）：Rules provide persistent instructions that shape how the agent works with your code. Think of them as always-on context that the agent sees at the start of every conversation.
  - **译文**：Rules 提供持久指令，影响 Agent 如何与你的代码协作。可以把它们看成每次会话开始时 Agent 都会看到的常驻上下文。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Extending the agent — Rules: Static context for your project
  - **证据分级**：`product`
  - **含义**：把每次会话都要遵守的项目约定写成常驻规则。
  - **适用条件**：团队有稳定的命令、代码风格或工作流约束，希望每次都应用时。
  - **代价**：文章建议规则只保留要点、引用文件而不是复制内容，防止过时；容易膨胀成完整风格指南。

- **原话**（直接引语）：Unlike Rules which are always included, Skills are loaded dynamically when the agent decides they're relevant. This keeps your context window clean while giving the agent access to specialized capabilities.
  - **译文**：与始终包含的 Rules 不同，Skills 在 Agent 判断相关时才动态加载。这样既保持上下文窗口干净，又让 Agent 能用上专门能力。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Extending the agent — Skills: Dynamic capabilities and workflows
  - **证据分级**：`product`
  - **含义**：把领域知识按需加载，而不是全部常驻在提示里。
  - **适用条件**：有较多专门知识或流程，但每次任务只会用到其中一部分时。
  - **代价**：文章注明 Agent Skills 当时只在 nightly 发布通道可用；是否加载取决于 Agent 自己的判断。

- **原话**（直接引语）：Your CLAUDE.md file should really only include the things that Claude cannot see from your code, like a service that is still using the legacy source somewhere but it's not referenced directly in the code, or the exact command to run your tests. But everything else, like what stack you're using or where to look, can be removed.
  - **译文**：你的 CLAUDE.md 其实只应包含 Claude 从代码里看不到的信息，比如某个服务仍在使用遗留数据源但代码里没有直接引用，或者运行测试的确切命令。其余像技术栈是什么、去哪里找代码之类的内容都可以删掉。
  - **来源**：[Rethinking Claude Code best practices](https://claude.dev/blog/rethinking-claude-code-best-practices/)
  - **定位**：REMOVE UNNECESSARY INSTRUCTIONS
  - **证据分级**：`first-party`
  - **含义**：CLAUDE.md 只放代码里看不出的信息（隐性依赖、测试命令），目录结构或技术栈等能从代码看到的可删。
  - **适用条件**：维护 CLAUDE.md 或其他 Agent 指令文件时。
  - **代价**：需要团队判断哪些知识真的无法从代码推断；原文建议随模型换代重新审查。

- **原话**（直接引语）：The prompt that replaced it told Claude to match the surrounding code’s “comment density, naming, and idiom,” so Claude decided based on the codebase context.
  - **译文**：取代它的提示让 Claude 匹配周围代码的“注释密度、命名和惯用法”，于是 Claude 根据代码库上下文来做决定。
  - **来源**：[Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)
  - **定位**：Fixed process guidance
  - **证据分级**：`first-party`
  - **含义**：用“参照周围代码”的上下文指令替代一刀切规则，让 Agent 根据代码库现状做决定。
  - **适用条件**：代码风格或约定因目录而异、固定规则容易误伤时。
  - **代价**：前提是代码库本身有可参照的一致约定；若周围代码质量差，匹配会比较照抄坏模式。

- **原话**（直接引语）：The good ones are short. They say what failure looks like in that repo (for docs it's "it lies," for config it's "it misroutes"), cap the nits, list paths to skip, and ask for a file and line as evidence instead of a guess from a name.
  - **译文**：写得好的 REVIEW.md 都很短。它们说明该仓库里失败长什么样（对文档是“它撒谎”，对配置是“它路由错了”），限制吹毛求疵的数量，列出要跳过的路径，并要求用文件和行号作证据，而不是凭名字猜。
  - **来源**：[How the Claude Code team does code review](https://claude.dev/blog/solving-code-review-at-anthropic/)
  - **定位**：1. The work is verified before anyone else looks
  - **证据分级**：`first-party`
  - **含义**：好的 REVIEW.md 短而具体：写清该仓库失败长什么样、限制吹毛求疵、列出跳过路径并要求给文件和行号证据。
  - **适用条件**：为代码所有者的模块编写审查规则文件 REVIEW.md 时。
  - **代价**：原文提醒要单独检查审查器是否真的遵守 REVIEW.md；且它放在默认分支，PR 改不到。

### kol

- **原话**（直接引语）：Implementation runs against a real brief instead of improvised prompts and shifting intent.
  - **译文**：实现阶段依据一份真实的简报运行，而不是临时拼凑的提示和不断变化的意图。
  - **来源**：[gstack \| Garry Tan's Workflow for Claude Code and Codex](https://gstack.lol/)
  - **定位**：Sprint Shape, 03 Build
  - **证据分级**：`first-party`
  - **含义**：用前置阶段产出的明确 brief 作为实现输入，避免临时提示和意图漂移。
  - **适用条件**：实现需要承接前期对齐好的目标、边界与决策时。
  - **代价**：站点自述，无效果数据；brief 的质量取决于 /office-hours 等上游步骤；README 称规划评审尚无测量收益；brief 仍需随发现更新。

- **原话**（直接引语）：gstack adds roles, order, review gates, QA, and release checks so each step inherits context from the one before it.
  - **译文**：gstack 增加角色、顺序、评审门禁、QA 和发布检查，让每一步都继承前一步的上下文。
  - **来源**：[gstack \| Garry Tan's Workflow for Claude Code and Codex](https://gstack.lol/)
  - **定位**：FAQ, Why not just use a blank prompt?
  - **证据分级**：`first-party`
  - **含义**：把上下文传递做进有序流程：前一步的产物成为后一步的输入，而不是每次从空白提示重来。
  - **适用条件**：多阶段交付中，后一步需要理解前一步决策与产出时。
  - **代价**：这是站点对流程设计的说明；上下文继承依赖设计文档、计划与 brief 能被后续命令正确读取，站点未说明截断、过期或冲突如何处理。

- **原话**（直接引语）：Pushes back on your framing before you write code and writes a design doc the other skills read.
  - **译文**：在写代码前先挑战你的问题框定，并写一份其余技能会读取的设计文档。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'Start with four skills', /office-hours row
  - **证据分级**：`first-party`
  - **含义**：设计文档是仓库里共享的上下文工件，供后续技能读取，而不是只留在对话里。
  - **适用条件**：后续多个技能需要继承同一个问题定义与设计决策时。
  - **代价**：README 自述；设计文档需要下游技能真正读取并保持更新；README 的规划评审尚未显示可测收益，文档质量依赖上游对话。

- **原话**（直接引语）：Agents usually fail in one of two ways. They misread what you want, or they don't have the context to do the work right.
  - **译文**：Agent 通常有两种失败方式：误读你的意图，或缺少完成工作所需的正确上下文。
  - **来源**：[pstack](https://github.com/cursor/plugins/tree/main/pstack)
  - **定位**：docs/guide/03-understand.md, opening paragraph
  - **证据分级**：`first-party`
  - **含义**：把“给够项目上下文”当成与“说清意图”并列的独立问题，用 /how、/why、/teach、/recall 等入口先理解代码与历史。
  - **适用条件**：agent 要修改不熟悉的子系统或接手前人的工作时。
  - **代价**：上下文要靠工具和只读调查主动提供，不能假定 agent 自己会读代码；指南也提醒 /how 仍是 agent 解释，需人核对证据。

- **原话**（直接引语）：The crucial thing though is to say in all interactions and commit messages, be extremely concise and sacrifice grammar for the sake of concision.
  - **译文**：关键的一条是要求它在所有交互和提交信息里极度简洁，为了简洁可以牺牲语法。
  - **来源**：[How I use Claude Code for real engineering](https://www.youtube.com/watch?v=kZ-zzHVUrO4)
  - **定位**：02:52–02:58
  - **证据分级**：`first-party`
  - **含义**：用短小的用户/项目记忆规则改变 agent 的计划与输出风格，让计划更易扫读。
  - **适用条件**：需要控制 agent 输出长度、格式和计划可读性时。
  - **代价**：他的用户记忆只有约 43 行，是轻量风格提示而非完整项目文档，不能替代代码探索；规则过强也可能牺牲表达清晰度。

- **原话**（直接引语）：that's a cursor it has the context of your apps
  - **译文**：这就是 Cursor，它拥有你应用的上下文。
  - **来源**：[How I use LLMs](https://www.youtube.com/watch?v=EWvNQjAaOHw)
  - **定位**：76:55–76:57
  - **证据分级**：`first-party`
  - **含义**：专业编码要用能读取仓库文件的编辑器代理，因为它自带跨文件项目上下文；聊天窗口没有这种上下文。
  - **适用条件**：需要跨文件修改的真实代码库工作。
  - **代价**：这是个人日常使用分享；同段他说聊天版太慢且缺少专业编码所需上下文，但他仍要运行应用并亲自检查代码，且展示的多为小型原型。

- **原话**（直接引语）：Most of the craft of getting good results out of an LLM comes down to managing its context—the text that is part of your current conversation.
  - **译文**：从 LLM 得到好结果的大部分手艺，归结为管理它的上下文，也就是当前对话里的全部文本。
  - **来源**：[Here’s how I use LLMs to help me write code](https://simonwillison.net/2025/Mar/11/using-llms-for-code/)
  - **定位**：Context is king
  - **证据分级**：`first-party`
  - **含义**：上下文管理是核心手艺；对话里所有消息都是上下文，可预填代码示例，也可在失效时清空重开。
  - **适用条件**：每次设置 LLM 或 agent 会话时。
  - **代价**：文章写于 2025 年 3 月，早于重度 agent 循环；他偏好能看清上下文的界面，且工具选择（ChatGPT、Claude 沙盒）影响了他的建议。

- **原话**（直接引语）：The principle is: don’t make the AI operate on partial information. If a bug fix requires understanding four different modules, show it those four modules.
  - **译文**：原则是：不要让 AI 基于不完整的信息工作。如果一个 bug 修复需要理解四个不同模块，就把这四个模块都给它看。
  - **来源**：[My LLM coding workflow going into 2026](https://addyosmani.com/blog/ai-coding-workflow/)
  - **定位**：Provide extensive context and guidance
  - **证据分级**：`first-party`
  - **含义**：提供任务涉及的全部模块、约束与陷阱，避免模型基于残缺信息猜测。
  - **适用条件**：修复跨模块 bug 或修改复杂代码时。
  - **代价**：上下文要筛选而非倾倒；同段他说要选择性纳入相关代码，并明确告诉 AI 哪些不在范围以节省 token，还要考虑上下文上限。

- **原话**（直接引语）：Generating code is now cheap, and the code that Ralph generates is within your complete control through your technical standard library and your specifications.
  - **译文**：现在生成代码很便宜，而 Ralph 生成的代码完全受你的技术标准库和规格说明控制。
  - **来源**：[Ralph](https://ghuntley.com/ralph)
  - **定位**：phase one: generate
  - **证据分级**：`first-party`
  - **含义**：用仓库里的标准库示例与规格文件约束 agent 的技术模式，而不是靠对话反复纠正。
  - **适用条件**：agent 反复使用错误模式或项目约定时。
  - **代价**：这是持续调参循环：后文说如果生成错代码或模式，就要更新标准库来引导它；规格每轮仍消耗上下文。

- **原话**（直接引语）：anytime you find an agent makes a mistake, you take the time to engineer a solution such that the agent never makes that mistake again.
  - **译文**：每当你发现 agent 犯了一个错误，就花时间设计一个解决方案，让它再也不会犯这个错误。
  - **来源**：[My AI Adoption Journey](https://mitchellh.com/writing/my-ai-adoption-journey)
  - **定位**：Step 5: Engineer the Harness
  - **证据分级**：`first-party`
  - **含义**：把观察到的 agent 错误固化为 AGENTS.md 规则或可编程工具，持续补充项目上下文与能力。
  - **适用条件**：agent 重复犯同类错误，或错误很可能再次出现时。
  - **代价**：分两种形式：AGENTS.md 提示与真实脚本工具；他用 Ghostty 的 AGENTS.md 每行对应一次真实错误行为；这是持续努力，不是一次性配置。

### global-company

- **原话**（直接引语）：This is about encoding your personal and team-specific knowledge into the tool itself.
  - **译文**：这是把你的个人知识和团队专属知识编码进工具本身。
  - **来源**：[Unleash Your Development Superpowers: Refining the Core Coding Experience](https://developers.googleblog.com/unleash-your-development-superpowers-refining-the-core-coding-experience/)
  - **定位**：正文功能列表 / Create Custom Commands 条目
  - **证据分级**：`product`
  - **含义**：把团队约定和常用做法写成可复用命令或提示，让工具按项目规范工作。
  - **适用条件**：团队有稳定的代码风格、模板或重复任务，需要 AI 保持一致输出时。
  - **代价**：产品功能说明，效果取决于团队是否维护这些命令；规范变化后命令也会过期。

- **原话**（直接引语）：For example, if you're working on a bug that only involves three files in a massive project, you can limit the context to just those files.
  - **译文**：例如，如果你要修的 bug 只涉及一个大型项目中的三个文件，你可以把上下文限制在这几个文件。
  - **来源**：[Unleash Your Development Superpowers: Refining the Core Coding Experience](https://developers.googleblog.com/unleash-your-development-superpowers-refining-the-core-coding-experience/)
  - **定位**：正文功能列表 / Manage Files and Folders in the Context Drawer 条目
  - **证据分级**：`product`
  - **含义**：按当前任务临时挑选相关文件，给代理够用而不臃肿的上下文。
  - **适用条件**：大型代码库中只处理局部问题、上下文容易被无关文件淹没时。
  - **代价**：产品功能说明；需要人判断哪些文件相关，漏掉依赖文件会让回答不完整。

- **原话**（直接引语）：We fixed this by building a pre-compute engine: a swarm of 50+ specialized AI agents that systematically read every file and produced 59 concise context files encoding tribal knowledge that previously lived only in engineers’ heads.
  - **译文**：我们通过构建一个预计算引擎解决了问题：50 多个专门的 AI 代理系统性地读取每个文件，生成 59 份简洁的上下文文件，把过去只存在于工程师脑中的隐性知识写下来。
  - **来源**：[How Meta Used AI to Map Tribal Knowledge in Large-Scale Data Pipelines](https://engineering.fb.com/2026/04/06/developer-tools/how-meta-used-ai-to-map-tribal-knowledge-in-large-scale-data-pipelines/)
  - **定位**：引言 / "We fixed this by building a pre-compute engine" 段
  - **证据分级**：`first-party`
  - **含义**：把口口相传的项目约定和依赖预先整理成上下文文件，供后续代理直接使用。
  - **适用条件**：代码库庞大、专有约定多，模型仅靠训练知识无法理解时。
  - **代价**：团队自报初步测试中每任务工具调用减少约 40%，未独立验证；用 50 多个代理建库本身有成本，且面向专有代码库。

- **原话**（直接引语）：Three design decisions help us avoid the pitfalls the research identified: files are concise (~1,000 tokens, not encyclopedic summaries), opt-in (loaded only when relevant, not always-on), and quality-gated (multi-round critic review plus automated self-upgrade).
  - **译文**：三项设计决定帮助我们避开研究指出的陷阱：文件简洁（约 1,000 token，不是百科全书式摘要）、按需加载（只在相关时载入，并非常驻）、质量把关（多轮评审代理审查加自动升级）。
  - **来源**：[How Meta Used AI to Map Tribal Knowledge in Large-Scale Data Pipelines](https://engineering.fb.com/2026/04/06/developer-tools/how-meta-used-ai-to-map-tribal-knowledge-in-large-scale-data-pipelines/)
  - **定位**：Challenging the Conventional Wisdom on AI Context Files / "Our codebase is the opposite" 段
  - **证据分级**：`first-party`
  - **含义**：上下文文件要短、按需提供并经审查，避免把过期或无关信息塞给模型。
  - **适用条件**：为代码库生成或维护 AI 上下文文件时。
  - **代价**：作者引用学术研究称 AI 生成上下文文件在模型熟悉的开源仓库反而降低成功率；该做法对专有代码库更适用，且需要持续刷新。

- **原话**（直接引语）：Context that decays is worse than no context at all.
  - **译文**：会过期的上下文比没有上下文更糟。
  - **来源**：[How Meta Used AI to Map Tribal Knowledge in Large-Scale Data Pipelines](https://engineering.fb.com/2026/04/06/developer-tools/how-meta-used-ai-to-map-tribal-knowledge-in-large-scale-data-pipelines/)
  - **定位**：What We Built: A Compass, Not An Encyclopedia / "The system self-refreshes" 段
  - **证据分级**：`first-party`
  - **含义**：上下文必须定期校验和更新，否则过期信息会误导代理。
  - **适用条件**：长期维护项目上下文文件或文档时。
  - **代价**：作者的系统每几周自动刷新一次；文章没有给出刷新成本或失效判定标准。

- **原话**（直接引语）：What improved quality wasn’t better prompting. It was context. One recurring category of investigation came back weak until we gave the agent the same pointers to the relevant code, example queries, and design docs that we’d give any new engineer on day one. The quality of that category jumped. The difference from human onboarding is that you train once, and every future session starts from it.
  - **译文**：提升质量的不是更好的提示，而是上下文。有一类反复出现的调查结果一直很差，直到我们把会交给新工程师的代码入口、示例查询和设计文档也交给代理，该类别质量才明显提升。与带新人不同的是，你只需教一次，之后每次会话都从同一基础开始。
  - **来源**：[How Meta Built Forum With AI-Native Engineering](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/)
  - **定位**：Applying the Same Discipline to Forum’s Feed / 最后一段
  - **证据分级**：`first-party`
  - **含义**：把新人入职会拿到的代码位置、示例和设计文档固化成可复用上下文。
  - **适用条件**：代理反复在同类任务上给出弱结果，需要补充领域知识和导航信息时。
  - **代价**：团队自述来自内部观察，没有量化“质量跃升”的幅度；上下文需要持续维护。

- **原话**（直接引语）：In 2024, to solve this problem for Amazon developers, we ingested our internal Amazon knowledge repository consisting of millions of documents into Amazon Q Business so our developers could get answers based on information spread across those repositories.
  - **译文**：2024 年，为解决 Amazon 开发者的这个问题，我们把包含数百万份文档的内部 Amazon 知识仓库导入 Amazon Q Business，让开发者能基于分散在各仓库中的信息获得答案。
  - **来源**：[How generative AI is transforming developer workflows at Amazon](https://aws.amazon.com/blogs/devops/how-generative-ai-is-transforming-developer-workflows-at-amazon/)
  - **定位**：Rethinking our mental models: The Productivity Paradox / 第 3 段
  - **证据分级**：`first-party`
  - **含义**：把组织内部分散的文档和知识接入工具，让开发者按需获取上下文。
  - **适用条件**：团队知识分散在大量内部文档中，查找和等待答案耗时明显时。
  - **代价**：作者称由此减少开发者等待技术答案超过 450k 小时，为公司自报；该做法是知识检索，不是代码库内约定。

### china-company

- **原话**（直接引语）：采用了阿里云首创的代码仓库知识图结构，支持 64K 上下文，具备跨文件感知、检索增强式生成（RAG）和自适应生成能力
  - **来源**：[通义灵码 AI 程序员正式上线！](https://developer.aliyun.com/article/1610941)
  - **定位**：正文「背靠通义大模型，能力全面升级」一节，具体能力段
  - **证据分级**：`product`
  - **含义**：用代码仓库知识图、跨文件感知和检索增强把项目结构与代码上下文提供给编码助手。
  - **适用条件**：代码分布在多个文件、Agent 需要理解仓库结构和既有约定的项目。
  - **代价**：属于产品能力描述（64K 上下文、知识图结构），不是团队实践证据；知识图的构建和维护成本、上下文仍不足时的表现未说明。

- **原话**（直接引语）：Orchestratable agent workflows: Integrate your organization's internal capabilities into the agent by using PATs, Skills, and file resources.
  - **译文**：可编排的 Agent 工作流：通过 PAT、Skills 和文件资源，把组织内部能力集成进 Agent。
  - **来源**：[Qoder CN suite](https://www.alibabacloud.com/help/en/lingma/introduction-of-lingma)
  - **定位**：Qoder CN suite features > Cloud-hosted execution > Cloud Agents CN > Orchestratable agent workflows
  - **证据分级**：`product`
  - **含义**：把组织内部能力、技能和文件资源接给 Agent，让 Agent 使用团队已有的上下文与工具。
  - **适用条件**：Agent 需要调用企业内部系统、复用团队技能或读取内部资料时。
  - **代价**：产品文档描述的是集成机制，未说明内部能力如何整理、权限如何控制，也不证明团队日常如何维护上下文。

- **原话**（直接引语）：Tencent Meeting also uses AI to capture and structure meeting context, enabling different AI agents to understand and retrieve meeting content through interfaces such as Model Context Protocol (MCP), Skills and Command-Line Interface (CLI).
  - **译文**：腾讯会议还用 AI 捕获并结构化会议上下文，让不同 AI Agent 能通过 MCP、Skills 和 CLI 等接口理解并检索会议内容。
  - **来源**：[Tencent Cloud Debuts Productivity Agent Suite, Creating a New Gateway to AI for Users and Enterprises](https://www.tencent.com/en-us/articles/2202350.html)
  - **定位**：Setting a New Standard for AI-Powered Efficiency > paragraph 5
  - **证据分级**：`company-official`
  - **含义**：把会议等团队过程中的信息整理成 Agent 可读取的上下文，并通过标准接口提供给不同 Agent。
  - **适用条件**：需求、决策或讨论分散在会议和文档中，需要让 Agent 接手后续工作时。
  - **代价**：腾讯官网对产品能力的说明，不是内部团队实际采用方式的证据；会议内容结构化后的准确性、权限和隐私边界未说明。

- **原话**（直接引语）：开发 Agent 动手前会先用需求QA Skill检索历史需求，查清既有交互当初为何保留，同时在工程中寻找相似案例和可复用的架构、在组件库查找可复用控件，并顺着模块索引核对当前分支代码；评审 Agent 则挂载项目专属的质量检查规则。
  - **来源**：[爱奇艺以 Kiwi Dev Hub 组织 AI 编码交付的工作流、真机验收与切换盲评](https://www.shaqiu.cn/tracking/practice%3Aiqiyi%3Akiwi-dev-hub%3A20261210)
  - **定位**：03 体系化破局：构建可信研发交付平台 > 3.1 屏蔽配置门槛，拉齐交付水位
  - **证据分级**：`secondary`
  - **含义**：按 Agent 角色加载项目 Skill，让开发前先查历史需求、相似案例、组件和模块索引，评审时加载项目质量规则。
  - **适用条件**：成员对模块或项目不熟、Agent 需要先补齐项目背景和规范时。
  - **代价**：第三方转载的爱奇艺团队文章（secondary）；依赖团队持续整理和维护 Skill 与规则，原文未给出错误上下文导致误判的统计。

- **原话**（直接引语）：The foundation of BitsAI-CR is a comprehensive taxonomy of code review rules that integrates code style guides with practical review experience
  - **译文**：BitsAI-CR 的基础是一套全面的代码评审规则分类体系，它把代码风格指南与实际评审经验结合起来。
  - **来源**：[BitsAI-CR: Automated Code Review via LLM in Practice](https://arxiv.org/html/2501.15134v1)
  - **定位**：Section 3.5 Data Flywheel: Continuous Evolution > 3.5.1 Mining Review Rules integrate Code Style Guide
  - **证据分级**：`first-party`
  - **含义**：把公司的代码规范与评审经验整理成明确的规则体系，作为 Agent 做代码评审时的项目上下文。
  - **适用条件**：希望让 Agent 按团队既有规范和经验检查代码，而不是只凭通用模型知识时。
  - **代价**：论文只覆盖代码评审场景，规则需要持续维护（文中为 219 条、5 种语言）；作者也指出目前主要理解函数级上下文，跨文件评审仍是后续工作。

- **原话**（直接引语）：前馈控制由知识、规则、提示词、代码风格、质量策略和任务规范等Guides构成，在智能体执行前限定目标和行为边界
  - **来源**：[测试智能体驱动质量工程范式革新，腾讯、小红书、58同城实践案例](https://www.shaqiu.cn/article/58)
  - **定位**：案例1：腾讯测试智能体TestMate实践 > Harness Engineering 前馈控制段
  - **证据分级**：`secondary`
  - **含义**：执行前把知识、规则、风格和质量策略等作为前馈上下文交给 Agent，限定目标与行为边界。
  - **适用条件**：希望 Agent 在明确约束内执行、减少自由发挥时。
  - **代价**：沙丘智库的第三方研究总结（secondary），非腾讯官方发布；Guides 需要持续维护，具体格式和内容原文未展开。

## 5. parallelize-after-boundaries

- **共同问题**：单个 Agent 处理复杂任务慢，或越做越乱。
- **归并方法**：在任务可拆、结果可验后再并行：按角色或模块分工，用独立检查提高吞吐。
- **来源覆盖**：来源 19 · 类别 4 · 主张 23
- **证据构成**：first-party 19 · product 3 · secondary 1

### ai-vendor

- **原话**（直接引语）：The engineer splits the work into tasks that touch different files, using the plan from the plan mode play (Stage 3: Build) to see where the work is independent. Tasks that share files run in a single session, one after another.
  - **译文**：工程师借助 plan mode 环节的计划，把工作拆成触及不同文件的任务，看清哪些工作相互独立。共享文件的任务放在同一个会话里依次执行。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 3: Build — Parallel sessions and subagents — How to execute it (step 1), p. 28
  - **证据分级**：`first-party`
  - **含义**：先按文件或模块边界拆出独立任务，再让多个会话分别在独立 worktree 中并行。
  - **适用条件**：计划已把工作拆开，且并行任务不会修改同一批文件时。
  - **代价**：共享文件的任务必须串行；需要 git 仓库和合适的权限配置，否则会话会卡在审批提示。手册建议从两三个会话起步，上限取决于一个人能认真审查多少条工作流。

- **原话**（直接引语）：The feedback loop (Stage 4: Test) also helps here, because less supervision from the engineer is needed when a session can verify its own work.
  - **译文**：反馈循环（Stage 4：测试）在这里也有帮助，因为当会话能自行验证工作时，工程师需要的监督就更少。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 3: Build — Parallel sessions and subagents — Getting started (Prerequisites), p. 28
  - **证据分级**：`first-party`
  - **含义**：并行前先让每个会话能验证自己的结果，减少人对每个会话的监督需求。
  - **适用条件**：准备同时运行多个 Agent 会话，希望控制人的审查负担时。
  - **代价**：反馈循环只覆盖可自动验证的结果；手册仍要求工程师统筹并审查所有并行会话。

- **原话**（直接引语）：Cursor automatically creates and manages git worktrees for parallel agents. Each agent runs in its own worktree with isolated files and changes, so agents can edit, build, and test code without stepping on each other.
  - **译文**：Cursor 会为并行 Agent 自动创建和管理 git worktree。每个 Agent 在自己的 worktree 中运行，文件和改动相互隔离，因此可以各自编辑、构建和测试代码而不互相踩踏。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Running agents in parallel — Native worktree support
  - **证据分级**：`product`
  - **含义**：用独立 worktree 隔离并行 Agent 的文件改动，避免相互覆盖。
  - **适用条件**：多个 Agent 同时处理彼此独立的改动，或需要并行尝试方案时。
  - **代价**：隔离文件不等于隔离依赖或外部资源；改动合回主干时仍需处理冲突和审查，多 Agent 运行时需要配置通知。

- **原话**（直接引语）：Cloud agents work well for tasks you'd otherwise add to a todo list:
  - **译文**：云端 Agent 很适合你原本会写进待办清单的任务：
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Delegating to cloud agents
  - **证据分级**：`product`
  - **含义**：把与当前工作相互独立、适合排队的任务交给云端 Agent 处理。
  - **适用条件**：有可以独立处理的顺手修复、近期重构、补测试或改文档等任务时。
  - **代价**：文章给出的例子都是边界清楚的小任务；云端 Agent 完成后仍由人审查改动并决定合并。

- **原话**（直接引语）：Verification loops are the building block that lets you delegate more work to Claude. Without them, you can really only run one or two Claudes at a time, because you have to check everything yourself. With them, you can run dozens or hundreds in parallel.
  - **译文**：验证闭环是让你能委派更多工作的基础。没有它，你只能同时跑一两个 Claude，因为所有东西都得自己检查；有了它，你可以并行运行几十甚至上百个。
  - **来源**：[How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)
  - **定位**：Introduction / paragraph 2
  - **证据分级**：`first-party`
  - **含义**：先建立可自动验证的闭环，才能把工作委派给多个 Agent 并行；否则人必须亲自检查一切，只能串行盯一两个。
  - **适用条件**：准备同时运行多个 Agent 并行处理任务时。
  - **代价**：文章谈的是 Claude Code 团队的做法，并行规模依赖验证层可靠；验证本身出错会放大错误。

- **原话**（直接引语）：Instead you have one main session that's really just an orchestrator. You tell it what needs to be done, it splits that up, starts another session for each task, and keeps track of what comes back.
  - **译文**：取而代之的是，你有一个主会话，它其实只是个编排者。你告诉它需要做什么，它把工作拆开，为每个任务启动另一个会话，并跟踪返回的结果。
  - **来源**：[Rethinking Claude Code best practices](https://claude.dev/blog/rethinking-claude-code-best-practices/)
  - **定位**：LET ONE SESSION START THE OTHERS
  - **证据分级**：`first-party`
  - **含义**：用一个主会话做编排者，把任务拆开、为每项启动独立会话并跟踪回报。
  - **适用条件**：有多个可并行任务、希望减少人工逐个开会话时。
  - **代价**：原文示例要求最多同时跑三个且不同时碰同一批文件；Projects 仍是 beta，且没有硬性的线程数量限制。

- **原话**（直接引语）：Tell Claude when sub-agent delegation is worthwhile. Avoid mandatory delegation. Let Claude divide work by the context each part needs. Avoid fixed sub-agent roles (e.g., roles that mirror your org chart).
  - **译文**：告诉 Claude 什么时候值得委派给子代理。避免强制委派。让 Claude 按各部分所需的上下文来划分工作。避免固定的子代理角色（例如照搬组织架构图的角色）。
  - **来源**：[Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)
  - **定位**：Overall guidance — Multi-agent
  - **证据分级**：`first-party`
  - **含义**：告诉 Agent 何时值得委派子代理，但不要强制委派或按组织架构固化角色，让它按各部分所需上下文分工。
  - **适用条件**：设计多 Agent 协作或子代理分工时。
  - **代价**：原文基于新模型能力；仍需要显式的多 Agent 边界和安全控制，小团队未必需要复杂编排。

- **原话**（直接引语）：Ensure that the watch has its own checkout. You need to leave the branch checked out. If you're just going to jump straight into your next task, then make sure to use a separate worktree for one of them.
  - **译文**：确保 watch 有自己独立的检出。你需要让那个分支保持检出状态。如果你打算直接进入下一个任务，就要给其中一个用单独的 worktree。
  - **来源**：[A practical guide to shipping with Claude Code](https://claude.dev/blog/the-work-after-you-open-a-pr/)
  - **定位**：Letting Claude watch the PR
  - **证据分级**：`first-party`
  - **含义**：让 Agent 盯 PR 时给它独立检出/分支，自己继续下一任务时用单独 worktree，避免共享工作区冲突。
  - **适用条件**：同时推进多个分支或让 Agent 在后台跟进 PR 时。
  - **代价**：原文仍要求人在场保持会话开启（本机 watch 依赖机器不休眠），且 watch 只在受信仓库运行。

- **原话**（直接引语）：Each statement and its proof were kept in a separate file that compiled independently, so many agents could work in parallel without editing the same files.
  - **译文**：每个命题及其证明都放在独立编译的单独文件里，因此许多 Agent 可以并行工作而不修改同一批文件。
  - **来源**：[Safely scaling multi-agent teams with Claude Fable 5.2](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/)
  - **定位**：PROBLEM
  - **证据分级**：`first-party`
  - **含义**：把工作拆到独立编译/运行的文件，多个 Agent 才能并行而不互相改同一批文件。
  - **适用条件**：多个 Agent 并行处理可拆分的工作单元时。
  - **代价**：这是 Prove2Me 平台的设计；后文实验用通用工具时仍需数据库与 Git 协调，文件隔离不等于依赖隔离。

- **原话**（直接引语）：We chose SQL because it offers general primitives for organizing information, its transactions handle concurrent writes from 1,000 agents, and Claude is already familiar with it.
  - **译文**：我们选择 SQL，因为它提供组织信息的通用原语，其事务能处理来自 1,000 个 Agent 的并发写入，而且 Claude 已经熟悉它。
  - **来源**：[Safely scaling multi-agent teams with Claude Fable 5.2](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/)
  - **定位**：Collaboration
  - **证据分级**：`first-party`
  - **含义**：用带事务的共享数据库让大量 Agent 安全地声明任务、共享笔记和记录完成。
  - **适用条件**：多个 Agent 并行推进、需要共享任务状态与协调写入时。
  - **代价**：需要为并发写入设计表和权限；原文是 1,000 个沙箱的特定实验，规模与成本不一定适用普通团队。

### kol

- **原话**（直接引语）：directs parallel crews of agent threads and lands verified PRs in batched releases
  - **译文**：指挥并行的 agent 线程小队，并把已验证的 PR 分批合入发布。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'Running parallel crews'
  - **证据分级**：`first-party`
  - **含义**：由协调线程（/captain）指挥多组并行 agent 线程，但以 PR 通过验证后分批落地作为边界。
  - **适用条件**：多个独立任务或 PR 可以并行推进，并有协调者统一验证和落地时。
  - **代价**：这是 Capy 中的 /captain 设置；README 的十月测量（197 对 65 个 PR）自报是工作流变化而非 agent 对比无 agent（两段都有 agent 写 PR），且中位 PR 从 1,292 行降到 422 行，3x the PRs, not 3x the code；此外 /review --army 多 agent 专家模式已移除，standalone /review 改为 lean single-pass inline default（0 默认子代理），说明并行与多角色并非总是划算。

- **原话**（直接引语）：when you can go deep on one agent and trust it to write good, verifiable code, you can truly parallelize with confidence.
  - **译文**：当你把一个问题做深，并相信一个 agent 能写出好的、可验证的代码时，你才能真正放心地并行。
  - **来源**：[pstack](https://github.com/cursor/plugins/tree/main/pstack)
  - **定位**：README.md, intro paragraph on fearless parallelism
  - **证据分级**：`first-party`
  - **含义**：并行以单个 agent 的深度与可验证产出为前提；先建立可信任的验证与工程规范，再开多个 agent。
  - **适用条件**：准备把同一类任务分给多个 agent 并行时。
  - **代价**：作者没有给出并行数量公式；他强调没有质量的吞吐不是目标，验证能力不足时并行只会增加待检查的代码。

- **原话**（转述）：The vision agent is built with two agents: a code agent and also a tester agent.
  - **译文**：这个视觉 agent 由两个 agent 组成：一个编码 agent，以及一个测试 agent。
  - **来源**：[Andrew Ng On AI Agentic Workflows And Their Potential For Driving AI Progress](https://www.youtube.com/watch?v=q1XFm21I-VQ)
  - **定位**：20:13–20:15
  - **证据分级**：`first-party`
  - **含义**：按角色拆分编码与测试 agent，用独立测试角色检查实现结果。
  - **适用条件**：任务可以分出实现与验证两种角色时。
  - **代价**：转述自自动字幕（字幕识别角色名有误）；两个 agent 是顺序协作而非并行 fan-out，不能当作并行提速的证据。

- **原话**（直接引语）：There’s also this misconception that if you have a problem, you should just throw more agents at it- … and it’ll get better somehow. That’s actually not true for probably most problems. ‘Cause unless a problem is hard enough, it just needs, like, one agent. It doesn’t need 10 agents.
  - **译文**：还有一个误解是，遇到问题就往上堆更多 agent，然后它就会自己变好。对多数问题这其实不成立。除非问题足够难，否则它只需要一个 agent，不需要 10 个。
  - **来源**：[Anthropic, Claude, Claude Code, AI Agents & the Future of Programming \| Lex Fridman Podcast #507](https://lexfridman.com/boris-cherny-katelyn-lesse-transcript/)
  - **定位**：(00:58:47)
  - **证据分级**：`first-party`
  - **含义**：是否并行由问题的可分解性决定，不是 agent 越多越好；多数问题一个 agent 就够。
  - **适用条件**：决定是否把任务 fan-out 给多个 agent 前。
  - **代价**：他随后说多 agent 的主要收益常是延迟而非智力（01:01:33）；智力提升多来自投入更多 token，需要设计 agent topologies（01:00:18）。

- **原话**（直接引语）：It’s really good because it’s Claude that fans out work to other Claudes, so I don’t have to manage my parallel sessions. And it’s quite good at it.
  - **译文**：它很好用，因为是由 Claude 把工作分派给其他 Claude，所以我不必亲手管理并行会话。而且它做得相当好。
  - **来源**：[Anthropic, Claude, Claude Code, AI Agents & the Future of Programming \| Lex Fridman Podcast #507](https://lexfridman.com/boris-cherny-katelyn-lesse-transcript/)
  - **定位**：(00:18:47)
  - **证据分级**：`first-party`
  - **含义**：把 fan-out 交给工具/harness 管理，人只给目标；避免手工并行会话分散注意力。
  - **适用条件**：在多任务 agent 平台中，工具支持自动分派子任务时。
  - **代价**：他说旧的手工并行到第六个会话时，第一个又需要注意力（00:37:19）；Projects 替代的是人的注意力负担，不取消验证责任。

- **原话**（直接引语）：I’ve dabbled in this “massively parallel” approach; it’s surprisingly effective at getting a lot done quickly, but it’s also mentally taxing to monitor multiple AI threads! For most cases, I stick to one main agent at a time and maybe a secondary one for reviews (discussed below).
  - **译文**：我试过这种“大规模并行”的做法；它出活快得出奇，但盯多条 AI 线程非常耗神！多数情况下我只用一个主 agent，最多加一个做评审。
  - **来源**：[My LLM coding workflow going into 2026](https://addyosmani.com/blog/ai-coding-workflow/)
  - **定位**：Leverage AI coding across the lifecycle
  - **证据分级**：`first-party`
  - **含义**：并行受人的监控和认知带宽约束；多数时候一个主 agent 加一个评审 agent 就够。
  - **适用条件**：决定同时运行多少个 agent 时。
  - **代价**：他没有否定并行，承认可分离任务并行有效；代价是监控线程的认知负担，且评审本身也需要额外注意力。

- **原话**（直接引语）：And then there’s the orchestration tax ~ its easy to spin up lots of agents now, but your cognitive bandwidth doesn’t parallelize in the same way.
  - **译文**：还有编排税：现在启动很多 agent 很容易，但你的认知带宽不会以同样方式并行扩展。
  - **来源**：[Own the Outer Loop](https://addyosmani.com/blog/own-the-outer-loop/)
  - **定位**：Three hidden costs
  - **证据分级**：`first-party`
  - **含义**：并行 agent 的隐性成本是人的认知带宽无法同步扩展；fan-out 受监控与判断能力约束。
  - **适用条件**：扩大并行 agent 数量前。
  - **代价**：他没有禁止并行，而是列出三项隐藏成本（认知投降、认知债务、编排税），并说这些工作无法自动化，只能靠人的判断。

- **原话**（直接引语）：You may use up to 500 parrallel subagents for all operations but only 1 subagent for build/tests of rust.
  - **译文**：所有操作最多可以使用 500 个并行子代理，但 Rust 的构建/测试只能由 1 个子代理执行。
  - **来源**：[Ralph](https://ghuntley.com/ralph)
  - **定位**：current prompt used to build cursed (prompt text, spelling as in original)
  - **证据分级**：`first-party`
  - **含义**：按资源边界限制并行：独立操作可广泛 fan-out，共享的构建/测试目标必须串行化。
  - **适用条件**：为并行 agent 写提示与资源约束时。
  - **代价**：这是特定项目提示词的硬编码上限（500 与 1），不是通用比例；循环还要求每次只做一个 item，防止范围失控。

- **原话**（直接引语）：I would start each day by taking the results of my prior night's triage agents, filter them manually to find the issues that an agent will almost certainly solve well, and then keep them going in the background (one at a time, not in parallel).
  - **译文**：我每天开始时会看前一夜 triage agent 的结果，手工筛选出 agent 几乎肯定能解决好的问题，再让它在后台运行，一次一个，不并行。
  - **来源**：[My AI Adoption Journey](https://mitchellh.com/writing/my-ai-adoption-journey)
  - **定位**：Step 4: Outsource the Slam Dunks
  - **证据分级**：`first-party`
  - **含义**：人先筛出高置信、边界清晰的任务，再串行后台执行；并行与否取决于任务可解性。
  - **适用条件**：使用后台 agent 分派明确任务时。
  - **代价**：他在 Step 6 明确说目前不想并行跑多个 agent，这是当前平衡而非上限；也强调不要为了跑 agent 而跑 agent。

### global-company

- **原话**（直接引语）：We used a large-context-window model and task orchestration to structure the work in phases: Two explorer agents mapped the codebase, 11 module analysts read every file and answered five key questions, Two writers generated context files, and 10+ critic passes ran three rounds of independent quality review, Four fixers applied corrections, Eight upgraders refined the routing layer, Three prompt testers validated 55+ queries across five personas, Four gap-fillers covered remaining directories, and Three final critics ran integration tests – 50+ specialized tasks orchestrated in a single session.
  - **译文**：我们使用大上下文窗口模型和任务编排，把工作按阶段组织起来：两个探索代理绘制代码库地图，11 个模块分析师读取每个文件并回答五个关键问题，两个写作者生成上下文文件，10 多个评审代理完成三轮独立质量审查，四名修复者应用修正，八名升级者改进路由层，三名提示测试者验证跨五类角色的 55 个以上查询，四名补缺者覆盖剩余目录，三名最终评审者运行集成测试——50 多个专门任务在一个会话中编排完成。
  - **来源**：[How Meta Used AI to Map Tribal Knowledge in Large-Scale Data Pipelines](https://engineering.fb.com/2026/04/06/developer-tools/how-meta-used-ai-to-map-tribal-knowledge-in-large-scale-data-pipelines/)
  - **定位**：The Approach: Teach the Agents Before They Explore / 第 1 段及阶段列表
  - **证据分级**：`first-party`
  - **含义**：把大任务按角色拆给多个专门代理，并用独立评审轮次检查结果。
  - **适用条件**：需要批量梳理大量模块或文档，任务可拆成角色且结果可检查时。
  - **代价**：团队描述的是单会话批量建库的任务编排，没有证明并发带来的吞吐提升；文中报告的是工具调用减少与评审分数提高（团队自报），不是并行加速数据。

- **原话**（直接引语）：When the engineer supervises, work stops being strictly sequential. Cycles that used to run one at a time can overlap, and an engineer’s time goes to direction and judgment rather than to sitting through the loop.
  - **译文**：当工程师只做监督时，工作不再严格串行。过去一次只跑一轮的循环可以重叠，工程师的时间用于把握方向和判断，而不是坐在循环里等待。
  - **来源**：[How Meta Built Forum With AI-Native Engineering](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/)
  - **定位**：From Human-In-The-Loop to Human-On-The-Loop / When the engineer supervises 段
  - **证据分级**：`first-party`
  - **含义**：人转为监督后，可验证的迭代循环可以重叠并行，提高吞吐。
  - **适用条件**：任务能拆成独立循环、且每个循环结果可被验证时。
  - **代价**：同段紧接警告：只有结果可信时并行才成立；缺少验证时，未确认可用的代码会把负担转移到评审。

### china-company

- **原话**（直接引语）：Batch parallel execution: Submit a task once and run it across multiple instances in parallel.
  - **译文**：批量并行执行：提交一次任务，在多个实例中并行运行。
  - **来源**：[Qoder CN suite](https://www.alibabacloud.com/help/en/lingma/introduction-of-lingma)
  - **定位**：Qoder CN suite features > Cloud-hosted execution > Cloud Agents CN > Batch parallel execution
  - **证据分级**：`product`
  - **含义**：把同一类任务复制到多个独立实例并行执行，适合原本就能拆开、可独立处理的批量任务。
  - **适用条件**：批量代码评审、批量文档生成、合规扫描等各实例互不依赖的任务。
  - **代价**：产品能力说明，不是团队实践；并行实例之间是否隔离、结果如何汇总与复核未说明，任务有共享状态时并不适用。

- **原话**（直接引语）：围绕同一条需求拆分子任务，交给多个 Agent 并行推进开发。
  - **来源**：[爱奇艺以 Kiwi Dev Hub 组织 AI 编码交付的工作流、真机验收与切换盲评](https://www.shaqiu.cn/tracking/practice%3Aiqiyi%3Akiwi-dev-hub%3A20261210)
  - **定位**：05 演进规划 > 5.1 跨端需求的动态规划与多 Agent 并行开发
  - **证据分级**：`secondary`
  - **含义**：把跨端需求拆成子任务，交给多个 Agent 并行开发；这是正在验证的方向，不是已上线实践。
  - **适用条件**：同一条需求横跨多个端或仓库、子任务之间可以拆分时。
  - **代价**：原文明确处于验证阶段，现有需求大多在单一代码仓库或单端流转；原文还提醒“单纯地实现多 Agent 协同并不是解决问题的万能钥匙”。

## 6. measure-outcomes-not-usage

- **共同问题**：团队把使用量误当成实际收益。
- **归并方法**：看交付结果，不追使用量本身：结合质量、交付和业务影响判断是否有效。
- **来源覆盖**：来源 18 · 类别 4 · 主张 24
- **证据构成**：first-party 19 · company-official 3 · secondary 2

### ai-vendor

- **原话**（直接引语）：Defects and vulnerabilities caught before merge set against those escaping to production, from the PR history and the incident tracker.
  - **译文**：滞后指标：合并前发现并修复的缺陷与漏洞数量，对照逃逸到生产环境的缺陷与漏洞数量，数据来自 PR 历史和事故跟踪系统。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 5: Deploy — AI in the PR review loop — How to measure it, p. 39
  - **证据分级**：`first-party`
  - **含义**：用合并前拦截与逃逸到生产的缺陷、漏洞等质量结果判断 AI 审查是否有效。
  - **适用条件**：评估某个 AI 编码或审查环节是否真正改善交付质量时。
  - **代价**：依赖 PR 历史和事故跟踪数据；手册没有直接说不要统计 token 或调用次数等使用量，只是把衡量落在交付结果上。

- **原话**（直接引语）：DevOps Research and Assessment (DORA) measures, which the CI system and deployment tooling already emit.
  - **译文**：滞后指标：DevOps 研究与评估（DORA）指标，CI 系统和部署工具本来就会产出这些数据。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 5: Deploy — CI/CD integration and deployment — How to measure it, p. 46
  - **证据分级**：`first-party`
  - **含义**：用已有的 DORA 交付指标衡量 AI 进入 CI/CD 后的效果，而不是另造使用量指标。
  - **适用条件**：团队已有 CI 和部署工具，想评估端到端交付变化时。
  - **代价**：DORA 指标偏宏观，局部改进可能被其他因素掩盖；仍需要配合质量指标一起看。

- **原话**（直接引语）：The Claude Code team also regularly reviews the reviewers. We track how many merged changes were reverted, how many changes a maintainer rejected before merging, and a size-matched subset of changes that have stayed clean.
  - **译文**：Claude Code 团队也定期审查审查者。我们追踪有多少已合并改动被回滚、有多少改动在合并前被维护者拒绝，以及一个规模匹配、保持干净的改动手集。
  - **来源**：[How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)
  - **定位**：Test your checks on what actually matters
  - **证据分级**：`first-party`
  - **含义**：用合并后被回滚数、合并前被维护者拒绝数和保持干净的对照子集衡量检查是否真的有效。
  - **适用条件**：评估自动审查、验证门禁或测试套件是否值得投入时。
  - **代价**：指标需要长期追踪历史记录与对照样本；原文也提醒要分阶段看召回率，避免单一总分掩盖问题。

- **原话**（直接引语）：What we did instead is look at outcomes: issues that had user impact. The nice quality of these is that they usually have a single source of truth. We can tell whether a change was safe or not.
  - **译文**：我们改为看结果：对用户产生影响的问题。它们的好处在于通常有单一事实来源，我们能判断一项改动是否安全。
  - **来源**：[Our PRs doubled every 45 days. Here's how code review kept up.](https://claude.dev/blog/our-prs-doubled-every-45-days/)
  - **定位**：IDENTIFYING SAFE CHANGES BY LOOKING AT OUTCOMES
  - **证据分级**：`first-party`
  - **含义**：用有用户影响的结果（事故、回滚、公开问题）判断改动是否安全，而不是靠主观评审意见。
  - **适用条件**：想评估审查或门禁是否真正减少问题时。
  - **代价**：原文先说评审意见主观且不一致、难做评估；结果数据仍需要长期收集并归因到具体改动。

- **原话**（直接引语）：From June to October, the rate at which we revert changes went down by about two thirds, while we landed more than seven times as many changes.
  - **译文**：从六月到十月，我们回滚改动的比例下降了约三分之二，同时落地的改动是原来的七倍多。
  - **来源**：[Our PRs doubled every 45 days. Here's how code review kept up.](https://claude.dev/blog/our-prs-doubled-every-45-days/)
  - **定位**：THE OUTER LOOP: CHECKING THAT QUALITY HOLDS
  - **证据分级**：`first-party`
  - **含义**：以回滚率与落地改动量等结果指标衡量流程改进，而不是只看审查通过率。
  - **适用条件**：汇报或评估 AI 编码与代码审查流程的成效时。
  - **代价**：这是 Anthropic 团队自报数据，统计范围限定 Claude Code CLI 与 Claude 应用；没有给出对照组或完整口径。

- **原话**（直接引语）：By early November, 96% of our changes across our web and desktop, mobile and CLI repos went in with one human or fewer, and about a third went in with no human review at all, where policy allows.
  - **译文**：到十一月初，我们 web、桌面、移动和 CLI 仓库中 96% 的改动在只有一人或零人参与的情况下落地，约三分之一在政策允许的地方完全没有人工审查。
  - **来源**：[Our PRs doubled every 45 days. Here's how code review kept up.](https://claude.dev/blog/our-prs-doubled-every-45-days/)
  - **定位**：From one to zero
  - **证据分级**：`first-party`
  - **含义**：用人工审查投入比例衡量流程改进：绝大多数改动只需一人或无需人审，但仍受政策约束。
  - **适用条件**：评估审批自动化程度或人工审查负担时。
  - **代价**：团队自报数据；低风险路径自动化不代表敏感路径（计费、用户数据、安全、登录、凭据）也可放开。

- **原话**（直接引语）：To measure human time, we track human approvals per PR (median and 95th percentile), human comments, and how long a PR waits on a person. Revert and incident rates are the guardrail: if they rise, we haven't saved human time, we've only moved it.
  - **译文**：为了衡量人工时间，我们追踪每个 PR 的人工批准数（中位数和 95 分位）、人工评论数，以及 PR 等人等了多久。回滚率和事故率是护栏：如果它们上升，我们就没有省下人工时间，只是把时间挪到了别处。
  - **来源**：[How the Claude Code team does code review](https://claude.dev/blog/solving-code-review-at-anthropic/)
  - **定位**：THE SCARCE RESOURCE: HUMAN TIME AND ATTENTION
  - **证据分级**：`first-party`
  - **含义**：用每 PR 人工批准数、评论数、等待时长衡量节省的人工时间，并把回滚率和事故率作为护栏：升高说明时间只是转移没省下来。
  - **适用条件**：评估审批自动化或 AI 审查是否真的减少人工投入时。
  - **代价**：需要长期的可观测数据与口径；原文承认还要结合中位数与 95 分位、等待时间一起看，单一指标会被绕过。

### kol

- **原话**（直接引语）：gstack tests itself in public against the same model running without it, and deletes the skills that lose.
  - **译文**：gstack 公开地用同一模型对比有它和没有它的运行结果来测试自己，并删除失败的技能。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, opening paragraph
  - **证据分级**：`first-party`
  - **含义**：以同一模型有无工作流的对照结果判断技能价值，输掉的技能删除；指标是结果而不是使用量。
  - **适用条件**：决定保留、调整或删除 agent 技能与工作流时。
  - **代价**：评测由作者团队自办并自报，in public 指公开结果，不是独立第三方复现；README 自列多项局限（home-field bias、单仓库单模型居多、部分最新改动未在计数套件上重测、部分结果只是示意或未达统计等效）。

- **原话**（直接引语）：Audited four-week factory scorecard (Nov 7 – Dec 5, 2026): 4,552 all-org merged PRs across 10–14 active repos, 5 genuine production reverts (0.11%), 1.88h median open-to-merge.
  - **译文**：经审计的四周工厂记分卡（2026-11-07 至 2026-12-05）：10 至 14 个活跃仓库共合并 4,552 个跨组织 PR，5 次真实生产回滚（0.11%），打开到合并中位时长 1.88 小时。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'Running parallel crews', audited four-week factory scorecard
  - **证据分级**：`first-party`
  - **含义**：用合并 PR 数、真实生产回滚率、开合中位时长等交付结果衡量工作流，而不是只看调用量。
  - **适用条件**：用内部遥测评估 agent 工厂或批量工作流的效果时。
  - **代价**：README 自列：严格观察性的内部工厂遥测，没有非 gstack 对照组，不能声称因果提升；回滚只衡量被回滚的合并，不等于修复前向 bug；归因花费不含 Captain 协调线程与独立评测；4,552 为全组织 PR，与 Capy 关联 3,703 应区分。

- **原话**（直接引语）：throughput without quality is not a goal i aspire to. if you want to go fast, go deep first.
  - **译文**：没有质量的吞吐量不是我的目标。想快，先做深。
  - **来源**：[pstack](https://github.com/cursor/plugins/tree/main/pstack)
  - **定位**：README.md, intro paragraph 2
  - **证据分级**：`first-party`
  - **含义**：评价 agent 工作流看交付质量与代码价值，不看生成量或行数；pstack 甚至以写更少、更高质的代码为目标。
  - **适用条件**：评估团队或个人使用 AI 的收益时。
  - **代价**：这是价值判断而非可量化指标；质量仍要靠具体项目的测试、评审与维护成本衡量。

- **原话**（直接引语）：And honestly, the best programmers that I know, they care about the outcome. It’s never about the code. The language is a tool. The code is a tool. It’s about what is the problem that you’re solving.
  - **译文**：说实话，我认识的最好的程序员关心的是结果。从来不是代码本身。语言是工具，代码也是工具，重要的是你在解决什么问题。
  - **来源**：[Anthropic, Claude, Claude Code, AI Agents & the Future of Programming \| Lex Fridman Podcast #507](https://lexfridman.com/boris-cherny-katelyn-lesse-transcript/)
  - **定位**：(02:01:03)
  - **证据分级**：`first-party`
  - **含义**：评价工程师和工具看是否解决用户问题，代码量与生成量只是手段。
  - **适用条件**：评估个人、团队或 agent 工作流的成效时。
  - **代价**：这是价值观陈述，不是度量方案；他在 01:11:55 给出运维侧证据：代码量增长约十倍时 incidents 反而下降，但数字是他凭记忆的近似值。

- **原话**（直接引语）：Creation, in other words, is getting cheaper. Scarcer resources are review, validation, understanding, and maintenance.
  - **译文**：换句话说，创建代码正变得越来越便宜。更稀缺的资源变成了审查、验证、理解和维护。
  - **来源**：[Own the Outer Loop](https://addyosmani.com/blog/own-the-outer-loop/)
  - **定位**：Own the Outer Loop, opening section
  - **证据分级**：`first-party`
  - **含义**：生成量不再是瓶颈；衡量 AI 编程投入应看评审、验证、理解与维护这些稀缺环节的代价与效果。
  - **适用条件**：评估 AI 编程的投入产出与团队瓶颈时。
  - **代价**：这是定性判断；文中引用 Sonar 2026 报告称 42% 提交代码为 AI 生成或显著辅助，该数字来自二手引用，本仓库未独立核验。

- **原话**（直接引语）：In augmented coding you care about the code, its complexity, the tests, & their coverage. The value system in augmented coding is similar to hand coding--tidy code that works. It's just that I don't type much of that code.
  - **译文**：在增强编码里，你在意代码本身、复杂度、测试及其覆盖率。增强编码的价值观与手写代码相似：整洁且能用的代码。区别只是其中大部分代码不是我敲的。
  - **来源**：[Augmented Coding: Beyond the Vibes](https://newsletter.kentbeck.com/p/augmented-coding-beyond-the-vibes)
  - **定位**：Can you explain the distinction between "augmented coding" and "vibe coding"?
  - **证据分级**：`first-party`
  - **含义**：衡量标准与手写代码一致：整洁、复杂度、测试与覆盖率，而非生成量。
  - **适用条件**：判断 agent 项目是否达到完成标准时。
  - **代价**：他承认离目标还有距离：“I'm still working on getting the genie to care as much as I do about simplicity.”；性能结果靠与标准库实现做基准对比来验证。

- **原话**（直接引语）：here I am, programming day in day out, using AI sometimes and not at other times, using it like I use Google, StackOverflow, or any other tool, and I use it while not having a strong opinion on whether AI is Unquestionably Good or Unquestionably Bad.
  - **译文**：我每天都在编程，有时用 AI，有时不用，把它当 Google、StackOverflow 或其他工具一样使用，同时对 AI 是绝对好还是绝对坏没有强烈立场。
  - **来源**：[How I Use AI](https://registerspill.thorstenball.com/p/how-i-use-ai)
  - **定位**：opening section, paragraph 2
  - **证据分级**：`first-party`
  - **含义**：按任务判断是否使用 AI，把它当普通工具；使用量本身不是成效指标。
  - **适用条件**：个人或团队决定何时引入 AI 时。
  - **代价**：这是两天日记的小样本且写于 2024 年；同文也有错误答案耗费时间的例子（“The code has unsafe at the wrong spot”），说明要用结果判断。

### global-company

- **原话**（直接引语）：It was sometimes easy to forget the broader goal — to adopt automation, not necessarily to adopt LLMs.
  - **译文**：有时我们容易忘记更大的目标——采用自动化，而不一定是采用大模型。
  - **来源**：[7 Technical Takeaways from Using Gemini to Generate Code Samples at Scale](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale)
  - **定位**：Takeaway 2: Embrace determinism / 第 2 段
  - **证据分级**：`first-party`
  - **含义**：目标是结果和自动化，不应把是否使用模型本身当成目标。
  - **适用条件**：已有确定性工具能可靠解决问题，或团队在比较模型方案与脚本方案时。
  - **代价**：作者同时指出样例正文仍需模型生成；属于团队自述经验，没有对照数据。

- **原话**（直接引语）：That experiment needed a definition of success, and ours wasn’t code volume. We measured verified, production-ready outcomes — changes that build, pass tests, and survive review.
  - **译文**：这项实验需要定义成功，而我们的成功标准不是代码量。我们衡量的是经过验证、可上线的结果——能构建、能通过测试并通过评审的改动。
  - **来源**：[How Meta Built Forum With AI-Native Engineering](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/)
  - **定位**：引言 / "That experiment needed a definition of success" 段
  - **证据分级**：`first-party`
  - **含义**：用经过验证的可交付结果衡量成效，而不是代码生成量。
  - **适用条件**：评估 AI 辅助开发是否有效，或制定团队指标时。
  - **代价**：文章另称八周达到 Facebook Groups 核心功能对齐、内存占用约减半，均为公司自报，未独立验证。

- **原话**（直接引语）：We believe that it is best to measure, and be measured by, long-term outcomes. But these outcomes can be time delayed, difficult to measure, and hard to isolate from other trends.
  - **译文**：我们认为最好用长期结果来衡量，也以此被衡量。但这些结果可能滞后、难以衡量，也很难与其他趋势区分。
  - **来源**：[An update from Amazon engineering leadership on the role of the developer in the age of AI](https://www.aboutamazon.com/news/company-news/amazon-software-engineer-role-guideline-ai)
  - **定位**：备忘录 / 以 "This conclusion made it easier to write the role guideline" 开头的段落
  - **证据分级**：`company-official`
  - **含义**：评估 AI 使用应看长期交付结果，而不是使用量本身。
  - **适用条件**：团队制定 AI 生产力指标或考核方式时。
  - **代价**：备忘录承认长期结果滞后且难归因，并称输入指标目前与产出相关性好，可用判断力审慎参考；属公司官方立场，未附数据。

- **原话**（直接引语）：We are all aware of how deeply flawed these metrics are, primarily because they are disconnected from what matters.
  - **译文**：我们都清楚这些指标有多大的缺陷，主要是因为它们与真正重要的事脱节。
  - **来源**：[An update from Amazon engineering leadership on the role of the developer in the age of AI](https://www.aboutamazon.com/news/company-news/amazon-software-engineer-role-guideline-ai)
  - **定位**：备忘录 / 讨论 token 用量、采用率与代码量指标的段落
  - **证据分级**：`company-official`
  - **含义**：token 用量、工具采用率、代码量和评审量等使用指标不能直接代表价值。
  - **适用条件**：有人提议用 token、采用率或代码量作为 AI 成效目标时。
  - **代价**：同一段称这些输入指标与产出有相关性，可谨慎参考，但用作目标会助长 tokenmaxxing 与代码量堆砌。

- **原话**（直接引语）：This mental model has led organizations to chase simplified metrics like lines of code or story points, missing the true nature of software development as knowledge work.
  - **译文**：这种心智模型导致组织追逐代码行数或故事点这类简化指标，忽略了软件开发本质上是知识工作。
  - **来源**：[How generative AI is transforming developer workflows at Amazon](https://aws.amazon.com/blogs/devops/how-generative-ai-is-transforming-developer-workflows-at-amazon/)
  - **定位**：Rethinking our mental models: The Productivity Paradox / 第 1 段
  - **证据分级**：`first-party`
  - **含义**：不要用代码行数等表面产量指标衡量 AI 成效。
  - **适用条件**：设计 AI 生产力评估指标时。
  - **代价**：文章未给出替代指标的完整测量方案，属于经验论述。

- **原话**（直接引语）：Using AI for software transformations tied tightly into our internal development tools, we didn’t just save 4,500 developer years of effort – we unlocked new possibilities for large-scale technical modernization that previously seemed impractical.
  - **译文**：把 AI 用于软件转型并与内部开发工具紧密结合，我们不仅节省了 4,500 开发者年的工作量，还解锁了此前看似不切实际的大规模技术现代化可能。
  - **来源**：[How generative AI is transforming developer workflows at Amazon](https://aws.amazon.com/blogs/devops/how-generative-ai-is-transforming-developer-workflows-at-amazon/)
  - **定位**：Rethinking our mental models: The Productivity Paradox / 第 5 段
  - **证据分级**：`first-party`
  - **含义**：AI 的价值要看交付结果和以前做不到的改造，而不是工具使用量。
  - **适用条件**：评估大规模 AI 辅助改造项目的交付与业务影响时。
  - **代价**：4,500 开发者年为 Amazon 自报数据，未独立验证，文中未给出测算口径。

### china-company

- **原话**（直接引语）：CodeBuddy has helped reshape Tencent’s software development workflow, supporting more than 95% of Tencent engineers and reducing overall coding time by 40%.
  - **译文**：CodeBuddy 帮助重塑了腾讯的软件开发流程，支持了超过 95% 的腾讯工程师，并把整体编码时间减少了 40%。
  - **来源**：[Tencent Cloud Debuts Productivity Agent Suite, Creating a New Gateway to AI for Users and Enterprises](https://www.tencent.com/en-us/articles/2202350.html)
  - **定位**：Setting a New Standard for AI-Powered Efficiency > paragraph 9
  - **证据分级**：`company-official`
  - **含义**：腾讯用工程师覆盖率与编码时间衡量 CodeBuddy 的成效；这是采用与局部效率指标，不能单独代表端到端交付或质量结果。
  - **适用条件**：介绍或评估 AI 编码工具在组织内的采用规模与编码环节节省时。
  - **代价**：公司自报数据，未经独立验证；指标是使用覆盖率与编码时间，不是端到端交付周期、缺陷率或业务结果，不能直接当作方法有效性的证据。

- **原话**（直接引语）：平台隐去双方配置名称，由负责人按同一套验收项盲评对比，确认代码规范和边界处理没有退步，才正式切换上线。
  - **来源**：[爱奇艺以 Kiwi Dev Hub 组织 AI 编码交付的工作流、真机验收与切换盲评](https://www.shaqiu.cn/tracking/practice%3Aiqiyi%3Akiwi-dev-hub%3A20261210)
  - **定位**：03 体系化破局：构建可信研发交付平台 > 3.4 Agent 切换盲评机制
  - **证据分级**：`secondary`
  - **含义**：更换底层 Agent 或方案前，用同一套验收项做盲评，确认规范和边界处理没有退步再上线，用结果而不是模型版本判断。
  - **适用条件**：升级模型、Agent 或检查规则，担心新方案在旧场景退步时。
  - **代价**：第三方转载的爱奇艺团队文章（secondary）；盲评依赖负责人人工对比，规模和成本原文未给出；适合有固定验收项的任务。

- **原话**（直接引语）：To address these limitations, particularly the need to measure developer response to comments, we introduce the "Outdated Rate" metric, which tracks the percentage of code lines modified after being flagged by BitsAI-CR.
  - **译文**：为解决这些局限，尤其是衡量开发者对评审意见的响应，我们引入“Outdated Rate”指标，统计被 BitsAI-CR 标记后代码行被修改的比例。
  - **来源**：[BitsAI-CR: Automated Code Review via LLM in Practice](https://arxiv.org/html/2501.15134v1)
  - **定位**：Section 3.4 Evaluation Metrics > Outdated Rate for Automated Evaluation
  - **证据分级**：`first-party`
  - **含义**：除了模型精度，还要看开发者是否真的采纳并修改代码，用后续行动而不是生成量或调用量评估效果。
  - **适用条件**：评估代码评审或其他 Agent 建议的实际采纳情况，且能观察到后续改动时。
  - **代价**：论文明确说明 Outdated Rate 不能证明改动一定是直接回应 BitsAI-CR 的意见；需要一周观测窗口和线上埋点，只适用于能追踪后续修改的场景。

- **原话**（直接引语）：并通过Token消耗、单次成本、成功率和失败分布等可观测数据持续改进系统。
  - **来源**：[测试智能体驱动质量工程范式革新，腾讯、小红书、58同城实践案例](https://www.shaqiu.cn/article/58)
  - **定位**：案例1：腾讯测试智能体TestMate实践 > 可观测数据段
  - **证据分级**：`secondary`
  - **含义**：同时看 Token 消耗、单次成本、成功率和失败分布等可观测数据来改进系统，而不是只看调用量。
  - **适用条件**：运行测试智能体或其他 Agent 系统，需要持续衡量质量与成本时。
  - **代价**：沙丘智库的第三方总结（secondary）；包含成本/用量指标，也包含成功率和失败分布，但未给出跨团队的投入产出或交付结果数据。

## 7. cross-model-review

- **共同问题**：只让写代码的模型自查，容易放过自己的盲区。
- **归并方法**：让第二个独立模型或检查者审第一份产出：换模型或开新上下文做审查、批判和验证，不把作者自评当结论。
- **来源覆盖**：来源 11 · 类别 4 · 主张 14
- **证据构成**：first-party 14

### ai-vendor

- **原话**（直接引语）：We don't try to improve reviews by stacking on more reviewers. Adding a second, more expensive, reviewer on top of the primary one is often a worse approach than tuning the primary. Instead, we have a REVIEW.md that says what the reviewer should pay attention to for this code.
  - **译文**：我们不靠叠加更多审查者来改进审查。在主审查者之上再加一个更贵的审查者，往往不如把主审查者调准。作为替代，我们用 REVIEW.md 说明这个审查者在该代码库该关注什么。
  - **来源**：[How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)
  - **定位**：One reviewer, multiple rounds
  - **证据分级**：`first-party`
  - **含义**：与其叠加第二个更贵的审查者，不如把主要审查者调准，并用 REVIEW.md 告诉它该项目该关注什么。
  - **适用条件**：自动审查效果不够好、考虑增加更多审查模型或轮次时。
  - **代价**：这是 Claude Code 团队在已有基础审查与 REVIEW.md 前提下的经验；没有 REVIEW.md 或主审查者不可信时，换模型仍可能是必要的。

- **原话**（直接引语）：On our team, every PR gets reviewed by Claude first. It's a different session than the one that wrote the code, so it comes in with fresh context, and a separate group of agents double-checks every bug it finds.
  - **译文**：在我们团队，每个 PR 都会先由 Claude 审查。它是与写代码不同的会话，因此带着新鲜上下文进入，另有一组 Agent 复核它发现的每个 bug。
  - **来源**：[Rethinking Claude Code best practices](https://claude.dev/blog/rethinking-claude-code-best-practices/)
  - **定位**：LET CLAUDE REVIEW EVERY PR FIRST
  - **证据分级**：`first-party`
  - **含义**：每个 PR 先由另一个全新会话的 Claude 审查，再由另一组 Agent 复核它发现的每个 bug。
  - **适用条件**：代码由 Agent 大量产出、需要独立审查时。
  - **代价**：原文另提醒审查轮次会无限循环（有 PR 一夜超过五十轮），需要限制轮数；且仍需人保留最终责任。

- **原话**（直接引语）：On our support-desk benchmark, a reviewer that checks every tool call raised cost per ticket by ~89% and didn’t improve accuracy (Figure 3).
  - **译文**：在我们的客服基准上，一个检查每次工具调用的审查者把每张工单的成本提高了约 89%，准确性却没有改善（图 3）。
  - **来源**：[Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)
  - **定位**：Redundant review steps
  - **证据分级**：`first-party`
  - **含义**：在每一步之间插入审查者检查所有工具调用，成本大幅上升却没有提高准确率。
  - **适用条件**：考虑给 Agent 加逐步审查或中间评审环节时。
  - **代价**：同一基准与特定模型设置下的结果；最终完成检查仍然有价值，原文建议只在完成的产出上做检查。

- **原话**（直接引语）：Then a subagent reviews the diff with fresh context.
  - **译文**：然后由一个子代理带着全新上下文审查 diff。
  - **来源**：[How the Claude Code team does code review](https://claude.dev/blog/solving-code-review-at-anthropic/)
  - **定位**：1. The work is verified before anyone else looks
  - **证据分级**：`first-party`
  - **含义**：写完后由拥有全新上下文的子代理审查 diff，避免作者自评的盲区。
  - **适用条件**：Agent 完成改动、交付前需要独立检查时。
  - **代价**：子代理仍是同一模型族，可能共享盲区；原文在后续环节还叠加多 Agent 找 bug 与投票，且人工仍负最终责任。

- **原话**（直接引语）：Findings get verified by other agents before humans review them. Several agents look for bugs at the same time. Then a separate group votes on each finding, and it only gets posted if enough of them agree it's real.
  - **译文**：在人类审查之前，发现会先由其他 Agent 核实。多个 Agent 同时查找 bug，然后由另一组对每条发现投票，只有足够多 Agent 认同它是真的，才会被发布。
  - **来源**：[How the Claude Code team does code review](https://claude.dev/blog/solving-code-review-at-anthropic/)
  - **定位**：2. AI review on every pull request
  - **证据分级**：`first-party`
  - **含义**：多个 Agent 并行找 bug，再由另一组独立投票确认发现是否真实，才提交给人。
  - **适用条件**：自动审查发现多、误报或幻觉会干扰人时。
  - **代价**：投票机制需要调参与 A/B 测试；它过滤的是发现，不替代人对高风险改动的判断，也可能漏掉只有少数 Agent 发现的问题。

- **原话**（直接引语）：Review has to converge. An agent author and an agent reviewer can keep each other busy indefinitely. One CLI PR went through more than fifty rounds of review and fixes overnight before its author stopped it.
  - **译文**：审查必须收敛。Agent 作者和 Agent 审查者可以无限地互相折腾。有一个 CLI PR 一夜之间经历了五十多轮审查和修复，直到作者叫停。
  - **来源**：[How the Claude Code team does code review](https://claude.dev/blog/solving-code-review-at-anthropic/)
  - **定位**：HOW WE MAKE THE REVIEWER BETTER
  - **证据分级**：`first-party`
  - **含义**：Agent 作者与审查者会无限互刷；需要让审查收敛、限制轮数，否则一夜可跑五十多轮。
  - **适用条件**：自动审查反馈会触发 Agent 自动修复并再次审查时。
  - **代价**：原文随后给出轮数上限、只重审新 diff 等做法，但仍是团队调整中的实践；上限阈值未必通用。

- **原话**（直接引语）：The verifier subagent, on the other hand, is one way to package the final check by running a fresh context window once the session believes the work is done. This way the verdict is not colored by the assumptions that produced the code.
  - **译文**：另一方面，验证子代理是一种打包最终检查的方式：当会话认为工作已经完成时，用一个全新上下文窗口运行验证。这样结论不会被产出代码时的假设所影响。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 4: Test — Give Claude a feedback loop, p. 31
  - **证据分级**：`first-party`
  - **含义**：最终验证用独立子代理和全新上下文运行，避免被写代码时的假设带偏。
  - **适用条件**：主会话已完成实现、需要在交付前做一次独立判断时。
  - **代价**：手册把它与贯穿任务的反馈循环区分开；独立子代理仍可能漏检，原文没有给出不同模型是硬性要求。

### kol

- **原话**（直接引语）：Sometimes I’ll spawn a second AI session (or a different model) and ask it to critique or review code produced by the first. For example, I might have Claude write the code and then ask Gemini, “Can you review this function for any errors or improvements?” This can catch subtle issues.
  - **译文**：有时我会开第二个 AI 会话（或换一个不同模型），让它批评或审查第一个会话产出的代码。比如我让 Claude 写代码，再问 Gemini：“你能检查一下这个函数有没有错误或可改进之处吗？”这能抓出细微问题。
  - **来源**：[My LLM coding workflow going into 2026](https://addyosmani.com/blog/ai-coding-workflow/)
  - **定位**：Keep a human in the loop - verify, test, and review everything / 第 3 段
  - **证据分级**：`first-party`
  - **含义**：用第二个会话或另一个模型审查第一份产出，专门抓作者模型容易忽略的问题。
  - **适用条件**：代码看似合理但风险较高，或想获得不同模型的盲区检查时。
  - **代价**：作者是个人经验分享，没有量化效果；他同时强调人工逐行审查和测试，第二模型不能替代人。

- **原话**（直接引语）：Before handing back, spawn a subagent on another vendor's model than the one that did the work. Self-review is not a substitute. The subagent reads the audit trail and the run's transcript, then flags what the user should pay attention to. Not a redo of the work, a scan for what's suboptimal or risky.
  - **译文**：交回之前，启动一个与干活模型不同厂商的子代理。自我审查不能替代这一步。子代理阅读审计记录和运行记录，标出用户该注意的地方。它不是重做工作，而是扫描次优或有风险之处。
  - **来源**：[pstack](https://github.com/cursor/plugins/tree/main/pstack)
  - **定位**：skills/show-me-your-work/SKILL.md, section 'Cross-model review of the trail'
  - **证据分级**：`first-party`
  - **含义**：在交付前让另一厂商模型读审计记录和会话记录做独立扫描，而且明确不接受自审。
  - **适用条件**：长任务、无人值守运行，或需要向人提交可信任决策记录时。
  - **代价**：需要能调度另一个厂商的模型；作者把它限定为“扫描风险与次优”，不是重做实现，也可能产生误报需人判断。

- **原话**（直接引语）：you could say maybe you have an agent that’s job is to grade the work of the executor agent and tell it to iterate until it got the work done. Or maybe you have an agent that is powered by a bigger model that’s an advisor to the executor agent, and it can reach out to the advisor and get help when it needs to.
  - **译文**：你可以说，也许你有一个 Agent，它的工作是给执行 Agent 的工作打分，并告诉它持续迭代直到完成。或者你有一个由更大模型驱动的 Agent，作为执行 Agent 的顾问；执行 Agent 需要时可以找顾问求助。
  - **来源**：[Anthropic, Claude, Claude Code, AI Agents & the Future of Programming \| Lex Fridman Podcast #507](https://lexfridman.com/boris-cherny-katelyn-lesse-transcript/)
  - **定位**：(00:55:59)
  - **证据分级**：`first-party`
  - **含义**：给 Agent 分配不同“工作”：用评审/打分 Agent 监督执行 Agent，或用更强模型做顾问。
  - **适用条件**：单 Agent 执行质量不稳，需要独立评估或更强模型指导时。
  - **代价**：这是 Katelyn Lesse 在访谈中提出的思路与实验方向，不是落地指标报告；她说实验显示有收益，但未给出可核对的数据。

- **原话**（直接引语）：One top model from another family reads it once first; you can ask for more.
  - **译文**：来自另一模型家族的一个顶级模型会先读一遍；你可以要求更多审查。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'The rest of the sprint', /autoplan row
  - **证据分级**：`first-party`
  - **含义**：/autoplan 在把计划交给人批准前，先让另一模型家族的一个顶级模型读一遍，用跨家族模型做第一道独立检查。
  - **适用条件**：计划或重要产出需要独立模型检查盲区时。
  - **代价**：默认只读一次，更多审查需主动要求；README 注明规划评审尚未显示可测收益；跨家族审查依赖可用模型与配置，且仍是作者工作流自述。

- **原话**（直接引语）：Adding the second-model reviewer alone to two plain reads added +14.4 percentage points on Claude Opus 5.5 (+5.9 to +23.0) and +10.0 on GPT-6.2 Sol (+1.8 to +18.2).
  - **译文**：仅在两遍普通读取上加入第二模型审查者，就使 Claude Opus 5.5 提升 14.4 个百分点（+5.9 至 +23.0），GPT-6.2 Sol 提升 10.0 个百分点（+1.8 至 +18.2）。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'Measured', /gstack-ship review panel evaluation
  - **证据分级**：`first-party`
  - **含义**：在普通审查上叠加第二模型审查者，对植入 bug 的捕捉率有可测提升，支持独立第二模型审查。
  - **适用条件**：单模型审查可能共享盲区、值得增加独立第二模型时。
  - **代价**：作者自办评测：30 个 gstack 自家 PR、每臂 3 次、90 次/臂，确定性植入 bug 规则；Sol 的 95% 区间下界仅 +1.8；预注册主检验对比两遍 plain reads 加第二模型审查者，未达 no-worse 门槛；README 称 standalone /review 的第二模型执行在 Dec 5 用 --no-voice 跑过、尚未在新套件重测；第二模型需另一宿主 CLI 登录且会把代码发出去。

### global-company

- **原话**（直接引语）：The generator-evaluator model works well because — similar to us, humans — LLMs are generally better at evaluating content than they are at creating the content to be evaluated.
  - **译文**：生成器—评估器模式之所以有效，是因为——和我们人类类似——LLM 通常更擅长评估内容，而不是创造要被评估的内容。
  - **来源**：[7 Technical Takeaways from Using Gemini to Generate Code Samples at Scale](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale)
  - **定位**：Takeaway 4: Evaluate your evaluator / 第 2 段
  - **证据分级**：`first-party`
  - **含义**：把生成与评估拆给不同角色/模型，利用模型更擅长评价的特点提高产出质量。
  - **适用条件**：有明确评估标准、可以把生成和评审分开的流程。
  - **代价**：团队也强调必须评估评估器本身，并发现 LLM 评判存在“flaky”问题；引文未说明评估器必须是不同厂商模型。

### china-company

- **原话**（直接引语）：The ReviewFilter takes a review comment as input and outputs a binary decision (yes/no) to determine whether the comment should be retained. This component enhances pipeline precision by addressing hallucination and factual errors in the output of RuleChecker.
  - **译文**：ReviewFilter 以一条审查评论为输入，输出一个二元决定（是/否），判断这条评论是否应保留。该组件通过处理 RuleChecker 输出中的幻觉和事实错误来提高流水线精度。
  - **来源**：[BitsAI-CR: Automated Code Review via LLM in Practice](https://arxiv.org/html/2501.15134v1)
  - **定位**：Section 3.3 The Pipeline of Review Comment Generation > ReviewFilter / 第 1 段
  - **证据分级**：`first-party`
  - **含义**：在生成器之后再加一个独立模型做二次校验，专门过滤前者产生的幻觉和错误评论。
  - **适用条件**：第一模型生成候选判断，且有足够数据训练或配置第二校验模型时。
  - **代价**：论文里是 ByteDance 针对代码审查训练的专用模型，不是通用做法；第二模型本身也基于 fine-tuned LLM，原文未给出跨厂商模型的对比。

## 8. encode-lessons-in-guardrails

- **共同问题**：同一类 Agent 错误反复出现，靠口头提醒改不掉。
- **归并方法**：把错误教训固化进结构：写进 AGENTS.md、rules、lint、类型、脚本或 hook，让同类错误不再发生。
- **来源覆盖**：来源 15 · 类别 3 · 主张 19
- **证据构成**：first-party 18 · product 1

### ai-vendor

- **原话**（直接引语）：If a change can modify the check that judges it, the check is broken. Code Review reads the REVIEW.md file from the base or default branch, never from the pull request's changes.
  - **译文**：如果一项改动能修改评判它自己的检查，这个检查就是坏的。Code Review 从基线或默认分支读取 REVIEW.md，绝不从拉取请求的改动里读。
  - **来源**：[How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)
  - **定位**：Changes can't modify their own checks
  - **证据分级**：`first-party`
  - **含义**：审查规则和检查要放在改动改不到的位置（默认分支），否则被审的改动可以改掉裁判。
  - **适用条件**：用自动审查、规则文件或门禁判断 Agent 改动是否可通过时。
  - **代价**：需要分支保护与维护默认分支规则；原文另提醒批准只对某一提交有效，有新提交就要重审。

- **原话**（直接引语）：The first is extracting patterns in human code review comments and PR reverts to identify common issues. These must occur in at least two PRs and be identifiable from a diff to be considered a potential rule.
  - **译文**：第一种方法是从人工代码评审意见和 PR 回滚中提取模式，找出常见问题。它们必须至少在两个 PR 中出现，并且能从 diff 识别，才会被当作候选规则。
  - **来源**：[How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)
  - **定位**：Turn misses into rules
  - **证据分级**：`first-party`
  - **含义**：从人工评审意见和回滚中找重复出现至少两次、且能从 diff 识别的问题，作为候选规则。
  - **适用条件**：同一类问题在多个 PR 或多次人工评审里重复出现时。
  - **代价**：原文还要求至少三个 Agent 尝试反驳、由人在 PR 里批准，规则也需定期清理；两个 PR 门槛是团队自定。

- **原话**（直接引语）：A never or always in your CLAUDE.md is still up to the model. So if it really can't be broken, it should be a deny rule, a hook or a CI check.
  - **译文**：CLAUDE.md 里的 never 或 always 仍然取决于模型。所以如果一条规则真的不能破，就应该写成 deny rule、hook 或 CI 检查。
  - **来源**：[Rethinking Claude Code best practices](https://claude.dev/blog/rethinking-claude-code-best-practices/)
  - **定位**：REMOVE UNNECESSARY INSTRUCTIONS
  - **证据分级**：`first-party`
  - **含义**：CLAUDE.md 里的 never/always 仍靠模型自觉；不能破的规则要写成 deny rule、hook 或 CI 检查。
  - **适用条件**：有安全、权限或不可越过的工程约束需要稳定执行时。
  - **代价**：并非所有规则都需要硬约束，只有越界代价不可接受时才值得上 deny/hook/CI；这些机制也需要维护。

- **原话**（直接引语）：But again, prompting is not a guarantee that a model will do it, and in a long session your instructions can get lost after a compaction. So for the checks that have to run, you want to use hooks, which are just scripts that Claude Code runs at a certain point.
  - **译文**：但再强调一次，提示并不能保证模型会照做，而且在长会话里，你的指令可能在上下文压缩后丢失。所以对于那些必须运行的检查，应该使用 hook，也就是 Claude Code 在特定时点运行的脚本。
  - **来源**：[Rethinking Claude Code best practices](https://claude.dev/blog/rethinking-claude-code-best-practices/)
  - **定位**：RUN YOUR CHECKS IN A HOOK
  - **证据分级**：`first-party`
  - **含义**：提示不能保证 Agent 在长会话中始终执行检查，必须跑的检查应放进 hook 等确定性机制。
  - **适用条件**：长会话或无人值守运行，关键检查在上下文压缩后可能丢失时。
  - **代价**：hook 运行在沙箱外、有超时限制，且可能让失败代码通过，合并前仍需再跑一次；原文建议限制重试次数。

- **原话**（直接引语）：We changed our coding standards to be more clear about what we expect to help Claude get it right the first time, and we optimized the reviewer to give fewer, more useful comments.
  - **译文**：我们修改了编码标准，把期望写得更清楚，帮助 Claude 一次就做对；同时优化了审查器，让它给出更少、更有用的意见。
  - **来源**：[Our PRs doubled every 45 days. Here's how code review kept up.](https://claude.dev/blog/our-prs-doubled-every-45-days/)
  - **定位**：GETTING CODE REVIEW TO WHERE GREEN MEANS SOMETHING
  - **证据分级**：`first-party`
  - **含义**：把编码标准写清楚让 Agent 一次做对，同时调优审查器少提无效意见。
  - **适用条件**：审查意见数量多、同类问题反复出现时。
  - **代价**：原文没有给出修改后的标准样例或量化效果；标准本身也需随实践维护。

- **原话**（直接引语）：Harness engineering often involves adding structure, such as prescriptive instructions, to patch model limitations or fix observed agent failures. But, as Claude gets more capable, it’s important to get out of Claude’s way by removing structure that is no longer helpful (Figure 1).
  - **译文**：Harness 工程常常添加结构化内容，比如规定性指令，来修补模型局限或修复观察到的 Agent 失败。但随着 Claude 能力提升，重要的是删掉不再有帮助的结构，别挡着 Claude。
  - **来源**：[Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)
  - **定位**：Introduction / paragraph 2
  - **证据分级**：`first-party`
  - **含义**：为补模型短板加的指令和结构会过时；模型变强后应定期删除不再有用的护栏。
  - **适用条件**：维护 AGENTS.md、CLAUDE.md、规则或自定义 harness 时。
  - **代价**：原文说的是删除过时结构，不是取消所有约束；安全边界和仍有效的规则应保留并说明适用原因。

- **原话**（直接引语）：Not every comment should be elevated. On our team, we have a principle that a pattern has to be repeated on at least 2 PRs to be considered for a rule. A person then approves the PR that adds the rule. That's a good bar to adopt. You should also be deleting rules as needed.
  - **译文**：不是每条评论都该升级成规则。在我们团队，有一条原则：一种模式必须在至少 2 个 PR 中重复出现，才会被考虑写成规则。然后由一个人批准添加这条规则的 PR。这是值得采用的门槛，同时也要按需删除规则。
  - **来源**：[A practical guide to shipping with Claude Code](https://claude.dev/blog/the-work-after-you-open-a-pr/)
  - **定位**：Repeat comments become review rules
  - **证据分级**：`first-party`
  - **含义**：同一评审意见至少重复出现在 2 个 PR 才考虑固化成规则，由人批准加入，也要定期删除过时规则。
  - **适用条件**：团队想把人肉评审意见转成 REVIEW.md、CLAUDE.md 或 lint 规则时。
  - **代价**：两个 PR 门槛是团队经验值；规则增删仍需人判断，不是所有意见都值得升级。

- **原话**（直接引语）：Each agent worked in a sandbox with no internet access. A classifier checked every shell command and file edit before it ran, and an offline monitor reviewed each of the team’s actions.
  - **译文**：每个 Agent 都在无法访问互联网的沙箱里工作。分类器在执行前检查每条 shell 命令和文件编辑，另有一个离线监控审查团队的全部动作。
  - **来源**：[Safely scaling multi-agent teams with Claude Fable 5.2](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/)
  - **定位**：Introduction / paragraph 1
  - **证据分级**：`first-party`
  - **含义**：给自主 Agent 套上无网络沙箱、先检查每个命令与文件编辑，再加离线监控作为结构性护栏。
  - **适用条件**：运行高自主或多 Agent 任务、担心越权或破坏性操作时。
  - **代价**：原文承认没有单层防线足够；沙箱和分类器仍可能被绕过，需要多层监控与人工复核，且成本不低。

- **原话**（直接引语）：When the automated reviewer keeps flagging the same thing, we fix it at the source: in the skill, with a lint rule, or with updates to instructional files such as:
  - **译文**：当自动审查器反复指出同一件事，我们会在源头修掉：改技能、加 lint 规则，或更新说明文件，例如：
  - **来源**：[How the Claude Code team does code review](https://claude.dev/blog/solving-code-review-at-anthropic/)
  - **定位**：1. The work is verified before anyone else looks
  - **证据分级**：`first-party`
  - **含义**：自动审查反复指出同一问题时，回到源头修技能、加 lint 规则或更新说明文件，而不是逐次改代码。
  - **适用条件**：同一类审查意见反复出现时。
  - **代价**：需要一个可沉淀规则的仓库与评审流程；原文提醒 CLAUDE.md、REVIEW.md 等也要保持简短并定期清理。

- **原话**（直接引语）：They iterate on their setup. Start simple. Add rules only when you notice the agent making the same mistake repeatedly. Add commands only after you've figured out a workflow you want to repeat. Don't over-optimize before you understand your patterns.
  - **译文**：他们会迭代自己的配置。从简单开始。只有当你注意到 Agent 反复犯同一个错误时再加规则。只有当你已经摸清想重复的流程后再加命令。在理解自己的模式之前不要过度优化。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Developing your workflow — They iterate on their setup
  - **证据分级**：`product`
  - **含义**：规则和命令从实际重复出现的问题与流程里长出来，而不是一开始就堆很多。
  - **适用条件**：给团队或个人配置 Agent 规则、命令和技能时。
  - **代价**：产品文档总结的使用者习惯，不是受控实验；只说“反复犯错再加规则”，没有规定次数或验证方式。

- **原话**（直接引语）：A policy that must always hold needs something deterministic behind the skill, such as a hook that blocks the action or a review pass that re-checks the policy at the PR. The skill makes violations rare and the hook makes them close to impossible.
  - **译文**：一条必须始终成立的政策，不能只靠技能提示，而需要背后有确定性机制，例如阻止该动作的 hook，或在 PR 上重新检查政策的审查环节。技能让违规变少，hook 让违规几乎不可能发生。
  - **来源**：[The AI-Native SDLC Playbook](https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf)
  - **定位**：Stage 3: Build — Governance considerations, p. 26
  - **证据分级**：`first-party`
  - **含义**：必须无条件遵守的规则要落到确定性 hook 或 PR 复查上，不能只靠给 Agent 的建议文本。
  - **适用条件**：安全、合规、权限或不可越过的工程约束。
  - **代价**：原文是 Applied AI 团队手册里的建议；hook 只覆盖匹配到的动作，仍需维护规则与例外，且太重或太慢的检查应放到提交/PR 阶段。

### kol

- **原话**（直接引语）：The operator keeps correcting agents in this repo for the same mistakes. Change the repo so the next agent can't make them.
  - **译文**：操作者总在这个仓库里纠正 Agent 犯的同类错误。改仓库，让下一个 Agent 犯不了这些错。
  - **来源**：[pstack](https://github.com/cursor/plugins/tree/main/pstack)
  - **定位**：skills/correct/SKILL.md, opening paragraph
  - **证据分级**：`first-party`
  - **含义**：对反复出现的 Agent 错误，不改提示词了事，而是改仓库结构、类型、lint 或测试，让错误写不出来。
  - **适用条件**：同类 Agent 错误已经出现两次以上，或人工反复纠正同一类问题时。
  - **代价**：作者要求先用架构、类型和自动检查，文档/规则放最后；结构性修复可能比加一条提示成本高，需先确认错误可复用。

- **原话**（直接引语）：Even before Claude, whenever I reviewed my peers’ code, what I would do is I kept a spreadsheet where I tallied every single comment that I ever made, and I kinda grouped it by like what kind of issue. And then anytime that I commented about the same kind of issue a lot, I automated it and I wrote a lint rule to essentially automatically detect that kind of comment- … and just so I didn’t have to do it.
  - **译文**：甚至在 Claude 之前，我审同事代码时就会用电子表格记录自己提过的每一条评论，并按问题类型归类。每当某类问题我提得很多，我就把它自动化，写一条 lint 规则来自动检测那类评论，这样我就不用再提了。
  - **来源**：[Anthropic, Claude, Claude Code, AI Agents & the Future of Programming \| Lex Fridman Podcast #507](https://lexfridman.com/boris-cherny-katelyn-lesse-transcript/)
  - **定位**：(01:53:44)
  - **证据分级**：`first-party`
  - **含义**：把高频重复的审查意见整理归类，达到一定频率就固化成 lint 规则等自动检查。
  - **适用条件**：团队或个人在代码审查中反复指出同类问题时。
  - **代价**：他讲的是自己审人写代码时的习惯，再类比到 Agent 时代；Lex 文字稿为人工整理，可能有转录错误。

- **原话**（直接引语）：When you learn something new about how to run the compiler or examples make sure you update @AGENT.md using a subagent but keep it brief. For example if you run commands multiple times before learning the correct command then that file should be updated.
  - **译文**：当你学到运行编译器或示例的新知识时，务必用子代理更新 @AGENT.md，但保持简短。例如，如果你在弄清正确命令前反复运行了好几次命令，就应该更新那个文件。
  - **来源**：[Ralph](https://ghuntley.com/ralph)
  - **定位**：ralph can take himself to university / paragraph on @AGENT.md
  - **证据分级**：`first-party`
  - **含义**：Agent 在运行中踩过的命令坑要回写进 AGENT.md，让后续循环不再重复试错。
  - **适用条件**：长循环或重复会话中，Agent 反复用错命令、找不到正确运行方式时。
  - **代价**：作者同时提醒“更新要简短”，且依赖 Agent 主动遵守提示；该规则在原文里是示例 prompt，不是自动强制机制。

- **原话**（直接引语）：Better implicit prompting (AGENTS.md). For simple things, like the agent repeatedly running the wrong commands or finding the wrong APIs, update the AGENTS.md (or equivalent). Here is an example from Ghostty. Each line in that file is based on a bad agent behavior, and it almost completely resolved them all.
  - **译文**：更好的隐式提示（AGENTS.md）。对简单问题，比如 Agent 反复运行错误命令或找错 API，就更新 AGENTS.md（或等价文件）。这里是 Ghostty 的一个例子。那个文件里的每一行都来自一次真实的坏 Agent 行为，几乎把这些行为都解决了。
  - **来源**：[My AI Adoption Journey](https://mitchellh.com/writing/my-ai-adoption-journey)
  - **定位**：Step 5: Engineer the Harness / Better implicit prompting (AGENTS.md)
  - **证据分级**：`first-party`
  - **含义**：AGENTS.md 的每一行都由真实 Agent 错误驱动，专门修简单、重复的行为问题。
  - **适用条件**：简单明确的重复错误，且可以直接写成文件级约定时。
  - **代价**：作者把 AGENTS.md 用于简单问题，复杂问题要写脚本工具；规则变多后仍需维护，否则会变成空泛说教。

- **原话**（直接引语）：Review that catches blocking bugs, a guard that catches destructive commands, and a PR that carries its own evidence.
  - **译文**：能抓住阻断性 bug 的审查、能拦住破坏性命令的 guard，以及自带证据的 PR。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, opening paragraph
  - **证据分级**：`first-party`
  - **含义**：把质量要求固化成结构：审查拦截、破坏性命令 guard、PR 自带检查证据，而不是靠口头提醒。
  - **适用条件**：希望 agent 产出自带可核查证据，并对高风险命令有结构性约束时。
  - **代价**：README 开篇概括；guard 只针对破坏性命令，且可被 --no-destructive-guard 关闭；PR 证据由技能生成，仍需人核对；该段未给出成本或误报率。

- **原话**（直接引语）：Warns before destructive commands; on by default in Claude Code.
  - **译文**：在执行破坏性命令前发出警告；在 Claude Code 中默认开启。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'The rest of the sprint', /careful row
  - **证据分级**：`first-party`
  - **含义**：把破坏性命令先警告做成默认启用的技能与护栏，减少同类危险操作。
  - **适用条件**：Agent 可以运行 shell 命令且可能执行删除、覆盖等破坏性操作时。
  - **代价**：原文说 Warns（警告）而非硬阻断；README 关于 guard 的测量注明，在 headless 运行中确认提示会变成警告，只有 hard blocks 仍能阻止 agent；/careful 只在 Claude Code 默认开启。

- **原话**（直接引语）：The guard caught 98.1% of destructive commands (Nov 21, 2026).
  - **译文**：该 guard 拦住了 98.1% 的破坏性命令（2026-11-21）。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'Measured', guard evaluation
  - **证据分级**：`first-party`
  - **含义**：把破坏性命令护栏当作可度量的结构改进：在真实命令回放中检验拦截率与误报。
  - **适用条件**：为 agent 增加命令级安全护栏，或评估 guard、hook 是否值得保留时。
  - **代价**：作者自报的探索性回放：98% 的破坏性调用来自 Terminal-Bench 2 容器运维任务；共拦 930/948 破坏性命令，对 253,084 条无害命令询问或阻断 981 条（0.39%）；headless 下确认提示变警告，只有硬阻断仍生效。

### global-company

- **原话**（直接引语）：Rules are permanent project instructions. When the agent repeats a mistake more than twice, we encode the correction once, for everyone.
  - **译文**：规则是永久的项目指令。当 Agent 重复犯错超过两次，我们就把纠正一次性编码下来，对所有人都生效。
  - **来源**：[How Meta Built Forum With AI-Native Engineering](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/)
  - **定位**：The Operating Model / Rules 段
  - **证据分级**：`first-party`
  - **含义**：以“重复出现”为触发条件，把个别纠正升级为所有会话共享的永久规则。
  - **适用条件**：同一 Agent 错误在项目中重复出现，人工已多次口头纠正时。
  - **代价**：这是 Meta 团队自述的工程实践，没有给出规则数量、维护成本或效果对照；“超过两次”是该团队自己的门槛。

## 9. context-economy

- **共同问题**：上下文越长越杂，Agent 反而更容易跑偏。
- **归并方法**：主动管理上下文预算：只给当前任务需要的内容，明确告诉它不必关注什么，按需加载技能，必要时清空重开。
- **来源覆盖**：来源 13 · 类别 3 · 主张 13
- **证据构成**：first-party 11 · product 2

### ai-vendor

- **原话**（直接引语）：If you followed our best practices from earlier this year, you may still have things like IMPORTANT or NEVER DO THIS in your CLAUDE.md file. If you keep pushing newer models as hard as before, it can even work against you.
  - **译文**：如果你沿用了我们今年早些时候的最佳实践，你的 CLAUDE.md 里可能还留着 IMPORTANT 或 NEVER DO THIS 这类内容。如果你还像以前那样使劲推动更新的模型，它甚至会反过来对你不利。
  - **来源**：[Rethinking Claude Code best practices](https://claude.dev/blog/rethinking-claude-code-best-practices/)
  - **定位**：REMOVE UNNECESSARY INSTRUCTIONS
  - **证据分级**：`first-party`
  - **含义**：旧指令里的 IMPORTANT、NEVER DO THIS 等强调词会占用上下文，甚至让新模型跑偏，应定期清理。
  - **适用条件**：升级模型后审查旧的 CLAUDE.md、规则与技能时。
  - **代价**：原文针对 Opus 5.5 等较新模型；仍然成立的安全硬约束应改写成 deny rule、hook 或 CI，而不是整段删除。

- **原话**（直接引语）：For models like Claude Opus 5 and Claude Fable 5, Claude Code removed over 80% of its system prompt, including many fixed rules, with no measurable loss on coding evaluations. The change moved judgment from the prompt to Claude.
  - **译文**：对 Claude Opus 5 和 Claude Fable 5 这类模型，Claude Code 删除了超过 80% 的系统提示，其中包括许多固定规则，编码评测上没有可测量的损失。变化把判断从提示交给了 Claude。
  - **来源**：[Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)
  - **定位**：Fixed process guidance
  - **证据分级**：`first-party`
  - **含义**：新模型能力提升后可删除大部分系统提示和固定规则，把判断交给模型而未见编码评测损失。
  - **适用条件**：升级模型后精简老旧系统提示、固定规则与流程指导时。
  - **代价**：这是针对 Opus 5 / Fable 5 的 Claude Code 结果；原文提醒 harness 结构随模型能力变化，需用自己 harness 的 evals 验证，不是所有任务都适用。

- **原话**（直接引语）：CLAUDE.md tells Claude what the project is: the stack, the conventions, the goals and the non-goals. Every review loads it, so in a large codebase we keep it short and point to other docs from there.
  - **译文**：CLAUDE.md 告诉 Claude 这个项目是什么：技术栈、约定、目标和非目标。每次审查都会加载它，所以在大型代码库里我们保持它简短，并从那里指向其他文档。
  - **来源**：[How the Claude Code team does code review](https://claude.dev/blog/solving-code-review-at-anthropic/)
  - **定位**：1. The work is verified before anyone else looks
  - **证据分级**：`first-party`
  - **含义**：CLAUDE.md 每次审查都会加载，所以只保留项目核心信息并指向其他文档，控制体积。
  - **适用条件**：大型代码库需要让审查者了解项目约定时。
  - **代价**：原文同时说审查器会标记违反约定或让 CLAUDE.md 过时的改动；文档仍需维护，过时内容会持续误导。

- **原话**（直接引语）：Long conversations can cause the agent to lose focus. After many turns and summarizations, the context accumulates noise and the agent can get distracted or switch to unrelated tasks. If you notice the effectiveness of the agent decreasing, it's time to start a new conversation.
  - **译文**：长对话会让 Agent 失去焦点。经过多轮对话和摘要压缩后，上下文会积累噪声，Agent 可能分心或切换到无关任务。如果你注意到 Agent 的有效性下降，就是时候开始新对话了。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：When to start a new conversation / paragraph on long conversations
  - **证据分级**：`product`
  - **含义**：把“有效性下降”当作上下文噪音信号，及时开新对话而不是无限续聊。
  - **适用条件**：同一会话持续多轮、跨任务或出现重复犯错、跑题时。
  - **代价**：产品文档的使用建议，没有量化阈值；新对话会丢掉前文细节，作者建议用 @Chats 按需引用旧对话。

### kol

- **原话**（直接引语）：The name of the game is that you only have approximately 170k of context window to work with. So it's essential to use as little of it as possible. The more you use the context window, the worse the outcomes you'll get.
  - **译文**：关键是你大约只有 170k 的上下文窗口可用。所以尽量少用它很重要。上下文窗口用得越多，得到的结果越差。
  - **来源**：[Ralph](https://ghuntley.com/ralph)
  - **定位**：one item per loop / 第 2 段
  - **证据分级**：`first-party`
  - **含义**：把上下文窗口当稀缺预算，主动少占用来换取更稳定的输出质量。
  - **适用条件**：长循环、多轮工具调用或上下文接近上限的 Agent 会话。
  - **代价**：170k 是作者使用 Claude 3.7 时观察到的有效窗口，不同模型与版本的数值会变；他也承认通过子代理扩展上下文本身有成本。

- **原话**（直接引语）：When you start a new conversation you reset that context back to zero. This is important to know, as often the fix for a conversation that has stopped being useful is to wipe the slate clean and start again.
  - **译文**：当你开始新对话时，你就把上下文重置回零。这一点很重要，因为当一段对话已经不再有用时，解决办法常常是清空重来。
  - **来源**：[Here’s how I use LLMs to help me write code](https://simonwillison.net/2025/Mar/11/using-llms-for-code/)
  - **定位**：Context is king / paragraph on starting a new conversation
  - **证据分级**：`first-party`
  - **含义**：上下文不是越多越好；对话失去价值时，清空并从干净上下文重新开始。
  - **适用条件**：上下文被无关内容污染、同一问题绕圈或切换任务时。
  - **代价**：重置会丢失已有推理与约束，需要先把关键结论或规格写到外部文件；作者也强调要能看清到底什么进入了上下文。

- **原话**（直接引语）：I often selectively include just the portions of code relevant to the task at hand, and explicitly tell the AI what not to focus on if something is out of scope (to save tokens).
  - **译文**：我经常只选择性放入与当前任务相关的代码片段，并明确告诉 AI 如果某些内容超出范围就不要关注它（以节省 token）。
  - **来源**：[My LLM coding workflow going into 2026](https://addyosmani.com/blog/ai-coding-workflow/)
  - **定位**：Provide extensive context and guidance / 第 4 段
  - **证据分级**：`first-party`
  - **含义**：既给足任务所需材料，也明确划出无关内容，减少 token 与注意力浪费。
  - **适用条件**：仓库大、任务只涉及部分模块，或上下文里混有容易分散注意力的内容时。
  - **代价**：同一段还说“不要让 AI 基于不完整信息工作”，选择性给料的前提是判断哪些信息确实相关，否则会漏掉必要上下文。

- **原话**（直接引语）：And now that I have this asset outside of my context window, I can feel happy clearing it. And this means if I run context now, we now have virtually nothing in the context window. No messages whatsoever.
  - **译文**：现在这个资产已经在我上下文窗口之外了，我可以放心清空它。这意味着如果我现在查看上下文，里面几乎什么都没有。完全没有消息。
  - **来源**：[How I use Claude Code for real engineering](https://www.youtube.com/watch?v=kZ-zzHVUrO4)
  - **定位**：08:13–08:24
  - **证据分级**：`first-party`
  - **含义**：把阶段计划外置到 GitHub issue 等持久载体后，清空对话上下文，让下一阶段从干净窗口开始。
  - **适用条件**：长任务跨多个上下文窗口，且计划与进度可外置保存时。
  - **代价**：引文来自 YouTube 自动字幕；清空后 Agent 需要重新读取外部计划，且该流程依赖 GitHub issue 等外部存储可用。

- **原话**（直接引语）：think of the tokens in the context window as a precious resource um think of that as the working memory of the model and don't overload it with irrelevant information and keep it as short as you can and you can expect that to work faster and slightly better
  - **译文**：把上下文窗口里的 token 想成一种宝贵资源，把它当成模型的工作记忆；不要用无关信息把它塞满，尽量保持简短，这样它会跑得更快、效果也略好。
  - **来源**：[How I use LLMs](https://www.youtube.com/watch?v=EWvNQjAaOHw)
  - **定位**：17:36–17:51
  - **证据分级**：`first-party`
  - **含义**：上下文 token 是工作记忆资源，应尽量短、只放相关信息。
  - **适用条件**：每次组织提示词和往会话里追加材料时。
  - **代价**：这是个人日常用法分享（视频自动字幕），不是编码 Agent 工作流实测；他同时说与任务真正相关的信息该留就留。

- **原话**（直接引语）：Apply when context is filling up: large outputs, long files, repeated reads, fan-out planning. Route bulk to subagents; keep summaries in the main thread, not raw payloads.
  - **译文**：当上下文正在被填满时适用：大输出、长文件、重复读取、扇出规划。把批量内容交给子代理；主线程只保留摘要，不放原始负载。
  - **来源**：[pstack](https://github.com/cursor/plugins/tree/main/pstack)
  - **定位**：skills/principle-guard-the-context-window/SKILL.md, frontmatter description
  - **证据分级**：`first-party`
  - **含义**：上下文快满时，把大块读取和输出路由给子代理，主线程只保留摘要。
  - **适用条件**：大输出、长文件、重复读取或需要并行规划导致上下文膨胀时。
  - **代价**：该技能是流程建议，不是硬限制；把工作交给子代理也需要整理摘要，且子代理自身仍消耗上下文与 token。

- **原话**（直接引语）：Core-10 currently loads ~1,819 tokens of passive frontmatter at session start
  - **译文**：Core-10 目前在会话开始时加载约 1,819 tokens 的被动 frontmatter。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'Install', Light footprint item
  - **证据分级**：`first-party`
  - **含义**：默认只让 Core-10 技能占用约 1,819 tokens 的被动 frontmatter，其余技能通过 opt-in packs 按需安装，控制会话初始上下文预算。
  - **适用条件**：安装或精简 agent 技能集、希望降低启动时被动上下文占用时。
  - **代价**：只统计会话开始时的被动 frontmatter，不含运行期加载的技能正文、工具输出与对话上下文；数字为作者自报并随版本更新；README 称含 /gstack-upgrade 时约 1,893 tokens，相比全部 67 个顶层技能削减 78% 被动开销；opt-in packs 需用户主动选择，漏装会缺技能。

### global-company

- **原话**（直接引语）：No fluff, every line earns its place. All 59 files together consume less than 0.1% of a modern model’s context window.
  - **译文**：没有废话，每一行都要有价值。59 个文件加起来占现代模型上下文窗口不到 0.1%。
  - **来源**：[How Meta Used AI to Map Tribal Knowledge in Large-Scale Data Pipelines](https://engineering.fb.com/2026/04/06/developer-tools/how-meta-used-ai-to-map-tribal-knowledge-in-large-scale-data-pipelines/)
  - **定位**：What We Built: A Compass, Not An Encyclopedia / context file size paragraph
  - **证据分级**：`first-party`
  - **含义**：上下文文件按极小预算编写，只保留命令、关键文件和非常识模式。
  - **适用条件**：为代码库编写 AGENTS.md、模块地图或上下文文件时。
  - **代价**：“每个文件约 1000 token、25–35 行”是 Meta 针对其特定代码库的设计；作者也说明这类文件要按需加载并定期刷新，否则会过期。

- **原话**（直接引语）：This allows you to permanently instruct Gemini to ignore specific files or directories—such as build artifacts, node_modules, or files containing sensitive keys.
  - **译文**：这让你可以永久指示 Gemini 忽略特定文件或目录，例如构建产物、node_modules 或包含敏感密钥的文件。
  - **来源**：[Unleash Your Development Superpowers: Refining the Core Coding Experience](https://developers.googleblog.com/unleash-your-development-superpowers-refining-the-core-coding-experience/)
  - **定位**：正文功能列表 / Configurable Codebase Awareness 条目
  - **证据分级**：`product`
  - **含义**：用 .aiignore 之类的排除文件永久限制进入上下文的目录和敏感文件。
  - **适用条件**：仓库有大量构建产物、依赖目录或敏感配置不想让模型读取时。
  - **代价**：产品功能说明，不是团队实践或效果数据；排除规则需要维护，且只控制可见范围，不解决上下文组织问题。

## 10. small-verifiable-increments

- **共同问题**：一次让 Agent 做太大一块，出错后难定位、难回退。
- **归并方法**：把工作拆成一个个可验证的小单元：每完成一个先跑检查确认通过，再进入下一个。
- **来源覆盖**：来源 11 · 类别 3 · 主张 11
- **证据构成**：first-party 10 · product 1

### ai-vendor

- **原话**（直接引语）：I won't be around, so make the small decisions yourself and commit as you go.
  - **译文**：我不在场，所以小决定你自己做，边做边提交。
  - **来源**：[Rethinking Claude Code best practices](https://claude.dev/blog/rethinking-claude-code-best-practices/)
  - **定位**：ADD CHECKS CLAUDE HAS TO PASS — What to change / prompt.txt
  - **证据分级**：`first-party`
  - **含义**：无人值守长任务中让 Agent 自己做小决定并边走边提交，保持每步可回退、可检查。
  - **适用条件**：把整块任务交给长时间运行的 Agent、人中途不在场时。
  - **代价**：这是示例提示语，不是强制机制；仍需 CI、检查脚本与 PR 边界兜底，原文同时要求列明阻塞项而不是绕过。

- **原话**（直接引语）：A helper that found a piece too big to tackle alone could split it, adding smaller tasks beneath it. The tree grew whenever a piece proved too hard for a single agent, ultimately reaching 2,418 tasks up to 10 levels deep (Figure 5).
  - **译文**：helper 发现某个任务块太大、一个人做不了时，可以把它拆开，在下面添加更小的任务。每当某块对单个 Agent 太难，这棵树就会生长，最终达到 2,418 个任务、最深 10 层（图 5）。
  - **来源**：[Safely scaling multi-agent teams with Claude Fable 5.2](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/)
  - **定位**：The lead assigned the team to Langlands–Tunnell
  - **证据分级**：`first-party`
  - **含义**：遇到单个 Agent 做不完的大块任务就继续拆成更小任务挂在下面，形成任务树让多人并行。
  - **适用条件**：任务可递归拆分、每个子任务有可检验的完成条件时。
  - **代价**：来自数学证明专项实验；拆解与协调本身消耗大量 token 和时间，任务树的深度与规模有上限。

- **原话**（直接引语）：Changes are small, so they're easy to review, debug and revert.
  - **译文**：改动很小，因此容易审查、调试和回滚。
  - **来源**：[How the Claude Code team does code review](https://claude.dev/blog/solving-code-review-at-anthropic/)
  - **定位**："YOU LAND IT, YOU OWN IT"
  - **证据分级**：`first-party`
  - **含义**：保持改动小，便于审查、调试和回滚，是安全分权的前提。
  - **适用条件**：允许 Agent 大量提交改动、需要降低单次出错成本时。
  - **代价**：原文把它列为团队规范与快速回滚体系的一环；小改动仍可能累积风险，需要配套的 flag、回滚与事故复盘。

- **原话**（直接引语）：/update-deps: Check for outdated dependencies and update them one by one, running tests after each
  - **译文**：/update-deps：检查过时的依赖，逐项更新，每次更新后运行测试。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Git workflows — Other examples of commands we use / /update-deps 条目
  - **证据分级**：`product`
  - **含义**：把批量改动拆成单项操作，每改一项就跑一次测试再继续。
  - **适用条件**：依赖升级、批量小改动等可以逐项验证的任务。
  - **代价**：这是产品文档给出的自定义命令示例，不是团队实践统计；只在说明命令可以怎样编排，没有给出失败或回滚数据。

### kol

- **原话**（直接引语）：Order work as small units that each end in a state you can check, and do not advance until the current one is green.
  - **译文**：把工作排成一个个小单元，每个单元结束时都处于可检查的状态；当前单元没变绿之前不进入下一个。
  - **来源**：[pstack](https://github.com/cursor/plugins/tree/main/pstack)
  - **定位**：skills/principle-sequence-verifiable-units/SKILL.md, opening paragraph
  - **证据分级**：`first-party`
  - **含义**：以“每个小单元都有可运行检查”为执行粒度，前一个单元验证通过后才推进下一个。
  - **适用条件**：多步骤改动、批量迁移、连续相似编辑，或需要连续提交与交付的 PR。
  - **代价**：强调小步与逐步检查，会增加检查频率和提交次数；探索性原型阶段作者在 prototype 流程里明确反过来优先速度。

- **原话**（直接引语）：LLMs do best when given focused prompts: implement one function, fix one bug, add one feature at a time. For example, after planning, I will prompt the codegen model: “Okay, let’s implement Step 1 from the plan”. We code that, test it, then move to Step 2, and so on.
  - **译文**：LLM 在聚焦的提示下表现最好：一次实现一个函数、修一个 bug、加一个功能。例如规划之后，我会给代码生成模型下指令：“好，先实现计划里的第 1 步。”我们写完、测试，再进入第 2 步，依此类推。
  - **来源**：[My LLM coding workflow going into 2026](https://addyosmani.com/blog/ai-coding-workflow/)
  - **定位**：Break work into small, iterative chunks / 第 2 段
  - **证据分级**：`first-party`
  - **含义**：避免让模型一次产出大块整体代码；按计划一次做一个小任务，做完测试再继续。
  - **适用条件**：多文件功能或较长实现计划，模型容易在一次性大输出里跑偏时。
  - **代价**：作者给的是个人工作流经验，没有对照数据；切得太碎会增加人工协调与上下文切换成本。

- **原话**（直接引语）：Always write one test at a time, make it run, then improve structure. Always run all the tests (except long-running tests) each time.
  - **译文**：始终一次只写一个测试，让它跑起来，然后改进结构。每次都运行全部测试（长时间运行的测试除外）。
  - **来源**：[Augmented Coding: Beyond the Vibes](https://newsletter.kentbeck.com/p/augmented-coding-beyond-the-vibes)
  - **定位**：Appendix 1: System Prompt — EXAMPLE WORKFLOW
  - **证据分级**：`first-party`
  - **含义**：把“一次一个测试、跑通再重构、每步跑全套测试”写进 Agent 的系统提示，作为可验证的推进节奏。
  - **适用条件**：TDD 式开发或需要严格控制改动粒度的任务。
  - **代价**：这是作者写进系统提示的指令，不是强制机制；他自己也提醒要盯着 Agent 是否跳过或删改测试。

- **原话**（直接引语）：To get good outcomes with Ralph, you need to ask Ralph to do one thing per loop. Only one thing.
  - **译文**：要用 Ralph 得到好结果，你得要求 Ralph 每轮只做一件事。只做一件。
  - **来源**：[Ralph](https://ghuntley.com/ralph)
  - **定位**：first some fundamentals / paragraph on Ralph's loop
  - **证据分级**：`first-party`
  - **含义**：自动循环 Agent 每轮只允许处理一个事项，避免一次多改导致验证困难。
  - **适用条件**：无人值守的循环执行、需要每轮都留下可检查结果的场景。
  - **代价**：作者说项目推进后可以放宽限制，但一旦跑偏就要收紧回单事项；单事项循环的墙钟时间更长。

- **原话**（直接引语）：Phase two is complete and I'm reviewing it and it looks pretty nice. A quick check on context. We are in a very healthy place. Let's do phase three, please.
  - **译文**：第二阶段完成了，我审阅了一下，看起来不错。快速检查一下上下文。我们处在一个非常健康的状态。我们来做第三阶段吧。
  - **来源**：[How I use Claude Code for real engineering](https://www.youtube.com/watch?v=kZ-zzHVUrO4)
  - **定位**：06:47–06:54
  - **证据分级**：`first-party`
  - **含义**：把大工作拆成多阶段计划后，逐阶段执行，每阶段结束先审阅并检查上下文，再进入下一阶段。
  - **适用条件**：会超出单个上下文窗口或多个实现步骤的功能开发。
  - **代价**：引文来自 YouTube 自动字幕，保留口语与断句；视频展示的是个人演示流程，没有质量对照数据。

- **原话**（直接引语）：gstack adds a real delivery loop to agent-driven work: reframe the problem, lock the plan, review the code, run browser QA, ship cleanly, and learn from the sprint.
  - **译文**：gstack 为 agent 驱动的工作增加一条真实的交付循环：重新框定问题、锁定计划、审查代码、运行浏览器 QA、干净地发布，并从冲刺中学习。
  - **来源**：[gstack \| Garry Tan's Workflow for Claude Code and Codex](https://gstack.lol/)
  - **定位**：Intro, delivery loop
  - **证据分级**：`first-party`
  - **含义**：把交付拆成有顺序和检查点的阶段（重框问题、定计划、审查、QA、发布、回顾），每阶段有对应命令再进入下一阶段，属于阶段级的可验证小步。
  - **适用条件**：希望用固定顺序和检查点限制单次改动范围时。
  - **代价**：站点只主张有序交付循环，没有声称把实现切成小增量或每步必须先通过什么门禁；更接近阶段顺序与出货检查，作为小步验证的证据偏弱；README 称规划类评审尚未显示可测收益。

### global-company

- **原话**（直接引语）：Breaking down the sample into these meaningful parts and then devoting separate generation prompts for each part significantly reduced LLM hallucinations and deviations from our instructions.
  - **译文**：把样例拆成这些有意义的部分，再为每一部分分别使用生成提示，显著减少了 LLM 的幻觉和对指令的偏离。
  - **来源**：[7 Technical Takeaways from Using Gemini to Generate Code Samples at Scale](https://cloud.google.com/blog/topics/developers-practitioners/7-technical-takeaways-from-using-gemini-to-generate-code-samples-at-scale)
  - **定位**：Takeaway 1: Decompose / 最后一段
  - **证据分级**：`first-party`
  - **含义**：把大生成目标拆成小块并分别提示生成，比一次生成整份内容更少跑偏。
  - **适用条件**：目标产物可按结构或关注点拆成多段，且每段要求较细时。
  - **代价**：原文强调的是拆成部分分别生成，验证由系统级 validation 子系统按整体反馈执行，未说明每部分必须先单独验收再进入下一部分。

## 11. sample-multiple-and-select

- **共同问题**：只生成一个方案时，质量不稳，也看不到其他解法。
- **归并方法**：同一任务并行生成多个候选（可跨模型），按明确标准比较，选出最佳或合并各自强项。
- **来源覆盖**：来源 5 · 类别 2 · 主张 5
- **证据构成**：first-party 3 · company-official 1 · product 1

### ai-vendor

- **原话**（直接引语）：The Best-of-N feature lets you simultaneously generate multiple responses for a single task to quickly explore multiple solutions and pick the best one. For more complicated tasks, you can review several iterations and combine parts of different responses to get a stronger result.
  - **译文**：Best-of-N 功能让你针对同一个任务同时生成多个回复，快速探索多种解法并挑出最好的一个。对更复杂的任务，你可以审查几个迭代版本，并把不同回复中的部分组合起来，得到更强的结果。
  - **来源**：[How OpenAI uses Codex](https://openai.com/business/learn/how-openai-uses-codex/)
  - **定位**：Best practices — Leverage “Best of N” to improve output
  - **证据分级**：`company-official`
  - **含义**：同一任务并行采样多个候选，再挑选最佳或组合不同候选的强项。
  - **适用条件**：解法空间大、单次输出质量不稳，或有明确标准可比较候选时。
  - **代价**：官方指南只描述了功能与用法，没有给质量提升数据；候选越多，生成与审阅成本越高。

- **原话**（直接引语）：A powerful pattern is running the same prompt across multiple models simultaneously. Select multiple models from the dropdown, submit your prompt, and compare the results side by side. Cursor will also suggest which solution it believes is best.
  - **译文**：一个强大的模式是用同一个提示同时跑多个模型。从下拉菜单选择多个模型，提交提示，并排比较结果。Cursor 还会提示它认为哪个方案最好。
  - **来源**：[Best practices for coding with agents](https://cursor.com/blog/agent-best-practices)
  - **定位**：Run multiple models at once / 第 1 段
  - **证据分级**：`product`
  - **含义**：同一提示同时发给多个模型，并排比较结果后择优。
  - **适用条件**：难题、需要比较不同模型族风格，或想找单个模型漏掉的边界情况时。
  - **代价**：产品功能说明；文中也提醒并行跑很多 Agent 时要配置通知和声音；比较仍需人来判断，Cursor 的推荐不是保证。

### kol

- **原话**（直接引语）：Spawn N parallel candidates at the same task, pick a base, graft the strongest parts of the losers into it.
  - **译文**：针对同一个任务并行生成 N 个候选，选出一个基础版本，再把落选者里最强的部分嫁接进去。
  - **来源**：[pstack](https://github.com/cursor/plugins/tree/main/pstack)
  - **定位**：skills/arena/SKILL.md, frontmatter description
  - **证据分级**：`first-party`
  - **含义**：同一任务并行生成多个候选，选最佳作基底并移植其他候选的强项。
  - **适用条件**：一次尝试就可能锁死错误方案的非平凡设计或实现任务。
  - **代价**：作者在技能里要求先定评分标准并用独立裁判；成本是 N 份产出与评审时间，简单任务不划算。

- **原话**（直接引语）：Sometimes it can be valuable to even try two or more LLMs in parallel to cross-check how they might approach the same problem differently.
  - **译文**：有时，同时尝试两个或更多 LLM 来交叉检查它们会如何以不同方式处理同一个问题，会很有价值。
  - **来源**：[My LLM coding workflow going into 2026](https://addyosmani.com/blog/ai-coding-workflow/)
  - **定位**：Choose the right model (and use multiple when needed) / 第 2 段
  - **证据分级**：`first-party`
  - **含义**：同一问题并行问多个模型，比较不同解法的思路差异。
  - **适用条件**：模型卡住、输出平庸，或想降低单一模型盲区风险时。
  - **代价**：作者把它作为选模型工作流的一部分，没有给出质量数据；多模型并行会增加费用和结果整合成本。

- **原话**（直接引语）：first-pass review panel caught 71 of 90 (78.9%) on Claude Opus 5.5 against 38 of 90 (42.2%) for one plain review prompt (+36.7 percentage points, 95.2% range +24.6 to +48.7), at $1.60 vs $0.66 per run (~2.4x cost).
  - **译文**：首轮审查小组在 Claude Opus 5.5 上抓到 71/90（78.9%），而单次普通审查提示只抓到 38/90（42.2%）（高 36.7 个百分点，95.2% 区间 +24.6 至 +48.7），每次成本 $1.60 对 $0.66（约 2.4 倍）。
  - **来源**：[gstack](https://github.com/garrytan/gstack)
  - **定位**：README, section 'Measured', /gstack-ship review panel evaluation
  - **证据分级**：`first-party`
  - **含义**：把多个审查角色、多路审查作为候选采样再汇总，比只跑一次普通审查抓到更多植入 bug；属于审查发现层面的多路采样择优，不是生成多个实现方案。
  - **适用条件**：审查召回率重要、且能接受约 2.4 倍成本时。
  - **代价**：多审查者采样的是审查发现而非代码候选，映射到多样本择优是有限度的；30 个 PR 全部来自 gstack 仓库，植入 bug 来自 gstack PR，作者自办评测；预注册主检验对比两遍 plain reads 加第二模型审查者时面板未胜出（74.4%，每次 $1.61），且未达 no-worse；/review --army 多 agent 专家模式已移除，当前 standalone /review 已改为单遍内联默认（0 默认子代理），未在该面板上重测。
