"""预警监控相关模型"""
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings
from core.models import BaseModel
from apps.samples.models import Sample, SampleType, TestItem
from apps.rules.models import TimeoutRule, AlertTriggerNode


class Alert(BaseModel):
    """预警记录表"""
    STATUS_CHOICES = (
        ('pending', _('未处理')),
        ('processing', _('处理中')),
        ('completed', _('已完成')),
        ('cancelled', _('已取消')),
    )
    
    LEVEL_CHOICES = (
        ('normal', _('普通')),
        ('urgent', _('紧急')),
    )
    
    TYPE_CHOICES = (
        ('warning', _('即将超时')),
        ('timeout', _('已超时')),
    )
    
    # 关联信息
    sample = models.ForeignKey(
        Sample,
        on_delete=models.CASCADE,
        related_name='alerts',
        verbose_name='关联标本'
    )
    rule = models.ForeignKey(
        TimeoutRule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alerts',
        verbose_name='触发规则'
    )
    trigger_node = models.ForeignKey(
        AlertTriggerNode,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alerts',
        verbose_name='触发节点'
    )
    
    # 预警信息
    alert_type = models.CharField(max_length=20, choices=TYPE_CHOICES, verbose_name='预警类型')
    alert_level = models.CharField(max_length=20, choices=LEVEL_CHOICES, default='normal', verbose_name='预警级别')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='预警状态')
    
    # 时间信息
    trigger_time = models.DateTimeField(auto_now_add=True, verbose_name='触发时间', db_index=True)
    expected_timeout_time = models.DateTimeField(null=True, blank=True, verbose_name='预计超时时间')
    actual_timeout_time = models.DateTimeField(null=True, blank=True, verbose_name='实际超时时间')
    resolve_time = models.DateTimeField(null=True, blank=True, verbose_name='解决时间')
    
    # 超时信息
    timeout_minutes = models.IntegerField(null=True, blank=True, verbose_name='超时阈值(分钟)')
    remaining_minutes = models.IntegerField(null=True, blank=True, verbose_name='剩余时间(分钟)')
    elapsed_minutes = models.IntegerField(null=True, blank=True, verbose_name='已超时间(分钟)')
    
    # 处理信息
    handler = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='handled_alerts',
        verbose_name='处理人'
    )
    handler_note = models.TextField(null=True, blank=True, verbose_name='处理备注')
    
    # 异常升级标记
    is_upgraded = models.BooleanField(default=False, verbose_name='是否已升级')
    upgrade_time = models.DateTimeField(null=True, blank=True, verbose_name='升级时间')
    
    class Meta:
        verbose_name = _('预警')
        verbose_name_plural = _('预警管理')
        ordering = ['-trigger_time', '-alert_level']
        indexes = [
            models.Index(fields=['status', 'trigger_time']),
            models.Index(fields=['alert_level', 'trigger_time']),
            models.Index(fields=['sample', 'trigger_time']),
        ]
    
    def __str__(self):
        return f"{self.get_alert_type_display()} - {self.sample.barcode} - {self.get_status_display()}"
    
    def upgrade_to_urgent(self):
        """升级为紧急预警"""
        self.alert_level = 'urgent'
        self.is_upgraded = True
        self.upgrade_time = models.DateTimeField(auto_now=True)
        self.save(update_fields=['alert_level', 'is_upgraded', 'upgrade_time'])
    
    def calculate_elapsed_time(self):
        """计算已超时间"""
        if self.actual_timeout_time:
            from django.utils import timezone
            current_time = timezone.now()
            return (current_time - self.actual_timeout_time).total_seconds() / 60
        return None
    
    @property
    def is_processed(self):
        """判断预警是否已处理"""
        return self.status in ['completed', 'cancelled']


class AlertRecipient(BaseModel):
    """预警接收人表"""
    alert = models.ForeignKey(
        Alert,
        on_delete=models.CASCADE,
        related_name='recipients',
        verbose_name='关联预警'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='received_alerts',
        verbose_name='接收人'
    )
    received_time = models.DateTimeField(null=True, blank=True, verbose_name='接收时间')
    is_read = models.BooleanField(default=False, verbose_name='是否已读')
    read_time = models.DateTimeField(null=True, blank=True, verbose_name='读取时间')
    is_acknowledged = models.BooleanField(default=False, verbose_name='是否已确认')
    acknowledge_time = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    
    class Meta:
        verbose_name = _('预警接收人')
        verbose_name_plural = _('预警接收人管理')
        unique_together = ('alert', 'user')  # 确保每个预警对每个用户只记录一次
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.alert.id} - {self.user.username} - {self.get_status_display()}"
    
    def get_status_display(self):
        """获取接收人状态显示文本"""
        if self.is_acknowledged:
            return _('已确认')
        elif self.is_read:
            return _('已读')
        elif self.received_time:
            return _('已接收')
        return _('待接收')
    
    def mark_as_read(self):
        """标记为已读"""
        from django.utils import timezone
        self.is_read = True
        if not self.read_time:
            self.read_time = timezone.now()
        if not self.received_time:
            self.received_time = timezone.now()
        self.save(update_fields=['is_read', 'read_time', 'received_time'])
    
    def mark_as_acknowledged(self):
        """标记为已确认"""
        from django.utils import timezone
        self.is_acknowledged = True
        self.acknowledge_time = timezone.now()
        if not self.is_read:
            self.is_read = True
            self.read_time = timezone.now()
        if not self.received_time:
            self.received_time = timezone.now()
        self.save(update_fields=[
            'is_acknowledged', 'acknowledge_time', 'is_read', 'read_time', 'received_time'
        ])


class AlertPushLog(BaseModel):
    """预警推送日志表"""
    CHANNEL_CHOICES = (
        ('system', _('系统消息')),
        ('sms', _('短信')),
        ('wechat', _('微信')),
        ('email', _('邮件')),
    )
    
    STATUS_CHOICES = (
        ('pending', _('待发送')),
        ('sending', _('发送中')),
        ('sent', _('发送成功')),
        ('failed', _('发送失败')),
        ('delivered', _('已送达')),
    )
    
    # 关联信息
    alert = models.ForeignKey(
        Alert,
        on_delete=models.CASCADE,
        related_name='push_logs',
        verbose_name='关联预警'
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='alert_push_logs',
        verbose_name='接收人'
    )
    
    # 推送信息
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, verbose_name='推送渠道')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='推送状态')
    content = models.TextField(verbose_name='推送内容')
    title = models.CharField(max_length=255, null=True, blank=True, verbose_name='推送标题')
    
    # 时间信息
    push_time = models.DateTimeField(auto_now_add=True, verbose_name='推送时间')
    send_time = models.DateTimeField(null=True, blank=True, verbose_name='发送时间')
    deliver_time = models.DateTimeField(null=True, blank=True, verbose_name='送达时间')
    
    # 响应信息
    response_code = models.CharField(max_length=50, null=True, blank=True, verbose_name='响应代码')
    response_message = models.TextField(null=True, blank=True, verbose_name='响应信息')
    provider_message_id = models.CharField(max_length=100, null=True, blank=True, verbose_name='服务商消息ID')
    
    # 重试信息
    retry_count = models.IntegerField(default=0, verbose_name='重试次数')
    max_retry = models.IntegerField(default=3, verbose_name='最大重试次数')
    next_retry_time = models.DateTimeField(null=True, blank=True, verbose_name='下次重试时间')
    
    class Meta:
        verbose_name = _('预警推送日志')
        verbose_name_plural = _('预警推送日志管理')
        ordering = ['-push_time']
        indexes = [
            models.Index(fields=['channel', 'status']),
            models.Index(fields=['recipient', '-push_time']),
        ]
    
    def __str__(self):
        return f"{self.alert.id} - {self.recipient.username} - {self.get_channel_display()} - {self.get_status_display()}"
    
    def mark_as_sent(self, response_data=None):
        """标记为已发送"""
        from django.utils import timezone
        self.status = 'sent'
        self.send_time = timezone.now()
        if response_data:
            self.response_code = response_data.get('code')
            self.response_message = response_data.get('message')
            self.provider_message_id = response_data.get('message_id')
        self.save()
    
    def mark_as_failed(self, error_message=None):
        """标记为发送失败"""
        self.status = 'failed'
        self.response_message = error_message
        self.retry_count += 1
        
        # 计算下次重试时间（指数退避）
        if self.retry_count < self.max_retry:
            from django.utils import timezone
            retry_delay = min(60 * (2 ** (self.retry_count - 1)), 3600)  # 最大1小时
            self.next_retry_time = timezone.now() + timezone.timedelta(seconds=retry_delay)
        
        self.save()


class AlertNotificationSetting(BaseModel):
    """预警通知配置表"""
    NOTIFICATION_TYPE_CHOICES = (
        ('system', _('系统消息')),
        ('sms', _('短信')),
        ('wechat', _('微信')),
        ('email', _('邮件')),
    )
    
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notification_settings',
        verbose_name='用户'
    )
    
    # 通知方式配置
    receive_system_notification = models.BooleanField(default=True, verbose_name='接收系统消息')
    receive_sms_notification = models.BooleanField(default=True, verbose_name='接收短信通知')
    receive_wechat_notification = models.BooleanField(default=True, verbose_name='接收微信通知')
    receive_email_notification = models.BooleanField(default=True, verbose_name='接收邮件通知')
    
    # 通知时间配置
    notification_time_start = models.TimeField(default='08:00', verbose_name='通知开始时间')
    notification_time_end = models.TimeField(default='22:00', verbose_name='通知结束时间')
    
    # 免打扰配置
    do_not_disturb = models.BooleanField(default=False, verbose_name='免打扰模式')
    dnd_start_time = models.TimeField(default='22:00', verbose_name='免打扰开始时间')
    dnd_end_time = models.TimeField(default='08:00', verbose_name='免打扰结束时间')
    
    class Meta:
        verbose_name = _('预警通知配置')
        verbose_name_plural = _('预警通知配置管理')
    
    def __str__(self):
        return f"{self.user.username}的通知设置"
    
    def can_receive_notification(self, notification_type):
        """判断用户是否可以接收指定类型的通知"""
        # 检查是否启用了该类型的通知
        if notification_type == 'system' and not self.receive_system_notification:
            return False
        elif notification_type == 'sms' and not self.receive_sms_notification:
            return False
        elif notification_type == 'wechat' and not self.receive_wechat_notification:
            return False
        elif notification_type == 'email' and not self.receive_email_notification:
            return False
        
        # 检查是否在免打扰时间内
        if self.do_not_disturb:
            from django.utils import timezone
            current_time = timezone.now().time()
            # 处理跨天的情况
            if self.dnd_start_time <= self.dnd_end_time:
                # 同一天内
                if self.dnd_start_time <= current_time <= self.dnd_end_time:
                    return False
            else:
                # 跨天
                if current_time >= self.dnd_start_time or current_time <= self.dnd_end_time:
                    return False
        
        # 检查是否在通知时间范围内
        from django.utils import timezone
        current_time = timezone.now().time()
        if self.notification_time_start <= self.notification_time_end:
            # 同一天内
            if not (self.notification_time_start <= current_time <= self.notification_time_end):
                return False
        else:
            # 跨天
            if not (current_time >= self.notification_time_start or current_time <= self.notification_time_end):
                return False
        
        return True