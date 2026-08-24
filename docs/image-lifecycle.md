# Runtime 镜像制作、发布与 DeepSeek Harness 升级

## 1. 哪些内容进入镜像

平台使用两个镜像。

### Runtime 镜像

`Dockerfile` 从固定 commit 的完整 DeepSeek Harness 源码构建，包含：

- 编译后的 DeepSeek Harness CLI 和 Web 前端。
- Python 代码定位 MCP 与只读 Git 工具。
- 公司 Harness Profile 和 `code-locator` View Preset。
- `skills/` 下经过审核的公司 Skills，位于容器 `/opt/session-skills`。
- Runtime 入口、健康检查和非 root 运行环境。

它不包含业务仓库、真实 MCP Token、数据库凭据或 Docker Network。这些内容的变化频率和权限边界不同，不应成为镜像层。

### Platform 镜像

`Dockerfile.platform` 包含 FastAPI 门户、SQLite 清单、Git Workspace 编排以及 Docker CLI。它读取管理员 Catalog，并为用户选择的 Mode 解析完整预制 Bundle。

## 2. 哪些内容在启动时注入

- 代码：控制平面从 Mode 固定的 Git Mirror 与 Revision 创建只读 Workspace，再挂入 `/workspace`。代码提交变化不需要重建 Harness 基础镜像。
- 网络：Mode 固定 Environment，Environment 固定 Docker Networks。Network 是容器启动策略，无法安全地烘焙进镜像。
- 密钥：Environment 的宿主机 env file 在 `docker create` 时注入。真实值不进入镜像、Catalog、浏览器、SQLite或生成 Patch。
- 远端 MCP：Mode 固定 MCP 列表；每 Session Patch 只引用环境变量名。
- Skills：默认随 Runtime 镜像固化。若以后确实需要独立热更新，可将 Skill 配置为 `bundled: false` 并提供只读宿主机 `path`。

因此，用户只传 `mode=view`，但运行时仍能得到完整的代码、网络、MCP、数据库网关与 Skills。

## 3. 本地制作镜像

所有命令都在 Linux 或 WSL2 Linux shell 内运行。先确认 Docker Engine/WSL Integration 和 Compose Plugin 可用：

```bash
bash scripts/linux-doctor.sh
```

使用不可变版本标签构建：

```bash
bash scripts/linux-build-images.sh \
  --runtime-image registry.example.com/agent/dsh-runtime:2026.08.23-harness-0.1.1-rc.2 \
  --platform-image registry.example.com/agent/dsh-platform:2026.08.23
```

构建完成后先本地验证，再推送：

```bash
docker push registry.example.com/agent/dsh-runtime:2026.08.23-harness-0.1.1-rc.2
docker push registry.example.com/agent/dsh-platform:2026.08.23
```

也可以在构建命令添加 `--push`。生产配置应使用不可变版本标签或镜像 digest，不要依赖会漂移的 `latest`。

部署机从公司 Registry 拉取：

```bash
docker login registry.example.com
docker pull registry.example.com/agent/dsh-runtime:2026.08.23-harness-0.1.1-rc.2
docker pull registry.example.com/agent/dsh-platform:2026.08.23
```

如果部署环境不能访问 Registry，可以在构建机执行 `docker save`，传输归档后在部署机执行 `docker load`。镜像归档仍然不能包含 Environment env file 或其他真实密钥。

Runtime 构建会执行 `pnpm install --frozen-lockfile` 和 `pnpm run build:official`。第一次构建需要拉取 Node/Python 基础镜像并安装上游依赖，因此耗时和体积都明显高于普通 Python 服务镜像。

## 4. 部署预制 View Bundle

`config/platform.json` 中的 `modes[].repository/revision/environment/mcp_servers/skills` 定义完整 Bundle。用户门户和公开启动 API 只展示/接受 Mode ID。

将 `runtime.image` 改为刚推送的 Runtime 标签，将 Compose 的 `PLATFORM_IMAGE` 改为 Platform 标签，然后：

```bash
docker compose -f docker-compose.platform.yml pull
docker compose -f docker-compose.platform.yml up -d
```

启动 Session 前，管理员仍需准备 Mode 引用的 Git Mirror、Environment env file 和 Docker Network。它们不需要暴露给普通用户。

## 5. DeepSeek Harness 上游升级

不要在生产部署时直接 `git pull` 或使用未固定的上游分支。每次升级建立一个候选版本：

```bash
.venv/bin/python -m dsh_code_locator.image_cli update-harness --ref dsh-vX.Y.Z
```

这个命令会：

1. 拒绝覆盖 vendored Harness 中未提交的源码修改。
2. 从官方 origin 获取 tag。
3. 将嵌套 checkout 切到指定 tag/commit 的 detached HEAD。
4. 更新 `vendor/deepseek-harness.commit`。

随后执行候选 Runtime 镜像构建；Docker builder stage 会安装锁定依赖并执行官方完整构建。若 Linux 宿主机已经安装 Node/Corepack，可给升级命令增加 `--source-build`，在构建镜像前额外执行一次宿主机源码构建。

随后人工完成：

1. 阅读该版本 Release Notes 和 Profile/MCP/Web 相关变更。
2. 比较旧 pin 到新 pin 的源码差异，重点复核 Cordis patch 行 ID、配置 schema、CLI 参数和 Agent Preset 组合。
3. 运行 Python 全套测试与 Harness Profile `config dump`。
4. 用新标签构建候选 Runtime/Platform 镜像。
5. 在非生产 Environment 启动一个 View Session，验证 Web、多轮会话、代码 MCP、远端 MCP、Skills、网络和只读边界。
6. 推送不可变标签，更新 `platform.json`，再滚动替换平台。
7. 保留上一版镜像标签和 Catalog，出现问题时将 `runtime.image` 切回旧标签并重启新 Session。

也可以使用端到端 Linux 包装器：

```bash
bash scripts/linux-upgrade-harness.sh \
  dsh-vX.Y.Z \
  registry.example.com/agent/dsh-runtime:<candidate-tag> \
  registry.example.com/agent/dsh-platform:<candidate-tag>
```

不要覆盖正在运行的 Session 容器。旧 Session 继续使用创建时的旧镜像；新 Session 使用更新后的 `runtime.image`。确认迁移完成后再按保留策略清理旧镜像。

## 6. CI 建议

CI 应按“源码 pin → 上游构建 → Python 测试 → 镜像构建 → 镜像扫描 → 候选环境冒烟 → 推送/签名”的顺序执行。发布记录至少保存 Harness commit、平台源码 commit、两个镜像 digest、测试结果和回滚标签。
