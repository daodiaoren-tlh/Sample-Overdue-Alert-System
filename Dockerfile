# 使用Python 3.9作为基础镜像
FROM python:3.9-slim-buster

# 设置工作目录
WORKDIR /app

# 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DEBIAN_FRONTEND=noninteractive

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    default-libmysqlclient-dev \
    libpq-dev \
    libssl-dev \
    libffi-dev \
    python3-dev \
    build-essential \
    pkg-config \
    netcat-openbsd \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 升级pip
RUN pip install --upgrade pip

# 复制requirements文件
COPY sample_alert_system/backend/requirements.txt .

# 安装Python依赖
RUN pip install -r requirements.txt

# 复制应用代码
COPY sample_alert_system/backend /app/backend

# 创建日志目录
RUN mkdir -p /app/logs && chmod 775 /app/logs

# 创建静态文件和媒体文件目录
RUN mkdir -p /app/staticfiles /app/media && chmod -R 775 /app/staticfiles /app/media

# 设置工作目录为backend
WORKDIR /app/backend

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8000/health/ || exit 1

# 暴露端口
EXPOSE 8000

# 默认命令
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
