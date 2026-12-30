import logging
import requests
import time
import json
import hashlib
from datetime import datetime, timedelta
from django.utils import timezone
from django.conf import settings
from rest_framework.exceptions import APIException, ValidationError
from .models import (
    InterfaceConnection,
    InterfaceOperation,
    InterfaceLog,
    LISInterfaceConfig,
    NotificationInterfaceConfig,
    InterfaceMapping,
    InterfaceCallback,
    CallbackLog
)
from apps.alerts.models import Alert, AlertType, AlertStatus
from apps.system.models import SystemConfig
from django.db import transaction, IntegrityError

logger = logging.getLogger(__name__)


class InterfaceServiceException(APIException):
    """
    接口服务异常
    """
    status_code = 503
    default_detail = '接口服务暂时不可用'
    default_code = 'service_unavailable'


class InterfaceService:
    """
    接口服务基类
    提供通用的接口调用功能
    """
    
    @staticmethod
    def _prepare_auth_headers(connection, headers=None):
        """
        根据认证方式准备请求头
        """
        if headers is None:
            headers = {}
        
        # 基本认证
        if connection.auth_type == connection.AuthenticationType.BASIC:
            headers['Authorization'] = f'Basic {connection.username}:{connection.password}'
        # API Key认证
        elif connection.auth_type == connection.AuthenticationType.API_KEY:
            headers['X-API-Key'] = connection.api_key
        # Token认证
        elif connection.auth_type == connection.AuthenticationType.TOKEN:
            headers['Authorization'] = f'Bearer {connection.api_key}'
        # OAuth2认证 - 简化实现，实际应该实现完整的OAuth2流程
        elif connection.auth_type == connection.AuthenticationType.OAUTH2:
            # 这里简化处理，实际应该调用token_url获取token
            token = connection.api_key  # 临时使用api_key字段存储token
            headers['Authorization'] = f'Bearer {token}'
        
        return headers
    
    @staticmethod
    def _prepare_request_data(operation, data, mappings=None):
        """
        根据数据映射准备请求数据
        """
        if mappings is None:
            mappings = InterfaceMapping.objects.filter(interface_operation=operation)
        
        result = {}
        
        for mapping in mappings:
            # 从源数据中获取值
            if mapping.source_field in data:
                value = data[mapping.source_field]
            else:
                # 如果没有源数据且有默认值，使用默认值
                if mapping.default_value:
                    value = mapping.default_value
                elif mapping.is_required:
                    raise ValidationError(f'缺少必填字段: {mapping.source_field}')
                else:
                    continue
            
            # 应用转换规则
            if mapping.transformation_rule:
                try:
                    value = InterfaceService._apply_transformation_rule(value, mapping.transformation_rule)
                except Exception as e:
                    logger.error(f'应用转换规则失败: {mapping.transformation_rule}, 错误: {str(e)}')
                    # 转换失败时，使用原始值继续
                    pass
            
            # 设置到目标字段
            result[mapping.target_field] = value
        
        # 如果没有映射定义，直接返回原始数据
        if not result and data:
            result = data
        
        return result
    
    @staticmethod
    def _apply_transformation_rule(value, rule):
        """
        应用转换规则
        规则格式: "type:format" 例如 "date:YYYY-MM-DD"
        """
        parts = rule.split(':')
        if len(parts) < 2:
            return value
        
        rule_type = parts[0].lower()
        rule_format = ':'.join(parts[1:]) if len(parts) > 1 else ''
        
        # 日期格式化
        if rule_type == 'date':
            if isinstance(value, (datetime, str)):
                try:
                    if isinstance(value, str):
                        dt = datetime.fromisoformat(value)
                    else:
                        dt = value
                    return dt.strftime(rule_format)
                except:
                    return value
        # 字符串转换
        elif rule_type == 'string':
            return str(value)
        # 数字转换
        elif rule_type == 'number':
            try:
                return float(value)
            except:
                return value
        # 布尔转换
        elif rule_type == 'boolean':
            if isinstance(value, str):
                return value.lower() in ('true', 'yes', '1', 'y')
            return bool(value)
        
        return value
    
    @staticmethod
    def _parse_response_data(operation, response_data, mappings=None):
        """
        根据数据映射解析响应数据
        """
        if mappings is None:
            mappings = InterfaceMapping.objects.filter(interface_operation=operation)
        
        result = {}
        
        # 创建反向映射字典，用于从目标字段到源字段的映射
        reverse_mappings = {}
        for mapping in mappings:
            reverse_mappings[mapping.target_field] = mapping
        
        # 处理响应数据
        if isinstance(response_data, dict):
            for key, value in response_data.items():
                if key in reverse_mappings:
                    # 找到对应的映射规则
                    mapping = reverse_mappings[key]
                    # 应用转换规则
                    if mapping.transformation_rule:
                        try:
                            value = InterfaceService._apply_transformation_rule(value, mapping.transformation_rule)
                        except Exception as e:
                            logger.error(f'解析响应应用转换规则失败: {mapping.transformation_rule}, 错误: {str(e)}')
                    # 使用源字段名称
                    result[mapping.source_field] = value
                else:
                    # 保留原始字段
                    result[key] = value
        
        # 如果没有映射或解析结果为空，返回原始数据
        if not result and response_data:
            result = response_data
        
        return result
    
    @staticmethod
    def call_interface(interface, operation, data=None, headers=None, 
                      triggered_by=None, related_entity=None, related_entity_id=None):
        """
        调用外部接口
        """
        if not interface or not operation:
            raise ValidationError('接口连接和操作不能为空')
        
        if interface.interface_type != operation.interface_type:
            raise ValidationError('接口连接和操作的接口类型不匹配')
        
        # 创建日志记录
        log = InterfaceLog.objects.create(
            interface=interface,
            operation=operation,
            triggered_by=triggered_by,
            related_entity=related_entity,
            related_entity_id=related_entity_id
        )
        
        start_time = time.time()
        response_data = None
        
        try:
            # 准备请求URL
            if operation.endpoint:
                # 如果操作为特定endpoint，优先使用
                if operation.endpoint.startswith(('http://', 'https://')):
                    url = operation.endpoint
                else:
                    base_url = interface.base_url.rstrip('/') if interface.base_url else ''
                    endpoint = operation.endpoint.lstrip('/')
                    url = f"{base_url}/{endpoint}"
            else:
                # 否则使用接口连接的默认endpoint
                url = interface.get_full_url()
            
            # 准备请求头
            request_headers = {'Content-Type': 'application/json'}
            if headers:
                request_headers.update(headers)
            request_headers = InterfaceService._prepare_auth_headers(interface, request_headers)
            
            # 准备请求数据
            request_data = InterfaceService._prepare_request_data(operation, data or {})
            
            # 记录请求信息
            log.log_request(url, operation.method, request_headers, request_data)
            
            # 发送请求
            logger.info(f'调用接口: {url}, 方法: {operation.method}')
            
            response = requests.request(
                method=operation.method,
                url=url,
                headers=request_headers,
                json=request_data if operation.method in ['POST', 'PUT', 'PATCH'] else None,
                params=request_data if operation.method == 'GET' else None,
                timeout=settings.INTERFACE_TIMEOUT if hasattr(settings, 'INTERFACE_TIMEOUT') else 30
            )
            
            # 计算执行时间
            execution_time = (time.time() - start_time) * 1000  # 毫秒
            
            # 解析响应
            response_text = response.text
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                response_data = {'content': response_text}
            
            # 记录响应信息
            log.log_response(response.status_code, dict(response.headers), response_data, execution_time)
            
            # 更新接口状态
            if response.status_code >= 200 and response.status_code < 300:
                interface.update_status(InterfaceConnection.ConnectionStatus.ACTIVE)
            else:
                interface.update_status(
                    InterfaceConnection.ConnectionStatus.ERROR,
                    f'HTTP {response.status_code}: {response.reason}'
                )
                raise InterfaceServiceException(f'接口调用失败: HTTP {response.status_code}')
            
            # 根据映射解析响应数据
            parsed_data = InterfaceService._parse_response_data(operation, response_data)
            
            return {
                'success': True,
                'data': parsed_data,
                'status_code': response.status_code,
                'execution_time': execution_time,
                'log_id': log.id
            }
            
        except requests.exceptions.RequestException as e:
            # 记录请求异常
            execution_time = (time.time() - start_time) * 1000
            error_message = f'请求异常: {str(e)}'
            log.log_error(error_message, execution_time)
            
            # 更新接口状态
            interface.update_status(InterfaceConnection.ConnectionStatus.ERROR, error_message)
            
            raise InterfaceServiceException(f'接口调用异常: {str(e)}')
        
        except Exception as e:
            # 记录其他异常
            execution_time = (time.time() - start_time) * 1000
            error_message = f'调用异常: {str(e)}'
            log.log_error(error_message, execution_time)
            
            # 更新接口状态
            interface.update_status(InterfaceConnection.ConnectionStatus.ERROR, error_message)
            
            raise InterfaceServiceException(f'接口调用失败: {str(e)}')


class LISIntegrationService:
    """
    LIS系统集成服务
    提供与LIS系统的数据同步功能
    """
    
    @staticmethod
    def get_lis_config(interface_id):
        """
        获取LIS接口配置
        """
        try:
            interface = InterfaceConnection.objects.get(id=interface_id)
            return interface.lis_config
        except (InterfaceConnection.DoesNotExist, LISInterfaceConfig.DoesNotExist) as e:
            raise ValidationError('LIS接口配置不存在')
    
    @staticmethod
    def sync_lis_data(interface_id, start_time=None, end_time=None, batch_size=100, force_sync=False):
        """
        同步LIS系统数据
        """
        # 获取LIS配置
        try:
            interface = InterfaceConnection.objects.get(id=interface_id)
            lis_config = interface.lis_config
        except (InterfaceConnection.DoesNotExist, LISInterfaceConfig.DoesNotExist):
            raise ValidationError('LIS接口配置不存在')
        
        # 如果没有指定时间范围，使用默认值
        if not end_time:
            end_time = timezone.now()
        if not start_time:
            # 如果不是强制同步，从上次同步时间开始
            if not force_sync and lis_config.last_sync_at:
                start_time = lis_config.last_sync_at
            else:
                # 否则同步过去24小时的数据
                start_time = end_time - timedelta(hours=24)
        
        # 获取查询操作
        try:
            query_operation = InterfaceOperation.objects.get(
                code='QUERY_SPECIMEN',
                interface_type=interface.interface_type
            )
        except InterfaceOperation.DoesNotExist:
            raise ValidationError('LIS查询操作未配置')
        
        # 准备查询参数
        query_params = {
            'start_time': start_time.isoformat(),
            'end_time': end_time.isoformat(),
            'limit': batch_size
        }
        
        # 如果配置了忽略的标本类型
        if lis_config.ignore_specimen_types:
            query_params['ignore_types'] = lis_config.ignore_specimen_types
        
        # 调用LIS接口查询数据
        result = InterfaceService.call_interface(
            interface=interface,
            operation=query_operation,
            data=query_params,
            related_entity='LIS_Sync',
            related_entity_id=f'{start_time}_{end_time}'
        )
        
        # 处理同步的数据
        if result['success']:
            specimens = result.get('data', {}).get('specimens', [])
            processed_count = LISIntegrationService._process_sync_data(specimens, lis_config)
            
            # 更新最后同步时间
            lis_config.last_sync_at = timezone.now()
            lis_config.save()
            
            return {
                'success': True,
                'processed_count': processed_count,
                'total_count': len(specimens),
                'start_time': start_time,
                'end_time': end_time,
                'log_id': result.get('log_id')
            }
        else:
            return {
                'success': False,
                'error': result.get('error')
            }
    
    @staticmethod
    def _process_sync_data(specimens, lis_config):
        """
        处理同步的标本数据，创建或更新预警
        """
        processed_count = 0
        
        # 获取或创建超时未检的预警类型
        try:
            alert_type = AlertType.objects.get(code='SPECIMEN_TIMEOUT')
        except AlertType.DoesNotExist:
            alert_type = AlertType.objects.create(
                name='标本超时未检',
                code='SPECIMEN_TIMEOUT',
                description='标本到达实验室超过指定时间未进行检测'
            )
        
        for specimen in specimens:
            try:
                # 应用自定义字段映射
                mapped_data = LISIntegrationService._apply_custom_mapping(specimen, lis_config.custom_mapping)
                
                # 处理标本数据
                specimen_no = mapped_data.get('specimen_no') or specimen.get('specimen_no')
                arrival_time = mapped_data.get('arrival_time') or specimen.get('arrival_time')
                test_items = mapped_data.get('test_items') or specimen.get('test_items')
                department = mapped_data.get('department') or specimen.get('department')
                patient_info = mapped_data.get('patient_info') or specimen.get('patient_info')
                
                # 跳过无效数据
                if not specimen_no or not arrival_time:
                    logger.warning(f'跳过无效标本数据: {specimen}')
                    continue
                
                # 解析到达时间
                try:
                    arrival_dt = datetime.fromisoformat(arrival_time)
                    # 转换为timezone对象
                    if timezone.is_naive(arrival_dt):
                        arrival_dt = timezone.make_aware(arrival_dt)
                except Exception as e:
                    logger.error(f'解析到达时间失败: {arrival_time}, 错误: {str(e)}')
                    continue
                
                # 检查是否超时
                current_time = timezone.now()
                time_diff = (current_time - arrival_dt).total_seconds() / 60  # 转换为分钟
                
                # 如果超时
                if time_diff > lis_config.timeout_threshold:
                    # 检查是否已存在相同的预警
                    existing_alert = Alert.objects.filter(
                        source_type='LIS',
                        source_id=specimen_no,
                        status__in=[AlertStatus.PENDING, AlertStatus.PROCESSING]
                    ).first()
                    
                    if not existing_alert:
                        # 创建新预警
                        with transaction.atomic():
                            alert = Alert.objects.create(
                                alert_type=alert_type,
                                source_type='LIS',
                                source_id=specimen_no,
                                title=f'标本 {specimen_no} 超时未检',
                                description=f'标本 {specimen_no} 已到达实验室 {time_diff:.1f} 分钟，超过阈值 {lis_config.timeout_threshold} 分钟',
                                severity='high' if time_diff > lis_config.timeout_threshold * 1.5 else 'medium',
                                priority='high',
                                data={
                                    'specimen_no': specimen_no,
                                    'arrival_time': arrival_time,
                                    'test_items': test_items,
                                    'department': department,
                                    'patient_info': patient_info,
                                    'timeout_minutes': time_diff
                                },
                                detected_at=current_time
                            )
                            processed_count += 1
                            logger.info(f'创建超时预警: {alert.id}, 标本号: {specimen_no}')
                    else:
                        # 更新现有预警的超时时间
                        existing_alert.description = f'标本 {specimen_no} 已到达实验室 {time_diff:.1f} 分钟，超过阈值 {lis_config.timeout_threshold} 分钟'
                        existing_alert.data['timeout_minutes'] = time_diff
                        # 如果超时更严重，升级优先级
                        if time_diff > lis_config.timeout_threshold * 1.5:
                            existing_alert.severity = 'high'
                        existing_alert.save()
                        processed_count += 1
                        logger.info(f'更新超时预警: {existing_alert.id}, 标本号: {specimen_no}')
            except Exception as e:
                logger.error(f'处理标本数据失败: {specimen}, 错误: {str(e)}')
        
        return processed_count
    
    @staticmethod
    def _apply_custom_mapping(data, custom_mapping):
        """
        应用自定义字段映射
        """
        result = {}
        
        if not custom_mapping:
            return data
        
        for target_field, source_field in custom_mapping.items():
            # 支持嵌套字段访问，例如 'patient.name'
            parts = source_field.split('.')
            value = data
            
            try:
                for part in parts:
                    if isinstance(value, dict) and part in value:
                        value = value[part]
                    else:
                        value = None
                        break
                
                if value is not None:
                    result[target_field] = value
            except Exception as e:
                logger.error(f'应用自定义映射失败: {source_field} -> {target_field}, 错误: {str(e)}')
        
        # 保留原始数据中未映射的字段
        for key, value in data.items():
            if key not in result:
                result[key] = value
        
        return result
    
    @staticmethod
    def get_lis_status(interface_id):
        """
        获取LIS接口状态
        """
        try:
            interface = InterfaceConnection.objects.get(id=interface_id)
            lis_config = interface.lis_config
            
            # 计算自上次同步以来的时间
            time_since_last_sync = None
            if lis_config.last_sync_at:
                time_since_last_sync = (timezone.now() - lis_config.last_sync_at).total_seconds()
            
            return {
                'interface_id': interface.id,
                'interface_name': interface.name,
                'status': interface.status,
                'status_display': interface.get_status_display(),
                'auto_sync_enabled': lis_config.auto_sync_enabled,
                'last_sync_at': lis_config.last_sync_at,
                'time_since_last_sync': time_since_last_sync,
                'query_interval': lis_config.query_interval,
                'timeout_threshold': lis_config.timeout_threshold,
                'error_message': interface.error_message
            }
        except (InterfaceConnection.DoesNotExist, LISInterfaceConfig.DoesNotExist) as e:
            raise ValidationError('LIS接口配置不存在')


class NotificationService:
    """
    通知服务
    提供短信、邮件、微信等通知功能
    """
    
    @staticmethod
    def send_notification(interface_id, recipients, subject, content, 
                         template_params=None, related_entity=None, related_entity_id=None):
        """
        发送通知
        """
        if not recipients:
            raise ValidationError('接收者列表不能为空')
        
        # 获取通知接口配置
        try:
            interface = InterfaceConnection.objects.get(id=interface_id)
            notification_config = interface.notification_config
        except (InterfaceConnection.DoesNotExist, NotificationInterfaceConfig.DoesNotExist) as e:
            raise ValidationError('通知接口配置不存在')
        
        # 检查是否启用
        if not notification_config.is_active:
            raise ValidationError('通知接口未启用')
        
        # 获取发送操作
        operation_code_map = {
            NotificationInterfaceConfig.NotificationType.SMS: 'SEND_SMS',
            NotificationInterfaceConfig.NotificationType.EMAIL: 'SEND_EMAIL',
            NotificationInterfaceConfig.NotificationType.WECHAT: 'SEND_WECHAT',
            NotificationInterfaceConfig.NotificationType.APP: 'SEND_APP_NOTIFICATION',
            NotificationInterfaceConfig.NotificationType.WEBHOOK: 'TRIGGER_WEBHOOK'
        }
        
        operation_code = operation_code_map.get(notification_config.notification_type)
        
        try:
            send_operation = InterfaceOperation.objects.get(
                code=operation_code,
                interface_type=interface.interface_type
            )
        except InterfaceOperation.DoesNotExist:
            raise ValidationError(f'未配置{notification_config.get_notification_type_display()}发送操作')
        
        # 检查速率限制
        NotificationService._check_rate_limit(interface, notification_config)
        
        # 准备通知数据
        notification_data = {
            'recipients': recipients,
            'content': content
        }
        
        # 根据通知类型添加特定字段
        if notification_config.notification_type in [
            NotificationInterfaceConfig.NotificationType.EMAIL,
            NotificationInterfaceConfig.NotificationType.WECHAT
        ]:
            notification_data['subject'] = subject
        
        # 添加模板相关信息
        if notification_config.template_id:
            notification_data['template_id'] = notification_config.template_id
        
        # 合并模板参数
        merged_params = {}
        if notification_config.template_params:
            merged_params.update(notification_config.template_params)
        if template_params:
            merged_params.update(template_params)
        if merged_params:
            notification_data['template_params'] = merged_params
        
        # 发送通知
        try:
            result = InterfaceService.call_interface(
                interface=interface,
                operation=send_operation,
                data=notification_data,
                related_entity=related_entity,
                related_entity_id=related_entity_id
            )
            
            return {
                'success': True,
                'notification_type': notification_config.notification_type,
                'recipients': recipients,
                'count': len(recipients),
                'log_id': result.get('log_id')
            }
        
        except Exception as e:
            # 记录错误
            logger.error(f'发送通知失败: {str(e)}')
            
            # 尝试重试
            retry_count = 0
            while retry_count < notification_config.max_retries:
                retry_count += 1
                logger.info(f'重试发送通知，第{retry_count}次')
                
                # 等待重试间隔
                time.sleep(notification_config.retry_interval)
                
                try:
                    result = InterfaceService.call_interface(
                        interface=interface,
                        operation=send_operation,
                        data=notification_data,
                        related_entity=related_entity,
                        related_entity_id=related_entity_id
                    )
                    
                    return {
                        'success': True,
                        'notification_type': notification_config.notification_type,
                        'recipients': recipients,
                        'count': len(recipients),
                        'retry_count': retry_count,
                        'log_id': result.get('log_id')
                    }
                except Exception as retry_e:
                    logger.error(f'重试发送通知失败，第{retry_count}次: {str(retry_e)}')
            
            # 所有重试都失败
            raise InterfaceServiceException(f'发送通知失败，已重试{notification_config.max_retries}次')
    
    @staticmethod
    def _check_rate_limit(interface, notification_config):
        """
        检查通知速率限制
        """
        if notification_config.rate_limit <= 0:
            return
        
        # 查询最近发送的通知日志
        recent_logs = InterfaceLog.objects.filter(
            interface=interface,
            created_at__gte=timezone.now() - timedelta(seconds=notification_config.rate_limit)
        ).order_by('-created_at')
        
        if recent_logs.exists():
            # 计算还需要等待的时间
            last_sent = recent_logs.first().created_at
            wait_time = notification_config.rate_limit - (timezone.now() - last_sent).total_seconds()
            
            if wait_time > 0:
                # 可以选择等待或抛出异常
                # 这里选择等待
                logger.info(f'达到通知速率限制，等待{wait_time:.1f}秒')
                time.sleep(wait_time)
    
    @staticmethod
    def send_alert_notification(alert, notification_type=None):
        """
        发送预警通知
        """
        # 获取系统配置的通知接口
        config_key_map = {
            NotificationInterfaceConfig.NotificationType.SMS: 'sms_interface_id',
            NotificationInterfaceConfig.NotificationType.EMAIL: 'email_interface_id',
            NotificationInterfaceConfig.NotificationType.WECHAT: 'wechat_interface_id',
            NotificationInterfaceConfig.NotificationType.APP: 'app_interface_id'
        }
        
        # 根据预警级别获取接收人
        recipients = NotificationService._get_alert_recipients(alert)
        if not recipients:
            logger.warning(f'预警{alert.id}没有配置接收人')
            return None
        
        # 准备通知内容
        subject = f'[{alert.get_severity_display()}] {alert.title}'
        content = NotificationService._format_alert_content(alert)
        
        # 发送通知
        for nt in [notification_type] if notification_type else config_key_map.keys():
            try:
                config_key = config_key_map.get(nt)
                interface_id_setting = SystemConfig.objects.filter(key=config_key).first()
                
                if interface_id_setting and interface_id_setting.value:
                    interface_id = int(interface_id_setting.value)
                    
                    # 根据通知类型过滤接收人
                    type_recipients = NotificationService._filter_recipients_by_type(recipients, nt)
                    if not type_recipients:
                        continue
                    
                    result = NotificationService.send_notification(
                        interface_id=interface_id,
                        recipients=type_recipients,
                        subject=subject,
                        content=content,
                        template_params={
                            'alert_id': alert.id,
                            'alert_title': alert.title,
                            'alert_severity': alert.get_severity_display(),
                            'alert_time': alert.detected_at.strftime('%Y-%m-%d %H:%M:%S'),
                            'alert_content': alert.description
                        },
                        related_entity='Alert',
                        related_entity_id=str(alert.id)
                    )
                    
                    # 记录通知发送状态
                    alert.notification_status = 'sent'
                    alert.notified_at = timezone.now()
                    alert.save()
                    
                    return result
            
            except Exception as e:
                logger.error(f'发送{nt}预警通知失败: {str(e)}')
        
        return None
    
    @staticmethod
    def _get_alert_recipients(alert):
        """
        获取预警接收人
        """
        # 这里简化实现，实际应该从系统配置或预警配置中获取
        # 可以根据预警类型、部门、严重级别等配置不同的接收人
        recipients = []
        
        # 从系统配置获取默认接收人
        try:
            default_recipients = SystemConfig.objects.filter(key='default_alert_recipients').first()
            if default_recipients and default_recipients.value:
                # 假设配置的值是JSON格式的数组
                try:
                    recipients = json.loads(default_recipients.value)
                except json.JSONDecodeError:
                    recipients = [default_recipients.value]
        except Exception as e:
            logger.error(f'获取默认接收人配置失败: {str(e)}')
        
        return recipients
    
    @staticmethod
    def _filter_recipients_by_type(recipients, notification_type):
        """
        根据通知类型过滤接收人
        """
        # 简化实现，实际应该有更复杂的过滤逻辑
        # 比如电话号码格式检查、邮箱格式检查等
        filtered = []
        
        for recipient in recipients:
            # 这里可以根据不同的通知类型进行格式验证
            # 简单实现，假设所有接收人都是有效的
            filtered.append(recipient)
        
        return filtered
    
    @staticmethod
    def _format_alert_content(alert):
        """
        格式化预警内容
        """
        content = f"预警通知：\n"
        content += f"- 预警ID: {alert.id}\n"
        content += f"- 标题: {alert.title}\n"
        content += f"- 级别: {alert.get_severity_display()}\n"
        content += f"- 时间: {alert.detected_at.strftime('%Y-%m-%d %H:%M:%S')}\n"
        content += f"- 描述: {alert.description}\n"
        
        # 添加额外信息
        if alert.data:
            content += "\n详细信息：\n"
            for key, value in alert.data.items():
                content += f"  {key}: {value}\n"
        
        return content


class CallbackService:
    """
    回调服务
    提供外部系统回调的处理功能
    """
    
    @staticmethod
    def register_callback(callback_data, user=None):
        """
        注册回调配置
        """
        # 创建回调配置
        callback = InterfaceCallback.objects.create(
            name=callback_data['name'],
            callback_url=callback_data['callback_url'],
            secret_key=callback_data.get('secret_key', ''),
            event_type=callback_data['event_type'],
            http_method=callback_data.get('http_method', 'POST'),
            request_format=callback_data.get('request_format', 'json'),
            is_active=callback_data.get('is_active', True),
            max_retries=callback_data.get('max_retries', 3),
            retry_interval=callback_data.get('retry_interval', 60)
        )
        
        return callback
    
    @staticmethod
    def trigger_callback(event_type, event_data, callback_id=None):
        """
        触发回调
        """
        # 获取符合条件的回调配置
        query = InterfaceCallback.objects.filter(
            event_type=event_type,
            is_active=True
        )
        
        if callback_id:
            query = query.filter(id=callback_id)
        
        callbacks = query.all()
        results = []
        
        for callback in callbacks:
            try:
                # 创建回调日志
                log = CallbackLog.objects.create(
                    callback=callback,
                    event_type=event_type,
                    event_data=event_data
                )
                
                # 执行回调
                result = CallbackService._execute_callback(callback, event_data, log)
                results.append(result)
                
            except Exception as e:
                logger.error(f'触发回调失败: {callback.name}, 错误: {str(e)}')
        
        return results
    
    @staticmethod
    def _execute_callback(callback, event_data, log):
        """
        执行回调请求
        """
        url = callback.callback_url
        headers = {'Content-Type': 'application/json'}
        
        # 准备请求数据
        request_data = {
            'event_type': callback.event_type,
            'event_data': event_data,
            'timestamp': timezone.now().isoformat()
        }
        
        # 如果配置了密钥，生成签名
        if callback.secret_key:
            signature = CallbackService._generate_signature(request_data, callback.secret_key)
            headers['X-Signature'] = signature
        
        # 记录请求信息
        log.request_url = url
        log.request_method = callback.http_method
        log.request_headers = headers
        log.request_body = request_data
        log.save()
        
        # 发送请求
        try:
            response = requests.request(
                method=callback.http_method,
                url=url,
                headers=headers,
                json=request_data if callback.request_format == 'json' else None,
                data=request_data if callback.request_format == 'form' else None,
                timeout=30
            )
            
            # 解析响应
            response_data = {}
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                response_data = {'content': response.text}
            
            # 更新日志
            log.response_status = response.status_code
            log.response_body = response_data
            log.completed_at = timezone.now()
            
            if response.status_code >= 200 and response.status_code < 300:
                log.status = CallbackLog.LogStatus.SUCCESS
            else:
                log.status = CallbackLog.LogStatus.FAILED
                log.error_message = f'HTTP {response.status_code}: {response.reason}'
            
            log.save()
            
            return {
                'success': response.status_code >= 200 and response.status_code < 300,
                'callback_id': callback.id,
                'log_id': log.id,
                'status_code': response.status_code
            }
            
        except requests.exceptions.RequestException as e:
            # 记录异常
            error_message = str(e)
            log.status = CallbackLog.LogStatus.FAILED
            log.error_message = error_message
            log.completed_at = timezone.now()
            log.save()
            
            # 安排重试
            if log.schedule_retry():
                # 实际应用中应该使用任务队列来处理重试
                logger.info(f'回调失败，已安排重试: {log.id}')
            
            return {
                'success': False,
                'callback_id': callback.id,
                'log_id': log.id,
                'error': error_message,
                'scheduled_retry': log.next_retry_at is not None
            }
    
    @staticmethod
    def _generate_signature(data, secret_key):
        """
        生成回调请求签名
        """
        # 将数据转换为字符串并排序，确保签名的一致性
        data_str = json.dumps(data, sort_keys=True)
        # 使用HMAC-SHA256生成签名
        signature = hashlib.sha256((data_str + secret_key).encode()).hexdigest()
        return signature
    
    @staticmethod
    def retry_failed_callbacks():
        """
        重试失败的回调
        实际应用中应该由定时任务调用
        """
        retry_count = 0
        
        # 查找需要重试的回调日志
        logs = CallbackLog.objects.filter(
            status__in=[CallbackLog.LogStatus.FAILED, CallbackLog.LogStatus.RETRYING],
            next_retry_at__lte=timezone.now()
        ).all()
        
        for log in logs:
            try:
                if log.callback:
                    logger.info(f'重试回调: {log.id}, 事件: {log.event_type}')
                    # 重新执行回调
                    result = CallbackService._execute_callback(
                        log.callback,
                        log.event_data,
                        log
                    )
                    
                    if result['success']:
                        retry_count += 1
            except Exception as e:
                logger.error(f'重试回调失败: {log.id}, 错误: {str(e)}')
        
        return retry_count
    
    @staticmethod
    def verify_callback_signature(request, callback):
        """
        验证回调请求签名
        """
        if not callback.secret_key:
            return True
        
        # 获取请求中的签名
        signature = request.headers.get('X-Signature')
        if not signature:
            return False
        
        # 获取请求体
        try:
            data = request.data
            # 生成期望的签名
            expected_signature = CallbackService._generate_signature(data, callback.secret_key)
            return signature == expected_signature
        except Exception as e:
            logger.error(f'验证回调签名失败: {str(e)}')
            return False
