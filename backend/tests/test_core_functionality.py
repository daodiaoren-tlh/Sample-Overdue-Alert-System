# 标本超时未检预警软件核心功能测试
import unittest
import json
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from ..models import Sample, TestItem, AlertRule, Alert

# 获取用户模型
User = get_user_model()

class SampleAlertSystemTestCase(TestCase):
    """测试标本预警系统的核心功能"""
    
    def setUp(self):
        """设置测试环境"""
        # 创建测试客户端
        self.client = APIClient()
        
        # 创建管理员用户
        self.admin_user = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='admin123'
        )
        
        # 创建普通用户
        self.normal_user = User.objects.create_user(
            username='technician',
            email='technician@example.com',
            password='technician123'
        )
        
        # 登录管理员用户
        self.client.login(username='admin', password='admin123')
        
        # 创建测试项目
        self.test_item = TestItem.objects.create(
            name='血常规',
            code='BLOOD-001',
            default_processing_time=120,  # 默认处理时间120分钟
            active=True
        )
        
        # 创建预警规则
        self.alert_rule = AlertRule.objects.create(
            name='常规检测超时预警',
            test_item=self.test_item,
            warning_threshold=80,  # 警告阈值80%的默认处理时间
            critical_threshold=100,  # 严重阈值100%的默认处理时间
            active=True
        )
    
    def test_sample_creation(self):
        """测试标本创建功能"""
        url = reverse('sample-list')
        data = {
            'barcode': 'SAMPLE-001',
            'patient_name': '张三',
            'patient_id': 'P-10001',
            'test_item': self.test_item.id,
            'collection_time': '2023-01-15T08:30:00Z',
            'status': 'collected'
        }
        
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Sample.objects.count(), 1)
        self.assertEqual(Sample.objects.get().barcode, 'SAMPLE-001')
    
    def test_alert_rule_management(self):
        """测试预警规则管理功能"""
        # 获取所有预警规则
        url = reverse('alert-rule-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        
        # 创建新的预警规则
        new_rule_data = {
            'name': '生化检测超时预警',
            'test_item': self.test_item.id,
            'warning_threshold': 70,
            'critical_threshold': 90,
            'active': True
        }
        
        response = self.client.post(url, new_rule_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(AlertRule.objects.count(), 2)
    
    def test_alert_generation(self):
        """测试预警生成功能"""
        # 创建一个标本，设置一个会触发预警的时间
        sample = Sample.objects.create(
            barcode='SAMPLE-ALERT',
            patient_name='李四',
            patient_id='P-10002',
            test_item=self.test_item,
            collection_time='2023-01-15T08:00:00Z',
            status='received'
        )
        
        # 调用预警检查API
        url = reverse('alert-check')
        response = self.client.post(url, {'sample_id': sample.id}, format='json')
        
        # 验证是否生成了预警
        alerts = Alert.objects.filter(sample=sample)
        self.assertGreaterEqual(alerts.count(), 1)
    
    def test_user_authentication(self):
        """测试用户认证功能"""
        # 退出登录
        self.client.logout()
        
        # 尝试访问受保护的API
        url = reverse('sample-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
        # 使用普通用户登录
        self.client.login(username='technician', password='technician123')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_statistics_endpoint(self):
        """测试统计功能"""
        # 创建几个标本用于测试统计
        for i in range(5):
            Sample.objects.create(
                barcode=f'STATS-{i:03d}',
                patient_name=f'患者{i}',
                patient_id=f'P-{10000+i}',
                test_item=self.test_item,
                collection_time=f'2023-01-15T09:{i*10:02d}:00Z',
                status='collected' if i < 3 else 'processed'
            )
        
        # 访问统计API
        url = reverse('statistics-summary')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证统计数据
        data = response.json()
        self.assertEqual(data['total_samples'], 5)
        self.assertEqual(data['pending_samples'], 3)
        self.assertEqual(data['completed_samples'], 2)

class PerformanceOptimizationTestCase(TestCase):
    """性能优化相关测试"""
    
    def test_batch_sample_operations(self):
        """测试批量标本操作性能"""
        # 登录管理员用户
        admin_user = User.objects.create_superuser(
            username='admin_perf',
            email='admin_perf@example.com',
            password='admin123'
        )
        self.client = APIClient()
        self.client.login(username='admin_perf', password='admin123')
        
        # 创建测试项目
        test_item = TestItem.objects.create(
            name='性能测试项目',
            code='PERF-001',
            default_processing_time=60,
            active=True
        )
        
        # 准备批量创建数据
        batch_data = []
        for i in range(50):
            batch_data.append({
                'barcode': f'BATCH-{i:03d}',
                'patient_name': f'批量患者{i}',
                'patient_id': f'BP-{10000+i}',
                'test_item': test_item.id,
                'collection_time': f'2023-01-15T10:{i%60:02d}:00Z',
                'status': 'collected'
            })
        
        # 测试批量创建
        url = reverse('sample-batch-create')
        response = self.client.post(url, {'samples': batch_data}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Sample.objects.count(), 50)

if __name__ == '__main__':
    unittest.main()