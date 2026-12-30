# 数据库设计

## 1. 数据库概述

检验科标本超时未检预警软件采用关系型数据库MySQL 8.0作为主要数据存储。数据库设计遵循规范化原则，同时考虑查询性能和数据完整性。本设计文档详细描述了系统中的主要数据表结构、字段定义、索引设计以及表之间的关系。

## 2. 数据库表结构

### 2.1 用户和权限管理相关表

#### 2.1.1 `accounts_user` - 用户表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 用户ID |
| `username` | `VARCHAR(150)` | `UNIQUE NOT NULL` | 用户名 |
| `password` | `VARCHAR(128)` | `NOT NULL` | 密码（加密存储） |
| `email` | `VARCHAR(254)` | `UNIQUE NOT NULL` | 电子邮箱 |
| `full_name` | `VARCHAR(200)` | `NOT NULL` | 真实姓名 |
| `department` | `VARCHAR(100)` | `NOT NULL` | 所属科室 |
| `phone_number` | `VARCHAR(20)` | `NULL` | 电话号码 |
| `is_active` | `BOOLEAN` | `DEFAULT TRUE` | 是否激活 |
| `is_staff` | `BOOLEAN` | `DEFAULT FALSE` | 是否为工作人员 |
| `is_superuser` | `BOOLEAN` | `DEFAULT FALSE` | 是否为超级用户 |
| `last_login` | `DATETIME` | `NULL` | 最后登录时间 |
| `date_joined` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 注册时间 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_username` (`username`) - 唯一索引
- `idx_email` (`email`) - 唯一索引
- `idx_department` (`department`) - 普通索引
- `idx_created_at` (`created_at`) - 普通索引

#### 2.1.2 `accounts_role` - 角色表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 角色ID |
| `name` | `VARCHAR(100)` | `NOT NULL` | 角色名称 |
| `code` | `VARCHAR(50)` | `UNIQUE NOT NULL` | 角色编码 |
| `description` | `TEXT` | `NULL` | 角色描述 |
| `is_active` | `BOOLEAN` | `DEFAULT TRUE` | 是否激活 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_code` (`code`) - 唯一索引
- `idx_name` (`name`) - 普通索引

#### 2.1.3 `accounts_permission` - 权限表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 权限ID |
| `name` | `VARCHAR(100)` | `NOT NULL` | 权限名称 |
| `code` | `VARCHAR(100)` | `UNIQUE NOT NULL` | 权限编码 |
| `description` | `TEXT` | `NULL` | 权限描述 |
| `category` | `VARCHAR(50)` | `NOT NULL` | 权限分类 |
| `is_active` | `BOOLEAN` | `DEFAULT TRUE` | 是否激活 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_code` (`code`) - 唯一索引
- `idx_category` (`category`) - 普通索引

#### 2.1.4 `accounts_user_roles` - 用户-角色关联表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `user_id` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_user(id)` | 用户ID |
| `role_id` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_role(id)` | 角色ID |
| `PRIMARY KEY` | - | `(user_id, role_id)` | 复合主键 |

#### 2.1.5 `accounts_role_permissions` - 角色-权限关联表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `role_id` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_role(id)` | 角色ID |
| `permission_id` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_permission(id)` | 权限ID |
| `PRIMARY KEY` | - | `(role_id, permission_id)` | 复合主键 |

### 2.2 系统管理相关表

#### 2.2.1 `system_department` - 科室表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 科室ID |
| `code` | `VARCHAR(50)` | `UNIQUE NOT NULL` | 科室代码 |
| `name` | `VARCHAR(100)` | `NOT NULL` | 科室名称 |
| `description` | `TEXT` | `NULL` | 科室描述 |
| `contact_person` | `VARCHAR(100)` | `NULL` | 联系人 |
| `contact_phone` | `VARCHAR(20)` | `NULL` | 联系电话 |
| `is_active` | `BOOLEAN` | `DEFAULT TRUE` | 是否激活 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_code` (`code`) - 唯一索引
- `idx_name` (`name`) - 普通索引

#### 2.2.2 `system_config` - 系统配置表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 配置ID |
| `key` | `VARCHAR(100)` | `UNIQUE NOT NULL` | 配置键 |
| `value` | `TEXT` | `NOT NULL` | 配置值 |
| `description` | `TEXT` | `NULL` | 配置描述 |
| `config_type` | `VARCHAR(20)` | `DEFAULT 'string'` | 配置类型(string/number/boolean/json) |
| `is_active` | `BOOLEAN` | `DEFAULT TRUE` | 是否激活 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_key` (`key`) - 唯一索引

#### 2.2.3 `system_notification_setting` - 通知设置表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 设置ID |
| `user_id` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_user(id) UNIQUE` | 用户ID |
| `alert_notification` | `BOOLEAN` | `DEFAULT TRUE` | 是否接收预警通知 |
| `email_notification` | `BOOLEAN` | `DEFAULT TRUE` | 是否接收邮件通知 |
| `sms_notification` | `BOOLEAN` | `DEFAULT FALSE` | 是否接收短信通知 |
| `system_notification` | `BOOLEAN` | `DEFAULT TRUE` | 是否接收系统内通知 |
| `notification_channels` | `JSON` | `NULL` | 通知渠道列表 |
| `alert_levels` | `JSON` | `NULL` | 接收的预警级别 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_user_id` (`user_id`) - 唯一索引

### 2.3 标本管理相关表

#### 2.3.1 `samples_sample` - 标本表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 标本ID |
| `sample_code` | `VARCHAR(100)` | `UNIQUE NOT NULL` | 标本编号 |
| `patient_id` | `VARCHAR(100)` | `NOT NULL` | 患者ID |
| `patient_name` | `VARCHAR(100)` | `NOT NULL` | 患者姓名 |
| `patient_gender` | `VARCHAR(10)` | `NULL` | 患者性别 |
| `patient_age` | `INT` | `NULL` | 患者年龄 |
| `department` | `VARCHAR(100)` | `NOT NULL` | 申请科室 |
| `doctor_name` | `VARCHAR(100)` | `NULL` | 申请医生 |
| `collection_time` | `DATETIME` | `NOT NULL` | 采集时间 |
| `received_time` | `DATETIME` | `NULL` | 接收时间 |
| `processing_time` | `DATETIME` | `NULL` | 检验开始时间 |
| `completed_time` | `DATETIME` | `NULL` | 检验完成时间 |
| `status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'collected'` | 标本状态 |
| `expected_processing_time` | `INT` | `DEFAULT 30` | 预计处理时间(分钟) |
| `priority` | `VARCHAR(20)` | `DEFAULT 'normal'` | 优先级 |
| `results` | `JSON` | `NULL` | 检验结果 |
| `notes` | `TEXT` | `NULL` | 备注信息 |
| `created_by` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_user(id)` | 创建人 |
| `updated_by` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_user(id)` | 更新人 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_sample_code` (`sample_code`) - 唯一索引
- `idx_patient_id` (`patient_id`) - 普通索引
- `idx_collection_time` (`collection_time`) - 普通索引
- `idx_status` (`status`) - 普通索引
- `idx_department` (`department`) - 普通索引
- `idx_created_at` (`created_at`) - 普通索引

#### 2.3.2 `samples_test_item` - 检验项目表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 检验项目ID |
| `code` | `VARCHAR(50)` | `UNIQUE NOT NULL` | 项目代码 |
| `name` | `VARCHAR(100)` | `NOT NULL` | 项目名称 |
| `category` | `VARCHAR(50)` | `NOT NULL` | 项目类别 |
| `standard_processing_time` | `INT` | `NOT NULL DEFAULT 30` | 标准处理时间(分钟) |
| `description` | `TEXT` | `NULL` | 项目描述 |
| `is_active` | `BOOLEAN` | `DEFAULT TRUE` | 是否激活 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_code` (`code`) - 唯一索引
- `idx_name` (`name`) - 普通索引
- `idx_category` (`category`) - 普通索引

#### 2.3.3 `samples_sample_test_items` - 标本-检验项目关联表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `sample_id` | `BIGINT` | `FOREIGN KEY REFERENCES samples_sample(id)` | 标本ID |
| `test_item_id` | `BIGINT` | `FOREIGN KEY REFERENCES samples_test_item(id)` | 检验项目ID |
| `PRIMARY KEY` | - | `(sample_id, test_item_id)` | 复合主键 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |

#### 2.3.4 `samples_sample_status_history` - 标本状态历史表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 历史记录ID |
| `sample_id` | `BIGINT` | `FOREIGN KEY REFERENCES samples_sample(id)` | 标本ID |
| `status` | `VARCHAR(20)` | `NOT NULL` | 状态 |
| `changed_by` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_user(id)` | 操作人 |
| `note` | `TEXT` | `NULL` | 备注 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |

**索引**：
- `idx_sample_id` (`sample_id`) - 普通索引
- `idx_created_at` (`created_at`) - 普通索引
- `idx_status` (`status`) - 普通索引

### 2.4 预警管理相关表

#### 2.4.1 `alerts_alert_configuration` - 预警配置表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 配置ID |
| `test_item_id` | `BIGINT` | `FOREIGN KEY REFERENCES samples_test_item(id) NULL` | 检验项目ID(可为空表示全局配置) |
| `warning_threshold` | `INT` | `NOT NULL` | 警告阈值(分钟) |
| `critical_threshold` | `INT` | `NOT NULL` | 严重阈值(分钟) |
| `reminder_interval` | `INT` | `DEFAULT 15` | 提醒间隔(分钟) |
| `is_active` | `BOOLEAN` | `DEFAULT TRUE` | 是否激活 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_test_item_id` (`test_item_id`) - 普通索引
- `idx_is_active` (`is_active`) - 普通索引

#### 2.4.2 `alerts_alert` - 预警表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 预警ID |
| `sample_id` | `BIGINT` | `FOREIGN KEY REFERENCES samples_sample(id)` | 标本ID |
| `test_item_id` | `BIGINT` | `FOREIGN KEY REFERENCES samples_test_item(id)` | 检验项目ID |
| `alert_type` | `VARCHAR(20)` | `NOT NULL DEFAULT 'timeout'` | 预警类型 |
| `severity` | `VARCHAR(20)` | `NOT NULL DEFAULT 'warning'` | 严重程度 |
| `message` | `TEXT` | `NOT NULL` | 预警消息 |
| `status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'pending'` | 预警状态 |
| `timeout_minutes` | `INT` | `NULL` | 超时分钟数 |
| `acknowledged_by` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_user(id) NULL` | 确认人 |
| `acknowledged_at` | `DATETIME` | `NULL` | 确认时间 |
| `confirmation_note` | `TEXT` | `NULL` | 确认备注 |
| `resolved_by` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_user(id) NULL` | 解决人 |
| `resolved_at` | `DATETIME` | `NULL` | 解决时间 |
| `resolution_note` | `TEXT` | `NULL` | 解决备注 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_sample_id` (`sample_id`) - 普通索引
- `idx_status` (`status`) - 普通索引
- `idx_severity` (`severity`) - 普通索引
- `idx_created_at` (`created_at`) - 普通索引
- `idx_acknowledged_at` (`acknowledged_at`) - 普通索引
- `idx_resolved_at` (`resolved_at`) - 普通索引

#### 2.4.3 `alerts_alert_log` - 预警日志表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 日志ID |
| `alert_id` | `BIGINT` | `FOREIGN KEY REFERENCES alerts_alert(id)` | 预警ID |
| `sample_id` | `BIGINT` | `FOREIGN KEY REFERENCES samples_sample(id)` | 标本ID |
| `action` | `VARCHAR(50)` | `NOT NULL` | 操作类型 |
| `old_status` | `VARCHAR(20)` | `NULL` | 原状态 |
| `new_status` | `VARCHAR(20)` | `NULL` | 新状态 |
| `note` | `TEXT` | `NULL` | 备注 |
| `performed_by` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_user(id)` | 操作人 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |

**索引**：
- `idx_alert_id` (`alert_id`) - 普通索引
- `idx_sample_id` (`sample_id`) - 普通索引
- `idx_action` (`action`) - 普通索引
- `idx_created_at` (`created_at`) - 普通索引

#### 2.4.4 `alerts_notification` - 通知表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 通知ID |
| `user_id` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_user(id)` | 接收用户ID |
| `related_alert_id` | `BIGINT` | `FOREIGN KEY REFERENCES alerts_alert(id) NULL` | 相关预警ID |
| `related_sample_id` | `BIGINT` | `FOREIGN KEY REFERENCES samples_sample(id) NULL` | 相关标本ID |
| `title` | `VARCHAR(200)` | `NOT NULL` | 通知标题 |
| `content` | `TEXT` | `NOT NULL` | 通知内容 |
| `notification_type` | `VARCHAR(50)` | `NOT NULL` | 通知类型 |
| `severity` | `VARCHAR(20)` | `DEFAULT 'normal'` | 严重程度 |
| `is_read` | `BOOLEAN` | `DEFAULT FALSE` | 是否已读 |
| `channel` | `VARCHAR(50)` | `NULL` | 通知渠道 |
| `delivered` | `BOOLEAN` | `DEFAULT FALSE` | 是否已送达 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_user_id` (`user_id`) - 普通索引
- `idx_is_read` (`is_read`) - 普通索引
- `idx_created_at` (`created_at`) - 普通索引
- `idx_related_alert_id` (`related_alert_id`) - 普通索引
- `idx_related_sample_id` (`related_sample_id`) - 普通索引

### 2.5 统计分析相关表

#### 2.5.1 `statistics_statistical_report` - 统计报表表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 报表ID |
| `report_name` | `VARCHAR(200)` | `NOT NULL` | 报表名称 |
| `report_type` | `VARCHAR(50)` | `NOT NULL` | 报表类型 |
| `time_range_start` | `DATETIME` | `NOT NULL` | 统计开始时间 |
| `time_range_end` | `DATETIME` | `NOT NULL` | 统计结束时间 |
| `report_data` | `JSON` | `NOT NULL` | 报表数据 |
| `file_path` | `VARCHAR(500)` | `NULL` | 导出文件路径 |
| `file_format` | `VARCHAR(20)` | `NULL` | 文件格式 |
| `created_by` | `BIGINT` | `FOREIGN KEY REFERENCES accounts_user(id)` | 创建人 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |

**索引**：
- `idx_report_type` (`report_type`) - 普通索引
- `idx_time_range` (`time_range_start`, `time_range_end`) - 复合索引
- `idx_created_at` (`created_at`) - 普通索引

#### 2.5.2 `statistics_daily_summary` - 每日统计摘要表

| 字段名 | 数据类型 | 约束 | 描述 |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PRIMARY KEY AUTO_INCREMENT` | 摘要ID |
| `summary_date` | `DATE` | `NOT NULL UNIQUE` | 统计日期 |
| `total_samples` | `INT` | `DEFAULT 0` | 总标本数 |
| `completed_samples` | `INT` | `DEFAULT 0` | 完成标本数 |
| `timeout_samples` | `INT` | `DEFAULT 0` | 超时标本数 |
| `warning_alerts` | `INT` | `DEFAULT 0` | 警告级预警数 |
| `critical_alerts` | `INT` | `DEFAULT 0` | 严重级预警数 |
| `avg_processing_time` | `DECIMAL(10,2)` | `DEFAULT 0.00` | 平均处理时间(分钟) |
| `department_stats` | `JSON` | `NULL` | 科室统计详情 |
| `test_item_stats` | `JSON` | `NULL` | 检验项目统计详情 |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` | 更新时间 |

**索引**：
- `idx_summary_date` (`summary_date`) - 唯一索引

## 3. 表关系图

以下是系统主要表之间的关系图：

```mermaid
erdFontSizes: 12

entity "accounts_user" as user {
  id BIGINT PK
  username VARCHAR
  password VARCHAR
  email VARCHAR
  full_name VARCHAR
  department VARCHAR
  phone_number VARCHAR
  is_active BOOLEAN
  is_staff BOOLEAN
  is_superuser BOOLEAN
  last_login DATETIME
  date_joined DATETIME
}

entity "accounts_role" as role {
  id BIGINT PK
  name VARCHAR
  code VARCHAR
  description TEXT
  is_active BOOLEAN
}

entity "accounts_permission" as permission {
  id BIGINT PK
  name VARCHAR
  code VARCHAR
  description TEXT
  category VARCHAR
  is_active BOOLEAN
}

entity "system_department" as dept {
  id BIGINT PK
  code VARCHAR
  name VARCHAR
  description TEXT
  contact_person VARCHAR
  contact_phone VARCHAR
  is_active BOOLEAN
}

entity "system_config" as config {
  id BIGINT PK
  key VARCHAR
  value TEXT
  description TEXT
  config_type VARCHAR
  is_active BOOLEAN
}

entity "system_notification_setting" as notify_setting {
  id BIGINT PK
  user_id BIGINT FK
  alert_notification BOOLEAN
  email_notification BOOLEAN
  sms_notification BOOLEAN
  system_notification BOOLEAN
  notification_channels JSON
  alert_levels JSON
}

entity "samples_sample" as sample {
  id BIGINT PK
  sample_code VARCHAR
  patient_id VARCHAR
  patient_name VARCHAR
  department VARCHAR
  collection_time DATETIME
  received_time DATETIME
  processing_time DATETIME
  completed_time DATETIME
  status VARCHAR
  expected_processing_time INT
  created_by BIGINT FK
  updated_by BIGINT FK
}

entity "samples_test_item" as test_item {
  id BIGINT PK
  code VARCHAR
  name VARCHAR
  category VARCHAR
  standard_processing_time INT
  is_active BOOLEAN
}

entity "samples_sample_status_history" as status_history {
  id BIGINT PK
  sample_id BIGINT FK
  status VARCHAR
  changed_by BIGINT FK
  note TEXT
}

entity "alerts_alert_configuration" as alert_config {
  id BIGINT PK
  test_item_id BIGINT FK
  warning_threshold INT
  critical_threshold INT
  reminder_interval INT
  is_active BOOLEAN
}

entity "alerts_alert" as alert {
  id BIGINT PK
  sample_id BIGINT FK
  test_item_id BIGINT FK
  alert_type VARCHAR
  severity VARCHAR
  message TEXT
  status VARCHAR
  timeout_minutes INT
  acknowledged_by BIGINT FK
  resolved_by BIGINT FK
}

entity "alerts_alert_log" as alert_log {
  id BIGINT PK
  alert_id BIGINT FK
  sample_id BIGINT FK
  action VARCHAR
  old_status VARCHAR
  new_status VARCHAR
  note TEXT
  performed_by BIGINT FK
}

entity "alerts_notification" as notification {
  id BIGINT PK
  user_id BIGINT FK
  related_alert_id BIGINT FK
  related_sample_id BIGINT FK
  title VARCHAR
  content TEXT
  notification_type VARCHAR
  severity VARCHAR
  is_read BOOLEAN
}

entity "statistics_statistical_report" as report {
  id BIGINT PK
  report_name VARCHAR
  report_type VARCHAR
  time_range_start DATETIME
  time_range_end DATETIME
  report_data JSON
  file_path VARCHAR
  created_by BIGINT FK
}

entity "statistics_daily_summary" as daily_summary {
  id BIGINT PK
  summary_date DATE
  total_samples INT
  completed_samples INT
  timeout_samples INT
  warning_alerts INT
  critical_alerts INT
  avg_processing_time DECIMAL
}

-- 关系定义
user ||--o{ notify_setting : has
user ||--o{ sample : creates
user ||--o{ sample : updates
user ||--o{ status_history : changes
user ||--o{ alert : acknowledges
user ||--o{ alert : resolves
user ||--o{ alert_log : performs
user ||--o{ notification : receives
user ||--o{ report : generates

role ||--o{ user : assigned_to
permission ||--o{ role : assigned_to

test_item ||--o{ alert_config : configures
test_item ||--o{ sample : included_in

sample ||--o{ status_history : has
sample ||--o{ alert : triggers
sample ||--o{ alert_log : referenced_in
sample ||--o{ notification : referenced_in

alert ||--o{ alert_log : generates
alert ||--o{ notification : triggers
```

## 4. 数据完整性设计

### 4.1 主键和外键约束

- 所有表都有自增的主键ID
- 表之间的关联通过外键约束保证引用完整性
- 适当使用复合主键确保数据唯一性

### 4.2 字段约束

- 对关键字段设置非空约束
- 对唯一标识字段设置唯一约束
- 使用默认值确保字段有合理的初始值
- 对时间戳字段设置自动更新

### 4.3 索引设计

- 对频繁查询的字段创建索引
- 对外键字段创建索引以提高关联查询性能
- 对唯一标识字段创建唯一索引
- 对时间范围查询创建索引
- 考虑复合索引优化多字段查询

## 5. 性能优化考虑

### 5.1 查询优化

- 为频繁查询的字段创建合适的索引
- 避免在大表上进行全表扫描
- 使用JOIN代替多次单表查询
- 合理使用子查询

### 5.2 数据分区

对于历史数据较多的表（如标本表、预警表、统计报表表），可以考虑按时间进行分区，提高查询性能：

```sql
-- 示例：按年对标本表进行分区
ALTER TABLE samples_sample PARTITION BY RANGE (YEAR(created_at)) (
  PARTITION p2023 VALUES LESS THAN (2024),
  PARTITION p2024 VALUES LESS THAN (2025),
  PARTITION p2025 VALUES LESS THAN (2026),
  PARTITION future VALUES LESS THAN MAXVALUE
);
```

### 5.3 缓存策略

- 使用Redis缓存热点数据
- 缓存统计分析结果
- 缓存系统配置
- 定期更新缓存

## 6. 数据安全设计

### 6.1 敏感数据加密

- 用户密码使用Django的密码哈希机制加密存储
- 敏感的患者信息可考虑加密存储
- 传输过程中使用HTTPS加密

### 6.2 权限控制

- 基于角色的访问控制（RBAC）
- 细粒度的权限管理
- 数据访问审计日志

### 6.3 数据备份与恢复

- 定期全量备份
- 增量备份
- 异地备份
- 制定恢复策略和流程

## 7. 数据库扩展策略

### 7.1 水平扩展

- 读写分离：主库负责写操作，从库负责读操作
- 数据库分片：按业务或数据特征进行分片

### 7.2 垂直扩展

- 优化索引
- 优化查询语句
- 升级硬件资源

## 8. 总结

本数据库设计遵循了关系型数据库设计的最佳实践，通过合理的表结构设计、关系定义和索引优化，确保了系统的性能和可扩展性。同时，考虑了数据完整性、安全性和备份恢复策略，为系统的稳定运行提供了保障。随着业务的发展，可以根据实际情况进行相应的优化和扩展。