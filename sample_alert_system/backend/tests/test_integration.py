"""
系统集成测试

测试系统各模块之间的交互，包括标本流转、预警触发和通知发送等完整流程
"""
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from datetime import datetime, timedelta
from apps.samples.models import Sample, TestItem, SampleStatusHistory
from apps.alerts.models import Alert, AlertConfiguration, AlertLog, Notification
from apps.accounts.models import User, Role, Permission
from apps.system.models import Department, SystemConfig
from tests.test_utils import TestUtils, BaseAPITestCase
import json
import unittest.mock as mock


class SampleLifecycleIntegrationTest(BaseAPITestCase):
    """标本生命周期集成测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        
        # 创建测试项目
        self.test_item = TestItem.objects.create(
            code='TEST001',
            name='血常规',
            category='常规检验',
            standard_processing_time=30,  # 30分钟
            is_active=True
        )
        
        # 创建预警配置
        self.alert_config = AlertConfiguration.objects.create(
            test_item=self.test_item,
            warning_threshold=20,  # 20分钟预警
            critical_threshold=35,  # 35分钟严重
            is_active=True
        )
    
    @mock.patch('apps.alerts.services.AlertService.send_notification')
    @mock.patch('apps.alerts.services.AlertService.check_and_create_alerts')
    def test_sample_lifecycle_and_alert_creation(self, mock_check_alerts, mock_send_notification):
        """测试标本完整生命周期和预警创建"""
        # 创建标本
        sample_data = {
            'sample_code': 'SAMPLE001',
            'patient_name': '张三',
            'patient_id': 'PAT001',
            'collection_time': datetime.now().isoformat(),
            'test_items': [self.test_item.id],
            'department': '急诊科',
            'status': Sample.STATUS_COLLECTED
        }
        
        response = self.normal_client.post(reverse('sample-list'), sample_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        sample_id = response.json()['id']
        sample = Sample.objects.get(id=sample_id)
        
        # 验证标本创建
        self.assertEqual(sample.sample_code, 'SAMPLE001')
        self.assertEqual(sample.status, Sample.STATUS_COLLECTED)
        self.assertIn(self.test_item, sample.test_items.all())
        
        # 更新标本状态为接收
        update_data = {
            'status': Sample.STATUS_RECEIVED,
            'received_time': datetime.now().isoformat()
        }
        
        response = self.normal_client.patch(reverse('sample-detail', kwargs={'pk': sample_id}), 
                                          update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证状态更新
        sample.refresh_from_db()
        self.assertEqual(sample.status, Sample.STATUS_RECEIVED)
        self.assertIsNotNone(sample.received_time)
        
        # 更新标本状态为检验中
        update_data = {
            'status': Sample.STATUS_PROCESSING,
            'processing_time': datetime.now().isoformat()
        }
        
        response = self.normal_client.patch(reverse('sample-detail', kwargs={'pk': sample_id}), 
                                          update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证状态更新
        sample.refresh_from_db()
        self.assertEqual(sample.status, Sample.STATUS_PROCESSING)
        self.assertIsNotNone(sample.processing_time)
        
        # 更新标本状态为已完成
        update_data = {
            'status': Sample.STATUS_COMPLETED,
            'completed_time': datetime.now().isoformat(),
            'results': json.dumps({'WBC': 5.5, 'RBC': 4.8})
        }
        
        response = self.normal_client.patch(reverse('sample-detail', kwargs={'pk': sample_id}), 
                                          update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证最终状态
        sample.refresh_from_db()
        self.assertEqual(sample.status, Sample.STATUS_COMPLETED)
        self.assertIsNotNone(sample.completed_time)
        
        # 验证状态历史记录
        history = SampleStatusHistory.objects.filter(sample=sample).order_by('created_at')
        self.assertEqual(history.count(), 4)  # 收集、接收、检验中、已完成
        self.assertEqual(history[0].status, Sample.STATUS_COLLECTED)
        self.assertEqual(history[-1].status, Sample.STATUS_COMPLETED)

    @mock.patch('apps.alerts.services.AlertService.send_notification')
    @override_settings(DEBUG=True)
    def test_timeout_alert_integration(self, mock_send_notification):
        """测试超时预警集成流程"""
        # 修改系统配置，设置预警检查间隔为立即
        SystemConfig.update_config_value('alert_check_interval', '0', '预警检查间隔（秒）')
        
        # 创建即将超时的标本
        past_time = datetime.now() - timedelta(minutes=25)
        sample_data = {
            'sample_code': 'SAMPLE002',
            'patient_name': '李四',
            'patient_id': 'PAT002',
            'collection_time': past_time.isoformat(),
            'received_time': (past_time + timedelta(minutes=5)).isoformat(),
            'test_items': [self.test_item.id],
            'department': '内科',
            'status': Sample.STATUS_RECEIVED
        }
        
        response = self.normal_client.post(reverse('sample-list'), sample_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        sample_id = response.json()['id']
        
        # 手动触发预警检查（模拟定时任务）
        from apps.alerts.tasks import check_sample_timeouts
        check_sample_timeouts()
        
        # 验证预警创建
        alerts = Alert.objects.filter(sample_id=sample_id)
        self.assertGreaterEqual(alerts.count(), 1)
        
        # 验证预警日志
        alert_logs = AlertLog.objects.filter(sample_id=sample_id)
        self.assertGreaterEqual(alert_logs.count(), 1)
        
        # 验证通知发送被调用
        mock_send_notification.assert_called()

    def test_sample_with_multiple_test_items(self):
        """测试包含多个检验项目的标本处理"""
        # 创建第二个测试项目
        test_item2 = TestItem.objects.create(
            code='TEST002',
            name='生化全套',
            category='生化检验',
            standard_processing_time=60,  # 60分钟
            is_active=True
        )
        
        # 创建标本，包含两个测试项目
        sample_data = {
            'sample_code': 'SAMPLE003',
            'patient_name': '王五',
            'patient_id': 'PAT003',
            'collection_time': datetime.now().isoformat(),
            'test_items': [self.test_item.id, test_item2.id],
            'department': '儿科',
            'status': Sample.STATUS_COLLECTED
        }
        
        response = self.normal_client.post(reverse('sample-list'), sample_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        sample_id = response.json()['id']
        sample = Sample.objects.get(id=sample_id)
        
        # 验证标本包含两个测试项目
        self.assertEqual(sample.test_items.count(), 2)
        self.assertIn(self.test_item, sample.test_items.all())
        self.assertIn(test_item2, sample.test_items.all())
        
        # 验证标本的预计完成时间是基于最长的处理时间
        expected_processing_time = max(self.test_item.standard_processing_time, 
                                     test_item2.standard_processing_time)
        self.assertEqual(sample.expected_processing_time, expected_processing_time)


class AlertManagementIntegrationTest(BaseAPITestCase):
    """预警管理集成测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        
        # 创建测试项目和预警配置
        self.test_item = TestItem.objects.create(
            code='TEST003',
            name='尿常规',
            category='常规检验',
            standard_processing_time=20,  # 20分钟
            is_active=True
        )
        
        self.alert_config = AlertConfiguration.objects.create(
            test_item=self.test_item,
            warning_threshold=15,  # 15分钟预警
            critical_threshold=25,  # 25分钟严重
            is_active=True
        )
        
        # 创建超时标本
        past_time = datetime.now() - timedelta(minutes=30)
        self.sample = Sample.objects.create(
            sample_code='SAMPLE004',
            patient_name='赵六',
            patient_id='PAT004',
            collection_time=past_time.isoformat(),
            received_time=(past_time + timedelta(minutes=5)).isoformat(),
            department='外科',
            status=Sample.STATUS_RECEIVED
        )
        self.sample.test_items.add(self.test_item)
        
        # 创建预警
        self.alert = Alert.objects.create(
            sample=self.sample,
            test_item=self.test_item,
            alert_type=Alert.TYPE_TIMEOUT,
            severity=Alert.SEVERITY_CRITICAL,
            message='标本处理超时30分钟',
            status=Alert.STATUS_PENDING
        )
    
    @mock.patch('apps.alerts.services.AlertService.send_notification')
    def test_alert_confirmation_workflow(self, mock_send_notification):
        """测试预警确认工作流程"""
        # 获取预警详情
        response = self.normal_client.get(reverse('alert-detail', kwargs={'pk': self.alert.id}))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['status'], Alert.STATUS_PENDING)
        
        # 确认预警
        confirm_data = {
            'action': 'confirm',
            'note': '已确认，正在处理中'
        }
        response = self.normal_client.post(reverse('alert-action', kwargs={'pk': self.alert.id}), 
                                         confirm_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证预警状态更新
        self.alert.refresh_from_db()
        self.assertEqual(self.alert.status, Alert.STATUS_CONFIRMED)
        self.assertEqual(self.alert.confirmation_note, '已确认，正在处理中')
        self.assertIsNotNone(self.alert.confirmed_at)
        
        # 验证预警日志
        alert_log = AlertLog.objects.filter(alert=self.alert, action='confirm').first()
        self.assertIsNotNone(alert_log)
        self.assertEqual(alert_log.note, '已确认，正在处理中')
        
        # 解决预警
        resolve_data = {
            'action': 'resolve',
            'note': '标本已完成检验'
        }
        response = self.normal_client.post(reverse('alert-action', kwargs={'pk': self.alert.id}), 
                                         resolve_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证预警最终状态
        self.alert.refresh_from_db()
        self.assertEqual(self.alert.status, Alert.STATUS_RESOLVED)
        self.assertEqual(self.alert.resolution_note, '标本已完成检验')
        self.assertIsNotNone(self.alert.resolved_at)
        
        # 验证通知发送
        mock_send_notification.assert_called()

    @mock.patch('apps.alerts.services.AlertService.send_notification')
    def test_alert_notification_delivery(self, mock_send_notification):
        """测试预警通知发送"""
        # 设置用户通知首选项
        from apps.system.models import NotificationSetting
        notification_setting, _ = NotificationSetting.objects.get_or_create(user=self.normal_user)
        notification_setting.email_notification = True
        notification_setting.system_notification = True
        notification_setting.notification_channels = ['email', 'system']
        notification_setting.save()
        
        # 发送通知
        from apps.alerts.services import AlertService
        AlertService.send_notification(self.alert, self.normal_user)
        
        # 验证模拟的通知发送
        mock_send_notification.assert_called_with(self.alert, self.normal_user)
        
        # 验证通知记录
        notifications = Notification.objects.filter(user=self.normal_user, related_alert=self.alert)
        self.assertGreaterEqual(notifications.count(), 1)


class MultiDepartmentWorkflowTest(BaseAPITestCase):
    """多科室协作流程测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        
        # 创建多个科室
        self.department1 = Department.objects.create(
            code='DEP001',
            name='急诊科',
            description='急诊科室',
            is_active=True
        )
        
        self.department2 = Department.objects.create(
            code='DEP002',
            name='内科',
            description='内科科室',
            is_active=True
        )
        
        # 创建测试项目
        self.test_item = TestItem.objects.create(
            code='TEST004',
            name='血液生化',
            category='生化检验',
            standard_processing_time=45,
            is_active=True
        )
        
        # 创建跨科室用户
        self.department_user = User.objects.create_user(
            username='deptuser',
            email='dept@example.com',
            password='deptpassword',
            full_name='科室用户',
            department=self.department2.name
        )
        
        # 分配权限
        role = Role.objects.get_or_create(
            name='科室人员',
            code='DEPARTMENT_STAFF'
        )[0]
        self.department_user.roles.add(role)
    
    def test_cross_department_sample_visibility(self):
        """测试跨科室标本可见性"""
        # 创建急诊科标本
        sample_data = {
            'sample_code': 'SAMPLE005',
            'patient_name': '钱七',
            'patient_id': 'PAT005',
            'collection_time': datetime.now().isoformat(),
            'test_items': [self.test_item.id],
            'department': self.department1.name,
            'status': Sample.STATUS_COLLECTED
        }
        
        # 管理员创建标本
        response = self.admin_client.post(reverse('sample-list'), sample_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        sample_id = response.json()['id']
        
        # 登录科室用户
        from rest_framework.test import APIClient
        dept_client = APIClient()
        login_success = dept_client.login(username='deptuser', password='deptpassword')
        self.assertTrue(login_success)
        
        # 验证科室用户可以看到所有标本（基于系统设计）
        response = dept_client.get(reverse('sample-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        samples = response.json()['results']
        
        # 检查是否包含急诊科标本
        found = any(sample['id'] == sample_id for sample in samples)
        self.assertTrue(found)
        
        # 验证科室过滤功能
        response = dept_client.get(reverse('sample-list') + f'?department={self.department2.name}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        samples = response.json()['results']
        
        # 检查内科查询不包含急诊科标本
        found = any(sample['id'] == sample_id for sample in samples)
        self.assertFalse(found)

    def test_department_statistics(self):
        """测试科室统计功能"""
        # 创建多个科室的标本
        departments = [self.department1.name, self.department2.name]
        
        for i, dept in enumerate(departments):
            for j in range(3):  # 每个科室3个标本
                sample = Sample.objects.create(
                    sample_code=f'SAMPLE{i}_{j}',
                    patient_name=f'患者{i}_{j}',
                    patient_id=f'PAT{i}_{j}',
                    collection_time=(datetime.now() - timedelta(hours=j)).isoformat(),
                    department=dept,
                    status=Sample.STATUS_COMPLETED
                )
                sample.test_items.add(self.test_item)
        
        # 获取科室统计数据
        response = self.admin_client.get(reverse('statistics-department-ranking'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        statistics = response.json()
        self.assertGreaterEqual(len(statistics), 2)
        
        # 验证统计数据包含两个科室
        dept_names = [stat['department'] for stat in statistics]
        self.assertIn(self.department1.name, dept_names)
        self.assertIn(self.department2.name, dept_names)


class SystemIntegrationTest(TestCase):
    """系统级集成测试"""
    
    def test_system_health_check(self):
        """测试系统健康检查"""
        from django.test import Client
        client = Client()
        
        # 访问健康检查端点
        response = client.get(reverse('health-check'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证健康检查响应
        data = response.json()
        self.assertEqual(data['status'], 'ok')
        self.assertIn('database', data)
        self.assertIn('cache', data)
        self.assertIn('version', data)
    
    @mock.patch('apps.accounts.services.UserService.get_online_users_count')
    def test_system_status_overview(self, mock_online_count):
        """测试系统状态概览"""
        # 模拟在线用户数
        mock_online_count.return_value = 5
        
        from django.test import Client
        client = Client()
        
        # 创建测试用户并登录
        user = User.objects.create_superuser(
            username='superuser',
            email='super@example.com',
            password='superpassword'
        )
        client.login(username='superuser', password='superpassword')
        
        # 访问系统状态端点
        response = client.get(reverse('system-status'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证系统状态响应
        data = response.json()
        self.assertIn('online_users', data)
        self.assertEqual(data['online_users'], 5)
        self.assertIn('total_samples', data)
        self.assertIn('pending_alerts', data)
        self.assertIn('system_time', data)
    
    def test_api_version_compatibility(self):
        """测试API版本兼容性"""
        from django.test import Client
        client = Client()
        
        # 访问不同版本的API（假设v1存在）
        response = client.get('/api/v1/health/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)  # 假设当前版本不是v1
        
        # 访问当前版本API
        response = client.get('/api/health/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
