import logging
from datetime import datetime, timedelta
from django.db import transaction
from django.contrib.auth import get_user_model
from apps.alerts.models import Alert, AlertStatus
from apps.alerts.processing_models import (
    AlertProcessingRecord,
    AlertProcessingEfficiency,
    AlertDelegation,
    AlertAction,
    update_alert_processing_stats
)
from apps.samples.models import Sample
from apps.notifications.utils import send_notification
from .tasks import push_alert_notifications

logger = logging.getLogger(__name__)
User = get_user_model()


def process_alert_with_action(alert_id, action_id, processed_by_id, note=''):
    """
    使用指定动作处理预警
    
    Args:
        alert_id: 预警ID
        action_id: 处理动作ID
        processed_by_id: 处理人ID
        note: 处理备注
    
    Returns:
        tuple: (success, message, processing_record)
    """
    try:
        with transaction.atomic():
            # 获取预警和处理动作
            alert = Alert.objects.select_related('status').get(id=alert_id)
            action = AlertAction.objects.get(id=action_id)
            processed_by = User.objects.get(id=processed_by_id)
            
            # 验证预警状态是否可处理
            if alert.status.code in ['RESOLVED', 'CANCELLED']:
                return False, '预警已解决或取消，无法处理', None
            
            # 创建处理记录
            processing_record = AlertProcessingRecord.objects.create(
                alert=alert,
                action=action,
                processed_by=processed_by,
                processing_time=datetime.now(),
                note=note
            )
            
            # 根据动作更新预警状态
            if action.code == 'RESOLVE':
                resolved_status = AlertStatus.objects.get(code='RESOLVED')
                alert.status = resolved_status
                alert.resolved_time = datetime.now()
                alert.resolved_by = processed_by
            elif action.code == 'ESCALATE':
                escalated_status = AlertStatus.objects.get(code='ESCALATED')
                alert.status = escalated_status
                alert.escalated_time = datetime.now()
            elif action.code == 'ACKNOWLEDGE':
                acknowledged_status = AlertStatus.objects.get(code='ACKNOWLEDGED')
                alert.status = acknowledged_status
                alert.acknowledged_time = datetime.now()
                alert.acknowledged_by = processed_by
            
            alert.save()
            
            # 更新处理统计信息
            update_alert_processing_stats(alert)
            
            # 发送处理通知
            if action.notify_on_execution:
                send_notification(
                    recipients=[processed_by],
                    title=f'预警处理通知',
                    message=f'预警ID: {alert.id} 已通过动作 {action.name} 处理',
                    notification_type='PROCESSING_UPDATE'
                )
            
            return True, '预警处理成功', processing_record
    
    except Alert.DoesNotExist:
        return False, '预警不存在', None
    except AlertAction.DoesNotExist:
        return False, '处理动作不存在', None
    except User.DoesNotExist:
        return False, '处理人不存在', None
    except Exception as e:
        logger.error(f"处理预警失败: {str(e)}", exc_info=True)
        return False, f'处理失败: {str(e)}', None


def delegate_alert_to_user(alert_id, delegated_to_id, delegated_by_id, note='', expiration_time=None):
    """
    委托预警给其他用户
    
    Args:
        alert_id: 预警ID
        delegated_to_id: 被委托人ID
        delegated_by_id: 委托人ID
        note: 委托说明
        expiration_time: 委托过期时间
    
    Returns:
        tuple: (success, message, delegation)
    """
    try:
        with transaction.atomic():
            # 获取预警和用户信息
            alert = Alert.objects.select_related('status').get(id=alert_id)
            delegated_to = User.objects.get(id=delegated_to_id)
            delegated_by = User.objects.get(id=delegated_by_id)
            
            # 验证预警状态
            if alert.status.code in ['RESOLVED', 'CANCELLED']:
                return False, '预警已解决或取消，无法委托', None
            
            # 创建委托记录
            delegation = AlertDelegation.objects.create(
                alert=alert,
                delegated_to=delegated_to,
                delegated_by=delegated_by,
                delegation_time=datetime.now(),
                note=note,
                expiration_time=expiration_time,
                is_active=True
            )
            
            # 更新预警的当前处理人
            alert.current_handler = delegated_to
            alert.save()
            
            # 发送委托通知
            send_notification(
                recipients=[delegated_to],
                title=f'预警委托通知',
                message=f'预警ID: {alert.id} 已委托给您处理，委托原因: {note}',
                notification_type='ALERT_DELEGATION'
            )
            
            # 重新推送预警通知给被委托人
            push_alert_notifications(alert.id)
            
            return True, '预警委托成功', delegation
    
    except Alert.DoesNotExist:
        return False, '预警不存在', None
    except User.DoesNotExist:
        return False, '用户不存在', None
    except Exception as e:
        logger.error(f"委托预警失败: {str(e)}", exc_info=True)
        return False, f'委托失败: {str(e)}', None


def check_expired_delegations():
    """
    检查并处理过期的委托
    """
    try:
        now = datetime.now()
        expired_delegations = AlertDelegation.objects.filter(
            is_active=True,
            expiration_time__lte=now
        )
        
        for delegation in expired_delegations:
            # 标记委托为已过期
            delegation.is_active = False
            delegation.expired = True
            delegation.save()
            
            # 如果预警仍未解决，重置处理人
            alert = delegation.alert
            if alert.status.code not in ['RESOLVED', 'CANCELLED']:
                # 可以选择将预警返回给原委托人
                alert.current_handler = delegation.delegated_by
                alert.save()
                
                # 通知原委托人和被委托人
                send_notification(
                    recipients=[delegation.delegated_by, delegation.delegated_to],
                    title=f'委托已过期',
                    message=f'预警ID: {alert.id} 的委托已过期，现已返回给原委托人',
                    notification_type='DELEGATION_EXPIRED'
                )
        
        logger.info(f"已处理 {len(expired_delegations)} 个过期委托")
    except Exception as e:
        logger.error(f"检查过期委托失败: {str(e)}", exc_info=True)


def update_processing_efficiency_metrics():
    """
    更新处理效率指标
    """
    try:
        # 获取最近24小时内创建的预警
        yesterday = datetime.now() - timedelta(days=1)
        recent_alerts = Alert.objects.filter(
            created_time__gte=yesterday
        ).select_related('status', 'acknowledged_by', 'resolved_by')
        
        for alert in recent_alerts:
            # 检查是否已有效率统计记录
            efficiency, created = AlertProcessingEfficiency.objects.get_or_create(
                alert=alert
            )
            
            # 更新响应时间（创建到确认）
            if alert.status.code != 'NEW' and alert.acknowledged_time:
                efficiency.response_time = (
                    alert.acknowledged_time - alert.created_time
                ).total_seconds()
            
            # 更新解决时间（创建到解决）
            if alert.status.code == 'RESOLVED' and alert.resolved_time:
                efficiency.resolution_time = (
                    alert.resolved_time - alert.created_time
                ).total_seconds()
            
            # 更新处理轮数
            processing_count = AlertProcessingRecord.objects.filter(
                alert=alert
            ).count()
            efficiency.processing_attempts = processing_count
            
            # 更新委托次数
            delegation_count = AlertDelegation.objects.filter(
                alert=alert,
                is_active=False  # 只统计已完成的委托
            ).count()
            efficiency.delegation_count = delegation_count
            
            # 保存更新后的效率统计
            efficiency.save()
        
        logger.info(f"已更新 {len(recent_alerts)} 个预警的处理效率指标")
    except Exception as e:
        logger.error(f"更新处理效率指标失败: {str(e)}", exc_info=True)


def identify_stuck_alerts(hours_threshold=2):
    """
    识别长时间未处理的预警
    
    Args:
        hours_threshold: 阈值小时数，超过此时间未处理的预警将被识别
    """
    try:
        threshold_time = datetime.now() - timedelta(hours=hours_threshold)
        
        # 识别未确认且超过阈值时间的预警
        stuck_alerts = Alert.objects.filter(
            status__code='NEW',
            created_time__lte=threshold_time
        )
        
        # 识别已确认但未解决且超过阈值时间的预警
        acknowledged_stuck_alerts = Alert.objects.filter(
            status__code='ACKNOWLEDGED',
            acknowledged_time__lte=threshold_time
        )
        
        all_stuck_alerts = list(stuck_alerts) + list(acknowledged_stuck_alerts)
        
        for alert in all_stuck_alerts:
            # 记录为卡壳预警
            processing_record = AlertProcessingRecord.objects.create(
                alert=alert,
                action=AlertAction.objects.get(code='FLAG_STUCK'),
                processed_by=None,  # 系统自动
                processing_time=datetime.now(),
                note=f'系统自动标记: 预警超过 {hours_threshold} 小时未处理'
            )
            
            # 发送提醒通知
            # 通知当前处理人（如果有）或默认管理员
            recipients = []
            if alert.current_handler:
                recipients.append(alert.current_handler)
            else:
                # 获取管理员用户
                admin_users = User.objects.filter(is_staff=True)
                recipients.extend(admin_users)
            
            send_notification(
                recipients=recipients,
                title=f'预警处理超时提醒',
                message=f'预警ID: {alert.id} 已超过 {hours_threshold} 小时未处理，请及时处理',
                notification_type='PROCESSING_TIMEOUT'
            )
        
        logger.info(f"已识别并处理 {len(all_stuck_alerts)} 个卡壳预警")
    except Exception as e:
        logger.error(f"识别卡壳预警失败: {str(e)}", exc_info=True)


def process_alert_with_standard_procedure(alert_id, procedure_steps=None, processed_by_id=None):
    """
    使用标准流程处理预警
    
    Args:
        alert_id: 预警ID
        procedure_steps: 流程步骤列表
        processed_by_id: 处理人ID
    """
    try:
        alert = Alert.objects.get(id=alert_id)
        
        # 如果未指定处理人，使用当前用户或系统
        if processed_by_id:
            processed_by = User.objects.get(id=processed_by_id)
        else:
            processed_by = alert.current_handler or None
        
        # 如果未指定流程步骤，使用默认流程
        if not procedure_steps:
            # 从AlertAction中获取推荐的处理流程
            recommended_actions = AlertAction.objects.filter(
                recommended=True,
                is_active=True
            ).order_by('order')
            procedure_steps = [action.id for action in recommended_actions]
        
        results = []
        
        # 按顺序执行流程步骤
        for step_action_id in procedure_steps:
            success, message, record = process_alert_with_action(
                alert_id=alert_id,
                action_id=step_action_id,
                processed_by_id=processed_by.id if processed_by else 1,  # 使用默认ID
                note=f'标准流程自动执行步骤'
            )
            
            results.append({
                'action_id': step_action_id,
                'success': success,
                'message': message
            })
            
            # 如果步骤执行失败，终止流程
            if not success:
                break
        
        return True, '标准流程执行完成', results
    
    except Alert.DoesNotExist:
        return False, '预警不存在', None
    except Exception as e:
        logger.error(f"执行标准流程失败: {str(e)}", exc_info=True)
        return False, f'执行失败: {str(e)}', None
