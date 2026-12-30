# 使用官方Python基础镜像
FROM python:3.9-slim-buster

# 设置工作目录
WORKDIR /app

# 设置环境变量
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# 安装系统依赖
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc python3-dev libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# 复制requirements.txt并安装Python依赖
COPY requirements.txt /app/
RUN pip install --upgrade pip && pip install -r requirements.txt

# 复制项目代码
COPY . /app/

# 创建静态文件目录
RUN mkdir -p staticfiles media logs

# 运行数据库迁移和收集静态文件（在实际部署时可能会在启动脚本中执行）
RUN python manage.py collectstatic --noinput

# 暴露端口
EXPOSE 8000

# 设置启动命令
CMD ["uwsgi", "--ini", "sample_alert.ini"]