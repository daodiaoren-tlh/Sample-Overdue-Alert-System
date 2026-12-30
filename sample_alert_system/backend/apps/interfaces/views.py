import logging
from rest_framework import viewsets, permissions, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, APIException
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
from django.db import transaction

from .models import (
    InterfaceType,
    InterfaceConnection,
    InterfaceOperation,
    InterfaceLog,
    LISInterfaceConfig,
    NotificationInterfaceConfig,
    InterfaceMapping,
    InterfaceCallback,
    CallbackLog
)
from .serializers import (
    InterfaceTypeSerializer,
    InterfaceConnectionSerializer,
    InterfaceConnectionCreateUpdateSerializer,
    InterfaceOperationSerializer,
    InterfaceLogSerializer,
    InterfaceLogListSerializer,
    LISInterfaceConfigSerializer,
    NotificationInterfaceConfigSerializer,
    InterfaceMappingSerializer,
    InterfaceCallbackSerializer,
    CallbackLogSerializer,
    CallbackLogListSerializer,
    InterfaceTestRequestSerializer,
    LISDataSyncRequestSerializer,
    NotificationSendRequestSerializer
)
from .services import (
    InterfaceService,
    InterfaceServiceException,
    LISIntegrationService,
    NotificationService,
    CallbackService
)

logger = logging.getLogger(__name__)


class InterfaceTypeViewSet(viewsets.ModelViewSet):
    """
    接口类型管理视图集
    """
    queryset = InterfaceType.objects.all()
    serializer_class = InterfaceTypeSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['code', 'name', 'status']
    search_fields = ['code', 'name', 'description']
    
    def perform_create(self, serializer):
        # 确保code唯一性
        code = serializer.validated_data.get('code')
        if InterfaceType.objects.filter(code=code).exists():
            raise ValidationError(f'接口类型代码 {code} 已存在')
        serializer.save(created_by=self.request.user)
    
    def perform_update(self, serializer):
        # 不允许修改code
        if 'code' in serializer.validated_data:
            current_code = self.get_object().code
            new_code = serializer.validated_data['code']
            if current_code != new_code:
                raise ValidationError('接口类型代码不允许修改')
        serializer.save(updated_by=self.request.user)
    
    def get_permissions(self):
        # 读取操作允许所有已认证用户
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        # 写入操作需要管理员权限
        return [permissions.IsAdminUser()]


class InterfaceConnectionViewSet(viewsets.ModelViewSet):
    """
    接口连接配置管理视图集
    """
    queryset = InterfaceConnection.objects.select_related('interface_type').all()
    serializer_class = InterfaceConnectionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['interface_type', 'name', 'status', 'auth_type']
    search_fields = ['name', 'description', 'base_url']
    
    def get_serializer_class(self):
        # 创建和更新时使用更详细的序列化器
        if self.action in ['create', 'update', 'partial_update']:
            return InterfaceConnectionCreateUpdateSerializer
        return InterfaceConnectionSerializer
    
    @transaction.atomic
    def perform_create(self, serializer):
        # 创建接口连接
        connection = serializer.save(created_by=self.request.user)
        
        # 根据接口类型创建相应的配置
        interface_type = connection.interface_type
        
        if interface_type.code == 'LIS':
            # 创建LIS接口配置
            LISInterfaceConfig.objects.create(interface=connection)
        elif interface_type.code in ['SMS', 'EMAIL', 'WECHAT', 'APP', 'WEBHOOK']:
            # 创建通知接口配置
            NotificationInterfaceConfig.objects.create(
                interface=connection,
                notification_type=NotificationInterfaceConfig.NotificationType.from_code(interface_type.code)
            )
    
    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def test_connection(self, request, pk=None):
        """
        测试接口连接
        """
        connection = self.get_object()
        
        # 获取测试操作或使用默认GET操作
        try:
            test_operation = InterfaceOperation.objects.get(
                code='TEST_CONNECTION',
                interface_type=connection.interface_type
            )
        except InterfaceOperation.DoesNotExist:
            # 创建临时测试操作
            test_operation = InterfaceOperation.objects.create(
                name='测试连接',
                code='TEST_CONNECTION',
                interface_type=connection.interface_type,
                method='GET',
                description='用于测试接口连接的临时操作'
            )
        
        try:
            # 调用测试接口
            result = InterfaceService.call_interface(
                interface=connection,
                operation=test_operation,
                triggered_by=self.request.user
            )
            
            return Response({
                'success': True,
                'message': '接口连接测试成功',
                'execution_time': result.get('execution_time'),
                'log_id': result.get('log_id')
            }, status=status.HTTP_200_OK)
            
        except InterfaceServiceException as e:
            # 连接失败但更新状态
            return Response({
                'success': False,
                'message': str(e),
                'status': connection.status,
                'status_display': connection.get_status_display()
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            logger.error(f'测试接口连接失败: {str(e)}')
            return Response({
                'success': False,
                'message': f'测试失败: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdminUser])
    def toggle_status(self, request, pk=None):
        """
        切换接口连接状态
        """
        connection = self.get_object()
        
        if connection.status == InterfaceConnection.ConnectionStatus.ACTIVE:
            connection.status = InterfaceConnection.ConnectionStatus.INACTIVE
            message = '接口已停用'
        else:
            connection.status = InterfaceConnection.ConnectionStatus.ACTIVE
            message = '接口已启用'
        
        connection.save(update_fields=['status'])
        
        return Response({
            'success': True,
            'message': message,
            'status': connection.status,
            'status_display': connection.get_status_display()
        })
    
    def get_permissions(self):
        # 读取操作允许所有已认证用户
        if self.action in ['list', 'retrieve', 'test_connection']:
            return [permissions.IsAuthenticated()]
        # 写入操作需要管理员权限
        return [permissions.IsAdminUser()]


class InterfaceOperationViewSet(viewsets.ModelViewSet):
    """
    接口操作管理视图集
    """
    queryset = InterfaceOperation.objects.select_related('interface_type').all()
    serializer_class = InterfaceOperationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['interface_type', 'method', 'status']
    search_fields = ['name', 'code', 'description']
    
    def perform_create(self, serializer):
        # 确保同一接口类型下code唯一性
        interface_type = serializer.validated_data.get('interface_type')
        code = serializer.validated_data.get('code')
        
        if InterfaceOperation.objects.filter(interface_type=interface_type, code=code).exists():
            raise ValidationError(f'在接口类型 {interface_type.name} 下，操作代码 {code} 已存在')
        
        serializer.save(created_by=self.request.user)
    
    def perform_update(self, serializer):
        # 不允许修改code
        if 'code' in serializer.validated_data:
            current_code = self.get_object().code
            new_code = serializer.validated_data['code']
            if current_code != new_code:
                raise ValidationError('接口操作代码不允许修改')
        serializer.save(updated_by=self.request.user)
    
    def get_permissions(self):
        # 读取操作允许所有已认证用户
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        # 写入操作需要管理员权限
        return [permissions.IsAdminUser()]


class InterfaceLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    接口调用日志视图集
    """
    queryset = InterfaceLog.objects.select_related('interface', 'operation', 'triggered_by').all()
    serializer_class = InterfaceLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['interface', 'operation', 'triggered_by', 'status', 'created_at']
    search_fields = ['related_entity', 'related_entity_id', 'request_url']
    ordering_fields = ['created_at', 'execution_time', 'status']
    ordering = ['-created_at']
    
    def get_serializer_class(self):
        # 列表视图使用简化的序列化器
        if self.action == 'list':
            return InterfaceLogListSerializer
        return InterfaceLogSerializer
    
    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def statistics(self, request):
        """
        获取接口调用统计信息
        """
        from django.db.models import Count, Avg
        
        # 按接口统计
        interface_stats = InterfaceLog.objects.values('interface__name').annotate(
            total=Count('id'),
            success=Count('id', filter=models.Q(status=InterfaceLog.LogStatus.SUCCESS)),
            failed=Count('id', filter=models.Q(status=InterfaceLog.LogStatus.FAILED)),
            avg_time=Avg('execution_time')
        ).order_by('-total')
        
        # 按操作统计
        operation_stats = InterfaceLog.objects.values('operation__name').annotate(
            total=Count('id'),
            success=Count('id', filter=models.Q(status=InterfaceLog.LogStatus.SUCCESS)),
            failed=Count('id', filter=models.Q(status=InterfaceLog.LogStatus.FAILED)),
            avg_time=Avg('execution_time')
        ).order_by('-total')
        
        # 按日期统计
        daily_stats = InterfaceLog.objects.extra({
            'date': models.functions.TruncDate('created_at')
        }).values('date').annotate(
            total=Count('id'),
            success=Count('id', filter=models.Q(status=InterfaceLog.LogStatus.SUCCESS)),
            failed=Count('id', filter=models.Q(status=InterfaceLog.LogStatus.FAILED))
        ).order_by('-date')[:30]  # 最近30天
        
        return Response({
            'interface_stats': list(interface_stats),
            'operation_stats': list(operation_stats),
            'daily_stats': list(daily_stats)
        })
    
    @action(detail=True, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def retry(self, request, pk=None):
        """
        重试失败的接口调用
        """
        log = self.get_object()
        
        if log.status == InterfaceLog.LogStatus.SUCCESS:
            return Response({
                'success': False,
                'message': '成功的接口调用无需重试'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # 重新调用接口
            result = InterfaceService.call_interface(
                interface=log.interface,
                operation=log.operation,
                data=log.request_data,
                triggered_by=self.request.user,
                related_entity=log.related_entity,
                related_entity_id=log.related_entity_id
            )
            
            return Response({
                'success': True,
                'message': '接口重调用成功',
                'new_log_id': result.get('log_id')
            })
            
        except Exception as e:
            return Response({
                'success': False,
                'message': f'接口重调用失败: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class LISInterfaceConfigViewSet(viewsets.ModelViewSet):
    """
    LIS接口配置视图集
    """
    queryset = LISInterfaceConfig.objects.select_related('interface').all()
    serializer_class = LISInterfaceConfigSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def perform_update(self, serializer):
        config = serializer.save()
        
        # 如果启用了自动同步，记录更新
        if config.auto_sync_enabled:
            logger.info(f'LIS接口 {config.interface.name} 已启用自动同步，查询间隔: {config.query_interval}秒')
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def sync_now(self, request, pk=None):
        """
        立即同步LIS数据
        """
        config = self.get_object()
        
        # 获取请求参数
        serializer = LISDataSyncRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        start_time = serializer.validated_data.get('start_time')
        end_time = serializer.validated_data.get('end_time')
        batch_size = serializer.validated_data.get('batch_size', 100)
        force_sync = serializer.validated_data.get('force_sync', False)
        
        try:
            # 执行同步
            result = LISIntegrationService.sync_lis_data(
                interface_id=config.interface.id,
                start_time=start_time,
                end_time=end_time,
                batch_size=batch_size,
                force_sync=force_sync
            )
            
            return Response(result, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f'同步LIS数据失败: {str(e)}')
            return Response({
                'success': False,
                'message': f'同步失败: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def status(self, request, pk=None):
        """
        获取LIS接口状态
        """
        config = self.get_object()
        
        try:
            status_info = LISIntegrationService.get_lis_status(config.interface.id)
            return Response(status_info)
        except Exception as e:
            return Response({
                'success': False,
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdminUser])
    def toggle_auto_sync(self, request, pk=None):
        """
        切换自动同步状态
        """
        config = self.get_object()
        
        config.auto_sync_enabled = not config.auto_sync_enabled
        config.save(update_fields=['auto_sync_enabled'])
        
        return Response({
            'success': True,
            'auto_sync_enabled': config.auto_sync_enabled,
            'message': '自动同步已' + ('启用' if config.auto_sync_enabled else '禁用')
        })
    
    def get_permissions(self):
        # 读取操作允许所有已认证用户
        if self.action in ['list', 'retrieve', 'status']:
            return [permissions.IsAuthenticated()]
        # 写入操作和立即同步需要管理员权限
        return [permissions.IsAdminUser()]


class NotificationInterfaceConfigViewSet(viewsets.ModelViewSet):
    """
    通知接口配置视图集
    """
    queryset = NotificationInterfaceConfig.objects.select_related('interface').all()
    serializer_class = NotificationInterfaceConfigSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['notification_type', 'is_active']
    
    def perform_update(self, serializer):
        serializer.save()
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def test_send(self, request, pk=None):
        """
        测试发送通知
        """
        config = self.get_object()
        
        # 验证必要参数
        serializer = NotificationSendRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        recipients = serializer.validated_data.get('recipients')
        subject = serializer.validated_data.get('subject', '测试通知')
        content = serializer.validated_data.get('content', '这是一条测试通知消息')
        
        try:
            # 发送测试通知
            result = NotificationService.send_notification(
                interface_id=config.interface.id,
                recipients=recipients,
                subject=subject,
                content=content,
                related_entity='TEST',
                related_entity_id='notification_test'
            )
            
            return Response({
                'success': True,
                'message': '测试通知发送成功',
                **result
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f'测试发送通知失败: {str(e)}')
            return Response({
                'success': False,
                'message': f'发送失败: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdminUser])
    def toggle_status(self, request, pk=None):
        """
        切换通知接口状态
        """
        config = self.get_object()
        
        config.is_active = not config.is_active
        config.save(update_fields=['is_active'])
        
        return Response({
            'success': True,
            'is_active': config.is_active,
            'message': '通知接口已' + ('启用' if config.is_active else '禁用')
        })
    
    def get_permissions(self):
        # 读取操作允许所有已认证用户
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        # 写入操作和测试发送需要管理员权限
        return [permissions.IsAdminUser()]


class InterfaceMappingViewSet(viewsets.ModelViewSet):
    """
    接口数据映射视图集
    """
    queryset = InterfaceMapping.objects.select_related('interface_operation').all()
    serializer_class = InterfaceMappingSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['interface_operation', 'is_required']
    
    def perform_create(self, serializer):
        # 确保字段映射的唯一性
        operation = serializer.validated_data.get('interface_operation')
        source_field = serializer.validated_data.get('source_field')
        
        if InterfaceMapping.objects.filter(
            interface_operation=operation,
            source_field=source_field
        ).exists():
            raise ValidationError(f'在操作 {operation.name} 下，源字段 {source_field} 的映射已存在')
        
        serializer.save(created_by=self.request.user)
    
    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)
    
    def get_permissions(self):
        # 读取操作允许所有已认证用户
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        # 写入操作需要管理员权限
        return [permissions.IsAdminUser()]


class InterfaceCallbackViewSet(viewsets.ModelViewSet):
    """
    接口回调配置视图集
    """
    queryset = InterfaceCallback.objects.all()
    serializer_class = InterfaceCallbackSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['event_type', 'http_method', 'is_active']
    search_fields = ['name', 'callback_url']
    
    def perform_create(self, serializer):
        # 检查URL格式
        callback_url = serializer.validated_data.get('callback_url')
        if not callback_url.startswith(('http://', 'https://')):
            raise ValidationError('回调URL必须以 http:// 或 https:// 开头')
        
        serializer.save(created_by=self.request.user)
    
    def perform_update(self, serializer):
        # 检查URL格式
        if 'callback_url' in serializer.validated_data:
            callback_url = serializer.validated_data['callback_url']
            if not callback_url.startswith(('http://', 'https://')):
                raise ValidationError('回调URL必须以 http:// 或 https:// 开头')
        
        serializer.save(updated_by=self.request.user)
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def test_callback(self, request, pk=None):
        """
        测试回调
        """
        callback = self.get_object()
        
        # 准备测试数据
        test_data = {
            'test': True,
            'timestamp': timezone.now().isoformat(),
            'message': '这是一条测试回调消息'
        }
        
        try:
            # 触发测试回调
            results = CallbackService.trigger_callback(
                event_type=callback.event_type,
                event_data=test_data,
                callback_id=callback.id
            )
            
            if results:
                result = results[0]
                return Response({
                    'success': result.get('success', False),
                    'message': '回调测试成功' if result.get('success') else '回调测试失败',
                    'log_id': result.get('log_id')
                }, status=status.HTTP_200_OK if result.get('success') else status.HTTP_500_INTERNAL_SERVER_ERROR)
            else:
                return Response({
                    'success': False,
                    'message': '未找到可执行的回调'
                }, status=status.HTTP_404_NOT_FOUND)
                
        except Exception as e:
            logger.error(f'测试回调失败: {str(e)}')
            return Response({
                'success': False,
                'message': f'测试失败: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdminUser])
    def toggle_status(self, request, pk=None):
        """
        切换回调状态
        """
        callback = self.get_object()
        
        callback.is_active = not callback.is_active
        callback.save(update_fields=['is_active'])
        
        return Response({
            'success': True,
            'is_active': callback.is_active,
            'message': '回调已' + ('启用' if callback.is_active else '禁用')
        })
    
    def get_permissions(self):
        # 读取操作允许所有已认证用户
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        # 写入操作和测试回调需要管理员权限
        return [permissions.IsAdminUser()]


class CallbackLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    回调执行日志视图集
    """
    queryset = CallbackLog.objects.select_related('callback').all()
    serializer_class = CallbackLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['callback', 'event_type', 'status', 'created_at']
    search_fields = ['event_type']
    ordering_fields = ['created_at', 'status']
    ordering = ['-created_at']
    
    def get_serializer_class(self):
        # 列表视图使用简化的序列化器
        if self.action == 'list':
            return CallbackLogListSerializer
        return CallbackLogSerializer
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdminUser])
    def retry(self, request, pk=None):
        """
        重试失败的回调
        """
        log = self.get_object()
        
        if log.status == CallbackLog.LogStatus.SUCCESS:
            return Response({
                'success': False,
                'message': '成功的回调无需重试'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # 重新执行回调
            result = CallbackService._execute_callback(
                log.callback,
                log.event_data,
                log
            )
            
            return Response({
                'success': result['success'],
                'message': '回调重试成功' if result['success'] else '回调重试失败',
                'status_code': result.get('status_code')
            }, status=status.HTTP_200_OK if result['success'] else status.HTTP_500_INTERNAL_SERVER_ERROR)
            
        except Exception as e:
            logger.error(f'回调重试失败: {str(e)}')
            return Response({
                'success': False,
                'message': f'重试失败: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAdminUser])
    def retry_all(self, request):
        """
        重试所有失败的回调
        """
        try:
            # 执行重试
            retry_count = CallbackService.retry_failed_callbacks()
            
            return Response({
                'success': True,
                'message': f'成功重试 {retry_count} 个失败的回调'
            })
            
        except Exception as e:
            logger.error(f'批量重试回调失败: {str(e)}')
            return Response({
                'success': False,
                'message': f'重试失败: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class InterfaceManagementView(viewsets.ViewSet):
    """
    接口管理视图
    提供接口相关的综合管理功能
    """
    permission_classes = [permissions.IsAuthenticated]
    
    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAdminUser])
    def execute_test(self, request):
        """
        执行接口测试
        允许测试任意接口和操作组合
        """
        serializer = InterfaceTestRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        interface_id = serializer.validated_data.get('interface_id')
        operation_id = serializer.validated_data.get('operation_id')
        test_data = serializer.validated_data.get('data', {})
        
        try:
            # 获取接口和操作
            interface = InterfaceConnection.objects.get(id=interface_id)
            operation = InterfaceOperation.objects.get(id=operation_id)
            
            # 验证接口和操作类型匹配
            if interface.interface_type != operation.interface_type:
                return Response({
                    'success': False,
                    'message': '接口和操作的接口类型不匹配'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # 调用接口
            result = InterfaceService.call_interface(
                interface=interface,
                operation=operation,
                data=test_data,
                triggered_by=self.request.user,
                related_entity='INTERFACE_TEST',
                related_entity_id=f'test_{timezone.now().timestamp()}'
            )
            
            return Response({
                'success': True,
                'data': result['data'],
                'status_code': result['status_code'],
                'execution_time': result['execution_time'],
                'log_id': result['log_id']
            })
            
        except InterfaceConnection.DoesNotExist:
            return Response({
                'success': False,
                'message': '接口连接不存在'
            }, status=status.HTTP_404_NOT_FOUND)
        except InterfaceOperation.DoesNotExist:
            return Response({
                'success': False,
                'message': '接口操作不存在'
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.error(f'执行接口测试失败: {str(e)}')
            return Response({
                'success': False,
                'message': f'测试失败: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def dashboard(self, request):
        """
        获取接口管理仪表盘数据
        """
        from django.db.models import Count, Sum, Avg
        
        # 接口总览
        total_interfaces = InterfaceConnection.objects.count()
        active_interfaces = InterfaceConnection.objects.filter(
            status=InterfaceConnection.ConnectionStatus.ACTIVE
        ).count()
        
        # 今日调用统计
        today = timezone.now().date()
        today_calls = InterfaceLog.objects.filter(
            created_at__date=today
        ).count()
        
        today_success = InterfaceLog.objects.filter(
            created_at__date=today,
            status=InterfaceLog.LogStatus.SUCCESS
        ).count()
        
        today_failed = today_calls - today_success
        
        # 平均响应时间
        avg_response_time = InterfaceLog.objects.filter(
            status=InterfaceLog.LogStatus.SUCCESS
        ).aggregate(avg_time=Avg('execution_time'))['avg_time'] or 0
        
        # 最近失败的调用
        recent_failures = InterfaceLog.objects.filter(
            status=InterfaceLog.LogStatus.FAILED
        ).order_by('-created_at')[:5].values(
            'id', 'interface__name', 'operation__name', 
            'created_at', 'error_message'
        )
        
        # 接口可用性统计
        availability_data = InterfaceLog.objects.extra({
            'date': models.functions.TruncDate('created_at')
        }).values('date').annotate(
            total=Count('id'),
            success=Count('id', filter=models.Q(status=InterfaceLog.LogStatus.SUCCESS))
        ).order_by('-date')[:7]  # 最近7天
        
        # 计算可用性百分比
        for item in availability_data:
            if item['total'] > 0:
                item['availability'] = (item['success'] / item['total']) * 100
            else:
                item['availability'] = 100
        
        return Response({
            'interface_summary': {
                'total': total_interfaces,
                'active': active_interfaces,
                'inactive': total_interfaces - active_interfaces
            },
            'today_stats': {
                'total_calls': today_calls,
                'success_calls': today_success,
                'failed_calls': today_failed,
                'success_rate': (today_success / today_calls * 100) if today_calls > 0 else 0
            },
            'performance': {
                'avg_response_time': round(avg_response_time, 2)
            },
            'recent_failures': list(recent_failures),
            'availability_data': list(availability_data)
        })


# 导入必要的模型
from django.db import models
