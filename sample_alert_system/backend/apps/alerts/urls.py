from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.alerts.views import (
    AlertViewSet, AlertRecipientViewSet, AlertPushLogViewSet,
    AlertNotificationSettingViewSet, AlertLevelViewSet,
    AlertStatusViewSet, AlertTypeViewSet
)
from apps.alerts.processing_views import (
    AlertProcessingRecordViewSet,
    AlertProcessingEfficiencyViewSet,
    AlertDelegationViewSet,
    AlertActionViewSet
)

router = DefaultRouter()

# 预警级别、状态、类型
router.register(r'levels', AlertLevelViewSet, basename='alert-level')
router.register(r'statuses', AlertStatusViewSet, basename='alert-status')
router.register(r'types', AlertTypeViewSet, basename='alert-type')

# 预警管理
router.register(r'alarms', AlertViewSet, basename='alert')

# 预警接收人管理
router.register(r'recipients', AlertRecipientViewSet, basename='alert-recipient')

# 预警推送日志
router.register(r'push-logs', AlertPushLogViewSet, basename='alert-push-log')

# 预警通知设置
router.register(r'notification-settings', AlertNotificationSettingViewSet, basename='alert-notification-setting')

urlpatterns = [
    path('', include(router.urls)),
    # 自定义API路由已通过ViewSet的@action装饰器定义
    
    # 包含处理模块的路由
    path('processing/', include('apps.alerts.processing_urls')),
    
    # 预警关联的处理记录
    path('<int:alert_pk>/processing-records/', 
         AlertProcessingRecordViewSet.as_view({'get': 'list', 'post': 'create'}), 
         name='alert-processing-records'),
    
    # 预警关联的处理效率统计
    path('<int:alert_pk>/processing-efficiency/', 
         AlertProcessingEfficiencyViewSet.as_view({'get': 'retrieve'}), 
         name='alert-processing-efficiency'),
    
    # 预警关联的委托记录
    path('<int:alert_pk>/delegations/', 
         AlertDelegationViewSet.as_view({'get': 'list', 'post': 'create'}), 
         name='alert-delegations'),
    
    # 预警可用的动作列表
    path('<int:alert_pk>/available-actions/', 
         AlertActionViewSet.as_view({'get': 'available_actions'}), 
         name='alert-available-actions'),
]
