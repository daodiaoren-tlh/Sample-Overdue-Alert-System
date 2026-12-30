import logging
import json
from datetime import datetime
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.pagination import PageNumberPagination
from django.utils import timezone

from .models import (
    StatisticsDimension,
    TimeRange,
    StatisticalReport,
    SampleStatistics,
    DepartmentStatistics,
    ReasonStatistics,
    ChartType
)
from .serializers import (
    StatisticsDimensionSerializer,
    TimeRangeSerializer,
    StatisticalReportSerializer,
    StatisticalReportListSerializer,
    SampleStatisticsSerializer,
    DepartmentStatisticsSerializer,
    ReasonStatisticsSerializer,
    ChartTypeSerializer,
    DashboardDataSerializer,
    ExportRequestSerializer
)
from .services import StatisticsService, StatisticsServiceException

logger = logging.getLogger(__name__)


# 自定义分页类
class StatisticsPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class StatisticsDimensionViewSet(viewsets.ModelViewSet):
    """
    统计维度配置视图集
    """
    queryset = StatisticsDimension.objects.all()
    serializer_class = StatisticsDimensionSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StatisticsPagination
    
    def get_queryset(self):
        queryset = super().get_queryset()
        dimension_type = self.request.query_params.get('dimension_type')
        
        if dimension_type:
            queryset = queryset.filter(dimension_type=dimension_type)
        
        return queryset
    
    @action(detail=False, methods=['get'], url_path='available-types')
    def available_types(self, request):
        """
        获取可用的维度类型
        """
        available_types = [
            {'value': 'department', 'label': '科室维度'},
            {'value': 'test_item', 'label': '检验项目维度'},
            {'value': 'delay_reason', 'label': '超时原因维度'},
            {'value': 'time', 'label': '时间维度'},
            {'value': 'sample_type', 'label': '标本类型维度'}
        ]
        return Response(available_types)


class TimeRangeViewSet(viewsets.ModelViewSet):
    """
    时间范围配置视图集
    """
    queryset = TimeRange.objects.all()
    serializer_class = TimeRangeSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StatisticsPagination
    
    @action(detail=False, methods=['get'], url_path='quick-options')
    def quick_options(self, request):
        """
        获取快速选择的时间选项
        """
        quick_options = [
            {'value': 'today', 'label': '今天'},
            {'value': 'yesterday', 'label': '昨天'},
            {'value': 'this_week', 'label': '本周'},
            {'value': 'last_week', 'label': '上周'},
            {'value': 'this_month', 'label': '本月'},
            {'value': 'last_month', 'label': '上月'},
            {'value': 'custom', 'label': '自定义'}
        ]
        return Response(quick_options)


class ChartTypeViewSet(viewsets.ModelViewSet):
    """
    图表类型配置视图集
    """
    queryset = ChartType.objects.all()
    serializer_class = ChartTypeSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StatisticsPagination
    
    @action(detail=False, methods=['get'], url_path='chart-options')
    def chart_options(self, request):
        """
        获取图表类型选项
        """
        chart_options = [
            {'value': 'bar', 'label': '柱状图'},
            {'value': 'line', 'label': '折线图'},
            {'value': 'pie', 'label': '饼图'},
            {'value': 'doughnut', 'label': '环形图'},
            {'value': 'radar', 'label': '雷达图'},
            {'value': 'scatter', 'label': '散点图'},
            {'value': 'heatmap', 'label': '热力图'},
            {'value': 'table', 'label': '表格'}
        ]
        return Response(chart_options)


class StatisticalReportViewSet(viewsets.ModelViewSet):
    """
    统计报表视图集
    """
    queryset = StatisticalReport.objects.all().order_by('-created_at')
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StatisticsPagination
    
    def get_serializer_class(self):
        if self.action == 'list':
            return StatisticalReportListSerializer
        return StatisticalReportSerializer
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # 筛选参数
        report_name = self.request.query_params.get('report_name')
        dimension_id = self.request.query_params.get('dimension_id')
        time_range_id = self.request.query_params.get('time_range_id')
        is_completed = self.request.query_params.get('is_completed')
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        
        if report_name:
            queryset = queryset.filter(report_name__icontains=report_name)
        
        if dimension_id:
            queryset = queryset.filter(dimension_id=dimension_id)
        
        if time_range_id:
            queryset = queryset.filter(time_range_id=time_range_id)
        
        if is_completed is not None:
            queryset = queryset.filter(is_completed=is_completed.lower() == 'true')
        
        if start_date:
            try:
                start_date_obj = datetime.strptime(start_date, '%Y-%m-%d')
                queryset = queryset.filter(created_at__gte=start_date_obj)
            except ValueError:
                pass
        
        if end_date:
            try:
                end_date_obj = datetime.strptime(end_date, '%Y-%m-%d')
                # 设置为当天的最后时刻
                end_date_obj = end_date_obj.replace(hour=23, minute=59, second=59)
                queryset = queryset.filter(created_at__lte=end_date_obj)
            except ValueError:
                pass
        
        return queryset
    
    def perform_create(self, serializer):
        """
        创建报表时自动生成
        """
        report = serializer.save(created_by=self.request.user)
        
        # 异步生成报表数据
        try:
            # 调用服务生成报表
            StatisticsService.generate_statistical_report(report.id)
        except Exception as e:
            logger.error(f"报表生成失败: {str(e)}")
            # 不影响创建流程，异步任务会处理失败情况
    
    @action(detail=True, methods=['post'], url_path='regenerate')
    def regenerate_report(self, request, pk=None):
        """
        重新生成报表
        """
        try:
            report = self.get_object()
            
            # 重置报表状态
            report.is_completed = False
            report.data_json = {}
            report.save()
            
            # 重新生成报表
            StatisticsService.generate_statistical_report(report.id)
            
            return Response({
                'status': 'success',
                'message': '报表开始重新生成'
            })
            
        except StatisticsServiceException as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"重新生成报表失败: {str(e)}")
            return Response({
                'status': 'error',
                'message': '报表生成过程中发生错误'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'], url_path='export-excel')
    def export_to_excel(self, request, pk=None):
        """
        导出报表为Excel文件
        """
        try:
            report = self.get_object()
            
            # 调用服务导出Excel
            filepath, filename = StatisticsService.export_report_to_excel(report.id)
            
            # 读取文件内容并返回
            with open(filepath, 'rb') as f:
                content = f.read()
            
            response = HttpResponse(content, content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            
            return response
            
        except StatisticsServiceException as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"导出Excel失败: {str(e)}")
            return Response({
                'status': 'error',
                'message': '导出文件过程中发生错误'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'], url_path='preview-data')
    def preview_data(self, request, pk=None):
        """
        预览报表数据
        """
        try:
            report = self.get_object()
            
            if not report.is_completed:
                return Response({
                    'status': 'pending',
                    'message': '报表正在生成中，请稍后再试'
                }, status=status.HTTP_202_ACCEPTED)
            
            return Response({
                'status': 'success',
                'data': report.data_json
            })
            
        except Exception as e:
            logger.error(f"预览报表数据失败: {str(e)}")
            return Response({
                'status': 'error',
                'message': '预览数据过程中发生错误'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DashboardViewSet(viewsets.ViewSet):
    """
    仪表盘视图集
    """
    permission_classes = [permissions.IsAuthenticated]
    
    @action(detail=False, methods=['post'], url_path='get-dashboard-data')
    def get_dashboard_data(self, request):
        """
        获取仪表盘数据
        """
        try:
            # 验证请求数据
            serializer = DashboardDataSerializer(data=request.data)
            if not serializer.is_valid():
                return Response({
                    'status': 'error',
                    'message': '请求参数无效',
                    'errors': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # 获取参数
            data = serializer.validated_data
            time_range = data.get('time_range', 'today')
            start_date = data.get('start_date')
            end_date = data.get('end_date')
            
            # 生成仪表盘数据
            dashboard_data = StatisticsService.generate_dashboard_data(
                time_range, start_date, end_date
            )
            
            return Response({
                'status': 'success',
                'data': dashboard_data
            })
            
        except StatisticsServiceException as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"获取仪表盘数据失败: {str(e)}")
            return Response({
                'status': 'error',
                'message': '获取数据过程中发生错误'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'], url_path='get-overview')
    def get_overview(self, request):
        """
        获取概览数据（默认今天）
        """
        try:
            # 获取今天的时间范围
            now = timezone.now()
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end_date = now.replace(hour=23, minute=59, second=59, microsecond=999999)
            
            # 获取概览数据
            overview_data = StatisticsService.get_overview_statistics(
                start_date, end_date
            )
            
            return Response({
                'status': 'success',
                'data': overview_data,
                'date': now.strftime('%Y-%m-%d')
            })
            
        except Exception as e:
            logger.error(f"获取概览数据失败: {str(e)}")
            return Response({
                'status': 'error',
                'message': '获取概览数据失败'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'], url_path='get-trend-data')
    def get_trend_data(self, request):
        """
        获取趋势数据
        """
        try:
            # 验证请求数据
            serializer = DashboardDataSerializer(data=request.data)
            if not serializer.is_valid():
                return Response({
                    'status': 'error',
                    'message': '请求参数无效',
                    'errors': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # 获取参数
            data = serializer.validated_data
            time_range = data.get('time_range', 'today')
            start_date = data.get('start_date')
            end_date = data.get('end_date')
            time_unit = data.get('time_unit', 'daily')
            
            # 获取时间范围
            start_date_obj, end_date_obj = StatisticsService.get_date_range(
                time_range, start_date, end_date
            )
            
            # 获取趋势数据
            trend_data = StatisticsService.get_trend_statistics(
                start_date_obj, end_date_obj, time_unit
            )
            
            return Response({
                'status': 'success',
                'data': trend_data
            })
            
        except StatisticsServiceException as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"获取趋势数据失败: {str(e)}")
            return Response({
                'status': 'error',
                'message': '获取趋势数据失败'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'], url_path='get-department-ranking')
    def get_department_ranking(self, request):
        """
        获取科室排行数据
        """
        try:
            # 验证请求数据
            serializer = DashboardDataSerializer(data=request.data)
            if not serializer.is_valid():
                return Response({
                    'status': 'error',
                    'message': '请求参数无效',
                    'errors': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # 获取参数
            data = serializer.validated_data
            time_range = data.get('time_range', 'today')
            start_date = data.get('start_date')
            end_date = data.get('end_date')
            limit = data.get('limit', 10)
            
            # 获取时间范围
            start_date_obj, end_date_obj = StatisticsService.get_date_range(
                time_range, start_date, end_date
            )
            
            # 获取科室排行
            ranking_data = StatisticsService.get_department_ranking(
                start_date_obj, end_date_obj, limit
            )
            
            return Response({
                'status': 'success',
                'data': ranking_data
            })
            
        except StatisticsServiceException as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"获取科室排行失败: {str(e)}")
            return Response({
                'status': 'error',
                'message': '获取科室排行失败'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DataAnalysisViewSet(viewsets.ViewSet):
    """
    数据分析视图集
    """
    permission_classes = [permissions.IsAuthenticated]
    
    @action(detail=False, methods=['post'], url_path='get-reason-distribution')
    def get_reason_distribution(self, request):
        """
        获取超时原因分布
        """
        try:
            # 验证请求数据
            serializer = DashboardDataSerializer(data=request.data)
            if not serializer.is_valid():
                return Response({
                    'status': 'error',
                    'message': '请求参数无效',
                    'errors': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # 获取参数
            data = serializer.validated_data
            time_range = data.get('time_range', 'today')
            start_date = data.get('start_date')
            end_date = data.get('end_date')
            
            # 获取时间范围
            start_date_obj, end_date_obj = StatisticsService.get_date_range(
                time_range, start_date, end_date
            )
            
            # 获取原因分布
            distribution_data = StatisticsService.get_reason_distribution(
                start_date_obj, end_date_obj
            )
            
            return Response({
                'status': 'success',
                'data': distribution_data
            })
            
        except StatisticsServiceException as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"获取超时原因分布失败: {str(e)}")
            return Response({
                'status': 'error',
                'message': '获取超时原因分布失败'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'], url_path='get-test-item-statistics')
    def get_test_item_statistics(self, request):
        """
        获取检验项目统计
        """
        try:
            # 验证请求数据
            serializer = DashboardDataSerializer(data=request.data)
            if not serializer.is_valid():
                return Response({
                    'status': 'error',
                    'message': '请求参数无效',
                    'errors': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # 获取参数
            data = serializer.validated_data
            time_range = data.get('time_range', 'today')
            start_date = data.get('start_date')
            end_date = data.get('end_date')
            limit = data.get('limit', 10)
            
            # 获取时间范围
            start_date_obj, end_date_obj = StatisticsService.get_date_range(
                time_range, start_date, end_date
            )
            
            # 获取检验项目统计
            test_item_data = StatisticsService.get_test_item_statistics(
                start_date_obj, end_date_obj, limit
            )
            
            return Response({
                'status': 'success',
                'data': test_item_data
            })
            
        except StatisticsServiceException as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"获取检验项目统计失败: {str(e)}")
            return Response({
                'status': 'error',
                'message': '获取检验项目统计失败'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'], url_path='get-department-statistics')
    def get_department_statistics(self, request):
        """
        获取科室统计详情
        """
        try:
            # 验证请求数据
            serializer = DashboardDataSerializer(data=request.data)
            if not serializer.is_valid():
                return Response({
                    'status': 'error',
                    'message': '请求参数无效',
                    'errors': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # 获取参数
            data = serializer.validated_data
            time_range = data.get('time_range', 'today')
            start_date = data.get('start_date')
            end_date = data.get('end_date')
            
            # 获取时间范围
            start_date_obj, end_date_obj = StatisticsService.get_date_range(
                time_range, start_date, end_date
            )
            
            # 获取科室统计
            department_data = StatisticsService.get_department_statistics(
                start_date_obj, end_date_obj
            )
            
            return Response({
                'status': 'success',
                'data': department_data
            })
            
        except StatisticsServiceException as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"获取科室统计失败: {str(e)}")
            return Response({
                'status': 'error',
                'message': '获取科室统计失败'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'], url_path='export-data')
    def export_data(self, request):
        """
        导出分析数据
        """
        try:
            # 验证请求数据
            serializer = ExportRequestSerializer(data=request.data)
            if not serializer.is_valid():
                return Response({
                    'status': 'error',
                    'message': '请求参数无效',
                    'errors': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # 获取参数
            data = serializer.validated_data
            export_type = data.get('export_type')
            data_type = data.get('data_type')
            time_range = data.get('time_range', 'today')
            start_date = data.get('start_date')
            end_date = data.get('end_date')
            
            # 获取时间范围
            start_date_obj, end_date_obj = StatisticsService.get_date_range(
                time_range, start_date, end_date
            )
            
            # 根据数据类型获取数据
            export_data = {}
            if data_type == 'overview':
                export_data = StatisticsService.get_overview_statistics(
                    start_date_obj, end_date_obj
                )
            elif data_type == 'department':
                export_data = {
                    'department_statistics': StatisticsService.get_department_statistics(
                        start_date_obj, end_date_obj
                    )
                }
            elif data_type == 'test_item':
                export_data = {
                    'test_item_statistics': StatisticsService.get_test_item_statistics(
                        start_date_obj, end_date_obj, limit=1000
                    )
                }
            elif data_type == 'reason':
                export_data = {
                    'reason_distribution': StatisticsService.get_reason_distribution(
                        start_date_obj, end_date_obj
                    )
                }
            elif data_type == 'trend':
                export_data = {
                    'time_trends': StatisticsService.get_trend_statistics(
                        start_date_obj, end_date_obj, time_unit='daily'
                    )
                }
            
            # 根据导出类型返回不同格式
            if export_type == 'json':
                # 返回JSON数据
                response = JsonResponse({
                    'status': 'success',
                    'data': export_data,
                    'export_time': timezone.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'time_range': {
                        'start_date': start_date_obj.strftime('%Y-%m-%d'),
                        'end_date': end_date_obj.strftime('%Y-%m-%d')
                    }
                }, safe=False)
                
                filename = f"export_{data_type}_{timezone.now().strftime('%Y%m%d_%H%M%S')}.json"
                response['Content-Disposition'] = f'attachment; filename="{filename}"'
                return response
                
            elif export_type == 'csv':
                # 导出CSV文件
                import csv
                from io import StringIO
                
                output = StringIO()
                
                # 简单示例，根据不同数据类型生成CSV
                if data_type == 'department' and 'department_statistics' in export_data:
                    fieldnames = ['department_name', 'total_samples', 'timeout_samples', 
                                'timeout_rate', 'completion_rate', 'avg_processing_time', 
                                'performance_score']
                    writer = csv.DictWriter(output, fieldnames=fieldnames)
                    writer.writeheader()
                    
                    for dept in export_data['department_statistics']:
                        writer.writerow({
                            'department_name': dept['department_name'],
                            'total_samples': dept['total_samples'],
                            'timeout_samples': dept['timeout_samples'],
                            'timeout_rate': dept['timeout_rate'],
                            'completion_rate': dept['completion_rate'],
                            'avg_processing_time': dept['avg_processing_time'],
                            'performance_score': dept['performance_score']
                        })
                
                # 返回CSV文件
                response = HttpResponse(output.getvalue(), content_type='text/csv')
                filename = f"export_{data_type}_{timezone.now().strftime('%Y%m%d_%H%M%S')}.csv"
                response['Content-Disposition'] = f'attachment; filename="{filename}"'
                return response
                
            else:
                return Response({
                    'status': 'error',
                    'message': '不支持的导出格式'
                }, status=status.HTTP_400_BAD_REQUEST)
            
        except ImportError as e:
            logger.error(f"导出数据失败(缺少依赖): {str(e)}")
            return Response({
                'status': 'error',
                'message': '导出功能所需的依赖库未安装'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except StatisticsServiceException as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"导出数据失败: {str(e)}")
            return Response({
                'status': 'error',
                'message': '导出数据过程中发生错误'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# 导出视图集供URL配置使用
__all__ = [
    'StatisticsDimensionViewSet',
    'TimeRangeViewSet', 
    'ChartTypeViewSet',
    'StatisticalReportViewSet',
    'DashboardViewSet',
    'DataAnalysisViewSet'
]
