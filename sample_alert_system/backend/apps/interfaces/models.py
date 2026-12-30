from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings
from django.utils import timezone
import json
import logging

logger = logging.getLogger(__name__)


class InterfaceType(models.Model):
    """
    接口类型定义
    定义系统支持的各种外部接口类型
    """
    name = models.CharField(max_length=100, verbose_name=_('接口类型名称'), unique=True)
    code = models.CharField(max_length=50, verbose_name=_('接口类型代码'), unique=True)
    description = models.TextField(verbose_name=_('描述'), blank=True)
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_('创建时间'))
    updated_at = models.DateTimeField(auto_now=True, verbose_name=_('更新时间'))
    
    class Meta:
        verbose_name = _('接口类型')
        verbose_name_plural = _('接口类型')
        ordering = ['code']
    
    def __str__(self):
        return f"{self.code}: {self.name}"


class InterfaceConnection(models.Model):
    """
    接口连接配置
    存储与外部系统连接所需的配置信息
    """
    class ConnectionStatus(models.TextChoices):
        ACTIVE = 'active', _('激活')
        INACTIVE = 'inactive', _('未激活')
        TESTING = 'testing', _('测试中')
        ERROR = 'error', _('错误')
    
    class AuthenticationType(models.TextChoices):
        NONE = 'none', _('无认证')
        BASIC = 'basic', _('基本认证')
        TOKEN = 'token', _('令牌认证')
        OAUTH2 = 'oauth2', _('OAuth2认证')
        API_KEY = 'api_key', _('API Key认证')
    
    name = models.CharField(max_length=200, verbose_name=_('接口名称'))
    interface_type = models.ForeignKey(InterfaceType, on_delete=models.CASCADE, verbose_name=_('接口类型'))
    base_url = models.URLField(max_length=500, verbose_name=_('基础URL'), blank=True)
    endpoint = models.CharField(max_length=500, verbose_name=_('接口路径'), blank=True)
    status = models.CharField(max_length=20, choices=ConnectionStatus.choices, 
                            default=ConnectionStatus.INACTIVE, verbose_name=_('状态'))
    auth_type = models.CharField(max_length=20, choices=AuthenticationType.choices, 
                               default=AuthenticationType.NONE, verbose_name=_('认证方式'))
    username = models.CharField(max_length=200, verbose_name=_('用户名'), blank=True)
    password = models.CharField(max_length=200, verbose_name=_('密码'), blank=True)
    api_key = models.CharField(max_length=500, verbose_name=_('API Key'), blank=True)
    token_url = models.URLField(max_length=500, verbose_name=_('令牌获取URL'), blank=True)
    client_id = models.CharField(max_length=200, verbose_name=_('客户端ID'), blank=True)
    client_secret = models.CharField(max_length=500, verbose_name=_('客户端密钥'), blank=True)
    config_data = models.JSONField(verbose_name=_('其他配置'), default=dict, blank=True)
    is_default = models.BooleanField(default=False, verbose_name=_('默认接口'))
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, 
                                 null=True, related_name='created_interfaces', verbose_name=_('创建人'))
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, 
                                 null=True, related_name='updated_interfaces', verbose_name=_('更新人'))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_('创建时间'))
    updated_at = models.DateTimeField(auto_now=True, verbose_name=_('更新时间'))
    last_connected_at = models.DateTimeField(null=True, blank=True, verbose_name=_('最后连接时间'))
    error_message = models.TextField(blank=True, verbose_name=_('错误信息'))
    
    class Meta:
        verbose_name = _('接口连接配置')
        verbose_name_plural = _('接口连接配置')
        ordering = ['-is_default', 'name']
        unique_together = ['interface_type', 'name']
    
    def __str__(self):
        return f"{self.name} ({self.interface_type.code})"
    
    def get_full_url(self):
        """
        获取完整的接口URL
        """
        if self.base_url and self.endpoint:
            base_url = self.base_url.rstrip('/')
            endpoint = self.endpoint.lstrip('/')
            return f"{base_url}/{endpoint}"
        elif self.base_url:
            return self.base_url
        return self.endpoint
    
    def get_auth_credentials(self):
        """
        获取认证凭证
        """
        credentials = {}
        
        if self.auth_type == self.AuthenticationType.BASIC:
            credentials = {
                'username': self.username,
                'password': self.password
            }
        elif self.auth_type == self.AuthenticationType.TOKEN:
            # 这里应该根据实际实现获取token
            credentials = {
                'token': self.api_key  # 临时使用api_key字段存储token
            }
        elif self.auth_type == self.AuthenticationType.API_KEY:
            credentials = {
                'api_key': self.api_key
            }
        elif self.auth_type == self.AuthenticationType.OAUTH2:
            credentials = {
                'client_id': self.client_id,
                'client_secret': self.client_secret,
                'token_url': self.token_url
            }
        
        return credentials
    
    def update_status(self, status, error_message=None):
        """
        更新接口状态
        """
        self.status = status
        self.error_message = error_message or ''
        if status == self.ConnectionStatus.ACTIVE:
            self.last_connected_at = timezone.now()
        self.save()


class InterfaceOperation(models.Model):
    """
    接口操作定义
    定义可以通过接口执行的操作
    """
    name = models.CharField(max_length=200, verbose_name=_('操作名称'))
    code = models.CharField(max_length=100, verbose_name=_('操作代码'), unique=True)
    interface_type = models.ForeignKey(InterfaceType, on_delete=models.CASCADE, verbose_name=_('接口类型'))
    endpoint = models.CharField(max_length=500, verbose_name=_('接口路径'), blank=True)
    method = models.CharField(max_length=10, verbose_name=_('请求方法'), choices=[
        ('GET', 'GET'),
        ('POST', 'POST'),
        ('PUT', 'PUT'),
        ('DELETE', 'DELETE'),
        ('PATCH', 'PATCH')
    ], default='GET')
    request_schema = models.JSONField(verbose_name=_('请求参数模式'), default=dict, blank=True)
    response_schema = models.JSONField(verbose_name=_('响应参数模式'), default=dict, blank=True)
    description = models.TextField(verbose_name=_('描述'), blank=True)
    is_active = models.BooleanField(default=True, verbose_name=_('是否启用'))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_('创建时间'))
    updated_at = models.DateTimeField(auto_now=True, verbose_name=_('更新时间'))
    
    class Meta:
        verbose_name = _('接口操作定义')
        verbose_name_plural = _('接口操作定义')
        ordering = ['interface_type', 'code']
    
    def __str__(self):
        return f"{self.code}: {self.name} ({self.interface_type.code})"


class InterfaceLog(models.Model):
    """
    接口调用日志
    记录所有接口调用的详细信息
    """
    class LogStatus(models.TextChoices):
        SUCCESS = 'success', _('成功')
        FAILED = 'failed', _('失败')
        PENDING = 'pending', _('等待中')
    
    interface = models.ForeignKey(InterfaceConnection, on_delete=models.SET_NULL, 
                               null=True, related_name='logs', verbose_name=_('接口连接'))
    operation = models.ForeignKey(InterfaceOperation, on_delete=models.SET_NULL, 
                                null=True, related_name='logs', verbose_name=_('操作'))
    request_url = models.URLField(max_length=1000, verbose_name=_('请求URL'), blank=True)
    request_method = models.CharField(max_length=10, verbose_name=_('请求方法'), blank=True)
    request_headers = models.JSONField(verbose_name=_('请求头'), default=dict, blank=True)
    request_body = models.JSONField(verbose_name=_('请求体'), default=dict, blank=True)
    response_status = models.IntegerField(null=True, blank=True, verbose_name=_('响应状态码'))
    response_headers = models.JSONField(verbose_name=_('响应头'), default=dict, blank=True)
    response_body = models.JSONField(verbose_name=_('响应体'), default=dict, blank=True)
    status = models.CharField(max_length=20, choices=LogStatus.choices, 
                            default=LogStatus.PENDING, verbose_name=_('状态'))
    execution_time = models.FloatField(null=True, blank=True, verbose_name=_('执行时间(毫秒)'))
    error_message = models.TextField(blank=True, verbose_name=_('错误信息'))
    triggered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, 
                                   null=True, related_name='triggered_interface_logs', 
                                   verbose_name=_('触发用户'))
    related_entity = models.CharField(max_length=200, blank=True, verbose_name=_('关联实体'))
    related_entity_id = models.CharField(max_length=200, blank=True, verbose_name=_('关联实体ID'))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_('创建时间'))
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name=_('完成时间'))
    
    class Meta:
        verbose_name = _('接口调用日志')
        verbose_name_plural = _('接口调用日志')
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.operation.code if self.operation else 'Unknown'} - {self.get_status_display()} - {self.created_at}"
    
    def log_request(self, url, method, headers, body):
        """
        记录请求信息
        """
        self.request_url = url
        self.request_method = method
        self.request_headers = headers
        self.request_body = body
        self.save()
    
    def log_response(self, status_code, headers, body, execution_time=None):
        """
        记录响应信息
        """
        self.response_status = status_code
        self.response_headers = headers
        self.response_body = body
        self.execution_time = execution_time
        self.completed_at = timezone.now()
        
        if status_code and 200 <= status_code < 300:
            self.status = self.LogStatus.SUCCESS
        else:
            self.status = self.LogStatus.FAILED
            # 尝试从响应体中提取错误信息
            if isinstance(body, dict) and 'error' in body:
                self.error_message = str(body['error'])
            elif isinstance(body, dict) and 'message' in body:
                self.error_message = str(body['message'])
        
        self.save()
    
    def log_error(self, error_message, execution_time=None):
        """
        记录错误信息
        """
        self.status = self.LogStatus.FAILED
        self.error_message = error_message
        self.execution_time = execution_time
        self.completed_at = timezone.now()
        self.save()


class LISInterfaceConfig(models.Model):
    """
    LIS系统接口配置
    专门用于LIS系统接口的扩展配置
    """
    interface = models.OneToOneField(InterfaceConnection, on_delete=models.CASCADE, 
                                   related_name='lis_config', verbose_name=_('接口连接'))
    lis_system_type = models.CharField(max_length=100, verbose_name=_('LIS系统类型'))
    query_interval = models.IntegerField(default=60, verbose_name=_('查询间隔(秒)'), 
                                       help_text=_('从LIS系统查询新标本数据的时间间隔'))
    auto_sync_enabled = models.BooleanField(default=True, verbose_name=_('启用自动同步'))
    last_sync_at = models.DateTimeField(null=True, blank=True, verbose_name=_('最后同步时间'))
    sync_batch_size = models.IntegerField(default=100, verbose_name=_('同步批次大小'))
    timeout_threshold = models.IntegerField(default=60, verbose_name=_('超时阈值(分钟)'), 
                                         help_text=_('定义标本超时未检的阈值时间'))
    ignore_specimen_types = models.JSONField(verbose_name=_('忽略的标本类型'), 
                                           default=list, blank=True)
    custom_mapping = models.JSONField(verbose_name=_('自定义字段映射'), 
                                    default=dict, blank=True)
    
    class Meta:
        verbose_name = _('LIS系统接口配置')
        verbose_name_plural = _('LIS系统接口配置')
    
    def __str__(self):
        return f"LIS Config for {self.interface.name}"


class NotificationInterfaceConfig(models.Model):
    """
    通知接口配置
    用于短信、邮件、微信等通知接口的配置
    """
    class NotificationType(models.TextChoices):
        SMS = 'sms', _('短信')
        EMAIL = 'email', _('邮件')
        WECHAT = 'wechat', _('微信')
        APP = 'app', _('应用推送')
        WEBHOOK = 'webhook', _('Webhook')
    
    interface = models.OneToOneField(InterfaceConnection, on_delete=models.CASCADE, 
                                   related_name='notification_config', verbose_name=_('接口连接'))
    notification_type = models.CharField(max_length=20, choices=NotificationType.choices, 
                                       verbose_name=_('通知类型'))
    template_id = models.CharField(max_length=200, blank=True, verbose_name=_('模板ID'))
    template_params = models.JSONField(verbose_name=_('模板参数'), default=dict, blank=True)
    rate_limit = models.IntegerField(default=60, verbose_name=_('速率限制(秒)'), 
                                   help_text=_('相同通知的最小发送间隔'))
    max_retries = models.IntegerField(default=3, verbose_name=_('最大重试次数'))
    retry_interval = models.IntegerField(default=60, verbose_name=_('重试间隔(秒)'))
    is_active = models.BooleanField(default=True, verbose_name=_('是否启用'))
    
    class Meta:
        verbose_name = _('通知接口配置')
        verbose_name_plural = _('通知接口配置')
    
    def __str__(self):
        return f"{self.get_notification_type_display()} Config for {self.interface.name}"


class InterfaceMapping(models.Model):
    """
    接口数据映射
    定义系统内部数据与外部接口数据的映射关系
    """
    interface_operation = models.ForeignKey(InterfaceOperation, on_delete=models.CASCADE, 
                                          related_name='mappings', verbose_name=_('接口操作'))
    source_field = models.CharField(max_length=200, verbose_name=_('源字段'))
    target_field = models.CharField(max_length=200, verbose_name=_('目标字段'))
    field_type = models.CharField(max_length=50, choices=[
        ('string', '字符串'),
        ('number', '数字'),
        ('boolean', '布尔值'),
        ('date', '日期'),
        ('object', '对象'),
        ('array', '数组')
    ], default='string', verbose_name=_('字段类型'))
    default_value = models.CharField(max_length=500, blank=True, verbose_name=_('默认值'))
    transformation_rule = models.CharField(max_length=500, blank=True, verbose_name=_('转换规则'))
    is_required = models.BooleanField(default=False, verbose_name=_('是否必填'))
    description = models.TextField(blank=True, verbose_name=_('描述'))
    
    class Meta:
        verbose_name = _('接口数据映射')
        verbose_name_plural = _('接口数据映射')
        ordering = ['interface_operation', 'source_field']
    
    def __str__(self):
        return f"{self.source_field} -> {self.target_field} ({self.interface_operation.code})"


class InterfaceCallback(models.Model):
    """
    接口回调配置
    定义外部系统回调的处理方式
    """
    name = models.CharField(max_length=200, verbose_name=_('回调名称'))
    callback_url = models.URLField(max_length=500, verbose_name=_('回调URL'))
    secret_key = models.CharField(max_length=200, blank=True, verbose_name=_('密钥'), 
                                help_text=_('用于验证回调请求的签名密钥'))
    event_type = models.CharField(max_length=100, verbose_name=_('事件类型'), 
                                help_text=_('触发回调的系统事件类型'))
    http_method = models.CharField(max_length=10, choices=[
        ('GET', 'GET'),
        ('POST', 'POST'),
        ('PUT', 'PUT')
    ], default='POST', verbose_name=_('HTTP方法'))
    request_format = models.CharField(max_length=20, choices=[
        ('json', 'JSON'),
        ('form', '表单')
    ], default='json', verbose_name=_('请求格式'))
    is_active = models.BooleanField(default=True, verbose_name=_('是否启用'))
    max_retries = models.IntegerField(default=3, verbose_name=_('最大重试次数'))
    retry_interval = models.IntegerField(default=60, verbose_name=_('重试间隔(秒)'))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_('创建时间'))
    updated_at = models.DateTimeField(auto_now=True, verbose_name=_('更新时间'))
    
    class Meta:
        verbose_name = _('接口回调配置')
        verbose_name_plural = _('接口回调配置')
        ordering = ['-is_active', 'event_type']
    
    def __str__(self):
        return f"{self.name} ({self.event_type})"


class CallbackLog(models.Model):
    """
    回调执行日志
    记录回调请求的执行情况
    """
    class LogStatus(models.TextChoices):
        SUCCESS = 'success', _('成功')
        FAILED = 'failed', _('失败')
        PENDING = 'pending', _('等待中')
        RETRYING = 'retrying', _('重试中')
    
    callback = models.ForeignKey(InterfaceCallback, on_delete=models.SET_NULL, 
                              null=True, related_name='logs', verbose_name=_('回调配置'))
    event_type = models.CharField(max_length=100, verbose_name=_('事件类型'))
    event_data = models.JSONField(verbose_name=_('事件数据'), default=dict, blank=True)
    request_url = models.URLField(max_length=1000, verbose_name=_('请求URL'), blank=True)
    request_method = models.CharField(max_length=10, verbose_name=_('请求方法'), blank=True)
    request_headers = models.JSONField(verbose_name=_('请求头'), default=dict, blank=True)
    request_body = models.JSONField(verbose_name=_('请求体'), default=dict, blank=True)
    response_status = models.IntegerField(null=True, blank=True, verbose_name=_('响应状态码'))
    response_body = models.JSONField(verbose_name=_('响应体'), default=dict, blank=True)
    status = models.CharField(max_length=20, choices=LogStatus.choices, 
                            default=LogStatus.PENDING, verbose_name=_('状态'))
    retry_count = models.IntegerField(default=0, verbose_name=_('重试次数'))
    next_retry_at = models.DateTimeField(null=True, blank=True, verbose_name=_('下次重试时间'))
    error_message = models.TextField(blank=True, verbose_name=_('错误信息'))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_('创建时间'))
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name=_('完成时间'))
    
    class Meta:
        verbose_name = _('回调执行日志')
        verbose_name_plural = _('回调执行日志')
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.callback.name if self.callback else 'Unknown'} - {self.get_status_display()} - {self.created_at}"
    
    def schedule_retry(self):
        """
        安排重试
        """
        if self.retry_count < self.callback.max_retries:
            self.retry_count += 1
            self.status = self.LogStatus.RETRYING
            self.next_retry_at = timezone.now() + timezone.timedelta(seconds=self.callback.retry_interval * self.retry_count)
            self.save()
            return True
        return False
