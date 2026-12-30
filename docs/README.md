# 检验科标本超时未检预警软件 V1.0

## 项目简介

检验科标本超时未检预警软件是一款专为医院检验科设计的标本管理和超时预警系统。该系统通过实时监控标本状态、自动计算处理时间，对可能超时的标本进行预警提醒，确保检验流程的及时性和准确性，提高检验质量和效率。

### 主要功能

- **标本管理**：标本信息录入、状态追踪、检验项目关联
- **超时预警**：多级预警机制，支持不同检验项目的个性化阈值设置
- **通知提醒**：多渠道通知（系统内、邮件、短信），确保及时处理
- **统计分析**：超时趋势分析、科室排名、检验项目统计
- **系统管理**：用户权限管理、科室管理、系统配置

### 技术架构

- **前端**：Vue.js + Element UI
- **后端**：Django + Django REST Framework
- **数据库**：MySQL
- **缓存**：Redis
- **任务队列**：Celery
- **部署**：Docker + Docker Compose

## 文档导航

### 系统架构文档

- [系统架构设计](architecture/system_architecture.md)
- [数据库设计](architecture/database_design.md)
- [API接口设计](architecture/api_design.md)

### 用户指南

- [快速入门](user_guide/quick_start.md)
- [标本管理操作手册](user_guide/sample_management.md)
- [预警管理操作手册](user_guide/alert_management.md)
- [统计分析使用指南](user_guide/statistics_guide.md)
- [系统管理配置指南](user_guide/system_admin.md)

### 开发指南

- [开发环境搭建](dev_guide/development_environment.md)
- [代码规范](dev_guide/code_standards.md)
- [测试指南](dev_guide/testing_guide.md)
- [部署说明](dev_guide/deployment_guide.md)

### API文档

- [API认证](api/auth.md)
- [标本管理API](api/samples.md)
- [预警管理API](api/alerts.md)
- [统计分析API](api/statistics.md)
- [系统管理API](api/system.md)

## 安装部署

请参考 [部署说明](dev_guide/deployment_guide.md) 文档了解系统的安装和部署步骤。

## 系统要求

### 硬件要求

- **服务器**：2核4G以上，推荐4核8G
- **存储**：至少50GB可用空间
- **网络**：稳定的网络连接

### 软件要求

- **操作系统**：Linux (Ubuntu 18.04+) 或 Windows Server 2016+
- **Docker**：19.03+ 及 Docker Compose 1.25+
- **浏览器**：Chrome 80+、Firefox 75+、Safari 13+、Edge 80+

## 支持与反馈

如有问题或建议，请通过以下方式联系我们：

- 技术支持邮箱：support@samplealert.com
- 联系电话：400-123-4567
- 项目GitHub仓库：[https://github.com/samplealert/system](https://github.com/samplealert/system)

## 许可协议

本项目采用 [MIT License](LICENSE) 开源协议。
