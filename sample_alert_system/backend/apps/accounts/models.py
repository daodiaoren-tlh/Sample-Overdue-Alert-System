"""用户管理相关模型"""
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _
from core.models import BaseModel


class Role(BaseModel):
    """角色模型"""
    ROLE_CHOICES = (
        ('technician', _('检验技师')),
        ('director', _('科室主任')),
        ('admin', _('系统管理员')),
    )
    
    name = models.CharField(max_length=50, choices=ROLE_CHOICES, unique=True, verbose_name='角色名称')
    description = models.CharField(max_length=255, null=True, blank=True, verbose_name='角色描述')
    permissions = models.JSONField(default=dict, verbose_name='权限配置')
    
    class Meta:
        verbose_name = _('角色')
        verbose_name_plural = _('角色管理')
        ordering = ['created_at']
    
    def __str__(self):
        return self.get_name_display()


class User(AbstractUser, BaseModel):
    """用户模型 - 自定义用户表"""
    # 扩展字段
    employee_id = models.CharField(max_length=50, unique=True, null=True, blank=True, verbose_name='工号')
    department = models.CharField(max_length=100, null=True, blank=True, verbose_name='科室')
    position = models.CharField(max_length=100, null=True, blank=True, verbose_name='职位')
    phone = models.CharField(max_length=20, null=True, blank=True, verbose_name='手机号码')
    email = models.EmailField(max_length=254, null=True, blank=True, verbose_name='邮箱')
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True, verbose_name='头像')
    
    # 关联角色
    role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users',
        verbose_name='角色'
    )
    
    # 状态标志
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    last_login_ip = models.GenericIPAddressField(null=True, blank=True, verbose_name='最后登录IP')
    
    # 微信相关
    wechat_openid = models.CharField(max_length=100, null=True, blank=True, verbose_name='微信OpenID')
    wechat_userid = models.CharField(max_length=100, null=True, blank=True, verbose_name='企业微信UserID')
    
    # 扩展设置
    settings = models.JSONField(default=dict, verbose_name='用户设置')
    
    class Meta:
        verbose_name = _('用户')
        verbose_name_plural = _('用户管理')
        ordering = ['-created_at']
        permissions = (
            ('view_own_profile', _('查看个人资料')),
            ('edit_own_profile', _('编辑个人资料')),
            ('view_all_users', _('查看所有用户')),
            ('manage_users', _('管理用户')),
        )
    
    def __str__(self):
        return self.username
    
    @property
    def full_name(self):
        """获取用户全名"""
        if self.first_name and self.last_name:
            return f"{self.last_name}{self.first_name}"
        return self.username
    
    @property
    def is_technician(self):
        """是否为检验技师"""
        return self.role and self.role.name == 'technician'
    
    @property
    def is_director(self):
        """是否为科室主任"""
        return self.role and self.role.name == 'director'
    
    @property
    def is_admin(self):
        """是否为系统管理员"""
        return self.is_superuser or (self.role and self.role.name == 'admin')
    
    def has_permission(self, permission_code):
        """检查用户是否拥有特定权限"""
        # 系统管理员拥有所有权限
        if self.is_admin:
            return True
        
        # 检查角色权限
        if self.role and self.role.permissions:
            return self.role.permissions.get(permission_code, False)
        
        # 检查Django默认权限
        return self.has_perm(permission_code)


class Department(BaseModel):
    """科室信息表"""
    name = models.CharField(max_length=100, unique=True, verbose_name='科室名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='科室代码')
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='children',
        verbose_name='上级科室'
    )
    description = models.CharField(max_length=255, null=True, blank=True, verbose_name='科室描述')
    
    class Meta:
        verbose_name = _('科室')
        verbose_name_plural = _('科室管理')
        ordering = ['code']
    
    def __str__(self):
        return self.name