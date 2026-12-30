-- 标本超时未检预警软件数据库优化脚本
-- 此脚本包含索引优化、查询优化和性能调优的SQL语句

-- 创建必要的索引以提高查询性能
-- 1. 标本表索引
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_sample_barcode ON sample_alert_system.sample(barcode);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_sample_collection_time ON sample_alert_system.sample(collection_time);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_sample_status ON sample_alert_system.sample(status);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_sample_test_item ON sample_alert_system.sample(test_item_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_sample_patient_id ON sample_alert_system.sample(patient_id);

-- 2. 复合索引，用于常见查询模式
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_sample_status_test_item ON sample_alert_system.sample(status, test_item_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_sample_collection_time_status ON sample_alert_system.sample(collection_time, status);

-- 3. 预警表索引
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_alert_sample ON sample_alert_system.alert(sample_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_alert_created_at ON sample_alert_system.alert(created_at);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_alert_level ON sample_alert_system.alert(alert_level);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_alert_status ON sample_alert_system.alert(status);

-- 4. 预警规则表索引
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_alert_rule_test_item ON sample_alert_system.alert_rule(test_item_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_alert_rule_active ON sample_alert_system.alert_rule(active);

-- 5. 测试项目表索引
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_test_item_code ON sample_alert_system.test_item(code);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_test_item_active ON sample_alert_system.test_item(active);

-- 6. 全文搜索索引
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_sample_patient_name_trgm ON sample_alert_system.sample USING GIN (patient_name gin_trgm_ops);

-- 优化表结构
-- 1. 为标本表添加分区（基于时间）
DO $$
BEGIN
    -- 检查分区表是否已存在
    IF NOT EXISTS (
        SELECT 1 
        FROM pg_class c
        JOIN pg_namespace n ON c.relnamespace = n.oid
        WHERE c.relname = 'sample' 
          AND n.nspname = 'sample_alert_system'
          AND c.relkind = 'p'
    ) THEN
        -- 注意：实际分区需要预先规划分区策略，这里仅提供示例
        RAISE NOTICE '标本表尚未分区，建议根据时间范围进行分区';
    END IF;
END
$$;

-- 2. 优化表的存储参数
ALTER TABLE sample_alert_system.sample SET (autovacuum_analyze_scale_factor = 0.05); -- 自动分析阈值设为5%
ALTER TABLE sample_alert_system.alert SET (autovacuum_analyze_scale_factor = 0.05);

-- 3. VACUUM设置优化
ALTER TABLE sample_alert_system.sample SET (autovacuum_vacuum_scale_factor = 0.1); -- 自动清理阈值设为10%
ALTER TABLE sample_alert_system.alert SET (autovacuum_vacuum_scale_factor = 0.1);

-- 4. 设置表空间（如果有单独的表空间用于数据和索引）
-- ALTER TABLE sample_alert_system.sample SET TABLESPACE data_tablespace;
-- ALTER INDEX idx_sample_barcode SET TABLESPACE index_tablespace;

-- 创建优化的视图
-- 1. 预警状态视图
CREATE OR REPLACE VIEW sample_alert_system.vw_pending_alerts AS
SELECT 
    a.id,
    a.sample_id,
    s.barcode,
    s.patient_name,
    s.patient_id,
    ti.name AS test_item_name,
    a.alert_level,
    a.created_at,
    a.description
FROM 
    sample_alert_system.alert a
JOIN 
    sample_alert_system.sample s ON a.sample_id = s.id
JOIN 
    sample_alert_system.test_item ti ON s.test_item_id = ti.id
WHERE 
    a.status = 'pending'
ORDER BY 
    a.created_at DESC;

-- 2. 标本状态统计视图
CREATE OR REPLACE VIEW sample_alert_system.vw_sample_statistics AS
SELECT 
    ti.id AS test_item_id,
    ti.name AS test_item_name,
    COUNT(s.id) AS total_samples,
    SUM(CASE WHEN s.status = 'collected' THEN 1 ELSE 0 END) AS collected_samples,
    SUM(CASE WHEN s.status = 'received' THEN 1 ELSE 0 END) AS received_samples,
    SUM(CASE WHEN s.status = 'processing' THEN 1 ELSE 0 END) AS processing_samples,
    SUM(CASE WHEN s.status = 'completed' THEN 1 ELSE 0 END) AS completed_samples,
    SUM(CASE WHEN s.status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled_samples
FROM 
    sample_alert_system.test_item ti
LEFT JOIN 
    sample_alert_system.sample s ON ti.id = s.test_item_id
GROUP BY 
    ti.id, ti.name;

-- 创建优化的查询函数
-- 1. 批量更新标本状态的函数
CREATE OR REPLACE FUNCTION sample_alert_system.update_samples_status(
    p_sample_ids INTEGER[],
    p_new_status VARCHAR
) RETURNS INTEGER AS $$
DECLARE
    updated_count INTEGER;
BEGIN
    -- 使用数组参数进行批量更新
    UPDATE sample_alert_system.sample
    SET status = p_new_status,
        updated_at = NOW()
    WHERE id = ANY(p_sample_ids);
    
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RETURN updated_count;
END;
$$ LANGUAGE plpgsql;

-- 2. 查找超时标本的函数
CREATE OR REPLACE FUNCTION sample_alert_system.find_overdue_samples(
    p_threshold_minutes INTEGER
) RETURNS SETOF sample_alert_system.sample AS $$
BEGIN
    -- 使用索引优化的查询查找超时标本
    RETURN QUERY
    SELECT s.*
    FROM sample_alert_system.sample s
    JOIN sample_alert_system.test_item ti ON s.test_item_id = ti.id
    WHERE 
        s.status IN ('collected', 'received', 'processing')
        AND (NOW() - s.collection_time) > (ti.default_processing_time * INTERVAL '1 minute')
    ORDER BY 
        (NOW() - s.collection_time) DESC;
END;
$$ LANGUAGE plpgsql STABLE;

-- 优化配置参数（建议在postgresql.conf中设置）
-- 以下是优化建议，可根据实际硬件配置调整
/*
-- 内存相关参数
shared_buffers = 4GB          # 系统内存的25%
work_mem = 32MB               # 用于复杂查询的内存
maintenance_work_mem = 1GB    # 维护操作的内存

-- 查询优化参数
effective_cache_size = 12GB   # 系统内存的75%
default_statistics_target = 100
random_page_cost = 1.1        # SSD存储设置

-- 并行查询参数
max_worker_processes = 8      # CPU核心数
max_parallel_workers = 8      # 与max_worker_processes相同
max_parallel_workers_per_gather = 4

-- 连接和性能参数
max_connections = 200
idle_in_transaction_session_timeout = 60000
statement_timeout = 30000     # 5分钟超时

-- 自动清理参数
autovacuum = on
autovacuum_max_workers = 4
autovacuum_naptime = 1min
*/

-- 收集统计信息
ANALYZE VERBOSE sample_alert_system.sample;
ANALYZE VERBOSE sample_alert_system.alert;
ANALYZE VERBOSE sample_alert_system.alert_rule;
ANALYZE VERBOSE sample_alert_system.test_item;

-- 优化完成信息
SELECT '数据库优化完成' AS status;
SELECT '已创建' || count(*) || '个索引' AS indexes_created 
FROM pg_indexes 
WHERE schemaname = 'sample_alert_system';