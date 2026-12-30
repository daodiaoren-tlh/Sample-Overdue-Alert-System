from django.db import models
from core.models.base import BaseModel
from apps.accounts.models import User
from apps.alerts.models import Alert


class ProcessingRecord(BaseModel):
    """预警处理记录表"""
    # 处理状态枚举
    STATUS_CHOICES = (
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('reviewed', '已复核'),
        ('rejected', '已驳回'),
    )
    
    alert = models.ForeignKey(
        Alert, 
        related_name='processing_records',
        on_delete=models.CASCADE,
        verbose_name='关联预警'
    )
    processor = models.ForeignKey(
        User, 
        related_name='processed_records',
        on_delete=models.CASCADE,
        verbose_name='处理人'
    )
    status = models.CharField(
        max_length=20, 
        choices=STATUS_CHOICES, 
        default='processing',
        verbose_name='处理状态'
    )
    processing_time = models.DateTimeField(
        null=True, 
        blank=True,
        verbose_name='处理时间'
    )
    completion_time = models.DateTimeField(
        null=True, 
        blank=True,
        verbose_name='完成时间'
    )
    processing_notes = models.TextField(
        null=True, 
        blank=True,
        verbose_name='处理备注'
    )
    
    class Meta:
        verbose_name = '预警处理记录'
        verbose_name_plural = '预警处理记录'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.alert.sample.barcode} - {self.get_status_display()} - {self.processor.username}"


class ProcessingMeasure(BaseModel):
    """处理措施表"""
    name = models.CharField(
        max_length=100,
        verbose_name='措施名称'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )
    is_custom = models.BooleanField(
        default=False,
        verbose_name='是否自定义'
    )
    created_by = models.ForeignKey(
        User, 
        related_name='created_measures',
        on_delete=models.SET_NULL,
        null=True, 
        blank=True,
        verbose_name='创建人'
    )
    
    class Meta:
        verbose_name = '处理措施'
        verbose_name_plural = '处理措施'
        ordering = ['name']
    
    def __str__(self):
        return self.name


class DelayReason(BaseModel):
    """超时原因表"""
    name = models.CharField(
        max_length=100,
        verbose_name='原因名称'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )
    is_custom = models.BooleanField(
        default=False,
        verbose_name='是否自定义'
    )
    created_by = models.ForeignKey(
        User, 
        related_name='created_reasons',
        on_delete=models.SET_NULL,
        null=True, 
        blank=True,
        verbose_name='创建人'
    )
    
    class Meta:
        verbose_name = '超时原因'
        verbose_name_plural = '超时原因'
        ordering = ['name']
    
    def __str__(self):
        return self.name


class ProcessingDetail(BaseModel):
    """处理详情表"""
    processing_record = models.OneToOneField(
        ProcessingRecord,
        related_name='detail',
        on_delete=models.CASCADE,
        verbose_name='处理记录'
    )
    measure = models.ForeignKey(
        ProcessingMeasure,
        related_name='processing_details',
        on_delete=models.SET_NULL,
        null=True, 
        blank=True,
        verbose_name='处理措施'
    )
    custom_measure = models.CharField(
        max_length=200,
        null=True, 
        blank=True,
        verbose_name='自定义处理措施'
    )
    reason = models.ForeignKey(
        DelayReason,
        related_name='processing_details',
        on_delete=models.SET_NULL,
        null=True, 
        blank=True,
        verbose_name='超时原因'
    )
    custom_reason = models.CharField(
        max_length=200,
        null=True, 
        blank=True,
        verbose_name='自定义超时原因'
    )
    remediation_plan = models.TextField(
        null=True, 
        blank=True,
        verbose_name='整改计划'
    )
    
    class Meta:
        verbose_name = '处理详情'
        verbose_name_plural = '处理详情'
    
    def __str__(self):
        return f"处理详情 - {self.processing_record}"


class ReviewRecord(BaseModel):
    """复核记录表"""
    REVIEW_CHOICES = (
        ('approved', '已通过'),
        ('rejected', '已驳回'),
    )
    
    processing_record = models.OneToOneField(
        ProcessingRecord,
        related_name='review_record',
        on_delete=models.CASCADE,
        verbose_name='关联处理记录'
    )
    reviewer = models.ForeignKey(
        User,
        related_name='reviewed_records',
        on_delete=models.CASCADE,
        verbose_name='复核人'
    )
    review_status = models.CharField(
        max_length=20,
        choices=REVIEW_CHOICES,
        verbose_name='复核状态'
    )
    review_time = models.DateTimeField(
        auto_now_add=True,
        verbose_name='复核时间'
    )
    review_notes = models.TextField(
        null=True, 
        blank=True,
        verbose_name='复核备注'
    )
    rejection_reason = models.TextField(
        null=True, 
        blank=True,
        verbose_name='驳回原因'
    )
    
    class Meta:
        verbose_name = '复核记录'
        verbose_name_plural = '复核记录'
        ordering = ['-review_time']
    
    def __str__(self):
        return f"{self.processing_record.alert.sample.barcode} - {self.get_review_status_display()} - {self.reviewer.username}"


class ExceptionEscalation(BaseModel):
    """异常升级记录表"""
    ESCALATION_LEVELS = (
        ('level1', '一级升级'),
        ('level2', '二级升级'),
        ('level3', '三级升级'),
    )
    
    alert = models.ForeignKey(
        Alert,
        related_name='escalations',
        on_delete=models.CASCADE,
        verbose_name='关联预警'
    )
    escalation_level = models.CharField(
        max_length=20,
        choices=ESCALATION_LEVELS,
        verbose_name='升级级别'
    )
    escalated_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='升级时间'
    )
    escalated_by = models.CharField(
        max_length=50,
        default='system',
        verbose_name='升级触发方'
    )
    threshold_minutes = models.IntegerField(
        verbose_name='触发阈值(分钟)'
    )
    recipients = models.JSONField(
        default=list,
        verbose_name='升级接收人列表'
    )
    is_resolved = models.BooleanField(
        default=False,
        verbose_name='是否已解决'
    )
    resolved_at = models.DateTimeField(
        null=True, 
        blank=True,
        verbose_name='解决时间'
    )
    
    class Meta:
        verbose_name = '异常升级记录'
        verbose_name_plural = '异常升级记录'
        ordering = ['-escalated_at']
    
    def __str__(self):
        return f"{self.alert.sample.barcode} - {self.get_escalation_level_display()} - {self.escalated_at}"
