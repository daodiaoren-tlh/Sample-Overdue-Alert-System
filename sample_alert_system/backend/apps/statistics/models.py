from django.db import models
from core.models.base import BaseModel
from apps.accounts.models import User, Department
from apps.samples.models import SampleType, TestItem
from apps.processing.models import DelayReason


class StatisticsDimension(BaseModel):
    """统计维度配置表"""
    DIMENSION_CHOICES = (
        ('time', '时间维度'),
        ('test_item', '检验项目'),
        ('responsible_person', '责任人'),
        ('delay_reason', '超时原因'),
        ('sample_type', '标本类型'),
        ('department', '科室'),
    )
    
    name = models.CharField(
        max_length=50,
        verbose_name='维度名称'
    )
    dimension_type = models.CharField(
        max_length=50,
        choices=DIMENSION_CHOICES,
        verbose_name='维度类型'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )
    display_order = models.IntegerField(
        default=0,
        verbose_name='显示顺序'
    )
    
    class Meta:
        verbose_name = '统计维度'
        verbose_name_plural = '统计维度'
        ordering = ['display_order']
    
    def __str__(self):
        return self.name


class TimeRange(BaseModel):
    """时间范围配置表"""
    RANGE_TYPES = (
        ('today', '今日'),
        ('yesterday', '昨日'),
        ('this_week', '本周'),
        ('last_week', '上周'),
        ('this_month', '本月'),
        ('last_month', '上月'),
        ('custom', '自定义'),
    )
    
    name = models.CharField(
        max_length=50,
        verbose_name='范围名称'
    )
    range_type = models.CharField(
        max_length=20,
        choices=RANGE_TYPES,
        verbose_name='范围类型'
    )
    days_offset = models.IntegerField(
        null=True, 
        blank=True,
        verbose_name='天数偏移量'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )
    display_order = models.IntegerField(
        default=0,
        verbose_name='显示顺序'
    )
    
    class Meta:
        verbose_name = '时间范围'
        verbose_name_plural = '时间范围'
        ordering = ['display_order']
    
    def __str__(self):
        return self.name


class StatisticalReport(BaseModel):
    """统计报表记录表"""
    REPORT_TYPES = (
        ('daily', '日报'),
        ('weekly', '周报'),
        ('monthly', '月报'),
        ('custom', '自定义'),
    )
    
    title = models.CharField(
        max_length=200,
        verbose_name='报表标题'
    )
    report_type = models.CharField(
        max_length=20,
        choices=REPORT_TYPES,
        verbose_name='报表类型'
    )
    dimension = models.ForeignKey(
        StatisticsDimension,
        related_name='reports',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='统计维度'
    )
    time_range = models.ForeignKey(
        TimeRange,
        related_name='reports',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='时间范围'
    )
    custom_start_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='自定义开始时间'
    )
    custom_end_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='自定义结束时间'
    )
    generated_by = models.ForeignKey(
        User,
        related_name='generated_reports',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='生成人'
    )
    total_samples = models.IntegerField(
        default=0,
        verbose_name='标本总数'
    )
    timeout_samples = models.IntegerField(
        default=0,
        verbose_name='超时标本数'
    )
    timeout_rate = models.FloatField(
        default=0.0,
        verbose_name='超时率'
    )
    avg_processing_time = models.FloatField(
        default=0.0,
        verbose_name='平均处理时长(分钟)'
    )
    data_json = models.JSONField(
        default=dict,
        verbose_name='统计数据JSON'
    )
    export_file_path = models.CharField(
        max_length=500,
        null=True,
        blank=True,
        verbose_name='导出文件路径'
    )
    export_file_name = models.CharField(
        max_length=200,
        null=True,
        blank=True,
        verbose_name='导出文件名'
    )
    is_completed = models.BooleanField(
        default=False,
        verbose_name='是否生成完成'
    )
    
    class Meta:
        verbose_name = '统计报表'
        verbose_name_plural = '统计报表'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title


class ChartType(BaseModel):
    """图表类型配置表"""
    CHART_TYPES = (
        ('bar', '柱状图'),
        ('line', '折线图'),
        ('pie', '饼图'),
        ('doughnut', '环形图'),
        ('radar', '雷达图'),
        ('scatter', '散点图'),
        ('heatmap', '热力图'),
    )
    
    name = models.CharField(
        max_length=50,
        verbose_name='图表名称'
    )
    chart_type = models.CharField(
        max_length=20,
        choices=CHART_TYPES,
        verbose_name='图表类型'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='是否启用'
    )
    
    class Meta:
        verbose_name = '图表类型'
        verbose_name_plural = '图表类型'
    
    def __str__(self):
        return self.name


class SampleStatistics(BaseModel):
    """标本统计数据记录表（用于快速查询）"""
    date = models.DateField(
        verbose_name='统计日期'
    )
    department = models.ForeignKey(
        Department,
        related_name='sample_statistics',
        on_delete=models.SET_NULL,
        null=True,
        verbose_name='科室'
    )
    sample_type = models.ForeignKey(
        SampleType,
        related_name='sample_statistics',
        on_delete=models.SET_NULL,
        null=True,
        verbose_name='标本类型'
    )
    test_item = models.ForeignKey(
        TestItem,
        related_name='sample_statistics',
        on_delete=models.SET_NULL,
        null=True,
        verbose_name='检验项目'
    )
    total_received = models.IntegerField(
        default=0,
        verbose_name='接收标本数'
    )
    completed_samples = models.IntegerField(
        default=0,
        verbose_name='已完成标本数'
    )
    timeout_samples = models.IntegerField(
        default=0,
        verbose_name='超时标本数'
    )
    avg_processing_time = models.FloatField(
        default=0.0,
        verbose_name='平均处理时长(分钟)'
    )
    
    class Meta:
        verbose_name = '标本统计数据'
        verbose_name_plural = '标本统计数据'
        unique_together = ['date', 'department', 'sample_type', 'test_item']
        ordering = ['-date']
    
    def __str__(self):
        return f"{self.date} - {self.department} - {self.test_item}"


class DepartmentStatistics(BaseModel):
    """科室统计汇总表"""
    date = models.DateField(
        verbose_name='统计日期'
    )
    department = models.ForeignKey(
        Department,
        related_name='department_statistics',
        on_delete=models.CASCADE,
        verbose_name='科室'
    )
    total_samples = models.IntegerField(
        default=0,
        verbose_name='标本总数'
    )
    timeout_samples = models.IntegerField(
        default=0,
        verbose_name='超时标本数'
    )
    timeout_rate = models.FloatField(
        default=0.0,
        verbose_name='超时率'
    )
    avg_processing_time = models.FloatField(
        default=0.0,
        verbose_name='平均处理时长(分钟)'
    )
    top_timeout_items = models.JSONField(
        default=list,
        verbose_name='超时最多的检验项目'
    )
    
    class Meta:
        verbose_name = '科室统计汇总'
        verbose_name_plural = '科室统计汇总'
        unique_together = ['date', 'department']
        ordering = ['-date']
    
    def __str__(self):
        return f"{self.date} - {self.department.name}"


class ReasonStatistics(BaseModel):
    """超时原因统计"""
    date = models.DateField(
        verbose_name='统计日期'
    )
    reason = models.ForeignKey(
        DelayReason,
        related_name='reason_statistics',
        on_delete=models.CASCADE,
        verbose_name='超时原因'
    )
    count = models.IntegerField(
        default=0,
        verbose_name='出现次数'
    )
    percentage = models.FloatField(
        default=0.0,
        verbose_name='占比'
    )
    department = models.ForeignKey(
        Department,
        related_name='reason_statistics',
        on_delete=models.SET_NULL,
        null=True,
        verbose_name='科室'
    )
    
    class Meta:
        verbose_name = '超时原因统计'
        verbose_name_plural = '超时原因统计'
        unique_together = ['date', 'reason', 'department']
        ordering = ['-date', '-count']
    
    def __str__(self):
        return f"{self.date} - {self.reason.name} - {self.count}"
