from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    SystemConfigViewSet,
    OperationLogViewSet,
    DataBackupViewSet,
    BackupScheduleViewSet,
    InterfaceConfigViewSet,
    SystemVersionViewSet,
    SystemInfoView
)

# 创建默认路由器
router = DefaultRouter()

# 注册系统配置视图集
router.register(r'system-config', SystemConfigViewSet, basename='system-config')

# 注册操作日志视图集
router.register(r'operation-logs', OperationLogViewSet, basename='operation-log')

# 注册数据备份视图集
router.register(r'data-backups', DataBackupViewSet, basename='data-backup')

# 注册备份计划视图集
router.register(r'backup-schedules', BackupScheduleViewSet, basename='backup-schedule')

# 注册接口配置视图集
router.register(r'interface-configs', InterfaceConfigViewSet, basename='interface-config')

# 注册系统版本视图集
router.register(r'system-versions', SystemVersionViewSet, basename='system-version')

# 注册系统信息视图
router.register(r'system-info', SystemInfoView, basename='system-info')

# 定义额外的系统管理模块路由
urlpatterns = [
    # 包含路由器生成的所有路由
    path('', include(router.urls)),
    
    # 系统配置相关额外路由
    path('system-config/by-type/', SystemConfigViewSet.as_view({'get': 'by_type'}), name='system-config-by-type'),
    path('system-config/batch-update/', SystemConfigViewSet.as_view({'post': 'batch_update'}), name='system-config-batch-update'),
    
    # 操作日志统计路由
    path('operation-logs/stats/', OperationLogViewSet.as_view({'get': 'stats'}), name='operation-log-stats'),
    
    # 数据备份操作路由
    path('data-backups/create-backup/', DataBackupViewSet.as_view({'post': 'create_backup'}), name='data-backup-create'),
    path('data-backups/<int:pk>/restore/', DataBackupViewSet.as_view({'post': 'restore'}), name='data-backup-restore'),
    path('data-backups/<int:pk>/delete-file/', DataBackupViewSet.as_view({'delete': 'delete_file'}), name='data-backup-delete-file'),
    
    # 备份计划操作路由
    path('backup-schedules/<int:pk>/toggle/', BackupScheduleViewSet.as_view({'post': 'toggle'}), name='backup-schedule-toggle'),
    
    # 接口配置测试路由
    path('interface-configs/<int:pk>/test-connection/', InterfaceConfigViewSet.as_view({'post': 'test_connection'}), name='interface-config-test'),
    
    # 系统版本信息路由
    path('system-versions/current/', SystemVersionViewSet.as_view({'get': 'current'}), name='system-version-current'),
    
    # 系统信息和健康状态路由
    path('system-info/info/', SystemInfoView.as_view({'get': 'info'}), name='system-info-detail'),
    path('system-info/health/', SystemInfoView.as_view({'get': 'health'}), name='system-health'),
]
