# AI 实践矩阵

把 AI 厂商、KOL、国内外大厂的公开 AI 编程实践，归并成一张可核对、可更新的矩阵。每个方法一行，展示它回答的共同问题、不同来源的相近说法、原话与出处、证据类型、适用条件与代价。跨来源重复出现的做法一眼可见。

仓库用 YAML 存数据，用校验命令把关数据质量，并用 `build` 命令从数据生成 Markdown 总矩阵 `MATRIX.md`。矩阵中的计数只反映已收集样本的覆盖情况，不是全行业统计。

## 环境要求

Python 3.8 及以上，只依赖 PyYAML。测试使用 pytest。

## 数据目录结构

```
data/
  methods.yaml        方法，必填
  sources/*.yaml      来源登记，可选
  claims/*.yaml       主张，可选
```

`methods.yaml` 必须存在，是顶层 YAML 列表。`sources/` 与 `claims/` 可以整个目录不存在，视为零条记录。两个目录只读取 `.yaml` 文件，按文件名排序读取。空文件视为空列表。

## 来源类别

来源类别写进每个来源的 `group` 字段。

| 值 | 含义 |
|---|---|
| `ai-vendor` | AI 厂商与实验室，如 OpenAI、Anthropic、Cursor |
| `kol` | 个人实践者，如 Poteto、Matt Pocock、Karpathy、吴恩达 |
| `global-company` | 海外科技大厂，如 Google、Meta、Amazon |
| `china-company` | 国内科技大厂，如阿里、腾讯 |

## 证据分级

证据分级写进每个来源的 `evidence` 字段，不靠读者猜。

| 值 | 含义 |
|---|---|
| `first-party` | 本人或团队的一手材料：本人文章、演讲、视频、仓库，公司工程团队博客 |
| `company-official` | 公司官方公告、官方博客、领导层公开备忘录、官方案例 |
| `product` | 产品文档、能力说明或宣传材料。只说明产品能做什么，不证明团队实际怎么做 |
| `secondary` | 媒体或第三方转述。找不到一手来源时才使用 |

## 字段

### method

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | 是 | 同类记录内唯一 |
| `problem` | 是 | 共同问题 |
| `method` | 是 | 归并后的方法 |

### source

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | 是 | 同类记录内唯一 |
| `group` | 是 | 来源类别，取值见来源类别表 |
| `org` | 是 | 组织 |
| `author` | 否 | 作者 |
| `title` | 是 | 标题 |
| `url` | 是 | http 或 https 链接 |
| `format` | 是 | `article`、`video`、`talk`、`repo`、`docs`、`pdf` |
| `evidence` | 是 | 证据分级，取值见证据分级表 |
| `published` | 否 | 发布日期，`YYYY-MM-DD` 或 `YYYY` |
| `accessed` | 是 | 访问日期，`YYYY-MM-DD` |
| `note` | 否 | 备注 |

### claim

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | 是 | 同类记录内唯一 |
| `source_id` | 是 | 来源 id，必须存在 |
| `method_id` | 是 | 方法 id，必须存在 |
| `quote` | 是 | 原文或忠实转述，保留原语言 |
| `quote_kind` | 是 | `direct` 或 `paraphrase` |
| `translation` | 否 | 中文译文 |
| `locator` | 视情况 | 章节、页码或视频时间点。`direct` 必填，`paraphrase` 可选 |
| `meaning` | 是 | 归并后的共同含义 |
| `applies_when` | 是 | 适用条件 |
| `limits` | 是 | 反例或代价 |

可选字段（`author`、`published`、`note`、`translation`）缺失、为 null 或只含空白时，视为未填写。`locator` 按 `quote_kind` 的规则处理。

## 校验规则

`validate` 命令一次报告全部错误。每条错误格式为：

```
路径: 类别[记录 id].字段: 信息
```

有错误时退出码为 1。规则：

- 三类记录各自 `id` 唯一，跨文件也唯一。重复时报告后出现的记录，并给出首次出现的文件路径。
- `claim.source_id` 与 `claim.method_id` 必须指向存在的记录。
- 必填字段必须是非空字符串。枚举字段只接受上文列出的值。字段表以外的未知字段报错。
- `url` 只接受 http 或 https 链接。`accessed` 与 `published` 必须是合法日期。
- `quote_kind` 为 `direct` 时必须提供非空 `locator`。`paraphrase` 在查看输出中显示“转述”标记。
- 允许来源暂时没有主张，也允许方法没有主张。

## 命令

校验数据目录，`--data` 默认 `data`：

```
python3 -m matrix validate --data tests/fixtures/minimal
```

输出一行统计：

```
OK: 1 sources, 1 claims, 1 methods
```

查看一个方法及其主张：

```
python3 -m matrix show align-goal-before-building --data tests/fixtures/minimal
```

方法不存在时向 stderr 打印错误并退出 1。

生成 Markdown 总矩阵，默认输出到仓库根目录的 `MATRIX.md`：

```
python3 -m matrix build
```

总览表按来源类别数降序、来源数降序、`data/methods.yaml` 中的顺序排列。输出不含时间戳，重复生成结果逐字节相同。

检查 `MATRIX.md` 是否与当前数据一致，不一致或文件不存在时退出 1：

```
python3 -m matrix build --check
```

指定数据目录与输出路径：

```
python3 -m matrix build --data data --out MATRIX.md
```

## 视图（时间轴与知识图谱）

两个视图由同一份视图数据驱动，页面不内嵌矩阵数据。启动本地服务：

```
python3 -m matrix views serve --host 127.0.0.1 --port 8782 --data data
```

打开：

- `http://127.0.0.1:8782/`：入口页。
- `http://127.0.0.1:8782/timeline`：时间轴，有两个查看维度。默认「按问题场景」（累积演进阶段）：按方法显示有日期来源的累计曲线、每季新增来源、来源类别首次到达季度和阶段卡片，点击阶段卡片展开全部主张，未注明日期的来源单独列出。切换到「按来源主体」：左侧按四个来源类别列出全部来源主体并支持搜索，右侧显示所选主体的有日期来源卡片与未注明日期桶，点击来源卡片展开全部主张。可用 `?dim=entity&entity=<id>` 直接打开某个来源主体。
- `http://127.0.0.1:8782/graph`：知识图谱（星群网络）。方法枢纽在内圈，来源节点在外圈，连线粗细表示主张数；支持悬停高亮、点击查看主张、搜索、着色维度切换（来源分组、证据等级、临时场景）和场景筛选。

页面从 `/api/matrix.json` 取数；服务端每次请求都通过 `matrix/view_data.py` 重新读取 `--data` 目录，所以修改 `data/` 后刷新页面即可看到新方法、来源与主张，不需要改前端或重新构建。页面只请求本地服务，不加载外部 CDN，也没有前端构建步骤。视图数据可以用命令导出，供测试和脚本复用：

```
python3 -m matrix views export --data data --out view-data.json
```

来源主体由视图层从 `data/` 派生，不需要在数据里额外维护：`kol` 来源按 `author` 归并（缺少 `author` 时用 `org`），其他来源类别按 `org` 归并（缺少 `org` 时用 `author`）；同一归并键的来源合为一个主体，可跨来源类别。因此两个吴恩达来源、两个 Addy Osmani 来源、Meta 的两个来源、腾讯的两个来源分别合成一个主体，而 KOL Lauren Tan（组织为 Cursor）仍是个人主体。每个主体有按归并键稳定生成的 URL 安全 `id`，并带来源/主张数、覆盖方法、首末日期和有无日期来源计数；归并规则与字段见 `docs/views-architecture.md`。

临时场景是视图层的分类，不是 `data/` 字段：`matrix/scenarios.py` 按 `applies_when` 关键词规则给每条主张最多 2 个标签，没有命中的主张保持未标记，页面上标注待负责人确认。设计取舍见 `docs/views-architecture.md`。

## 新增来源

1. 打开来源 URL，确认内容与要引用的说法对得上。按内容选择 `group`、`format` 和 `evidence`。
2. 在 `data/sources/<批次>.yaml` 中新增一条来源记录，填好必填字段。`published` 未知时省略。
3. 在 `data/claims/<批次>.yaml` 中新增一条 claim 记录，填好 `source_id` 与 `method_id`。`direct` 必须抄录原文并写 `locator`；拿不到原文时用 `paraphrase`。
4. 需要新方法时，在 `data/methods.yaml` 中新增 method 记录，再在 claim 里引用它的 `id`。
5. 运行 `python3 -m matrix validate --data data`，确认退出码为 0。
6. 运行 `python3 -m matrix build`，再运行 `python3 -m matrix build --check`，确认 `MATRIX.md` 已更新且检查通过。
7. 运行 `python3 -m matrix show <方法 id> --data data`，确认主张与来源信息显示正确。

## 方法图解（diagram_kit）

`diagrams/` 下的方法图由代码生成。`diagram_kit/` 把配色、字体、间距、圆角、描边和图标尺寸收敛成一套设计令牌，按 spec 渲染 HTML 并截图，再用 Playwright 检查版式与样式。

目前只有 `verify-inside-loop` 迁移到 diagram_kit；其余六张方法图仍由 `diagrams/*.excalidraw` 源文件维护，待风格确认后再迁移。

- 设计令牌：`diagram_kit/tokens.py` 是唯一来源，定义雾蓝单色调色板（雾蓝页面底色 + 炭黑线条 + 雾蓝强调色）、DM Sans / Noto Sans SC 字体栈、8px 间距节奏、圆角、描边、图标尺寸和 1600px 画布；生成的 CSS 变量写入 `:root`，`diagram_kit/style.css` 只引用这些变量（不含原始色值）。
- 新建 spec：在 `diagram_specs/<slug>.py` 中定义 `SPEC`（页眉与统计、问题与方法、流程图布局与节点、代表原话、适用边界、页脚），结构参考 `diagram_specs/verify_inside_loop.py`。
- 构建：`python3 -m diagram_kit build diagram_specs.verify_inside_loop`，输出 `dist/diagrams/<slug>.html`，并用 1600px 宽、2x、整页截图生成 `diagrams/<slug>.png`（等待字体与网络空闲；当前 Python 没有 Playwright 时自动调用 conda 环境的浏览器 Python）。
- 检查：`python3 -m diagram_kit check diagram_specs.verify_inside_loop`（或 `python3 tools/check_diagram.py dist/diagrams/<slug>.html`），检查画布宽度、水平溢出、文字裁切、卡片/节点重叠、字体栈、调色板、圆角、边框与描边宽度、字号和间距；输出 JSON 摘要，失败时退出码非 0。
- 产物：`dist/diagrams/<slug>.html` 被 `.gitignore` 忽略；`diagrams/<slug>.png` 提交入库。

## 运行测试

在仓库根目录执行：

```
python3 -m pytest -q
```
