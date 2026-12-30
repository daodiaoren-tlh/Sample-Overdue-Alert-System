from django.utils import timezone
from datetime import datetime, timedelta
import logging
import json
import asyncio
import time

from apps.alerts.models import (
    Alert, AlertRecipient, AlertPushLog, AlertNotificationSetting,
    AlertLevel, AlertStatus
)
from apps.accounts.models import User
from apps.samples.models import Sample
from apps.common.utils import send_sms, send_email, send_wechat_message
from apps.common.exceptions import NotificationError

logger = logging.getLogger(__name__)


# 通知渠道映射
NOTIFICATION_CHANNELS = {
    'system': '系统内通知',
    'sms': '短信',
    'email': '邮件',
    'wechat': '微信',
    'phone': '电话'
}


# 最大重试次数
MAX_RETRY_COUNT = 3


# 通知发送间隔（秒）
NOTIFICATION_INTERVAL = 60


# 预警升级时间阈值（分钟）
ESCALATION_THRESHOLD = {
    1: 5,   # 严重级别：5分钟未确认自动升级
    2: 10,  # 警告级别：10分钟未确认自动升级
    3: 30   # 提示级别：30分钟未确认自动升级
}


def push_alert_notifications(alert_id, is_escalation=False):
    """
    推送预警通知
    
    Args:
        alert_id: 预警ID
        is_escalation: 是否是升级通知
    """
    try:
        # 获取预警信息
        alert = Alert.objects.get(id=alert_id, is_deleted=False)
        
        # 构建通知内容
        notification_content = _build_notification_content(alert, is_escalation)
        
        # 遍历所有接收人
        for recipient in alert.recipients.filter(is_deleted=False):
            user = recipient.user
            
            # 获取用户通知设置
            try:
                notification_setting = AlertNotificationSetting.objects.get(
                    user=user,
                    is_deleted=False
                )
            except AlertNotificationSetting.DoesNotExist:
                # 使用默认设置
                notification_setting = _get_default_notification_setting()
            
            # 检查勿扰时段
            if _is_dnd_time(notification_setting):
                logger.info(f"用户 {user.name} 处于勿扰时段，暂时不发送预警通知")
                continue
            
            # 根据通知设置选择发送渠道
            for channel in ['system', 'sms', 'email', 'wechat', 'phone']:
                if getattr(notification_setting, f'enable_{channel}', False):
                    # 发送通知
                    try:
                        success = _send_notification_via_channel(
                            user=user,
                            alert=alert,
                            channel=channel,
                            content=notification_content,
                            is_escalation=is_escalation
                        )
                        
                        # 记录推送日志
                        _log_notification_push(
                            alert=alert,
                            recipient=user,
                            channel=channel,
                            success=success,
                            is_escalation=is_escalation
                        )
                        
                        # 避免频繁发送
                        time.sleep(1)
                    except Exception as e:
                        logger.error(f"向用户 {user.name} 发送{NOTIFICATION_CHANNELS.get(channel, channel)}通知失败: {str(e)}")
                        _log_notification_push(
                            alert=alert,
                            recipient=user,
                            channel=channel,
                            success=False,
                            error=str(e),
                            is_escalation=is_escalation
                        )
        
        # 如果是升级通知，更新预警状态
        if is_escalation:
            alert.is_escalated = True
            alert.save(update_fields=['is_escalated'])
            logger.info(f"预警 {alert_id} 已升级并通知所有接收人")
        
        return True
        
    except Alert.DoesNotExist:
        logger.error(f"预警 {alert_id} 不存在")
        return False
    except Exception as e:
        logger.error(f"推送预警通知失败: {str(e)}")
        return False


def check_alerts_for_escalation():
    """
    检查预警是否需要升级
    定时任务，每5分钟执行一次
    """
    try:
        logger.info("开始检查需要升级的预警...")
        now = timezone.now()
        
        # 查找所有未确认、未解决且未升级的预警
        pending_alerts = Alert.objects.filter(
            status__code__in=['pending', 'acknowledged'],
            is_escalated=False,
            is_deleted=False
        )
        
        escalated_count = 0
        
        for alert in pending_alerts:
            # 计算触发时间到现在的分钟数
            minutes_since_trigger = (now - alert.trigger_time).total_seconds() / 60
            
            # 获取该级别的升级阈值
            escalation_threshold = ESCALATION_THRESHOLD.get(
                alert.alert_level.level,
                30  # 默认30分钟
            )
            
            # 检查是否超过阈值
            if minutes_since_trigger >= escalation_threshold:
                # 升级预警
                alert.is_escalated = True
                alert.description = f"{alert.description}\n[自动升级] 超过{int(minutes_since_trigger)}分钟未处理"
                alert.save(update_fields=['is_escalated', 'description'])
                
                # 添加管理员作为接收人（如果还没有）
                admin_users = User.objects.filter(roles__name='admin')
                for admin in admin_users:
                    AlertRecipient.objects.get_or_create(
                        alert=alert,
                        user=admin,
                        defaults={'status': 'pending'}
                    )
                
                # 重新推送通知
                push_alert_notifications(alert.id, is_escalation=True)
                
                logger.info(f"预警 {alert.id} 已自动升级，超过阈值 {escalation_threshold} 分钟")
                escalated_count += 1
        
        logger.info(f"预警升级检查完成，共升级 {escalated_count} 条预警")
        return escalated_count
        
    except Exception as e:
        logger.error(f"检查预警升级失败: {str(e)}")
        return 0


def retry_failed_notifications():
    """
    重试失败的通知推送
    定时任务，每10分钟执行一次
    """
    try:
        logger.info("开始重试失败的通知推送...")
        
        # 查找重试次数小于最大重试次数的失败推送记录
        failed_pushes = AlertPushLog.objects.filter(
            status='failed',
            retry_count__lt=MAX_RETRY_COUNT,
            is_deleted=False
        )
        
        success_count = 0
        
        for push_log in failed_pushes:
            # 检查是否应该重试（避免过于频繁）
            time_since_last_attempt = (timezone.now() - push_log.created_at).total_seconds()
            if time_since_last_attempt < NOTIFICATION_INTERVAL * (push_log.retry_count + 1):
                continue
            
            try:
                # 获取相关对象
                alert = push_log.alert
                user = push_log.recipient
                
                # 构建通知内容
                is_escalation = alert.is_escalated
                notification_content = _build_notification_content(alert, is_escalation)
                
                # 重试发送通知
                success = _send_notification_via_channel(
                    user=user,
                    alert=alert,
                    channel=push_log.channel,
                    content=notification_content,
                    is_escalation=is_escalation
                )
                
                # 更新推送日志
                push_log.status = 'success' if success else 'failed'
                push_log.retry_count += 1
                push_log.push_time = timezone.now()
                push_log.save(update_fields=['status', 'retry_count', 'push_time'])
                
                if success:
                    success_count += 1
                    logger.info(f"成功重试推送通知 ID: {push_log.id}, 渠道: {push_log.channel}")
                else:
                    logger.warning(f"通知重试失败 ID: {push_log.id}, 已重试 {push_log.retry_count}/{MAX_RETRY_COUNT} 次")
                    
                # 避免频繁发送
                time.sleep(1)
                
            except Exception as e:
                logger.error(f"重试通知 {push_log.id} 失败: {str(e)}")
                # 更新失败原因
                push_log.failure_reason = str(e)
                push_log.retry_count += 1
                push_log.save(update_fields=['failure_reason', 'retry_count'])
        
        logger.info(f"通知重试完成，成功 {success_count} 条")
        return success_count
        
    except Exception as e:
        logger.error(f"重试通知失败: {str(e)}")
        return 0


def check_alerts_timeout():
    """
    检查预警是否已超时
    定时任务，每1分钟执行一次
    """
    try:
        logger.info("开始检查预警超时状态...")
        now = timezone.now()
        
        # 查找所有未解决的预警
        active_alerts = Alert.objects.filter(
            status__code__in=['pending', 'acknowledged'],
            is_deleted=False
        )
        
        updated_count = 0
        
        for alert in active_alerts:
            # 计算剩余时间
            expected_processing_time = alert.timeout_minutes * 60  # 转换为秒
            elapsed_time = (now - alert.trigger_time).total_seconds()
            remaining_time = expected_processing_time - elapsed_time
            
            # 如果已超过预期处理时间，更新为超时状态
            if remaining_time <= 0:
                # 检查是否需要升级预警级别
                if alert.alert_level.level > 1:  # 如果不是最严重级别
                    # 升级到更高级别
                    new_level = AlertLevel.objects.filter(
                        level=alert.alert_level.level - 1,
                        is_deleted=False
                    ).first()
                    
                    if new_level:
                        alert.alert_level = new_level
                        alert.description = f"{alert.description}\n[级别升级] 预警已超时，自动升级预警级别"
                        alert.save(update_fields=['alert_level', 'description'])
                        
                        # 重新推送通知
                        push_alert_notifications(alert.id, is_escalation=True)
                        
                        logger.info(f"预警 {alert.id} 已超时，预警级别已升级")
                
                updated_count += 1
        
        logger.info(f"预警超时检查完成，共更新 {updated_count} 条预警状态")
        return updated_count
        
    except Exception as e:
        logger.error(f"检查预警超时状态失败: {str(e)}")
        return 0


def update_alerts_from_samples():
    """
    根据标本状态更新相关预警
    定时任务，每2分钟执行一次
    """
    try:
        logger.info("开始根据标本状态更新预警...")
        
        # 查找所有已解决的标本（状态为已完成或已取消）
        resolved_samples = Sample.objects.filter(
            status__in=['completed', 'cancelled'],
            is_deleted=False
        )
        
        # 查找这些标本相关的未解决预警
        unresolved_alerts = Alert.objects.filter(
            sample__in=resolved_samples,
            status__code__in=['pending', 'acknowledged'],
            is_deleted=False
        )
        
        resolved_count = 0
        
        for alert in unresolved_alerts:
            try:
                # 自动解决预警
                alert.status_id = 'resolved'
                alert.resolved_at = timezone.now()
                alert.resolution_note = f"标本已{_get_sample_status_text(alert.sample.status)}，自动解决预警"
                alert.save(update_fields=['status', 'resolved_at', 'resolution_note'])
                
                # 更新接收人状态
                alert.recipients.update(status='acknowledged')
                
                resolved_count += 1
                logger.info(f"预警 {alert.id} 已自动解决，对应标本状态已变更")
                
            except Exception as e:
                logger.error(f"更新预警 {alert.id} 状态失败: {str(e)}")
        
        logger.info(f"标本状态同步完成，共自动解决 {resolved_count} 条预警")
        return resolved_count
        
    except Exception as e:
        logger.error(f"更新预警状态失败: {str(e)}")
        return 0


def cleanup_old_alert_data():
    """
    清理旧的预警数据
    定时任务，每天执行一次
    """
    try:
        logger.info("开始清理旧的预警数据...")
        
        # 计算90天前的日期
        cutoff_date = timezone.now() - timedelta(days=90)
        
        # 软删除90天前已解决的预警
        old_resolved_alerts = Alert.objects.filter(
            status__code='resolved',
            resolved_at__lt=cutoff_date,
            is_deleted=False
        )
        deleted_alerts_count = old_resolved_alerts.update(
            is_deleted=True,
            deleted_at=timezone.now()
        )
        
        # 清理超过30天的推送日志
        log_cutoff_date = timezone.now() - timedelta(days=30)
        old_logs = AlertPushLog.objects.filter(
            created_at__lt=log_cutoff_date,
            is_deleted=False
        )
        deleted_logs_count = old_logs.update(
            is_deleted=True,
            deleted_at=timezone.now()
        )
        
        logger.info(f"预警数据清理完成，清理预警 {deleted_alerts_count} 条，清理日志 {deleted_logs_count} 条")
        return {
            'deleted_alerts': deleted_alerts_count,
            'deleted_logs': deleted_logs_count
        }
        
    except Exception as e:
        logger.error(f"清理预警数据失败: {str(e)}")
        return {
            'deleted_alerts': 0,
            'deleted_logs': 0
        }


def _build_notification_content(alert, is_escalation=False):
    """
    构建通知内容
    
    Args:
        alert: 预警对象
        is_escalation: 是否是升级通知
    
    Returns:
        dict: 通知内容
    """
    sample_info = ""
    if alert.sample:
        sample_info = f"标本条码: {alert.sample.barcode}, 患者: {alert.sample.patient_name}"
    
    # 构建通知标题
    title_prefix = "【预警升级】" if is_escalation else "【新预警】"
    title = f"{title_prefix}{alert.alert_level.name} - {alert.alert_type.name}"
    
    # 构建通知内容
    message = f"{sample_info}\n{alert.description}\n触发时间: {alert.trigger_time.strftime('%Y-%m-%d %H:%M:%S')}"
    
    # 预警级别对应的紧急程度
    urgency = "紧急" if alert.alert_level.level <= 2 else "一般"
    
    return {
        'title': title,
        'message': message,
        'alert_id': alert.id,
        'sample_id': alert.sample.id if alert.sample else None,
        'level': alert.alert_level.level,
        'type': alert.alert_type.code,
        'urgency': urgency,
        'trigger_time': alert.trigger_time.isoformat(),
        'is_escalation': is_escalation
    }


def _send_notification_via_channel(user, alert, channel, content, is_escalation=False):
    """
    通过指定渠道发送通知
    
    Args:
        user: 用户对象
        alert: 预警对象
        channel: 通知渠道
        content: 通知内容
        is_escalation: 是否是升级通知
    
    Returns:
        bool: 是否发送成功
    """
    try:
        if channel == 'system':
            # 系统内通知，记录在数据库中
            # 这里简化处理，实际可能需要创建系统通知记录
            logger.info(f"向用户 {user.name} 发送系统内通知: {content['title']}")
            return True
            
        elif channel == 'sms':
            # 发送短信
            if user.phone:
                sms_message = f"{content['title']}\n{content['message']}\n请尽快处理！"
                return send_sms(user.phone, sms_message)
            else:
                raise NotificationError(f"用户 {user.name} 没有手机号")
                
        elif channel == 'email':
            # 发送邮件
            if user.email:
                email_subject = content['title']
                email_body = f"<h3>{content['title']}</h3><p>{content['message']}</p><p>请登录系统尽快处理！</p>"
                return send_email(user.email, email_subject, email_body)
            else:
                raise NotificationError(f"用户 {user.name} 没有邮箱")
                
        elif channel == 'wechat':
            # 发送微信消息
            if hasattr(user, 'wechat_openid') and user.wechat_openid:
                wechat_message = {
                    'touser': user.wechat_openid,
                    'template_id': 'your_template_id',  # 需要配置微信模板ID
                    'data': {
                        'first': {'value': content['title']},
                        'keyword1': {'value': user.name},
                        'keyword2': {'value': content['message']},
                        'keyword3': {'value': timezone.now().strftime('%Y-%m-%d %H:%M:%S')},
                        'remark': {'value': '请尽快处理'}
                    }
                }
                return send_wechat_message(wechat_message)
            else:
                raise NotificationError(f"用户 {user.name} 没有绑定微信")
                
        elif channel == 'phone':
            # 电话通知（示例，需要集成语音通知服务）
            if user.phone:
                logger.info(f"向用户 {user.name} 发起电话通知")
                # 这里需要集成实际的语音通知服务
                # 暂时返回成功
                return True
            else:
                raise NotificationError(f"用户 {user.name} 没有手机号")
                
        else:
            logger.error(f"未知的通知渠道: {channel}")
            return False
            
    except Exception as e:
        logger.error(f"通过渠道 {channel} 发送通知失败: {str(e)}")
        raise


def _log_notification_push(alert, recipient, channel, success=True, error='', is_escalation=False):
    """
    记录通知推送日志
    
    Args:
        alert: 预警对象
        recipient: 接收人
        channel: 推送渠道
        success: 是否成功
        error: 错误信息
        is_escalation: 是否是升级通知
    """
    try:
        AlertPushLog.objects.create(
            alert=alert,
            recipient=recipient,
            channel=channel,
            status='success' if success else 'failed',
            failure_reason=error if not success else '',
            push_time=timezone.now(),
            is_escalation=is_escalation
        )
    except Exception as e:
        logger.error(f"记录通知推送日志失败: {str(e)}")


def _get_default_notification_setting():
    """
    获取默认通知设置
    
    Returns:
        模拟的通知设置对象
    """
    class DefaultNotificationSetting:
        enable_system_notification = True
        enable_sms = False
        enable_email = False
        enable_wechat = False
        enable_phone = False
        notification_threshold = 5
        dnd_start_time = None
        dnd_end_time = None
    
    return DefaultNotificationSetting()


def _is_dnd_time(notification_setting):
    """
    检查当前是否在勿扰时段
    
    Args:
        notification_setting: 通知设置对象
    
    Returns:
        bool: 是否在勿扰时段
    """
    if not notification_setting.dnd_start_time or not notification_setting.dnd_end_time:
        return False
    
    now = datetime.now().time()
    start_time = notification_setting.dnd_start_time
    end_time = notification_setting.dnd_end_time
    
    # 判断时间范围
    if start_time < end_time:
        # 同一天内的时间段
        return start_time <= now <= end_time
    else:
        # 跨天的时间段
        return now >= start_time or now <= end_time


def _get_sample_status_text(status_code):
    """
    获取标本状态的文本描述
    
    Args:
        status_code: 状态代码
    
    Returns:
        str: 状态文本
    """
    status_map = {
        'received': '已接收',
        'processing': '处理中',
        'completed': '已完成',
        'cancelled': '已取消',
        'abnormal': '异常',
        'pending': '待处理'
    }
    return status_map.get(status_code, status_code)
