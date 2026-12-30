# 检验科标本超时未检预警软件 | Sample Overdue Alert System

一款专为医院检验科设计的标本全流程管理与超时预警系统，自动记录标本采集、接收、检验等关键节点时间，按标本类型与检验项目配置个性化超时阈值，实现"即将超时 / 已超时"多级预警与多渠道通知 🏥🧪


## 🌟 项目核心亮点
- 🔹 **标本全生命周期管理**：覆盖标本录入、状态流转（待检验 → 检验中 → 已完成 / 已取消）、批量导入导出与状态历史追溯
- 🔹 **灵活的超时规则**：支持全局规则 + 按标本类型（急诊 / 常规 / 特殊）与检验项目（生化 / 免疫 / 微生物）的个性化阈值，规则支持优先级、版本历史与复制
- 🔹 **多级超时预警**：即将超时（will_timeout）/ 已超时（timed_out）两类预警，正常 / 紧急两级优先级
- 🔹 **多渠道通知**：系统内消息、邮件、短信、企业微信推送，可按角色 / 科室配置接收人
- 🔹 **数据统计分析**：超时率趋势、科室超时排名、检验项目分布、处理效率等多维度报表与可视化
- 🔹 **完善的权限体系**：基于 RBAC 的角色权限（系统管理员 / 科室主任 / 检验技师），接口级权限控制


## 核心技术栈
### 后端
- **Web 框架**：Django 4.2+、Django REST Framework 3.14+
- **数据库**：PostgreSQL 14.x（兼容 MySQL 8.0+）
- **缓存 / 会话**：Redis 7.0+
- **任务队列**：Celery 5.3+（定时超时判定、预警推送、报表生成）
- **认证**：JWT + RBAC
- **部署**：Gunicorn 20.1+、Nginx 1.24+、Docker / Docker Compose、GitHub Actions CI/CD

### 前端
- **框架**：Vue.js 3.x + Vue Router 4.x + Pinia 2.x
- **UI**：Element Plus 2.3+
- **图表**：ECharts 5.4+
- **通信**：Axios 1.3+、WebSocket（实时预警推送）
- **构建**：Vite 4.x

### 核心业务模块
- 🧫 **标本管理**：单条 / 批量录入、状态跟踪与历史、组合查询、批量更新与导出
- ⏱️ **超时规则**：个性化阈值配置、规则匹配与优先级、规则历史与回滚
- 🚨 **预警管理**：预警自动生成、分级、多渠道通知、处理闭环
- 📊 **统计分析**：超时 / 效率 / 业务量统计，趋势图、柱状图、饼图、排行榜
- 🛠️ **系统管理**：用户管理、角色权限、系统配置与操作日志


## 🚀 快速开始
### 1. 克隆仓库
```bash
git clone https://github.com/daodiaoren-tlh/Sample-Overdue-Alert-System.git
cd Sample-Overdue-Alert-System
```

### 2. Docker Compose 一键启动（推荐）
```bash
cp .env.example .env        # 按需修改数据库、Redis、邮件等配置
docker-compose up -d --build
```

### 3. 本地开发方式
```bash
# 后端（Django）
cd backend
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver

# 前端（Vue 3）
cd frontend
npm install
npm run dev
```

> 仓库内同时包含完整项目源码目录 `sample_alert_system/`（backend / frontend / docs / scripts），以及 `docs/` 下的架构设计、API 文档、部署与用户手册，可按需参考。


## 操作指南
### 1. 标本录入与跟踪
1. 检验科工作人员接收标本后录入标本编号、患者信息、申请科室、采集时间、检验项目
2. 系统自动匹配超时规则并开始倒计时，标本列表实时显示"正常 / 即将超时 / 已超时"状态
3. 支持 Excel 批量导入，导入结果返回成功 / 失败统计与错误原因

### 2. 超时规则配置
1. 进入「规则管理」新建规则：选择适用范围（标本类型 + 检验项目）、设置超时阈值与预警节点
2. 设置提醒间隔与启用状态，个性化规则优先于全局规则生效

### 3. 预警处理与统计
1. 工作人员通过顶部铃铛 / 弹窗 / WebSocket 实时接收预警，进入「预警管理」处理
2. 在「统计分析」查看超时率趋势、科室排名与检验项目分布，导出报表


## 文件结构
```
Sample-Overdue-Alert-System/
├─ backend/                 # Django 后端（apps: accounts / samples / rules / alerts / statistics / system）
├─ frontend/                # Vue 3 前端
├─ sample_alert_system/     # 完整项目源码目录（backend、frontend、docs、scripts）
├─ docs/                    # 项目文档（架构设计、API 文档、安装 / 用户 / 运维手册）
├─ nginx/                   # Nginx 反向代理配置
├─ .github/workflows/       # GitHub Actions CI/CD 流水线
├─ .env.example             # 环境变量示例
├─ Dockerfile
├─ docker-compose.yml       # 容器编排（web / db / redis / celery / nginx）
├─ build.sh / package.sh    # 构建与打包脚本
├─ demo.html / index.html   # 前端演示页面
├─ VERSION.md               # 版本说明
├─ 技术选型分析.md          # 技术选型说明
└─ 项目目录结构规划.md      # 目录结构规划
```


## 常见问题（FAQ）
1. **Q：Docker 启动后无法访问页面？**
   A：检查 `.env` 中端口与域名配置是否正确，执行 `docker-compose ps` 确认各容器状态正常。

2. **Q：预警没有推送？**
   A：确认 Celery worker 与 Redis 均已启动，并在系统配置中检查邮件 / 短信 / 企业微信通知参数。

3. **Q：不同检验项目的超时时间不一样怎么配？**
   A：在「规则管理」中按"标本类型 + 检验项目"分别创建个性化规则，系统会按最精准匹配规则生效。

4. **Q：如何与医院 HIS / LIS 系统对接？**
   A：系统提供标准化 RESTful API（详见 `docs/api_documentation.md`），可通过接口同步标本信息与回传预警。


## 许可证
本项目采用 **MIT 许可证** 开源，允许商用、修改、分发及二次开发。
