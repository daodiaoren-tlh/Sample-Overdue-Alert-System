from django.contrib import admin
from django.urls import path, include
from rest_framework import routers
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenVerifyView

# 导入各个应用的路由
from apps.accounts.urls import router as accounts_router
from apps.alerts.urls import router as alerts_router
from apps.system.urls import router as system_router
from apps.statistics.urls import router as statistics_router

# 创建主路由器
main_router = routers.DefaultRouter()

# 注册各个应用的路由
main_router.registry.extend(accounts_router.registry)
main_router.registry.extend(alerts_router.registry)
main_router.registry.extend(system_router.registry)
main_router.registry.extend(statistics_router.registry)

urlpatterns = [
    # 管理后台
    path('admin/', admin.site.urls),
    
    # API路由
    path('api/', include(main_router.urls)),
    
    # JWT认证路由
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/token/verify/', TokenVerifyView.as_view(), name='token_verify'),
    
    # 健康检查路由
    path('api/health/', include('health_check.urls')),
    
    # 导入各应用的独立URL
    path('api/accounts/', include('apps.accounts.urls')),
    path('api/alerts/', include('apps.alerts.urls')),
    path('api/system/', include('apps.system.urls')),
    path('api/statistics/', include('apps.statistics.urls')),
]