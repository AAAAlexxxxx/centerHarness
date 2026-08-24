# DeepSeek Harness Workspace Platform

这是一个可自行部署的团队级代码分析服务，而不只是一个 MCP Server。用户打开平台 Web，只选择 View 模式；该模式预先绑定代码仓库与版本、远端环境、Docker Network、MCP 和 Skills。平台自动创建 Git Workspace、启动独立 DeepSeek Harness Container，并返回可直接多轮对话的 Harness Web。

项目自定义逻辑全部使用 Python。DeepSeek Harness 使用工程内固定的官方完整源码构建，不依赖运行时下载 npm 包。当前源码固定为 `dsh-v0.1.1-rc.2`、commit `b150a551b8d465e31e418e1b2eaf5e79bbb7d28e`；上游源码和构建说明位于 [`vendor/deepseek-harness`](vendor/deepseek-harness)。

正式运行环境仅支持 Linux 和 WSL2 Linux。Docker、Compose、路径、权限、Unix Socket、脚本和部署说明全部以 Linux 语义为准；不支持 Windows 原生 Python 或 Windows Container。WSL2 与生产 Linux 的完整步骤见 [Linux/WSL2 运行手册](docs/linux-deployment.md)。

## 用户体验

```text
平台 Web
  ↓
选择 View
  ↓
Python Control Plane
  ├── 解析管理员预制 Bundle
  ├── 更新固定的 Git Mirror / Revision
  ├── 创建自包含只读 Workspace
  ├── 生成不含密钥的 Harness MCP Patch
  └── 创建并启动独立 Container
  ↓
DeepSeek Harness Web
  ├── 多轮 Chat / Context
  ├── Python Code Search MCP
  ├── Git 只读分析
  ├── 预制的远端 MCP
  └── 镜像内置的 Skills
```

View Runtime 不提供 Shell、文件编辑或写操作。代码检索工具包括 `read_file`、`list_directory`、`find_file`、`grep_code`、`search_text`、`find_symbol`、`find_method`、`find_references`、`find_implementations`、`git_log`、`git_show`、`git_diff` 和 `git_blame`。

## 工程结构

```text
.
├── src/dsh_code_locator/
│   ├── portal.py                 # FastAPI 门户与 API
│   ├── platform_config.py        # 管理员目录校验
│   ├── platform_orchestrator.py  # Workspace/Container 编排
│   ├── session_store.py          # SQLite 会话清单
│   ├── runtime_patch.py          # 动态 MCP Cordis patch
│   ├── mcp_server.py             # Python Code Search MCP
│   ├── locator.py                # 代码和 Git 只读能力
│   ├── entrypoint.py             # Harness Runtime 入口
│   ├── image_cli.py              # 镜像构建/推送与上游升级
│   ├── templates/index.html      # 服务端渲染门户
│   └── static/                   # 门户 CSS 与浏览器交互 JS
├── harness/                      # 公司 Profile 与 View Agent Preset
├── config/                       # 平台目录和环境文件样例
├── skills/                       # 公司 Skill 样例
├── scripts/linux-*.sh            # Linux 初始化、验证、构建、部署、升级
├── vendor/deepseek-harness/      # 完整官方 Harness 源码
├── Dockerfile                    # 从 vendored source 构建 Runtime
├── Dockerfile.platform           # Python Control Plane 镜像
└── docker-compose.platform.yml   # 单节点平台部署示例
```

更详细的组件和信任边界见 [平台架构说明](docs/platform-architecture.md)。从零开始部署或在 WSL2 验证时，先按 [Linux/WSL2 运行手册](docs/linux-deployment.md) 操作。

当前已经完成的内容、主机连接状态、剩余部署工作与交接验收清单见 [实施状态与后续交接](docs/implementation-status.md)。

## 后续 Agent 如何继续开发

根目录和每个项目自有源码目录都包含 `AGENTS.md`，说明该目录的职责、不可破坏的安全边界、扩展入口和验证方式。后续 Agent 应先阅读根目录 [`AGENTS.md`](AGENTS.md)，再阅读目标文件所在目录及其父目录中的说明。

前端采用 FastAPI + Jinja2 + 原生 JavaScript/CSS，只提交 Mode ID，具备启动摘要、重复提交保护、响应式布局和无 JavaScript 服务端降级。前端数据流与修改清单见 [Web 前端开发说明](docs/frontend.md)。镜像制作、推送、内容边界和 Harness 升级见 [Runtime 镜像生命周期](docs/image-lifecycle.md)。

以下目录是生成内容，不要求也不允许 Agent 直接补充：`.venv`、`.npm-cache`、`.pytest_cache`、`__pycache__`、`*.egg-info`、上游构建生成的 `node_modules/lib/dist`。`vendor/deepseek-harness` 使用上游自带的分层 `AGENTS.md`，公司修改边界由 [`vendor/AGENTS.md`](vendor/AGENTS.md) 补充。

## 1. 准备宿主机

需要 Linux、Docker Engine、Docker Compose Plugin、Python 3.11+、Git，以及足够空间保存 Mirror、Workspace 和 Session 数据。WSL2 中应把工程放在 `~/src/...` 等 Linux ext4 路径，不要从 `/mnt/c` 或 `/mnt/e` 执行大型 Harness 构建。

```bash
sudo mkdir -p \
  /data/git-mirrors \
  /data/workspaces \
  /data/dsh-sessions \
  /data/dsh-environments

sudo chown -R "$USER" /data/git-mirrors /data/workspaces /data/dsh-sessions
```

准备 Git Mirror：

```bash
git clone --mirror \
  https://git.example.com/team/payment.git \
  /data/git-mirrors/payment.git
```

如果某个环境需要专用 Docker Network，先由管理员创建：

```bash
docker network create company-integration
```

Control Plane 只允许选择配置文件中存在的 Network 名称，用户请求不能直接传入 Docker Network、Volume、环境变量、命令或镜像名称。

也可以让 Linux 初始化脚本创建目录、Python venv、示例配置和 Docker Network：

```bash
export DATA_ROOT=/data
bash scripts/linux-bootstrap.sh
```

## 2. 配置环境与能力目录

复制样例：

```bash
cp config/platform.example.json config/platform.json
cp config/environments/integration.env.example /data/dsh-environments/integration.env
chmod 600 /data/dsh-environments/integration.env
```

编辑 `config/platform.json`：

- `repositories`：管理员批准的 Mirror 与默认版本。
- `modes`：用户能看到的模式，以及该模式固定的 Repository、Revision、Environment、MCP 与 Skills Bundle。
- `environments`：管理员维护的环境文件、Docker Networks、MCP 和 Skills 上限。
- `mcp_servers`：远端 Streamable HTTP MCP 的 URL 环境变量及 Header 环境变量名称。
- `skills`：默认使用 `bundled: true`，由 Runtime 镜像内置；也支持管理员配置外部只读 Skill 目录。
- `runtime`：Runtime 镜像、数据目录、发布地址和资源限制。

环境文件保存实际值：

```dotenv
MODEL_BASE_URL=http://litellm:4000/v1
MODEL_API_KEY=replace-me
MODEL_NAME=deepseek-v4-flash

MEMORY_MCP_URL=http://memory-mcp:3000/mcp
MEMORY_MCP_AUTHORIZATION=Bearer replace-me

DATABASE_MCP_URL=http://database-mcp:3000/mcp
DATABASE_MCP_AUTHORIZATION=Bearer replace-me
```

浏览器和平台 SQLite 中都不会保存这些值。每个 Session 生成的 Cordis Patch 只包含 `process.env.DATABASE_MCP_URL` 这类变量引用。

数据库应通过只读 MCP Gateway 提供，不要把数据库账号交给模型或通用 Shell。数据库用户、MCP Tool Catalog 和网络 ACL 都必须由管理员限制为只读；“View”名称本身不是数据库权限控制。

## 3. 从完整 Harness 源码构建 Runtime

```bash
docker build \
  -t company/dsh-code-locator:v0.3.0 \
  .
```

Dockerfile 会执行：

```text
pnpm install --frozen-lockfile
pnpm run build:official
```

然后将编译后的 Harness 源码树、Web 前端、公司 Profile、View Preset、Python MCP 和审核后的公司 Skills 放入 Runtime 镜像。镜像不包含业务 Repository、真实密钥或 Docker Network；这些由预制 Mode 在启动时安全注入。

推荐使用 Linux 包装器一次构建 Runtime 和 Platform：

```bash
bash scripts/linux-doctor.sh
bash scripts/linux-build-images.sh \
  --runtime-image company/dsh-code-locator:v0.3.0 \
  --platform-image company/dsh-code-locator-platform:v0.3.0
```

镜像 builder stage 已执行官方完整构建。只有在宿主机也安装了 Node/Corepack，并且需要额外源码验证时，才运行：

```bash
cd vendor/deepseek-harness
corepack pnpm install --frozen-lockfile
corepack pnpm run build:official
```

## 4. 启动平台 Web

```bash
docker compose -f docker-compose.platform.yml up --build -d
```

生产或预构建镜像部署推荐：

```bash
export DATA_ROOT=/data
bash scripts/linux-deploy.sh
```

默认只监听宿主机环回地址：

```text
http://127.0.0.1:8090
```

远端团队访问时，应通过公司已有的带身份认证的反向代理暴露该地址。不要直接把 Control Plane API 暴露到公网；第一版没有内置用户、租户或 RBAC。

页面中只选择 View，然后点击“启动 DeepSeek Harness”。请求成功后会跳转到该 Session 的 Harness Web。浏览器不能覆盖代码、版本、环境、网络、MCP、Skills 或密钥。

## 5. Control Plane API

```text
GET    /healthz
GET    /api/catalog
GET    /api/sessions
POST   /api/sessions
DELETE /api/sessions/{session_id}?remove_workspace=false
```

启动请求示例：

```json
{
  "mode": "view"
}
```

API 拒绝任何额外字段。完整启动参数只能从管理员 Catalog 的 Mode Bundle 解析。

## 6. 单个 Runtime 的安全属性

- 非 root 用户运行 Harness。
- `/workspace` 使用只读 bind mount；默认 Skills 已只读固化在镜像层。
- Container 根文件系统只读。
- `/tmp` 与 `$DSH_HOME` 使用容量受限的 `tmpfs`。
- `cap-drop ALL` 与 `no-new-privileges`。
- View Preset 不挂载 Bash、编辑、子代理、工作流或 Web Search Tool。
- Python MCP 不接受原始命令，路径经过 workspace containment，Git 参数使用 argv 且拒绝 option 注入。
- Runtime 不挂载 Docker Socket、SSH Key、Host Root 或平台数据库。

Control Plane 是受信任的管理组件，因为 Docker 模式需要访问 Docker Socket。Compose 示例把 Socket 只挂给 Control Plane，绝不挂给 Harness Runtime。生产环境可把同一编排接口替换为受限 Docker API Proxy 或 Kubernetes Adapter。

## 7. Python 本地开发和测试

需要 Python 3.11+、Git 和 ripgrep：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[test]"
bash scripts/linux-validate.sh
```

直接运行门户：

```bash
export PLATFORM_CONFIG=/absolute/path/config/platform.json
export PLATFORM_DATABASE=/data/dsh-sessions/platform.sqlite3
dsh-code-locator-platform
```

测试覆盖：代码/Git 工具、路径逃逸与 Git option 注入、真实 MCP Client 调用、Mirror 到自包含 Workspace、Mode Bundle、API 额外字段拒绝、无密钥 Runtime Patch、Docker 参数编排、镜像命令、SQLite 清单和门户 API。

## 8. 兼容的单 Session 命令

原来的 CLI 和 Shell 包装器仍保留，可在不启动平台时单独验证 Runtime：

```bash
dsh-code-locator create-workspace payment main session-001
dsh-code-locator run-session session-001
dsh-code-locator stop-session session-001
dsh-code-locator remove-workspace session-001
```

也可以使用 `./create-workspace.sh`、`./run-session.sh`、`./stop-session.sh` 和 `./remove-workspace.sh`。

## 当前边界

这是可部署的单节点团队服务骨架，不是完整多租户平台。当前没有内置登录、RBAC、配额、审计日志、队列或 Kubernetes Controller；SQLite 只保存 Session Inventory，Harness 自己保存对话 Session。并发创建由单个 Control Plane 进程负责，未来迁移到 Kubernetes 时保留目录与 API，替换 Container Orchestrator 即可。

DeepSeek Harness 的 Profile、Web 和 MCP 组合机制以官方源码为准：[CLI/Profile 文档](https://github.com/deepseek-ai/deepseek-harness/blob/master/apps/cli/README.md)、[架构文档](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/architecture.md)、[MCP Client 文档](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.md)。
