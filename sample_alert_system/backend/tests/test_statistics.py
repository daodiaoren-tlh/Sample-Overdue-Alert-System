"""
统计分析模块单元测试

测试统计服务、视图和API功能
"""
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from apps.statistics.models import StatisticalReport, StatisticsDimension, TimeRange
from apps.statistics.services import StatisticsService, StatisticsServiceException
from apps.samples.models import Sample
from apps.alerts.models import Alert
from tests.test_utils import TestUtils, BaseAPITestCase
from datetime import datetime, timedelta
import json
import pandas as pd
from io import BytesIO


class StatisticsServiceTest(TestCase):
    """统计服务测试"""
    
    def setUp(self):
        """设置测试数据"""
        self.statistics_service = StatisticsService()
        
        # 创建测试标本数据
        self.create_test_samples()
        self.create_test_alerts()
    
    def create_test_samples(self):
        """创建测试标本"""
        # 创建今日标本
        self.today_samples = []
        for i in range(10):
            sample = Sample.objects.create(
                **TestUtils.generate_test_sample_data(
                    sample_id=f'TODAY-{i}',
                    status=('pending' if i % 3 == 0 else 'processing' if i % 3 == 1 else 'completed'),
                    collection_datetime=(datetime.now() - timedelta(hours=i)).isoformat(),
                    expected_processing_time=(datetime.now() + timedelta(hours=2-i)).isoformat(),
                    department=('内科' if i % 2 == 0 else '外科')
                )
            )
            self.today_samples.append(sample)
        
        # 创建昨日标本
        self.yesterday_samples = []
        for i in range(5):
            sample = Sample.objects.create(
                **TestUtils.generate_test_sample_data(
                    sample_id=f'YESTERDAY-{i}',
                    status='completed',
                    collection_datetime=(datetime.now() - timedelta(days=1, hours=i)).isoformat(),
                    expected_processing_time=(datetime.now() - timedelta(days=1, hours=1-i)).isoformat()
                )
            )
            self.yesterday_samples.append(sample)
    
    def create_test_alerts(self):
        """创建测试预警"""
        # 为部分标本创建预警
        for i, sample in enumerate(self.today_samples[:5]):
            Alert.objects.create(
                sample=sample,
                alert_type=('overtime' if i % 2 == 0 else 'pending'),
                alert_level=('high' if i < 2 else 'medium' if i < 4 else 'low'),
                message=f'测试预警{i}',
                status=('active' if i % 3 == 0 else 'acknowledged' if i % 3 == 1 else 'resolved')
            )
    
    def test_get_time_range_days(self):
        """测试获取时间范围天数"""
        # 测试今日
        start_date, end_date = self.statistics_service.get_time_range_days('today')
        self.assertEqual((end_date - start_date).days, 0)
        
        # 测试昨日
        start_date, end_date = self.statistics_service.get_time_range_days('yesterday')
        self.assertEqual((end_date - start_date).days, 0)
        
        # 测试近7天
        start_date, end_date = self.statistics_service.get_time_range_days('7days')
        self.assertEqual((end_date - start_date).days, 6)  # 包含今天共7天
        
        # 测试近30天
        start_date, end_date = self.statistics_service.get_time_range_days('30days')
        self.assertEqual((end_date - start_date).days, 29)  # 包含今天共30天
        
        # 测试无效的时间范围
        with self.assertRaises(StatisticsServiceException):
            self.statistics_service.get_time_range_days('invalid_range')
    
    def test_generate_dashboard_data(self):
        """测试生成仪表盘数据"""
        # 生成今日仪表盘数据
        dashboard_data = self.statistics_service.generate_dashboard_data('today')
        
        # 验证数据结构
        self.assertIn('total_samples', dashboard_data)
        self.assertIn('pending_samples', dashboard_data)
        self.assertIn('overdue_samples', dashboard_data)
        self.assertIn('total_alerts', dashboard_data)
        self.assertIn('active_alerts', dashboard_data)
        self.assertIn('hourly_trend', dashboard_data)
        self.assertIn('department_distribution', dashboard_data)
        self.assertIn('alert_type_distribution', dashboard_data)
        
        # 验证数据准确性
        self.assertEqual(dashboard_data['total_samples'], len(self.today_samples))
        pending_count = sum(1 for s in self.today_samples if s.status == 'pending')
        self.assertEqual(dashboard_data['pending_samples'], pending_count)
    
    def test_get_overview_statistics(self):
        """测试获取概览统计"""
        # 获取今日概览统计
        overview_data = self.statistics_service.get_overview_statistics('today')
        
        # 验证数据结构
        self.assertIn('total_samples', overview_data)
        self.assertIn('processed_samples', overview_data)
        self.assertIn('pending_samples', overview_data)
        self.assertIn('overdue_samples', overview_data)
        self.assertIn('alert_rate', overview_data)
        self.assertIn('avg_processing_time', overview_data)
    
    def test_get_trend_statistics(self):
        """测试获取趋势统计"""
        # 获取近7天趋势统计
        trend_data = self.statistics_service.get_trend_statistics('7days')
        
        # 验证数据结构
        self.assertIn('date_list', trend_data)
        self.assertIn('sample_counts', trend_data)
        self.assertIn('alert_counts', trend_data)
        self.assertIn('overdue_rates', trend_data)
        
        # 验证数据长度一致
        self.assertEqual(len(trend_data['date_list']), len(trend_data['sample_counts']))
        self.assertEqual(len(trend_data['date_list']), len(trend_data['alert_counts']))
        self.assertEqual(len(trend_data['date_list']), len(trend_data['overdue_rates']))
    
    def test_get_department_ranking(self):
        """测试获取科室排行"""
        # 获取科室排行数据
        ranking_data = self.statistics_service.get_department_ranking('today')
        
        # 验证数据结构
        self.assertIsInstance(ranking_data, list)
        if ranking_data:
            self.assertIn('department', ranking_data[0])
            self.assertIn('sample_count', ranking_data[0])
            self.assertIn('alert_count', ranking_data[0])
            self.assertIn('overdue_rate', ranking_data[0])
    
    def test_get_overtime_reason_distribution(self):
        """测试获取超时原因分布"""
        # 获取超时原因分布
        reason_data = self.statistics_service.get_overtime_reason_distribution('today')
        
        # 验证数据结构
        self.assertIn('labels', reason_data)
        self.assertIn('values', reason_data)
        
        # 验证数据长度一致
        self.assertEqual(len(reason_data['labels']), len(reason_data['values']))
    
    def test_get_test_item_statistics(self):
        """测试获取检验项目统计"""
        # 获取检验项目统计
        item_data = self.statistics_service.get_test_item_statistics('today')
        
        # 验证数据结构
        self.assertIsInstance(item_data, list)
    
    def test_generate_statistical_report(self):
        """测试生成统计报表"""
        # 创建报表
        report_data = self.statistics_service.generate_statistical_report('today')
        
        # 验证报表数据
        self.assertIn('title', report_data)
        self.assertIn('period', report_data)
        self.assertIn('generated_at', report_data)
        self.assertIn('summary', report_data)
        self.assertIn('details', report_data)
    
    def test_export_to_excel(self):
        """测试导出Excel功能"""
        # 准备报表数据
        report_data = self.statistics_service.generate_statistical_report('today')
        
        # 导出Excel
        excel_data = self.statistics_service.export_to_excel(report_data)
        
        # 验证导出结果
        self.assertIsNotNone(excel_data)
        self.assertIsInstance(excel_data, bytes)
        
        # 尝试读取Excel内容
        try:
            df = pd.read_excel(BytesIO(excel_data))
            self.assertFalse(df.empty)
        except Exception as e:
            self.fail(f"Excel导出失败: {str(e)}")
    
    def test_update_daily_statistics(self):
        """测试更新每日统计数据"""
        # 更新每日统计
        result = self.statistics_service.update_daily_statistics()
        
        # 验证更新结果
        self.assertIn('date', result)
        self.assertIn('total_samples', result)
        self.assertIn('processed_samples', result)
        self.assertIn('alerts_created', result)


class StatisticalReportModelTest(TestCase):
    """统计报表模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        self.report = StatisticalReport.objects.create(
            title='测试报表',
            period='today',
            report_data={'summary': '测试摘要', 'details': {}},
            generated_by=None,
            status='generated',
            file_path=None
        )
    
    def test_report_creation(self):
        """测试报表创建"""
        self.assertEqual(self.report.title, '测试报表')
        self.assertEqual(self.report.period, 'today')
        self.assertEqual(self.report.status, 'generated')
        self.assertIsNotNone(self.report.created_at)
    
    def test_report_str_representation(self):
        """测试报表字符串表示"""
        expected_str = '测试报表 - today'
        self.assertEqual(str(self.report), expected_str)
    
    def test_get_report_file_url(self):
        """测试获取报表文件URL"""
        # 无文件路径
        self.assertIsNone(self.report.get_report_file_url())
        
        # 设置文件路径
        self.report.file_path = '/path/to/report.xlsx'
        self.report.save()
        self.assertIsNotNone(self.report.get_report_file_url())


class StatisticsAPITestCase(BaseAPITestCase):
    """统计API测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        
        # 统计维度URL
        self.dimension_list_url = reverse('statistics-dimension-list')
        
        # 时间范围URL
        self.time_range_list_url = reverse('time-range-list')
        
        # 统计报表URL
        self.report_list_url = reverse('statistical-report-list')
        self.report_detail_url = lambda pk: reverse('statistical-report-detail', kwargs={'pk': pk})
        self.report_generate_url = reverse('statistical-report-generate')
        self.report_export_url = lambda pk: reverse('statistical-report-export', kwargs={'pk': pk})
        
        # 仪表盘URL
        self.dashboard_data_url = reverse('dashboard-data')
        self.dashboard_overview_url = reverse('dashboard-overview')
        self.dashboard_trend_url = reverse('dashboard-trend')
        self.dashboard_department_ranking_url = reverse('dashboard-department-ranking')
        
        # 数据分析URL
        self.analysis_reason_distribution_url = reverse('analysis-reason-distribution')
        self.analysis_test_item_url = reverse('analysis-test-item')
        self.analysis_department_url = reverse('analysis-department')
        self.analysis_export_url = reverse('analysis-export')
        
        # 创建测试统计维度
        self.dimensions = [
            StatisticsDimension.objects.create(
                name=f'维度{i}',
                code=f'DIM{i}',
                description=f'测试维度{i}',
                is_active=True
            )
            for i in range(1, 4)
        ]
        
        # 创建测试时间范围
        self.time_ranges = [
            TimeRange.objects.create(
                name=name,
                code=code,
                description=f'测试时间范围{code}',
                days=days,
                is_active=True
            )
            for name, code, days in [
                ('今日', 'today', 1),
                ('昨日', 'yesterday', 1),
                ('近7天', '7days', 7),
                ('近30天', '30days', 30)
            ]
        ]
        
        # 创建测试统计报表
        self.report = StatisticalReport.objects.create(
            title='测试报表',
            period='today',
            report_data={'summary': '测试摘要', 'details': {}},
            generated_by=self.admin_user,
            status='generated'
        )
    
    def test_statistics_dimension_api(self):
        """测试统计维度API"""
        # 获取维度列表
        response = self.normal_client.get(self.dimension_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 管理员创建维度
        new_dimension = {
            'name': '新维度',
            'code': 'NEWDIM',
            'description': '新的测试维度',
            'is_active': True
        }
        response = self.admin_client.post(self.dimension_list_url, new_dimension, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
    
    def test_time_range_api(self):
        """测试时间范围API"""
        # 获取时间范围列表
        response = self.normal_client.get(self.time_range_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 管理员创建时间范围
        new_time_range = {
            'name': '近7天',
            'code': 'week',
            'description': '最近7天',
            'days': 7,
            'is_active': True
        }
        response = self.admin_client.post(self.time_range_list_url, new_time_range, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
    
    def test_statistical_report_api(self):
        """测试统计报表API"""
        # 获取报表列表
        response = self.normal_client.get(self.report_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 生成新报表
        generate_data = {
            'period': 'today',
            'title': '今日报表'
        }
        response = self.normal_client.post(self.report_generate_url, generate_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证报表生成
        data = response.json()
        self.assertIn('id', data)
        self.assertEqual(data['title'], '今日报表')
    
    def test_dashboard_api(self):
        """测试仪表盘API"""
        # 获取仪表盘数据
        response = self.normal_client.get(f"{self.dashboard_data_url}?period=today")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证数据结构
        data = response.json()
        self.assertIn('total_samples', data)
        self.assertIn('pending_samples', data)
        self.assertIn('overdue_samples', data)
        self.assertIn('total_alerts', data)
        self.assertIn('active_alerts', data)
        
        # 获取概览数据
        response = self.normal_client.get(f"{self.dashboard_overview_url}?period=today")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 获取趋势数据
        response = self.normal_client.get(f"{self.dashboard_trend_url}?period=7days")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 获取科室排行
        response = self.normal_client.get(f"{self.dashboard_department_ranking_url}?period=today")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_analysis_api(self):
        """测试数据分析API"""
        # 获取超时原因分布
        response = self.normal_client.get(f"{self.analysis_reason_distribution_url}?period=today")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证数据结构
        data = response.json()
        self.assertIn('labels', data)
        self.assertIn('values', data)
        
        # 获取检验项目统计
        response = self.normal_client.get(f"{self.analysis_test_item_url}?period=today")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 获取科室统计
        response = self.normal_client.get(f"{self.analysis_department_url}?period=today")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_export_functionality(self):
        """测试导出功能"""
        # 导出分析数据
        response = self.normal_client.get(f"{self.analysis_export_url}?period=today&format=excel")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        
        # 尝试导出报表
        response = self.normal_client.get(self.report_export_url(self.report.id))
        # 如果报表没有关联文件，可能返回404或其他状态码
        # 这里只验证请求格式正确
        self.assertTrue(response.status_code in [status.HTTP_200_OK, status.HTTP_404_NOT_FOUND])
    
    def test_invalid_period_parameter(self):
        """测试无效的时间周期参数"""
        # 无效的period参数
        response = self.normal_client.get(f"{self.dashboard_data_url}?period=invalid_period")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
    
    def test_permission_control(self):
        """测试权限控制"""
        # 普通用户尝试创建统计维度（应该被拒绝）
        new_dimension = {
            'name': '普通用户维度',
            'code': 'USERDIM',
            'description': '普通用户创建的维度',
            'is_active': True
        }
        response = self.normal_client.post(self.dimension_list_url, new_dimension, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # 普通用户可以生成报表
        generate_data = {
            'period': 'today',
            'title': '普通用户报表'
        }
        response = self.normal_client.post(self.report_generate_url, generate_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
