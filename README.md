# 喜甜派对布置 · 管理工作台（V17）

面向派对布置工作室的轻量级订单与收支管理工作台（当前 **V17：Day to Day 字体与小天空 × 马卡龙派对票根**）。前端为单文件零框架 HTML，同时支持 **绿联云 NAS（UGOS Pro）Docker 全功能自托管** 与 **WorkBuddy 云端在线版**。

## 核心亮点（V17）

- **Day to Day 视觉语言 × 全站马卡龙色系**：
  - 引入 `Plus Jakarta Sans` 字体、双色大标题（深墨 + 半透明柔墨）、日出小方块眉标与暖阳胶囊投影。
  - **「近 7 天小天空」排期条**：每天是一小块马卡龙晨昏渐变天空，点有单日期直接筛选，点空档日期自动预填录单日期。
- **实体派对票根卡片**：
  - 每笔订单都是一张活动入场券——左侧马卡龙副券显示 `PASS`、日期与条形码（晴空蓝=待沟通 / 薰衣草紫=已报价 / 蜜桃粉=已收定金 / 开心果薄荷=布置完成 / 奶油柠檬=已结算），右侧显示票号 `NO.xxxx`、状态章、总价/已收/尾款与快捷操作；录单页右侧实时生成票根预览。
  - 全站下拉选择框升级为 `18px` 圆角毛玻璃浮层菜单（彻底解决原生方角与双箭头问题）。
- **精准收支与尾款核算**：
  - `订单总价 = 报价 + (勾选需出城费 ? 出城费金额 : 0)`
  - `已收定金`：实收计入定金金额，差额计入待收尾款
  - `布置完成` / `已结算`：视为尾款已收清，整单总价计入实收总收入，待收尾款归零
  - `待沟通` / `已报价`：仅作意向单参考，不计入实收与净利润；`已取消` 不计入任何统计
  - 支持 **全部 / 本月 / 近 3 月 / 近 6 月 / 本年** 切换查看 KPI、到账进度条、近 6 个月趋势图（悬停查看明细）、支出构成与支出编辑。
- **NAS 独立后端与稳定性增强**：
  - Flask + Waitress + SQLite（WAL 模式 + 线程锁防并发锁库），新增 `/api/health` 健康检查接口。
  - 修复编辑订单无法清空已填字段、清空示例后重启容器复活示例、空日期降序置顶、上传后缀校验与本机自写重复轮询等问题。

## 目录结构

```text
xitian-party-workspace/
├── xitian-party-workspace.html   # V17 单文件前端源（云端/本地通用）
├── overview.md                   # V4 → V17 版本迭代记录
├── nas-deploy-full/              # 【推荐】绿联云 NAS 独立全功能版（Flask + Waitress + SQLite）
│   ├── app.py                    # 本地后端 API（/api/*、/uploads/*、/api/health）
│   ├── static/
│   │   ├── index.html            # 自动注入 adapter.js 的 V17 页面
│   │   └── adapter.js            # 本地数据适配器（多设备同步 + 断线重连）
│   ├── Dockerfile
│   ├── docker-compose.yml        # 默认映射 8088 端口，持久化 ./data
│   └── 部署说明.md
└── nas-deploy/                   # 早期纯静态 Nginx 离线预览方案
```

## 快速部署 / 更新到绿联云 NAS

详见 [nas-deploy-full/部署说明.md](nas-deploy-full/部署说明.md)：

- **旧版无损更新**：保留原 `data/` 目录不动，仅覆盖 `app.py`、`static/index.html`、`static/adapter.js`，在 UGOS Docker 项目中重新构建启动（或 SSH 执行 `docker compose up -d --build`）。
- **全新部署**：上传整个 `nas-deploy-full/` 到 NAS 并在 UGOS **Docker → 项目** 中创建启动，访问 `http://NAS局域网IP:8088`（健康检查：`/api/health`）。
