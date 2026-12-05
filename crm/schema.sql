-- =====================================================================
-- CRM 客户关系管理系统 数据库结构（SQLite）
-- 决策 D5：按参考项目 CRM.sql 的表概念重新设计；
-- 日期统一使用本地时间字符串 "YYYY-MM-DD HH:MM:SS"。
-- =====================================================================
PRAGMA foreign_keys = ON;

-- 用户表（对齐参考项目 user 账户表）
CREATE TABLE IF NOT EXISTS users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  username      TEXT    NOT NULL UNIQUE,
  password_hash TEXT    NOT NULL,
  real_name     TEXT    NOT NULL DEFAULT '',
  phone         TEXT    NOT NULL DEFAULT '',
  email         TEXT    NOT NULL DEFAULT '',
  role_id       INTEGER NOT NULL DEFAULT 0,
  status        INTEGER NOT NULL DEFAULT 1,        -- 1启用 0停用
  created_at    TEXT    NOT NULL,
  last_login    TEXT
);

-- 角色表
CREATE TABLE IF NOT EXISTS roles (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  name        TEXT    NOT NULL UNIQUE,
  code        TEXT    NOT NULL UNIQUE,             -- admin / manager / sales
  description TEXT    NOT NULL DEFAULT '',
  is_builtin  INTEGER NOT NULL DEFAULT 0,          -- 内置角色不允许删除
  created_at  TEXT    NOT NULL
);

-- 权限点表
CREATE TABLE IF NOT EXISTS permissions (
  id     INTEGER PRIMARY KEY AUTOINCREMENT,
  code   TEXT    NOT NULL UNIQUE,                  -- 形如 customer:edit
  name   TEXT    NOT NULL,
  module TEXT    NOT NULL                          -- 归属模块（用于授权页分组）
);

-- 角色-权限关联表
CREATE TABLE IF NOT EXISTS role_permissions (
  role_id       INTEGER NOT NULL,
  permission_id INTEGER NOT NULL,
  PRIMARY KEY (role_id, permission_id)
);

-- 数据字典-类型表
CREATE TABLE IF NOT EXISTS dict_types (
  id     INTEGER PRIMARY KEY AUTOINCREMENT,
  code   TEXT    NOT NULL UNIQUE,
  name   TEXT    NOT NULL,
  remark TEXT    NOT NULL DEFAULT ''
);

-- 数据字典-条目表
CREATE TABLE IF NOT EXISTS dict_items (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  type_id INTEGER NOT NULL,
  label   TEXT    NOT NULL,
  sort    INTEGER NOT NULL DEFAULT 0,
  enabled INTEGER NOT NULL DEFAULT 1,
  FOREIGN KEY (type_id) REFERENCES dict_types(id) ON DELETE CASCADE
);

-- 客户表
CREATE TABLE IF NOT EXISTS customers (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  name         TEXT    NOT NULL,
  industry     TEXT    NOT NULL DEFAULT '',        -- 行业（字典 customer_industry）
  level        TEXT    NOT NULL DEFAULT '普通客户', -- 等级（字典 customer_level）
  source       TEXT    NOT NULL DEFAULT '',        -- 来源（字典 customer_source）
  region       TEXT    NOT NULL DEFAULT '',
  address      TEXT    NOT NULL DEFAULT '',
  phone        TEXT    NOT NULL DEFAULT '',
  email        TEXT    NOT NULL DEFAULT '',
  website      TEXT    NOT NULL DEFAULT '',
  owner_id     INTEGER,                            -- 负责人 users.id
  status       TEXT    NOT NULL DEFAULT '正常',    -- 正常/流失预警/暂缓流失/已流失
  credit_level TEXT    NOT NULL DEFAULT '',        -- 信用等级（字典 credit_level）
  remark       TEXT    NOT NULL DEFAULT '',
  created_by   INTEGER,
  created_at   TEXT    NOT NULL,
  updated_at   TEXT    NOT NULL
);

-- 联系人表
CREATE TABLE IF NOT EXISTS contacts (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id INTEGER NOT NULL,
  name        TEXT    NOT NULL,
  gender      TEXT    NOT NULL DEFAULT '',
  position    TEXT    NOT NULL DEFAULT '',
  phone       TEXT    NOT NULL DEFAULT '',
  email       TEXT    NOT NULL DEFAULT '',
  qq          TEXT    NOT NULL DEFAULT '',
  wechat      TEXT    NOT NULL DEFAULT '',
  is_main     INTEGER NOT NULL DEFAULT 0,          -- 1首要联系人
  remark      TEXT    NOT NULL DEFAULT '',
  created_at  TEXT    NOT NULL,
  FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

-- 跟进记录表
CREATE TABLE IF NOT EXISTS followups (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id INTEGER NOT NULL,
  contact_id  INTEGER,
  user_id     INTEGER,                             -- 跟进人
  method      TEXT    NOT NULL DEFAULT '',         -- 方式（字典 followup_method）
  content     TEXT    NOT NULL,
  next_time   TEXT,                                -- 下次跟进时间
  created_at  TEXT    NOT NULL,
  FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

-- 客户关怀表
CREATE TABLE IF NOT EXISTS cares (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id INTEGER NOT NULL,
  user_id     INTEGER,
  type        TEXT    NOT NULL DEFAULT '',         -- 方式（字典 care_type）
  content     TEXT    NOT NULL,
  care_date   TEXT    NOT NULL,
  created_at  TEXT    NOT NULL,
  FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

-- 销售机会表
CREATE TABLE IF NOT EXISTS opportunities (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id   INTEGER NOT NULL,
  name          TEXT    NOT NULL,
  amount        REAL    NOT NULL DEFAULT 0,
  stage         TEXT    NOT NULL DEFAULT '初步接洽', -- 阶段（字典 opportunity_stage）
  probability   INTEGER NOT NULL DEFAULT 20,
  expected_date TEXT,
  user_id       INTEGER,                            -- 负责人
  status        INTEGER NOT NULL DEFAULT 1,         -- 1进行中 0已关闭
  description   TEXT    NOT NULL DEFAULT '',
  created_at    TEXT    NOT NULL,
  FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

-- 产品分类表
CREATE TABLE IF NOT EXISTS categories (
  id     INTEGER PRIMARY KEY AUTOINCREMENT,
  name   TEXT    NOT NULL,
  remark TEXT    NOT NULL DEFAULT ''
);

-- 产品表
CREATE TABLE IF NOT EXISTS products (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  category_id INTEGER,
  name        TEXT    NOT NULL,
  model       TEXT    NOT NULL DEFAULT '',
  unit        TEXT    NOT NULL DEFAULT '件',
  price       REAL    NOT NULL DEFAULT 0,
  stock       INTEGER NOT NULL DEFAULT 0,
  remark      TEXT    NOT NULL DEFAULT '',
  created_at  TEXT    NOT NULL
);

-- 订单表
CREATE TABLE IF NOT EXISTS orders (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  order_no       TEXT    NOT NULL UNIQUE,
  customer_id    INTEGER NOT NULL,
  opportunity_id INTEGER,
  user_id        INTEGER,                            -- 创建人/负责人
  total_amount   REAL    NOT NULL DEFAULT 0,
  status         TEXT    NOT NULL DEFAULT '待审核',  -- 字典 order_status
  order_date     TEXT    NOT NULL,
  remark         TEXT    NOT NULL DEFAULT '',
  created_at     TEXT    NOT NULL,
  FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

-- 订单明细表
CREATE TABLE IF NOT EXISTS order_items (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id     INTEGER NOT NULL,
  product_id   INTEGER,
  product_name TEXT    NOT NULL,
  price        REAL    NOT NULL,
  quantity     INTEGER NOT NULL,
  subtotal     REAL    NOT NULL,
  FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
);

-- 客户转移表
CREATE TABLE IF NOT EXISTS transfers (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id INTEGER NOT NULL,
  from_user_id INTEGER,
  to_user_id  INTEGER NOT NULL,
  reason      TEXT    NOT NULL DEFAULT '',
  transfer_by INTEGER,
  created_at  TEXT    NOT NULL,
  FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

-- 客户流失记录表（预警/暂缓/确认 均记录）
CREATE TABLE IF NOT EXISTS loss_records (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id INTEGER NOT NULL,
  type        TEXT    NOT NULL,                     -- 流失预警/暂缓流失/确认流失
  reason      TEXT    NOT NULL DEFAULT '',
  operator_id INTEGER,
  created_at  TEXT    NOT NULL,
  FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

-- 服务管理表
CREATE TABLE IF NOT EXISTS services (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id    INTEGER NOT NULL,
  title          TEXT    NOT NULL,
  type           TEXT    NOT NULL DEFAULT '',       -- 字典 service_type
  content        TEXT    NOT NULL,
  status         TEXT    NOT NULL DEFAULT '已创建', -- 已创建/已分配/处理中/已处理/已反馈
  assignee_id    INTEGER,
  handler_result TEXT    NOT NULL DEFAULT '',
  feedback       TEXT    NOT NULL DEFAULT '',
  created_by     INTEGER,
  created_at     TEXT    NOT NULL,
  updated_at     TEXT    NOT NULL,
  FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

-- 操作日志表
CREATE TABLE IF NOT EXISTS operation_logs (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER,
  username   TEXT    NOT NULL DEFAULT '',
  module     TEXT    NOT NULL DEFAULT '',
  action     TEXT    NOT NULL DEFAULT '',
  detail     TEXT    NOT NULL DEFAULT '',
  ip         TEXT    NOT NULL DEFAULT '',
  created_at TEXT    NOT NULL
);

-- 文件表
CREATE TABLE IF NOT EXISTS files (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  filename       TEXT    NOT NULL,
  stored_name    TEXT    NOT NULL,
  size           INTEGER NOT NULL DEFAULT 0,
  uploader_id    INTEGER,
  download_count INTEGER NOT NULL DEFAULT 0,
  created_at     TEXT    NOT NULL
);

-- 常用索引
CREATE INDEX IF NOT EXISTS idx_customers_owner   ON customers(owner_id);
CREATE INDEX IF NOT EXISTS idx_customers_status  ON customers(status);
CREATE INDEX IF NOT EXISTS idx_contacts_customer ON contacts(customer_id);
CREATE INDEX IF NOT EXISTS idx_followups_customer ON followups(customer_id);
CREATE INDEX IF NOT EXISTS idx_opportunities_customer ON opportunities(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_customer   ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_services_customer ON services(customer_id);
CREATE INDEX IF NOT EXISTS idx_logs_created      ON operation_logs(created_at);
