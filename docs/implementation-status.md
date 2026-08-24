# 实施状态与后续交接

> 状态日期：2026-08-23  
> 目标运行环境：Linux 或 WSL2 Linux  
> 当前结论：平台 PoC 工程已经实现并通过本机可执行的自动化检查，但当前 Windows 主机上的 WSL2 发行版和 Docker Linux daemon 尚未连通，因此还没有完成真实镜像构建、平台启动和端到端 Session 验收。

## 1. 项目目标

本工程是一个团队内部使用的 DeepSeek Harness 代码定位平台，不是单独提供一个 MCP Server。

最终用户只在 Web 门户选择 `View` 模式。Repository、Revision、Environment、Docker Network、MCP Servers、Skills、Runtime Image 和凭据全部由管理员预制。Python Control Plane 根据 Mode Bundle 创建只读 Workspace，随后启动一个隔离的 DeepSeek Harness Web Runtime。

## 2. 当前完成度

| 范围 | 状态 | 说明 |
| --- | --- | --- |
| 平台 PoC 代码 | 已完成 | Python Control Plane、门户、Session 编排、Workspace、MCP、配置校验均已实现 |
| View 用户流程 | 已完成 | 用户只能提交 `mode=view`，不能覆盖任何管理员启动参数 |
| Linux/WSL2 改造 | 已完成 | 自研代码、路径、Docker Socket、Compose、脚本和文档均采用 Linux 语义 |
| DeepSeek Harness 源码集成 | 已完成 | 完整上游源码已 vendored 并固定到指定 commit |
| 自动化测试 | 已通过 | Pytest、unittest、compileall、pip check、Bash 语法和 LF 检查通过 |
| WSL2 发行版 | 未完成 | 当前主机尚未安装和初始化 Ubuntu 发行版 |
| Docker Linux daemon 联通 | 未完成 | Docker Desktop 进程存在，但当前环境尚不能执行有效的 `docker info` |
| Runtime/Platform 实际镜像构建 | 未执行 | 必须在可用的 Linux/WSL2 Docker daemon 中执行 |
| Web 门户与 Session 端到端验收 | 未执行 | 依赖镜像、真实 Git Mirror、环境文件和远端 MCP |
| 生产入口与认证 | 未实施 | PoC 默认只监听 `127.0.0.1:8090`，需接入公司反向代理和认证 |

工程实现已经完成；剩余工作主要是宿主环境、管理员配置和真实部署联调。不能在 Docker daemon 尚未连接时声称镜像构建或部署已经通过。

## 3. 已完成的工程内容

### 3.1 Web 门户与 API

- FastAPI 提供门户、Catalog、Session 清单、Session 创建和删除接口。
- 页面当前只展示 `View` 模式。
- 创建请求只能是：

  ```json
  {
    "mode": "view"
  }
  ```

- API 拒绝额外字段，用户不能提交 Repository、Revision、Image、Command、Mount、Network、Environment、MCP、Skill 或 Secret。
- 前端包含启动摘要、重复提交保护、错误展示、响应式布局和无 JavaScript 降级。

相关代码：

- `src/dsh_code_locator/portal.py`
- `src/dsh_code_locator/templates/index.html`
- `src/dsh_code_locator/static/`

### 3.2 管理员 Mode Bundle

- `config/platform.json` 是管理员拥有的能力目录。
- `View` 模式固定绑定 Repository、Revision、Environment、MCP Servers 和 Skills。
- Catalog 加载时校验引用关系、只读属性、路径、Docker Network 名称及环境变量名称。
- 环境文件保存实际 Secret；Catalog、浏览器和 SQLite 不保存 Secret 值。

样例配置：

- `config/platform.example.json`
- `config/environments/integration.env.example`

### 3.3 Workspace 与 Session 编排

- 每个 Session 从管理员 Git Mirror 创建自包含 Workspace。
- Workspace 固定到 Mode Bundle 指定的 revision/commit。
- Runtime 以只读方式挂载 `/workspace`。
- Control Plane 先创建 Container、连接管理员批准的 Network，再启动 Runtime。
- Session 状态写入 SQLite，但不写入模型 Key、MCP Token 或数据库凭据。

相关代码：

- `src/dsh_code_locator/platform_orchestrator.py`
- `src/dsh_code_locator/session_cli.py`
- `src/dsh_code_locator/session_store.py`
- `src/dsh_code_locator/runtime_patch.py`

### 3.4 只读代码定位 MCP

Python MCP 已提供代码读取、文件定位、文本搜索、符号/引用定位和 Git 历史分析能力。它不接受原始 Shell 命令，并执行 Workspace containment 和 Git 参数校验。

View Runtime 不装配 Bash、文件编辑、Workflow、Subagent、Web Search 或通用 SQL Tool。数据库访问必须终止在管理员维护的只读 MCP Gateway。

相关代码：

- `src/dsh_code_locator/mcp_server.py`
- `src/dsh_code_locator/locator.py`
- `harness/agent-presets/code-locator/`

### 3.5 DeepSeek Harness 完整源码

- 完整上游源码位于 `vendor/deepseek-harness/`。
- 固定文件为 `vendor/deepseek-harness.commit`。
- 当前固定版本为 `dsh-v0.1.1-rc.2`。
- 当前 commit 为 `b150a551b8d465e31e418e1b2eaf5e79bbb7d28e`。
- 检查时 vendored Git 工作区为 clean，pin 与实际 HEAD 一致。
- Runtime Docker builder 执行 `pnpm install --frozen-lockfile` 和官方完整构建。

上游源码仍保留其官方跨平台包，包括未被 View 模式启用的 PowerShell 相关包。这是为了保持上游源码完整和可升级；平台自研执行路径仍然只支持 Linux/WSL2。

### 3.6 Docker 镜像与隔离

- `Dockerfile` 构建 DeepSeek Harness Runtime。
- `Dockerfile.platform` 构建 Python Control Plane。
- `docker-compose.platform.yml` 部署 Control Plane。
- Docker Socket 只挂载给受信任的 Control Plane，绝不挂载给 Session Runtime。
- Runtime 使用非 root 用户、只读根文件系统、只读 Workspace、受限 tmpfs、`cap-drop ALL` 和 `no-new-privileges`。
- Runtime 镜像内置公司 Profile、View Preset、Python Code Search MCP 和审核后的 Skills。
- 镜像不包含业务 Repository、真实 Secret 或运行环境网络。

### 3.7 Linux/WSL2 运维入口

已提供以下 Linux Bash 脚本：

| 脚本 | 用途 |
| --- | --- |
| `scripts/linux-doctor.sh` | 检查 Linux、Python、Git、Docker、Compose、daemon 和配置 |
| `scripts/linux-bootstrap.sh` | 创建数据目录、venv、示例配置和 Docker Network |
| `scripts/linux-build-images.sh` | 构建 Runtime 与 Platform 镜像 |
| `scripts/linux-validate.sh` | 执行测试、静态检查、pin 校验，并可选择构建镜像 |
| `scripts/linux-deploy.sh` | 使用预构建镜像启动平台 |
| `scripts/linux-upgrade-harness.sh` | 更新 Harness pin、验证并构建候选镜像 |

Python CLI、Portal 和 Session Runtime 的入口会拒绝 Windows 原生执行。`.gitattributes` 已要求 Shell、Python、Dockerfile、Markdown、JSON、TOML 和 YAML 使用 LF。

## 4. 已完成的验证

当前主机上已经完成以下不依赖 Linux Docker daemon 的检查：

| 检查 | 结果 |
| --- | --- |
| `pytest -q` | 20 passed |
| `unittest discover -s tests -v` | 8 passed |
| `python -m compileall -q src tests` | 通过 |
| `python -m pip check` | 通过，无损坏依赖 |
| Bash `-n` 语法检查 | 通过 |
| Linux 脚本 LF 检查 | 通过 |
| Harness pin 与 Git HEAD | 一致 |
| Vendored Harness Git 状态 | clean |

以上检查证明 Python 行为、API 契约、配置约束、代码/Git MCP、Workspace 编排参数和文档契约通过测试，但不能替代真实 Docker build 和 Runtime 启动验收。

## 5. 当前主机连接状态

截至本文状态日期，当前 Windows 主机的实际情况是：

- `wsl.exe` 已存在，默认 WSL 版本已设置为 2。
- `wsl --list --verbose` 尚未列出已安装的 Linux 发行版。
- WSL2 尚未进入可运行 Ubuntu 的状态；重启后还需再次确认虚拟机平台和硬件虚拟化状态。
- Docker Desktop 相关进程正在运行。
- 当前终端的 `PATH` 中没有可用的 `docker` CLI。
- 还没有成功执行 `docker info`，因此不能认为 Docker Linux daemon 已连接。
- 还没有在 WSL2 中执行 `scripts/linux-validate.sh --build-images`。

结论：**当前没有完成 WSL2/Docker 连接，也没有完成平台部署。**

## 6. 还需要完成的工作

### P0：让 WSL2 和 Docker 可用

1. 重启 Windows，使已经启用的 WSL/Virtual Machine Platform 组件生效。
2. 在 Windows 管理员终端安装 Ubuntu：

   ```text
   wsl --install -d Ubuntu-24.04
   ```

3. 启动 Ubuntu，完成 Linux 用户名和密码初始化。
4. 如果状态仍提示 WSL2 不可用，确认 BIOS/UEFI 硬件虚拟化已开启，并再次检查 Windows 的 Virtual Machine Platform 功能。
5. Docker 选择一种运行方式：
   - Docker Desktop：在 Settings → Resources → WSL Integration 中启用 Ubuntu-24.04。
   - Docker Engine：完全安装在 WSL2 Ubuntu 内。
6. 不要同时启动两套 Docker daemon。
7. 在 Ubuntu 中确认以下命令全部成功：

   ```bash
   uname -s
   docker version
   docker compose version
   docker info
   ```

`uname -s` 必须输出 `Linux`，`docker version` 必须同时显示 Client 和 Server。

### P0：把工程放进 WSL ext4

不要直接在 `/mnt/e/02code` 执行大型 Harness 构建。推荐复制到 WSL 自己的文件系统，并跳过 Windows 生成内容：

```bash
mkdir -p ~/src/dsh-platform
rsync -a \
  --exclude='.venv/' \
  --exclude='.npm-cache/' \
  --exclude='.pytest_cache/' \
  --exclude='node_modules/' \
  --exclude='__pycache__/' \
  /mnt/e/02code/ ~/src/dsh-platform/
cd ~/src/dsh-platform
chmod +x scripts/*.sh ./*.sh
```

复制时必须保留 `vendor/deepseek-harness/.git`，后续 Harness pin 更新依赖这个嵌套 Git 仓库。

### P0：补齐管理员配置

在 WSL2 开发验证环境中：

```bash
cd ~/src/dsh-platform
export DATA_ROOT="$HOME/.local/share/dsh-platform"
bash scripts/linux-bootstrap.sh
```

随后必须完成：

1. 编辑 `config/platform.json`，将示例 Repository、revision、public host 和资源限制替换为实际值。
2. 编辑 `$DATA_ROOT/dsh-environments/integration.env`，填入真实模型和远端 MCP 配置。
3. 环境文件权限保持 `0600`，不得提交到源码仓库或镜像。
4. 创建实际 Git Mirror：

   ```bash
   git clone --mirror \
     <repository-url> \
     "$DATA_ROOT/git-mirrors/payment.git"
   ```

5. 确认远端 MCP Gateway、只读数据库身份、网络 ACL、Tool Catalog、超时和结果上限已由管理员配置。
6. 如果 `DATA_ROOT` 不是 `/data`，把它写入根目录 `.env`。

### P0：真实构建与部署

在 WSL2 Ubuntu 中执行：

```bash
cd ~/src/dsh-platform
export DATA_ROOT="$HOME/.local/share/dsh-platform"

bash scripts/linux-doctor.sh
bash scripts/linux-validate.sh --build-images
bash scripts/linux-deploy.sh
```

该步骤会实际构建 Runtime 和 Platform 镜像。只有完整命令成功后，才能把 Docker 镜像构建标记为通过。

### P0：端到端验收

部署后执行：

```bash
curl --fail http://127.0.0.1:8090/healthz
curl --fail http://127.0.0.1:8090/api/catalog
docker compose -f docker-compose.platform.yml ps
docker ps --filter name=dsh-
```

然后在浏览器完成一次真实流程：

1. 门户只能选择 `View`。
2. 点击启动后成功创建独立 Runtime。
3. Harness Web 可以进行多轮对话。
4. 可以读取固定 revision 的代码并调用 Python Code Search MCP。
5. 可以加载镜像内置 Skill。
6. 可以连接管理员预制的远端 MCP。
7. 数据库 MCP 只能执行批准的只读操作。
8. Runtime 不能使用 Shell、编辑 Workspace、访问 Docker Socket 或读取宿主 Secret。
9. 停止 Session 后 Container 状态和 SQLite Inventory 一致。

### P1：团队内部正式入口

PoC 默认绑定 `127.0.0.1:8090`。团队使用前仍需：

- 使用公司反向代理暴露门户。
- 增加身份认证、TLS 和访问日志。
- 限制 Control Plane 网络入口，不直接暴露 Docker 管理能力。
- 根据公司策略补充日志保留、镜像扫描、备份和告警。

当前平台没有内置多租户、RBAC、配额、队列或 Kubernetes Controller，这些不属于本次 PoC 已完成功能。

## 7. 完成验收标准

以下项目全部满足后，才能把本轮部署标记为真正完成：

- WSL2 Ubuntu 可以正常启动，工程位于 WSL ext4 文件系统。
- `docker info` 和 `docker compose version` 在 Ubuntu 中成功。
- `bash scripts/linux-validate.sh --build-images` 完整通过。
- Runtime 和 Platform 两个镜像存在，并且 Harness revision label 与 pin 一致。
- `bash scripts/linux-deploy.sh` 成功，Portal health check 通过。
- 从门户启动一个真实 View Session，Harness Web healthy。
- 代码 MCP、预制 MCP 和 Skill 均通过实际调用验证。
- 用户请求无法注入额外字段或改变管理员 Bundle。
- Workspace、数据库、凭据和 Docker Socket 的只读/隔离边界通过人工复核。
- 日志、SQLite、生成 Cordis patch 和镜像中没有 Secret 值。

## 8. Harness 后续升级方式

在 Linux/WSL2 中运行：

```bash
bash scripts/linux-upgrade-harness.sh \
  <upstream-ref> \
  <candidate-runtime-image> \
  <candidate-platform-image>
```

升级流程会更新 vendored checkout 和 `vendor/deepseek-harness.commit`，运行验证并构建候选镜像。候选镜像完成端到端验收后再推送和切换生产标签；不要直接覆盖当前稳定标签。详细流程见 `docs/image-lifecycle.md`。

## 9. 后续 Agent 接手顺序

后续 Agent 应按以下顺序继续：

1. 阅读根目录 `AGENTS.md`。
2. 阅读 `README.md`、`docs/platform-architecture.md` 和 `docs/linux-deployment.md`。
3. 先完成第 6 节 P0 环境和端到端验收，不要重复实现已经通过测试的功能。
4. 修改某个目录前读取该目录最近的 `AGENTS.md`。
5. 涉及 Harness 时同时读取 `vendor/AGENTS.md` 和上游 `vendor/deepseek-harness/AGENTS.md`。
6. 保持 Portal 只能提交 Mode ID、Runtime 无 Docker Socket、数据库只经只读 MCP Gateway 等架构约束。
7. 每次状态变化后更新本文的状态日期、验证结果和未完成项。

## 10. 相关文档

- `README.md`：项目、部署和日常操作入口。
- `docs/platform-architecture.md`：组件、生命周期和信任边界。
- `docs/linux-deployment.md`：Linux/WSL2 权威部署步骤。
- `docs/frontend.md`：门户 DOM/API 契约和扩展说明。
- `docs/image-lifecycle.md`：镜像构建、推送、Harness 升级和回滚。

