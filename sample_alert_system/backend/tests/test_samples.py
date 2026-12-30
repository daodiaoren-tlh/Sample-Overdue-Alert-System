"""
标本管理模块单元测试

测试标本模型、序列化器和API视图
"""
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from apps.samples.models import Sample, SampleStatusHistory, TestItem
from apps.accounts.models import User
from tests.test_utils import TestUtils, BaseAPITestCase
from datetime import datetime, timedelta
import json


class SampleModelTest(TestCase):
    """标本模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        self.sample_data = TestUtils.generate_test_sample_data()
        self.sample = Sample.objects.create(**self.sample_data)
    
    def test_sample_creation(self):
        """测试标本创建"""
        self.assertEqual(self.sample.sample_id, self.sample_data['sample_id'])
        self.assertEqual(self.sample.patient_name, self.sample_data['patient_name'])
        self.assertEqual(self.sample.status, 'pending')
    
    def test_sample_status_change(self):
        """测试标本状态变更"""
        # 记录原始状态
        original_status = self.sample.status
        
        # 更改状态
        self.sample.status = 'processing'
        self.sample.save()
        
        # 验证状态已更改
        self.assertEqual(self.sample.status, 'processing')
        
        # 验证创建了状态历史记录
        history = SampleStatusHistory.objects.filter(sample=self.sample).first()
        self.assertIsNotNone(history)
        self.assertEqual(history.old_status, original_status)
        self.assertEqual(history.new_status, 'processing')
    
    def test_sample_str_representation(self):
        """测试标本字符串表示"""
        expected_str = f"{self.sample.sample_id} - {self.sample.patient_name}"
        self.assertEqual(str(self.sample), expected_str)
    
    def test_is_overdue_property(self):
        """测试标本是否超时属性"""
        # 设置已超时的标本
        overdue_sample = Sample.objects.create(
            **TestUtils.generate_test_sample_data(
                expected_processing_time=(datetime.now() - timedelta(hours=2)).isoformat()
            )
        )
        self.assertTrue(overdue_sample.is_overdue)
        
        # 设置未超时的标本
        not_overdue_sample = Sample.objects.create(
            **TestUtils.generate_test_sample_data(
                expected_processing_time=(datetime.now() + timedelta(hours=2)).isoformat()
            )
        )
        self.assertFalse(not_overdue_sample.is_overdue)


class SampleAPITestCase(BaseAPITestCase):
    """标本API测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        self.sample_list_url = reverse('sample-list')
        self.sample_detail_url = lambda pk: reverse('sample-detail', kwargs={'pk': pk})
        self.sample_batch_upload_url = reverse('sample-batch-upload')
        self.sample_import_export_url = reverse('sample-import-export')
        
        # 创建一些测试标本
        self.samples = [
            Sample.objects.create(**TestUtils.generate_test_sample_data(sample_id=f'TEST-{i}'))
            for i in range(1, 4)
        ]
    
    def test_unauthenticated_access(self):
        """测试未认证用户访问标本API"""
        # 尝试获取标本列表
        response = self.anonymous_client.get(self.sample_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
        # 尝试创建标本
        response = self.anonymous_client.post(self.sample_list_url, {})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_authenticated_access(self):
        """测试认证用户访问标本API"""
        # 获取标本列表
        response = self.normal_client.get(self.sample_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIn('results', data)
        
        # 获取单个标本
        sample_id = self.samples[0].id
        response = self.normal_client.get(self.sample_detail_url(sample_id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['id'], sample_id)
    
    def test_admin_only_access(self):
        """测试管理员特殊权限"""
        # 普通用户尝试删除标本（应该不允许）
        sample_id = self.samples[0].id
        response = self.normal_client.delete(self.sample_detail_url(sample_id))
        self.assertTrue(response.status_code in [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND])
        
        # 管理员尝试删除标本
        response = self.admin_client.delete(self.sample_detail_url(sample_id))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        
        # 验证标本已删除
        response = self.admin_client.get(self.sample_detail_url(sample_id))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
    
    def test_sample_creation(self):
        """测试创建标本"""
        new_sample_data = TestUtils.generate_test_sample_data(sample_id='NEW-TEST')
        
        # 移除模型不接受的字段
        if 'test_items' in new_sample_data:
            del new_sample_data['test_items']
        
        response = self.admin_client.post(self.sample_list_url, new_sample_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # 验证创建成功
        data = response.json()
        self.assertEqual(data['sample_id'], 'NEW-TEST')
        
        # 验证数据库中存在
        sample_exists = Sample.objects.filter(sample_id='NEW-TEST').exists()
        self.assertTrue(sample_exists)
    
    def test_sample_update(self):
        """测试更新标本"""
        sample = self.samples[0]
        update_data = {
            'status': 'completed',
            'notes': '测试更新'
        }
        
        response = self.admin_client.patch(self.sample_detail_url(sample.id), update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证更新成功
        sample.refresh_from_db()
        self.assertEqual(sample.status, 'completed')
        self.assertEqual(sample.notes, '测试更新')
    
    def test_sample_filtering(self):
        """测试标本过滤功能"""
        # 创建特定状态的标本
        pending_sample = Sample.objects.create(**TestUtils.generate_test_sample_data(status='pending'))
        processing_sample = Sample.objects.create(**TestUtils.generate_test_sample_data(status='processing'))
        
        # 按状态过滤
        response = self.normal_client.get(f"{self.sample_list_url}?status=pending")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # 检查过滤结果中只包含pending状态的标本
        statuses = [item['status'] for item in data['results']]
        self.assertTrue(all(status == 'pending' for status in statuses))
        
        # 按患者姓名搜索
        response = self.normal_client.get(f"{self.sample_list_url}?search={pending_sample.patient_name}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # 检查搜索结果包含指定患者
        patient_names = [item['patient_name'] for item in data['results']]
        self.assertIn(pending_sample.patient_name, patient_names)
    
    def test_sample_pagination(self):
        """测试标本分页功能"""
        # 创建足够多的标本以触发分页
        for i in range(10):
            Sample.objects.create(**TestUtils.generate_test_sample_data(sample_id=f'PAGE-TEST-{i}'))
        
        # 获取第一页
        response = self.normal_client.get(f"{self.sample_list_url}?page=1&page_size=5")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # 验证分页信息
        self.assertEqual(len(data['results']), 5)
        self.assertIn('next', data)
        self.assertIn('previous', data)
        self.assertIn('count', data)
        
        # 获取下一页
        if data['next']:
            response = self.normal_client.get(data['next'])
            self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_sample_batch_upload(self):
        """测试标本批量上传"""
        batch_data = [
            TestUtils.generate_test_sample_data(sample_id=f'BATCH-{i}')
            for i in range(5)
        ]
        
        # 移除模型不接受的字段
        for item in batch_data:
            if 'test_items' in item:
                del item['test_items']
        
        response = self.admin_client.post(self.sample_batch_upload_url, 
                                         {'samples': batch_data}, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # 验证批量上传结果
        self.assertIn('success_count', data)
        self.assertIn('failed_count', data)
        self.assertEqual(data['success_count'], 5)
        self.assertEqual(data['failed_count'], 0)
    
    def test_invalid_sample_data(self):
        """测试无效标本数据"""
        # 缺少必填字段
        invalid_data = {}
        response = self.admin_client.post(self.sample_list_url, invalid_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        # 无效的状态值
        invalid_status_data = TestUtils.generate_test_sample_data(status='invalid_status')
        if 'test_items' in invalid_status_data:
            del invalid_status_data['test_items']
        
        response = self.admin_client.post(self.sample_list_url, invalid_status_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
    
    def test_sample_status_history(self):
        """测试标本状态历史记录"""
        sample = self.samples[0]
        
        # 修改标本状态多次
        status_changes = ['processing', 'completed', 'reviewed']
        for new_status in status_changes:
            sample.status = new_status
            sample.save()
        
        # 获取状态历史
        history_url = reverse('sample-status-history', kwargs={'pk': sample.id})
        response = self.normal_client.get(history_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证历史记录
        history_data = response.json()
        self.assertEqual(len(history_data), len(status_changes))
        
        # 检查状态变更顺序
        for i, record in enumerate(history_data):
            self.assertEqual(record['new_status'], status_changes[i])
            if i > 0:
                self.assertEqual(record['old_status'], status_changes[i-1])
    
    def test_sample_statistics(self):
        """测试标本统计功能"""
        # 创建不同状态的标本
        for status in ['pending', 'processing', 'completed', 'abnormal', 'rejected']:
            Sample.objects.create(**TestUtils.generate_test_sample_data(status=status))
        
        # 获取统计数据
        stats_url = reverse('sample-statistics')
        response = self.normal_client.get(stats_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证统计结果
        stats_data = response.json()
        self.assertIn('total_count', stats_data)
        self.assertIn('status_distribution', stats_data)
        
        # 检查各状态计数
        for status in ['pending', 'processing', 'completed', 'abnormal', 'rejected']:
            self.assertIn(status, stats_data['status_distribution'])


class TestItemModelTest(TestCase):
    """检验项目模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        self.test_item = TestItem.objects.create(
            code='TEST001',
            name='血常规',
            category='常规检验',
            reference_range='正常参考值范围',
            unit='个/μL',
            is_active=True
        )
    
    def test_test_item_creation(self):
        """测试检验项目创建"""
        self.assertEqual(self.test_item.code, 'TEST001')
        self.assertEqual(self.test_item.name, '血常规')
        self.assertEqual(self.test_item.is_active, True)
    
    def test_test_item_str_representation(self):
        """测试检验项目字符串表示"""
        expected_str = 'TEST001 - 血常规'
        self.assertEqual(str(self.test_item), expected_str)


class TestItemAPITestCase(BaseAPITestCase):
    """检验项目API测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        self.test_item_list_url = reverse('test-item-list')
        self.test_item_detail_url = lambda pk: reverse('test-item-detail', kwargs={'pk': pk})
        
        # 创建测试检验项目
        self.test_items = [
            TestItem.objects.create(
                code=f'TEST{i:03d}',
                name=f'检验项目{i}',
                category='常规检验',
                is_active=True
            )
            for i in range(1, 4)
        ]
    
    def test_unauthenticated_access(self):
        """测试未认证用户访问"""
        response = self.anonymous_client.get(self.test_item_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_authenticated_access(self):
        """测试认证用户访问"""
        response = self.normal_client.get(self.test_item_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 获取单个检验项目
        test_item_id = self.test_items[0].id
        response = self.normal_client.get(self.test_item_detail_url(test_item_id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_admin_only_creation(self):
        """测试只有管理员可以创建检验项目"""
        new_test_item = {
            'code': 'NEW001',
            'name': '新检验项目',
            'category': '生化检验',
            'is_active': True
        }
        
        # 普通用户尝试创建
        response = self.normal_client.post(self.test_item_list_url, new_test_item, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # 管理员尝试创建
        response = self.admin_client.post(self.test_item_list_url, new_test_item, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
    
    def test_test_item_filtering(self):
        """测试检验项目过滤"""
        # 创建特定类别的检验项目
        special_item = TestItem.objects.create(
            code='SPECIAL001',
            name='特殊检验',
            category='特殊检验',
            is_active=True
        )
        
        # 按类别过滤
        response = self.normal_client.get(f"{self.test_item_list_url}?category=特殊检验")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.json()
        categories = [item['category'] for item in data['results']]
        self.assertTrue(all(cat == '特殊检验' for cat in categories))
        
        # 按名称搜索
        response = self.normal_client.get(f"{self.test_item_list_url}?search=特殊检验")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.json()
        names = [item['name'] for item in data['results']]
        self.assertIn('特殊检验', names)
