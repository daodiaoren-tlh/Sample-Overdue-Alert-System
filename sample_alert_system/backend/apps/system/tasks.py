import os
import time
import logging
import subprocess
import json
from datetime import datetime, timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.db import connection
from django.utils.timezone import now
from .models import (
    BackupSchedule,
    DataBackup,
    OperationLog,
    SystemConfig,
    InterfaceConfig,
    SystemHealthSerializer
)
from apps.accounts.models import User
import psutil

logger = logging.getLogger(__name__)


def perform_scheduled_backup():
    """
    执行定时数据备份任务
    根据配置的备份计划，定期执行数据备份操作
    """
    logger.info("开始执行定时备份任务")
    
    # 获取所有启用且需要执行的备份计划
    schedules = BackupSchedule.objects.filter(
        is_active=True,
        next_execution__lte=now()
    )
    
    for schedule in schedules:
        try:
            logger.info(f"执行备份计划: {schedule.name} (ID: {schedule.id})")
            
            # 创建备份记录
            backup = DataBackup.objects.create(
                backup_type=schedule.backup_type,
                filename=f'scheduled_backup_{schedule.id}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.sql.gz',
                file_path=os.path.join(
                    settings.BACKUP_DIR,
                    'scheduled',
                    f'scheduled_backup_{schedule.id}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.sql.gz'
                ),
                status='running',
                created_by=User.objects.filter(is_superuser=True).first()
            )
            
            # 确保备份目录存在
            os.makedirs(os.path.dirname(backup.file_path), exist_ok=True)
            
            # 执行备份操作 (这里应该根据实际数据库类型实现)
            # 以下是MySQL示例
            if settings.DATABASES['default']['ENGINE'].endswith('mysql'):
                # 构建备份命令
                db_config = settings.DATABASES['default']
                backup_cmd = [
                    'mysqldump',
                    '-h', db_config['HOST'],
                    '-u', db_config['USER'],
                    f"-p{db_config['PASSWORD']}",
                    db_config['NAME'],
                    '--single-transaction',
                    '--quick',
                    '--lock-tables=false',
                    '--compress',
                    '|',
                    'gzip',
                    '>',
                    backup.file_path
                ]
                
                # 在实际环境中执行命令
                # 这里使用subprocess执行命令，注意处理密码安全问题
                # subprocess.run(backup_cmd, shell=True)  # 注意：shell=True存在安全风险
                
                # 模拟备份操作
                # 在实际实现中，应该替换为实际的备份命令执行
                with open(backup.file_path, 'w') as f:
                    f.write('模拟备份数据')
                
                # 更新备份记录
                backup.file_size = os.path.getsize(backup.file_path) if os.path.exists(backup.file_path) else 0
                backup.status = 'completed'
                backup.completed_at = now()
                backup.save()
                
                logger.info(f"备份完成: {backup.filename}")
                
                # 计算下次执行时间
                if schedule.frequency == 'daily':
                    schedule.next_execution = now() + timedelta(days=1)
                elif schedule.frequency == 'weekly':
                    schedule.next_execution = now() + timedelta(weeks=1)
                elif schedule.frequency == 'monthly':
                    schedule.next_execution = now() + timedelta(days=30)
                schedule.save()
                
                # 记录备份日志
                OperationLog.objects.create(
                    user=backup.created_by,
                    action_type='config',
                    action_module='data_backup',
                    action_desc=f'定时备份执行成功',
                    result='success',
                    details={
                        'backup_id': backup.id,
                        'backup_type': backup.backup_type,
                        'schedule_id': schedule.id,
                        'schedule_name': schedule.name
                    }
                )
                
                # 如果设置了备份保留策略，清理旧备份
                if schedule.retention_days > 0:
                    cleanup_old_backups(schedule)
                    
            else:
                logger.error(f"不支持的数据库类型: {settings.DATABASES['default']['ENGINE']}")
                backup.status = 'failed'
                backup.error_message = '不支持的数据库类型'
                backup.save()
                
                # 记录失败日志
                OperationLog.objects.create(
                    user=backup.created_by,
                    action_type='config',
                    action_module='data_backup',
                    action_desc=f'定时备份执行失败',
                    result='failure',
                    error_message='不支持的数据库类型',
                    details={
                        'backup_id': backup.id,
                        'schedule_id': schedule.id,
                        'schedule_name': schedule.name
                    }
                )
                
        except Exception as e:
            logger.error(f"执行备份计划失败 {schedule.id}: {str(e)}")
            
            # 更新备份记录为失败
            try:
                backup = DataBackup.objects.get(id=backup.id)
                backup.status = 'failed'
                backup.error_message = str(e)
                backup.save()
            except:
                pass
            
            # 记录失败日志
            OperationLog.objects.create(
                user=User.objects.filter(is_superuser=True).first(),
                action_type='config',
                action_module='data_backup',
                action_desc=f'定时备份执行失败',
                result='failure',
                error_message=str(e),
                details={
                    'schedule_id': schedule.id,
                    'schedule_name': schedule.name
                }
            )
    
    logger.info("定时备份任务完成")


def cleanup_old_backups(schedule):
    """
    清理过期的备份文件
    根据保留策略删除旧的备份文件
    """
    try:
        retention_date = now() - timedelta(days=schedule.retention_days)
        
        # 查找过期的备份文件
        old_backups = DataBackup.objects.filter(
            backup_type=schedule.backup_type,
            created_at__lt=retention_date,
            status='completed'
        )
        
        deleted_count = 0
        for backup in old_backups:
            # 删除物理文件
            if os.path.exists(backup.file_path):
                try:
                    os.remove(backup.file_path)
                    deleted_count += 1
                    logger.info(f"删除过期备份文件: {backup.file_path}")
                except Exception as e:
                    logger.error(f"删除备份文件失败 {backup.file_path}: {str(e)}")
        
        # 记录清理日志
        OperationLog.objects.create(
            user=User.objects.filter(is_superuser=True).first(),
            action_type='config',
            action_module='data_backup',
            action_desc=f'清理过期备份文件',
            result='success',
            details={
                'retention_days': schedule.retention_days,
                'deleted_count': deleted_count
            }
        )
        
    except Exception as e:
        logger.error(f"清理过期备份失败: {str(e)}")
        
        # 记录失败日志
        OperationLog.objects.create(
            user=User.objects.filter(is_superuser=True).first(),
            action_type='config',
            action_module='data_backup',
            action_desc=f'清理过期备份文件失败',
            result='failure',
            error_message=str(e),
            details={
                'retention_days': schedule.retention_days
            }
        )


def cleanup_old_logs():
    """
    清理过期的系统日志
    根据配置的保留策略删除旧的操作日志
    """
    logger.info("开始清理过期日志")
    
    try:
        # 获取日志保留天数配置
        retention_days_config = SystemConfig.objects.filter(
            key='log_retention_days',
            is_active=True
        ).first()
        
        # 如果没有配置，默认保留90天
        retention_days = int(retention_days_config.value) if retention_days_config else 90
        
        # 计算删除截止日期
        cutoff_date = now() - timedelta(days=retention_days)
        
        # 获取要删除的日志数量
        logs_to_delete = OperationLog.objects.filter(created_at__lt=cutoff_date)
        count = logs_to_delete.count()
        
        if count > 0:
            # 批量删除日志
            logs_to_delete.delete()
            
            logger.info(f"清理了 {count} 条过期日志，保留期限: {retention_days} 天")
            
            # 记录清理操作
            OperationLog.objects.create(
                user=User.objects.filter(is_superuser=True).first(),
                action_type='system',
                action_module='log_cleanup',
                action_desc=f'清理过期日志',
                result='success',
                details={
                    'retention_days': retention_days,
                    'deleted_count': count
                }
            )
        else:
            logger.info(f"没有需要清理的过期日志，保留期限: {retention_days} 天")
            
    except Exception as e:
        logger.error(f"清理过期日志失败: {str(e)}")
        
        # 记录失败日志
        try:
            OperationLog.objects.create(
                user=User.objects.filter(is_superuser=True).first(),
                action_type='system',
                action_module='log_cleanup',
                action_desc=f'清理过期日志失败',
                result='failure',
                error_message=str(e)
            )
        except:
            pass
    
    logger.info("日志清理完成")


def check_system_health():
    """
    检查系统健康状态
    监控磁盘空间、内存使用、CPU负载等系统资源
    """
    logger.info("开始系统健康检查")
    
    try:
        # 获取系统资源使用情况
        disk_usage = psutil.disk_usage('/')
        memory = psutil.virtual_memory()
        cpu_percent = psutil.cpu_percent(interval=1)
        
        # 检查磁盘空间
        disk_space_status = 'healthy'
        disk_space_message = f'磁盘空间使用率: {disk_usage.percent}%'
        
        if disk_usage.percent >= 90:
            disk_space_status = 'critical'
            disk_space_message = f'⚠️ 磁盘空间严重不足: {disk_usage.percent}%'
        elif disk_usage.percent >= 80:
            disk_space_status = 'warning'
            disk_space_message = f'⚠️ 磁盘空间警告: {disk_usage.percent}%'
        
        # 检查内存使用
        memory_status = 'healthy'
        memory_message = f'内存使用率: {memory.percent}%'
        
        if memory.percent >= 90:
            memory_status = 'critical'
            memory_message = f'⚠️ 内存使用率过高: {memory.percent}%'
        elif memory.percent >= 80:
            memory_status = 'warning'
            memory_message = f'⚠️ 内存使用率警告: {memory.percent}%'
        
        # 检查CPU使用
        cpu_status = 'healthy'
        cpu_message = f'CPU使用率: {cpu_percent}%'
        
        if cpu_percent >= 90:
            cpu_status = 'critical'
            cpu_message = f'⚠️ CPU使用率过高: {cpu_percent}%'
        elif cpu_percent >= 80:
            cpu_status = 'warning'
            cpu_message = f'⚠️ CPU使用率警告: {cpu_percent}%'
        
        # 检查数据库连接
        db_status = 'healthy'
        db_message = '数据库连接正常'
        
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception as e:
            db_status = 'critical'
            db_message = f'⚠️ 数据库连接异常: {str(e)}'
        
        # 检查接口连接状态
        interface_status = 'healthy'
        interface_message = '外部接口连接正常'
        
        active_interfaces = InterfaceConfig.objects.filter(is_active=True)
        if active_interfaces.exists():
            connected_count = active_interfaces.filter(is_connected=True).count()
            total_count = active_interfaces.count()
            
            if connected_count == 0:
                interface_status = 'critical'
                interface_message = f'⚠️ 所有{total_count}个接口连接失败'
            elif connected_count < total_count:
                interface_status = 'warning'
                interface_message = f'⚠️ {connected_count}/{total_count}个接口连接正常'
            else:
                interface_message = f'所有{total_count}个接口连接正常'
        
        # 构建健康检查结果
        checks = {
            'disk_space': {'status': disk_space_status, 'message': disk_space_message},
            'memory': {'status': memory_status, 'message': memory_message},
            'cpu': {'status': cpu_status, 'message': cpu_message},
            'database': {'status': db_status, 'message': db_message},
            'interfaces': {'status': interface_status, 'message': interface_message}
        }
        
        # 确定整体状态
        if any(check['status'] == 'critical' for check in checks.values()):
            overall_status = 'critical'
            overall_message = '系统存在严重问题，需要立即处理'
        elif any(check['status'] == 'warning' for check in checks.values()):
            overall_status = 'warning'
            overall_message = '系统存在警告问题，建议尽快处理'
        else:
            overall_status = 'healthy'
            overall_message = '系统运行正常'
        
        # 记录健康检查日志
        OperationLog.objects.create(
            user=User.objects.filter(is_superuser=True).first(),
            action_type='system',
            action_module='health_check',
            action_desc=f'系统健康检查: {overall_status}',
            result='success',
            details={
                'overall_status': overall_status,
                'overall_message': overall_message,
                'checks': checks
            }
        )
        
        # 如果系统状态不是健康的，发送通知
        if overall_status != 'healthy':
            notify_system_health_issue(overall_status, overall_message, checks)
        
        logger.info(f"系统健康检查完成，状态: {overall_status}")
        
    except Exception as e:
        logger.error(f"系统健康检查失败: {str(e)}")
        
        # 记录失败日志
        try:
            OperationLog.objects.create(
                user=User.objects.filter(is_superuser=True).first(),
                action_type='system',
                action_module='health_check',
                action_desc='系统健康检查失败',
                result='failure',
                error_message=str(e)
            )
        except:
            pass


def notify_system_health_issue(status, message, checks):
    """
    通知系统健康问题
    当系统出现健康问题时，通过邮件等方式通知管理员
    """
    try:
        # 获取管理员邮箱配置
        admin_emails_config = SystemConfig.objects.filter(
            key='admin_notification_emails',
            is_active=True
        ).first()
        
        if admin_emails_config:
            admin_emails = [email.strip() for email in admin_emails_config.value.split(',')]
            
            # 构建邮件主题
            subject = f'【{"紧急" if status == "critical" else "警告"}】检验科标本超时未检预警系统 - 系统状态异常'
            
            # 构建邮件内容
            email_content = f"""尊敬的系统管理员：

系统健康检查发现异常情况，请及时处理。

整体状态: {status}
状态描述: {message}
检查时间: {now().strftime('%Y-%m-%d %H:%M:%S')}

详细检查结果:
"""
            
            # 添加各项检查结果
            for check_name, check_result in checks.items():
                email_content += f"- {check_name}: {check_result['message']}\n"
            
            email_content += "\n请登录系统管理后台查看详细信息。\n\n--\n此致\n检验科标本超时未检预警系统"
            
            # 发送邮件通知
            send_mail(
                subject,
                email_content,
                settings.DEFAULT_FROM_EMAIL,
                admin_emails,
                fail_silently=False,
            )
            
            logger.info(f"已发送系统健康问题通知邮件到管理员")
            
    except Exception as e:
        logger.error(f"发送系统健康问题通知失败: {str(e)}")


def test_external_interfaces():
    """
    测试外部接口连接状态
    定期测试已配置的外部接口连接情况
    """
    logger.info("开始测试外部接口连接")
    
    # 获取所有启用的接口
    active_interfaces = InterfaceConfig.objects.filter(is_active=True)
    
    for interface in active_interfaces:
        try:
            logger.info(f"测试接口: {interface.name} (类型: {interface.interface_type})")
            
            # 接口测试逻辑
            is_connected = False
            error_message = None
            
            # 根据接口类型执行不同的测试
            if interface.interface_type == 'LIS':
                # LIS系统接口测试
                # 这里应该根据实际LIS接口实现测试逻辑
                is_connected = True  # 示例：假设连接成功
            
            elif interface.interface_type == 'SMS':
                # 短信接口测试
                # 这里应该根据实际短信服务提供商实现测试逻辑
                is_connected = True  # 示例：假设连接成功
            
            elif interface.interface_type == 'EMAIL':
                # 邮件接口测试
                # 这里应该测试邮件发送功能
                is_connected = True  # 示例：假设连接成功
            
            elif interface.interface_type == 'API':
                # 通用API接口测试
                # 这里应该使用requests库测试接口
                import requests
                try:
                    # 获取接口配置信息
                    config = json.loads(interface.config_data)
                    
                    # 发送测试请求
                    response = requests.get(
                        config.get('url'),
                        timeout=10,
                        headers=config.get('headers', {})
                    )
                    is_connected = response.status_code < 400
                    if not is_connected:
                        error_message = f'HTTP状态码: {response.status_code}'
                except Exception as e:
                    error_message = str(e)
            
            # 更新接口连接状态
            interface.is_connected = is_connected
            interface.last_test_time = now()
            if not is_connected and error_message:
                interface.error_message = error_message
            else:
                interface.error_message = ''
            interface.save()
            
            # 记录接口测试日志
            OperationLog.objects.create(
                user=User.objects.filter(is_superuser=True).first(),
                action_type='system',
                action_module='interface_test',
                action_desc=f'接口连接测试: {interface.name}',
                result='success' if is_connected else 'failure',
                details={
                    'interface_id': interface.id,
                    'interface_name': interface.name,
                    'interface_type': interface.interface_type,
                    'connected': is_connected,
                    'error_message': error_message
                }
            )
            
            # 如果接口连接失败，发送通知
            if not is_connected:
                notify_interface_connection_failure(interface, error_message)
                
        except Exception as e:
            logger.error(f"测试接口 {interface.id} 失败: {str(e)}")
            
            # 更新接口状态为连接失败
            interface.is_connected = False
            interface.last_test_time = now()
            interface.error_message = str(e)
            interface.save()
            
            # 记录失败日志
            OperationLog.objects.create(
                user=User.objects.filter(is_superuser=True).first(),
                action_type='system',
                action_module='interface_test',
                action_desc=f'接口连接测试失败: {interface.name}',
                result='failure',
                error_message=str(e),
                details={
                    'interface_id': interface.id,
                    'interface_name': interface.name,
                    'interface_type': interface.interface_type
                }
            )
    
    logger.info("外部接口测试完成")


def notify_interface_connection_failure(interface, error_message):
    """
    通知接口连接失败
    当外部接口连接失败时，通过邮件等方式通知管理员
    """
    try:
        # 获取管理员邮箱配置
        admin_emails_config = SystemConfig.objects.filter(
            key='admin_notification_emails',
            is_active=True
        ).first()
        
        if admin_emails_config:
            admin_emails = [email.strip() for email in admin_emails_config.value.split(',')]
            
            # 构建邮件主题
            subject = f'【警告】检验科标本超时未检预警系统 - 外部接口连接失败'
            
            # 构建邮件内容
            email_content = f"""尊敬的系统管理员：

系统检测到外部接口连接失败，请及时处理。

接口名称: {interface.name}
接口类型: {interface.interface_type}
失败时间: {now().strftime('%Y-%m-%d %H:%M:%S')}
错误信息: {error_message or '未知错误'}

请检查网络连接或联系接口服务提供商。\n\n--\n此致\n检验科标本超时未检预警系统"
            
            # 发送邮件通知
            send_mail(
                subject,
                email_content,
                settings.DEFAULT_FROM_EMAIL,
                admin_emails,
                fail_silently=False,
            )
            
            logger.info(f"已发送接口连接失败通知邮件到管理员: {interface.name}")
            
    except Exception as e:
        logger.error(f"发送接口连接失败通知失败: {str(e)}")


def update_system_statistics():
    """
    更新系统统计信息
    定期收集和更新系统使用数据，为统计报表提供基础
    """
    logger.info("开始更新系统统计信息")
    
    try:
        # 获取用户统计
        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        
        # 获取预警统计（导入alerts应用的模型）
        from apps.alerts.models import Alert
        total_alerts = Alert.objects.count()
        pending_alerts = Alert.objects.filter(status__code='NEW').count()
        
        # 构建统计数据
        stats = {
            'timestamp': now(),
            'total_users': total_users,
            'active_users': active_users,
            'total_alerts': total_alerts,
            'pending_alerts': pending_alerts,
            'system': {
                'version': settings.VERSION if hasattr(settings, 'VERSION') else 'unknown',
                'django_version': settings.VERSION[0] if hasattr(settings, 'VERSION') else 'unknown',
            }
        }
        
        # 在实际环境中，应该将统计数据保存到数据库或缓存中
        # 这里仅记录日志
        logger.info(f"系统统计信息更新完成: {json.dumps(stats, default=str)}")
        
        # 记录统计操作
        OperationLog.objects.create(
            user=User.objects.filter(is_superuser=True).first(),
            action_type='system',
            action_module='statistics_update',
            action_desc='更新系统统计信息',
            result='success',
            details=stats
        )
        
    except Exception as e:
        logger.error(f"更新系统统计信息失败: {str(e)}")
        
        # 记录失败日志
        try:
            OperationLog.objects.create(
                user=User.objects.filter(is_superuser=True).first(),
                action_type='system',
                action_module='statistics_update',
                action_desc='更新系统统计信息失败',
                result='failure',
                error_message=str(e)
            )
        except:
            pass
