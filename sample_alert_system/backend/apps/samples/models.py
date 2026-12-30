"""标本管理相关模型"""
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings
from core.models import BaseModel


class SampleType(BaseModel):
    """标本类型表"""
    TYPE_CHOICES = (
        ('routine', _('常规')),
        ('emergency', _('急诊')),
        ('special', _('特殊')),
    )
    
    name = models.CharField(max_length=50, unique=True, verbose_name='类型名称')
    code = models.CharField(max_length=20, unique=True, verbose_name='类型代码')
    type_category = models.CharField(max_length=20, choices=TYPE_CHOICES, default='routine', verbose_name='类型分类')
    description = models.CharField(max_length=255, null=True, blank=True, verbose_name='描述')
    
    class Meta:
        verbose_name = _('标本类型')
        verbose_name_plural = _('标本类型管理')
        ordering = ['code']
    
    def __str__(self):
        return f"{self.name}({self.code})"


class TestItem(BaseModel):
    """检验项目表"""
    CATEGORY_CHOICES = (
        ('biochemical', _('生化')),
        ('immune', _('免疫')),
        ('microbiology', _('微生物')),
        ('hematology', _('血液')),
        ('urine', _('尿液')),
        ('other', _('其他')),
    )
    
    name = models.CharField(max_length=100, unique=True, verbose_name='项目名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='项目代码')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, verbose_name='项目类别')
    default_timeout = models.IntegerField(default=240, verbose_name='默认超时时间(分钟)')
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='单价')
    description = models.CharField(max_length=255, null=True, blank=True, verbose_name='项目描述')
    
    class Meta:
        verbose_name = _('检验项目')
        verbose_name_plural = _('检验项目管理')
        ordering = ['code']
    
    def __str__(self):
        return f"{self.name}({self.code})"


class Sample(BaseModel):
    """标本信息表"""
    STATUS_CHOICES = (
        ('pending', _('待检验')),
        ('testing', _('检验中')),
        ('completed', _('已完成')),
        ('cancelled', _('已取消')),
        ('abnormal', _('异常')),
    )
    
    # 基础信息
    barcode = models.CharField(max_length=50, unique=True, verbose_name='标本条码', db_index=True)
    patient_id = models.CharField(max_length=50, verbose_name='患者ID')
    patient_name = models.CharField(max_length=100, verbose_name='患者姓名')
    patient_gender = models.CharField(max_length=10, null=True, blank=True, verbose_name='性别')
    patient_age = models.IntegerField(null=True, blank=True, verbose_name='年龄')
    
    # 标本信息
    sample_type = models.ForeignKey(
        SampleType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='samples',
        verbose_name='标本类型'
    )
    test_items = models.ManyToManyField(
        TestItem,
        through='SampleTestItem',
        related_name='samples',
        verbose_name='检验项目'
    )
    
    # 时间信息
    collection_time = models.DateTimeField(verbose_name='采集时间')
    receive_time = models.DateTimeField(verbose_name='接收时间', db_index=True)
    start_test_time = models.DateTimeField(null=True, blank=True, verbose_name='开始检验时间')
    complete_time = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    
    # 状态信息
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='标本状态', db_index=True)
    priority = models.IntegerField(default=0, verbose_name='优先级', help_text='数字越小优先级越高')
    
    # 来源信息
    source_dept = models.CharField(max_length=100, null=True, blank=True, verbose_name='来源科室')
    bed_number = models.CharField(max_length=20, null=True, blank=True, verbose_name='床号')
    
    # 操作信息
    collector = models.CharField(max_length=100, null=True, blank=True, verbose_name='采集人')
    receiver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='received_samples',
        verbose_name='接收人'
    )
    tester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tested_samples',
        verbose_name='检验人'
    )
    
    # 备注信息
    sample_desc = models.CharField(max_length=255, null=True, blank=True, verbose_name='标本描述')
    notes = models.TextField(null=True, blank=True, verbose_name='备注')
    
    # LIS系统关联信息
    lis_order_id = models.CharField(max_length=100, null=True, blank=True, verbose_name='LIS订单ID')
    lis_sync_status = models.BooleanField(default=False, verbose_name='LIS同步状态')
    
    class Meta:
        verbose_name = _('标本')
        verbose_name_plural = _('标本管理')
        ordering = ['-receive_time', '-priority']
        indexes = [
            models.Index(fields=['barcode']),
            models.Index(fields=['status', 'receive_time']),
        ]
    
    def __str__(self):
        return f"{self.barcode} - {self.patient_name}"
    
    @property
    def is_timeout(self):
        """判断标本是否已超时"""
        # 已完成或已取消的标本不参与超时判断
        if self.status in ['completed', 'cancelled']:
            return False
        
        # 计算已等待时间
        from django.utils import timezone
        current_time = timezone.now()
        wait_minutes = (current_time - self.receive_time).total_seconds() / 60
        
        # 获取关联的检验项目及其超时规则
        sample_test_items = self.sample_test_items.select_related('test_item')
        for sti in sample_test_items:
            # 如果有自定义超时时间，使用自定义时间
            timeout_minutes = sti.custom_timeout or sti.test_item.default_timeout
            if wait_minutes > timeout_minutes:
                return True
        
        return False
    
    @property
    def time_remaining(self):
        """计算距离超时的剩余时间（分钟），负数表示已超时"""
        if self.status in ['completed', 'cancelled']:
            return None
        
        from django.utils import timezone
        current_time = timezone.now()
        wait_minutes = (current_time - self.receive_time).total_seconds() / 60
        
        # 获取最短的超时时间
        min_timeout = None
        sample_test_items = self.sample_test_items.select_related('test_item')
        for sti in sample_test_items:
            timeout_minutes = sti.custom_timeout or sti.test_item.default_timeout
            if min_timeout is None or timeout_minutes < min_timeout:
                min_timeout = timeout_minutes
        
        if min_timeout is not None:
            return min_timeout - wait_minutes
        return None


class SampleTestItem(BaseModel):
    """标本-检验项目关联表"""
    sample = models.ForeignKey(
        Sample,
        on_delete=models.CASCADE,
        related_name='sample_test_items',
        verbose_name='标本'
    )
    test_item = models.ForeignKey(
        TestItem,
        on_delete=models.CASCADE,
        related_name='sample_test_items',
        verbose_name='检验项目'
    )
    custom_timeout = models.IntegerField(null=True, blank=True, verbose_name='自定义超时时间(分钟)')
    test_result = models.CharField(max_length=255, null=True, blank=True, verbose_name='检验结果')
    result_unit = models.CharField(max_length=20, null=True, blank=True, verbose_name='结果单位')
    reference_range = models.CharField(max_length=100, null=True, blank=True, verbose_name='参考范围')
    result_status = models.CharField(max_length=20, null=True, blank=True, verbose_name='结果状态')
    
    class Meta:
        verbose_name = _('标本检验项目')
        verbose_name_plural = _('标本检验项目管理')
        unique_together = ('sample', 'test_item')  # 确保每个标本的每个检验项目唯一
    
    def __str__(self):
        return f"{self.sample.barcode} - {self.test_item.name}"


class SampleBatch(BaseModel):
    """标本批次表"""
    batch_number = models.CharField(max_length=50, unique=True, verbose_name='批次号')
    samples = models.ManyToManyField(Sample, related_name='batches', verbose_name='包含标本')
    total_count = models.IntegerField(default=0, verbose_name='标本总数')
    status = models.CharField(max_length=20, default='created', verbose_name='批次状态')
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sample_batches',
        verbose_name='操作人'
    )
    
    class Meta:
        verbose_name = _('标本批次')
        verbose_name_plural = _('标本批次管理')
        ordering = ['-created_at']
    
    def __str__(self):
        return self.batch_number