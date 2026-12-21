# Easy CRM —— 客户关系管理系统（网页版）

![CI](https://github.com/hudashuai36493729/easy-crm/actions/workflows/ci.yml/badge.svg)

📦 **下载**：[GitHub Release 源码包](https://github.com/hudashuai36493729/easy-crm/releases/latest)

> 🔗 **在线预览**：<https://hudashuai36493729.github.io/easy-crm/> —— 部署在 GitHub Pages 的静态展示站（真实界面截图 + 功能说明 + 快速开始）。

> 📢 **展示说明**：本仓库托管于 GitHub 仅作**代码与文档展示**（不含在线运行服务）。如需实际使用，请克隆到本地运行：`git clone` → `pip install -r requirements.txt` → 双击 `start.bat`；也可按下方「在线部署（可选）」章节自行部署到自己的服务器。

> 轻量、现代、开箱即用的客户关系管理系统。基于开源项目 [malizhigithub/CRM](https://github.com/malizhigithub/CRM)（Java SSM 架构）二次开发，采用 **Python + Flask + SQLite + Bootstrap5** 全新技术栈重构：功能对齐原项目，架构更轻、部署更简单，并新增数据级权限隔离、流失自动检测、现代化 UI 等改进。

**无需 MySQL / Redis / Tomcat，无需 Node.js 构建链，双击即可运行。** 首次启动自动建库并注入演示数据。

---

## ✨ 功能特性

| 模块 | 能力 |
| --- | --- |
| 🔐 登录认证 | 图片验证码 + PBKDF2-SHA256 加盐哈希 + 会话登录 |
| 📊 仪表盘 | 客户/机会/订单/服务/流失预警六大统计卡，订单趋势图、客户等级分布图 |
| 👥 客户管理 | CRUD、多条件搜索筛选、分页、Excel 导出（openpyxl）、负责人分配与转移 |
| 📇 客户扩展 | 联系人、跟进记录、客户关怀、客户转移、**客户流失自动检测**（后台巡检：超 30 天未跟进预警、超 90 天确认流失） |
| 💰 销售管理 | 销售机会（阶段流转）、订单（多明细行、金额自动核算、订单号自动生成）、产品与分类 |
| 🛠 服务管理 | 服务工单创建、分配处理人、状态流转（待处理→处理中→已完成） |
| 📈 统计报表 | 统计卡片 + 机会阶段分布、订单趋势、行业分布图表（Chart.js） |
| 🛡 系统管理 | 用户管理、角色权限（RBAC，52 个权限点，菜单按权限动态渲染）、数据字典、操作日志、文件管理 |
| 🚧 数据权限 | 销售角色只能查看/操作自己负责的客户数据（数据级隔离 + 越权 403） |

## 🎨 界面设计

全新 Easy CRM 设计语言：白色基底 + 靛紫渐变主色（`#6366f1 → #8b5cf6`）、白色卡片软阴影、圆角现代 SaaS 风格、毛玻璃登录页、渐变图表配色，支持移动端自适应（侧边栏收起为图标模式）。所有前端资源已本地化，**离线可用，无 CDN 依赖**。

## 🧰 技术栈

| 层 | 技术 |
| --- | --- |
| 后端 | Python 3.8+ · Flask 3 · waitress（生产级 WSGI 服务器） |
| 数据库 | SQLite（零配置，单文件，自动建表+种子数据） |
| 前端 | Bootstrap 5.3 · Bootstrap Icons · Chart.js 4 · 原生 JavaScript |
| 测试 | 自研冒烟测试（smoke.py）与全量回归（full_check.py，137 项断言） |

## 🚀 本地运行

> 以下是在自己电脑上运行完整版的步骤（需要 Python）。`http://127.0.0.1:8081` 只对运行它的本机有效，别人打不开；只想快速看界面请点顶部「在线预览」。

### 环境要求

- Windows / Linux / macOS
- Python 3.8 及以上（Windows 用户直接装 [python.org](https://www.python.org/downloads/) 版本即可）

### 三步运行

```bash
# 1. 克隆仓库
git clone https://github.com/hudashuai36493729/easy-crm.git
cd easy-crm

# 2. 安装依赖（仅两个：flask、waitress）
pip install -r requirements.txt

# 3. 启动
python run.py          # Windows 可直接双击 start.bat
```

浏览器自动打开 `http://127.0.0.1:8081`（端口被占用时自动顺延，控制台会打印实际地址）。

### 演示账号

| 账号 | 密码 | 角色 | 权限范围 |
| --- | --- | --- | --- |
| `admin` | `admin123` | 系统管理员 | 全部功能 |
| `manager` | `123456` | 客户经理 | 业务模块 + 报表 |
| `sales` | `123456` | 销售员 | 仅自己负责的客户数据 |
| `sales2` | `123456` | 销售员 | 仅自己负责的客户数据 |

> 首次启动自动初始化数据库并注入演示数据（4 个账号、8 家演示客户、10 款产品、订单/跟进/关怀/机会/服务等）。生产使用前请修改默认密码。

## 📁 项目结构

```
├─ app.py                调试入口（Flask 开发服务器）
├─ run.py                生产入口（waitress，端口自动探测）
├─ start.bat             Windows 一键启动
├─ requirements.txt      依赖清单（flask、waitress）
├─ crm/                  应用包
│   ├─ __init__.py       应用工厂 create_app()
│   ├─ config.py         全局配置（端口/会话/上传/流失规则）
│   ├─ db.py             SQLite 连接层 + 建表 + 种子
│   ├─ auth.py           密码哈希/登录态/权限校验
│   ├─ utils.py          分页/字典/日志/订单号/流失巡检
│   ├─ menu.py           侧边栏菜单（按权限渲染）
│   ├─ schema.sql        数据库结构
│   ├─ seed.py           种子数据（账号/字典/演示数据）
│   └─ blueprints/       8 个蓝图模块（auth/dashboard/customers/customer_ext/sales/service/reports/admin）
├─ templates/            页面模板（Bootstrap5，模块分目录）
├─ static/               静态资源（vendor 已本地化，含字体）
├─ scripts/              工具脚本（冒烟/回归测试、备份、数据修复）
├─ data/                 运行数据（crm.db、uploads、backups —— 首次启动自动生成）
├─ 开发文档.md            完整开发过程与 14 个决策节点的选择说明
└─ 使用手册.md            面向使用者的操作说明
```

## ☁️ 在线部署（可选，供自行部署）

> 注意：本仓库**已启用 GitHub Pages 静态展示站**（<https://hudashuai36493729.github.io/easy-crm/>，仅静态页面展示界面与说明，不能运行 Flask 服务）；以下方案为有在线运行需求的访客提供，按需选用。

本仓库已内置 3 种部署方案：

| 方案 | 说明 | 数据持久性 |
| --- | --- | --- |
| 🌐 GitHub Pages 展示站 | 已启用：真实界面截图 + 功能说明 + 快速开始（`docs/` 目录，纯静态） | —— 静态页 |
| 🟢 GitHub Actions CI | 每次推送自动运行全部测试（冒烟 19 项 + 回归 137 项），仓库页可实时查看徽章状态 | —— |
| 🔵 Render 免费层 | 用 GitHub 账号登录 render.com → Blueprint 一键部署（`render.yaml` 已配好） | 免费层为临时盘，重启后重置为演示数据 |
| 🟣 Hugging Face Spaces | Docker 容器部署（`Dockerfile` 已配好），免费 20GB 持久盘，数据不丢 | ✅ 持久（需在 Space 设置挂载 `/data` 并配置 `DATA_DIR=/data`） |

### 方式一：GitHub Actions 自动测试（零配置，已生效）

代码推送到仓库后自动运行，无需任何操作。配置见 [.github/workflows/ci.yml](./.github/workflows/ci.yml)。

### 方式二：Render 一键部署（约 2 分钟）

1. 打开 [render.com](https://render.com)，点 **Get Started** 用 **GitHub 账号**直接登录（无需注册新密码）；
2. 进入 Dashboard → **New +** → **Blueprint** → 选择本仓库 `easy-crm` → **Apply**；
3. 等构建完成（约 2~3 分钟），即可通过 `https://easy-crm-xxxx.onrender.com` 访问，HTTPS 自动配置；
4. 免费层限制：15 分钟无访问自动休眠（首次访问约 1 分钟唤醒）、磁盘临时（重启恢复演示数据）。如需长期保存数据，可选 Render 的持久盘（付费）或改用下面的 HF Spaces。

### 方式三：Hugging Face Spaces 部署（数据持久，约 5 分钟）

1. 在 [huggingface.co](https://huggingface.co) 注册免费账号（支持 Google 快速登录）；
2. 右上角头像 → **Settings** → **Access Tokens** → 创建一个 `write` 权限的令牌并保存；
3. **New Space** → 选 **Docker** → 填名字（如 `easy-crm`）→ 创建；
4. Space 页 → **Settings** → **Persistent Storage**：添加 20GB 免费盘，挂载路径填 `/data`；
5. 在 Space 的 **Variables** 里添加：`DATA_DIR` = `/data`；
6. 把仓库推给 Space：

```bash
git remote add space https://huggingface.co/spaces/<你的用户名>/easy-crm
git push space main
```

7. 部署完成后访问 `https://huggingface.co/spaces/<你的用户名>/easy-crm`，或把 Space 设为公开后直接分享给客户使用。

> 提示：云端部署同样使用下方演示账号登录；正式使用前请务必修改默认密码。

## 🧪 测试与验证

```bash
python scripts/smoke.py        # 冒烟测试：核心页面/登录/权限（19 项）
python scripts/full_check.py   # 全量回归：137 项断言（路由/权限矩阵/数据隔离/业务流）
```

本仓库代码已通过全部测试（137/137），并经过真实服务器（waitress）端到端验证。

## 📄 文档

- [开发文档.md](./开发文档.md) —— 完整开发过程与每个决策节点的选择说明（技术选型、数据库设计、权限模型、流失检测等 16 个决策记录）
- [使用手册.md](./使用手册.md) —— 面向使用者的操作说明（各模块操作流程与验收清单）

## 🙏 致谢

本项目功能设计参考开源项目 [malizhigithub/CRM](https://github.com/malizhigithub/CRM)（Java SSM + MySQL + Redis 架构），在此致谢原作者。本仓库为全新代码实现，不包含原项目代码。

品牌 Logo 图形基于 [Microsoft Fluent UI System Icons](https://github.com/microsoft/fluentui-system-icons) 的 Handshake 图标（MIT License）改色与剪影合成，详见开发文档 D16。

## ⚠️ 说明

- 本项目为学习与演示用途，如用于生产环境请自行加固（修改默认密码、HTTPS 部署、定期备份——可用 `scripts/backup.py`）；
- 许可证请根据需要自行选择添加。
