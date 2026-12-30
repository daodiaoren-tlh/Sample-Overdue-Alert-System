"""
预警管理模块单元测试

测试预警模型、序列化器和API视图
"""
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from apps.alerts.models import Alert, AlertConfiguration, AlertLog
from apps.samples.models import Sample
from apps.accounts.models import User
from tests.test_utils import TestUtils, BaseAPITestCase
from datetime import datetime, timedelta
import json


class AlertModelTest(TestCase):
    """预警模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        # 创建测试标本
        self.sample_data = TestUtils.generate_test_sample_data()
        self.sample = Sample.objects.create(**self.sample_data)
        
        # 创建测试预警
        self.alert = Alert.objects.create(
            sample=self.sample,
            alert_type='overtime',
            alert_level='high',
            message='标本已超时',
            status='active'
        )
    
    def test_alert_creation(self):
        """测试预警创建"""
        self.assertEqual(self.alert.sample, self.sample)
        self.assertEqual(self.alert.alert_type, 'overtime')
        self.assertEqual(self.alert.alert_level, 'high')
        self.assertEqual(self.alert.status, 'active')
        self.assertIsNotNone(self.alert.trigger_time)
    
    def test_alert_processing(self):
        """测试预警处理"""
        # 创建测试用户
        user = TestUtils.create_test_user()
        
        # 处理预警
        self.alert.process_alert(
            processed_by=user,
            processing_note='已处理'
        )
        
        # 验证状态更新
        self.assertEqual(self.alert.status, 'resolved')
        self.assertEqual(self.alert.processed_by, user)
        self.assertIsNotNone(self.alert.processed_time)
        self.assertEqual(self.alert.processing_note, '已处理')
    
    def test_alert_acknowledgment(self):
        """测试预警确认"""
        # 创建测试用户
        user = TestUtils.create_test_user()
        
        # 确认预警
        self.alert.acknowledge_alert(
            acknowledged_by=user
        )
        
        # 验证状态更新
        self.assertEqual(self.alert.status, 'acknowledged')
        self.assertEqual(self.alert.acknowledged_by, user)
        self.assertIsNotNone(self.alert.acknowledged_time)
    
    def test_alert_str_representation(self):
        """测试预警字符串表示"""
        expected_str = f"{self.alert.sample.sample_id} - {self.alert.alert_type} - {self.alert.alert_level}"
        self.assertEqual(str(self.alert), expected_str)


class AlertConfigurationModelTest(TestCase):
    """预警配置模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        self.config = AlertConfiguration.objects.create(
            alert_type='overtime',
            time_threshold=30,
            alert_level='high',
            is_active=True,
            notification_channels=['email', 'system'],
            recurrence_interval=15
        )
    
    def test_configuration_creation(self):
        """测试预警配置创建"""
        self.assertEqual(self.config.alert_type, 'overtime')
        self.assertEqual(self.config.time_threshold, 30)
        self.assertEqual(self.config.alert_level, 'high')
        self.assertTrue(self.config.is_active)
        self.assertEqual(self.config.notification_channels, ['email', 'system'])
    
    def test_configuration_str_representation(self):
        """测试预警配置字符串表示"""
        expected_str = 'overtime 预警配置'
        self.assertEqual(str(self.config), expected_str)
    
    def test_get_active_configurations(self):
        """测试获取活跃配置"""
        # 创建一个非活跃配置
        inactive_config = AlertConfiguration.objects.create(
            alert_type='pending',
            time_threshold=60,
            alert_level='medium',
            is_active=False
        )
        
        # 获取所有活跃配置
        active_configs = AlertConfiguration.get_active_configurations()
        
        # 验证结果
        self.assertEqual(len(active_configs), 1)
        self.assertEqual(active_configs[0], self.config)
        self.assertNotIn(inactive_config, active_configs)


class AlertAPITestCase(BaseAPITestCase):
    """预警API测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        self.alert_list_url = reverse('alert-list')
        self.alert_detail_url = lambda pk: reverse('alert-detail', kwargs={'pk': pk})
        self.alert_acknowledge_url = lambda pk: reverse('alert-acknowledge', kwargs={'pk': pk})
        self.alert_resolve_url = lambda pk: reverse('alert-resolve', kwargs={'pk': pk})
        self.alert_statistics_url = reverse('alert-statistics')
        
        # 创建测试标本和预警
        self.sample = Sample.objects.create(**TestUtils.generate_test_sample_data())
        self.alerts = [
            Alert.objects.create(
                sample=self.sample,
                alert_type=alert_type,
                alert_level=level,
                message=f'{alert_type} 测试消息',
                status=status
            )
            for alert_type, level, status in [
                ('overtime', 'high', 'active'),
                ('pending', 'medium', 'acknowledged'),
                ('abnormal_result', 'low', 'resolved')
            ]
        ]
    
    def test_unauthenticated_access(self):
        """测试未认证用户访问预警API"""
        response = self.anonymous_client.get(self.alert_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_authenticated_access(self):
        """测试认证用户访问预警API"""
        # 获取预警列表
        response = self.normal_client.get(self.alert_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIn('results', data)
        
        # 获取单个预警
        alert_id = self.alerts[0].id
        response = self.normal_client.get(self.alert_detail_url(alert_id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['id'], alert_id)
    
    def test_alert_acknowledgment(self):
        """测试预警确认API"""
        # 获取一个活跃状态的预警
        active_alert = next(alert for alert in self.alerts if alert.status == 'active')
        
        # 发送确认请求
        response = self.normal_client.post(self.alert_acknowledge_url(active_alert.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证状态更新
        active_alert.refresh_from_db()
        self.assertEqual(active_alert.status, 'acknowledged')
        self.assertEqual(active_alert.acknowledged_by, self.normal_user)
        self.assertIsNotNone(active_alert.acknowledged_time)
    
    def test_alert_resolution(self):
        """测试预警解决API"""
        # 获取一个活跃状态的预警
        active_alert = next(alert for alert in self.alerts if alert.status == 'active')
        
        # 发送解决请求
        resolve_data = {
            'processing_note': '已处理并解决'
        }
        response = self.normal_client.post(self.alert_resolve_url(active_alert.id), resolve_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证状态更新
        active_alert.refresh_from_db()
        self.assertEqual(active_alert.status, 'resolved')
        self.assertEqual(active_alert.processed_by, self.normal_user)
        self.assertEqual(active_alert.processing_note, '已处理并解决')
        self.assertIsNotNone(active_alert.processed_time)
    
    def test_alert_filtering(self):
        """测试预警过滤功能"""
        # 按状态过滤
        response = self.normal_client.get(f"{self.alert_list_url}?status=active")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # 检查过滤结果
        statuses = [item['status'] for item in data['results']]
        self.assertTrue(all(status == 'active' for status in statuses))
        
        # 按警报级别过滤
        response = self.normal_client.get(f"{self.alert_list_url}?alert_level=high")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # 检查过滤结果
        levels = [item['alert_level'] for item in data['results']]
        self.assertTrue(all(level == 'high' for level in levels))
        
        # 按标本ID搜索
        response = self.normal_client.get(f"{self.alert_list_url}?search={self.sample.sample_id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # 检查搜索结果
        sample_ids = [item['sample'] for item in data['results']]
        self.assertTrue(all(sample_id == self.sample.id for sample_id in sample_ids))
    
    def test_alert_statistics(self):
        """测试预警统计API"""
        # 获取统计数据
        response = self.normal_client.get(self.alert_statistics_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证统计结果
        stats_data = response.json()
        self.assertIn('total_alerts', stats_data)
        self.assertIn('status_distribution', stats_data)
        self.assertIn('type_distribution', stats_data)
        self.assertIn('level_distribution', stats_data)
        
        # 检查状态分布
        for status in ['active', 'acknowledged', 'resolved']:
            self.assertIn(status, stats_data['status_distribution'])
        
        # 检查类型分布
        for alert_type in ['overtime', 'pending', 'abnormal_result']:
            self.assertIn(alert_type, stats_data['type_distribution'])
    
    def test_invalid_alert_actions(self):
        """测试无效的预警操作"""
        # 尝试确认已解决的预警
        resolved_alert = next(alert for alert in self.alerts if alert.status == 'resolved')
        response = self.normal_client.post(self.alert_acknowledge_url(resolved_alert.id))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        # 尝试解决已解决的预警
        response = self.normal_client.post(self.alert_resolve_url(resolved_alert.id), 
                                         {'processing_note': '测试'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class AlertConfigurationAPITestCase(BaseAPITestCase):
    """预警配置API测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        self.config_list_url = reverse('alert-configuration-list')
        self.config_detail_url = lambda pk: reverse('alert-configuration-detail', kwargs={'pk': pk})
        
        # 创建测试配置
        self.configs = [
            AlertConfiguration.objects.create(
                alert_type=alert_type,
                time_threshold=threshold,
                alert_level=level,
                is_active=is_active,
                notification_channels=['email', 'system']
            )
            for alert_type, threshold, level, is_active in [
                ('overtime', 30, 'high', True),
                ('pending', 60, 'medium', True),
                ('abnormal_result', 0, 'low', False)
            ]
        ]
    
    def test_unauthenticated_access(self):
        """测试未认证用户访问配置API"""
        response = self.anonymous_client.get(self.config_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_normal_user_read_only(self):
        """测试普通用户只读权限"""
        # 获取配置列表（应该允许）
        response = self.normal_client.get(self.config_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 尝试创建配置（应该拒绝）
        new_config = {
            'alert_type': 'new_type',
            'time_threshold': 45,
            'alert_level': 'medium',
            'is_active': True,
            'notification_channels': ['email']
        }
        response = self.normal_client.post(self.config_list_url, new_config, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # 尝试更新配置（应该拒绝）
        config_id = self.configs[0].id
        update_data = {'time_threshold': 40}
        response = self.normal_client.patch(self.config_detail_url(config_id), update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    
    def test_admin_full_access(self):
        """测试管理员完全访问权限"""
        # 创建新配置
        new_config = {
            'alert_type': 'new_type',
            'time_threshold': 45,
            'alert_level': 'medium',
            'is_active': True,
            'notification_channels': ['email']
        }
        response = self.admin_client.post(self.config_list_url, new_config, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # 更新配置
        config_id = self.configs[0].id
        update_data = {'time_threshold': 40}
        response = self.admin_client.patch(self.config_detail_url(config_id), update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证更新成功
        self.configs[0].refresh_from_db()
        self.assertEqual(self.configs[0].time_threshold, 40)
        
        # 删除配置
        response = self.admin_client.delete(self.config_detail_url(config_id))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        
        # 验证删除成功
        response = self.admin_client.get(self.config_detail_url(config_id))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
    
    def test_config_validation(self):
        """测试配置验证"""
        # 无效的警报类型
        invalid_config = {
            'alert_type': 'invalid_type',
            'time_threshold': 30,
            'alert_level': 'high',
            'is_active': True
        }
        response = self.admin_client.post(self.config_list_url, invalid_config, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        # 无效的警报级别
        invalid_config = {
            'alert_type': 'overtime',
            'time_threshold': 30,
            'alert_level': 'invalid_level',
            'is_active': True
        }
        response = self.admin_client.post(self.config_list_url, invalid_config, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        # 负的时间阈值
        invalid_config = {
            'alert_type': 'overtime',
            'time_threshold': -10,
            'alert_level': 'high',
            'is_active': True
        }
        response = self.admin_client.post(self.config_list_url, invalid_config, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class AlertLogModelTest(TestCase):
    """预警日志模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        # 创建测试标本和预警
        self.sample = Sample.objects.create(**TestUtils.generate_test_sample_data())
        self.alert = Alert.objects.create(
            sample=self.sample,
            alert_type='overtime',
            alert_level='high',
            message='测试预警',
            status='active'
        )
        
        # 创建测试日志
        self.log = AlertLog.objects.create(
            alert=self.alert,
            action_type='created',
            action_description='预警创建',
            performed_by=None
        )
    
    def test_log_creation(self):
        """测试日志创建"""
        self.assertEqual(self.log.alert, self.alert)
        self.assertEqual(self.log.action_type, 'created')
        self.assertEqual(self.log.action_description, '预警创建')
        self.assertIsNone(self.log.performed_by)
        self.assertIsNotNone(self.log.timestamp)
    
    def test_log_str_representation(self):
        """测试日志字符串表示"""
        expected_str = f"{self.alert.sample.sample_id} - created - {self.log.timestamp}"
        self.assertTrue(str(self.log).startswith(expected_str.split(' - ')[0]))


class AlertLogAPITestCase(BaseAPITestCase):
    """预警日志API测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        self.log_list_url = reverse('alert-log-list')
        self.log_detail_url = lambda pk: reverse('alert-log-detail', kwargs={'pk': pk})
        
        # 创建测试标本、预警和日志
        self.sample = Sample.objects.create(**TestUtils.generate_test_sample_data())
        self.alert = Alert.objects.create(
            sample=self.sample,
            alert_type='overtime',
            alert_level='high',
            message='测试预警',
            status='active'
        )
        
        self.logs = [
            AlertLog.objects.create(
                alert=self.alert,
                action_type=action_type,
                action_description=f'{action_type} action',
                performed_by=self.admin_user
            )
            for action_type in ['created', 'acknowledged', 'resolved']
        ]
    
    def test_unauthenticated_access(self):
        """测试未认证用户访问"""
        response = self.anonymous_client.get(self.log_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_normal_user_read_access(self):
        """测试普通用户只读权限"""
        # 获取日志列表
        response = self.normal_client.get(self.log_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 获取单个日志
        log_id = self.logs[0].id
        response = self.normal_client.get(self.log_detail_url(log_id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_log_filtering(self):
        """测试日志过滤"""
        # 按预警ID过滤
        response = self.normal_client.get(f"{self.log_list_url}?alert={self.alert.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # 检查过滤结果
        alert_ids = [item['alert'] for item in data['results']]
        self.assertTrue(all(alert_id == self.alert.id for alert_id in alert_ids))
        
        # 按操作类型过滤
        response = self.normal_client.get(f"{self.log_list_url}?action_type=created")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # 检查过滤结果
        action_types = [item['action_type'] for item in data['results']]
        self.assertTrue(all(action_type == 'created' for action_type in action_types))
