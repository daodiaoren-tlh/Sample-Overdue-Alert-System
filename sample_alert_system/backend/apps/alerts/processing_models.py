from django.db import models
from django.utils import timezone
from apps.common.models import BaseModel
from apps.alerts.models import Alert
from apps.accounts.models import User
from apps.samples.models import Sample
import logging

logger = logging.getLogger(__name__)


class AlertProcessingRecord(BaseModel):
    """
    预警处理记录
    记录每次对预警的处理操作，用于跟踪预警的处理过程
    """
    PROCESSING_TYPES = (
        ('acknowledge', '确认'),
        ('resolve', '解决'),
        ('escalate', '升级'),
        ('delegate', '委托'),
        ('reject', '拒绝'),
        ('comment', '评论'),
        ('update_status', '更新状态'),
    )
    
    # 基本信息
    alert = models.ForeignKey(
        Alert, 
        on_delete=models.CASCADE, 
        related_name='processing_records',
        verbose_name='关联预警'
    )
    
    # 处理信息
    processor = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='alert_processing_records',
        verbose_name='处理人'
    )
    
    processing_type = models.CharField(
        max_length=50,
        choices=PROCESSING_TYPES,
        verbose_name='处理类型'
    )
    
    # 状态变更信息
    old_status = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        verbose_name='原状态'
    )
    
    new_status = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        verbose_name='新状态'
    )
    
    # 处理详情
    comment = models.TextField(
        null=True,
        blank=True,
        verbose_name='处理备注'
    )
    
    # 委托信息
    delegated_to = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='delegated_alert_processing_records',
        verbose_name='委托给'
    )
    
    # 时间记录
    processing_time = models.DateTimeField(
        auto_now_add=True,
        verbose_name='处理时间'
    )
    
    # 处理效率指标
    response_time_seconds = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='响应时间(秒)'
    )
    
    # 其他元数据
    processing_metadata = models.JSONField(
        null=True,
        blank=True,
        default=dict,
        verbose_name='处理元数据'
    )
    
    class Meta:
        verbose_name = '预警处理记录'
        verbose_name_plural = '预警处理记录'
        ordering = ['-processing_time']
    
    def __str__(self):
        return f"{self.alert.id}-{self.get_processing_type_display()}-{self.processor.name if self.processor else '系统'}"
    
    def save(self, *args, **kwargs):
        """
        保存处理记录时计算响应时间等指标
        """
        # 计算响应时间（从预警触发到处理的时间）
        if self.alert and self.alert.trigger_time:
            self.response_time_seconds = int((timezone.now() - self.alert.trigger_time).total_seconds())
        
        # 如果是状态变更，记录原状态和新状态
        if hasattr(self.alert, 'status') and self.processing_type in ['acknowledge', 'resolve', 'reject', 'update_status']:
            # 这里需要在视图中预先设置old_status
            # 因为在保存时，alert的状态可能已经被更新
            pass
        
        super().save(*args, **kwargs)
        
        # 处理完成后更新统计信息
        update_alert_processing_stats(self.alert)


class AlertProcessingEfficiency(BaseModel):
    """
    预警处理效率统计
    记录预警处理的效率指标，用于评估预警处理的及时性和有效性
    """
    # 关联信息
    alert = models.OneToOneField(
        Alert, 
        on_delete=models.CASCADE, 
        related_name='processing_efficiency',
        verbose_name='关联预警'
    )
    
    # 时间指标
    time_to_acknowledge_seconds = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='确认响应时间(秒)'
    )
    
    time_to_resolve_seconds = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='解决响应时间(秒)'
    )
    
    total_processing_time_seconds = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='总处理时间(秒)'
    )
    
    # 处理指标
    processing_count = models.IntegerField(
        default=0,
        verbose_name='处理次数'
    )
    
    escalated_count = models.IntegerField(
        default=0,
        verbose_name='升级次数'
    )
    
    delegates_count = models.IntegerField(
        default=0,
        verbose_name='委托次数'
    )
    
    # 人员指标
    primary_processor = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='primary_processed_efficiencies',
        verbose_name='主要处理人'
    )
    
    involved_processors = models.ManyToManyField(
        User,
        blank=True,
        related_name='involved_processed_efficiencies',
        verbose_name='参与处理人'
    )
    
    # 效率评估
    efficiency_rating = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        null=True,
        blank=True,
        verbose_name='效率评分(0-10)'
    )
    
    efficiency_status = models.CharField(
        max_length=20,
        choices=(
            ('timely', '及时'),
            ('delayed', '延迟'),
            ('overdue', '逾期'),
        ),
        null=True,
        blank=True,
        verbose_name='效率状态'
    )
    
    # 完成时间
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='完成时间'
    )
    
    class Meta:
        verbose_name = '预警处理效率统计'
        verbose_name_plural = '预警处理效率统计'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"预警{self.alert.id}处理效率统计"
    
    def calculate_efficiency_rating(self):
        """
        计算效率评分
        基于响应时间、处理次数等因素计算效率评分
        """
        # 基础分为10分
        score = 10.0
        
        # 根据响应时间扣分
        if self.time_to_acknowledge_seconds is not None:
            # 确认时间超过阈值扣分
            if self.time_to_acknowledge_seconds > 300:  # 超过5分钟
                score -= 2.0
            elif self.time_to_acknowledge_seconds > 600:  # 超过10分钟
                score -= 4.0
            elif self.time_to_acknowledge_seconds > 1800:  # 超过30分钟
                score -= 6.0
        
        # 根据总处理时间扣分
        if self.total_processing_time_seconds is not None:
            # 处理时间超过预期扣分
            expected_time = self.alert.timeout_minutes * 60
            if self.total_processing_time_seconds > expected_time:
                # 超过预期时间越多，扣分越多
                excess_ratio = min((self.total_processing_time_seconds - expected_time) / expected_time, 2.0)
                score -= excess_ratio * 3.0
        
        # 根据升级和委托次数扣分
        score -= self.escalated_count * 2.0
        score -= self.delegates_count * 1.0
        
        # 确保分数在合理范围内
        return max(0.0, min(10.0, score))
    
    def determine_efficiency_status(self):
        """
        确定效率状态
        """
        # 如果预警已解决
        if self.completed_at and self.time_to_resolve_seconds is not None:
            expected_time = self.alert.timeout_minutes * 60
            if self.time_to_resolve_seconds <= expected_time * 0.8:
                return 'timely'  # 及时（在预期时间的80%内完成）
            elif self.time_to_resolve_seconds <= expected_time:
                return 'delayed'  # 延迟（在预期时间内完成）
            else:
                return 'overdue'  # 逾期（超过预期时间）
        
        # 如果预警已确认但未解决
        elif self.time_to_acknowledge_seconds is not None:
            # 基于确认时间判断
            if self.time_to_acknowledge_seconds <= 300:  # 5分钟内确认
                return 'timely'
            elif self.time_to_acknowledge_seconds <= 1800:  # 30分钟内确认
                return 'delayed'
            else:
                return 'overdue'
        
        return None


class AlertDelegation(BaseModel):
    """
    预警委托记录
    记录预警的委托情况，支持预警在不同人员之间的转移处理
    """
    # 基本信息
    alert = models.ForeignKey(
        Alert, 
        on_delete=models.CASCADE, 
        related_name='delegations',
        verbose_name='关联预警'
    )
    
    # 委托信息
    delegator = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='delegated_alerts',
        verbose_name='委托人'
    )
    
    delegatee = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='accepted_delegations',
        verbose_name='被委托人'
    )
    
    # 委托状态
    STATUS_CHOICES = (
        ('pending', '待接受'),
        ('accepted', '已接受'),
        ('rejected', '已拒绝'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    )
    
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='委托状态'
    )
    
    # 时间信息
    delegated_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='委托时间'
    )
    
    accepted_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='接受时间'
    )
    
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='完成时间'
    )
    
    # 委托原因
    reason = models.TextField(
        null=True,
        blank=True,
        verbose_name='委托原因'
    )
    
    # 截止时间
    deadline = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='处理截止时间'
    )
    
    # 备注
    notes = models.TextField(
        null=True,
        blank=True,
        verbose_name='备注'
    )
    
    class Meta:
        verbose_name = '预警委托记录'
        verbose_name_plural = '预警委托记录'
        ordering = ['-delegated_at']
    
    def __str__(self):
        return f"预警{self.alert.id}委托-{self.delegator.name if self.delegator else '系统'}->{self.delegatee.name if self.delegatee else '未知'}"
    
    def accept_delegation(self, user):
        """
        接受委托
        """
        if self.status != 'pending':
            raise ValueError(f"委托状态不是待接受，当前状态：{self.get_status_display()}")
        
        if self.delegatee != user:
            raise ValueError("只有被委托人可以接受委托")
        
        self.status = 'accepted'
        self.accepted_at = timezone.now()
        self.save(update_fields=['status', 'accepted_at'])
        
        # 创建处理记录
        AlertProcessingRecord.objects.create(
            alert=self.alert,
            processor=user,
            processing_type='delegate',
            comment=f"接受来自{self.delegator.name if self.delegator else '系统'}的委托",
            delegated_to=user
        )
        
        # 添加为预警接收人
        from apps.alerts.models import AlertRecipient
        recipient, created = AlertRecipient.objects.get_or_create(
            alert=self.alert,
            user=user,
            defaults={'status': 'pending'}
        )
        
        return True
    
    def reject_delegation(self, user, reason=None):
        """
        拒绝委托
        """
        if self.status != 'pending':
            raise ValueError(f"委托状态不是待接受，当前状态：{self.get_status_display()}")
        
        if self.delegatee != user:
            raise ValueError("只有被委托人可以拒绝委托")
        
        self.status = 'rejected'
        self.notes = f"{self.notes}\n拒绝原因: {reason}" if reason else self.notes
        self.save(update_fields=['status', 'notes'])
        
        # 创建处理记录
        AlertProcessingRecord.objects.create(
            alert=self.alert,
            processor=user,
            processing_type='reject',
            comment=f"拒绝来自{self.delegator.name if self.delegator else '系统'}的委托{': ' + reason if reason else ''}",
        )
        
        return True


class AlertAction(BaseModel):
    """
    预警处理动作
    定义系统支持的标准预警处理动作，用于规范化预警处理流程
    """
    ACTION_TYPES = (
        ('system', '系统动作'),
        ('manual', '手动动作'),
        ('auto', '自动动作'),
    )
    
    # 基本信息
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name='动作名称'
    )
    
    code = models.CharField(
        max_length=50,
        unique=True,
        verbose_name='动作代码'
    )
    
    action_type = models.CharField(
        max_length=20,
        choices=ACTION_TYPES,
        default='manual',
        verbose_name='动作类型'
    )
    
    # 动作配置
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )
    
    requires_confirmation = models.BooleanField(
        default=False,
        verbose_name='是否需要确认'
    )
    
    # 动作描述
    description = models.TextField(
        null=True,
        blank=True,
        verbose_name='动作描述'
    )
    
    # 执行逻辑（JSON格式存储）
    action_config = models.JSONField(
        null=True,
        blank=True,
        default=dict,
        verbose_name='动作配置'
    )
    
    # 权限控制
    required_permissions = models.JSONField(
        null=True,
        blank=True,
        default=list,
        verbose_name='所需权限'
    )
    
    # 触发条件
    trigger_conditions = models.JSONField(
        null=True,
        blank=True,
        default=dict,
        verbose_name='触发条件'
    )
    
    class Meta:
        verbose_name = '预警处理动作'
        verbose_name_plural = '预警处理动作'
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name}({self.code})"
    
    def can_execute(self, user, alert):
        """
        检查用户是否可以执行该动作
        """
        # 检查动作是否启用
        if not self.is_active:
            return False, "该动作已停用"
        
        # 检查用户权限
        required_perms = self.required_permissions or []
        for perm in required_perms:
            if not user.has_perm(perm):
                return False, f"缺少权限: {perm}"
        
        # 检查触发条件
        conditions = self.trigger_conditions or {}
        
        # 检查预警状态条件
        if 'alert_status' in conditions:
            status_condition = conditions['alert_status']
            if alert.status.code not in status_condition:
                return False, f"预警状态不满足条件，当前状态: {alert.status.code}"
        
        # 检查预警级别条件
        if 'alert_level' in conditions:
            level_condition = conditions['alert_level']
            if alert.alert_level.level not in level_condition:
                return False, f"预警级别不满足条件，当前级别: {alert.alert_level.level}"
        
        # 检查用户角色条件
        if 'user_roles' in conditions:
            role_condition = conditions['user_roles']
            user_roles = [r.name for r in user.roles.all()]
            if not any(role in user_roles for role in role_condition):
                return False, f"用户角色不满足条件"
        
        return True, ""


def update_alert_processing_stats(alert):
    """
    更新预警处理统计信息
    
    Args:
        alert: 预警对象
    """
    try:
        # 获取或创建效率统计对象
        efficiency, created = AlertProcessingEfficiency.objects.get_or_create(alert=alert)
        
        # 更新处理次数
        efficiency.processing_count = AlertProcessingRecord.objects.filter(alert=alert).count()
        
        # 更新升级次数
        efficiency.escalated_count = AlertProcessingRecord.objects.filter(
            alert=alert,
            processing_type='escalate'
        ).count()
        
        # 更新委托次数
        efficiency.delegates_count = AlertProcessingRecord.objects.filter(
            alert=alert,
            processing_type='delegate'
        ).count()
        
        # 更新参与处理人
        processors = User.objects.filter(
            alert_processing_records__alert=alert
        ).distinct()
        efficiency.involved_processors.set(processors)
        
        # 确定主要处理人（处理次数最多的人）
        processor_counts = AlertProcessingRecord.objects.filter(
            alert=alert,
            processor__isnull=False
        ).values('processor').annotate(count=models.Count('id')).order_by('-count')
        
        if processor_counts:
            efficiency.primary_processor = User.objects.get(id=processor_counts[0]['processor'])
        
        # 计算响应时间
        if alert.status.code == 'acknowledged' or alert.status.code == 'resolved':
            if alert.acknowledged_at and alert.trigger_time:
                efficiency.time_to_acknowledge_seconds = int(
                    (alert.acknowledged_at - alert.trigger_time).total_seconds()
                )
        
        # 计算解决时间
        if alert.status.code == 'resolved':
            if alert.resolved_at and alert.trigger_time:
                efficiency.time_to_resolve_seconds = int(
                    (alert.resolved_at - alert.trigger_time).total_seconds()
                )
                efficiency.total_processing_time_seconds = efficiency.time_to_resolve_seconds
                efficiency.completed_at = alert.resolved_at
        
        # 计算效率评分
        efficiency.efficiency_rating = efficiency.calculate_efficiency_rating()
        
        # 确定效率状态
        efficiency.efficiency_status = efficiency.determine_efficiency_status()
        
        # 保存更新
        efficiency.save()
        
    except Exception as e:
        logger.error(f"更新预警处理统计失败: {str(e)}")
