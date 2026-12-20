# 特殊用餐信息展示大屏 · 部署手册

本文档提供 **Dokploy / Docker 容器化部署**、**Windows Server 直接部署** 与 **Linux 裸机部署** 的完整操作步骤，以及双库分离（原业务只读 MySQL 5.7.26 + 应用自有读写库）的数据库授权与排障指南。

---

## 一、关于“本地文件能否直接放到 Windows 服务器部署”的说明

**可以，但只拷贝跨平台源码与已编译前端，不要拷贝 macOS 本机虚拟环境与依赖缓存。**

| 本地目录 / 文件 | 能否拷贝到 Windows | 说明 |
| :--- | :--- | :--- |
| `backend/` | **必须拷贝** | 纯 Python 后端代码，完全跨平台 |
| `frontend/dist/` | **必须拷贝** | 已编译好的前端静态网页资源；带上它，**Windows 服务器无需安装 Node.js** |
| `pyproject.toml`、`uv.lock` | **必须拷贝** | Python 依赖清单 |
| `start.bat` | **必须拷贝** | Windows 专用一键启动脚本 |
| `.env.example` | **必须拷贝** | 在 Windows 上复制重命名为 `.env` 后填写实际数据库参数 |
| `Dockerfile`、`.dockerignore` | 容器部署需要 | 仅 Docker / Dokploy 部署时使用 |
| `.venv/` | **切勿拷贝** | macOS 二进制虚拟环境，Windows 无法运行，需在 Windows 重新安装依赖 |
| `frontend/node_modules/` | **切勿拷贝** | 前端已打包进 `frontend/dist/`，无需拷贝数万个小文件 |
| `scripts/`、`tests/` | **切勿拷贝到生产** | 仅用于本地测试与造数，不要带到生产服务器 |
| `.env` | **切勿直接覆盖** | 本机测试配置，生产环境请在服务器新建并填生产库密码 |

---

## 二、架构与环境要求总览

- **服务形态**：FastAPI 单体服务，同时提供 `/api/*` 接口与 `/`、`/*` 前端页面（只需开 **1 个端口**，默认 `8000`）。
- **原业务数据库（只读源库）**：兼容 **MySQL 5.7.26+** 及 MariaDB；应用只执行 `SELECT`，在会话层锁定 `SET SESSION TRANSACTION READ ONLY`，绝不改写原表。
- **应用自有数据库（读写扩展库）**：支持以下任意一种模式，启动时自动幂等创建并维护三张扩展表（`ext_info`、`ext_room_status`、`ext_config`），自动初始化默认账号 `admin` / `admin123`：
  - **SQLite 单文件模式（`APP_DB_TYPE=sqlite`，免装本地数据库）**：扩展表直接存储在本地 `./data/eat_display.db`，最适合内网 Windows 服务器不让装 MySQL/MariaDB 的场景；
  - **MySQL / MariaDB 模式（`APP_DB_TYPE=mysql`，默认）**：兼容 **MariaDB 10.x+** 及 **MySQL 5.7.26+**（可独立建库，也可与原表同库）。

---

## 三、数据库准备与最小权限授权

### 1. 原业务库（MySQL 5.7.26）创建只读账号

登录原业务库管理员账号，为大屏应用开通仅能查询 `hq_wy_special_records` 的只读权限（将 `原业务库名`、`只读密码` 按需替换）：

```sql
CREATE USER IF NOT EXISTS 'eat_readonly'@'%' IDENTIFIED BY '只读密码';
GRANT SELECT ON `原业务库名`.`hq_wy_special_records` TO 'eat_readonly'@'%';
FLUSH PRIVILEGES;
```

### 2. 应用自有库（三种模式任选其一）

- **模式 A（推荐给无本地数据库权限的 Windows 服务器）：SQLite 本地文件**
  **无需安装 MySQL/MariaDB，也无需执行建库 SQL**。只需在 `.env` 中设置：
  ```env
  APP_DB_TYPE=sqlite
  SQLITE_PATH=./data/eat_display.db
  ```
  程序首次启动会自动创建 `data\eat_display.db` 及三张扩展表。日常备份或版本升级覆盖时，**保留 `data\` 目录（含 `.db` / `.db-wal` / `.db-shm`）即可保留全部简写、规则、清退记录与管理员密码**。

- **模式 B：独立 MySQL / MariaDB 扩展库（双库分离）**
  若扩展表存放在独立数据库（如 `eat_display`）：
  ```sql
  CREATE DATABASE IF NOT EXISTS `eat_display`
    DEFAULT CHARACTER SET utf8mb4
    COLLATE utf8mb4_general_ci;

  CREATE USER IF NOT EXISTS 'eat_app'@'%' IDENTIFIED BY '应用库密码';
  GRANT ALL PRIVILEGES ON `eat_display`.* TO 'eat_app'@'%';
  FLUSH PRIVILEGES;
  ```

- **模式 C：与原表同库（单库合用）**
  只需保持 `APP_DB_TYPE=mysql`，填写 `DB_*` 一组读写账号，将 `SOURCE_DB_*` 留空即可自动复用。

### 3. 环境变量（`.env`）配置对照

| 变量名 | 含义 | 模式 A：SQLite + 源库只读 | 模式 B：双 MySQL 库分离 | 模式 C：单库合用 |
| :--- | :--- | :--- | :--- | :--- |
| `APP_DB_TYPE` | 扩展库类型 | `sqlite` | `mysql` | `mysql` |
| `SQLITE_PATH` | SQLite 文件路径 | `./data/eat_display.db` | *(忽略)* | *(忽略)* |
| `DB_HOST` | 应用 MySQL 地址 | *(忽略)* | `127.0.0.1` 或容器服务名 | `127.0.0.1` |
| `DB_PORT` | 应用库端口 | *(忽略)* | `3306` | `3306` |
| `DB_NAME` | 应用库名 | *(忽略)* | `eat_display` | `eat_man` |
| `DB_USER` | 应用库用户名 | *(忽略)* | `eat_app` | `root` |
| `DB_PASS` | 应用库密码 | *(忽略)* | `应用库密码` | `数据库密码` |
| `DB_CHARSET` | 应用库字符集 | *(忽略)* | `utf8mb4` | `utf8mb4` |
| `SOURCE_DB_HOST` | 原业务只读库地址 | `192.168.10.50` | `192.168.10.50` | *(留空)* |
| `SOURCE_DB_PORT` | 原业务库端口 | `3306` | `3306` | *(留空)* |
| `SOURCE_DB_NAME` | 原业务库名 | `原业务库名` | `原业务库名` | *(留空)* |
| `SOURCE_DB_USER` | 原业务只读账号 | `eat_readonly` | `eat_readonly` | *(留空)* |
| `SOURCE_DB_PASS` | 原业务只读密码 | `只读密码` | `只读密码` | *(留空)* |
| `SOURCE_DB_CHARSET` | 原业务库连接字符集 | `utf8mb4` | `utf8mb4` | `utf8mb4` |
| `SOURCE_TABLE_NAME` | 原表表名 | `hq_wy_special_records` | `hq_wy_special_records` | `hq_wy_special_records` |
| `APP_PORT` | Web 服务监听端口 | `8000` | `8000` | `8000` |
| `TZ` | 时区（重要） | `Asia/Shanghai` | `Asia/Shanghai` | `Asia/Shanghai` |

---

## 四、方式一：Dokploy / Docker 容器化部署（推荐）

### 1. Dokploy 界面配置步骤

1. **推送代码到 Git 仓库**（`.gitignore` 会自动排除 `.env`、`.venv/`、`node_modules/`）。
2. **创建服务**：在 Dokploy 项目中点击 **Create Service** → **Application**。
3. **源码与构建方式**：
   - **Provider**：绑定 Git 仓库和分支（如 `main`）。
   - **Build Type**：选择 **Dockerfile**，Docker File Path 保持 `Dockerfile`，Docker Context Path 保持 `.`。
4. **填写环境变量（Environment）**：
   - 将第三节表格中的 `APP_DB_TYPE`、`DB_*` / `SQLITE_PATH`、`SOURCE_DB_*`、`APP_PORT=8000`、`TZ=Asia/Shanghai` 填入并点击 **Save**。
   - **SQLite 持久化提示**：如果在 Docker/Dokploy 中使用 `APP_DB_TYPE=sqlite`，**务必在 Dokploy 的 Mounts/Volumes 页面添加持久化挂载**（例如将宿主机或命名卷挂载到容器 `/app/data`），否则重新部署容器后 SQLite 数据会丢失。
   - **数据库地址注意**：如果数据库装在宿主机而非 Dokploy 容器内，容器内 `DB_HOST` / `SOURCE_DB_HOST` **不要填 `127.0.0.1`**，请填宿主机局域网 IP 或 Docker 网桥地址（通常 `172.17.0.1`），并放行 3306 端口。
5. **绑定域名与端口（Domains）**：
   - 添加域名或 IP 映射，务必将 **Container Port** 改为 **`8000`**（切勿保留默认的 `3000`，否则会报 `502 Bad Gateway`）。
6. **部署**：点击 **Deploy**，观察日志出现 `Uvicorn running on http://0.0.0.0:8000` 即启动成功。

### 2. 纯 Docker 命令行部署参考

```bash
docker build -t eat-display:latest .
docker run -d \
  --name eat-display \
  --restart unless-stopped \
  -p 8000:8000 \
  --env-file .env \
  eat-display:latest
```

---

## 五、方式二：Windows Server 直接部署（绿色免安装，不改系统环境）

### 方式 A：直接使用已打包的绿色纯离线版（推荐，最省事）

使用打包好的 `eat_display_win64_offline.zip`（自带绿色版 Python 3.12 + 全部 `.whl` 依赖 + 已编译前端）：

1. 解压到服务器任意目录（如 `C:\Apps\eat_display`）。
2. 双击 **`install_offline.bat`**：自动用自带的 `.\python\python.exe` 在本目录创建 `.venv`，并从 `wheelhouse\` 离线安装全部依赖（**不写注册表、不改系统 `PATH`、完全隔离服务器原有 Python**）。
3. 用记事本打开生成的 `.env`，填写实际数据库参数（`DB_*` 和 `SOURCE_DB_*`）。
4. 双击 **`start.bat`** 启动（仅调用当前目录 `.venv\Scripts\python.exe`）。

---

### 方式 B：从源码目录手动准备与安装

### 1. 准备部署目录

在 Windows 服务器新建目录（例如 `C:\Apps\eat_display`），从开发机拷贝以下文件进去：

```text
C:\Apps\eat_display\
├── backend\
├── frontend\
│   └── dist\          <-- 只需 dist 目录，不要拷贝 node_modules
├── pyproject.toml
├── uv.lock
├── start.bat
└── .env.example       <-- 复制为 .env 并填写实际数据库配置
```

### 2. 安装依赖到独立 `.venv`

1. 若服务器没有 Python 3.12（且不使用绿色版），可安装 **Python 3.12**（无需加入系统 PATH，安装后直接用其绝对路径创建虚拟环境即可）。
2. 打开 PowerShell 或 CMD，进入项目目录并安装运行依赖：

**情况 A：服务器可联网**

```powershell
cd C:\Apps\eat_display
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\pip.exe install fastapi "uvicorn[standard]" pymysql python-dotenv cryptography pydantic
```

**情况 B：纯内网离线环境（服务器不能上外网）**

1. 在一台有网的 **Windows x64 电脑**（Python 3.12）上提前下载离线安装包：
   ```powershell
   mkdir wheelhouse
   pip download -d wheelhouse fastapi "uvicorn[standard]" pymysql python-dotenv cryptography pydantic
   ```
2. 将 `wheelhouse` 文件夹一起拷到服务器 `C:\Apps\eat_display\wheelhouse`，然后在服务器上离线安装：
   ```powershell
   cd C:\Apps\eat_display
   python -m venv .venv
   .venv\Scripts\pip.exe install --no-index --find-links=wheelhouse fastapi "uvicorn[standard]" pymysql python-dotenv cryptography pydantic
   ```

### 3. 配置 `.env` 并试运行

1. 将 `.env.example` 复制为 `.env`，用记事本或 VS Code 填入正确的 `DB_*` 与 `SOURCE_DB_*`。
2. 双击或在命令行执行 `start.bat`：
   ```powershell
   cd C:\Apps\eat_display
   start.bat
   ```
3. 在服务器浏览器访问 `http://localhost:8000/api/health` 与 `http://localhost:8000/` 确认正常。

### 4. 放行 Windows 防火墙端口

以管理员身份打开 PowerShell，放行 `8000` 端口供厨房大屏与管理员电脑访问：

```powershell
New-NetFirewallRule -DisplayName "EatDisplay-8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
```

### 5. 注册为 Windows 开机自启后台服务（推荐 NSSM）

关闭刚才试运行的命令行窗口后，下载轻量服务管理工具 **NSSM**（`nssm.exe`），在管理员 CMD 中执行：

```cmd
nssm install EatDisplay "C:\Apps\eat_display\.venv\Scripts\python.exe" "-m uvicorn backend.main:app --host 0.0.0.0 --port 8000"
nssm set EatDisplay AppDirectory "C:\Apps\eat_display"
nssm set EatDisplay AppEnvironmentExtra "PYTHONNOUSERSITE=1" "PYTHONUTF8=1"
nssm set EatDisplay AppStdout "C:\Apps\eat_display\logs\stdout.log"
nssm set EatDisplay AppStderr "C:\Apps\eat_display\logs\stderr.log"
nssm set EatDisplay Start SERVICE_AUTO_START
nssm start EatDisplay
```

*(提示：需先创建 `C:\Apps\eat_display\logs` 文件夹；直接指向 `.venv\Scripts\python.exe` 并设置 `PYTHONNOUSERSITE=1`，服务运行完全独立于服务器原有 Python；以后更新代码或 `frontend\dist` 后只需执行 `nssm restart EatDisplay` 即可。)*

---

## 六、方式三：Linux 裸机部署（systemd 参考）

若在 Ubuntu / CentOS 等 Linux 服务器直接运行：

```bash
cd /opt/eat_display
uv sync --frozen --no-dev
```

创建 `/etc/systemd/system/eat-display.service`：

```ini
[Unit]
Description=Eat Display Special Dining Service
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/eat_display
Environment=TZ=Asia/Shanghai
ExecStart=/opt/eat_display/.venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

启用并启动：

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now eat-display
```

---

## 七、上线验收清单与常见排障

### 1. 健康检查验收

访问 `http://<服务器IP>:8000/api/health`，正常返回如下：

```json
{
  "status": "ok",
  "separate_source_db": true,
  "app_db": { "ok": true, "engine": "sqlite", "version": "3.49.1", "path": ".../data/eat_display.db" },
  "source_db": { "ok": true, "version": "5.7.26" }
}
```
*(若使用 MySQL/MariaDB 扩展库，`app_db.engine` 会显示 `"mysql"`。)*

- 如果 `"status": "degraded"`，直接看是 `app_db` 还是 `source_db` 返回了 `"ok": false`，可精准判断问题出在应用库还是原业务库。

### 2. 安全与首登操作

1. 访问 `http://<服务器IP>:8000/admin`，使用默认账号 `admin` / `admin123` 登录。
2. 进入 **系统配置与账号**，立即修改默认密码，并按配餐作息调整：
   - **大屏默认展示模式**：`仅显示当前最近的一餐` 或 `同时显示早中晚三餐`
   - **早 / 中 / 晚 高亮时段**
   - **未整理记录兜底上屏**（默认开启，仅 `status = 2` 已执行记录上屏）

### 3. 常见问题速查

| 现象 | 原因与解决方法 |
| :--- | :--- |
| Dokploy 报 `502 Bad Gateway` | ① 检查 Domains 的 **Container Port** 是否设为 `8000`；② 看容器 Logs 是否数据库连接报错导致启动退出。 |
| `Can't connect to MySQL server on 127.0.0.1` | 容器内不能用 `127.0.0.1` 连宿主机数据库；请改用宿主机内网 IP、`172.17.0.1` 或数据库容器名。 |
| 源库报 `SELECT command denied` | 原业务库只读账号未授予 `hq_wy_special_records` 的 `SELECT` 权限，重新执行第三节第 1 步授权 SQL。 |
| 更新前端后浏览器页面没变化 | 按 `Ctrl + Shift + R`（Mac 为 `⌘ + Shift + R`）强制刷新跳过缓存。 |
| 餐次高亮时间不对 | 确认服务器或容器 `TZ=Asia/Shanghai` 时区设置正确。 |
