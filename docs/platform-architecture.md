# 平台架构说明

## 组件

### Launch Portal

FastAPI 同时提供 HTML 门户和 JSON API。门户只展示 Mode ID、名称和说明；启动请求只有 Mode ID。Repository、Revision、Environment、MCP、Skill、Docker、网络、Volume、MCP URL 或 Secret 都不能由用户提交。

### Catalog

`config/platform.json` 是管理员控制面。Mode 是完整启动 Bundle，固定引用 Repository、Revision、Environment、MCP 和 Skill。服务启动时完整校验引用、能力上限、路径形式、环境变量名、Docker Network 名称和只读模式；错误配置会阻止启动。

### Workspace Manager

每次启动先更新目标 Git Mirror，再使用 `--reference-if-able --dissociate` 创建自包含 Workspace。Container 只需挂载一个 Workspace，`.git` 不会引用宿主机不可见的 Mirror Objects。

### Session Orchestrator

Docker Adapter 使用 `docker create`，连接所有管理员批准的 Network 后再 `docker start`。这避免 Harness 在额外 Network 尚未连接时初始化远端 MCP。Adapter 等待 Container Health Check，再记录发布端口。

### Harness Runtime

Runtime 从固定 commit 的完整 DeepSeek Harness 源码构建。公司 Profile 提供 Harness Web 和 Python Code Search MCP；View Agent Preset 只组合 Persona、Compaction、Ask User 和 Skill Loader。审核后的公司 Skills 固化到 `/opt/session-skills`；额外 MCP 使用每 Session 生成的 Cordis Patch 插入。

### Session Store

SQLite 保存 Session ID、Repository、Revision、Commit、Mode、Environment、Container、URL、Capabilities、状态和错误摘要。它不保存模型 Key、MCP Token 或数据库凭据。

## 启动序列

```text
User            Portal           Workspace        Docker          Harness
 │ POST mode=view │                  │               │               │
 ├───────────────►│ resolve bundle   │               │               │
 │                ├─────────────────►│ mirror update │               │
 │                │                  │ clone/checkout│               │
 │                │◄─────────────────┤ commit        │               │
 │                │ generate patch   │               │               │
 │                ├─────────────────────────────────►│ create        │
 │                ├─────────────────────────────────►│ networks      │
 │                ├─────────────────────────────────►│ start         │
 │                │                                  ├──────────────►│ boot profile
 │                │                                  │◄──────────────┤ healthy
 │◄───────────────┤ Harness URL                      │               │
```

## 凭据与网络边界

环境文件由管理员写入宿主机并以 `--env-file` 注入 Runtime。Portal 返回的 Catalog 不包含环境文件路径、URL 环境变量值或 Header 值。生成 Patch 只引用环境变量名。

Docker Network 只来自 Environment Catalog。即使用户知道其他 Network 名称，也没有请求字段可以把它传给 Adapter。

数据库连接应终止在专用 MCP Gateway。Gateway 使用只读数据库身份、限制 Tool Catalog、实施查询超时和结果上限，并记录数据库侧审计日志。Harness Runtime 不获得通用数据库客户端或任意 Shell。

## 信任划分

Control Plane 是高权限 Linux 管理面：它通过 `/var/run/docker.sock` 访问 Docker，而 Docker Socket 等价于宿主机管理能力，因此它只应对受认证的内部入口开放。Harness Runtime 是低权限 Linux 执行面：每个 Session 独立、非 root、无 Socket、无宿主凭据、代码只读。

## 扩展方向

保留 `PlatformOrchestrator.launch/stop` 语义即可增加 Kubernetes Adapter：Workspace 变成 PVC，Environment 变成 Namespace、NetworkPolicy 与 Secret 引用，Runtime Container 变成一 Session 一 Pod。Portal、Catalog、MCP Patch 和用户流程无需重写。
