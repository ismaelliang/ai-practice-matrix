# 时间轴与知识图谱视图：数据契约与服务结构

本文记录新增两个数据驱动视图时比较的两种结构，以及选定的结构。

## 涉及的系统

- `data/` 与 `matrix/loader.py`、`matrix/model.py`、`matrix/derive.py`：唯一数据来源与既有统计口径。
- `matrix/scenarios.py`：临时场景分类法。按 `applies_when` 关键词规则给每条主张最多 2 个标签，未命中保持未标记。
- `matrix/view_data.py`：把 `Dataset` 转成一份视图数据集。方法显示名、来源重名消歧、日期精度、季度范围、首次到达、边与场景计数、来源主体都在这里生成。
- `matrix/views.py`：仅用标准库的 HTTP 服务与 `views export` 命令。
- `views/`：无构建步骤的静态 HTML、CSS、JS。页面只从 `/api/matrix.json` 取数。
- `tests/`：视图数据契约、场景规则、服务端路由与安全测试。

## 两种结构

| | A：单一导出器 + 实时 JSON 接口 + 静态页面（选定） | B：`matrix build` 预生成每视图 JSON + 生成页面 |
|---|---|---|
| 数据所有权 | `matrix/view_data.py` 生成一份契约，两个视图与 JSON 接口共用 | 每个视图各自生成 JSON，或构建时生成两份快照 |
| 刷新数据 | 每次请求 `/api/matrix.json` 时重新读取 `data/`，刷新即生效 | 必须重新运行构建命令，页面与 `data/` 可能不一致 |
| 调用方需要知道什么 | 页面只知道路由 `/api/matrix.json` 与一份契约 | 知道构建产物路径、生成顺序和每份 JSON 的差异 |
| 前端形态 | 静态 HTML/CSS/JS 读取 JSON | 生成页面或构建时注入数据 |
| 失败模式 | 数据非法时接口返回 400 JSON 错误，页面仍可打开并显示错误 | 过期快照看起来正常，难以发现 |
| 依赖 | Python 标准库 | 仍只依赖标准库，但多一个构建步骤与产物目录 |

选择 A。理由：数据集只有一个所有者；两个视图读取同一份契约；新增方法、来源或主张只需要改 `data/`，不需要改前端或重新构建；服务端在请求时实时读取，便于本地预览与测试。

## 选定的契约要点

- `meta.counts` 与 `meta.date_range` 覆盖全部数据；`quarters` 只覆盖可定位到季度的日期。
- `YYYY` 年份日期算“有日期”，但不虚构季度：`date_precision: "year"`，`quarter: null`。时间轴把它放在仅年份列表，不画进季度曲线。
- 方法显示名取方法文本第一个冒号前的内容，没有冒号时回退到 `problem`，再回退到 `id`；完整问题与方法文本仍在契约中。
- 来源显示名取 `author`（压缩合著列表与括号说明）或 `org` 作为干净的 `base_label`；重名时不追加日期、年份或 `id`，而是取规范化并截断的文章短标题 `short_title`，用 `base_label · short_title` 作为唯一 `label`。短标题在同一重名组内仍冲突时逐步加长，只有文章标题完全相同才按来源 `id` 排序追加 `(1)`、`(2)` 序号。
- 知识图谱另用顶层 `graph` 字段：`graph.sources` 按干净的作者/机构名（`base_label`）把同一作者或机构的多个来源合并为一个节点，节点携带 `label`、`groups`/`group`、`evidences`/`evidence`、`formats`/`format`、`orgs`/`org`、`titles`/`title`、`first_date`/`last_date`、`source_ids`、`source_count` 以及合并后的 `claim_ids`、`method_counts`、`scenario_counts`、`dominant_scenario`；单来源节点沿用原 `source.id`，多来源节点使用确定性 `id`。`graph.source_to_node` 给出每个原始来源到节点的映射，`graph.edges.source_method` 是合并后的节点-方法连线（`weight` 与 `claim_ids` 为成员主张之和）。原始 `sources`、`edges` 与 `claims` 不变，供时间轴与主张卡片使用。
- 临时场景规则、标签、计数在 `matrix/scenarios.py` 与契约中；前端不保存规则、场景名或任何方法/来源常量。
- 分类颜色由前端调色板按契约中维度或场景顺序分配，前端不硬编码 `ai-vendor` 等取值。

## 来源主体（`entities`）

时间轴的「按来源主体」维度读取顶层 `entities`，`methods`、`sources`、`claims` 保持原样。

- 归并键：`group` 为 `kol` 时取来源的 `author`（缺少时回退到 `org`）；`ai-vendor`、`global-company`、`china-company` 取 `org`（缺少时回退到 `author`）。同一归并键的多个来源合为一个主体，因此可以出现 `groups` 多于一个的主体；列表按 `primary_group`（`groups` 中来源类别顺序的第一个）分组。
- `id` 由归并键确定性生成：ASCII 可读前缀（归并键转小写、非字母数字折成连字符，没有 ASCII 时用 `entity`）加 SHA-1 前缀，保证 URL 安全且不是硬编码映射。`key` 保留原始归并键；`name` 去掉归并键末尾的括号别名（没有变化时保留原值），名称冲突时回退到原始 `key`。`entity_rule_note` 写入 `meta` 供页面说明。
- 字段：`id`、`key`、`name`、`groups`、`primary_group`、`orgs`（排序去重）、`source_ids`（有日期来源按时间下界与 `id` 排序，随后未注明日期来源按 `id` 排序）、`source_count`、`claim_count`、`method_counts`、`method_ids`（按方法派生顺序）、`dated_source_count`、`undated_source_count`、`year_only_source_count`、`first_date` / `last_date` 与其精度。
- 顺序：按 `primary_group` 的来源类别顺序，再按 `claim_count` 降序、`source_count` 降序、`key`、`id` 排序，完全确定。
- 年份日期仍算有日期但精度为 `year`，主体时间轴显示原年份与“仅年份”，不推测季度或具体日期；只有未注明日期来源的主体（例如单来源的 KOL 主体）`first_date` / `last_date` 为 `null`，页面明确显示未注明日期桶而不是伪造日期。

## 时间轴的维度

顶部「查看维度」在「按问题场景」（默认，累积演进阶段）和「按来源主体」之间切换；原有来源类别、方法、证据等级筛选在问题场景模式保留。页面用 URL 查询参数 `?dim=entity&entity=<id>` 恢复来源主体维度与选中主体，切回问题场景时移除这两个参数；实体搜索支持按名称、归并键、组织与来源类别匹配，无匹配时列表与主区都显示空状态。

## 知识图谱的来源分组与临时场景筛选

知识图谱的筛选完全在前端基于 `/api/matrix.json` 完成，不改后端或视图数据契约。顶部有「来源分组筛选」和「临时场景筛选」两行：来源分组是多选，选中值按数据中的分组顺序保存在 `window.__graphState.groups`；临时场景保持单选，保存在 `window.__graphState.filter`。两种筛选同时生效时取交集，只保留命中的来源、方法与来源-方法连线，方法、来源与临时场景详情中的主张和统计也按筛选后的主张集合计算。每一行的「全部」只清除本行筛选；筛选横幅、空状态和详情里的「清除筛选」会清除两行并恢复完整图谱；`Escape` 依次清除搜索、选择与全部筛选。图谱来源节点主标签显示干净的 `base_label`，同一作者/机构的多个来源合并为一个节点；节点详情标题与提示使用 `base_label`，并列出合并的来源文章；主张卡片使用 `base_label` 作为来源名并保留每篇文章的链接，场景详情来源芯片也按合并节点去重。

## 知识图谱的手机呈现（≤ 980 px）

桌面（> 980 px）的布局、鼠标悬停提示与详情侧栏保持不变。视口宽度 ≤ 980 px 时，知识图谱切换为单屏应用壳：

- **布局**：`100dvh`（`100vh` 回退）的纵向 flex 壳，无页面滚动、无横向溢出、`overscroll-behavior: none`。顶部紧凑栏不超过 56 px（标题、单行省略的计数副标题、时间轴/知识图谱导航）；中间画布占满剩余高度；底部工具栏约 56 px 加 `env(safe-area-inset-bottom)`，四个按钮为搜索、筛选（徽标显示已选来源分组数加临时场景数）、图例、全览，触控目标均不小于 44 px。
- **紧凑布局**：`computeLayout(data, { compact: true })` 返回约 420×660 的竖屏坐标框；方法枢纽在内椭圆，来源点在同心外椭圆，连线、颜色、节点大小与焦点逻辑与桌面共用。方法名按 100 单位宽折成 1–3 行并同时渲染 meta 行，枢纽高度随行数变化；确定性角度松弛让相邻枢纽不重叠，来源点松弛避开枢纽并留在坐标框内。不传 `compact` 时桌面布局与输出完全不变。
- **相机**：唯一相机状态 `{ k, x, y }` 由 `graph.js` 持有并暴露为 `window.__graphState.camera`（`x/y` 为画布中心对应的 SVG 坐标，`k` 为每 SVG 单位的 CSS 像素）。`svg` 的 `viewBox` 宽高等于画布 CSS 尺寸除以 `k`，因此始终与画布等比、1 单位映射为 `k` CSS 像素。初始 `fitK = min(画布宽 / 420, 画布高 / 660)`，居中适配整张图；`k` 限制在 `[fitK, 2.2]`，平移时任一轴至少保留四分之一视口与内容的重叠，避免图被拖丢；全览重置为 fit。维度切换、过滤等重渲染不重置相机；缩放/旋转/断点切换会重算 `fitK` 并 refit（处于 fit 或低于新 fit 时）或 clamp（已放大时）。
- **触摸交互**：紧凑模式下 SVG 设置 `touch-action: none`，用 Pointer Events 处理单指拖拽平移、双指以捏合中点为锚的缩放，以及移动阈值 8 px 的点击。点击节点选中，点击空白清除选择；拖拽和捏合不会触发选择。点击命中由布局投影决定：方法枢纽为 pill 矩形，来源点为屏幕半径至少 18 px 的圆（紧凑模式透明命中圆为 `max(r + 12, 20)` SVG 单位）。悬停提示只在桌面启用，触摸不会留下提示框。
- **来源标签**：概览（fit）隐藏全部来源标签。选中的来源始终显示标签（带白描边），并在标签所在侧、另一侧以及若干纵向偏移中挑选首个不覆盖可见方法 pill、其它来源圆点且不被详情面板遮住的位置（找不到时退回默认侧继续显示）；放大到 `k ≥ 1.35` 时按屏幕投影贪心显示标签：先处理选中来源，再按来源点到画布中心的距离排序，只显示完整落在画布内且不与已显示标签、可见方法 pill 或其它来源圆点重叠的标签，因此选中的标签优先胜出。相机、选择、搜索、过滤变化都会重算。
- **浮层**：默认不打开任何浮层。搜索在画布顶部打开面板并聚焦原输入框，实时列出匹配的方法与来源，复用 `computeMatches`；点结果后选中、关闭搜索面板并以默认展开的详情面板显示，搜索高亮与淡出保留。筛选把原有着色维度、来源分组与临时场景控件作为卡片浮层，行为与桌面一致（分组多选、场景单选、交集、各行「全部」只清本行、清除筛选、空状态、Escape）；筛选横幅浮在画布顶部不压缩画布。图例卡片包含当前维度颜色与计数、连线粗细、节点大小说明、临时场景提示以及面向触屏的「怎么读」要点（桌面默认详情里的文案保持不变），点按钮或点外面关闭。
- **详情底部面板**：选中任意方法、来源或临时场景时默认展开到顶栏下方约 6 px，覆盖画布与底部工具栏并保持顶栏可见；未选中时隐藏。面板顶部的把手栏可单指拖动（Pointer Events + `touch-action: none`，不会滚动详情内容），在两个停靠点之间跟手移动：默认展开位置与约 46dvh（上限 380 px）的半高位置；松手按最近停靠点吸附（速度可在接近中点时打破平局），点按把手在两态间切换，动画尊重 `prefers-reduced-motion`。详情内容在两个停靠点内都可正常滚动，44 px 关闭按钮在两种状态都可达；点空白或关闭按钮清除选择，面板行内选择其它节点仍生效，且每次新选择都会把面板重置为展开（已有展开状态保持展开）。展开时可见画布只剩顶栏下方很窄的一条，因此跳过选中节点的自动平移；面板处于收起（半高）状态时 `ensureSelectionVisible` 仍按半高计算可见区域并平移节点到可见处。浮层打开时详情面板让位，关闭后若仍有选中节点则恢复展开；Escape 与点空白行为保持不变。
- **状态**：`window.__graphState` 保留原有 `dim`、`query`、`selected`、`filter`、`groups`、`hovered`、`matchCount` 字段，并补充 `camera`、`fitK`、`mode`、`overlay`、`labelsShown`、`sheetDetent` 供验证读取；`window.__graphLayoutFor` 保持向后兼容。
- **验证**：`tools/verify_views.py` 在桌面检查之后用 CDP `Emulation.setDeviceMetricsOverride`（412×783、dpr 2.625、mobile）与 `Input.dispatchTouchEvent` 验证画布尺寸、可见性、字号、无重叠、标签显隐、点击/拖拽/捏合/全览、搜索/筛选/图例/详情流程、详情面板默认展开/拖动/滚动/把手切换/新选择重置/浮层让位、相机保持、横竖屏与断点切换，并把截图保存为 `docs/verification/graph-mobile*.png`（含默认展开面板 `graph-mobile-sheet-expanded.png`、放大标签与拥挤选中标签状态 `graph-mobile-selected-label.png`）。Android 模拟器（Pixel 7，1080×2400，420 dpi）上的实机截图（含默认展开详情面板 `graph-mobile-emulator-sheet-expanded.png` 与折叠态 `emulator-sheet-collapsed.png` 证据）保存为 `docs/verification/graph-mobile-emulator-*.png`，录屏不进入仓库。

## 服务端

`python3 -m matrix views serve [--host 127.0.0.1] [--port 8782] [--data data]` 使用 `http.server.ThreadingHTTPServer`，路由表固定：

- `/`、`/timeline`、`/graph`：静态页面。
- `/api/matrix.json`：每次请求实时构建，`Cache-Control: no-store`。
- `/assets/*`：只允许 `views/assets/` 下的已知扩展名文件；拒绝 `..`、编码穿越、绝对路径与 NUL。

`views export` 复用同一导出函数，供测试与脚本使用。
