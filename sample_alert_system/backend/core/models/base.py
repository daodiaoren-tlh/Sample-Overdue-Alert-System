"""基础模型类 - 所有模型的基类"""
from django.db import models
from django.utils import timezone
from django.conf import settings
from django.db.models import signals
from django.dispatch import receiver


class BaseModel(models.Model):
    """基础模型类，包含通用字段"""
    # 基础字段
    id = models.BigAutoField(primary_key=True, verbose_name='ID')
    
    # 时间戳字段
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间', db_index=True)
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    # 软删除标志
    is_deleted = models.BooleanField(default=False, verbose_name='是否删除', db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True, verbose_name='删除时间')
    
    # 操作人信息
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_created',
        verbose_name='创建人'
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_updated',
        verbose_name='更新人'
    )
    
    # 备注
    remark = models.CharField(max_length=255, null=True, blank=True, verbose_name='备注')
    
    class Meta:
        abstract = True  # 抽象类，不会创建实际的数据库表
        ordering = ['-created_at']  # 默认按创建时间降序排列
        get_latest_by = 'created_at'  # 获取最新记录的字段
    
    def __str__(self):
        """返回对象的字符串表示，子类应该覆盖此方法"""
        return f"{self.__class__.__name__}({self.id})"
    
    def delete(self, using=None, keep_parents=False, soft_delete=True):
        """自定义删除方法，默认执行软删除"""
        if soft_delete:
            # 软删除 - 仅标记为删除
            self.is_deleted = True
            self.deleted_at = timezone.now()
            self.save(update_fields=['is_deleted', 'deleted_at'])
        else:
            # 硬删除 - 从数据库中删除
            super().delete(using=using, keep_parents=keep_parents)
    
    @classmethod
    def all_objects(cls):
        """获取所有对象，包括已删除的"""
        return cls.all_with_deleted()
    
    @classmethod
    def all_with_deleted(cls):
        """获取所有对象，包括已删除的"""
        return super().objects.all()
    
    @classmethod
    def get_queryset(cls):
        """默认查询集，排除已删除的对象"""
        return super().objects.filter(is_deleted=False)
    
    objects = get_queryset()  # 覆盖默认的objects管理器


@receiver(signals.pre_save, sender=BaseModel)
def set_update_user(sender, instance, **kwargs):
    """在保存模型前设置更新用户"""
    # 注意：在Django REST Framework中，需要在视图中设置current_user属性
    # 这里简化处理，实际项目中需要更完善的用户上下文管理
    pass