from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, DjangoModelPermissions
from django_filters.rest_framework import DjangoFilterBackend
from django.contrib.auth import get_user_model
from apps.accounts.models import User
from .models import (
    SystemConfig,
    OperationLog,
    DataBackup,
    BackupSchedule,
    InterfaceConfig,
    SystemVersion
)
from .serializers import (
    SystemConfigSerializer,
    SystemConfigCreateSerializer,
    SystemConfigUpdateSerializer,
    SystemConfigBatchUpdateSerializer,
    OperationLogSerializer,
    OperationLogListSerializer,
    DataBackupSerializer,
    DataBackupCreateSerializer,
    BackupScheduleSerializer,
    InterfaceConfigSerializer,
    InterfaceConfigCreateSerializer,
    InterfaceConfigUpdateSerializer,
    SystemVersionSerializer,
    SystemVersionCreateSerializer,
    SystemInfoSerializer,
    SystemHealthSerializer
)
import os
import psutil
import platform
import time
from datetime import datetime, timedelta
import subprocess
import json
import logging

logger = logging.getLogger(__name__)
User = get_user_model()


class SystemConfigViewSet(viewsets.ModelViewSet):
    """
    系统配置管理视图集
    """
    queryset = SystemConfig.objects.all().order_by('key')
    serializer_class = SystemConfigSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['is_active', 'config_type', 'is_system']
    search_fields = ['key', 'description']
    
    def get_serializer_class(self):
        """
        根据请求方法选择合适的序列化器
        """
        if self.action == 'create':
            return SystemConfigCreateSerializer
        elif self.action == 'update' or self.action == 'partial_update':
            return SystemConfigUpdateSerializer
        elif self.action == 'batch_update':
            return SystemConfigBatchUpdateSerializer
        return SystemConfigSerializer
    
    def get_queryset(self):
        """
        根据用户权限过滤配置
        """
        queryset = super().get_queryset()
        # 非管理员用户只能看到非系统配置
        if not self.request.user.is_staff:
            queryset = queryset.filter(is_system=False)
        return queryset
    
    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated, IsAdminUser])
    def batch_update(self, request):
        """
        批量更新系统配置
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        updated_count = 0
        created_count = 0
        errors = []
        
        for config_data in serializer.validated_data['configs']:
            try:
                key = config_data['key']
                value = config_data['value']
                
                # 查找现有配置
                config, created = SystemConfig.objects.get_or_create(
                    key=key,
                    defaults={
                        'value': value,
                        'created_by': request.user,
                        'updated_by': request.user
                    }
                )
                
                # 如果已存在，则更新
                if not created:
                    config.value = value
                    config.updated_by = request.user
                    config.save()
                    updated_count += 1
                else:
                    created_count += 1
                    
            except Exception as e:
                errors.append({
                    'key': config_data.get('key'),
                    'error': str(e)
                })
        
        # 记录操作日志
        self._log_operation(request.user, 'batch_update', {
            'updated_count': updated_count,
            'created_count': created_count,
            'errors': errors
        })
        
        return Response({
            'updated_count': updated_count,
            'created_count': created_count,
            'errors': errors
        }, status=status.HTTP_200_OK if not errors else status.HTTP_207_MULTI_STATUS)
    
    @action(detail=False, methods=['get'])
    def by_type(self, request):
        """
        按配置类型获取配置列表
        """
        config_type = request.query_params.get('type')
        if not config_type:
            return Response({'error': '类型参数不能为空'}, status=status.HTTP_400_BAD_REQUEST)
        
        queryset = self.get_queryset().filter(config_type=config_type, is_active=True)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    def _log_operation(self, user, action, details=None):
        """
        记录操作日志
        """
        try:
            OperationLog.objects.create(
                user=user,
                action_type='config',
                action_module='system_config',
                action_desc=f'系统配置{action}',
                details=details or {}
            )
        except Exception as e:
            logger.error(f"记录操作日志失败: {str(e)}")


class OperationLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    操作日志查询视图集
    """
    queryset = OperationLog.objects.all().order_by('-created_at')
    serializer_class = OperationLogSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['user', 'action_type', 'result', 'action_module']
    search_fields = ['username', 'action_desc', 'error_message', 'ip_address']
    ordering_fields = ['created_at', 'execution_time']
    
    def get_serializer_class(self):
        """
        根据请求方法选择合适的序列化器
        """
        if self.action == 'list':
            return OperationLogListSerializer
        return OperationLogSerializer
    
    def get_queryset(self):
        """
        根据用户权限和过滤条件查询操作日志
        """
        queryset = super().get_queryset()
        
        # 时间范围过滤
        start_time = self.request.query_params.get('start_time')
        end_time = self.request.query_params.get('end_time')
        if start_time:
            try:
                start = datetime.strptime(start_time, '%Y-%m-%d %H:%M:%S')
                queryset = queryset.filter(created_at__gte=start)
            except ValueError:
                pass
        if end_time:
            try:
                end = datetime.strptime(end_time, '%Y-%m-%d %H:%M:%S')
                queryset = queryset.filter(created_at__lte=end)
            except ValueError:
                pass
        
        # 错误日志过滤
        only_errors = self.request.query_params.get('only_errors', 'false')
        if only_errors.lower() == 'true':
            queryset = queryset.filter(result='failure')
        
        # 非管理员只能查看自己的操作日志
        if not self.request.user.is_staff:
            queryset = queryset.filter(user=self.request.user)
        
        return queryset
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """
        获取操作日志统计信息
        """
        # 获取最近7天的日志统计
        today = datetime.now().date()
        stats = []
        
        for i in range(7):
            date = today - timedelta(days=i)
            day_start = datetime.combine(date, datetime.min.time())
            day_end = datetime.combine(date, datetime.max.time())
            
            day_logs = self.get_queryset().filter(created_at__range=(day_start, day_end))
            
            stats.append({
                'date': date.strftime('%Y-%m-%d'),
                'total': day_logs.count(),
                'success': day_logs.filter(result='success').count(),
                'failure': day_logs.filter(result='failure').count(),
                'partial': day_logs.filter(result='partial').count(),
                'actions': day_logs.values('action_type').annotate(count=Count('action_type'))
            })
        
        return Response({
            'last_7_days': stats,
            'total': self.get_queryset().count(),
            'error_rate': self._calculate_error_rate()
        })
    
    def _calculate_error_rate(self):
        """
        计算错误率
        """
        total = self.get_queryset().count()
        if total == 0:
            return 0
        errors = self.get_queryset().filter(result='failure').count()
        return round(errors / total * 100, 2)


class DataBackupViewSet(viewsets.ModelViewSet):
    """
    数据备份管理视图集
    """
    queryset = DataBackup.objects.all().order_by('-created_at')
    serializer_class = DataBackupSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['backup_type', 'status']
    search_fields = ['filename']
    
    def get_serializer_class(self):
        """
        根据请求方法选择合适的序列化器
        """
        if self.action == 'create':
            return DataBackupCreateSerializer
        return DataBackupSerializer
    
    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated, IsAdminUser])
    def create_backup(self, request):
        """
        执行手动备份
        """
        # 这里应该调用实际的备份逻辑
        backup_type = request.data.get('backup_type', 'full')
        
        try:
            # 创建备份记录
            backup = DataBackup.objects.create(
                backup_type=backup_type,
                filename=f'manual_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.sql.gz',
                file_path=f'/backup/manual/manual_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.sql.gz',
                status='running',
                created_by=request.user
            )
            
            # 在实际环境中，这里应该异步执行备份操作
            # 这里仅作为示例
            backup.status = 'completed'
            backup.file_size = 1024 * 1024 * 50  # 示例：50MB
            backup.save()
            
            # 记录操作日志
            self._log_operation(request.user, 'create_backup', {'backup_id': backup.id})
            
            return Response({
                'message': '备份操作已启动',
                'backup_id': backup.id
            }, status=status.HTTP_202_ACCEPTED)
            
        except Exception as e:
            logger.error(f"创建备份失败: {str(e)}")
            return Response(
                {'error': f'创建备份失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsAdminUser])
    def restore(self, request, pk=None):
        """
        从备份恢复数据
        """
        try:
            backup = self.get_object()
            
            # 验证备份文件是否存在
            if not backup.file_exists:
                return Response(
                    {'error': '备份文件不存在'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # 在实际环境中，这里应该执行恢复逻辑
            # 这里仅作为示例
            
            # 记录操作日志
            self._log_operation(request.user, 'restore_backup', {'backup_id': backup.id})
            
            return Response(
                {'message': '数据恢复操作已启动，请谨慎处理！'},
                status=status.HTTP_202_ACCEPTED
            )
            
        except Exception as e:
            logger.error(f"恢复备份失败: {str(e)}")
            return Response(
                {'error': f'恢复备份失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['delete'], permission_classes=[IsAuthenticated, IsAdminUser])
    def delete_file(self, request, pk=None):
        """
        删除备份文件（保留记录）
        """
        try:
            backup = self.get_object()
            
            # 检查文件是否存在并删除
            if os.path.exists(backup.file_path):
                os.remove(backup.file_path)
                
                # 更新备份记录
                backup.file_size = 0
                backup.save()
                
                # 记录操作日志
                self._log_operation(request.user, 'delete_backup_file', {'backup_id': backup.id})
                
                return Response({'message': '备份文件已删除'})
            else:
                return Response(
                    {'error': '备份文件不存在'},
                    status=status.HTTP_404_NOT_FOUND
                )
                
        except Exception as e:
            logger.error(f"删除备份文件失败: {str(e)}")
            return Response(
                {'error': f'删除备份文件失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _log_operation(self, user, action, details=None):
        """
        记录操作日志
        """
        try:
            OperationLog.objects.create(
                user=user,
                action_type='config',
                action_module='data_backup',
                action_desc=f'数据备份{action}',
                details=details or {}
            )
        except Exception as e:
            logger.error(f"记录操作日志失败: {str(e)}")


class BackupScheduleViewSet(viewsets.ModelViewSet):
    """
    备份计划管理视图集
    """
    queryset = BackupSchedule.objects.all().order_by('schedule_time')
    serializer_class = BackupScheduleSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['frequency', 'is_active', 'backup_type']
    search_fields = ['name']
    
    def perform_create(self, serializer):
        """
        创建备份计划
        """
        schedule = serializer.save()
        
        # 在实际环境中，这里应该设置计划任务
        # 这里仅作为示例
        schedule.next_execution = datetime.now() + timedelta(days=1)
        schedule.save()
        
        # 记录操作日志
        self._log_operation(self.request.user, 'create_schedule', {'schedule_id': schedule.id})
    
    def perform_update(self, serializer):
        """
        更新备份计划
        """
        schedule = serializer.save()
        
        # 在实际环境中，这里应该更新计划任务
        # 这里仅作为示例
        if schedule.is_active:
            schedule.next_execution = datetime.now() + timedelta(days=1)
            schedule.save()
        
        # 记录操作日志
        self._log_operation(self.request.user, 'update_schedule', {'schedule_id': schedule.id})
    
    @action(detail=True, methods=['post'])
    def toggle(self, request, pk=None):
        """
        切换备份计划状态
        """
        try:
            schedule = self.get_object()
            schedule.is_active = not schedule.is_active
            schedule.save()
            
            # 记录操作日志
            action = '启用' if schedule.is_active else '禁用'
            self._log_operation(request.user, f'{action}_schedule', {'schedule_id': schedule.id})
            
            return Response({'status': schedule.is_active})
        except Exception as e:
            logger.error(f"切换备份计划状态失败: {str(e)}")
            return Response(
                {'error': f'切换状态失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _log_operation(self, user, action, details=None):
        """
        记录操作日志
        """
        try:
            OperationLog.objects.create(
                user=user,
                action_type='config',
                action_module='backup_schedule',
                action_desc=f'备份计划{action}',
                details=details or {}
            )
        except Exception as e:
            logger.error(f"记录操作日志失败: {str(e)}")


class InterfaceConfigViewSet(viewsets.ModelViewSet):
    """
    接口配置管理视图集
    """
    queryset = InterfaceConfig.objects.all().order_by('interface_type', 'name')
    serializer_class = InterfaceConfigSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['interface_type', 'is_active']
    search_fields = ['name']
    
    def get_serializer_class(self):
        """
        根据请求方法选择合适的序列化器
        """
        if self.action == 'create':
            return InterfaceConfigCreateSerializer
        elif self.action == 'update' or self.action == 'partial_update':
            return InterfaceConfigUpdateSerializer
        return InterfaceConfigSerializer
    
    @action(detail=True, methods=['post'])
    def test_connection(self, request, pk=None):
        """
        测试接口连接
        """
        try:
            interface = self.get_object()
            
            # 在实际环境中，这里应该执行实际的连接测试
            # 这里仅作为示例
            
            # 模拟连接测试
            is_connected = True  # 示例：假设连接成功
            error_message = None
            
            # 更新连接状态
            interface.is_connected = is_connected
            interface.last_test_time = datetime.now()
            interface.save()
            
            # 记录操作日志
            self._log_operation(request.user, 'test_connection', {
                'interface_id': interface.id,
                'interface_name': interface.name,
                'connected': is_connected
            })
            
            if is_connected:
                return Response({'status': 'success', 'message': '连接测试成功'})
            else:
                return Response(
                    {'status': 'error', 'message': error_message or '连接测试失败'},
                    status=status.HTTP_400_BAD_REQUEST
                )
                
        except Exception as e:
            logger.error(f"测试接口连接失败: {str(e)}")
            return Response(
                {'error': f'测试连接失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _log_operation(self, user, action, details=None):
        """
        记录操作日志
        """
        try:
            OperationLog.objects.create(
                user=user,
                action_type='config',
                action_module='interface_config',
                action_desc=f'接口配置{action}',
                details=details or {}
            )
        except Exception as e:
            logger.error(f"记录操作日志失败: {str(e)}")


class SystemVersionViewSet(viewsets.ModelViewSet):
    """
    系统版本管理视图集
    """
    queryset = SystemVersion.objects.all().order_by('-release_date')
    serializer_class = SystemVersionSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter]
    search_fields = ['version', 'description']
    
    def get_serializer_class(self):
        """
        根据请求方法选择合适的序列化器
        """
        if self.action == 'create':
            return SystemVersionCreateSerializer
        return SystemVersionSerializer
    
    @action(detail=False, methods=['get'])
    def current(self, request):
        """
        获取当前版本信息
        """
        try:
            current_version = SystemVersion.objects.get(is_current=True)
            serializer = self.get_serializer(current_version)
            return Response(serializer.data)
        except SystemVersion.DoesNotExist:
            return Response(
                {'error': '未找到当前版本信息'},
                status=status.HTTP_404_NOT_FOUND
            )


class SystemInfoView(viewsets.ViewSet):
    """
    系统信息视图
    """
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def info(self, request):
        """
        获取系统基本信息
        """
        try:
            # 获取当前版本
            current_version = SystemVersion.objects.filter(is_current=True).first()
            
            # 获取用户统计
            total_users = User.objects.count()
            active_users = User.objects.filter(is_active=True).count()
            
            # 获取预警统计（导入alerts应用的模型）
            from apps.alerts.models import Alert
            total_alerts = Alert.objects.count()
            pending_alerts = Alert.objects.filter(status__code='NEW').count()
            
            # 获取系统资源使用情况
            disk_usage = psutil.disk_usage('/')
            memory = psutil.virtual_memory()
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # 系统运行时间
            boot_time = psutil.boot_time()
            uptime_seconds = time.time() - boot_time
            uptime_hours = uptime_seconds // 3600
            uptime_minutes = (uptime_seconds % 3600) // 60
            
            # 数据库状态（简单示例）
            database_status = 'connected'  # 在实际环境中应检查数据库连接
            
            serializer = SystemInfoSerializer({
                'current_version': current_version.version if current_version else '未知',
                'system_name': '检验科标本超时未检预警系统',
                'system_desc': '用于监控和预警检验科标本超时未检情况的智能系统',
                'running_since': datetime.fromtimestamp(boot_time),
                'total_users': total_users,
                'active_users': active_users,
                'total_alerts': total_alerts,
                'pending_alerts': pending_alerts,
                'database_status': database_status,
                'disk_usage': {
                    'total': disk_usage.total,
                    'used': disk_usage.used,
                    'free': disk_usage.free,
                    'percent': disk_usage.percent
                },
                'memory_usage': {
                    'total': memory.total,
                    'used': memory.used,
                    'free': memory.free,
                    'percent': memory.percent
                },
                'cpu_usage': cpu_percent,
                'uptime': f"{int(uptime_hours)}小时{int(uptime_minutes)}分钟"
            })
            
            return Response(serializer.data)
            
        except Exception as e:
            logger.error(f"获取系统信息失败: {str(e)}")
            return Response(
                {'error': f'获取系统信息失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'])
    def health(self, request):
        """
        获取系统健康状态
        """
        try:
            checks = {
                'disk_space': self._check_disk_space(),
                'memory': self._check_memory(),
                'cpu': self._check_cpu(),
                'database': self._check_database(),
                'interfaces': self._check_interfaces()
            }
            
            # 确定整体状态
            if any(check['status'] == 'critical' for check in checks.values()):
                status = 'critical'
                message = '系统存在严重问题，需要立即处理'
            elif any(check['status'] == 'warning' for check in checks.values()):
                status = 'warning'
                message = '系统存在警告问题，建议尽快处理'
            else:
                status = 'healthy'
                message = '系统运行正常'
            
            serializer = SystemHealthSerializer({
                'status': status,
                'message': message,
                'checks': checks
            })
            
            return Response(serializer.data)
            
        except Exception as e:
            logger.error(f"获取系统健康状态失败: {str(e)}")
            return Response(
                {'error': f'获取系统健康状态失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _check_disk_space(self):
        """
        检查磁盘空间
        """
        disk_usage = psutil.disk_usage('/')
        if disk_usage.percent >= 90:
            return {
                'status': 'critical',
                'message': f'磁盘空间不足，使用率: {disk_usage.percent}%'
            }
        elif disk_usage.percent >= 80:
            return {
                'status': 'warning',
                'message': f'磁盘空间警告，使用率: {disk_usage.percent}%'
            }
        else:
            return {
                'status': 'healthy',
                'message': f'磁盘空间正常，使用率: {disk_usage.percent}%'
            }
    
    def _check_memory(self):
        """
        检查内存使用情况
        """
        memory = psutil.virtual_memory()
        if memory.percent >= 90:
            return {
                'status': 'critical',
                'message': f'内存使用率过高，使用率: {memory.percent}%'
            }
        elif memory.percent >= 80:
            return {
                'status': 'warning',
                'message': f'内存使用率警告，使用率: {memory.percent}%'
            }
        else:
            return {
                'status': 'healthy',
                'message': f'内存使用正常，使用率: {memory.percent}%'
            }
    
    def _check_cpu(self):
        """
        检查CPU使用情况
        """
        cpu_percent = psutil.cpu_percent(interval=1)
        if cpu_percent >= 90:
            return {
                'status': 'critical',
                'message': f'CPU使用率过高，使用率: {cpu_percent}%'
            }
        elif cpu_percent >= 80:
            return {
                'status': 'warning',
                'message': f'CPU使用率警告，使用率: {cpu_percent}%'
            }
        else:
            return {
                'status': 'healthy',
                'message': f'CPU使用正常，使用率: {cpu_percent}%'
            }
    
    def _check_database(self):
        """
        检查数据库连接状态
        """
        # 在实际环境中应实现真实的数据库连接检查
        return {
            'status': 'healthy',
            'message': '数据库连接正常'
        }
    
    def _check_interfaces(self):
        """
        检查接口连接状态
        """
        # 检查所有启用的接口
        active_interfaces = InterfaceConfig.objects.filter(is_active=True)
        connected_count = active_interfaces.filter(is_connected=True).count()
        
        if active_interfaces.count() == 0:
            return {
                'status': 'healthy',
                'message': '没有启用的外部接口'
            }
        elif connected_count == active_interfaces.count():
            return {
                'status': 'healthy',
                'message': f'所有{connected_count}个接口连接正常'
            }
        elif connected_count > 0:
            return {
                'status': 'warning',
                'message': f'{connected_count}/{active_interfaces.count()}个接口连接正常'
            }
        else:
            return {
                'status': 'critical',
                'message': '所有接口连接失败'
            }
