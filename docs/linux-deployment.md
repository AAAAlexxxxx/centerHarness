# Linux 与 WSL2 运行手册

## 支持边界

平台正式支持 Linux x86_64/arm64 与 WSL2 Linux 发行版。Docker Runtime、Platform、Git Mirror、Workspace、环境文件、Unix Socket 和所有运维脚本都按 Linux 语义实现。Windows 原生 Python、Windows Container 和 PowerShell 工程命令不在支持范围内。

## WSL2 准备

首次使用时，在 Windows 管理员终端安装 WSL2 和 Ubuntu 24.04，然后按系统提示重启：

```text
wsl --install -d Ubuntu-24.04
```

Docker 有两种方式，选择一种即可：

1. 使用 Docker Desktop，并在 Settings → Resources → WSL Integration 中启用 Ubuntu-24.04。
2. 完全在 WSL2 内按 Docker 官方 Linux 指南安装 Docker Engine。

不要同时运行两套 daemon。进入 Ubuntu 后，以下命令必须成功：

```bash
uname -s
docker version
docker compose version
docker info
```

`uname -s` 必须输出 `Linux`。

## 工程位置

将工程 clone 或复制到 WSL 自己的 ext4 文件系统，例如：

```bash
mkdir -p ~/src
cd ~/src
# 将工程放到 ~/src/dsh-platform
cd ~/src/dsh-platform
```

不要长期在 `/mnt/c/...` 或 `/mnt/e/...` 构建。Windows 挂载盘上的大量小文件 I/O、文件权限、符号链接和 executable bit 会显著影响 Harness 源码安装与 Docker build。

工程的 `.gitattributes` 强制脚本和文本使用 LF。若从压缩包复制，执行一次：

```bash
chmod +x scripts/*.sh ./*.sh
```

即使没有 executable bit，也可以始终使用 `bash scripts/<name>.sh`。

## Linux 依赖

Ubuntu 24.04 示例：

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv git ripgrep ca-certificates
python3 --version
```

Python 必须是 3.11 或更高版本。镜像构建不要求宿主机安装 Node/pnpm；完整 Harness 构建发生在 Docker builder stage。

## 开发/验证初始化

WSL2 推荐把宿主数据放在 Linux Home：

```bash
cd ~/src/dsh-platform
export DATA_ROOT="$HOME/.local/share/dsh-platform"
bash scripts/linux-bootstrap.sh
```

生产 Linux 推荐使用 `/data`：

```bash
sudo install -d -m 0750 -o "$USER" -g "$USER" \
  /data/git-mirrors \
  /data/workspaces \
  /data/dsh-sessions \
  /data/dsh-environments

export DATA_ROOT=/data
bash scripts/linux-bootstrap.sh
```

如果 `DATA_ROOT` 不是 `/data`，将它写入根目录 `.env`，Compose 会把这个宿主目录挂到控制平面容器的 `/data`：

```dotenv
DATA_ROOT=/home/your-user/.local/share/dsh-platform
PLATFORM_CONFIG_PATH=./config/platform.json
PLATFORM_BIND=127.0.0.1
PLATFORM_PORT=8090
```

随后完成两个管理员输入：

```bash
editor "$DATA_ROOT/dsh-environments/integration.env"
git clone --mirror <repository-url> "$DATA_ROOT/git-mirrors/payment.git"
```

## 验证与镜像构建

快速检查 Linux、Docker、Compose、Python 和源码 pin：

```bash
bash scripts/linux-doctor.sh
```

全量测试但不构建镜像：

```bash
bash scripts/linux-validate.sh
```

全量测试并实际构建两个镜像：

```bash
bash scripts/linux-validate.sh --build-images
```

指定镜像标签：

```bash
bash scripts/linux-build-images.sh \
  --runtime-image company/dsh-code-locator:v0.3.0 \
  --platform-image company/dsh-code-locator-platform:v0.3.0
```

## 部署

确认 `config/platform.json`、Environment env file、Git Mirror、Docker Network 和两个镜像已经准备好，然后：

```bash
export DATA_ROOT=/data
bash scripts/linux-deploy.sh
```

默认门户只监听 `127.0.0.1:8090`。团队访问应经过公司反向代理和身份认证。

## WSL2 冒烟检查

```bash
curl --fail http://127.0.0.1:8090/healthz
curl --fail http://127.0.0.1:8090/api/catalog
docker compose -f docker-compose.platform.yml ps
docker ps --filter name=dsh-
```

在门户选择 View 后，确认 Harness Web 能读取代码、调用内置代码 MCP、连接预制远端 MCP、加载镜像内 Skills，并且不能使用 Shell 或编辑 Workspace。

## Harness 升级

上游版本升级使用 `bash scripts/linux-upgrade-harness.sh`，它按顺序更新固定源码、执行 Linux 全量验证并构建候选镜像。详细发布、推送和回滚规则见 `docs/image-lifecycle.md`。

## 常见问题

- `docker: permission denied`：将当前用户加入 Docker group 后重新登录，或修复 Docker Desktop WSL Integration；不要把 Socket 权限改成 `0666`。
- `docker daemon unavailable`：确认 Docker Desktop 已启动且当前 WSL distro 已启用，或确认 Linux `docker.service` 正常。
- 构建非常慢：把工程和 Docker data 移到 WSL ext4，不要从 `/mnt/c`、`/mnt/e` 构建。
- 脚本出现 `^M`：工程被转换成 CRLF；按 `.gitattributes` 重新 checkout。
- Platform 能启动但 Session 失败：依次检查 Git Mirror、env file、`company-integration` Network、Runtime image 和容器 health/log。
