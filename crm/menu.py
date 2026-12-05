# -*- coding: utf-8 -*-
"""侧边栏菜单定义（决策 D7：菜单按权限点动态渲染）。
菜单项带 perm 字段的，只有拥有该权限的用户可见。"""

MENUS = [
    {"title": "仪表盘", "icon": "bi-speedometer2", "perm": "dashboard:view",
     "url": "/dashboard", "children": []},
    {"title": "客户管理", "icon": "bi-people", "perm": "customer:view", "url": "",
     "children": [
         {"title": "客户列表", "url": "/customers", "perm": "customer:view"},
         {"title": "联系人管理", "url": "/contacts", "perm": "contact:view"},
         {"title": "跟进记录", "url": "/followups", "perm": "followup:view"},
         {"title": "客户关怀", "url": "/cares", "perm": "care:view"},
         {"title": "客户流失", "url": "/loss", "perm": "loss:view"},
         {"title": "客户转移", "url": "/transfers", "perm": "customer:transfer"},
     ]},
    {"title": "销售管理", "icon": "bi-graph-up-arrow", "perm": "opportunity:view",
     "url": "", "children": [
         {"title": "销售机会", "url": "/opportunities", "perm": "opportunity:view"},
         {"title": "订单管理", "url": "/orders", "perm": "order:view"},
         {"title": "产品管理", "url": "/products", "perm": "product:view"},
     ]},
    {"title": "服务管理", "icon": "bi-headset", "perm": "service:view",
     "url": "/services", "children": []},
    {"title": "统计报表", "icon": "bi-pie-chart-fill", "perm": "report:view",
     "url": "/reports", "children": []},
    {"title": "系统管理", "icon": "bi-gear", "perm": "user:view", "url": "",
     "children": [
         {"title": "用户管理", "url": "/users", "perm": "user:view"},
         {"title": "角色权限", "url": "/roles", "perm": "role:view"},
         {"title": "数据字典", "url": "/dict", "perm": "dict:view"},
         {"title": "操作日志", "url": "/logs", "perm": "log:view"},
         {"title": "文件管理", "url": "/files", "perm": "file:view"},
     ]},
]
