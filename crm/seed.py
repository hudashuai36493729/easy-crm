# -*- coding: utf-8 -*-
"""种子数据：角色/权限/账号/字典/产品分类/产品/演示业务数据。
账号统一：admin/admin123（管理员）、manager/123456（客户经理）、sales/123456（销售员）、sales2/123456（销售员）。
密码经 PBKDF2-SHA256 加盐哈希（决策 D6）。"""
import datetime

from .auth import hash_password
from .utils import days_ago_str, now_str

# ---------------------------------------------------------------- 权限点
PERMISSIONS = [
    ("dashboard:view", "查看仪表盘", "仪表盘"),
    ("customer:view", "查看客户", "客户管理"),
    ("customer:create", "新增客户", "客户管理"),
    ("customer:edit", "编辑客户", "客户管理"),
    ("customer:delete", "删除客户", "客户管理"),
    ("customer:assign", "分配客户负责人", "客户管理"),
    ("customer:transfer", "转移客户", "客户管理"),
    ("customer:export", "导出客户", "客户管理"),
    ("contact:view", "查看联系人", "客户管理"),
    ("contact:create", "新增联系人", "客户管理"),
    ("contact:edit", "编辑联系人", "客户管理"),
    ("contact:delete", "删除联系人", "客户管理"),
    ("followup:view", "查看跟进记录", "客户管理"),
    ("followup:create", "新增跟进记录", "客户管理"),
    ("followup:edit", "编辑跟进记录", "客户管理"),
    ("followup:delete", "删除跟进记录", "客户管理"),
    ("care:view", "查看客户关怀", "客户管理"),
    ("care:create", "新增客户关怀", "客户管理"),
    ("care:edit", "编辑客户关怀", "客户管理"),
    ("care:delete", "删除客户关怀", "客户管理"),
    ("loss:view", "查看客户流失", "客户管理"),
    ("loss:manage", "处理客户流失", "客户管理"),
    ("opportunity:view", "查看销售机会", "销售管理"),
    ("opportunity:create", "新增销售机会", "销售管理"),
    ("opportunity:edit", "编辑销售机会", "销售管理"),
    ("opportunity:delete", "删除销售机会", "销售管理"),
    ("order:view", "查看订单", "销售管理"),
    ("order:create", "新增订单", "销售管理"),
    ("order:edit", "编辑订单", "销售管理"),
    ("order:delete", "删除订单", "销售管理"),
    ("product:view", "查看产品", "销售管理"),
    ("product:create", "新增产品", "销售管理"),
    ("product:edit", "编辑产品", "销售管理"),
    ("product:delete", "删除产品", "销售管理"),
    ("service:view", "查看服务", "服务管理"),
    ("service:create", "新增服务", "服务管理"),
    ("service:edit", "编辑服务", "服务管理"),
    ("service:assign", "分配服务", "服务管理"),
    ("service:handle", "处理服务", "服务管理"),
    ("service:delete", "删除服务", "服务管理"),
    ("report:view", "查看统计报表", "统计报表"),
    ("dict:view", "查看数据字典", "系统管理"),
    ("dict:edit", "编辑数据字典", "系统管理"),
    ("user:view", "查看用户", "系统管理"),
    ("user:create", "新增用户", "系统管理"),
    ("user:edit", "编辑用户", "系统管理"),
    ("user:delete", "删除用户", "系统管理"),
    ("role:view", "查看角色", "系统管理"),
    ("role:edit", "编辑角色权限", "系统管理"),
    ("log:view", "查看操作日志", "系统管理"),
    ("file:view", "查看文件", "系统管理"),
    ("file:upload", "上传文件", "系统管理"),
    ("file:delete", "删除文件", "系统管理"),
]

# 角色权限：manager=除系统管理编辑类外全部；sales=业务查看/新增/编辑
MANAGER_EXCLUDES = {
    "user:create", "user:edit", "user:delete", "role:edit", "dict:edit", "file:delete",
}
SALES_PERMS = {
    "dashboard:view",
    "customer:view", "customer:create", "customer:edit",
    "contact:view", "contact:create", "contact:edit",
    "followup:view", "followup:create", "followup:edit",
    "care:view", "care:create", "care:edit",
    "loss:view",
    "opportunity:view", "opportunity:create", "opportunity:edit",
    "order:view", "order:create", "order:edit",
    "service:view", "service:create", "service:edit",
    "report:view",
    "file:view",
}

# ---------------------------------------------------------------- 字典
DICT_TYPES = [
    ("customer_level", "客户等级", "客户重要程度分级"),
    ("customer_source", "客户来源", "客户获取渠道"),
    ("customer_industry", "所属行业", "客户所属行业"),
    ("credit_level", "信用等级", "客户信用评估等级"),
    ("followup_method", "跟进方式", "销售跟进客户的方式"),
    ("opportunity_stage", "机会阶段", "销售机会所处阶段"),
    ("order_status", "订单状态", "订单生命周期状态"),
    ("service_type", "服务类型", "客户服务事项类型"),
    ("care_type", "关怀类型", "客户关怀方式"),
    ("customer_status", "客户状态", "客户当前生命周期状态"),
]

DICT_ITEMS = {
    "customer_level": ["重点客户", "普通客户", "潜在客户"],
    "customer_source": ["电话来访", "网络搜索", "朋友介绍", "广告宣传", "展会活动", "其他"],
    "customer_industry": ["IT互联网", "制造业", "金融保险", "教育培训", "医疗健康", "批发零售", "其他"],
    "credit_level": ["优秀", "良好", "一般", "较差"],
    "followup_method": ["电话", "拜访", "微信", "邮件", "其他"],
    "opportunity_stage": ["初步接洽", "需求确认", "方案报价", "商务谈判", "赢单", "输单"],
    "order_status": ["待审核", "已审核", "已完成", "已取消"],
    "service_type": ["咨询", "投诉", "建议", "报修"],
    "care_type": ["生日关怀", "节日问候", "售后回访", "优惠活动"],
    "customer_status": ["正常", "流失预警", "暂缓流失", "已流失"],
}


def seed_data(conn):
    now = now_str()

    # ---------------- 角色
    conn.execute("INSERT INTO roles (name, code, description, is_builtin, created_at) "
                 "VALUES (?,?,?,1,?)", ("系统管理员", "admin", "拥有系统全部权限", now))
    conn.execute("INSERT INTO roles (name, code, description, is_builtin, created_at) "
                 "VALUES (?,?,?,1,?)", ("客户经理", "manager", "业务与报表权限，无系统管理编辑权", now))
    conn.execute("INSERT INTO roles (name, code, description, is_builtin, created_at) "
                 "VALUES (?,?,?,1,?)", ("销售员", "sales", "客户与销售业务权限", now))
    role_ids = {
        "admin": conn.execute("SELECT id FROM roles WHERE code='admin'").fetchone()[0],
        "manager": conn.execute("SELECT id FROM roles WHERE code='manager'").fetchone()[0],
        "sales": conn.execute("SELECT id FROM roles WHERE code='sales'").fetchone()[0],
    }

    # ---------------- 权限点 + 角色授权
    perm_ids = {}
    for code, name, module in PERMISSIONS:
        conn.execute("INSERT INTO permissions (code, name, module) VALUES (?,?,?)",
                     (code, name, module))
        perm_ids[code] = conn.execute(
            "SELECT id FROM permissions WHERE code=?", (code,)).fetchone()[0]
    for code, pid in perm_ids.items():
        conn.execute("INSERT INTO role_permissions (role_id, permission_id) VALUES (?,?)",
                     (role_ids["admin"], pid))
        if code not in MANAGER_EXCLUDES:
            conn.execute("INSERT INTO role_permissions (role_id, permission_id) VALUES (?,?)",
                         (role_ids["manager"], pid))
        if code in SALES_PERMS:
            conn.execute("INSERT INTO role_permissions (role_id, permission_id) VALUES (?,?)",
                         (role_ids["sales"], pid))

    # ---------------- 用户（密码均为加盐哈希）
    users = [
        ("admin", "admin123", "系统管理员", "13800000001", "admin@example.com", "admin"),
        ("manager", "123456", "张伟", "13800000002", "zhangwei@example.com", "manager"),
        ("sales", "123456", "李娜", "13800000003", "lina@example.com", "sales"),
        ("sales2", "123456", "王强", "13800000004", "wangqiang@example.com", "sales"),
    ]
    user_ids = {}
    for username, pwd, real, phone, email, role in users:
        conn.execute(
            "INSERT INTO users (username, password_hash, real_name, phone, email, role_id, "
            "status, created_at) VALUES (?,?,?,?,?,?,1,?)",
            (username, hash_password(pwd), real, phone, email, role_ids[role], now),
        )
        user_ids[username] = conn.execute(
            "SELECT id FROM users WHERE username=?", (username,)).fetchone()[0]

    # ---------------- 数据字典
    type_ids = {}
    for code, name, remark in DICT_TYPES:
        conn.execute("INSERT INTO dict_types (code, name, remark) VALUES (?,?,?)",
                     (code, name, remark))
        type_ids[code] = conn.execute(
            "SELECT id FROM dict_types WHERE code=?", (code,)).fetchone()[0]
    for code, labels in DICT_ITEMS.items():
        for i, label in enumerate(labels):
            conn.execute("INSERT INTO dict_items (type_id, label, sort, enabled) VALUES (?,?,?,1)",
                         (type_ids[code], label, i + 1))

    # ---------------- 产品分类与产品
    cat_ids = {}
    for name, remark in [("软件产品", "CRM/进销存等软件"), ("硬件设备", "服务器/网络设备等"),
                         ("咨询培训", "实施与培训服务"), ("其他", "其他产品与服务")]:
        conn.execute("INSERT INTO categories (name, remark) VALUES (?,?)", (name, remark))
        cat_ids[name] = conn.execute(
            "SELECT id FROM categories WHERE name=?", (name,)).fetchone()[0]
    products = [
        ("CRM企业版", "CRM-ENT", "套", 29800, 50, cat_ids["软件产品"]),
        ("CRM标准版", "CRM-STD", "套", 9800, 100, cat_ids["软件产品"]),
        ("进销存系统", "ERP-INV", "套", 15800, 40, cat_ids["软件产品"]),
        ("企业官网定制", "WEB-SITE", "套", 12000, 0, cat_ids["软件产品"]),
        ("云服务器-标准型", "SRV-STD", "台", 5600, 200, cat_ids["硬件设备"]),
        ("防火墙设备", "FW-1000", "台", 8800, 30, cat_ids["硬件设备"]),
        ("办公一体机", "PC-AIO", "台", 4200, 80, cat_ids["硬件设备"]),
        ("实施部署服务", "SVC-DEP", "次", 6000, 999, cat_ids["咨询培训"]),
        ("员工培训服务", "SVC-TRN", "场", 3000, 999, cat_ids["咨询培训"]),
        ("数据迁移服务", "SVC-MIG", "次", 2500, 999, cat_ids["咨询培训"]),
    ]
    product_ids = {}
    for name, model, unit, price, stock, cat in products:
        conn.execute(
            "INSERT INTO products (category_id, name, model, unit, price, stock, remark, created_at) "
            "VALUES (?,?,?,?,?,?,?,?)", (cat, name, model, unit, price, stock, "", now))
        product_ids[name] = conn.execute(
            "SELECT id FROM products WHERE name=?", (name,)).fetchone()[0]

    # ---------------- 演示客户
    customers = [
        # name, industry, level, source, region, address, phone, email, website, owner, status, credit, remark
        ("北京华宇科技有限公司", "IT互联网", "重点客户", "电话来访", "北京", "北京市海淀区中关村软件园 18 号",
         "010-82888888", "contact@huayu.com", "www.huayu.com", "manager", "正常", "优秀", "集团总部客户，预算充足"),
        ("上海蓝海贸易有限公司", "批发零售", "普通客户", "网络搜索", "上海", "上海市浦东新区陆家嘴环路 100 号",
         "021-68886666", "info@lanhai.com", "www.lanhai.com", "sales", "正常", "一般", ""),
        ("深圳创新电子有限公司", "制造业", "重点客户", "展会活动", "深圳", "深圳市南山区科技园南区 T3 栋",
         "0755-26668888", "sales@cxdz.com", "www.cxdz.com", "manager", "正常", "优秀", "年度框架合作客户"),
        ("广州美佳日用品有限公司", "批发零售", "普通客户", "广告宣传", "广州", "广州市天河区珠江新城华夏路 30 号",
         "020-38889999", "meijia@mj.com", "", "sales2", "正常", "一般", ""),
        ("杭州云帆信息技术有限公司", "IT互联网", "潜在客户", "网络搜索", "杭州", "杭州市滨江区江南大道 588 号",
         "0571-87776666", "hello@yunfan.com", "www.yunfan.com", "sales", "正常", "一般", "长期未跟进，需重点跟进"),
        ("成都恒信制造有限公司", "制造业", "普通客户", "朋友介绍", "成都", "成都市高新区天府大道中段 666 号",
         "028-85556666", "hx@hengxin.com", "", "sales2", "正常", "良好", ""),
        ("武汉光谷软件有限公司", "IT互联网", "潜在客户", "电话来访", "武汉", "武汉市东湖高新区光谷大道 77 号",
         "027-87778888", "wh@guanggu.com", "", "manager", "已流失", "一般", "项目预算取消"),
        ("南京金陵教育集团", "教育培训", "重点客户", "展会活动", "南京", "南京市鼓楼区中山北路 200 号",
         "025-83339999", "jl@jinling.edu.cn", "www.jinling.edu.cn", "sales", "正常", "优秀", "多校区统一管理系统"),
    ]
    cust_ids = {}
    for i, c in enumerate(customers, start=1):
        name, industry, level, source, region, address, phone, email, website, owner, status, credit, remark = c
        created = days_ago_str(30 + i * 6)
        conn.execute(
            "INSERT INTO customers (name, industry, level, source, region, address, phone, email, "
            "website, owner_id, status, credit_level, remark, created_by, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (name, industry, level, source, region, address, phone, email, website,
             user_ids[owner], status, credit, remark, user_ids["admin"], created, created))
        cust_ids[i] = conn.execute(
            "SELECT id FROM customers WHERE name=?", (name,)).fetchone()[0]

    # ---------------- 演示联系人
    contacts = [
        (1, "陈志远", "男", "总经理", "13911110001", "chenzy@huayu.com", "123456", "chenzy_wx", 1),
        (1, "刘敏", "女", "采购经理", "13911110002", "liumin@huayu.com", "", "", 0),
        (2, "赵磊", "男", "IT主管", "13922220001", "zhaolei@lanhai.com", "", "zhaolei", 1),
        (3, "孙倩", "女", "信息总监", "13933330001", "sunqian@cxdz.com", "", "", 1),
        (3, "周涛", "男", "项目经理", "13933330002", "zhoutao@cxdz.com", "", "", 0),
        (4, "吴婷", "女", "行政经理", "13944440001", "wuting@mj.com", "", "", 1),
        (5, "郑浩", "男", "运营总监", "13955550001", "zhenghao@yunfan.com", "", "", 1),
        (6, "冯雪", "女", "副总经理", "13966660001", "fengxue@hengxin.com", "", "", 1),
        (8, "钱进", "男", "信息中心主任", "13988880001", "qianjin@jinling.edu.cn", "", "", 1),
    ]
    for cid, name, gender, pos, phone, email, qq, wechat, is_main in contacts:
        conn.execute(
            "INSERT INTO contacts (customer_id, name, gender, position, phone, email, qq, wechat, "
            "is_main, remark, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (cust_ids[cid], name, gender, pos, phone, email, qq, wechat, is_main, "", now))

    # ---------------- 跟进记录（客户5 超过30天未跟进 -> 触发流失预警；客户7 超过90天 -> 触发自动流失）
    followups = [
        (1, "manager", "电话", days_ago_str(2), "沟通 CRM 二期需求，客户反馈良好", days_ago_str(2)),
        (1, "manager", "拜访", days_ago_str(9), "上门演示新版报表模块", days_ago_str(9)),
        (2, "sales", "微信", days_ago_str(5), "发送官网建设方案初稿", days_ago_str(5)),
        (3, "manager", "电话", days_ago_str(3), "确认进销存系统上线时间", days_ago_str(3)),
        (3, "manager", "拜访", days_ago_str(15), "参观客户产线，收集需求", days_ago_str(15)),
        (4, "sales2", "电话", days_ago_str(8), "回访订单使用情况", days_ago_str(8)),
        (5, "sales", "电话", days_ago_str(35), "初步介绍产品，客户表示考虑", days_ago_str(35)),
        (6, "sales2", "拜访", days_ago_str(6), "洽谈年度框架协议", days_ago_str(6)),
        (7, "manager", "电话", days_ago_str(100), "客户反馈项目预算取消", days_ago_str(100)),
        (8, "sales", "微信", days_ago_str(1), "预约本周五上门沟通培训方案", days_ago_str(3)),
    ]
    for cid, owner, method, fu_time, content, next_t in followups:
        conn.execute(
            "INSERT INTO followups (customer_id, contact_id, user_id, method, content, next_time, "
            "created_at) VALUES (?,?,?,?,?,?,?)",
            (cust_ids[cid], None, user_ids[owner], method, content, next_t, fu_time))

    # ---------------- 客户关怀
    cares = [
        (1, "manager", "节日问候", "中秋佳节送上节日祝福与礼品", days_ago_str(25)),
        (3, "manager", "售后回访", "系统上线一个月回访，运行稳定", days_ago_str(12)),
        (8, "sales", "节日问候", "教师节祝福并沟通合作进展", days_ago_str(60)),
        (2, "sales", "优惠活动", "推送年末软件优惠活动信息", days_ago_str(7)),
        (6, "sales2", "生日关怀", "客户联系人冯雪生日祝福", days_ago_str(18)),
    ]
    for cid, owner, ctype, content, cdate in cares:
        conn.execute(
            "INSERT INTO cares (customer_id, user_id, type, content, care_date, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (cust_ids[cid], user_ids[owner], ctype, content, cdate, now))

    # ---------------- 销售机会
    opps = [
        ("华宇CRM二期升级项目", 1, 150000, "方案报价", 60, days_ago_str(20), "manager", 1),
        ("创新电子进销存系统", 3, 80000, "需求确认", 40, days_ago_str(15), "manager", 1),
        ("蓝海官网建设", 2, 30000, "初步接洽", 20, days_ago_str(10), "sales", 1),
        ("金陵教育集团多校区CRM", 8, 98000, "商务谈判", 80, days_ago_str(5), "sales", 1),
        ("光谷软件官网项目", 7, 15000, "输单", 0, days_ago_str(90), "manager", 0),
    ]
    for name, cid, amount, stage, prob, expect, owner, status in opps:
        conn.execute(
            "INSERT INTO opportunities (customer_id, name, amount, stage, probability, "
            "expected_date, user_id, status, description, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (cust_ids[cid], name, amount, stage, prob, expect, user_ids[owner], status, "", now))

    # ---------------- 订单 + 明细（金额程序化计算，保证一致）
    orders = [
        ("SO20251115001", 1, "已完成", days_ago_str(20), "一期项目验收通过", [
            ("CRM企业版", 1), ("实施部署服务", 1), ("数据迁移服务", 1)]),
        ("SO20251128002", 3, "已审核", days_ago_str(7), "", [
            ("防火墙设备", 2), ("云服务器-标准型", 3)]),
        ("SO20251201003", 8, "待审核", days_ago_str(4), "等待客户确认合同", [
            ("CRM标准版", 1)]),
        ("SO20250920004", 7, "已完成", days_ago_str(76), "", [
            ("企业官网定制", 1), ("员工培训服务", 1)]),
    ]
    for order_no, cid, status, odate, remark, items in orders:
        total = 0.0
        for pname, qty in items:
            p = conn.execute("SELECT price FROM products WHERE name=?", (pname,)).fetchone()
            total += p["price"] * qty
        conn.execute(
            "INSERT INTO orders (order_no, customer_id, opportunity_id, user_id, total_amount, "
            "status, order_date, remark, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (order_no, cust_ids[cid], None, user_ids["manager"], total, status, odate, remark, odate))
        oid = conn.execute("SELECT id FROM orders WHERE order_no=?", (order_no,)).fetchone()[0]
        for pname, qty in items:
            p = conn.execute("SELECT id, price FROM products WHERE name=?", (pname,)).fetchone()
            subtotal = p["price"] * qty
            conn.execute(
                "INSERT INTO order_items (order_id, product_id, product_name, price, quantity, "
                "subtotal) VALUES (?,?,?,?,?,?)",
                (oid, p["id"], pname, p["price"], qty, subtotal))

    # ---------------- 客户转移
    conn.execute(
        "INSERT INTO transfers (customer_id, from_user_id, to_user_id, reason, transfer_by, "
        "created_at) VALUES (?,?,?,?,?,?)",
        (cust_ids[4], user_ids["manager"], user_ids["sales2"], "区域销售责任调整",
         user_ids["admin"], days_ago_str(30)))

    # ---------------- 流失记录
    conn.execute(
        "INSERT INTO loss_records (customer_id, type, reason, operator_id, created_at) "
        "VALUES (?,?,?,?,?)",
        (cust_ids[7], "确认流失", "客户项目预算取消，终止合作", user_ids["manager"], days_ago_str(100)))
    conn.execute(
        "INSERT INTO loss_records (customer_id, type, reason, operator_id, created_at) "
        "VALUES (?,?,?,?,?)",
        (cust_ids[5], "流失预警", "自动规则：超过 30 天未跟进", None, days_ago_str(5)))

    # ---------------- 服务记录
    services = [
        ("系统使用咨询", "咨询", "咨询报表导出与权限设置问题", "已完成", "manager",
         "已电话解答并发送操作手册", "客户对响应速度表示满意", days_ago_str(15)),
        ("订单发票问题", "投诉", "发票信息有误需要重开", "处理中", "sales2",
         "已联系财务重新开具", "", days_ago_str(6)),
        ("培训时间安排", "建议", "希望分批安排员工培训", "处理中", "manager",
         "", "", days_ago_str(3)),
        ("数据导入报错", "报修", "Excel 导入客户数据时提示格式错误", "待处理", None,
         "", "", days_ago_str(1)),
    ]
    for title, stype, content, status, assignee, result, feedback, d in services:
        conn.execute(
            "INSERT INTO services (customer_id, title, type, content, status, assignee_id, "
            "handler_result, feedback, created_by, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (cust_ids[2] if title == "数据导入报错" else
             cust_ids[1] if title == "系统使用咨询" else
             cust_ids[4] if title == "订单发票问题" else cust_ids[8],
             title, stype, content, status,
             user_ids[assignee] if assignee else None,
             result, feedback, user_ids["sales"], d, d))

    # ---------------- 操作日志（种子）
    for m, a, dt in [("系统", "初始化", "创建演示数据"), ("登录", "登录系统", "用户 admin 首次部署演示")]:
        conn.execute(
            "INSERT INTO operation_logs (user_id, username, module, action, detail, ip, created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (user_ids["admin"], "admin", m, a, dt, "127.0.0.1", now))
