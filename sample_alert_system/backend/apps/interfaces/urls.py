from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    InterfaceTypeViewSet,
    InterfaceConnectionViewSet,
    InterfaceOperationViewSet,
    InterfaceLogViewSet,
    LISInterfaceConfigViewSet,
    NotificationInterfaceConfigViewSet,
    InterfaceMappingViewSet,
    InterfaceCallbackViewSet,
    CallbackLogViewSet,
    InterfaceManagementView
)

# 创建路由器
router = DefaultRouter()

# 注册接口类型视图集
router.register(r'interface-types', InterfaceTypeViewSet, basename='interface-type')

# 注册接口连接视图集
router.register(r'interface-connections', InterfaceConnectionViewSet, basename='interface-connection')

# 注册接口操作视图集
router.register(r'interface-operations', InterfaceOperationViewSet, basename='interface-operation')

# 注册接口日志视图集
router.register(r'interface-logs', InterfaceLogViewSet, basename='interface-log')

# 注册LIS接口配置视图集
router.register(r'lis-configs', LISInterfaceConfigViewSet, basename='lis-config')

# 注册通知接口配置视图集
router.register(r'notification-configs', NotificationInterfaceConfigViewSet, basename='notification-config')

# 注册接口数据映射视图集
router.register(r'interface-mappings', InterfaceMappingViewSet, basename='interface-mapping')

# 注册接口回调配置视图集
router.register(r'callbacks', InterfaceCallbackViewSet, basename='interface-callback')

# 注册回调日志视图集
router.register(r'callback-logs', CallbackLogViewSet, basename='callback-log')

# 注册接口管理视图集
router.register(r'management', InterfaceManagementView, basename='interface-management')

# 定义额外的URL模式
urlpatterns = [
    # 包含路由器生成的URL
    path('', include(router.urls)),
    
    # 接口连接测试路由 - 已通过action实现
    # 接口数据同步路由 - 已通过action实现
    # 通知发送测试路由 - 已通过action实现
    # 回调测试路由 - 已通过action实现
]

# 为了方便引用，定义路由器作为接口路由器
def get_interface_router():
    """
    获取接口路由，用于在主URL配置中注册
    """
    return router
