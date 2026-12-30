from rest_framework import viewsets, generics, permissions, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.db import transaction
from django.db.models import Prefetch, Count, Avg
from django.utils import timezone
import logging

from apps.alerts.processing_models import (
    AlertProcessingRecord,
    AlertProcessingEfficiency,
    AlertDelegation,
    AlertAction,
    update_alert_processing_stats
)
from apps.alerts.processing_serializers import (
    AlertProcessingRecordSerializer,
    AlertProcessingRecordCreateSerializer,
    AlertProcessingEfficiencySerializer,
    AlertDelegationSerializer,
    AlertDelegationActionSerializer,
    AlertActionSerializer,
    AlertActionExecuteSerializer,
    AlertProcessingBulkActionSerializer
)
from apps.alerts.models import Alert, AlertRecipient
from apps.accounts.models import User
from apps.alerts.permissions import (
    IsAdminOrReadOnly,
    AlertRecipientPermission,
    CanProcessAlert,
    CanDelegateAlert,
    CanManageActions
)

logger = logging.getLogger(__name__)


class AlertProcessingRecordViewSet(viewsets.ModelViewSet):
    """
    预警处理记录视图集
    提供处理记录的CRUD操作
    """
    queryset = AlertProcessingRecord.objects.select_related(
        'alert', 'processor', 'delegated_to'
    ).order_by('-processing_time')
    serializer_class = AlertProcessingRecordSerializer
    permission_classes = [permissions.IsAuthenticated, AlertRecipientPermission]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['alert', 'processor', 'processing_type', 'processing_time']
    search_fields = ['comment', 'alert__title', 'processor__name']
    ordering_fields = ['processing_time', 'id']
    ordering = ['-processing_time']
    
    def get_serializer_class(self):
        """
        根据操作选择序列化器
        """
        if self.action == 'create':
            return AlertProcessingRecordCreateSerializer
        return AlertProcessingRecordSerializer
    
    def get_queryset(self):
        """
        过滤用户可访问的处理记录
        """
        queryset = super().get_queryset()
        user = self.request.user
        
        # 系统管理员可以访问所有处理记录
        if user.has_perm('alerts.admin_alert'):
            return queryset
        
        # 其他用户只能访问自己参与的预警的处理记录
        # 获取用户参与的预警ID列表
        user_alert_ids = AlertRecipient.objects.filter(
            user=user
        ).values_list('alert_id', flat=True)
        
        # 或者用户创建的处理记录
        return queryset.filter(
            models.Q(alert_id__in=user_alert_ids) | 
            models.Q(processor=user)
        )
    
    def create(self, request, *args, **kwargs):
        """
        创建处理记录
        """
        # 确保在URL中包含alert_id
        alert_id = self.kwargs.get('alert_pk')
        if not alert_id:
            return Response(
                {'detail': '缺少预警ID参数'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 验证预警是否存在
        try:
            alert = Alert.objects.get(id=alert_id, is_deleted=False)
        except Alert.DoesNotExist:
            return Response(
                {'detail': '预警不存在'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        # 验证用户权限
        user = request.user
        if not user.has_perm('alerts.process_alert'):
            return Response(
                {'detail': '您没有处理预警的权限'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 验证用户是否是预警接收人
        if not user.has_perm('alerts.admin_alert') and not AlertRecipient.objects.filter(
            alert=alert,
            user=user
        ).exists():
            return Response(
                {'detail': '您不是该预警的接收人，无权处理'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 验证并创建处理记录
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            with transaction.atomic():
                # 获取旧状态
                old_status = alert.status.code
                
                # 创建处理记录
                processing_record = AlertProcessingRecord(
                    alert=alert,
                    processor=user,
                    **serializer.validated_data
                )
                
                # 处理不同类型的处理操作
                processing_type = serializer.validated_data.get('processing_type')
                
                # 处理确认操作
                if processing_type == 'acknowledge' and alert.status.code == 'triggered':
                    alert.status.code = 'acknowledged'
                    alert.acknowledged_at = timezone.now()
                    alert.acknowledged_by = user
                    processing_record.new_status = 'acknowledged'
                    processing_record.old_status = old_status
                
                # 处理解决操作
                elif processing_type == 'resolve' and alert.status.code in ['triggered', 'acknowledged']:
                    alert.status.code = 'resolved'
                    alert.resolved_at = timezone.now()
                    alert.resolved_by = user
                    processing_record.new_status = 'resolved'
                    processing_record.old_status = old_status
                
                # 处理拒绝操作
                elif processing_type == 'reject' and alert.status.code in ['triggered', 'acknowledged']:
                    alert.status.code = 'rejected'
                    alert.rejected_at = timezone.now()
                    alert.rejected_by = user
                    processing_record.new_status = 'rejected'
                    processing_record.old_status = old_status
                
                # 处理状态更新操作
                elif processing_type == 'update_status':
                    # 这里需要在请求中指定新状态
                    if 'new_status' in request.data:
                        new_status_code = request.data['new_status']
                        # 验证新状态是否有效
                        valid_statuses = [s[0] for s in Alert.STATUS_CHOICES]
                        if new_status_code in valid_statuses:
                            alert.status.code = new_status_code
                            processing_record.new_status = new_status_code
                            processing_record.old_status = old_status
                        else:
                            return Response(
                                {'detail': '无效的状态码'}, 
                                status=status.HTTP_400_BAD_REQUEST
                            )
                
                # 处理委托操作
                elif processing_type == 'delegate' and 'delegated_to' in serializer.validated_data:
                    # 创建委托记录
                    delegated_to = serializer.validated_data['delegated_to']
                    AlertDelegation.objects.create(
                        alert=alert,
                        delegator=user,
                        delegatee=delegated_to,
                        reason=serializer.validated_data.get('comment', ''),
                        status='pending'
                    )
                
                # 保存预警状态变更
                alert.save(update_fields=['status', 'acknowledged_at', 'acknowledged_by', 
                                         'resolved_at', 'resolved_by', 'rejected_at', 'rejected_by'])
                
                # 保存处理记录
                processing_record.save()
                
                # 序列化响应
                result_serializer = AlertProcessingRecordSerializer(
                    processing_record, 
                    context={'request': request}
                )
                
                return Response(
                    result_serializer.data, 
                    status=status.HTTP_201_CREATED
                )
        
        return Response(
            serializer.errors, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    @action(detail=True, methods=['get'])
    def related_alert(self, request, pk=None):
        """
        获取处理记录关联的预警信息
        """
        processing_record = self.get_object()
        alert = processing_record.alert
        
        # 返回预警基本信息
        return Response({
            'id': alert.id,
            'title': alert.title,
            'alert_level': alert.alert_level.level,
            'alert_type': alert.alert_type.name,
            'status': alert.status.code,
            'trigger_time': alert.trigger_time.isoformat() if alert.trigger_time else None,
            'acknowledged_at': alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
            'resolved_at': alert.resolved_at.isoformat() if alert.resolved_at else None
        })


class AlertProcessingEfficiencyViewSet(viewsets.ReadOnlyModelViewSet):
    """
    预警处理效率统计视图集
    提供处理效率统计的只读操作
    """
    queryset = AlertProcessingEfficiency.objects.select_related(
        'alert', 'primary_processor'
    ).prefetch_related('involved_processors').order_by('-created_at')
    serializer_class = AlertProcessingEfficiencySerializer
    permission_classes = [permissions.IsAuthenticated, AlertRecipientPermission]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['alert', 'primary_processor', 'efficiency_status']
    ordering_fields = ['created_at', 'efficiency_rating', 'time_to_resolve_seconds']
    ordering = ['-created_at']
    
    def get_queryset(self):
        """
        过滤用户可访问的效率统计
        """
        queryset = super().get_queryset()
        user = self.request.user
        
        # 系统管理员可以访问所有效率统计
        if user.has_perm('alerts.admin_alert'):
            return queryset
        
        # 其他用户只能访问自己参与的预警的效率统计
        # 获取用户参与的预警ID列表
        user_alert_ids = AlertRecipient.objects.filter(
            user=user
        ).values_list('alert_id', flat=True)
        
        # 或者用户作为主要处理人的效率统计
        return queryset.filter(
            models.Q(alert_id__in=user_alert_ids) | 
            models.Q(primary_processor=user) |
            models.Q(involved_processors=user)
        )
    
    @action(detail=False, methods=['get'])
    def processing_summary(self, request):
        """
        获取处理效率汇总统计
        """
        user = request.user
        
        # 确定查询范围
        if user.has_perm('alerts.admin_alert'):
            # 管理员可以查看所有预警的统计
            queryset = AlertProcessingEfficiency.objects.all()
        else:
            # 普通用户只能查看自己参与的预警的统计
            user_alert_ids = AlertRecipient.objects.filter(
                user=user
            ).values_list('alert_id', flat=True)
            queryset = AlertProcessingEfficiency.objects.filter(
                models.Q(alert_id__in=user_alert_ids) | 
                models.Q(primary_processor=user) |
                models.Q(involved_processors=user)
            )
        
        # 计算汇总统计
        completed_efficiencies = queryset.filter(completed_at__isnull=False)
        
        summary = {
            'total_alerts': queryset.count(),
            'completed_alerts': completed_efficiencies.count(),
            'avg_time_to_acknowledge': completed_efficiencies.aggregate(
                avg=Avg('time_to_acknowledge_seconds')
            )['avg'] or 0,
            'avg_time_to_resolve': completed_efficiencies.aggregate(
                avg=Avg('time_to_resolve_seconds')
            )['avg'] or 0,
            'avg_efficiency_rating': completed_efficiencies.aggregate(
                avg=Avg('efficiency_rating')
            )['avg'] or 0,
            'efficiency_distribution': completed_efficiencies.values(
                'efficiency_status'
            ).annotate(count=Count('id')).order_by('efficiency_status')
        }
        
        # 格式化时间
        def format_time(seconds):
            if seconds is None or seconds == 0:
                return '0分钟'
            hours, remainder = divmod(seconds, 3600)
            minutes, _ = divmod(remainder, 60)
            if hours > 0:
                return f"{int(hours)}小时{int(minutes)}分钟"
            return f"{int(minutes)}分钟"
        
        summary['avg_time_to_acknowledge_formatted'] = format_time(
            summary['avg_time_to_acknowledge']
        )
        summary['avg_time_to_resolve_formatted'] = format_time(
            summary['avg_time_to_resolve']
        )
        
        return Response(summary)
    
    @action(detail=True, methods=['get'])
    def processors_detail(self, request, pk=None):
        """
        获取处理人员详情
        """
        efficiency = self.get_object()
        
        # 获取所有参与处理的人员
        processors = efficiency.involved_processors.all()
        
        # 获取每个处理人员的处理记录数量
        processor_details = []
        for processor in processors:
            processing_count = AlertProcessingRecord.objects.filter(
                alert=efficiency.alert,
                processor=processor
            ).count()
            
            processor_details.append({
                'id': processor.id,
                'name': processor.name,
                'username': processor.username,
                'department': processor.department.name if processor.department else '',
                'position': processor.position,
                'processing_count': processing_count,
                'is_primary': processor == efficiency.primary_processor
            })
        
        return Response(processor_details)


class AlertDelegationViewSet(viewsets.ModelViewSet):
    """
    预警委托记录视图集
    提供委托记录的CRUD操作和接受/拒绝功能
    """
    queryset = AlertDelegation.objects.select_related(
        'alert', 'delegator', 'delegatee'
    ).order_by('-delegated_at')
    serializer_class = AlertDelegationSerializer
    permission_classes = [permissions.IsAuthenticated, CanDelegateAlert]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['alert', 'delegator', 'delegatee', 'status']
    search_fields = ['reason', 'notes', 'alert__title']
    ordering_fields = ['delegated_at', 'status']
    ordering = ['-delegated_at']
    
    def get_queryset(self):
        """
        过滤用户可访问的委托记录
        """
        queryset = super().get_queryset()
        user = self.request.user
        
        # 系统管理员可以访问所有委托记录
        if user.has_perm('alerts.admin_alert'):
            return queryset
        
        # 普通用户只能访问自己发送或接收的委托记录
        return queryset.filter(
            models.Q(delegator=user) | 
            models.Q(delegatee=user)
        )
    
    def perform_create(self, serializer):
        """
        创建委托记录
        """
        delegation = serializer.save()
        
        # 添加被委托人为预警接收人
        recipient, created = AlertRecipient.objects.get_or_create(
            alert=delegation.alert,
            user=delegation.delegatee,
            defaults={'status': 'pending'}
        )
        
        # 记录日志
        logger.info(
            f"创建预警委托记录: 预警ID={delegation.alert.id}, "
            f"委托人={delegation.delegator.name}, "
            f"被委托人={delegation.delegatee.name}"
        )
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def accept(self, request, pk=None):
        """
        接受委托
        """
        delegation = self.get_object()
        user = request.user
        
        # 验证用户是否是被委托人
        if delegation.delegatee != user:
            return Response(
                {'detail': '只有被委托人可以接受委托'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 验证委托状态
        if delegation.status != 'pending':
            return Response(
                {'detail': f'委托已被{delegation.get_status_display()}，无法接受'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 验证并处理请求
        serializer = AlertDelegationActionSerializer(
            data=request.data,
            context={'delegation': delegation, 'request': request}
        )
        
        if serializer.is_valid():
            with transaction.atomic():
                # 接受委托
                delegation.accept_delegation(user)
                
                # 更新委托记录
                delegation.status = 'accepted'
                delegation.accepted_at = timezone.now()
                if 'reason' in serializer.validated_data:
                    delegation.notes = f"{delegation.notes}\n接受原因: {serializer.validated_data['reason']}" \
                        if delegation.notes else serializer.validated_data['reason']
                delegation.save(update_fields=['status', 'accepted_at', 'notes'])
                
                # 创建处理记录
                AlertProcessingRecord.objects.create(
                    alert=delegation.alert,
                    processor=user,
                    processing_type='delegate',
                    comment=f"接受来自{delegation.delegator.name}的委托",
                    delegated_to=user
                )
                
                return Response(
                    {'detail': '成功接受委托'}, 
                    status=status.HTTP_200_OK
                )
        
        return Response(
            serializer.errors, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def reject(self, request, pk=None):
        """
        拒绝委托
        """
        delegation = self.get_object()
        user = request.user
        
        # 验证用户是否是被委托人
        if delegation.delegatee != user:
            return Response(
                {'detail': '只有被委托人可以拒绝委托'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 验证委托状态
        if delegation.status != 'pending':
            return Response(
                {'detail': f'委托已被{delegation.get_status_display()}，无法拒绝'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 验证并处理请求
        serializer = AlertDelegationActionSerializer(
            data=request.data,
            context={'delegation': delegation, 'request': request}
        )
        
        if serializer.is_valid():
            with transaction.atomic():
                # 拒绝委托
                delegation.reject_delegation(user, serializer.validated_data.get('reason'))
                
                # 更新委托记录
                delegation.status = 'rejected'
                if 'reason' in serializer.validated_data:
                    delegation.notes = f"{delegation.notes}\n拒绝原因: {serializer.validated_data['reason']}" \
                        if delegation.notes else serializer.validated_data['reason']
                delegation.save(update_fields=['status', 'notes'])
                
                # 创建处理记录
                AlertProcessingRecord.objects.create(
                    alert=delegation.alert,
                    processor=user,
                    processing_type='reject',
                    comment=f"拒绝来自{delegation.delegator.name}的委托{': ' + serializer.validated_data.get('reason', '') if 'reason' in serializer.validated_data else ''}",
                )
                
                return Response(
                    {'detail': '成功拒绝委托'}, 
                    status=status.HTTP_200_OK
                )
        
        return Response(
            serializer.errors, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def complete(self, request, pk=None):
        """
        完成委托
        """
        delegation = self.get_object()
        user = request.user
        
        # 验证用户是否是被委托人
        if delegation.delegatee != user:
            return Response(
                {'detail': '只有被委托人可以完成委托'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 验证委托状态
        if delegation.status != 'accepted':
            return Response(
                {'detail': '只有已接受的委托才能完成'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 验证预警是否已解决
        if delegation.alert.status.code != 'resolved':
            return Response(
                {'detail': '预警尚未解决，无法完成委托'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 更新委托记录
        delegation.status = 'completed'
        delegation.completed_at = timezone.now()
        delegation.save(update_fields=['status', 'completed_at'])
        
        # 创建处理记录
        AlertProcessingRecord.objects.create(
            alert=delegation.alert,
            processor=user,
            processing_type='comment',
            comment=f"完成了来自{delegation.delegator.name}的委托",
        )
        
        return Response(
            {'detail': '成功完成委托'}, 
            status=status.HTTP_200_OK
        )
    
    @action(detail=False, methods=['get'])
    def my_pending_delegations(self, request):
        """
        获取用户待处理的委托
        """
        user = request.user
        delegations = AlertDelegation.objects.filter(
            delegatee=user,
            status='pending'
        ).select_related('alert', 'delegator', 'delegatee').order_by('-delegated_at')
        
        serializer = self.get_serializer(delegations, many=True)
        return Response(serializer.data)


class AlertActionViewSet(viewsets.ModelViewSet):
    """
    预警处理动作视图集
    提供处理动作的CRUD操作
    """
    queryset = AlertAction.objects.filter(is_active=True).order_by('name')
    serializer_class = AlertActionSerializer
    permission_classes = [permissions.IsAuthenticated, CanManageActions]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['action_type', 'is_active', 'requires_confirmation']
    search_fields = ['name', 'code', 'description']
    ordering_fields = ['name', 'code', 'created_at']
    ordering = ['name']
    
    def get_queryset(self):
        """
        根据用户权限过滤动作
        """
        queryset = AlertAction.objects.all().order_by('name')
        user = self.request.user
        
        # 系统管理员可以查看所有动作，包括未激活的
        if user.has_perm('alerts.admin_alert'):
            return queryset
        
        # 普通用户只能查看已激活的动作
        return queryset.filter(is_active=True)
    
    def perform_create(self, serializer):
        """
        创建处理动作
        """
        action = serializer.save()
        logger.info(f"创建预警处理动作: {action.name}({action.code})")
    
    def perform_update(self, serializer):
        """
        更新处理动作
        """
        action = serializer.save()
        logger.info(f"更新预警处理动作: {action.name}({action.code})")
    
    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def available_actions(self, request):
        """
        获取用户可执行的动作列表
        """
        user = request.user
        
        # 获取alert_id参数
        alert_id = request.query_params.get('alert_id')
        if not alert_id:
            return Response(
                {'detail': '缺少预警ID参数'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 验证预警是否存在
        try:
            alert = Alert.objects.get(id=alert_id, is_deleted=False)
        except Alert.DoesNotExist:
            return Response(
                {'detail': '预警不存在'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        # 获取所有激活的动作
        actions = AlertAction.objects.filter(is_active=True)
        
        # 过滤用户可以执行的动作
        available_actions = []
        for action in actions:
            can_execute, error_msg = action.can_execute(user, alert)
            if can_execute:
                available_actions.append(action)
        
        serializer = self.get_serializer(available_actions, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def execute(self, request, pk=None):
        """
        执行处理动作
        """
        action = self.get_object()
        user = request.user
        
        # 获取alert_id参数
        alert_id = request.query_params.get('alert_id')
        if not alert_id:
            return Response(
                {'detail': '缺少预警ID参数'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 验证预警是否存在
        try:
            alert = Alert.objects.get(id=alert_id, is_deleted=False)
        except Alert.DoesNotExist:
            return Response(
                {'detail': '预警不存在'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        # 验证并执行动作
        serializer = AlertActionExecuteSerializer(
            data=request.data,
            context={'alert': alert, 'request': request}
        )
        
        if serializer.is_valid() and serializer.validated_data['action_id'] == action:
            # 执行动作逻辑
            # 这里可以根据不同的动作代码执行不同的逻辑
            # 例如调用外部API、更新预警状态等
            action_code = action.code
            action_params = serializer.validated_data.get('action_params', {})
            
            # 执行相应的动作逻辑
            try:
                # 记录动作执行
                AlertProcessingRecord.objects.create(
                    alert=alert,
                    processor=user,
                    processing_type='comment',
                    comment=f"执行动作: {action.name}",
                    processing_metadata={
                        'action_code': action_code,
                        'action_params': action_params
                    }
                )
                
                # 这里可以根据action_code执行具体的业务逻辑
                # 例如发送通知、调用外部系统等
                # ...
                
                return Response(
                    {'detail': f'成功执行动作: {action.name}'}, 
                    status=status.HTTP_200_OK
                )
            except Exception as e:
                logger.error(f"执行动作失败: {str(e)}")
                return Response(
                    {'detail': f'执行动作失败: {str(e)}'}, 
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
        
        return Response(
            serializer.errors, 
            status=status.HTTP_400_BAD_REQUEST
        )


class AlertProcessingBulkActionView(generics.CreateAPIView):
    """
    预警批量处理视图
    提供批量确认、解决、标记已读等操作
    """
    serializer_class = AlertProcessingBulkActionSerializer
    permission_classes = [permissions.IsAuthenticated, CanProcessAlert]
    
    def create(self, request, *args, **kwargs):
        """
        批量处理预警
        """
        serializer = self.get_serializer(data=request.data)
        
        if serializer.is_valid():
            alert_ids = serializer.validated_data['alert_ids']
            action_type = serializer.validated_data['action_type']
            comment = serializer.validated_data.get('comment', '')
            user = request.user
            
            # 获取预警对象
            alerts = Alert.objects.filter(id__in=alert_ids)
            
            # 批量处理
            success_count = 0
            failed_alerts = []
            
            with transaction.atomic():
                for alert in alerts:
                    try:
                        # 记录旧状态
                        old_status = alert.status.code
                        
                        # 根据操作类型处理预警
                        if action_type == 'acknowledge' and alert.status.code == 'triggered':
                            # 批量确认
                            alert.status.code = 'acknowledged'
                            alert.acknowledged_at = timezone.now()
                            alert.acknowledged_by = user
                            
                            # 创建处理记录
                            AlertProcessingRecord.objects.create(
                                alert=alert,
                                processor=user,
                                processing_type='acknowledge',
                                old_status=old_status,
                                new_status='acknowledged',
                                comment=comment
                            )
                            
                            # 更新预警接收人状态
                            AlertRecipient.objects.filter(
                                alert=alert,
                                user=user
                            ).update(status='acknowledged')
                            
                            success_count += 1
                        
                        elif action_type == 'resolve' and alert.status.code in ['triggered', 'acknowledged']:
                            # 批量解决
                            alert.status.code = 'resolved'
                            alert.resolved_at = timezone.now()
                            alert.resolved_by = user
                            
                            # 创建处理记录
                            AlertProcessingRecord.objects.create(
                                alert=alert,
                                processor=user,
                                processing_type='resolve',
                                old_status=old_status,
                                new_status='resolved',
                                comment=comment
                            )
                            
                            # 更新预警接收人状态
                            AlertRecipient.objects.filter(
                                alert=alert
                            ).update(status='processed')
                            
                            success_count += 1
                        
                        elif action_type == 'reject' and alert.status.code in ['triggered', 'acknowledged']:
                            # 批量拒绝
                            alert.status.code = 'rejected'
                            alert.rejected_at = timezone.now()
                            alert.rejected_by = user
                            
                            # 创建处理记录
                            AlertProcessingRecord.objects.create(
                                alert=alert,
                                processor=user,
                                processing_type='reject',
                                old_status=old_status,
                                new_status='rejected',
                                comment=comment
                            )
                            
                            # 更新预警接收人状态
                            AlertRecipient.objects.filter(
                                alert=alert,
                                user=user
                            ).update(status='processed')
                            
                            success_count += 1
                        
                        elif action_type == 'mark_read':
                            # 批量标记已读
                            AlertRecipient.objects.filter(
                                alert=alert,
                                user=user
                            ).update(is_read=True)
                            
                            success_count += 1
                        
                        elif action_type == 'mark_unread':
                            # 批量标记未读
                            AlertRecipient.objects.filter(
                                alert=alert,
                                user=user
                            ).update(is_read=False)
                            
                            success_count += 1
                        
                        else:
                            failed_alerts.append({
                                'alert_id': alert.id,
                                'reason': f'不支持的操作类型: {action_type}'
                            })
                            
                        # 保存预警状态
                        alert.save(update_fields=['status', 'acknowledged_at', 'acknowledged_by', 
                                              'resolved_at', 'resolved_by', 'rejected_at', 'rejected_by'])
                        
                    except Exception as e:
                        failed_alerts.append({
                            'alert_id': alert.id,
                            'reason': str(e)
                        })
            
            # 返回处理结果
            result = {
                'total_alerts': len(alert_ids),
                'success_count': success_count,
                'failed_count': len(failed_alerts),
                'failed_alerts': failed_alerts
            }
            
            if failed_alerts:
                return Response(
                    result, 
                    status=status.HTTP_207_MULTI_STATUS
                )
            
            return Response(
                result, 
                status=status.HTTP_200_OK
            )
        
        return Response(
            serializer.errors, 
            status=status.HTTP_400_BAD_REQUEST
        )


# 导入必要的模型
import django.db.models as models
