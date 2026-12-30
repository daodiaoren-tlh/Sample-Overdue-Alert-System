from django.urls import path, include
from rest_framework.routers import DefaultRouter

from apps.samples.views import (
    SampleTypeViewSet,
    TestItemViewSet,
    SampleViewSet,
    SampleTestItemViewSet,
    SampleBatchViewSet
)

# 创建路由器
router = DefaultRouter()

# 注册标本类型视图集
router.register(r'sample-types', SampleTypeViewSet, basename='sample-type')

# 注册检验项目视图集
router.register(r'test-items', TestItemViewSet, basename='test-item')

# 注册标本视图集
router.register(r'samples', SampleViewSet, basename='sample')

# 注册标本检验项目视图集
router.register(r'sample-test-items', SampleTestItemViewSet, basename='sample-test-item')

# 注册标本批次视图集
router.register(r'batches', SampleBatchViewSet, basename='sample-batch')

# 定义额外的URL模式
urlpatterns = [
    # 包含路由器生成的URL
    path('', include(router.urls)),
    
    # 这里可以添加额外的自定义URL，如果需要的话
    # 例如：path('custom-action/', views.custom_action, name='custom-action'),
]

# API根路由名称
app_name = 'samples'
