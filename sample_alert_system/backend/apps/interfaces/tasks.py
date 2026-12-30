import logging
import time
from datetime import datetime, timedelta
from django.utils import timezone
from django.db import transaction
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from .models import (
    InterfaceConnection,
    InterfaceLog,
    LISInterfaceConfig,
    NotificationInterfaceConfig,
    InterfaceCallback,
    CallbackLog
)
from .services import (
    InterfaceService,
    InterfaceServiceException,
    LISIntegrationService,
    NotificationService,
    CallbackService
)
from apps.system.models import SystemConfig, OperationLog
from apps.alerts.models import Alert, AlertType, AlertStatus

logger = logging.getLogger(__name__)

# 创建后台调度器
scheduler = BackgroundScheduler()


class InterfaceTaskException(Exception):
    """
    接口任务异常
    """
    pass


def initialize_interface_tasks():
    """
    初始化接口相关的定时任务
    在应用启动时调用
    """
    logger.info('开始初始化接口任务调度器...')
    
    try:
        # 移除所有已存在的任务
        scheduler.remove_all_jobs()
        
        # 添加LIS数据同步任务
        add_lis_sync_jobs()
        
        # 添加接口健康检查任务
        add_interface_health_check_jobs()
        
        # 添加回调重试任务
        add_callback_retry_jobs()
        
        # 添加日志清理任务
        add_log_cleanup_jobs()
        
        # 启动调度器
        if not scheduler.running:
            scheduler.start()
            logger.info('接口任务调度器启动成功')
        else:
            logger.info('接口任务调度器已经在运行中')
            
    except Exception as e:
        logger.error(f'初始化接口任务调度器失败: {str(e)}')
        raise InterfaceTaskException(f'初始化接口任务调度器失败: {str(e)}')


def shutdown_interface_tasks():
    """
    关闭接口相关的定时任务
    在应用关闭时调用
    """
    if scheduler.running:
        scheduler.shutdown()
        logger.info('接口任务调度器已关闭')


def add_lis_sync_jobs():
    """
    添加LIS数据同步任务
    """
    try:
        # 获取所有启用了自动同步的LIS接口配置
        lis_configs = LISInterfaceConfig.objects.filter(
            auto_sync_enabled=True,
            interface__status=InterfaceConnection.ConnectionStatus.ACTIVE
        ).select_related('interface').all()
        
        for config in lis_configs:
            # 创建任务ID
            job_id = f'lis_sync_{config.interface.id}'
            
            # 检查任务是否已存在
            if scheduler.get_job(job_id):
                scheduler.remove_job(job_id)
            
            # 添加定时任务
            scheduler.add_job(
                func=sync_lis_data_task,
                trigger=IntervalTrigger(seconds=config.query_interval),
                args=[config.interface.id],
                id=job_id,
                name=f'LIS数据同步 - {config.interface.name}',
                replace_existing=True,
                max_instances=1,  # 最多同时运行一个实例
                misfire_grace_time=60  # 允许的错过执行时间（秒）
            )
            
            logger.info(f'添加LIS数据同步任务: {job_id}, 间隔: {config.query_interval}秒')
            
    except Exception as e:
        logger.error(f'添加LIS数据同步任务失败: {str(e)}')


def sync_lis_data_task(interface_id):
    """
    LIS数据同步任务函数
    """
    try:
        logger.info(f'开始执行LIS数据同步任务: interface_id={interface_id}')
        
        # 执行数据同步
        result = LISIntegrationService.sync_lis_data(interface_id=interface_id)
        
        # 记录操作日志
        log_data = {
            'interface_id': interface_id,
            'processed_count': result.get('processed_count', 0),
            'total_count': result.get('total_count', 0),
            'success': result.get('success', False)
        }
        
        OperationLog.objects.create(
            operation_type='LIS_SYNC',
            module='interfaces',
            description=f'LIS数据同步任务执行结果: {log_data}',
            success=result.get('success', False)
        )
        
        logger.info(f'LIS数据同步任务完成: {log_data}')
        
    except Exception as e:
        error_message = f'LIS数据同步任务失败: {str(e)}'
        logger.error(error_message)
        
        # 记录错误日志
        OperationLog.objects.create(
            operation_type='LIS_SYNC',
            module='interfaces',
            description=error_message,
            success=False,
            error_message=str(e)
        )
        
        # 创建系统错误预警
        create_system_error_alert('LIS_SYNC_FAILED', error_message)


def add_interface_health_check_jobs():
    """
    添加接口健康检查任务
    """
    try:
        # 获取系统配置的检查间隔
        check_interval_config = SystemConfig.objects.filter(key='interface_health_check_interval').first()
        check_interval = int(check_interval_config.value) if check_interval_config and check_interval_config.value else 300
        
        # 创建全局接口健康检查任务
        scheduler.add_job(
            func=check_all_interfaces_health,
            trigger=IntervalTrigger(seconds=check_interval),
            id='interface_health_check',
            name='全局接口健康检查',
            replace_existing=True,
            max_instances=1,
            misfire_grace_time=60
        )
        
        logger.info(f'添加接口健康检查任务，间隔: {check_interval}秒')
        
    except Exception as e:
        logger.error(f'添加接口健康检查任务失败: {str(e)}')


def check_all_interfaces_health():
    """
    检查所有接口健康状态
    """
    try:
        # 获取所有活跃的接口连接
        interfaces = InterfaceConnection.objects.filter(
            status=InterfaceConnection.ConnectionStatus.ACTIVE
        ).all()
        
        logger.info(f'开始检查 {len(interfaces)} 个接口的健康状态')
        
        for interface in interfaces:
            try:
                # 异步检查单个接口，避免阻塞
                check_single_interface_health(interface)
            except Exception as e:
                logger.error(f'检查接口 {interface.name} 健康状态时出错: {str(e)}')
                
    except Exception as e:
        logger.error(f'执行接口健康检查失败: {str(e)}')


def check_single_interface_health(interface):
    """
    检查单个接口的健康状态
    """
    try:
        # 获取测试连接操作
        try:
            from .models import InterfaceOperation
            test_operation = InterfaceOperation.objects.get(
                code='TEST_CONNECTION',
                interface_type=interface.interface_type
            )
        except InterfaceOperation.DoesNotExist:
            # 创建临时测试操作
            test_operation = InterfaceOperation.objects.create(
                name='测试连接',
                code='TEST_CONNECTION',
                interface_type=interface.interface_type,
                method='GET',
                description='用于测试接口连接的临时操作'
            )
        
        # 执行连接测试
        result = InterfaceService.call_interface(
            interface=interface,
            operation=test_operation,
            triggered_by=None  # 系统任务，无特定用户
        )
        
        # 更新接口状态为活跃
        if interface.status != InterfaceConnection.ConnectionStatus.ACTIVE:
            interface.update_status(InterfaceConnection.ConnectionStatus.ACTIVE)
            logger.info(f'接口 {interface.name} 健康状态恢复正常')
            
        # 检查响应时间
        execution_time = result.get('execution_time', 0)
        
        # 如果响应时间过长，记录警告
        warning_threshold = 5000  # 5秒警告阈值
        critical_threshold = 10000  # 10秒严重阈值
        
        if execution_time > critical_threshold:
            warning_message = f'接口 {interface.name} 响应时间严重超标: {execution_time:.2f}ms'
            logger.warning(warning_message)
            create_system_error_alert('INTERFACE_SLOW_RESPONSE', warning_message, severity='high')
        elif execution_time > warning_threshold:
            warning_message = f'接口 {interface.name} 响应时间较长: {execution_time:.2f}ms'
            logger.warning(warning_message)
            
    except InterfaceServiceException as e:
        # 接口调用异常
        error_message = f'接口 {interface.name} 连接失败: {str(e)}'
        logger.error(error_message)
        
        # 更新接口状态
        interface.update_status(InterfaceConnection.ConnectionStatus.ERROR, str(e))
        
        # 创建错误预警
        create_system_error_alert('INTERFACE_CONNECTION_FAILED', error_message, severity='high')
        
    except Exception as e:
        # 其他异常
        error_message = f'检查接口 {interface.name} 时发生异常: {str(e)}'
        logger.error(error_message)


def add_callback_retry_jobs():
    """
    添加回调重试任务
    """
    try:
        # 获取系统配置的重试间隔
        retry_interval_config = SystemConfig.objects.filter(key='callback_retry_interval').first()
        retry_interval = int(retry_interval_config.value) if retry_interval_config and retry_interval_config.value else 60
        
        # 创建回调重试任务
        scheduler.add_job(
            func=retry_failed_callbacks_task,
            trigger=IntervalTrigger(seconds=retry_interval),
            id='callback_retry',
            name='回调重试任务',
            replace_existing=True,
            max_instances=1,
            misfire_grace_time=30
        )
        
        logger.info(f'添加回调重试任务，间隔: {retry_interval}秒')
        
    except Exception as e:
        logger.error(f'添加回调重试任务失败: {str(e)}')


def retry_failed_callbacks_task():
    """
    重试失败的回调任务
    """
    try:
        logger.info('开始执行回调重试任务')
        
        # 调用回调服务执行重试
        retry_count = CallbackService.retry_failed_callbacks()
        
        if retry_count > 0:
            logger.info(f'成功重试 {retry_count} 个失败的回调')
            
            # 记录操作日志
            OperationLog.objects.create(
                operation_type='CALLBACK_RETRY',
                module='interfaces',
                description=f'回调重试任务执行完成，成功重试 {retry_count} 个失败的回调',
                success=True
            )
            
    except Exception as e:
        error_message = f'执行回调重试任务失败: {str(e)}'
        logger.error(error_message)
        
        # 记录错误日志
        OperationLog.objects.create(
            operation_type='CALLBACK_RETRY',
            module='interfaces',
            description=error_message,
            success=False,
            error_message=str(e)
        )


def add_log_cleanup_jobs():
    """
    添加日志清理任务
    """
    try:
        # 获取系统配置的日志保留天数
        interface_log_days_config = SystemConfig.objects.filter(key='interface_log_retention_days').first()
        interface_log_days = int(interface_log_days_config.value) if interface_log_days_config and interface_log_days_config.value else 30
        
        callback_log_days_config = SystemConfig.objects.filter(key='callback_log_retention_days').first()
        callback_log_days = int(callback_log_days_config.value) if callback_log_days_config and callback_log_days_config.value else 30
        
        # 添加接口日志清理任务（每天凌晨2点执行）
        scheduler.add_job(
            func=cleanup_old_interface_logs,
            trigger=CronTrigger(hour=2, minute=0),
            args=[interface_log_days],
            id='cleanup_interface_logs',
            name='接口日志清理任务',
            replace_existing=True,
            max_instances=1
        )
        
        # 添加回调日志清理任务（每天凌晨3点执行）
        scheduler.add_job(
            func=cleanup_old_callback_logs,
            trigger=CronTrigger(hour=3, minute=0),
            args=[callback_log_days],
            id='cleanup_callback_logs',
            name='回调日志清理任务',
            replace_existing=True,
            max_instances=1
        )
        
        logger.info(f'添加日志清理任务，接口日志保留 {interface_log_days} 天，回调日志保留 {callback_log_days} 天')
        
    except Exception as e:
        logger.error(f'添加日志清理任务失败: {str(e)}')


def cleanup_old_interface_logs(retention_days):
    """
    清理过期的接口日志
    """
    try:
        logger.info(f'开始清理 {retention_days} 天前的接口日志')
        
        # 计算截止日期
        cutoff_date = timezone.now() - timedelta(days=retention_days)
        
        # 删除过期日志
        deleted_count, _ = InterfaceLog.objects.filter(
            created_at__lt=cutoff_date
        ).delete()
        
        logger.info(f'清理完成，共删除 {deleted_count} 条过期接口日志')
        
        # 记录操作日志
        OperationLog.objects.create(
            operation_type='CLEANUP_INTERFACE_LOGS',
            module='interfaces',
            description=f'清理 {retention_days} 天前的接口日志，共删除 {deleted_count} 条',
            success=True
        )
        
    except Exception as e:
        error_message = f'清理接口日志失败: {str(e)}'
        logger.error(error_message)
        
        # 记录错误日志
        OperationLog.objects.create(
            operation_type='CLEANUP_INTERFACE_LOGS',
            module='interfaces',
            description=error_message,
            success=False,
            error_message=str(e)
        )


def cleanup_old_callback_logs(retention_days):
    """
    清理过期的回调日志
    """
    try:
        logger.info(f'开始清理 {retention_days} 天前的回调日志')
        
        # 计算截止日期
        cutoff_date = timezone.now() - timedelta(days=retention_days)
        
        # 删除过期日志
        deleted_count, _ = CallbackLog.objects.filter(
            created_at__lt=cutoff_date
        ).delete()
        
        logger.info(f'清理完成，共删除 {deleted_count} 条过期回调日志')
        
        # 记录操作日志
        OperationLog.objects.create(
            operation_type='CLEANUP_CALLBACK_LOGS',
            module='interfaces',
            description=f'清理 {retention_days} 天前的回调日志，共删除 {deleted_count} 条',
            success=True
        )
        
    except Exception as e:
        error_message = f'清理回调日志失败: {str(e)}'
        logger.error(error_message)
        
        # 记录错误日志
        OperationLog.objects.create(
            operation_type='CLEANUP_CALLBACK_LOGS',
            module='interfaces',
            description=error_message,
            success=False,
            error_message=str(e)
        )


def create_system_error_alert(alert_code, message, severity='medium'):
    """
    创建系统错误预警
    """
    try:
        # 获取或创建系统错误预警类型
        alert_type, created = AlertType.objects.get_or_create(
            code=alert_code,
            defaults={
                'name': alert_code.replace('_', ' ').title(),
                'description': f'系统接口相关错误: {alert_code}'
            }
        )
        
        # 检查是否已存在相同的未处理预警
        existing_alert = Alert.objects.filter(
            alert_type=alert_type,
            status__in=[AlertStatus.PENDING, AlertStatus.PROCESSING],
            description__icontains=message[:100]  # 使用消息前100个字符作为判断条件
        ).first()
        
        if not existing_alert:
            # 创建新预警
            alert = Alert.objects.create(
                alert_type=alert_type,
                source_type='SYSTEM',
                source_id='INTERFACE_MODULE',
                title=f'系统接口错误: {alert_code}',
                description=message,
                severity=severity,
                priority='high',
                data={
                    'alert_code': alert_code,
                    'timestamp': timezone.now().isoformat()
                },
                detected_at=timezone.now()
            )
            
            logger.info(f'已创建系统接口错误预警: {alert.id}, 类型: {alert_code}')
            
            # 尝试发送预警通知
            try:
                NotificationService.send_alert_notification(alert)
            except Exception as e:
                logger.error(f'发送系统预警通知失败: {str(e)}')
                
    except Exception as e:
        logger.error(f'创建系统错误预警失败: {str(e)}')


def update_lis_sync_task(interface_id):
    """
    更新LIS同步任务配置
    当LIS接口配置更改时调用
    """
    try:
        # 获取接口配置
        config = LISInterfaceConfig.objects.filter(
            interface_id=interface_id
        ).select_related('interface').first()
        
        if not config:
            raise InterfaceTaskException(f'未找到接口ID {interface_id} 的LIS配置')
        
        job_id = f'lis_sync_{interface_id}'
        
        if config.auto_sync_enabled and config.interface.status == InterfaceConnection.ConnectionStatus.ACTIVE:
            # 启用自动同步，添加或更新任务
            if scheduler.get_job(job_id):
                # 更新任务
                scheduler.reschedule_job(
                    job_id=job_id,
                    trigger=IntervalTrigger(seconds=config.query_interval)
                )
                logger.info(f'更新LIS数据同步任务: {job_id}, 新间隔: {config.query_interval}秒')
            else:
                # 添加新任务
                scheduler.add_job(
                    func=sync_lis_data_task,
                    trigger=IntervalTrigger(seconds=config.query_interval),
                    args=[interface_id],
                    id=job_id,
                    name=f'LIS数据同步 - {config.interface.name}',
                    replace_existing=True,
                    max_instances=1,
                    misfire_grace_time=60
                )
                logger.info(f'添加LIS数据同步任务: {job_id}, 间隔: {config.query_interval}秒')
        else:
            # 禁用自动同步，移除任务
            if scheduler.get_job(job_id):
                scheduler.remove_job(job_id)
                logger.info(f'移除LIS数据同步任务: {job_id}')
                
    except Exception as e:
        logger.error(f'更新LIS同步任务失败: {str(e)}')
        raise InterfaceTaskException(f'更新LIS同步任务失败: {str(e)}')


def trigger_onetime_lis_sync(interface_id):
    """
    触发一次性LIS数据同步
    不通过定时任务，直接执行
    """
    try:
        # 立即执行同步任务
        sync_lis_data_task(interface_id)
        logger.info(f'已触发一次性LIS数据同步: interface_id={interface_id}')
    except Exception as e:
        error_message = f'触发一次性LIS数据同步失败: {str(e)}'
        logger.error(error_message)
        raise InterfaceTaskException(error_message)


def bulk_test_interfaces(interface_ids):
    """
    批量测试多个接口
    """
    results = []
    
    for interface_id in interface_ids:
        try:
            interface = InterfaceConnection.objects.get(id=interface_id)
            # 异步执行测试，避免阻塞
            result = test_interface_connection(interface)
            results.append({
                'interface_id': interface_id,
                'name': interface.name,
                'success': result.get('success', False),
                'status': result.get('status'),
                'message': result.get('message')
            })
        except Exception as e:
            results.append({
                'interface_id': interface_id,
                'success': False,
                'error': str(e)
            })
    
    return results


def test_interface_connection(interface):
    """
    测试单个接口连接
    """
    try:
        # 获取测试连接操作
        from .models import InterfaceOperation
        test_operation = InterfaceOperation.objects.get(
            code='TEST_CONNECTION',
            interface_type=interface.interface_type
        )
    except InterfaceOperation.DoesNotExist:
        # 创建临时测试操作
        test_operation = InterfaceOperation.objects.create(
            name='测试连接',
            code='TEST_CONNECTION',
            interface_type=interface.interface_type,
            method='GET',
            description='用于测试接口连接的临时操作'
        )
    
    try:
        # 执行连接测试
        result = InterfaceService.call_interface(
            interface=interface,
            operation=test_operation
        )
        
        return {
            'success': True,
            'status': InterfaceConnection.ConnectionStatus.ACTIVE,
            'message': '连接测试成功',
            'execution_time': result.get('execution_time')
        }
        
    except InterfaceServiceException as e:
        return {
            'success': False,
            'status': InterfaceConnection.ConnectionStatus.ERROR,
            'message': str(e)
        }


def generate_interface_statistics(start_date=None, end_date=None):
    """
    生成接口调用统计数据
    """
    from django.db.models import Count, Sum, Avg, Q
    
    # 设置默认时间范围（最近7天）
    if not end_date:
        end_date = timezone.now()
    if not start_date:
        start_date = end_date - timedelta(days=7)
    
    # 基础查询
    query = InterfaceLog.objects.filter(
        created_at__range=(start_date, end_date)
    )
    
    # 按接口统计
    interface_stats = list(query.values('interface__name', 'interface__id').annotate(
        total_calls=Count('id'),
        success_calls=Count('id', filter=Q(status=InterfaceLog.LogStatus.SUCCESS)),
        failed_calls=Count('id', filter=Q(status=InterfaceLog.LogStatus.FAILED)),
        avg_response_time=Avg('execution_time')
    ).order_by('-total_calls'))
    
    # 按操作统计
    operation_stats = list(query.values('operation__name', 'operation__id').annotate(
        total_calls=Count('id'),
        success_calls=Count('id', filter=Q(status=InterfaceLog.LogStatus.SUCCESS)),
        failed_calls=Count('id', filter=Q(status=InterfaceLog.LogStatus.FAILED)),
        avg_response_time=Avg('execution_time')
    ).order_by('-total_calls'))
    
    # 按日期统计
    daily_stats = list(query.extra({
        'date': 'DATE(created_at)'
    }).values('date').annotate(
        total_calls=Count('id'),
        success_calls=Count('id', filter=Q(status=InterfaceLog.LogStatus.SUCCESS)),
        failed_calls=Count('id', filter=Q(status=InterfaceLog.LogStatus.FAILED)),
        avg_response_time=Avg('execution_time')
    ).order_by('date'))
    
    return {
        'date_range': {
            'start_date': start_date,
            'end_date': end_date
        },
        'summary': {
            'total_calls': query.count(),
            'success_calls': query.filter(status=InterfaceLog.LogStatus.SUCCESS).count(),
            'failed_calls': query.filter(status=InterfaceLog.LogStatus.FAILED).count(),
            'avg_response_time': query.filter(status=InterfaceLog.LogStatus.SUCCESS).aggregate(
                avg_time=Avg('execution_time')
            )['avg_time'] or 0
        },
        'interface_stats': interface_stats,
        'operation_stats': operation_stats,
        'daily_stats': daily_stats
    }


# 导出供其他模块使用的函数和变量
__all__ = [
    'scheduler',
    'initialize_interface_tasks',
    'shutdown_interface_tasks',
    'update_lis_sync_task',
    'trigger_onetime_lis_sync',
    'bulk_test_interfaces',
    'generate_interface_statistics'
]
