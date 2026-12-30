"""超时规则配置相关模型"""
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings
from core.models import BaseModel
from apps.samples.models import SampleType, TestItem


class TimeoutRule(BaseModel):
    """超时规则表"""
    # 规则基础信息
    name = models.CharField(max_length=100, verbose_name='规则名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='规则代码')
    
    # 规则触发条件
    sample_type = models.ForeignKey(
        SampleType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='timeout_rules',
        verbose_name='标本类型'
    )
    test_item = models.ForeignKey(
        TestItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='timeout_rules',
        verbose_name='检验项目'
    )
    
    # 超时配置
    timeout_value = models.IntegerField(verbose_name='超时阈值')
    timeout_unit = models.CharField(
        max_length=10,
        choices=[('minute', _('分钟')), ('hour', _('小时'))],
        default='minute',
        verbose_name='超时单位'
    )
    
    # 预警节点
    alert_trigger_nodes = models.ManyToManyField(
        'AlertTriggerNode',
        related_name='timeout_rules',
        verbose_name='预警触发节点'
    )
    
    # 接收人配置
    recipients = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='received_rules',
        verbose_name='预警接收人'
    )
    
    # 规则状态
    is_active = models.BooleanField(default=True, verbose_name='是否启用', db_index=True)
    priority = models.IntegerField(default=0, verbose_name='优先级', help_text='数字越小优先级越高')
    
    # 规则说明
    description = models.CharField(max_length=255, null=True, blank=True, verbose_name='规则说明')
    
    class Meta:
        verbose_name = _('超时规则')
        verbose_name_plural = _('超时规则管理')
        ordering = ['-priority', '-created_at']
        indexes = [
            models.Index(fields=['is_active']),
            models.Index(fields=['sample_type', 'test_item']),
        ]
    
    def __str__(self):
        return f"{self.name} - {self.get_timeout_display()}"
    
    def get_timeout_display(self):
        """获取超时时间的显示文本"""
        unit_text = self.get_timeout_unit_display()
        return f"{self.timeout_value}{unit_text}"
    
    def get_timeout_minutes(self):
        """将超时时间转换为分钟"""
        if self.timeout_unit == 'hour':
            return self.timeout_value * 60
        return self.timeout_value
    
    def save(self, *args, **kwargs):
        """保存规则时记录版本历史"""
        # 如果是更新操作，先保存历史版本
        if self.pk:
            old_rule = TimeoutRule.objects.get(pk=self.pk)
            # 检查是否有实质性的修改
            if (old_rule.name != self.name or 
                old_rule.code != self.code or
                old_rule.sample_type != self.sample_type or
                old_rule.test_item != self.test_item or
                old_rule.timeout_value != self.timeout_value or
                old_rule.timeout_unit != self.timeout_unit or
                old_rule.is_active != self.is_active or
                old_rule.priority != self.priority):
                
                # 保存历史版本
                TimeoutRuleHistory.objects.create(
                    rule=self,
                    name=old_rule.name,
                    code=old_rule.code,
                    sample_type=old_rule.sample_type,
                    test_item=old_rule.test_item,
                    timeout_value=old_rule.timeout_value,
                    timeout_unit=old_rule.timeout_unit,
                    is_active=old_rule.is_active,
                    priority=old_rule.priority,
                    description=old_rule.description,
                    created_by=self.updated_by
                )
        
        super().save(*args, **kwargs)
    
    @classmethod
    def get_applicable_rules(cls, sample_type=None, test_item=None):
        """获取适用于特定标本类型和检验项目的规则"""
        # 获取所有激活的规则
        rules = cls.objects.filter(is_active=True)
        
        # 筛选适用于给定标本类型和检验项目的规则
        applicable_rules = []
        
        for rule in rules:
            # 规则匹配逻辑：
            # 1. 如果规则指定了标本类型，则必须匹配
            # 2. 如果规则指定了检验项目，则必须匹配
            # 3. 如果规则没有指定标本类型和检验项目，则适用于所有情况
            
            type_match = (rule.sample_type is None) or (rule.sample_type == sample_type)
            item_match = (rule.test_item is None) or (rule.test_item == test_item)
            
            if type_match and item_match:
                applicable_rules.append(rule)
        
        # 按优先级排序（优先级数字越小越优先）
        applicable_rules.sort(key=lambda r: r.priority)
        
        return applicable_rules


class AlertTriggerNode(BaseModel):
    """预警触发节点配置表"""
    NODE_TYPE_CHOICES = (
        ('before_timeout', _('超时前')),
        ('on_timeout', _('超时即时')),
    )
    
    name = models.CharField(max_length=50, unique=True, verbose_name='节点名称')
    node_type = models.CharField(max_length=20, choices=NODE_TYPE_CHOICES, verbose_name='节点类型')
    time_value = models.IntegerField(null=True, blank=True, verbose_name='时间值')
    time_unit = models.CharField(
        max_length=10,
        choices=[('minute', _('分钟')), ('hour', _('小时'))],
        default='minute',
        verbose_name='时间单位'
    )
    description = models.CharField(max_length=255, null=True, blank=True, verbose_name='节点描述')
    
    class Meta:
        verbose_name = _('预警触发节点')
        verbose_name_plural = _('预警触发节点管理')
        ordering = ['created_at']
    
    def __str__(self):
        if self.node_type == 'on_timeout':
            return _('超时即时')
        else:
            unit_text = self.get_time_unit_display()
            return f"{_('超时前')}{self.time_value}{unit_text}"
    
    def get_trigger_minutes(self):
        """获取触发时间（相对于超时时间的分钟数）"""
        if self.node_type == 'on_timeout':
            return 0
        
        # 超时前的时间（负数表示）
        if self.time_unit == 'hour':
            return -self.time_value * 60
        return -self.time_value


class TimeoutRuleHistory(BaseModel):
    """规则版本历史表"""
    rule = models.ForeignKey(
        TimeoutRule,
        on_delete=models.CASCADE,
        related_name='histories',
        verbose_name='关联规则'
    )
    # 记录历史版本的字段（与TimeoutRule对应）
    name = models.CharField(max_length=100, verbose_name='规则名称')
    code = models.CharField(max_length=50, verbose_name='规则代码')
    sample_type = models.ForeignKey(
        SampleType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='标本类型'
    )
    test_item = models.ForeignKey(
        TestItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='检验项目'
    )
    timeout_value = models.IntegerField(verbose_name='超时阈值')
    timeout_unit = models.CharField(
        max_length=10,
        choices=[('minute', _('分钟')), ('hour', _('小时'))],
        verbose_name='超时单位'
    )
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    priority = models.IntegerField(default=0, verbose_name='优先级')
    description = models.CharField(max_length=255, null=True, blank=True, verbose_name='规则说明')
    
    # 版本信息
    version = models.CharField(max_length=20, verbose_name='版本号')
    
    class Meta:
        verbose_name = _('规则版本历史')
        verbose_name_plural = _('规则版本历史管理')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['rule', '-created_at']),
        ]
    
    def __str__(self):
        return f"{self.rule.name} - {self.version} - {self.created_at.strftime('%Y-%m-%d %H:%M:%S')}"
    
    def save(self, *args, **kwargs):
        """保存时自动生成版本号"""
        if not self.version:
            # 生成版本号：年月日时分秒
            self.version = self.created_at.strftime('%Y%m%d%H%M%S')
        super().save(*args, **kwargs)


class RuleGroup(BaseModel):
    """规则分组表"""
    name = models.CharField(max_length=100, unique=True, verbose_name='分组名称')
    description = models.CharField(max_length=255, null=True, blank=True, verbose_name='分组描述')
    rules = models.ManyToManyField(TimeoutRule, related_name='groups', verbose_name='包含规则')
    
    class Meta:
        verbose_name = _('规则分组')
        verbose_name_plural = _('规则分组管理')
        ordering = ['name']
    
    def __str__(self):
        return self.name