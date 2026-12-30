from django.db import models
from core.models.base import BaseModel
from apps.accounts.models import User
import os


class SystemConfig(BaseModel):
    """系统配置表"""
    CONFIG_TYPES = (
        ('string', '字符串'),
        ('number', '数字'),
        ('boolean', '布尔值'),
        ('json', 'JSON对象'),
        ('file', '文件路径'),
    )
    
    key = models.CharField(
        max_length=100,
        unique=True,
        verbose_name='配置键'
    )
    value = models.TextField(
        null=True,
        blank=True,
        verbose_name='配置值'
    )
    config_type = models.CharField(
        max_length=20,
        choices=CONFIG_TYPES,
        default='string',
        verbose_name='配置类型'
    )
    description = models.CharField(
        max_length=500,
        null=True,
        blank=True,
        verbose_name='配置描述'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )
    is_encrypted = models.BooleanField(
        default=False,
        verbose_name='是否加密'
    )
    is_system = models.BooleanField(
        default=False,
        verbose_name='是否系统配置'
    )
    
    class Meta:
        verbose_name = '系统配置'
        verbose_name_plural = '系统配置'
        ordering = ['key']
    
    def __str__(self):
        return f"{self.key}: {self.description}"


class OperationLog(BaseModel):
    """操作日志表"""
    ACTION_TYPES = (
        ('login', '登录'),
        ('logout', '登出'),
        ('create', '创建'),
        ('update', '更新'),
        ('delete', '删除'),
        ('query', '查询'),
        ('export', '导出'),
        ('import', '导入'),
        ('config', '配置修改'),
        ('approval', '审批'),
        ('other', '其他'),
    )
    
    RESULT_CHOICES = (
        ('success', '成功'),
        ('failure', '失败'),
        ('partial', '部分成功'),
    )
    
    user = models.ForeignKey(
        User,
        related_name='operation_logs',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='操作人'
    )
    username = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        verbose_name='操作用户名（匿名/系统）'
    )
    action_type = models.CharField(
        max_length=50,
        choices=ACTION_TYPES,
        verbose_name='操作类型'
    )
    action_module = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        verbose_name='操作模块'
    )
    action_desc = models.CharField(
        max_length=500,
        verbose_name='操作描述'
    )
    result = models.CharField(
        max_length=20,
        choices=RESULT_CHOICES,
        default='success',
        verbose_name='操作结果'
    )
    ip_address = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        verbose_name='IP地址'
    )
    user_agent = models.CharField(
        max_length=500,
        null=True,
        blank=True,
        verbose_name='用户代理'
    )
    details = models.JSONField(
        default=dict,
        null=True,
        blank=True,
        verbose_name='操作详情'
    )
    error_message = models.TextField(
        null=True,
        blank=True,
        verbose_name='错误信息'
    )
    execution_time = models.FloatField(
        default=0.0,
        verbose_name='执行耗时(ms)'
    )
    
    class Meta:
        verbose_name = '操作日志'
        verbose_name_plural = '操作日志'
        ordering = ['-created_at']
    
    def __str__(self):
        operator = self.user.username if self.user else self.username
        return f"{operator} - {self.get_action_type_display()} - {self.action_desc} - {self.get_result_display()}"


class DataBackup(BaseModel):
    """数据备份记录表"""
    BACKUP_TYPES = (
        ('full', '完整备份'),
        ('incremental', '增量备份'),
        ('manual', '手动备份'),
    )
    
    STATUS_CHOICES = (
        ('pending', '等待中'),
        ('running', '运行中'),
        ('completed', '已完成'),
        ('failed', '失败'),
    )
    
    backup_type = models.CharField(
        max_length=20,
        choices=BACKUP_TYPES,
        verbose_name='备份类型'
    )
    filename = models.CharField(
        max_length=200,
        verbose_name='备份文件名'
    )
    file_path = models.CharField(
        max_length=500,
        verbose_name='备份文件路径'
    )
    file_size = models.BigIntegerField(
        default=0,
        verbose_name='备份文件大小(字节)'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='备份状态'
    )
    created_by = models.ForeignKey(
        User,
        related_name='created_backups',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='创建人'
    )
    start_time = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='开始时间'
    )
    end_time = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='结束时间'
    )
    backup_duration = models.IntegerField(
        default=0,
        verbose_name='备份耗时(秒)'
    )
    backup_log = models.TextField(
        null=True,
        blank=True,
        verbose_name='备份日志'
    )
    error_message = models.TextField(
        null=True,
        blank=True,
        verbose_name='错误信息'
    )
    
    class Meta:
        verbose_name = '数据备份'
        verbose_name_plural = '数据备份'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.backup_type} - {self.filename} - {self.get_status_display()}"
    
    @property
    def file_exists(self):
        """检查备份文件是否存在"""
        return os.path.exists(self.file_path)


class BackupSchedule(BaseModel):
    """备份计划配置表"""
    FREQUENCY_CHOICES = (
        ('daily', '每日'),
        ('weekly', '每周'),
        ('monthly', '每月'),
    )
    
    name = models.CharField(
        max_length=200,
        verbose_name='计划名称'
    )
    frequency = models.CharField(
        max_length=20,
        choices=FREQUENCY_CHOICES,
        verbose_name='执行频率'
    )
    schedule_time = models.TimeField(
        verbose_name='执行时间'
    )
    day_of_week = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='星期几(1-7)'
    )
    day_of_month = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='每月几号(1-31)'
    )
    backup_type = models.CharField(
        max_length=20,
        choices=DataBackup.BACKUP_TYPES,
        default='full',
        verbose_name='备份类型'
    )
    retention_days = models.IntegerField(
        default=30,
        verbose_name='保留天数'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )
    last_execution = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='上次执行时间'
    )
    next_execution = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='下次执行时间'
    )
    
    class Meta:
        verbose_name = '备份计划'
        verbose_name_plural = '备份计划'
        ordering = ['schedule_time']
    
    def __str__(self):
        return self.name


class InterfaceConfig(BaseModel):
    """接口配置表"""
    INTERFACE_TYPES = (
        ('lis', 'LIS系统'),
        ('sms', '短信服务'),
        ('wechat', '微信服务'),
        ('barcode', '条码识别'),
        ('other', '其他接口'),
    )
    
    name = models.CharField(
        max_length=100,
        verbose_name='接口名称'
    )
    interface_type = models.CharField(
        max_length=20,
        choices=INTERFACE_TYPES,
        verbose_name='接口类型'
    )
    base_url = models.CharField(
        max_length=500,
        null=True,
        blank=True,
        verbose_name='基础URL'
    )
    api_key = models.CharField(
        max_length=500,
        null=True,
        blank=True,
        verbose_name='API密钥'
    )
    username = models.CharField(
        max_length=200,
        null=True,
        blank=True,
        verbose_name='用户名'
    )
    password = models.CharField(
        max_length=500,
        null=True,
        blank=True,
        verbose_name='密码'
    )
    timeout = models.IntegerField(
        default=30,
        verbose_name='超时时间(秒)'
    )
    headers = models.JSONField(
        default=dict,
        null=True,
        blank=True,
        verbose_name='请求头配置'
    )
    extra_config = models.JSONField(
        default=dict,
        null=True,
        blank=True,
        verbose_name='额外配置'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )
    last_test_time = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='上次测试时间'
    )
    is_connected = models.BooleanField(
        default=False,
        verbose_name='连接状态'
    )
    
    class Meta:
        verbose_name = '接口配置'
        verbose_name_plural = '接口配置'
        ordering = ['interface_type', 'name']
    
    def __str__(self):
        return f"{self.name} - {self.get_interface_type_display()}"


class SystemVersion(BaseModel):
    """系统版本表"""
    version = models.CharField(
        max_length=50,
        verbose_name='版本号'
    )
    release_date = models.DateTimeField(
        verbose_name='发布日期'
    )
    description = models.TextField(
        null=True,
        blank=True,
        verbose_name='版本描述'
    )
    changelog = models.TextField(
        null=True,
        blank=True,
        verbose_name='更新日志'
    )
    is_current = models.BooleanField(
        default=True,
        verbose_name='是否当前版本'
    )
    download_url = models.CharField(
        max_length=500,
        null=True,
        blank=True,
        verbose_name='下载地址'
    )
    
    class Meta:
        verbose_name = '系统版本'
        verbose_name_plural = '系统版本'
        ordering = ['-release_date']
    
    def __str__(self):
        return f"版本 {self.version} ({self.release_date.strftime('%Y-%m-%d')})"
