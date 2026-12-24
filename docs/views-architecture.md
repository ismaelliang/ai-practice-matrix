# 时间轴与知识图谱视图：数据契约与服务结构

本文记录新增两个数据驱动视图时比较的两种结构，以及选定的结构。

## 涉及的系统

- `data/` 与 `matrix/loader.py`、`matrix/model.py`、`matrix/derive.py`：唯一数据来源与既有统计口径。
- `matrix/scenarios.py`：临时场景分类法。按 `applies_when` 关键词规则给每条主张最多 2 个标签，未命中保持未标记。
- `matrix/view_data.py`：把 `Dataset` 转成一份视图数据集。方法显示名、来源重名消歧、日期精度、季度范围、首次到达、边与场景计数都在这里生成。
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
- 来源显示名取 `author`（压缩合著列表与括号说明）或 `org`；重名时追加年月后缀，仍冲突时追加完整日期或 `id`。
- 临时场景规则、标签、计数在 `matrix/scenarios.py` 与契约中；前端不保存规则、场景名或任何方法/来源常量。
- 分类颜色由前端调色板按契约中维度或场景顺序分配，前端不硬编码 `ai-vendor` 等取值。

## 服务端

`python3 -m matrix views serve [--host 127.0.0.1] [--port 8782] [--data data]` 使用 `http.server.ThreadingHTTPServer`，路由表固定：

- `/`、`/timeline`、`/graph`：静态页面。
- `/api/matrix.json`：每次请求实时构建，`Cache-Control: no-store`。
- `/assets/*`：只允许 `views/assets/` 下的已知扩展名文件；拒绝 `..`、编码穿越、绝对路径与 NUL。

`views export` 复用同一导出函数，供测试与脚本使用。
