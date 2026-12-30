"""
系统设置和用户账户模块单元测试

测试用户模型、角色权限和系统配置功能
"""
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from apps.accounts.models import User, Role, Permission
from apps.system.models import Department, SystemConfig, NotificationSetting
from tests.test_utils import TestUtils, BaseAPITestCase
import json


class UserModelTest(TestCase):
    """用户模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        self.user_data = TestUtils.generate_test_user_data()
        self.user = User.objects.create_user(
            username=self.user_data['username'],
            email=self.user_data['email'],
            password=self.user_data['password'],
            full_name=self.user_data['full_name'],
            department=self.user_data['department'],
            phone_number=self.user_data['phone_number']
        )
    
    def test_user_creation(self):
        """测试用户创建"""
        self.assertEqual(self.user.username, self.user_data['username'])
        self.assertEqual(self.user.email, self.user_data['email'])
        self.assertEqual(self.user.full_name, self.user_data['full_name'])
        self.assertEqual(self.user.department, self.user_data['department'])
        self.assertEqual(self.user.phone_number, self.user_data['phone_number'])
        self.assertTrue(self.user.is_active)
        self.assertFalse(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)
    
    def test_user_password_validation(self):
        """测试用户密码验证"""
        self.assertTrue(self.user.check_password(self.user_data['password']))
        self.assertFalse(self.user.check_password('wrongpassword'))
    
    def test_user_str_representation(self):
        """测试用户字符串表示"""
        expected_str = f"{self.user.username} - {self.user.full_name}"
        self.assertEqual(str(self.user), expected_str)
    
    def test_user_role_assignment(self):
        """测试用户角色分配"""
        # 创建角色
        role = Role.objects.create(
            name='测试角色',
            code='TEST_ROLE',
            description='测试角色描述'
        )
        
        # 分配角色给用户
        self.user.roles.add(role)
        self.user.save()
        
        # 验证角色分配
        self.assertIn(role, self.user.roles.all())
        self.assertEqual(self.user.roles.count(), 1)
    
    def test_user_permissions(self):
        """测试用户权限"""
        # 创建权限
        perm = Permission.objects.create(
            name='测试权限',
            code='test_permission',
            description='测试权限描述'
        )
        
        # 创建角色并分配权限
        role = Role.objects.create(
            name='测试角色',
            code='TEST_ROLE'
        )
        role.permissions.add(perm)
        
        # 分配角色给用户
        self.user.roles.add(role)
        self.user.save()
        
        # 验证用户是否有该权限
        self.assertTrue(self.user.has_permission('test_permission'))
        self.assertFalse(self.user.has_permission('non_existent_permission'))


class RoleModelTest(TestCase):
    """角色模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        self.role = Role.objects.create(
            name='管理员',
            code='ADMIN',
            description='系统管理员角色',
            is_active=True
        )
    
    def test_role_creation(self):
        """测试角色创建"""
        self.assertEqual(self.role.name, '管理员')
        self.assertEqual(self.role.code, 'ADMIN')
        self.assertEqual(self.role.description, '系统管理员角色')
        self.assertTrue(self.role.is_active)
    
    def test_role_str_representation(self):
        """测试角色字符串表示"""
        expected_str = '管理员 (ADMIN)'
        self.assertEqual(str(self.role), expected_str)
    
    def test_role_permissions(self):
        """测试角色权限"""
        # 创建多个权限
        perms = [
            Permission.objects.create(
                name=f'权限{i}',
                code=f'perm{i}',
                description=f'测试权限{i}'
            )
            for i in range(1, 4)
        ]
        
        # 给角色分配权限
        for perm in perms:
            self.role.permissions.add(perm)
        
        # 验证权限分配
        self.assertEqual(self.role.permissions.count(), 3)
        for perm in perms:
            self.assertIn(perm, self.role.permissions.all())


class PermissionModelTest(TestCase):
    """权限模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        self.permission = Permission.objects.create(
            name='查看标本',
            code='view_sample',
            description='允许查看标本信息',
            category='标本管理',
            is_active=True
        )
    
    def test_permission_creation(self):
        """测试权限创建"""
        self.assertEqual(self.permission.name, '查看标本')
        self.assertEqual(self.permission.code, 'view_sample')
        self.assertEqual(self.permission.description, '允许查看标本信息')
        self.assertEqual(self.permission.category, '标本管理')
        self.assertTrue(self.permission.is_active)
    
    def test_permission_str_representation(self):
        """测试权限字符串表示"""
        expected_str = 'view_sample - 查看标本'
        self.assertEqual(str(self.permission), expected_str)


class DepartmentModelTest(TestCase):
    """科室模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        self.department = Department.objects.create(
            code='DEP001',
            name='检验科',
            description='医院检验科',
            contact_person='张主任',
            contact_phone='13800138000',
            is_active=True
        )
    
    def test_department_creation(self):
        """测试科室创建"""
        self.assertEqual(self.department.code, 'DEP001')
        self.assertEqual(self.department.name, '检验科')
        self.assertEqual(self.department.description, '医院检验科')
        self.assertEqual(self.department.contact_person, '张主任')
        self.assertEqual(self.department.contact_phone, '13800138000')
        self.assertTrue(self.department.is_active)
    
    def test_department_str_representation(self):
        """测试科室字符串表示"""
        expected_str = 'DEP001 - 检验科'
        self.assertEqual(str(self.department), expected_str)


class SystemConfigModelTest(TestCase):
    """系统配置模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        self.config = SystemConfig.objects.create(
            key='system_name',
            value='检验科标本管理系统',
            description='系统名称',
            config_type='string',
            is_active=True
        )
    
    def test_system_config_creation(self):
        """测试系统配置创建"""
        self.assertEqual(self.config.key, 'system_name')
        self.assertEqual(self.config.value, '检验科标本管理系统')
        self.assertEqual(self.config.description, '系统名称')
        self.assertEqual(self.config.config_type, 'string')
        self.assertTrue(self.config.is_active)
    
    def test_get_config_value(self):
        """测试获取配置值"""
        # 获取已存在的配置
        value = SystemConfig.get_config_value('system_name')
        self.assertEqual(value, '检验科标本管理系统')
        
        # 获取不存在的配置，使用默认值
        value = SystemConfig.get_config_value('non_existent_key', '默认值')
        self.assertEqual(value, '默认值')
        
        # 获取不存在的配置，无默认值
        value = SystemConfig.get_config_value('non_existent_key')
        self.assertIsNone(value)
    
    def test_update_config_value(self):
        """测试更新配置值"""
        # 更新配置
        SystemConfig.update_config_value('system_name', '新系统名称')
        
        # 验证更新
        self.config.refresh_from_db()
        self.assertEqual(self.config.value, '新系统名称')
        
        # 更新不存在的配置（应该创建新配置）
        SystemConfig.update_config_value('new_key', '新值', '新配置描述')
        
        # 验证创建
        new_config = SystemConfig.objects.get(key='new_key')
        self.assertEqual(new_config.value, '新值')
        self.assertEqual(new_config.description, '新配置描述')


class NotificationSettingModelTest(TestCase):
    """通知设置模型测试"""
    
    def setUp(self):
        """设置测试数据"""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpassword'
        )
        
        self.notification_setting = NotificationSetting.objects.create(
            user=self.user,
            alert_notification=True,
            email_notification=True,
            sms_notification=False,
            system_notification=True,
            notification_channels=['email', 'system'],
            alert_levels=['high', 'medium']
        )
    
    def test_notification_setting_creation(self):
        """测试通知设置创建"""
        self.assertEqual(self.notification_setting.user, self.user)
        self.assertTrue(self.notification_setting.alert_notification)
        self.assertTrue(self.notification_setting.email_notification)
        self.assertFalse(self.notification_setting.sms_notification)
        self.assertTrue(self.notification_setting.system_notification)
        self.assertEqual(self.notification_setting.notification_channels, ['email', 'system'])
        self.assertEqual(self.notification_setting.alert_levels, ['high', 'medium'])
    
    def test_get_user_settings(self):
        """测试获取用户通知设置"""
        # 获取用户设置
        settings = NotificationSetting.get_user_settings(self.user)
        self.assertIsNotNone(settings)
        self.assertEqual(settings, self.notification_setting)
        
        # 获取不存在的用户设置（应该创建默认设置）
        new_user = User.objects.create_user(
            username='newuser',
            email='new@example.com',
            password='newpassword'
        )
        
        settings = NotificationSetting.get_user_settings(new_user)
        self.assertIsNotNone(settings)
        self.assertEqual(settings.user, new_user)


class UserAPITestCase(BaseAPITestCase):
    """用户API测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        self.user_list_url = reverse('user-list')
        self.user_detail_url = lambda pk: reverse('user-detail', kwargs={'pk': pk})
        self.user_profile_url = reverse('user-profile')
        self.user_change_password_url = reverse('user-change-password')
        self.user_reset_password_url = reverse('user-reset-password')
    
    def test_unauthenticated_access(self):
        """测试未认证用户访问"""
        response = self.anonymous_client.get(self.user_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_normal_user_profile_access(self):
        """测试普通用户访问个人资料"""
        # 获取个人资料
        response = self.normal_client.get(self.user_profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 更新个人资料
        update_data = {
            'full_name': '更新后的姓名',
            'phone_number': '13900139000'
        }
        response = self.normal_client.patch(self.user_profile_url, update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证更新
        self.normal_user.refresh_from_db()
        self.assertEqual(self.normal_user.full_name, '更新后的姓名')
    
    def test_password_change(self):
        """测试密码修改"""
        change_data = {
            'old_password': 'normalpassword',
            'new_password': 'NewPass123',
            'confirm_password': 'NewPass123'
        }
        
        # 修改密码
        response = self.normal_client.post(self.user_change_password_url, change_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证密码已更改
        self.normal_user.refresh_from_db()
        self.assertTrue(self.normal_user.check_password('NewPass123'))
        self.assertFalse(self.normal_user.check_password('normalpassword'))
    
    def test_admin_user_management(self):
        """测试管理员用户管理"""
        # 创建新用户
        new_user_data = TestUtils.generate_test_user_data(username='newtestuser')
        response = self.admin_client.post(self.user_list_url, new_user_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # 验证创建成功
        user_id = response.json()['id']
        new_user = User.objects.get(id=user_id)
        self.assertEqual(new_user.username, 'newtestuser')
        
        # 更新用户
        update_data = {
            'is_active': False,
            'department': '行政部'
        }
        response = self.admin_client.patch(self.user_detail_url(user_id), update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证更新
        new_user.refresh_from_db()
        self.assertFalse(new_user.is_active)
        
        # 删除用户
        response = self.admin_client.delete(self.user_detail_url(user_id))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        
        # 验证删除
        with self.assertRaises(User.DoesNotExist):
            User.objects.get(id=user_id)
    
    def test_normal_user_restrictions(self):
        """测试普通用户权限限制"""
        # 普通用户尝试获取用户列表
        response = self.normal_client.get(self.user_list_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # 普通用户尝试修改其他用户
        response = self.normal_client.patch(self.user_detail_url(self.admin_user.id), 
                                          {'is_active': False}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # 普通用户尝试删除其他用户
        response = self.normal_client.delete(self.user_detail_url(self.admin_user.id))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class RoleAPITestCase(BaseAPITestCase):
    """角色API测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        self.role_list_url = reverse('role-list')
        self.role_detail_url = lambda pk: reverse('role-detail', kwargs={'pk': pk})
    
    def test_unauthenticated_access(self):
        """测试未认证用户访问"""
        response = self.anonymous_client.get(self.role_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_normal_user_read_only(self):
        """测试普通用户只读权限"""
        # 获取角色列表
        response = self.normal_client.get(self.role_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 尝试创建角色
        new_role = {
            'name': '新角色',
            'code': 'NEW_ROLE',
            'description': '新角色描述'
        }
        response = self.normal_client.post(self.role_list_url, new_role, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    
    def test_admin_role_management(self):
        """测试管理员角色管理"""
        # 创建新角色
        new_role = {
            'name': '新角色',
            'code': 'NEW_ROLE',
            'description': '新角色描述',
            'is_active': True
        }
        response = self.admin_client.post(self.role_list_url, new_role, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # 验证创建成功
        role_id = response.json()['id']
        
        # 更新角色
        update_data = {
            'description': '更新后的描述',
            'is_active': False
        }
        response = self.admin_client.patch(self.role_detail_url(role_id), update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证更新
        updated_role = Role.objects.get(id=role_id)
        self.assertEqual(updated_role.description, '更新后的描述')
        self.assertFalse(updated_role.is_active)
        
        # 删除角色
        response = self.admin_client.delete(self.role_detail_url(role_id))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)


class SystemConfigAPITestCase(BaseAPITestCase):
    """系统配置API测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        self.config_list_url = reverse('system-config-list')
        self.config_detail_url = lambda pk: reverse('system-config-detail', kwargs={'pk': pk})
    
    def test_unauthenticated_access(self):
        """测试未认证用户访问"""
        response = self.anonymous_client.get(self.config_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_normal_user_read_only(self):
        """测试普通用户只读权限"""
        # 获取配置列表
        response = self.normal_client.get(self.config_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 尝试创建配置
        new_config = {
            'key': 'new_config',
            'value': 'test_value',
            'description': '新配置',
            'config_type': 'string'
        }
        response = self.normal_client.post(self.config_list_url, new_config, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    
    def test_admin_config_management(self):
        """测试管理员配置管理"""
        # 创建新配置
        new_config = {
            'key': 'new_config',
            'value': 'test_value',
            'description': '新配置',
            'config_type': 'string',
            'is_active': True
        }
        response = self.admin_client.post(self.config_list_url, new_config, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # 验证创建成功
        config_id = response.json()['id']
        
        # 更新配置
        update_data = {
            'value': 'updated_value'
        }
        response = self.admin_client.patch(self.config_detail_url(config_id), update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证更新
        updated_config = SystemConfig.objects.get(id=config_id)
        self.assertEqual(updated_config.value, 'updated_value')


class NotificationSettingAPITestCase(BaseAPITestCase):
    """通知设置API测试"""
    
    def setUp(self):
        """设置测试环境"""
        super().setUp()
        self.notification_setting_url = reverse('notification-setting')
    
    def test_unauthenticated_access(self):
        """测试未认证用户访问"""
        response = self.anonymous_client.get(self.notification_setting_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_user_notification_settings(self):
        """测试用户通知设置管理"""
        # 获取通知设置
        response = self.normal_client.get(self.notification_setting_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 更新通知设置
        update_data = {
            'alert_notification': True,
            'email_notification': False,
            'sms_notification': False,
            'system_notification': True,
            'notification_channels': ['system'],
            'alert_levels': ['high']
        }
        response = self.normal_client.patch(self.notification_setting_url, update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证更新
        settings = NotificationSetting.get_user_settings(self.normal_user)
        self.assertTrue(settings.alert_notification)
        self.assertFalse(settings.email_notification)
        self.assertEqual(settings.notification_channels, ['system'])
        self.assertEqual(settings.alert_levels, ['high'])
    
    def test_user_cannot_access_other_settings(self):
        """测试用户不能访问其他用户的设置"""
        # 获取管理员的设置URL（假设）
        # 由于通知设置API是基于当前用户的，无需指定ID
        # 这里只是验证普通用户调用API只能修改自己的设置
        update_data = {
            'alert_notification': False
        }
        
        # 普通用户更新设置（只能更新自己的）
        response = self.normal_client.patch(self.notification_setting_url, update_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 验证只有当前用户的设置被更新
        normal_settings = NotificationSetting.get_user_settings(self.normal_user)
        self.assertFalse(normal_settings.alert_notification)
        
        # 管理员设置应该保持不变
        admin_settings = NotificationSetting.get_user_settings(self.admin_user)
        # admin_settings 可能是 None（如果尚未创建），所以使用get_or_create
        if not admin_settings:
            admin_settings, _ = NotificationSetting.objects.get_or_create(user=self.admin_user)
        self.assertTrue(admin_settings.alert_notification)  # 默认值应该是True
