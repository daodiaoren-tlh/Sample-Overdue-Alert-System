"""URL路由配置"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

urlpatterns = [
    # Django管理后台
    path('admin/', admin.site.urls),
    
    # API认证相关
    path('api/auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/auth/token/verify/', TokenVerifyView.as_view(), name='token_verify'),
    
    # 业务模块API路由
    path('api/v1/accounts/', include('apps.accounts.api.v1.urls')),
    path('api/v1/samples/', include('apps.samples.api.v1.urls')),
    path('api/v1/rules/', include('apps.rules.api.v1.urls')),
    path('api/v1/alerts/', include('apps.alerts.api.v1.urls')),
    path('api/v1/processing/', include('apps.processing.api.v1.urls')),
    path('api/v1/statistics/', include('apps.statistics.api.v1.urls')),
    path('api/v1/system/', include('apps.system.api.v1.urls')),
    
    # 健康检查
    path('api/health/', include('core.health_check.urls')),
]

# 开发环境下提供媒体文件访问
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

# 自定义管理后台标题
admin.site.site_header = '检验科标本超时未检预警系统'
admin.site.site_title = '标本超时预警系统管理后台'
admin.site.index_title = '系统管理'