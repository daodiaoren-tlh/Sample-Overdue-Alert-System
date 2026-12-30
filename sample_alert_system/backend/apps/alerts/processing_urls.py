from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.alerts.processing_views import (
    AlertProcessingRecordViewSet,
    AlertProcessingEfficiencyViewSet,
    AlertDelegationViewSet,
    AlertActionViewSet,
    AlertProcessingBulkActionView
)

# 创建路由器
router = DefaultRouter()

# 注册处理记录视图集
router.register(
    r'processing-records', 
    AlertProcessingRecordViewSet, 
    basename='alert-processing-record'
)

# 注册处理效率统计视图集
router.register(
    r'processing-efficiencies', 
    AlertProcessingEfficiencyViewSet, 
    basename='alert-processing-efficiency'
)

# 注册委托记录视图集
router.register(
    r'delegations', 
    AlertDelegationViewSet, 
    basename='alert-delegation'
)

# 注册处理动作视图集
router.register(
    r'actions', 
    AlertActionViewSet, 
    basename='alert-action'
)

# 定义额外的URL模式
urlpatterns = [
    # 包含路由器生成的URL
    path('', include(router.urls)),
    
    # 批量处理预警
    path('bulk-actions/', 
         AlertProcessingBulkActionView.as_view(), 
         name='alert-bulk-action'),
    
    # 预警关联的处理记录 - 在alerts应用的主urls.py中会包含这个路径
    # path('<int:alert_pk>/processing-records/', 
    #      AlertProcessingRecordViewSet.as_view({'get': 'list', 'post': 'create'}), 
    #      name='alert-processing-records'),
    
    # 预警关联的处理效率统计 - 在alerts应用的主urls.py中会包含这个路径
    # path('<int:alert_pk>/processing-efficiency/', 
    #      AlertProcessingEfficiencyViewSet.as_view({'get': 'retrieve'}), 
    #      name='alert-processing-efficiency'),
    
    # 预警关联的委托记录 - 在alerts应用的主urls.py中会包含这个路径
    # path('<int:alert_pk>/delegations/', 
    #      AlertDelegationViewSet.as_view({'get': 'list', 'post': 'create'}), 
    #      name='alert-delegations'),
    
    # 预警可用的动作列表 - 在alerts应用的主urls.py中会包含这个路径
    # path('<int:alert_pk>/available-actions/', 
    #      AlertActionViewSet.as_view({'get': 'available_actions'}), 
    #      name='alert-available-actions'),
]
