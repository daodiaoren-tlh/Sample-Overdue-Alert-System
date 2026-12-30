"""
测试工具类

提供测试数据生成、API调用封装和测试辅助功能
"""
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
import json
from datetime import datetime, timedelta
import random
from typing import Dict, Any, List, Optional


class TestUtils:
    """测试工具类"""
    
    @staticmethod
    def create_test_user(username: str = 'testuser', email: str = 'test@example.com', 
                        password: str = 'testpassword', is_superuser: bool = False) -> Any:
        """
        创建测试用户
        
        Args:
            username: 用户名
            email: 邮箱
            password: 密码
            is_superuser: 是否为超级用户
            
        Returns:
            用户对象
        """
        User = get_user_model()
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            is_superuser=is_superuser,
            is_staff=is_superuser
        )
        return user
    
    @staticmethod
    def get_jwt_token(user: Any) -> str:
        """
        获取JWT认证令牌
        
        Args:
            user: 用户对象
            
        Returns:
            JWT令牌字符串
        """
        refresh = RefreshToken.for_user(user)
        return str(refresh.access_token)
    
    @staticmethod
    def get_api_client(user: Optional[Any] = None) -> APIClient:
        """
        获取API测试客户端
        
        Args:
            user: 用户对象，为None时返回未认证客户端
            
        Returns:
            APIClient实例
        """
        client = APIClient()
        if user:
            token = TestUtils.get_jwt_token(user)
            client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        return client
    
    @staticmethod
    def generate_test_sample_data(sample_id: str = None, **kwargs) -> Dict[str, Any]:
        """
        生成测试标本数据
        
        Args:
            sample_id: 标本编号
            **kwargs: 其他字段覆盖
            
        Returns:
            标本数据字典
        """
        if not sample_id:
            sample_id = f'TEST-{random.randint(1000, 9999)}'
        
        data = {
            'sample_id': sample_id,
            'patient_name': f'患者{random.randint(1, 100)}',
            'patient_id': f'P{random.randint(10000, 99999)}',
            'sample_type': random.choice(['血液', '尿液', '脑脊液', '分泌物', '组织']),
            'collection_datetime': (datetime.now() - timedelta(hours=1)).isoformat(),
            'expected_processing_time': '2024-01-01T12:00:00',
            'department': random.choice(['内科', '外科', '儿科', '妇产科', '急诊科']),
            'bed_number': f'{random.randint(1, 100)}',
            'request_doctor': f'医生{random.randint(1, 50)}',
            'test_items': [random.choice(['血常规', '生化全套', '凝血功能', '尿常规'])],
            'status': 'pending',
            'priority': random.choice(['normal', 'urgent', 'critical']),
            'notes': '测试标本数据',
        }
        
        # 更新用户提供的字段
        data.update(kwargs)
        return data
    
    @staticmethod
    def generate_test_alert_data(sample_id: str, **kwargs) -> Dict[str, Any]:
        """
        生成测试预警数据
        
        Args:
            sample_id: 关联的标本ID
            **kwargs: 其他字段覆盖
            
        Returns:
            预警数据字典
        """
        data = {
            'sample': sample_id,
            'alert_type': random.choice(['overtime', 'pending', 'abnormal_result']),
            'alert_level': random.choice(['low', 'medium', 'high']),
            'trigger_time': datetime.now().isoformat(),
            'message': '测试预警消息',
            'status': 'active',
            'acknowledged_by': None,
            'acknowledged_time': None,
            'processed_by': None,
            'processed_time': None,
            'processing_note': None,
        }
        
        # 更新用户提供的字段
        data.update(kwargs)
        return data
    
    @staticmethod
    def generate_test_user_data(username: str = None, **kwargs) -> Dict[str, Any]:
        """
        生成测试用户数据
        
        Args:
            username: 用户名
            **kwargs: 其他字段覆盖
            
        Returns:
            用户数据字典
        """
        if not username:
            username = f'user{random.randint(1000, 9999)}'
        
        data = {
            'username': username,
            'email': f'{username}@example.com',
            'password': 'TestPass123',
            'confirm_password': 'TestPass123',
            'full_name': f'测试用户{username}',
            'department': random.choice(['检验科', '内科', '外科', '行政']),
            'phone_number': f'138{random.randint(10000000, 99999999)}',
            'is_active': True,
            'roles': []
        }
        
        # 更新用户提供的字段
        data.update(kwargs)
        return data
    
    @staticmethod
    def assert_response_success(response: Any, expected_status: int = 200) -> None:
        """
        断言响应成功
        
        Args:
            response: 响应对象
            expected_status: 期望的状态码
        """
        assert response.status_code == expected_status, f"Expected status {expected_status}, got {response.status_code}"
        
        # 如果响应有内容，尝试解析JSON
        if response.content:
            try:
                data = response.json()
                # 如果是列表响应，检查是否有数据
                if isinstance(data, list):
                    assert len(data) >= 0
                # 如果是字典响应，检查是否有错误
                elif isinstance(data, dict):
                    assert 'error' not in data or not data['error']
            except json.JSONDecodeError:
                pass
    
    @staticmethod
    def assert_response_error(response: Any, expected_status: int = 400) -> None:
        """
        断言响应失败
        
        Args:
            response: 响应对象
            expected_status: 期望的状态码
        """
        assert response.status_code == expected_status, f"Expected status {expected_status}, got {response.status_code}"
        
        # 如果响应有内容，尝试解析JSON检查错误信息
        if response.content:
            try:
                data = response.json()
                assert isinstance(data, dict)
                # 检查是否有错误信息或详细字段
                if expected_status == 400:
                    assert 'detail' in data or any(isinstance(v, list) for v in data.values())
            except json.JSONDecodeError:
                pass
    
    @staticmethod
    def get_pagination_data(response: Any) -> Dict[str, Any]:
        """
        获取分页数据
        
        Args:
            response: 响应对象
            
        Returns:
            分页数据字典
        """
        data = response.json()
        assert 'count' in data
        assert 'results' in data
        assert 'next' in data
        assert 'previous' in data
        return data
    
    @staticmethod
    def generate_random_string(length: int = 10) -> str:
        """
        生成随机字符串
        
        Args:
            length: 字符串长度
            
        Returns:
            随机字符串
        """
        import string
        letters = string.ascii_letters + string.digits
        return ''.join(random.choice(letters) for i in range(length))
    
    @staticmethod
    def mock_time(monkeypatch, mock_datetime: datetime) -> None:
        """
        模拟当前时间
        
        Args:
            monkeypatch: pytest monkeypatch对象
            mock_datetime: 模拟的时间
        """
        class MockDateTime:
            @classmethod
            def now(cls):
                return mock_datetime
            
            @classmethod
            def utcnow(cls):
                return mock_datetime
        
        monkeypatch.setattr('datetime.datetime', MockDateTime)
    
    @staticmethod
    def create_test_department(name: str = '测试科室', **kwargs) -> Any:
        """
        创建测试科室
        
        Args:
            name: 科室名称
            **kwargs: 其他字段覆盖
            
        Returns:
            科室对象
        """
        from apps.system.models import Department
        
        defaults = {
            'code': f'DEP{random.randint(100, 999)}',
            'name': name,
            'description': '测试科室描述',
            'contact_person': '联系人',
            'contact_phone': f'139{random.randint(10000000, 99999999)}',
            'is_active': True
        }
        
        # 更新用户提供的字段
        defaults.update(kwargs)
        
        department, _ = Department.objects.get_or_create(
            code=defaults['code'],
            defaults=defaults
        )
        return department
    
    @staticmethod
    def create_test_role(name: str = '测试角色', **kwargs) -> Any:
        """
        创建测试角色
        
        Args:
            name: 角色名称
            **kwargs: 其他字段覆盖
            
        Returns:
            角色对象
        """
        from apps.accounts.models import Role
        
        defaults = {
            'name': name,
            'code': f'ROLE{random.randint(100, 999)}',
            'description': '测试角色描述',
            'is_active': True
        }
        
        # 更新用户提供的字段
        defaults.update(kwargs)
        
        role, _ = Role.objects.get_or_create(
            code=defaults['code'],
            defaults=defaults
        )
        return role
    
    @staticmethod
    def setup_test_environment() -> Dict[str, Any]:
        """
        设置完整的测试环境
        
        Returns:
            包含测试数据的字典
        """
        # 创建测试用户
        admin_user = TestUtils.create_test_user('admin', 'admin@example.com', 'adminpassword', True)
        normal_user = TestUtils.create_test_user('normal', 'normal@example.com', 'normalpassword')
        
        # 创建测试科室
        department1 = TestUtils.create_test_department('检验科')
        department2 = TestUtils.create_test_department('内科')
        
        # 创建测试角色
        role1 = TestUtils.create_test_role('管理员')
        role2 = TestUtils.create_test_role('检验技师')
        
        # 创建测试标本
        from apps.samples.models import Sample
        sample_data = TestUtils.generate_test_sample_data()
        sample = Sample.objects.create(**sample_data)
        
        return {
            'admin_user': admin_user,
            'normal_user': normal_user,
            'departments': [department1, department2],
            'roles': [role1, role2],
            'sample': sample,
            'admin_client': TestUtils.get_api_client(admin_user),
            'normal_client': TestUtils.get_api_client(normal_user),
            'anonymous_client': TestUtils.get_api_client()
        }


class BaseAPITestCase(TestCase):
    """API测试基类"""
    
    def setUp(self):
        """设置测试环境"""
        self.test_data = TestUtils.setup_test_environment()
        self.admin_user = self.test_data['admin_user']
        self.normal_user = self.test_data['normal_user']
        self.admin_client = self.test_data['admin_client']
        self.normal_client = self.test_data['normal_client']
        self.anonymous_client = self.test_data['anonymous_client']
    
    def test_unauthenticated_access(self):
        """测试未认证访问"""
        # 子类应该实现此方法
        pass
    
    def test_authenticated_access(self):
        """测试认证后访问"""
        # 子类应该实现此方法
        pass
    
    def test_admin_only_access(self):
        """测试仅管理员访问"""
        # 子类应该实现此方法
        pass
    
    def assert_pagination(self, response):
        """断言分页响应"""
        data = TestUtils.get_pagination_data(response)
        self.assertIsInstance(data['results'], list)
        self.assertIsInstance(data['count'], int)


class MockResponse:
    """模拟HTTP响应"""
    
    def __init__(self, status_code: int, json_data: Dict = None, text: str = None, headers: Dict = None):
        self.status_code = status_code
        self._json_data = json_data
        self._text = text or ''
        self.headers = headers or {}
    
    def json(self):
        if self._json_data is None:
            raise json.JSONDecodeError("No JSON content", "", 0)
        return self._json_data
    
    @property
    def text(self):
        return self._text or (json.dumps(self._json_data) if self._json_data else '')
    
    @property
    def content(self):
        return self.text.encode('utf-8')


def mock_requests_get(monkeypatch, status_code: int = 200, json_data: Dict = None):
    """
    模拟requests.get方法
    
    Args:
        monkeypatch: pytest monkeypatch对象
        status_code: 响应状态码
        json_data: 响应JSON数据
    """
    def mock_get(*args, **kwargs):
        return MockResponse(status_code, json_data)
    
    monkeypatch.setattr('requests.get', mock_get)


def mock_requests_post(monkeypatch, status_code: int = 200, json_data: Dict = None):
    """
    模拟requests.post方法
    
    Args:
        monkeypatch: pytest monkeypatch对象
        status_code: 响应状态码
        json_data: 响应JSON数据
    """
    def mock_post(*args, **kwargs):
        return MockResponse(status_code, json_data)
    
    monkeypatch.setattr('requests.post', mock_post)
