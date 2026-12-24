# 回源核对日志 · verify-inside-loop 方法卡

- **核对时间**：2026-12-24T08:58:22Z（访问日期 2026-12-24）
- **方法卡**：`data/method_cards/verify-inside-loop.yaml`（生成文档 `docs/method-cards/verify-inside-loop.md`）
- **数据基准**：`origin/main` commit `db62f23`（PR-2 合入，PR-3 从该 commit 开分支，未改动 `data/claims/`、`data/sources/`、`data/methods.yaml`）
- **覆盖**：4 个来源 / 3 个来源类别（ai-vendor 2、global-company 1、kol 1）/ 9 条 claim
- **结论**：9 条被引用 claim 的 quote 与 locator 全部在原文中确认，**匹配 9 条，剔除 0 条**；4 个来源 URL 在核对时均返回 HTTP 200。

## 1. 核对方法

1. 按 `data/sources/*.yaml` 记录的 URL，用 `curl -L -s -A 'Mozilla/5.0'` 下载原文；
2. 用 `curl -L -s -A 'Mozilla/5.0' -o /dev/null -w '%{http_code}' <url>` 再次确认 HTTP 状态码；
3. PDF 用 `pypdf 5.9.0` 逐页抽取文本（Python 3.8.10）；HTML 用 `BeautifulSoup 4.15.0`（`html.parser`）移除 `script/style/noscript/svg` 后抽取可见文本，并保留 `h1–h4` 与段落结构用于定位核对；
4. 文本比对前只做展示无关归一化：合并连续空白与 NBSP；PDF 将连字 `ﬁ` 还原为 `fi`；再做大小写敏感的连续子串匹配。quote 不做改写或近似匹配；
5. locator 核对方式：PDF 按 1 起始页码 + 页面标题/编号条目；HTML 按 DOM 标题层级（`h2/h3` 等）与段落位置。

下载文件的 SHA-256（用于复核同一份原文）：

| 来源 | 文件 | 大小 | SHA-256 |
|---|---|---|---|
| anthropic-sdlc-playbook | PDF | 1,577,031 bytes / 54 页 | `af28dce8b85a299b8d99712e84992edbeaeef8efff709534d9c5a96aee88b4cf` |
| cursor-agent-best-practices | HTML | 212,656 bytes | `642cdb739baf61bba3fc4bcc3299b0856c8ffb8deda2452f9fe2a05bedededb0` |
| meta-forum-ai-native | HTML | 105,445 bytes | `6e9d7d355c46b7d85dbcece6c77f0be3ad912ed524e8ff69e1e202e95e1f00df` |
| addy-osmani-outer-loop | HTML | 203,671 bytes | `f3e4fa614d804fb8da61fc2c87e5c1471c28ac0b66b50056544d87d20a392506` |

## 2. URL 可达性

复核命令：`curl -L -s -A 'Mozilla/5.0' -o /dev/null -w '%{http_code}' <url>`（2026-12-24）。

| source_id | URL | HTTP | Content-Type | 结果 |
|---|---|---|---|---|
| anthropic-sdlc-playbook | https://resources.anthropic.com/hubfs/The%20AI-native%20SDLC%20playbook.pdf | 200 | application/pdf | 可访问 |
| cursor-agent-best-practices | https://cursor.com/blog/agent-best-practices | 200 | text/html; charset=utf-8 | 可访问 |
| meta-forum-ai-native | https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/ | 200 | text/html; charset=UTF-8 | 可访问 |
| addy-osmani-outer-loop | https://addyosmani.com/blog/own-the-outer-loop/ | 200 | text/html; charset=UTF-8 | 可访问 |

## 3. 逐来源逐 claim 核对

### 3.1 anthropic-sdlc-playbook（PDF，54 页）

| claim_id | quote 比对 | locator 核对 | 结论 |
|---|---|---|---|
| `anthropic-feedback-loop` | 第 31 页逐字匹配（合并空白后） | 第 31 页页眉 `STAGE 4 · TEST`，标题 `Give Claude a feedback loop`，页脚 `Stage 4 · Test 31`，与 locator `Stage 4: Test — Give Claude a feedback loop, p. 31` 一致 | 匹配 |
| `anthropic-quantifiable-target` | 第 32 页匹配；PDF 文本中 `quantiﬁable`、`ﬁeld` 使用 U+FB01 连字，还原 `fi` 后与存储 quote 逐字一致 | 第 32 页 `How to execute it` 第 3 条，页脚 `Stage 4 · Test 32`，与 locator `Stage 4: Test — How to execute it (step 3), p. 32` 一致 | 匹配（仅需连字归一化） |

### 3.2 cursor-agent-best-practices（HTML，标题 `Best practices for coding with agents · Cursor`）

| claim_id | quote 比对 | locator 核对 | 结论 |
|---|---|---|---|
| `cursor-iterate-tests` | 逐字匹配（合并空白后） | 位于 `h3` `# Test-driven development` 段末列表之后，其上级为 `h2` `# Common workflows`；与 locator 一致 | 匹配 |
| `cursor-browser-verify` | 逐字匹配（合并空白后） | 位于 `h3` `# Visual debugging` 下，其上级为 `h2` `# Including images`；与 locator `Including images — Visual debugging` 一致 | 匹配 |
| `cursor-hook-until-tests-pass` | 逐字匹配（合并空白后） | 位于 `h3` `# Example: Long-running agent loop` 下，依次位于 `h3` `# Skills: Dynamic capabilities and workflows` 与 `h2` `# Extending the agent` 之下；与 locator 一致 | 匹配 |
| `cursor-verifiable-goals` | 逐字匹配（合并空白后） | 位于 `h2` `# Developing your workflow` 末尾段落，段首加粗小标题为 `They provide verifiable goals.`，quote 紧随其后；与 locator 一致 | 匹配 |

### 3.3 meta-forum-ai-native（HTML，标题 `How Meta Built Forum With AI-Native Engineering - Engineering at Meta`）

| claim_id | quote 比对 | locator 核对 | 结论 |
|---|---|---|---|
| `meta-forum-ai-native-verification-bar` | 逐字匹配（合并空白后，含弯引号 `isn’t`） | 位于 `h2` `From Human-In-The-Loop to Human-On-The-Loop` 小节内的段落，该段以 `So we set the bar at verification rather than compilation.` 开头，随后即存储 quote；与 locator `... / So we set the bar at verification 段` 一致 | 匹配 |
| `meta-forum-ai-native-stress-testing` | 逐字匹配（合并空白后） | 位于 `h2` `Finding Real Bugs With AI Stress Testing` 下第 1 个 `<p>`；该段先有两句引子（`Adapting the environment... We didn't point it at one specific defect.`），存储 quote 从同段 `Instead,` 开始；locator `... / 第 1 段` 与 DOM 段落序号一致 | 匹配 |

### 3.4 addy-osmani-outer-loop（HTML，标题 `Own the Outer Loop | AddyOsmani.com`）

| claim_id | quote 比对 | locator 核对 | 结论 |
|---|---|---|---|
| `kol-addy-outer-independent-check` | 逐字匹配（合并空白后，含弯引号 `model’s`） | 位于 `h1` `Own the Outer Loop` 之后、`h2` `Three hidden costs` 之前的开篇小节 `<em>` 段落中；上一段定义 harness（`The harness - tools, memory, permissions, sandboxes, tests - ...`），开篇第 2 段定义 loop（`our loop (which I define as investigation, implementation, verification, and repeat)`）；与 locator `Own the Outer Loop, opening section (harness and loop definition)` 一致 | 匹配 |

来源原文备注（非数据错误）：Addy 该 `<em>` 段落同一段内先出现一句冒号/句号版本（`Wrap that harness in a repeatable cycle: investigate, implement, verify, repeat. The loop is ...`），紧接着又出现存储 quote 的连字符版本（`... - investigate, implement, verify, repeat - where an independent check ...`）；存储 quote 在原文中逐字存在，未改动 claims 数据。

## 4. 匹配 / 剔除汇总

| claim_id | source_id | quote | locator | 结论 |
|---|---|---|---|---|
| `anthropic-feedback-loop` | anthropic-sdlc-playbook | 匹配 | 匹配（p. 31） | 保留在卡中 |
| `anthropic-quantifiable-target` | anthropic-sdlc-playbook | 匹配（连字归一化） | 匹配（p. 32 step 3） | 保留在卡中 |
| `cursor-iterate-tests` | cursor-agent-best-practices | 匹配 | 匹配 | 保留在卡中 |
| `cursor-browser-verify` | cursor-agent-best-practices | 匹配 | 匹配 | 保留在卡中 |
| `cursor-hook-until-tests-pass` | cursor-agent-best-practices | 匹配 | 匹配 | 保留在卡中 |
| `cursor-verifiable-goals` | cursor-agent-best-practices | 匹配 | 匹配 | 保留在卡中 |
| `meta-forum-ai-native-verification-bar` | meta-forum-ai-native | 匹配 | 匹配 | 保留在卡中 |
| `meta-forum-ai-native-stress-testing` | meta-forum-ai-native | 匹配 | 匹配 | 保留在卡中 |
| `kol-addy-outer-independent-check` | addy-osmani-outer-loop | 匹配 | 匹配 | 保留在卡中 |

- **剔除 claim**：无（0 条）。
- **未引用 claim**：`verify-inside-loop` 其余 22 条 claim（数据中合计 31 条）未进入本卡，也未逐一回源抓取；本日志只对被引用 claim 负责。

## 5. 本地校验与渲染核对

在仓库数据上运行：

```
$ python3 -m matrix cards validate --data data
OK: 1 cards, 32 entries, 4 sources, 7 comparisons

$ python3 -m matrix cards build --data data
已生成 1 张方法卡到 docs/method-cards

$ python3 -m matrix cards build --data data --check
OK: 1 张方法卡与当前数据一致
```

- 生成文档覆盖 4 个来源（quote + 译文 + locator + URL 均可见）、32 条 entries（7 种 kind 全部出现，每条带 `claim_id`、来源与定位）、6 条共同点、7 条对比（覆盖 6 个固定维度，`failure_signals_costs` 2 条）、nstack 候选。
- `python3 -m pytest -q`：151 passed。
- 未发现需要修正的数据错误；`data/claims/`、`data/sources/`、`data/methods.yaml` 未改动。
