# 检验科标本超时未检预警软件API文档

## 目录

1. [概述](#概述)
2. [认证与授权](#认证与授权)
3. [API基础信息](#api基础信息)
4. [用户账户API](#用户账户api)
5. [标本管理API](#标本管理api)
6. [检验项目API](#检验项目api)
7. [预警管理API](#预警管理api)
8. [统计分析API](#统计分析api)
9. [系统管理API](#系统管理api)
10. [错误处理](#错误处理)
11. [附录](#附录)

## 概述

本API文档描述了检验科标本超时未检预警软件提供的RESTful API接口。这些接口允许客户端应用程序与系统进行交互，实现标本管理、预警监控、统计分析等功能。所有接口均遵循RESTful设计原则，使用JSON格式进行数据交换。

## 认证与授权

### 认证方式

系统使用JWT (JSON Web Token) 进行身份认证。客户端需要先通过登录接口获取访问令牌，然后在后续请求中携带该令牌进行认证。

### 获取访问令牌

```
POST /api/v1/auth/login/
```

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| username | string | 是 | 用户名 |
| password | string | 是 | 密码 |

**请求示例**:

```json
{
  "username": "admin",
  "password": "password123"
}
```

**响应示例**:

```json
{
  "token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "user": {
    "id": 1,
    "username": "admin",
    "full_name": "系统管理员",
    "department": "信息科",
    "roles": ["admin"]
  }
}
```

### 使用访问令牌

获取令牌后，客户端需要在后续请求的`Authorization`头中携带令牌：

```
Authorization: Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...
```

### 权限控制

系统采用基于角色的访问控制（RBAC）机制。每个API接口都有相应的权限要求，客户端用户必须拥有足够的权限才能访问相应的接口。

## API基础信息

### 基础URL

开发环境：`http://localhost:8000/api/v1/`
生产环境：`https://your-domain.com/api/v1/`

### 请求方法

支持的HTTP方法：GET、POST、PUT、PATCH、DELETE

### 响应格式

所有API响应均为JSON格式，包含以下基本结构：

```json
{
  "success": true,
  "data": {...},
  "message": "操作成功",
  "error": null
}
```

对于列表查询，响应格式如下：

```json
{
  "success": true,
  "data": {
    "count": 100,
    "page_size": 20,
    "page": 1,
    "results": [...]  
  },
  "message": "查询成功",
  "error": null
}
```

## 用户账户API

### 1. 用户登录

```
POST /api/v1/auth/login/
```

**功能**: 用户登录系统，获取访问令牌

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| username | string | 是 | 用户名 |
| password | string | 是 | 密码 |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "user": {
      "id": 1,
      "username": "admin",
      "full_name": "系统管理员",
      "email": "admin@example.com",
      "department": "信息科",
      "roles": ["admin"]
    }
  },
  "message": "登录成功",
  "error": null
}
```

### 2. 用户登出

```
POST /api/v1/auth/logout/
```

**功能**: 用户登出系统，使访问令牌失效

**认证要求**: 需要有效的JWT令牌

**响应示例**:

```json
{
  "success": true,
  "data": null,
  "message": "登出成功",
  "error": null
}
```

### 3. 获取当前用户信息

```
GET /api/v1/auth/me/
```

**功能**: 获取当前登录用户的详细信息

**认证要求**: 需要有效的JWT令牌

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 1,
    "username": "admin",
    "full_name": "系统管理员",
    "email": "admin@example.com",
    "department": "信息科",
    "phone_number": "13800138000",
    "roles": ["admin"],
    "permissions": ["view_sample", "add_sample", "change_sample", "delete_sample", ...]
  },
  "message": "获取成功",
  "error": null
}
```

### 4. 修改密码

```
PUT /api/v1/auth/change-password/
```

**功能**: 修改当前用户的密码

**认证要求**: 需要有效的JWT令牌

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| old_password | string | 是 | 旧密码 |
| new_password | string | 是 | 新密码 |
| confirm_password | string | 是 | 确认新密码 |

**响应示例**:

```json
{
  "success": true,
  "data": null,
  "message": "密码修改成功",
  "error": null
}
```

## 标本管理API

### 1. 获取标本列表

```
GET /api/v1/samples/
```

**功能**: 获取标本列表，支持筛选、排序和分页

**认证要求**: 需要有效的JWT令牌和标本查看权限

**查询参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| sample_code | string | 否 | 标本编号（模糊匹配） |
| patient_name | string | 否 | 患者姓名（模糊匹配） |
| patient_id | string | 否 | 患者ID（模糊匹配） |
| department | string | 否 | 申请科室 |
| status | string | 否 | 标本状态 |
| priority | string | 否 | 优先级 |
| collection_time_start | datetime | 否 | 采集开始时间 |
| collection_time_end | datetime | 否 | 采集结束时间 |
| page | integer | 否 | 页码，默认1 |
| page_size | integer | 否 | 每页数量，默认20 |
| ordering | string | 否 | 排序字段，如 "-collection_time" 表示按采集时间倒序 |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "count": 150,
    "page_size": 20,
    "page": 1,
    "results": [
      {
        "id": 1,
        "sample_code": "S20240115001",
        "patient_id": "P0012345",
        "patient_name": "张三",
        "patient_gender": "男",
        "patient_age": 45,
        "department": "内科",
        "doctor_name": "李医生",
        "collection_time": "2024-01-15T08:30:00Z",
        "received_time": "2024-01-15T08:45:00Z",
        "processing_time": "2024-01-15T09:00:00Z",
        "completed_time": "2024-01-15T09:30:00Z",
        "status": "completed",
        "expected_processing_time": 30,
        "priority": "normal",
        "test_items": [
          {
            "id": 1,
            "code": "T001",
            "name": "血常规"
          },
          {
            "id": 2,
            "code": "T002",
            "name": "生化全套"
          }
        ],
        "notes": "",
        "created_by": {
          "id": 1,
          "username": "technician1",
          "full_name": "检验技师1"
        },
        "created_at": "2024-01-15T08:35:00Z",
        "updated_at": "2024-01-15T09:30:00Z"
      },
      // 更多标本...
    ]
  },
  "message": "查询成功",
  "error": null
}
```

### 2. 获取标本详情

```
GET /api/v1/samples/{sample_id}/
```

**功能**: 获取指定标本的详细信息

**认证要求**: 需要有效的JWT令牌和标本查看权限

**路径参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| sample_id | integer | 是 | 标本ID |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 1,
    "sample_code": "S20240115001",
    "patient_id": "P0012345",
    "patient_name": "张三",
    "patient_gender": "男",
    "patient_age": 45,
    "department": "内科",
    "doctor_name": "李医生",
    "collection_time": "2024-01-15T08:30:00Z",
    "received_time": "2024-01-15T08:45:00Z",
    "processing_time": "2024-01-15T09:00:00Z",
    "completed_time": "2024-01-15T09:30:00Z",
    "status": "completed",
    "expected_processing_time": 30,
    "priority": "normal",
    "results": {
      "T001": {"WBC": "6.5", "RBC": "4.8", ...},
      "T002": {"ALT": "25", "AST": "22", ...}
    },
    "test_items": [
      {
        "id": 1,
        "code": "T001",
        "name": "血常规",
        "category": "血液检验",
        "standard_processing_time": 30
      },
      {
        "id": 2,
        "code": "T002",
        "name": "生化全套",
        "category": "生化检验",
        "standard_processing_time": 60
      }
    ],
    "notes": "标本状态良好",
    "created_by": {
      "id": 1,
      "username": "technician1",
      "full_name": "检验技师1"
    },
    "updated_by": {
      "id": 2,
      "username": "technician2",
      "full_name": "检验技师2"
    },
    "created_at": "2024-01-15T08:35:00Z",
    "updated_at": "2024-01-15T09:30:00Z",
    "status_history": [
      {
        "status": "collected",
        "changed_by": {"id": 1, "username": "technician1"},
        "changed_at": "2024-01-15T08:35:00Z",
        "note": "标本采集录入"
      },
      {
        "status": "received",
        "changed_by": {"id": 1, "username": "technician1"},
        "changed_at": "2024-01-15T08:45:00Z",
        "note": "标本接收"
      },
      // 更多状态历史...
    ],
    "related_alerts": [
      // 相关预警信息（如果有）
    ]
  },
  "message": "获取成功",
  "error": null
}
```

### 3. 创建标本

```
POST /api/v1/samples/
```

**功能**: 创建新的标本记录

**认证要求**: 需要有效的JWT令牌和标本创建权限

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| sample_code | string | 是 | 标本编号（唯一） |
| patient_id | string | 是 | 患者ID |
| patient_name | string | 是 | 患者姓名 |
| patient_gender | string | 否 | 患者性别 |
| patient_age | integer | 否 | 患者年龄 |
| department | string | 是 | 申请科室 |
| doctor_name | string | 否 | 申请医生 |
| collection_time | datetime | 是 | 采集时间 |
| expected_processing_time | integer | 否 | 预计处理时间（分钟），默认30 |
| priority | string | 否 | 优先级，可选值：normal/urgent/stat，默认normal |
| test_items | array | 是 | 检验项目ID列表 |
| notes | string | 否 | 备注信息 |

**请求示例**:

```json
{
  "sample_code": "S20240115002",
  "patient_id": "P0012346",
  "patient_name": "李四",
  "patient_gender": "女",
  "patient_age": 35,
  "department": "外科",
  "doctor_name": "王医生",
  "collection_time": "2024-01-15T09:00:00Z",
  "expected_processing_time": 45,
  "priority": "urgent",
  "test_items": [1, 3],
  "notes": "需要加急处理"
}
```

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 2,
    "sample_code": "S20240115002",
    // 其他标本信息...
  },
  "message": "创建成功",
  "error": null
}
```

### 4. 更新标本信息

```
PUT /api/v1/samples/{sample_id}/
```

**功能**: 更新标本的基本信息

**认证要求**: 需要有效的JWT令牌和标本修改权限

**路径参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| sample_id | integer | 是 | 标本ID |

**请求参数**: 与创建标本类似，但所有字段都是可选的

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 2,
    "sample_code": "S20240115002",
    // 更新后的标本信息...
  },
  "message": "更新成功",
  "error": null
}
```

### 5. 更新标本状态

```
PATCH /api/v1/samples/{sample_id}/status/
```

**功能**: 更新标本的状态

**认证要求**: 需要有效的JWT令牌和标本状态更新权限

**路径参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| sample_id | integer | 是 | 标本ID |

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| status | string | 是 | 目标状态，可选值：collected/received/processing/completed/cancelled |
| note | string | 否 | 状态变更备注 |
| results | object | 否 | 检验结果，仅当状态为completed时有效 |

**请求示例**:

```json
{
  "status": "received",
  "note": "标本已接收，状态良好"
}
```

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 2,
    "status": "received",
    "received_time": "2024-01-15T09:15:00Z",
    // 其他更新后的信息...
  },
  "message": "状态更新成功",
  "error": null
}
```

### 6. 批量导入标本

```
POST /api/v1/samples/batch-import/
```

**功能**: 批量导入标本数据

**认证要求**: 需要有效的JWT令牌和标本创建权限

**请求参数**: 表单数据，包含上传的Excel文件

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| file | file | 是 | Excel文件，需符合系统指定的模板格式 |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "total": 100,
    "success": 95,
    "failed": 5,
    "errors": [
      {
        "row": 5,
        "field": "sample_code",
        "message": "标本编号已存在"
      },
      // 其他错误...
    ]
  },
  "message": "批量导入完成",
  "error": null
}
```

## 检验项目API

### 1. 获取检验项目列表

```
GET /api/v1/test-items/
```

**功能**: 获取检验项目列表

**认证要求**: 需要有效的JWT令牌

**查询参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| code | string | 否 | 项目代码（模糊匹配） |
| name | string | 否 | 项目名称（模糊匹配） |
| category | string | 否 | 项目类别 |
| is_active | boolean | 否 | 是否激活 |
| page | integer | 否 | 页码，默认1 |
| page_size | integer | 否 | 每页数量，默认20 |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "count": 50,
    "page_size": 20,
    "page": 1,
    "results": [
      {
        "id": 1,
        "code": "T001",
        "name": "血常规",
        "category": "血液检验",
        "standard_processing_time": 30,
        "description": "血常规检查",
        "is_active": true,
        "created_at": "2024-01-01T00:00:00Z"
      },
      // 更多检验项目...
    ]
  },
  "message": "查询成功",
  "error": null
}
```

### 2. 创建检验项目

```
POST /api/v1/test-items/
```

**功能**: 创建新的检验项目

**认证要求**: 需要有效的JWT令牌和管理员权限

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| code | string | 是 | 项目代码（唯一） |
| name | string | 是 | 项目名称 |
| category | string | 是 | 项目类别 |
| standard_processing_time | integer | 是 | 标准处理时间（分钟） |
| description | string | 否 | 项目描述 |
| is_active | boolean | 否 | 是否激活，默认true |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 3,
    "code": "T003",
    "name": "尿常规",
    "category": "体液检验",
    "standard_processing_time": 20,
    "description": "尿液常规检查",
    "is_active": true,
    "created_at": "2024-01-15T10:00:00Z"
  },
  "message": "创建成功",
  "error": null
}
```

### 3. 更新检验项目

```
PUT /api/v1/test-items/{test_item_id}/
```

**功能**: 更新检验项目信息

**认证要求**: 需要有效的JWT令牌和管理员权限

**路径参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| test_item_id | integer | 是 | 检验项目ID |

**请求参数**: 与创建检验项目类似，但所有字段都是可选的

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 3,
    "code": "T003",
    // 更新后的检验项目信息...
  },
  "message": "更新成功",
  "error": null
}
```

## 预警管理API

### 1. 获取预警列表

```
GET /api/v1/alerts/
```

**功能**: 获取预警列表，支持筛选和分页

**认证要求**: 需要有效的JWT令牌和预警查看权限

**查询参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| status | string | 否 | 预警状态：pending/acknowledged/resolved |
| severity | string | 否 | 严重程度：warning/critical |
| sample_code | string | 否 | 标本编号（模糊匹配） |
| patient_name | string | 否 | 患者姓名（模糊匹配） |
| created_at_start | datetime | 否 | 创建开始时间 |
| created_at_end | datetime | 否 | 创建结束时间 |
| page | integer | 否 | 页码，默认1 |
| page_size | integer | 否 | 每页数量，默认20 |
| ordering | string | 否 | 排序字段，如 "-created_at" 表示按创建时间倒序 |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "count": 25,
    "page_size": 20,
    "page": 1,
    "results": [
      {
        "id": 1,
        "sample": {
          "id": 2,
          "sample_code": "S20240115002",
          "patient_name": "李四",
          "department": "外科"
        },
        "test_item": {
          "id": 1,
          "code": "T001",
          "name": "血常规"
        },
        "alert_type": "timeout",
        "severity": "warning",
        "message": "标本处理超时",
        "status": "pending",
        "timeout_minutes": 15,
        "created_at": "2024-01-15T09:45:00Z",
        "updated_at": "2024-01-15T09:45:00Z"
      },
      // 更多预警...
    ]
  },
  "message": "查询成功",
  "error": null
}
```

### 2. 获取预警详情

```
GET /api/v1/alerts/{alert_id}/
```

**功能**: 获取指定预警的详细信息

**认证要求**: 需要有效的JWT令牌和预警查看权限

**路径参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| alert_id | integer | 是 | 预警ID |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 1,
    "sample": {
      "id": 2,
      "sample_code": "S20240115002",
      "patient_name": "李四",
      "department": "外科",
      "collection_time": "2024-01-15T09:00:00Z",
      "status": "received",
      "expected_processing_time": 45
    },
    "test_item": {
      "id": 1,
      "code": "T001",
      "name": "血常规",
      "standard_processing_time": 30
    },
    "alert_type": "timeout",
    "severity": "warning",
    "message": "标本处理超时",
    "status": "pending",
    "timeout_minutes": 15,
    "acknowledged_by": null,
    "acknowledged_at": null,
    "confirmation_note": null,
    "resolved_by": null,
    "resolved_at": null,
    "resolution_note": null,
    "created_at": "2024-01-15T09:45:00Z",
    "updated_at": "2024-01-15T09:45:00Z",
    "action_logs": [
      // 预警操作日志
    ]
  },
  "message": "获取成功",
  "error": null
}
```

### 3. 确认预警

```
PATCH /api/v1/alerts/{alert_id}/acknowledge/
```

**功能**: 确认收到预警

**认证要求**: 需要有效的JWT令牌和预警处理权限

**路径参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| alert_id | integer | 是 | 预警ID |

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| note | string | 否 | 确认备注 |

**请求示例**:

```json
{
  "note": "已收到预警，正在处理中"
}
```

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 1,
    "status": "acknowledged",
    "acknowledged_by": {
      "id": 1,
      "username": "technician1",
      "full_name": "检验技师1"
    },
    "acknowledged_at": "2024-01-15T09:50:00Z",
    "confirmation_note": "已收到预警，正在处理中"
  },
  "message": "确认成功",
  "error": null
}
```

### 4. 解决预警

```
PATCH /api/v1/alerts/{alert_id}/resolve/
```

**功能**: 标记预警为已解决

**认证要求**: 需要有效的JWT令牌和预警处理权限

**路径参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| alert_id | integer | 是 | 预警ID |

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| note | string | 是 | 解决备注 |

**请求示例**:

```json
{
  "note": "标本已开始检验，问题已解决"
}
```

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 1,
    "status": "resolved",
    "resolved_by": {
      "id": 1,
      "username": "technician1",
      "full_name": "检验技师1"
    },
    "resolved_at": "2024-01-15T10:00:00Z",
    "resolution_note": "标本已开始检验，问题已解决"
  },
  "message": "解决成功",
  "error": null
}
```

### 5. 获取预警配置列表

```
GET /api/v1/alert-configurations/
```

**功能**: 获取预警配置列表

**认证要求**: 需要有效的JWT令牌和管理员权限

**响应示例**:

```json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "test_item": null,
      "warning_threshold": 30,
      "critical_threshold": 60,
      "reminder_interval": 15,
      "is_active": true,
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": 2,
      "test_item": {
        "id": 1,
        "code": "T001",
        "name": "血常规"
      },
      "warning_threshold": 25,
      "critical_threshold": 45,
      "reminder_interval": 10,
      "is_active": true,
      "created_at": "2024-01-02T00:00:00Z",
      "updated_at": "2024-01-02T00:00:00Z"
    },
    // 更多配置...
  ],
  "message": "查询成功",
  "error": null
}
```

### 6. 创建预警配置

```
POST /api/v1/alert-configurations/
```

**功能**: 创建新的预警配置

**认证要求**: 需要有效的JWT令牌和管理员权限

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| test_item_id | integer | 否 | 检验项目ID，为空表示全局配置 |
| warning_threshold | integer | 是 | 警告阈值（分钟） |
| critical_threshold | integer | 是 | 严重阈值（分钟） |
| reminder_interval | integer | 否 | 提醒间隔（分钟），默认15 |
| is_active | boolean | 否 | 是否激活，默认true |

**请求示例**:

```json
{
  "test_item_id": 2,
  "warning_threshold": 50,
  "critical_threshold": 80,
  "reminder_interval": 20,
  "is_active": true
}
```

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 3,
    "test_item": {
      "id": 2,
      "code": "T002",
      "name": "生化全套"
    },
    "warning_threshold": 50,
    "critical_threshold": 80,
    "reminder_interval": 20,
    "is_active": true,
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  },
  "message": "创建成功",
  "error": null
}
```

## 统计分析API

### 1. 获取仪表盘数据

```
GET /api/v1/statistics/dashboard/
```

**功能**: 获取仪表盘展示的关键指标数据

**认证要求**: 需要有效的JWT令牌和统计查看权限

**查询参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| date | date | 否 | 查询日期，默认当天 |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "today": {
      "total_samples": 120,
      "pending_samples": 35,
      "completed_samples": 85,
      "timeout_samples": 12,
      "timeout_rate": 10.0,
      "pending_alerts": 8,
      "warning_alerts": 5,
      "critical_alerts": 3
    },
    "department_rank": [
      {"department": "内科", "timeout_count": 5, "timeout_rate": 12.5},
      {"department": "外科", "timeout_count": 3, "timeout_rate": 8.3},
      // 更多科室...
    ],
    "test_item_distribution": [
      {"test_item": "血常规", "timeout_count": 4, "total_count": 45},
      {"test_item": "生化全套", "timeout_count": 3, "total_count": 25},
      // 更多检验项目...
    ],
    "trend_data": {
      "dates": ["2024-01-10", "2024-01-11", "2024-01-12", "2024-01-13", "2024-01-14", "2024-01-15"],
      "timeout_rates": [8.2, 9.5, 7.8, 10.2, 8.9, 10.0],
      "sample_counts": [110, 115, 125, 130, 125, 120]
    }
  },
  "message": "获取成功",
  "error": null
}
```

### 2. 获取超时统计

```
GET /api/v1/statistics/timeout/
```

**功能**: 获取超时统计数据

**认证要求**: 需要有效的JWT令牌和统计查看权限

**查询参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| start_date | date | 是 | 统计开始日期 |
| end_date | date | 是 | 统计结束日期 |
| department | string | 否 | 科室筛选 |
| test_item | integer | 否 | 检验项目ID筛选 |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "summary": {
      "total_samples": 650,
      "timeout_samples": 62,
      "timeout_rate": 9.5,
      "avg_timeout_minutes": 25.3,
      "peak_timeout_day": "2024-01-12",
      "peak_timeout_count": 15
    },
    "daily_stats": [
      {"date": "2024-01-10", "total": 110, "timeout": 9, "rate": 8.2},
      {"date": "2024-01-11", "total": 115, "timeout": 11, "rate": 9.5},
      // 更多日期...
    ],
    "department_stats": [
      {"department": "内科", "total": 200, "timeout": 22, "rate": 11.0},
      {"department": "外科", "total": 180, "timeout": 16, "rate": 8.9},
      // 更多科室...
    ],
    "test_item_stats": [
      {"test_item": {"id": 1, "code": "T001", "name": "血常规"}, "total": 250, "timeout": 25, "rate": 10.0},
      // 更多检验项目...
    ]
  },
  "message": "获取成功",
  "error": null
}
```

### 3. 获取科室绩效分析

```
GET /api/v1/statistics/department-performance/
```

**功能**: 获取科室绩效分析数据

**认证要求**: 需要有效的JWT令牌和统计查看权限

**查询参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| start_date | date | 是 | 统计开始日期 |
| end_date | date | 是 | 统计结束日期 |
| dimension | string | 否 | 分析维度：timeout_rate/avg_processing_time/sample_volume，默认timeout_rate |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "analysis_dimension": "timeout_rate",
    "departments": [
      {
        "department": "内科",
        "timeout_rate": 11.0,
        "avg_processing_time": 45.2,
        "total_samples": 200,
        "completed_samples": 185,
        "completed_rate": 92.5,
        "rank": 3
      },
      {
        "department": "外科",
        "timeout_rate": 8.9,
        "avg_processing_time": 42.8,
        "total_samples": 180,
        "completed_samples": 168,
        "completed_rate": 93.3,
        "rank": 2
      },
      // 更多科室...
    ],
    "benchmark": {
      "avg_timeout_rate": 9.5,
      "avg_processing_time": 43.5,
      "avg_completed_rate": 92.8
    }
  },
  "message": "获取成功",
  "error": null
}
```

### 4. 获取趋势分析

```
GET /api/v1/statistics/trends/
```

**功能**: 获取趋势分析数据

**认证要求**: 需要有效的JWT令牌和统计查看权限

**查询参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| start_date | date | 是 | 统计开始日期 |
| end_date | date | 是 | 统计结束日期 |
| group_by | string | 否 | 分组方式：day/week/month，默认day |
| metric | string | 否 | 统计指标：timeout_rate/alert_count/avg_processing_time，默认timeout_rate |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "metric": "timeout_rate",
    "group_by": "day",
    "series": [
      {"date": "2024-01-10", "value": 8.2},
      {"date": "2024-01-11", "value": 9.5},
      {"date": "2024-01-12", "value": 12.0},
      {"date": "2024-01-13", "value": 8.5},
      {"date": "2024-01-14", "value": 7.6},
      {"date": "2024-01-15", "value": 10.0}
    ],
    "average": 9.3,
    "trend": "fluctuating",
    "peak": {
      "date": "2024-01-12",
      "value": 12.0
    },
    "low": {
      "date": "2024-01-14",
      "value": 7.6
    }
  },
  "message": "获取成功",
  "error": null
}
```

### 5. 创建自定义报表

```
POST /api/v1/statistics/reports/
```

**功能**: 创建自定义统计报表

**认证要求**: 需要有效的JWT令牌和统计导出权限

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| report_name | string | 是 | 报表名称 |
| report_type | string | 是 | 报表类型：timeout/department/performance |
| start_date | date | 是 | 统计开始日期 |
| end_date | date | 是 | 统计结束日期 |
| filters | object | 否 | 筛选条件，根据报表类型不同而不同 |
| format | string | 否 | 导出格式：excel/pdf，默认excel |

**请求示例**:

```json
{
  "report_name": "2024年1月上旬超时统计",
  "report_type": "timeout",
  "start_date": "2024-01-01",
  "end_date": "2024-01-10",
  "filters": {
    "departments": ["内科", "外科"],
    "test_categories": ["血液检验", "生化检验"]
  },
  "format": "excel"
}
```

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 1,
    "report_name": "2024年1月上旬超时统计",
    "report_type": "timeout",
    "file_url": "/api/v1/statistics/reports/1/download/",
    "created_at": "2024-01-15T11:00:00Z"
  },
  "message": "报表创建成功",
  "error": null
}
```

## 系统管理API

### 1. 获取用户列表

```
GET /api/v1/users/
```

**功能**: 获取系统用户列表

**认证要求**: 需要有效的JWT令牌和用户管理权限

**查询参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| username | string | 否 | 用户名（模糊匹配） |
| full_name | string | 否 | 真实姓名（模糊匹配） |
| department | string | 否 | 部门筛选 |
| is_active | boolean | 否 | 是否激活 |
| page | integer | 否 | 页码，默认1 |
| page_size | integer | 否 | 每页数量，默认20 |

**响应示例**:

```json
{
  "success": true,
  "data": {
    "count": 50,
    "page_size": 20,
    "page": 1,
    "results": [
      {
        "id": 1,
        "username": "admin",
        "full_name": "系统管理员",
        "email": "admin@example.com",
        "department": "信息科",
        "phone_number": "13800138000",
        "is_active": true,
        "is_superuser": true,
        "roles": [
          {"id": 1, "name": "系统管理员", "code": "admin"}
        ],
        "last_login": "2024-01-15T08:00:00Z",
        "date_joined": "2024-01-01T00:00:00Z"
      },
      // 更多用户...
    ]
  },
  "message": "查询成功",
  "error": null
}
```

### 2. 创建用户

```
POST /api/v1/users/
```

**功能**: 创建新用户

**认证要求**: 需要有效的JWT令牌和用户管理权限

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| username | string | 是 | 用户名（唯一） |
| password | string | 是 | 密码 |
| full_name | string | 是 | 真实姓名 |
| email | string | 是 | 电子邮箱（唯一） |
| department | string | 是 | 所属部门 |
| phone_number | string | 否 | 电话号码 |
| is_active | boolean | 否 | 是否激活，默认true |
| roles | array | 否 | 角色ID列表 |

**请求示例**:

```json
{
  "username": "technician3",
  "password": "password123",
  "full_name": "检验技师3",
  "email": "tech3@example.com",
  "department": "检验科",
  "phone_number": "13900139003",
  "is_active": true,
  "roles": [2]
}
```

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 3,
    "username": "technician3",
    // 其他用户信息...
  },
  "message": "创建成功",
  "error": null
}
```

### 3. 更新用户信息

```
PUT /api/v1/users/{user_id}/
```

**功能**: 更新用户信息

**认证要求**: 需要有效的JWT令牌和用户管理权限

**路径参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| user_id | integer | 是 | 用户ID |

**请求参数**: 与创建用户类似，但所有字段都是可选的，密码字段除外

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 3,
    // 更新后的用户信息...
  },
  "message": "更新成功",
  "error": null
}
```

### 4. 重置用户密码

```
PATCH /api/v1/users/{user_id}/reset-password/
```

**功能**: 重置用户密码

**认证要求**: 需要有效的JWT令牌和用户管理权限

**路径参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| user_id | integer | 是 | 用户ID |

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| new_password | string | 是 | 新密码 |

**请求示例**:

```json
{
  "new_password": "newpassword123"
}
```

**响应示例**:

```json
{
  "success": true,
  "data": null,
  "message": "密码重置成功",
  "error": null
}
```

### 5. 获取角色列表

```
GET /api/v1/roles/
```

**功能**: 获取系统角色列表

**认证要求**: 需要有效的JWT令牌和角色管理权限

**响应示例**:

```json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "name": "系统管理员",
      "code": "admin",
      "description": "系统管理员角色，拥有所有权限",
      "is_active": true,
      "permissions": [
        {"id": 1, "name": "查看标本", "code": "view_sample"},
        // 更多权限...
      ]
    },
    {
      "id": 2,
      "name": "检验技师",
      "code": "technician",
      "description": "检验技师角色",
      "is_active": true,
      "permissions": [
        // 权限列表...
      ]
    },
    // 更多角色...
  ],
  "message": "查询成功",
  "error": null
}
```

### 6. 创建角色

```
POST /api/v1/roles/
```

**功能**: 创建新角色

**认证要求**: 需要有效的JWT令牌和角色管理权限

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| name | string | 是 | 角色名称 |
| code | string | 是 | 角色代码（唯一） |
| description | string | 否 | 角色描述 |
| permissions | array | 否 | 权限ID列表 |
| is_active | boolean | 否 | 是否激活，默认true |

**请求示例**:

```json
{
  "name": "科室管理员",
  "code": "department_admin",
  "description": "科室管理员角色",
  "permissions": [1, 2, 3, 4],
  "is_active": true
}
```

**响应示例**:

```json
{
  "success": true,
  "data": {
    "id": 3,
    "name": "科室管理员",
    "code": "department_admin",
    // 其他角色信息...
  },
  "message": "创建成功",
  "error": null
}
```

### 7. 获取系统配置

```
GET /api/v1/system/configs/
```

**功能**: 获取系统配置信息

**认证要求**: 需要有效的JWT令牌

**响应示例**:

```json
{
  "success": true,
  "data": [
    {
      "key": "default_processing_time",
      "value": "30",
      "description": "默认标本处理时间（分钟）",
      "config_type": "number"
    },
    {
      "key": "alert_check_interval",
      "value": "60",
      "description": "预警检查间隔（秒）",
      "config_type": "number"
    },
    // 更多配置...
  ],
  "message": "查询成功",
  "error": null
}
```

### 8. 更新系统配置

```
PUT /api/v1/system/configs/{config_key}/
```

**功能**: 更新系统配置

**认证要求**: 需要有效的JWT令牌和系统管理权限

**路径参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| config_key | string | 是 | 配置键名 |

**请求参数**:

| 参数名 | 类型 | 必填 | 描述 |
| :--- | :--- | :--- | :--- |
| value | string | 是 | 配置值 |

**请求示例**:

```json
{
  "value": "45"
}
```

**响应示例**:

```json
{
  "success": true,
  "data": {
    "key": "default_processing_time",
    "value": "45",
    "description": "默认标本处理时间（分钟）",
    "config_type": "number"
  },
  "message": "更新成功",
  "error": null
}
```

## 错误处理

### 错误响应格式

当API请求发生错误时，系统会返回统一的错误响应格式：

```json
{
  "success": false,
  "data": null,
  "message": "错误描述",
  "error": {
    "code": "错误代码",
    "details": "详细错误信息"
  }
}
```

### 常见错误代码

| 错误代码 | 描述 | HTTP状态码 |
| :--- | :--- | :--- |
| AUTH_FAILED | 认证失败 | 401 |
| PERMISSION_DENIED | 权限不足 | 403 |
| NOT_FOUND | 资源不存在 | 404 |
| VALIDATION_ERROR | 参数验证错误 | 400 |
| SERVER_ERROR | 服务器内部错误 | 500 |
| DUPLICATE_RESOURCE | 资源重复 | 409 |
| BAD_REQUEST | 无效请求 | 400 |

## 附录

### 状态码说明

| 状态码 | 描述 |
| :--- | :--- |
| 200 OK | 请求成功 |
| 201 Created | 创建成功 |
| 204 No Content | 请求成功，无响应内容 |
| 400 Bad Request | 请求参数错误 |
| 401 Unauthorized | 未授权，需要认证 |
| 403 Forbidden | 禁止访问，权限不足 |
| 404 Not Found | 资源不存在 |
| 409 Conflict | 资源冲突 |
| 500 Internal Server Error | 服务器内部错误 |

### 数据格式规范

#### 日期时间格式

所有日期时间字段使用ISO 8601格式：`YYYY-MM-DDThh:mm:ssZ`

#### 标本状态枚举

| 状态值 | 描述 |
| :--- | :--- |
| collected | 已采集 |
| received | 已接收 |
| processing | 检验中 |
| completed | 已完成 |
| cancelled | 已取消 |

#### 预警状态枚举

| 状态值 | 描述 |
| :--- | :--- |
| pending | 待处理 |
| acknowledged | 已确认 |
| resolved | 已解决 |

#### 预警严重程度枚举

| 严重程度 | 描述 |
| :--- | :--- |
| warning | 警告 |
| critical | 严重 |

#### 标本优先级枚举

| 优先级 | 描述 |
| :--- | :--- |
| normal | 普通 |
| urgent | 加急 |
| stat | 紧急 |