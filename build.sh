#!/bin/bash

# 标本超时未检预警软件构建脚本
# 用于自动化构建、测试和部署整个系统

# 颜色定义
GREEN="\033[0;32m"
YELLOW="\033[1;33m"
RED="\033[0;31m"
NC="\033[0m" # No Color

echo -e "${GREEN}==============================================${NC}"
echo -e "${GREEN}  标本超时未检预警软件构建脚本  ${NC}"
echo -e "${GREEN}==============================================${NC}"

# 检查是否安装了必要的工具
check_requirements() {
    echo -e "${YELLOW}检查依赖工具...${NC}"
    
    # 检查Docker
    if ! command -v docker &> /dev/null; then
        echo -e "${RED}错误: Docker未安装，请先安装Docker。${NC}"
        exit 1
    fi
    
    # 检查Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        echo -e "${RED}错误: Docker Compose未安装，请先安装Docker Compose。${NC}"
        exit 1
    fi
    
    echo -e "${GREEN}依赖工具检查完成！${NC}"
}

# 加载环境变量
load_env() {
    echo -e "${YELLOW}加载环境变量...${NC}"
    
    if [ -f ".env" ]; then
        export $(cat .env | grep -v '^#' | xargs)
        echo -e "${GREEN}环境变量已加载。${NC}"
    else
        echo -e "${YELLOW}警告: .env文件不存在，将使用默认配置。${NC}"
        if [ -f ".env.example" ]; then
            echo -e "${YELLOW}复制.env.example到.env...${NC}"
            cp .env.example .env
            export $(cat .env | grep -v '^#' | xargs)
            echo -e "${GREEN}已从.env.example创建.env文件。${NC}"
        fi
    fi
}

# 清理旧的构建文件
clean_build() {
    echo -e "${YELLOW}清理旧的构建文件...${NC}"
    
    # 停止并删除旧的容器
    echo -e "${YELLOW}停止并删除旧的容器...${NC}"
    docker-compose down -v --remove-orphans 2>/dev/null || true
    
    # 删除旧的镜像
    if [ "$1" = "--clean-images" ]; then
        echo -e "${YELLOW}删除旧的镜像...${NC}"
        docker rmi sample_alert_system_backend sample_alert_system_frontend 2>/dev/null || true
    fi
    
    echo -e "${GREEN}清理完成！${NC}"
}

# 构建前端
build_frontend() {
    echo -e "${YELLOW}构建前端应用...${NC}"
    
    cd frontend
    
    # 安装依赖
    echo -e "${YELLOW}安装前端依赖...${NC}"
    if ! npm install; then
        echo -e "${RED}错误: 前端依赖安装失败！${NC}"
        cd ..
        exit 1
    fi
    
    # 构建前端
    echo -e "${YELLOW}编译前端代码...${NC}"
    if ! npm run build:prod; then
        echo -e "${RED}错误: 前端构建失败！${NC}"
        cd ..
        exit 1
    fi
    
    cd ..
    echo -e "${GREEN}前端构建完成！${NC}"
}

# 构建后端
build_backend() {
    echo -e "${YELLOW}构建后端应用...${NC}"
    
    cd backend
    
    # 创建虚拟环境
    if [ ! -d "venv" ]; then
        echo -e "${YELLOW}创建Python虚拟环境...${NC}"
        python3 -m venv venv
    fi
    
    # 激活虚拟环境
    echo -e "${YELLOW}激活虚拟环境...${NC}"
    source venv/bin/activate
    
    # 安装依赖
    echo -e "${YELLOW}安装后端依赖...${NC}"
    if ! pip install --upgrade pip && pip install -r requirements.txt; then
        echo -e "${RED}错误: 后端依赖安装失败！${NC}"
        deactivate
        cd ..
        exit 1
    fi
    
    # 运行测试
    if [ "$1" = "--with-tests" ]; then
        echo -e "${YELLOW}运行后端测试...${NC}"
        if ! python manage.py test; then
            echo -e "${RED}错误: 后端测试失败！${NC}"
            deactivate
            cd ..
            exit 1
        fi
    fi
    
    deactivate
    cd ..
    echo -e "${GREEN}后端构建完成！${NC}"
}

# 使用Docker Compose构建和启动
build_with_docker() {
    echo -e "${YELLOW}使用Docker Compose构建和启动应用...${NC}"
    
    # 构建镜像
    echo -e "${YELLOW}构建Docker镜像...${NC}"
    if ! docker-compose build; then
        echo -e "${RED}错误: Docker镜像构建失败！${NC}"
        exit 1
    fi
    
    # 启动应用
    echo -e "${YELLOW}启动应用服务...${NC}"
    if ! docker-compose up -d; then
        echo -e "${RED}错误: 应用启动失败！${NC}"
        exit 1
    fi
    
    echo -e "${GREEN}Docker构建和启动完成！${NC}"
    echo -e "${GREEN}服务正在运行中...${NC}"
    echo -e "${YELLOW}访问地址: http://localhost${NC}"
    echo -e "${YELLOW}API地址: http://localhost:8000/api${NC}"
}

# 等待服务启动并检查状态
check_services() {
    echo -e "${YELLOW}检查服务状态...${NC}"
    
    # 等待数据库服务启动
    echo -e "${YELLOW}等待数据库服务就绪...${NC}"
    for i in {1..30}; do
        if docker-compose exec -T db pg_isready -U sample_alert_user -d sample_alert_db &> /dev/null; then
            echo -e "${GREEN}数据库服务就绪！${NC}"
            break
        fi
        if [ $i -eq 30 ]; then
            echo -e "${RED}错误: 数据库服务启动超时！${NC}"
            exit 1
        fi
        sleep 1
    done
    
    # 等待后端服务启动
    echo -e "${YELLOW}等待后端服务就绪...${NC}"
    for i in {1..30}; do
        if curl -s http://localhost:8000/api/health > /dev/null; then
            echo -e "${GREEN}后端服务就绪！${NC}"
            break
        fi
        if [ $i -eq 30 ]; then
            echo -e "${RED}错误: 后端服务启动超时！${NC}"
            exit 1
        fi
        sleep 1
    done
    
    # 等待前端服务启动
    echo -e "${YELLOW}等待前端服务就绪...${NC}"
    for i in {1..30}; do
        if curl -s http://localhost > /dev/null; then
            echo -e "${GREEN}前端服务就绪！${NC}"
            break
        fi
        if [ $i -eq 30 ]; then
            echo -e "${RED}错误: 前端服务启动超时！${NC}"
            exit 1
        fi
        sleep 1
    done
    
    echo -e "${GREEN}所有服务状态检查完成！${NC}"
}

# 显示容器状态
display_status() {
    echo -e "${YELLOW}显示容器状态...${NC}"
    docker-compose ps
    echo -e "${GREEN}容器状态显示完成！${NC}"
}

# 显示日志
display_logs() {
    echo -e "${YELLOW}显示服务日志...${NC}"
    docker-compose logs -f
}

# 初始化数据库
init_database() {
    echo -e "${YELLOW}初始化数据库...${NC}"
    
    # 创建初始化脚本目录
    mkdir -p backend/init_db
    
    # 创建初始化SQL脚本
    cat > backend/init_db/init.sql << 'EOF'
-- 创建数据库扩展
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS btree_gin;

-- 授予用户权限
GRANT ALL PRIVILEGES ON DATABASE sample_alert_db TO sample_alert_user;
EOF
    
    echo -e "${GREEN}数据库初始化脚本已创建！${NC}"
}

# 主函数
main() {
    # 解析命令行参数
    CLEAN_IMAGES=false
    RUN_TESTS=false
    
    while [ $# -gt 0 ]; do
        case $1 in
            --clean-images)
                CLEAN_IMAGES=true
                shift
                ;;
            --with-tests)
                RUN_TESTS=true
                shift
                ;;
            --logs)
                DISPLAY_LOGS=true
                shift
                ;;
            --help | -h)
                echo "用法: ./build.sh [选项]"
                echo "选项:"
                echo "  --clean-images   清理旧的Docker镜像"
                echo "  --with-tests     运行测试"
                echo "  --logs           显示服务日志"
                echo "  --help, -h       显示帮助信息"
                exit 0
                ;;
            *)
                echo -e "${RED}未知选项: $1${NC}"
                echo "使用 --help 查看帮助信息"
                exit 1
                ;;
        esac
    done
    
    # 执行构建流程
    check_requirements
    load_env
    
    if [ "$CLEAN_IMAGES" = true ]; then
        clean_build --clean-images
    else
        clean_build
    fi
    
    init_database
    
    if [ "$RUN_TESTS" = true ]; then
        build_backend --with-tests
    else
        build_backend
    fi
    
    build_frontend
    build_with_docker
    check_services
    display_status
    
    if [ "$DISPLAY_LOGS" = true ]; then
        display_logs
    fi
    
    echo -e "${GREEN}==============================================${NC}"
echo -e "${GREEN}  构建完成！系统已成功部署  ${NC}"
echo -e "${GREEN}==============================================${NC}"
}

# 执行主函数
main "$@"