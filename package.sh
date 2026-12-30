#!/bin/bash

# 标本超时未检预警软件打包脚本
# 用于生成最终的软件交付包

# 颜色定义
GREEN="\033[0;32m"
YELLOW="\033[1;33m"
RED="\033[0;31m"
NC="\033[0m" # No Color

# 项目名称和版本
PROJECT_NAME="标本超时未检预警软件"
VERSION="V1.0"
BUILD_DIR="build_${VERSION//./_}"
DIST_DIR="dist_${VERSION//./_}"

# 清理旧的构建文件
clean_old_builds() {
    echo -e "${YELLOW}清理旧的构建文件...${NC}"
    rm -rf "${BUILD_DIR}" "${DIST_DIR}" "${PROJECT_NAME} ${VERSION}.zip"
    echo -e "${GREEN}清理完成！${NC}"
}

# 创建构建目录
create_build_dirs() {
    echo -e "${YELLOW}创建构建目录...${NC}"
    mkdir -p "${BUILD_DIR}/backend"
    mkdir -p "${BUILD_DIR}/frontend"
    mkdir -p "${BUILD_DIR}/docs"
    mkdir -p "${BUILD_DIR}/config"
    mkdir -p "${DIST_DIR}"
    echo -e "${GREEN}构建目录创建完成！${NC}"
}

# 复制后端文件
copy_backend_files() {
    echo -e "${YELLOW}复制后端文件...${NC}"
    
    # 复制源代码
    cp -r backend/* "${BUILD_DIR}/backend/"
    
    # 复制Dockerfile
    cp backend/Dockerfile "${BUILD_DIR}/backend/"
    
    # 复制uWSGI配置
    cp backend/sample_alert.ini "${BUILD_DIR}/backend/"
    
    # 复制数据库初始化脚本
    cp -r backend/init_db "${BUILD_DIR}/backend/"
    
    # 复制数据库优化脚本
    cp backend/db_optimization.sql "${BUILD_DIR}/backend/"
    
    # 清理不必要的文件
    rm -rf "${BUILD_DIR}/backend/__pycache__"
    rm -rf "${BUILD_DIR}/backend/venv"
    rm -rf "${BUILD_DIR}/backend/*.pyc"
    rm -rf "${BUILD_DIR}/backend/*.log"
    
    echo -e "${GREEN}后端文件复制完成！${NC}"
}

# 复制前端文件
copy_frontend_files() {
    echo -e "${YELLOW}复制前端文件...${NC}"
    
    # 复制源代码
    cp -r frontend/* "${BUILD_DIR}/frontend/"
    
    # 复制Dockerfile和Nginx配置
    cp frontend/Dockerfile "${BUILD_DIR}/frontend/"
    cp frontend/nginx.conf "${BUILD_DIR}/frontend/"
    
    # 清理不必要的文件
    rm -rf "${BUILD_DIR}/frontend/node_modules"
    rm -rf "${BUILD_DIR}/frontend/dist"
    rm -rf "${BUILD_DIR}/frontend/.temp_cache"
    
    echo -e "${GREEN}前端文件复制完成！${NC}"
}

# 复制文档文件
copy_docs() {
    echo -e "${YELLOW}复制文档文件...${NC}"
    
    # 复制所有文档
    cp -r docs/* "${BUILD_DIR}/docs/"
    
    echo -e "${GREEN}文档文件复制完成！${NC}"
}

# 复制配置文件
copy_configs() {
    echo -e "${YELLOW}复制配置文件...${NC}"
    
    # 复制Docker Compose配置
    cp docker-compose.yml "${BUILD_DIR}/config/"
    
    # 复制环境变量模板
    cp .env.example "${BUILD_DIR}/config/"
    
    # 复制构建和打包脚本
    cp build.sh "${BUILD_DIR}/"
    cp package.sh "${BUILD_DIR}/"
    
    # 给脚本添加执行权限
    chmod +x "${BUILD_DIR}/build.sh"
    chmod +x "${BUILD_DIR}/package.sh"
    
    echo -e "${GREEN}配置文件复制完成！${NC}"
}

# 创建交付清单
create_delivery_list() {
    echo -e "${YELLOW}创建交付清单...${NC}"
    
    cat > "${BUILD_DIR}/交付清单.md" << EOF
# ${PROJECT_NAME} ${VERSION} - 交付清单

## 1. 系统概述

${PROJECT_NAME}是一款专为医院检验科设计的标本超时未检预警软件，旨在通过自动化监控和预警机制，确保标本能够及时得到处理，避免因标本超时导致的检验结果不准确或失效。

## 2. 交付内容

### 2.1 后端应用
- 完整的Django后端应用源码
- 数据库模型定义
- API接口实现
- 定时任务和预警逻辑
- Docker容器化配置

### 2.2 前端应用
- Vue.js前端应用源码
- 页面组件和交互逻辑
- 数据可视化图表
- 响应式设计支持
- Nginx部署配置

### 2.3 数据库
- PostgreSQL数据库结构
- 初始化脚本
- 优化配置

### 2.4 配置文件
- Docker Compose编排配置
- 环境变量模板
- uWSGI服务器配置
- Nginx反向代理配置

### 2.5 文档
- 用户手册
- 操作指南
- 安装部署指南
- 开发指南
- API文档
- 常见问题解答

### 2.6 脚本工具
- 构建脚本
- 打包脚本
- 数据库优化脚本

## 3. 部署要求

### 3.1 硬件要求
- CPU: 4核或更高
- 内存: 8GB或更高
- 存储: 50GB或更高可用空间
- 网络: 稳定的局域网环境

### 3.2 软件要求
- Docker 20.10+ 或更高版本
- Docker Compose 1.29+ 或更高版本
- 操作系统: Linux (Ubuntu 20.04+ / CentOS 8+), Windows Server 2019+ 或 macOS 11+

### 3.3 网络要求
- 开放端口: 80 (HTTP), 443 (HTTPS, 可选)
- 数据库端口: 5432 (PostgreSQL)
- Redis端口: 6379 (可选，用于缓存)

## 4. 安装部署步骤

1. 解压交付包
2. 配置环境变量 (`.env` 文件)
3. 运行构建脚本 (`./build.sh`)
4. 验证服务运行状态
5. 配置管理员账户

详细步骤请参考安装部署指南。

## 5. 技术支持

- 邮箱: support@samplealert.com
- 电话: 400-123-4567
- 服务时间: 周一至周五 9:00-18:00

## 6. 版本信息

- 版本号: ${VERSION}
- 发布日期: $(date +"%Y-%m-%d")
- 版权所有: © $(date +"%Y") 标本超时未检预警软件团队
EOF
    
    echo -e "${GREEN}交付清单创建完成！${NC}"
}

# 创建使用说明
create_readme() {
    echo -e "${YELLOW}创建使用说明...${NC}"
    
    cat > "${BUILD_DIR}/README.md" << EOF
# ${PROJECT_NAME} ${VERSION}

## 快速开始

### 1. 环境准备

确保您的系统已安装以下软件：
- Docker 20.10+
- Docker Compose 1.29+

### 2. 配置环境变量

复制环境变量模板并根据您的环境进行配置：

\`\`\`bash
cd ${BUILD_DIR}
cp config/.env.example .env
# 编辑.env文件，配置数据库连接等信息
\`\`\`

### 3. 构建和启动系统

使用提供的构建脚本启动系统：

\`\`\`bash
chmod +x build.sh
./build.sh
\`\`\`

### 4. 访问系统

系统启动后，可以通过以下地址访问：
- 前端界面: http://localhost
- API接口: http://localhost/api

### 5. 首次登录

默认管理员账户：
- 用户名: admin
- 密码: admin123

请登录后立即修改密码！

## 目录结构

- \`backend/\`: 后端Django应用
- \`frontend/\`: 前端Vue.js应用
- \`docs/\`: 系统文档
- \`config/\`: 配置文件
- \`build.sh\`: 构建脚本
- \`package.sh\`: 打包脚本
- \`交付清单.md\`: 详细的交付内容清单

## 文档

- [用户手册](docs/user_guide.md)
- [操作指南](docs/operation_manual.md)
- [安装部署指南](docs/installation_guide.md)
- [开发指南](docs/development_guide.md)
- [API文档](docs/api_documentation.md)
- [常见问题](docs/faq.md)

## 许可证

商业软件 - 保留所有权利
EOF
    
    echo -e "${GREEN}使用说明创建完成！${NC}"
}

# 压缩打包
compress_package() {
    echo -e "${YELLOW}压缩打包交付文件...${NC}"
    
    cd "${BUILD_DIR}"
    zip -r "../${DIST_DIR}/${PROJECT_NAME} ${VERSION}.zip" ./*
    cd ..
    
    echo -e "${GREEN}打包完成！生成文件: ${DIST_DIR}/${PROJECT_NAME} ${VERSION}.zip${NC}"
}

# 创建MD5校验文件
create_md5_checksum() {
    echo -e "${YELLOW}创建MD5校验文件...${NC}"
    
    if command -v md5sum &> /dev/null; then
        md5sum "${DIST_DIR}/${PROJECT_NAME} ${VERSION}.zip" > "${DIST_DIR}/${PROJECT_NAME} ${VERSION}.md5"
    elif command -v md5 &> /dev/null; then
        md5 "${DIST_DIR}/${PROJECT_NAME} ${VERSION}.zip" > "${DIST_DIR}/${PROJECT_NAME} ${VERSION}.md5"
    else
        echo -e "${YELLOW}警告: 未找到md5或md5sum命令，跳过MD5校验文件生成${NC}"
    fi
    
    echo -e "${GREEN}MD5校验文件创建完成！${NC}"
}

# 主函数
main() {
    echo -e "${GREEN}==============================================${NC}"
    echo -e "${GREEN}  ${PROJECT_NAME} ${VERSION} - 打包脚本  ${NC}"
    echo -e "${GREEN}==============================================${NC}"
    
    clean_old_builds
    create_build_dirs
    copy_backend_files
    copy_frontend_files
    copy_docs
    copy_configs
    create_delivery_list
    create_readme
    compress_package
    create_md5_checksum
    
    echo -e "${GREEN}==============================================${NC}"
    echo -e "${GREEN}  打包完成！  ${NC}"
    echo -e "${GREEN}==============================================${NC}"
    echo -e "${YELLOW}交付包位置: ${DIST_DIR}/${PROJECT_NAME} ${VERSION}.zip${NC}"
    echo -e "${YELLOW}请将此交付包提供给最终用户。${NC}"
}

# 执行主函数
main