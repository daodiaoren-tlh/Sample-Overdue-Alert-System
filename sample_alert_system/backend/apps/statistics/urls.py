from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    StatisticsDimensionViewSet,
    TimeRangeViewSet,
    ChartTypeViewSet,
    StatisticalReportViewSet,
    DashboardViewSet,
    DataAnalysisViewSet
)

# 创建默认路由器
router = DefaultRouter()

# 注册统计维度配置视图集
router.register(r'statistics-dimensions', StatisticsDimensionViewSet, basename='statistics-dimension')

# 注册时间范围配置视图集
router.register(r'time-ranges', TimeRangeViewSet, basename='time-range')

# 注册图表类型配置视图集
router.register(r'chart-types', ChartTypeViewSet, basename='chart-type')

# 注册统计报表视图集
router.register(r'statistical-reports', StatisticalReportViewSet, basename='statistical-report')

# 注册仪表盘视图集
router.register(r'dashboard', DashboardViewSet, basename='dashboard')

# 注册数据分析视图集
router.register(r'data-analysis', DataAnalysisViewSet, basename='data-analysis')

# 定义额外的URL模式
urlpatterns = [
    # 使用路由器的URL配置
    path('', include(router.urls)),
    
    # 统计维度相关
    path('statistics-dimensions/available-types/', 
         StatisticsDimensionViewSet.as_view({'get': 'available_types'}),
         name='statistics-dimension-available-types'),
    
    # 时间范围相关
    path('time-ranges/quick-options/', 
         TimeRangeViewSet.as_view({'get': 'quick_options'}),
         name='time-range-quick-options'),
    
    # 图表类型相关
    path('chart-types/chart-options/', 
         ChartTypeViewSet.as_view({'get': 'chart_options'}),
         name='chart-type-chart-options'),
    
    # 报表相关操作
    path('statistical-reports/<int:pk>/regenerate/', 
         StatisticalReportViewSet.as_view({'post': 'regenerate_report'}),
         name='statistical-report-regenerate'),
    path('statistical-reports/<int:pk>/export-excel/', 
         StatisticalReportViewSet.as_view({'get': 'export_to_excel'}),
         name='statistical-report-export-excel'),
    path('statistical-reports/<int:pk>/preview-data/', 
         StatisticalReportViewSet.as_view({'get': 'preview_data'}),
         name='statistical-report-preview-data'),
    
    # 仪表盘相关
    path('dashboard/get-dashboard-data/', 
         DashboardViewSet.as_view({'post': 'get_dashboard_data'}),
         name='dashboard-get-data'),
    path('dashboard/get-overview/', 
         DashboardViewSet.as_view({'get': 'get_overview'}),
         name='dashboard-get-overview'),
    path('dashboard/get-trend-data/', 
         DashboardViewSet.as_view({'post': 'get_trend_data'}),
         name='dashboard-get-trend'),
    path('dashboard/get-department-ranking/', 
         DashboardViewSet.as_view({'post': 'get_department_ranking'}),
         name='dashboard-get-department-ranking'),
    
    # 数据分析相关
    path('data-analysis/get-reason-distribution/', 
         DataAnalysisViewSet.as_view({'post': 'get_reason_distribution'}),
         name='data-analysis-get-reason-distribution'),
    path('data-analysis/get-test-item-statistics/', 
         DataAnalysisViewSet.as_view({'post': 'get_test_item_statistics'}),
         name='data-analysis-get-test-item-statistics'),
    path('data-analysis/get-department-statistics/', 
         DataAnalysisViewSet.as_view({'post': 'get_department_statistics'}),
         name='data-analysis-get-department-statistics'),
    path('data-analysis/export-data/', 
         DataAnalysisViewSet.as_view({'post': 'export_data'}),
         name='data-analysis-export-data'),
]

# 导出URL配置供主URL使用
app_name = 'statistics'
