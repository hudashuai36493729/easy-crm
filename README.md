# Easy CRM 客户关系管理系统（网页版）

基于开源项目 [malizhigithub/CRM](https://github.com/malizhigithub/CRM.git)（Java SSM 架构）进行二次开发，
采用 **Python + Flask + SQLite + Bootstrap5** 全新技术栈重构，功能对齐原项目并做现代化改进。

## 功能模块

| 模块 | 说明 |
| --- | --- |
| 登录认证 | 图片验证码 + 密码加盐哈希（PBKDF2-SHA256），会话登录 |
| 仪表盘 | 核心数据总览 |
| 客户管理 | 客户 CRUD、搜索筛选、Excel 导出、负责人分配 |
| 客户扩展 | 联系人、跟进记录、客户关怀、客户转移、客户流失（自动预警检测） |
| 销售管理 | 销售机会、订单（含明细）、产品与分类 |
| 服务管理 | 服务工单、分配处理人、处理完成 |
| 统计报表 | 统计卡片 + 机会阶段/订单趋势/行业分布图表 |
| 系统管理 | 用户、角色权限（RBAC）、数据字典、操作日志、文件管理 |

## 快速开始

```bat
pip install -r requirements.txt
start.bat
```

浏览器将自动打开，默认地址 `http://127.0.0.1:8081`（端口被占用时自动顺延）。

## 默认账号

| 账号 | 密码 | 角色 |
| --- | --- | --- |
| admin | admin123 | 系统管理员（全部权限） |
| manager | 123456 | 客户经理 |
| sales | 123456 | 销售员 |
| sales2 | 123456 | 销售员 |

## 目录结构

```
├─ app.py              调试入口
├─ run.py              一键启动入口（waitress 生产服务器）
├─ start.bat           Windows 双击启动
├─ config.py → crm/config.py   全局配置（端口/会话/上传/流失规则）
├─ crm/                应用包（工厂/蓝图/数据库层/种子数据）
├─ data/               运行数据（crm.db 数据库、uploads 上传、backups 备份）
├─ templates/          页面模板（Bootstrap5）
├─ static/             静态资源（vendor 本地化，无 CDN 依赖）
└─ scripts/            工具脚本（冒烟测试、数据库备份）
```

## 其他文档

- 《开发文档.md》—— 完整开发过程与每个决策节点的选择说明
- 《使用手册.md》—— 面向使用者的操作说明
