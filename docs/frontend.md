# Web 前端开发说明

## 技术选择

门户使用 FastAPI 服务端渲染、Jinja2、原生 JavaScript 和 CSS。它与 Python 控制平面一起打包，不需要单独的 Node 前端构建或静态站点服务。HTML 位于 `src/dsh_code_locator/templates`，浏览器资源位于 `src/dsh_code_locator/static`。

## 页面职责

首页同时提供两个产品表面：启动新 Harness Session，以及查看/进入/停止最近 Session。启动表单只选择 Mode；Repository、Revision、Environment、MCP 与 Skills 均由管理员在该 Mode 的 Bundle 中固定。用户提交后，服务端调用编排器；成功时跳转到新 Harness Web，失败时回到首页显示错误。

## 数据流

1. `portal._catalog_view` 只向浏览器投影 Mode ID、显示名称和说明。
2. Jinja2 将 Mode 渲染为单选卡片，不下发内部 Repository、Environment、MCP 或 Skill 配置。
3. `portal.js` 更新模式摘要并防止重复提交。
4. 表单提交到 `POST /sessions`；JSON 客户端使用 `POST /api/sessions`，请求体只有 `{"mode":"view"}`。
5. Python 服务端从 Catalog 解析完整 Mode Bundle，并拒绝所有额外 API 字段。

## 修改入口

- 视觉、布局、响应式：`static/portal.css`。
- 模板、语义结构、表单字段：`templates/index.html`。
- 浏览器交互：`static/portal.js`。
- 页面/API 路由和浏览器数据投影：`portal.py`。
- 目录字段和校验：`platform_config.py`。

新增用户可选模式时，只增加管理员 Catalog Mode 和对应 Harness Preset。除非产品边界明确改变，不要新增 Repository、Revision、Environment、MCP、Skill、Docker 参数或 Secret 表单字段。任何启动契约变化都必须同步修改模板、JavaScript、Pydantic `LaunchBody`、`LaunchRequest`、目录校验以及 `tests/test_platform.py`。

## UI 约定

- 使用真实目录数据，不在前端硬编码仓库、环境或能力。
- 保持键盘可操作、表单有 label、动态摘要使用 `aria-live`、提交中按钮不可重复点击。
- 无 JavaScript 时模式表单仍可提交，服务端仍只接受 Mode ID。
- 小屏保持单列；会话表格允许横向滚动。
- 不把内部路径、环境变量名、MCP URL、Token 或完整后端异常栈渲染给用户。

## 验证

运行 `python -m pytest -q`，确认模板、静态 JS 和 API 测试通过。启动本地门户后至少检查 `/healthz`、`/`、`/static/portal.css` 与 `/static/portal.js` 返回成功。涉及视觉调整时，在桌面和窄屏各检查一次，但不要把仅视觉检查当作功能测试。
