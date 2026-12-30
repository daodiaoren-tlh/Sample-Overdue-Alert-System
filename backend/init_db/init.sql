-- 标本超时未检预警软件数据库初始化脚本

-- 创建数据库扩展
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS btree_gin;

-- 创建权限
GRANT ALL PRIVILEGES ON DATABASE sample_alert_db TO sample_alert_user;

-- 为后续数据库迁移准备
DO $$
BEGIN
    -- 确保创建必要的schema
    IF NOT EXISTS (SELECT schema_name FROM information_schema.schemata WHERE schema_name = 'public') THEN
        CREATE SCHEMA public;
    END IF;
    
    -- 为用户授权schema
    GRANT ALL ON SCHEMA public TO sample_alert_user;
    
    -- 为future tables设置默认权限
    ALTER DEFAULT PRIVILEGES IN SCHEMA public
        GRANT ALL ON TABLES TO sample_alert_user;
    
    ALTER DEFAULT PRIVILEGES IN SCHEMA public
        GRANT ALL ON SEQUENCES TO sample_alert_user;
    
    ALTER DEFAULT PRIVILEGES IN SCHEMA public
        GRANT ALL ON FUNCTIONS TO sample_alert_user;
END
$$;

-- 输出初始化完成信息
SELECT '数据库初始化完成' AS status;