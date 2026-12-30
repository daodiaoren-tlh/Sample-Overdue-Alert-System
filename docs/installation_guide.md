# 检验科标本超时未检预警软件 - 安装部署指南

## 目录

1. [系统概述](#系统概述)
2. [环境要求](#环境要求)
3. [准备工作](#准备工作)
4. [后端部署](#后端部署)
5. [前端部署](#前端部署)
6. [数据库配置](#数据库配置)
7. [环境变量配置](#环境变量配置)
8. [服务启动](#服务启动)
9. [初始化配置](#初始化配置)
10. [部署验证](#部署验证)
11. [常见问题排查](#常见问题排查)
12. [附录](#附录)

## 系统概述

检验科标本超时未检预警软件是一套专为医院检验科设计的标本管理和超时预警系统，旨在提高检验效率，减少标本超时未检的情况发生。本部署指南将详细说明系统的安装步骤、环境配置和启动方法。

## 环境要求

### 硬件要求

| 组件 | 最低配置 | 推荐配置 | 说明 |
|------|----------|----------|------|
| 服务器 | CPU: 4核<br>内存: 8GB<br>磁盘: 500GB | CPU: 8核<br>内存: 16GB<br>磁盘: 1TB | 生产环境建议使用SSD存储 |
| 客户端 | CPU: 2核<br>内存: 4GB<br>浏览器: Chrome 70+ | CPU: 4核<br>内存: 8GB<br>浏览器: Chrome 90+ | 支持IE 11+、Firefox 60+等主流浏览器 |

### 软件要求

| 组件 | 版本要求 | 用途 |
|------|----------|------|
| Python | 3.8+ | 后端开发语言 |
| Django | 3.2+ | 后端Web框架 |
| Node.js | 16.x LTS | 前端开发环境 |
| npm | 8.x+ | Node.js包管理器 |
| PostgreSQL | 12.0+ | 主数据库 |
| Redis | 6.0+ | 缓存和消息队列 |
| Nginx | 1.18+ | Web服务器和反向代理 |
| Docker | 20.10+ | 容器化部署 |
| Docker Compose | 2.0+ | 容器编排 |

### 网络要求

- 服务器需要可访问互联网（用于安装依赖包）
- 客户端和服务器之间的网络延迟建议小于100ms
- 支持HTTPS协议，确保数据传输安全

## 准备工作

### 1. 服务器准备

1. 确保服务器操作系统已更新到最新版本
2. 配置防火墙规则，开放必要的端口（80、443、8000等）
3. 创建专门的系统用户（例如`sample_alert`）来运行应用程序

```bash
# 创建系统用户
useradd -m sample_alert
passwd sample_alert

# 为用户添加sudo权限
usermod -aG sudo sample_alert
```

### 2. 依赖软件安装

**Ubuntu/Debian系统**：

```bash
# 更新软件包
apt update && apt upgrade -y

# 安装必要的软件包
apt install -y git python3-pip python3-venv postgresql postgresql-contrib redis-server nginx
docker.io docker-compose
```

**CentOS/RHEL系统**：

```bash
# 更新软件包
yum update -y

# 安装EPEL仓库
yum install -y epel-release

# 安装必要的软件包
yum install -y git python3-pip python3-virtualenv postgresql-server postgresql-contrib redis nginx
docker docker-compose

# 初始化PostgreSQL
postgresql-setup --initdb
systemctl start postgresql
systemctl enable postgresql
```

### 3. 数据库准备

1. 创建PostgreSQL数据库和用户：

```bash
# 切换到postgres用户
su - postgres

# 创建数据库用户
createuser sample_alert_user --pwprompt

# 创建数据库
createdb sample_alert_db --owner=sample_alert_user

# 退出postgres用户
exit
```

2. 配置PostgreSQL远程访问（可选）：

编辑`/etc/postgresql/[版本]/main/pg_hba.conf`文件，添加以下行：

```
# 允许远程连接
host    all             all             0.0.0.0/0               md5
```

编辑`/etc/postgresql/[版本]/main/postgresql.conf`文件，修改：

```
listen_addresses = '*'
```

重启PostgreSQL服务：

```bash
systemctl restart postgresql
```

## 后端部署

### 1. 获取源代码

```bash
# 切换到应用目录
cd /opt

# 克隆代码库
git clone https://github.com/your-organization/sample_alert_system.git
cd sample_alert_system/backend
```

### 2. 创建虚拟环境

```bash
# 创建虚拟环境
python3 -m venv venv

# 激活虚拟环境
source venv/bin/activate

# 升级pip
pip install --upgrade pip
```

### 3. 安装依赖包

```bash
# 安装项目依赖
pip install -r requirements.txt
```

### 4. 数据库迁移

```bash
# 运行数据库迁移
python manage.py migrate

# 创建超级用户
python manage.py createsuperuser
```

### 5. 配置后端服务

创建uWSGI配置文件`/opt/sample_alert_system/backend/sample_alert.ini`：

```ini
[uwsgi]
# 项目目录
chdir = /opt/sample_alert_system/backend

# Python虚拟环境
home = /opt/sample_alert_system/backend/venv

# Django的wsgi文件
module = sample_alert_system.wsgi

# master
master = true

# 进程数
processes = 4

# 线程数
threads = 2

# uwsgi监听的socket
# socket = 127.0.0.1:8000

# 使用Unix socket
socket = /opt/sample_alert_system/backend/sample_alert.sock
chmod-socket = 666
chown-socket = www-data:www-data

# 启用thunder-lock
thunder-lock = true

# 日志文件
logto = /opt/sample_alert_system/backend/logs/uwsgi.log

# 守护进程
daemonize = /opt/sample_alert_system/backend/logs/uwsgi.log

# 清理旧的socket文件
vacuum = true
```

创建日志目录：

```bash
mkdir -p logs
touch logs/uwsgi.log
```

## 前端部署

### 1. 获取前端代码

```bash
# 切换到前端目录
cd /opt/sample_alert_system/frontend
```

### 2. 安装依赖包

```bash
# 安装npm依赖
npm install
```

### 3. 构建前端项目

```bash
# 开发环境构建
npm run build:dev

# 生产环境构建
npm run build:prod
```

## 数据库配置

### 1. 数据库连接配置

编辑后端项目中的数据库配置文件`/opt/sample_alert_system/backend/sample_alert_system/settings.py`：

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'sample_alert_db',
        'USER': 'sample_alert_user',
        'PASSWORD': 'your_password',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}
```

### 2. 初始化数据

```bash
# 初始化系统数据
python manage.py loaddata initial_data.json
```

## 环境变量配置

创建环境变量文件`/opt/sample_alert_system/backend/.env`：

```env
# 数据库配置
DB_NAME=sample_alert_db
DB_USER=sample_alert_user
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=5432

# Redis配置
REDIS_URL=redis://localhost:6379/0

# Django配置
SECRET_KEY=your_secret_key
DEBUG=False
ALLOWED_HOSTS=your_domain.com,127.0.0.1,localhost

# 邮件配置
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=your_email@example.com
EMAIL_HOST_PASSWORD=your_email_password
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=your_email@example.com

# 日志配置
LOG_LEVEL=INFO
```

## 服务启动

### 1. 配置Nginx

创建Nginx配置文件`/etc/nginx/sites-available/sample_alert`：

```nginx
server {
    listen 80;
    server_name your_domain.com www.your_domain.com;
    root /opt/sample_alert_system/frontend/dist;

    # 前端静态资源
    location / {
        try_files $uri $uri/ /index.html;
    }

    # 后端API代理
    location /api {
        include uwsgi_params;
        uwsgi_pass unix:/opt/sample_alert_system/backend/sample_alert.sock;
    }

    # 静态文件代理
    location /static/ {
        alias /opt/sample_alert_system/backend/staticfiles/;
    }

    # 媒体文件代理
    location /media/ {
        alias /opt/sample_alert_system/backend/media/;
    }
}
```

启用站点并重启Nginx：

```bash
# 启用站点
ln -s /etc/nginx/sites-available/sample_alert /etc/nginx/sites-enabled/

# 测试Nginx配置
nginx -t

# 重启Nginx
systemctl restart nginx
```

### 2. 启动uWSGI服务

```bash
# 激活虚拟环境
source venv/bin/activate

# 启动uWSGI
uwsgi --ini sample_alert.ini
```

### 3. 配置Supervisor（可选）

安装Supervisor：

```bash
apt install -y supervisor
```

创建Supervisor配置文件`/etc/supervisor/conf.d/sample_alert.conf`：

```ini
[program:sample_alert]
command=/opt/sample_alert_system/backend/venv/bin/uwsgi --ini /opt/sample_alert_system/backend/sample_alert.ini
directory=/opt/sample_alert_system/backend
user=sample_alert
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/opt/sample_alert_system/backend/logs/supervisor.log
```

更新Supervisor配置：

```bash
supervisorctl reread
supervisorctl update
supervisorctl start sample_alert
```

## 初始化配置

1. 访问系统管理后台：`http://your_domain.com/api/admin`
2. 使用之前创建的超级用户账号登录
3. 完成以下初始配置：
   - 添加系统用户和角色
   - 配置科室信息
   - 设置检验项目和超时阈值
   - 配置通知规则
   - 导入初始标本数据（可选）

## 部署验证

### 1. 前端验证

访问系统主页：`http://your_domain.com`，检查：
- 页面是否正常加载
- 登录功能是否正常
- 主要功能模块是否可访问

### 2. 后端验证

- 检查API接口是否正常响应：`http://your_domain.com/api/health`
- 验证数据库连接是否正常
- 检查日志文件是否有错误信息

### 3. 功能验证

- 创建测试标本，验证全流程
- 测试预警触发和通知功能
- 验证统计报表生成功能
- 测试用户权限控制功能

## 常见问题排查

### 1. 服务启动失败

- 检查端口是否被占用：`netstat -tulpn | grep 8000`
- 检查日志文件中的错误信息
- 验证配置文件路径和权限

### 2. 数据库连接失败

- 确认数据库服务是否运行：`systemctl status postgresql`
- 验证数据库凭证是否正确
- 检查防火墙是否阻止连接

### 3. Nginx错误

- 检查Nginx配置文件语法：`nginx -t`
- 查看Nginx错误日志：`tail -f /var/log/nginx/error.log`
- 确认文件权限设置正确

### 4. 前端页面加载问题

- 清除浏览器缓存后重试
- 检查前端构建是否成功完成
- 确认Nginx配置中的静态文件路径正确

### 5. API访问权限问题

- 检查Django权限配置
- 验证用户角色和权限设置
- 检查CORS配置是否正确

## 附录

### A. Docker部署方案

创建Docker Compose配置文件`/opt/sample_alert_system/docker-compose.yml`：

```yaml
version: '3'

services:
  db:
    image: postgres:13
    volumes:
      - postgres_data:/var/lib/postgresql/data/
    environment:
      - POSTGRES_DB=sample_alert_db
      - POSTGRES_USER=sample_alert_user
      - POSTGRES_PASSWORD=your_password

  redis:
    image: redis:6
    volumes:
      - redis_data:/data

  backend:
    build: ./backend
    command: uwsgi --ini sample_alert.ini
    volumes:
      - ./backend:/app
      - static_volume:/app/staticfiles
      - media_volume:/app/media
    depends_on:
      - db
      - redis
    environment:
      - DB_NAME=sample_alert_db
      - DB_USER=sample_alert_user
      - DB_PASSWORD=your_password
      - DB_HOST=db
      - REDIS_URL=redis://redis:6379/0

  frontend:
    build: ./frontend
    volumes:
      - ./frontend:/app
      - ./frontend/dist:/app/dist
    depends_on:
      - backend

  nginx:
    image: nginx:1.18
    volumes:
      - ./nginx/conf.d:/etc/nginx/conf.d
      - static_volume:/app/static
      - media_volume:/app/media
    ports:
      - "80:80"
    depends_on:
      - frontend
      - backend

volumes:
  postgres_data:
  redis_data:
  static_volume:
  media_volume:
```

运行Docker Compose：

```bash
docker-compose up -d
```

### B. 配置SSL证书

使用Let's Encrypt配置SSL证书：

```bash
# 安装Certbot
apt install -y certbot python3-certbot-nginx

# 配置SSL证书
certbot --nginx -d your_domain.com -d www.your_domain.com

# 自动更新证书配置
echo "0 0,12 * * * root python3 -c 'import random; import time; time.sleep(random.random() * 3600)' && certbot renew -q" | tee -a /etc/crontab > /dev/null
```

### C. 性能优化建议

1. 数据库优化：
   - 为常用查询字段创建索引
   - 定期进行数据库维护（VACUUM、ANALYZE）
   - 考虑使用连接池

2. 应用优化：
   - 启用Django缓存
   - 使用GZip压缩
   - 优化静态文件加载

3. 服务器优化：
   - 根据负载调整uWSGI进程和线程数
   - 配置Nginx缓存
   - 使用CDN分发静态资源

### D. 安全加固措施

1. 网络安全：
   - 启用HTTPS
   - 配置防火墙规则，限制访问
   - 定期更新系统和软件

2. 应用安全：
   - 使用强密码策略
   - 启用CSRF保护
   - 定期进行安全审计
   - 限制用户权限

3. 数据安全：
   - 定期备份数据库
   - 敏感数据加密存储
   - 实施访问日志审计

通过遵循本安装部署指南，您可以顺利地将检验科标本超时未检预警软件部署到生产环境。如果在部署过程中遇到任何问题，请参考常见问题排查部分或联系技术支持团队获取帮助。