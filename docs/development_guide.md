# 检验科标本超时未检预警软件开发指南

## 目录

1. [系统概述](#系统概述)
2. [技术栈](#技术栈)
3. [开发环境搭建](#开发环境搭建)
4. [项目结构](#项目结构)
5. [代码规范](#代码规范)
6. [开发流程](#开发流程)
7. [数据库操作](#数据库操作)
8. [API开发](#api开发)
9. [前端开发](#前端开发)
10. [测试指南](#测试指南)
11. [部署指南](#部署指南)
12. [常见问题](#常见问题)

## 系统概述

检验科标本超时未检预警软件是一个基于Web的标本管理与预警系统，采用前后端分离的架构设计。后端使用Django REST framework提供RESTful API服务，前端使用React构建用户界面。系统主要功能包括标本管理、预警监控、统计分析和用户权限管理等。

## 技术栈

### 后端技术

- **语言**：Python 3.9+
- **框架**：Django 4.2+, Django REST Framework 3.14+
- **数据库**：MySQL 8.0+
- **缓存**：Redis 6.0+
- **任务队列**：Celery 5.3+
- **认证**：JWT (JSON Web Token)

### 前端技术

- **框架**：React 18+
- **状态管理**：Redux Toolkit
- **UI组件**：Ant Design 5+
- **API请求**：Axios
- **路由**：React Router 6+
- **构建工具**：Webpack, Vite

## 开发环境搭建

### 1. 前置要求

确保以下软件已安装并配置好：

- Python 3.9+
- Node.js 16+
- npm 8+
- MySQL 8.0+
- Redis 6.0+
- Git

### 2. 克隆代码库

```bash
# 克隆代码库
git clone [仓库地址]
cd 检验科标本超时未检预警软件 V1.0
```

### 3. 后端环境搭建

#### 3.1 创建虚拟环境

```bash
# Windows环境
python -m venv venv
# 激活虚拟环境
venv\Scripts\activate

# Linux/Mac环境
python3 -m venv venv
source venv/bin/activate
```

#### 3.2 安装依赖

```bash
# 进入后端目录
cd sample_alert_system/backend

# 安装开发依赖
pip install -r requirements.txt -r requirements-dev.txt
```

#### 3.3 配置数据库

1. 创建MySQL数据库：

```sql
CREATE DATABASE sample_alert_system CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'dev_user'@'localhost' IDENTIFIED BY 'dev_password';
GRANT ALL PRIVILEGES ON sample_alert_system.* TO 'dev_user'@'localhost';
FLUSH PRIVILEGES;
```

2. 配置环境变量或修改`settings/local.py`文件：

```python
# sample_alert_system/backend/settings/local.py
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'sample_alert_system',
        'USER': 'dev_user',
        'PASSWORD': 'dev_password',
        'HOST': 'localhost',
        'PORT': '3306',
        'OPTIONS': {
            'charset': 'utf8mb4',
            'init_command': 'SET default_storage_engine=INNODB'
        },
    }
}
```

#### 3.4 数据库迁移

```bash
# 运行数据库迁移
python manage.py migrate

# 创建超级用户（可选）
python manage.py createsuperuser
```

#### 3.5 启动开发服务器

```bash
# 启动后端开发服务器
python manage.py runserver
```

### 4. 前端环境搭建

#### 4.1 安装依赖

```bash
# 进入前端目录
cd sample_alert_system/frontend

# 安装依赖
npm install
```

#### 4.2 配置环境变量

创建`.env.development`文件：

```
# API基础URL
REACT_APP_API_BASE_URL=http://localhost:8000/api/v1

# 开发环境配置
REACT_APP_ENV=development
```

#### 4.3 启动前端开发服务器

```bash
# 启动前端开发服务器
npm start
```

前端服务器默认运行在 http://localhost:3000

### 5. 启动Celery（可选）

对于异步任务和定时任务，需要启动Celery worker和beat：

```bash
# 启动Celery worker
celery -A sample_alert_system worker --loglevel=info

# 启动Celery beat（用于定时任务）
celery -A sample_alert_system beat --loglevel=info
```

## 项目结构

### 后端项目结构

```
sample_alert_system/backend/
├── apps/                       # 应用目录
│   ├── accounts/               # 用户账户应用
│   │   ├── admin.py
│   │   ├── apps.py
│   │   ├── models.py
│   │   ├── serializers.py
│   │   ├── views.py
│   │   └── ...
│   ├── samples/                # 标本管理应用
│   ├── alerts/                 # 预警管理应用
│   ├── statistics/             # 统计分析应用
│   ├── system/                 # 系统管理应用
│   └── common/                 # 公共组件应用
├── config/                     # 配置文件
├── core/                       # 核心功能模块
│   ├── authentication/         # 认证相关
│   ├── middleware/             # 中间件
│   ├── permissions/            # 权限控制
│   ├── utils/                  # 工具函数
│   └── ...
├── sample_alert_system/        # 项目主配置
│   ├── settings/               # 环境配置目录
│   │   ├── base.py             # 基础配置
│   │   ├── development.py      # 开发环境配置
│   │   ├── testing.py          # 测试环境配置
│   │   ├── production.py       # 生产环境配置
│   │   └── local.py            # 本地开发配置（不纳入版本控制）
│   ├── urls.py                 # 主URL配置
│   ├── asgi.py
│   └── wsgi.py
├── tests/                      # 测试目录
├── manage.py                   # Django管理脚本
├── requirements.txt            # 生产依赖
├── requirements-dev.txt        # 开发依赖
├── pytest.ini                  # pytest配置
└── run_tests.py                # 测试运行脚本
```

### 前端项目结构

```
sample_alert_system/frontend/
├── public/                     # 静态资源
├── src/                        # 源代码
│   ├── assets/                 # 资源文件
│   ├── components/             # 通用组件
│   ├── pages/                  # 页面组件
│   │   ├── Login/              # 登录页面
│   │   ├── Dashboard/          # 仪表盘
│   │   ├── Samples/            # 标本管理
│   │   ├── Alerts/             # 预警管理
│   │   ├── Statistics/         # 统计分析
│   │   ├── Settings/           # 系统设置
│   │   └── ...
│   ├── services/               # API服务
│   ├── store/                  # Redux状态管理
│   ├── utils/                  # 工具函数
│   ├── hooks/                  # 自定义hooks
│   ├── routes/                 # 路由配置
│   ├── App.jsx                 # 应用入口组件
│   ├── main.jsx                # 应用入口文件
│   └── ...
├── .env.development            # 开发环境变量
├── .env.production             # 生产环境变量
├── package.json                # 项目依赖配置
└── vite.config.js              # Vite配置
```

## 代码规范

### 后端代码规范

1. **PEP 8 标准**：遵循Python官方推荐的PEP 8代码风格
2. **命名规范**：
   - 模块名：小写，使用下划线分隔，如`user_service.py`
   - 类名：驼峰命名法，首字母大写，如`UserManager`
   - 函数名和变量名：小写，使用下划线分隔，如`get_user_by_id`
   - 常量：全大写，使用下划线分隔，如`MAX_TIMEOUT_MINUTES`

3. **Django模型规范**：
   - 每个模型类添加verbose_name和verbose_name_plural
   - 外键字段添加related_name
   - 合理设置字段默认值和null=True/blank=True

4. **视图规范**：
   - 使用视图集(ViewSet)组织相关API
   - 遵循RESTful API设计原则
   - 添加适当的权限控制和请求验证

5. **注释规范**：
   - 为所有公共函数和类添加文档字符串
   - 复杂逻辑添加内联注释
   - 文档字符串遵循Google风格

### 前端代码规范

1. **ESLint 和 Prettier**：使用ESLint进行代码检查，Prettier进行代码格式化
2. **命名规范**：
   - 组件名：大驼峰命名法，如`SampleList`
   - 函数名和变量名：小驼峰命名法，如`handleSubmit`
   - 文件命名：组件文件使用大驼峰，其他使用小驼峰

3. **组件规范**：
   - 使用函数式组件和Hooks
   - 合理拆分组件，遵循单一职责原则
   - 使用PropTypes或TypeScript进行类型检查

4. **Redux规范**：
   - 使用Redux Toolkit管理状态
   - 合理划分Slice
   - 异步操作使用createAsyncThunk

5. **注释规范**：
   - 为复杂组件和函数添加JSDoc注释
   - 关键逻辑添加内联注释

## 开发流程

### 分支管理

项目采用Git Flow工作流，主要分支包括：

- **main**：主分支，稳定版本，仅接受来自develop或hotfix分支的合并
- **develop**：开发分支，集成开发中的功能
- **feature/\***：功能分支，从develop分支创建，开发完成后合并回develop
- **hotfix/\***：紧急修复分支，从main分支创建，修复完成后合并回main和develop
- **release/\***：发布分支，从develop分支创建，准备发布新版本

### 提交规范

提交信息使用以下格式：

```
<type>: <description>

[optional body]

[optional footer]
```

其中type包括：

- **feat**：新功能
- **fix**：修复bug
- **docs**：文档更新
- **style**：代码风格调整
- **refactor**：代码重构
- **test**：测试相关
- **chore**：构建或辅助工具变更

### 开发步骤

1. 从develop分支创建feature分支
2. 进行功能开发
3. 编写单元测试
4. 提交代码到远程仓库
5. 创建Pull Request到develop分支
6. 代码审查通过后合并到develop分支
7. 功能发布前从develop分支创建release分支
8. 进行测试和bug修复
9. 发布完成后将release分支合并到main和develop分支

## 数据库操作

### Django ORM使用

```python
# 查询示例
from apps.samples.models import Sample

# 获取所有标本
samples = Sample.objects.all()

# 筛选查询
overdue_samples = Sample.objects.filter(status='collected', expected_processing_time__lt=30)

# 排序
sorted_samples = Sample.objects.order_by('-created_at')

# 关联查询
samples_with_tests = Sample.objects.prefetch_related('test_items')

# 聚合查询
from django.db.models import Count, Avg
department_stats = Sample.objects.values('department').annotate(
    total=Count('id'),
    avg_time=Avg('expected_processing_time')
)
```

### 数据库迁移

```bash
# 创建新的迁移文件
python manage.py makemigrations

# 运行迁移
python manage.py migrate

# 查看迁移状态
python manage.py showmigrations
```

## API开发

### 后端API开发流程

1. 在应用的`models.py`中定义数据模型
2. 在`serializers.py`中创建序列化器
3. 在`views.py`中创建视图或视图集
4. 在`urls.py`中配置路由
5. 添加适当的权限控制和请求验证

### 视图集示例

```python
# apps/samples/views.py
from rest_framework import viewsets, permissions
from apps.samples.models import Sample
from apps.samples.serializers import SampleSerializer

class SampleViewSet(viewsets.ModelViewSet):
    queryset = Sample.objects.all()
    serializer_class = SampleSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['status', 'department', 'priority']
    search_fields = ['sample_code', 'patient_name', 'patient_id']
    ordering_fields = ['collection_time', 'created_at']
```

### 序列化器示例

```python
# apps/samples/serializers.py
from rest_framework import serializers
from apps.samples.models import Sample, TestItem

class TestItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestItem
        fields = ['id', 'code', 'name', 'category', 'standard_processing_time']

class SampleSerializer(serializers.ModelSerializer):
    test_items = TestItemSerializer(many=True, read_only=True)
    created_by = serializers.StringRelatedField()
    updated_by = serializers.StringRelatedField()
    
    class Meta:
        model = Sample
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']
    
    def create(self, validated_data):
        # 自定义创建逻辑
        validated_data['created_by'] = self.context['request'].user
        validated_data['updated_by'] = self.context['request'].user
        return super().create(validated_data)
```

## 前端开发

### API服务封装

```javascript
// src/services/api.js
import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_BASE_URL;

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 请求拦截器
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// 响应拦截器
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      // 处理未授权错误
      localStorage.removeItem('token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

export default api;
```

### 组件开发示例

```jsx
// src/components/SampleForm.jsx
import React, { useState } from 'react';
import { Form, Input, Select, DatePicker, Button } from 'antd';
import { useDispatch } from 'react-redux';
import { addSample } from '../store/slices/sampleSlice';
import api from '../services/api';

const { Option } = Select;
const { TextArea } = Input;

const SampleForm = () => {
  const [form] = Form.useForm();
  const dispatch = useDispatch();
  const [loading, setLoading] = useState(false);

  const onFinish = async (values) => {
    try {
      setLoading(true);
      const response = await api.post('/samples/', values);
      dispatch(addSample(response.data));
      form.resetFields();
      message.success('标本添加成功');
    } catch (error) {
      message.error('标本添加失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Form
      form={form}
      layout="vertical"
      onFinish={onFinish}
    >
      <Form.Item
        name="sample_code"
        label="标本编号"
        rules={[{ required: true, message: '请输入标本编号' }]}
      >
        <Input placeholder="请输入标本编号" />
      </Form.Item>

      <Form.Item
        name="patient_name"
        label="患者姓名"
        rules={[{ required: true, message: '请输入患者姓名' }]}
      >
        <Input placeholder="请输入患者姓名" />
      </Form.Item>

      {/* 其他表单字段 */}

      <Form.Item>
        <Button type="primary" htmlType="submit" loading={loading}>
          保存
        </Button>
      </Form.Item>
    </Form>
  );
};

export default SampleForm;
```

## 测试指南

### 后端测试

#### 运行测试

```bash
# 运行所有测试
python manage.py test

# 或使用pytest
pytest

# 运行特定应用的测试
pytest tests/test_samples.py

# 运行单个测试函数
pytest tests/test_samples.py::test_sample_creation
```

#### 编写测试

```python
# tests/test_samples.py
from django.test import TestCase
from apps.samples.models import Sample, TestItem

class SampleModelTest(TestCase):
    def setUp(self):
        self.test_item = TestItem.objects.create(
            code='T001',
            name='血常规',
            category='血液检验',
            standard_processing_time=30
        )

    def test_sample_creation(self):
        sample = Sample.objects.create(
            sample_code='S12345',
            patient_id='P001',
            patient_name='张三',
            department='内科',
            expected_processing_time=60
        )
        sample.test_items.add(self.test_item)
        
        self.assertEqual(sample.sample_code, 'S12345')
        self.assertEqual(sample.patient_name, '张三')
        self.assertTrue(sample.test_items.filter(code='T001').exists())
```

### 前端测试

#### 运行测试

```bash
# 进入前端目录
cd sample_alert_system/frontend

# 运行测试
npm test

# 生成测试覆盖率报告
npm test -- --coverage
```

#### 编写测试

```jsx
// src/components/__tests__/SampleForm.test.jsx
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { Provider } from 'react-redux';
import { configureStore } from '@reduxjs/toolkit';
import SampleForm from '../SampleForm';
import sampleReducer from '../../store/slices/sampleSlice';

const store = configureStore({
  reducer: {
    samples: sampleReducer,
  },
});

test('renders SampleForm and submits data', () => {
  render(
    <Provider store={store}>
      <SampleForm />
    </Provider>
  );

  // 填写表单
  fireEvent.change(screen.getByLabelText(/标本编号/), {
    target: { value: 'S12345' },
  });
  fireEvent.change(screen.getByLabelText(/患者姓名/), {
    target: { value: '张三' },
  });

  // 提交表单
  fireEvent.click(screen.getByRole('button', { name: /保存/ }));

  // 验证结果
  // ...
});
```

## 部署指南

### 后端部署

#### 生产环境配置

1. 配置生产环境设置文件：

```python
# settings/production.py

# 确保DEBUG为False
DEBUG = False

# 配置允许的主机
ALLOWED_HOSTS = ['your-domain.com', 'www.your-domain.com']

# 配置静态文件收集目录
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

# 配置生产环境数据库
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.environ.get('DB_NAME'),
        'USER': os.environ.get('DB_USER'),
        'PASSWORD': os.environ.get('DB_PASSWORD'),
        'HOST': os.environ.get('DB_HOST'),
        'PORT': os.environ.get('DB_PORT'),
    }
}

# 配置安全设置
SECRET_KEY = os.environ.get('SECRET_KEY')
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
```

#### 使用Gunicorn部署

```bash
# 安装Gunicorn
pip install gunicorn

# 运行Gunicorn服务器
gunicorn sample_alert_system.wsgi:application --bind 0.0.0.0:8000 --workers 4
```

### 前端部署

#### 构建生产版本

```bash
# 进入前端目录
cd sample_alert_system/frontend

# 构建生产版本
npm run build
```

构建产物将输出到`build`目录，可部署到Nginx或其他Web服务器。

#### Nginx配置示例

```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name your-domain.com;
    
    ssl_certificate /path/to/ssl/cert.pem;
    ssl_certificate_key /path/to/ssl/key.pem;
    
    # 静态文件配置
    location / {
        root /path/to/frontend/build;
        index index.html;
        try_files $uri $uri/ /index.html;
    }
    
    # API代理配置
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## 常见问题

### 开发环境问题

1. **虚拟环境激活失败**
   - 检查Python版本是否符合要求
   - 确认虚拟环境创建成功
   - Windows环境可能需要使用管理员权限

2. **数据库连接失败**
   - 检查MySQL服务是否启动
   - 确认数据库用户名和密码正确
   - 验证数据库是否已创建

3. **前端启动报错**
   - 检查Node.js和npm版本
   - 删除`node_modules`目录后重新安装依赖
   - 检查端口是否被占用

### 代码开发问题

1. **Django ORM查询效率问题**
   - 使用`select_related`和`prefetch_related`优化关联查询
   - 避免N+1查询问题
   - 对于大数据量查询，考虑使用分页

2. **React组件性能优化**
   - 使用`React.memo`避免不必要的重渲染
   - 使用`useCallback`和`useMemo`优化函数和计算值
   - 合理使用虚拟列表处理长列表

3. **权限问题**
   - 检查视图的`permission_classes`设置
   - 确认用户角色和权限配置正确
   - 验证JWT token是否有效

### 部署问题

1. **静态文件访问失败**
   - 确保运行了`collectstatic`命令
   - 检查Nginx配置中的静态文件路径
   - 确认文件权限正确

2. **API请求跨域问题**
   - 配置Django的CORS设置
   - 检查Nginx代理配置

3. **数据库迁移问题**
   - 确保生产环境数据库已创建
   - 按照正确顺序运行迁移
   - 对于重要迁移，先备份数据