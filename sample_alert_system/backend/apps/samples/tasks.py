from django.utils import timezone
from datetime import timedelta
from django.conf import settings
import logging

from apps.samples.models import Sample
from apps.rules.models import TimeoutRule, AlertTriggerNode
from apps.alerts.models import Alert, AlertLevel
from apps.accounts.models import User

logger = logging.getLogger(__name__)


def check_samples_timeout():
    """
    检查标本是否超时或即将超时
    这个函数应该被定时任务调用，检查所有未完成的标本
    """
    logger.info("开始检查标本超时状态")
    
    # 获取所有待检验和检验中的标本
    pending_samples = Sample.objects.filter(
        status__in=['pending', 'processing'],
        is_deleted=False
    ).select_related('sample_type').prefetch_related('test_items__test_item')
    
    checked_count = 0
    alert_created_count = 0
    
    for sample in pending_samples:
        try:
            # 获取适用的超时规则
            timeout_minutes = get_applicable_timeout_rule(sample)
            if not timeout_minutes:
                continue
            
            # 计算已等待时间和剩余时间
            current_time = timezone.now()
            received_time = sample.received_time
            if not received_time:
                continue
            
            elapsed_minutes = (current_time - received_time).total_seconds() / 60
            remaining_minutes = timeout_minutes - elapsed_minutes
            
            # 更新标本超时状态
            is_timeout = remaining_minutes < 0
            sample.is_timeout = is_timeout
            sample.remaining_time = max(0, int(remaining_minutes))
            sample.save(update_fields=['is_timeout', 'remaining_time'])
            
            # 处理预警触发
            if is_timeout or should_trigger_alert(remaining_minutes, sample):
                created = create_or_update_alert(sample, remaining_minutes)
                if created:
                    alert_created_count += 1
            
            checked_count += 1
            
        except Exception as e:
            logger.error(f"检查标本 {sample.barcode} 超时状态时出错: {str(e)}")
    
    logger.info(f"标本超时检查完成，检查了 {checked_count} 个标本，创建了 {alert_created_count} 个预警")
    return {
        'checked_count': checked_count,
        'alert_created_count': alert_created_count
    }


def get_applicable_timeout_rule(sample):
    """
    获取适用于标本的超时规则
    按照优先级返回最严格的规则（超时时间最短的）
    """
    applicable_rules = []
    
    # 获取该标本类型的所有活跃规则
    rules = TimeoutRule.objects.filter(
        sample_type=sample.sample_type,
        is_active=True,
        is_deleted=False
    )
    
    # 如果有针对特定检验项目的规则
    for test_item in sample.test_items.all():
        item_rules = rules.filter(test_item=test_item.test_item)
        applicable_rules.extend(item_rules)
    
    # 如果没有找到特定检验项目的规则，使用通用规则
    if not applicable_rules:
        general_rules = rules.filter(test_item__isnull=True)
        applicable_rules.extend(general_rules)
    
    # 如果找到规则，返回最严格的（超时时间最短的）
    if applicable_rules:
        # 按照超时时间排序，返回最短的
        applicable_rules.sort(key=lambda r: r.timeout_minutes)
        return applicable_rules[0].timeout_minutes
    
    # 如果没有找到规则，返回系统默认值
    return getattr(settings, 'DEFAULT_TIMEOUT_MINUTES', 180)  # 默认3小时


def should_trigger_alert(remaining_minutes, sample):
    """
    判断是否应该触发预警
    检查剩余时间是否到达预警触发节点
    """
    # 如果已经超时，不需要再触发预警节点
    if remaining_minutes < 0:
        return False
    
    # 获取适用的触发节点
    trigger_nodes = get_alert_trigger_nodes(sample)
    
    # 检查剩余时间是否接近任何触发节点
    for node_minutes in trigger_nodes:
        # 如果剩余时间在触发节点的前后1分钟内
        if abs(remaining_minutes - node_minutes) <= 1:
            # 检查是否已经为该节点创建过预警
            if not Alert.objects.filter(
                sample=sample,
                alert_type='warning',
                is_deleted=False,
                trigger_minutes=node_minutes
            ).exists():
                return True
    
    return False


def get_alert_trigger_nodes(sample):
    """
    获取适用于标本的预警触发节点
    """
    # 获取标本类型的触发节点
    nodes = AlertTriggerNode.objects.filter(
        sample_type=sample.sample_type,
        is_active=True
    ).values_list('trigger_minutes', flat=True)
    
    # 如果没有特定节点，使用系统默认节点
    if not nodes:
        # 默认的预警触发节点：超时前30分钟、超时前15分钟
        return [30, 15]
    
    return list(nodes)


def create_or_update_alert(sample, remaining_minutes):
    """
    创建或更新预警记录
    """
    try:
        current_time = timezone.now()
        is_timeout = remaining_minutes < 0
        
        # 确定预警级别
        if is_timeout:
            # 已超时的预警级别
            alert_level = AlertLevel.objects.get_or_create(name='严重', level=1)[0]
            alert_type = 'timeout'
            timeout_minutes = int(-remaining_minutes)
            trigger_minutes = 0
        else:
            # 即将超时的预警级别
            alert_level = AlertLevel.objects.get_or_create(name='警告', level=2)[0]
            alert_type = 'warning'
            trigger_minutes = int(remaining_minutes)
            timeout_minutes = 0
        
        # 检查是否已经存在未处理的相同类型预警
        existing_alert = Alert.objects.filter(
            sample=sample,
            alert_type=alert_type,
            status='pending',
            is_deleted=False
        ).first()
        
        if existing_alert:
            # 更新现有预警
            existing_alert.updated_at = current_time
            existing_alert.trigger_minutes = trigger_minutes
            existing_alert.timeout_minutes = timeout_minutes
            existing_alert.save(update_fields=['updated_at', 'trigger_minutes', 'timeout_minutes'])
            return False  # 没有创建新预警
        else:
            # 创建新预警
            alert = Alert.objects.create(
                sample=sample,
                alert_level=alert_level,
                alert_type=alert_type,
                status='pending',
                trigger_time=current_time,
                trigger_minutes=trigger_minutes,
                timeout_minutes=timeout_minutes,
                description=generate_alert_description(sample, remaining_minutes)
            )
            
            # 确定预警接收人
            assign_alert_recipients(alert)
            
            return True  # 创建了新预警
            
    except Exception as e:
        logger.error(f"为标本 {sample.barcode} 创建预警时出错: {str(e)}")
        return False


def generate_alert_description(sample, remaining_minutes):
    """
    生成预警描述信息
    """
    if remaining_minutes < 0:
        # 已超时
        return f"标本 {sample.barcode} 已超时 {int(-remaining_minutes)} 分钟，请及时处理！"
    else:
        # 即将超时
        return f"标本 {sample.barcode} 将在 {int(remaining_minutes)} 分钟后超时，请尽快处理！"


def assign_alert_recipients(alert):
    """
    为预警分配接收人
    根据规则和标本信息确定应该接收预警的用户
    """
    from apps.alerts.models import AlertRecipient
    
    try:
        recipients = []
        sample = alert.sample
        
        # 获取负责该标本的检验技师
        if sample.operator and sample.operator.has_role('technician'):
            recipients.append(sample.operator)
        
        # 获取标本类型相关的科室主任
        from apps.accounts.models import Department
        dept_users = User.objects.filter(
            department__isnull=False,
            roles__name='director'
        )
        recipients.extend(dept_users)
        
        # 去重
        recipients = list(set(recipients))
        
        # 创建预警接收人记录
        for user in recipients:
            AlertRecipient.objects.create(
                alert=alert,
                user=user,
                status='pending'
            )
        
        # 如果超时超过2小时，升级为紧急预警，通知系统管理员
        if alert.is_timeout and alert.timeout_minutes > 120:
            admin_users = User.objects.filter(roles__name='admin')
            for admin in admin_users:
                AlertRecipient.objects.create(
                    alert=alert,
                    user=admin,
                    status='pending',
                    is_escalated=True
                )
                
    except Exception as e:
        logger.error(f"为预警 {alert.id} 分配接收人时出错: {str(e)}")


def update_sample_statistics():
    """
    更新标本统计数据
    用于生成统计报表
    """
    from apps.statistics.models import SampleStatistics
    
    yesterday = (timezone.now() - timedelta(days=1)).date()
    
    try:
        # 统计昨日数据
        stats_data = Sample.objects.filter(
            received_time__date=yesterday,
            is_deleted=False
        ).values(
            'sample_type',
            'test_items__test_item',
            'department'
        ).annotate(
            total_received=models.Count('id'),
            completed_samples=models.Count(
                models.Case(
                    models.When(status='completed', then=1),
                    output_field=models.IntegerField(),
                    default=0
                )
            ),
            timeout_samples=models.Count(
                models.Case(
                    models.When(is_timeout=True, then=1),
                    output_field=models.IntegerField(),
                    default=0
                )
            )
        )
        
        # 保存统计数据
        for stat in stats_data:
            SampleStatistics.objects.update_or_create(
                date=yesterday,
                sample_type_id=stat.get('sample_type'),
                test_item_id=stat.get('test_items__test_item'),
                department_id=stat.get('department'),
                defaults={
                    'total_received': stat['total_received'],
                    'completed_samples': stat['completed_samples'],
                    'timeout_samples': stat['timeout_samples'],
                    # 平均处理时长需要额外计算
                    'avg_processing_time': 0  # 简化处理，实际应计算
                }
            )
            
        logger.info(f"成功更新 {yesterday} 的标本统计数据")
        
    except Exception as e:
        logger.error(f"更新标本统计数据时出错: {str(e)}")


def clean_old_data():
    """
    清理历史数据
    根据系统配置保留必要的历史记录
    """
    retention_days = getattr(settings, 'DATA_RETENTION_DAYS', 90)
    cutoff_date = timezone.now() - timedelta(days=retention_days)
    
    try:
        # 软删除过期的标本记录（已完成且超过保留期）
        old_samples = Sample.objects.filter(
            status='completed',
            completed_at__lt=cutoff_date,
            is_deleted=False
        )
        old_samples_count = old_samples.update(is_deleted=True, deleted_at=timezone.now())
        
        logger.info(f"已清理 {old_samples_count} 条过期标本记录")
        
    except Exception as e:
        logger.error(f"清理历史数据时出错: {str(e)}")

# 添加缺失的导入
from django.db.models import Count, Case, When, IntegerField, Q
