from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Count, F, Q
from django.utils import timezone
from datetime import datetime, timedelta
import logging
import json

from apps.alerts.models import (
    Alert, AlertRecipient, AlertPushLog, AlertNotificationSetting,
    AlertLevel, AlertStatus, AlertType
)
from apps.alerts.serializers import (
    AlertCreateSerializer, AlertUpdateSerializer, AlertListSerializer,
    AlertDetailSerializer, AlertRecipientSerializer, AlertRecipientUpdateSerializer,
    AlertPushLogSerializer, AlertNotificationSettingSerializer,
    AlertLevelSerializer, AlertStatusSerializer, AlertTypeSerializer,
    AlertBatchActionSerializer, AlertStatisticsSerializer, AlertEscalationSerializer
)
from apps.alerts.permissions import IsAlertManager, IsAdminOrReadOnly, AlertRecipientPermission
from apps.accounts.models import User
from apps.samples.models import Sample
from apps.rules.models import TimeoutRule
from apps.common.utils import export_to_excel

logger = logging.getLogger(__name__)


class AlertLevelViewSet(viewsets.ReadOnlyModelViewSet):
    """
    预警级别管理视图
    """
    queryset = AlertLevel.objects.filter(is_deleted=False).order_by('level')
    serializer_class = AlertLevelSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """
        过滤查询集
        """
        return super().get_queryset().filter(is_deleted=False)


class AlertStatusViewSet(viewsets.ReadOnlyModelViewSet):
    """
    预警状态管理视图
    """
    queryset = AlertStatus.objects.filter(is_deleted=False)
    serializer_class = AlertStatusSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """
        过滤查询集
        """
        return super().get_queryset().filter(is_deleted=False)


class AlertTypeViewSet(viewsets.ReadOnlyModelViewSet):
    """
    预警类型管理视图
    """
    queryset = AlertType.objects.filter(is_deleted=False)
    serializer_class = AlertTypeSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """
        过滤查询集
        """
        return super().get_queryset().filter(is_deleted=False)


class AlertViewSet(viewsets.ModelViewSet):
    """
    预警管理视图
    """
    queryset = Alert.objects.filter(is_deleted=False)
    serializer_class = AlertListSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = [
        'sample__barcode', 'sample__patient_id', 'sample__patient_name',
        'description', 'alert_type__name', 'alert_level__name'
    ]
    ordering_fields = [
        'created_at', 'trigger_time', 'alert_level__level',
        'sample__received_time', 'status__code'
    ]
    ordering = ['-trigger_time']  # 默认按触发时间倒序
    
    def get_serializer_class(self):
        """
        根据操作类型选择序列化器
        """
        if self.action == 'create':
            return AlertCreateSerializer
        elif self.action == 'update' or self.action == 'partial_update':
            return AlertUpdateSerializer
        elif self.action == 'retrieve':
            return AlertDetailSerializer
        return AlertListSerializer
    
    def get_permissions(self):
        """
        根据操作类型选择权限类
        """
        if self.action in ['create']:
            return [IsAuthenticated(), IsAlertManager()]
        return super().get_permissions()
    
    def get_queryset(self):
        """
        过滤查询集
        """
        queryset = super().get_queryset().filter(is_deleted=False)
        user = self.request.user
        
        # 管理员可以查看所有预警
        if user.has_role('admin'):
            pass
        # 科室主任可以查看本科室相关预警
        elif user.has_role('director') and user.department:
            queryset = queryset.filter(sample__department=user.department)
        # 检验技师只能查看自己相关的预警
        elif user.has_role('technician'):
            queryset = queryset.filter(
                Q(sample__operator=user) | Q(recipients__user=user)
            ).distinct()
        # 普通用户只能查看分配给自己的预警
        else:
            queryset = queryset.filter(recipients__user=user).distinct()
        
        # 应用过滤条件
        if self.request.query_params:
            # 状态过滤
            status_code = self.request.query_params.get('status_code')
            if status_code:
                queryset = queryset.filter(status__code=status_code)
            
            # 预警级别过滤
            level_id = self.request.query_params.get('level_id')
            if level_id:
                queryset = queryset.filter(alert_level_id=level_id)
            
            # 预警类型过滤
            type_id = self.request.query_params.get('type_id')
            if type_id:
                queryset = queryset.filter(alert_type_id=type_id)
            
            # 时间范围过滤
            start_date = self.request.query_params.get('start_date')
            end_date = self.request.query_params.get('end_date')
            if start_date:
                queryset = queryset.filter(trigger_time__gte=start_date)
            if end_date:
                queryset = queryset.filter(trigger_time__lte=end_date)
            
            # 已读/未读过滤
            is_read = self.request.query_params.get('is_read')
            if is_read is not None:
                queryset = queryset.filter(is_read=is_read.lower() == 'true')
            
            # 科室过滤
            department_id = self.request.query_params.get('department_id')
            if department_id:
                queryset = queryset.filter(sample__department_id=department_id)
        
        return queryset
    
    def create(self, request, *args, **kwargs):
        """
        创建预警
        """
        try:
            return super().create(request, *args, **kwargs)
        except Exception as e:
            logger.error(f"创建预警失败: {str(e)}")
            return Response({'detail': f'创建预警失败: {str(e)}'}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def mark_read(self, request, pk=None):
        """
        标记预警为已读
        """
        try:
            alert = self.get_object()
            alert.is_read = True
            alert.save(update_fields=['is_read'])
            
            # 记录接收人已读状态
            recipient, created = AlertRecipient.objects.get_or_create(
                alert=alert,
                user=request.user
            )
            if created:
                recipient.status = 'pending'
            
            recipient.save(update_fields=['status'])
            
            return Response({'detail': '预警已标记为已读'})
        except Exception as e:
            logger.error(f"标记预警已读失败: {str(e)}")
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def mark_unread(self, request, pk=None):
        """
        标记预警为未读
        """
        try:
            alert = self.get_object()
            alert.is_read = False
            alert.save(update_fields=['is_read'])
            return Response({'detail': '预警已标记为未读'})
        except Exception as e:
            logger.error(f"标记预警未读失败: {str(e)}")
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def acknowledge(self, request, pk=None):
        """
        确认预警
        """
        try:
            alert = self.get_object()
            
            # 确认预警
            alert.status_id = 'acknowledged'
            alert.acknowledged_at = timezone.now()
            alert.acknowledged_by = request.user
            alert.save(update_fields=['status', 'acknowledged_at', 'acknowledged_by'])
            
            # 更新接收人状态
            recipient, created = AlertRecipient.objects.get_or_create(
                alert=alert,
                user=request.user
            )
            recipient.status = 'acknowledged'
            recipient.acknowledged_at = timezone.now()
            recipient.save(update_fields=['status', 'acknowledged_at'])
            
            return Response({'detail': '预警已确认'})
        except Exception as e:
            logger.error(f"确认预警失败: {str(e)}")
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def resolve(self, request, pk=None):
        """
        解决预警
        """
        try:
            alert = self.get_object()
            
            # 确保预警已确认
            if alert.status.code != 'acknowledged':
                alert.status_id = 'acknowledged'
                alert.acknowledged_at = alert.acknowledged_at or timezone.now()
                alert.acknowledged_by = alert.acknowledged_by or request.user
            
            # 解决预警
            alert.status_id = 'resolved'
            alert.resolved_at = timezone.now()
            alert.resolved_by = request.user
            alert.resolution_note = request.data.get('note', '')
            alert.save(update_fields=[
                'status', 'acknowledged_at', 'acknowledged_by',
                'resolved_at', 'resolved_by', 'resolution_note'
            ])
            
            # 更新接收人状态
            recipient, created = AlertRecipient.objects.get_or_create(
                alert=alert,
                user=request.user
            )
            recipient.status = 'acknowledged'
            recipient.save(update_fields=['status'])
            
            return Response({'detail': '预警已解决'})
        except Exception as e:
            logger.error(f"解决预警失败: {str(e)}")
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def escalate(self, request, pk=None):
        """
        升级预警
        """
        try:
            alert = self.get_object()
            serializer = AlertEscalationSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            
            # 升级预警
            alert.is_escalated = True
            alert.description = f"{alert.description}\n[升级原因] {serializer.validated_data['escalation_reason']}"
            alert.save(update_fields=['is_escalated', 'description'])
            
            # 添加额外接收人
            additional_recipients = serializer.validated_data.get('additional_recipients', [])
            for user_id in additional_recipients:
                user = User.objects.get(id=user_id)
                AlertRecipient.objects.get_or_create(
                    alert=alert,
                    user=user,
                    defaults={'status': 'pending'}
                )
            
            # 重新推送预警
            from apps.alerts.tasks import push_alert_notifications
            push_alert_notifications.delay(alert.id, is_escalation=True)
            
            return Response({'detail': '预警已升级'})
        except Exception as e:
            logger.error(f"升级预警失败: {str(e)}")
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
    def batch_action(self, request):
        """
        批量操作预警
        """
        try:
            serializer = AlertBatchActionSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            
            alert_ids = serializer.validated_data['alert_ids']
            action = serializer.validated_data['action']
            note = serializer.validated_data.get('note', '')
            
            # 验证用户权限
            user = request.user
            alerts = self.get_queryset().filter(id__in=alert_ids)
            
            # 执行批量操作
            updated_count = 0
            for alert in alerts:
                if action == 'mark_read':
                    alert.is_read = True
                    alert.save(update_fields=['is_read'])
                    updated_count += 1
                elif action == 'mark_unread':
                    alert.is_read = False
                    alert.save(update_fields=['is_read'])
                    updated_count += 1
                elif action == 'acknowledge':
                    # 确认预警
                    alert.status_id = 'acknowledged'
                    alert.acknowledged_at = timezone.now()
                    alert.acknowledged_by = user
                    alert.save(update_fields=['status', 'acknowledged_at', 'acknowledged_by'])
                    
                    # 更新接收人状态
                    recipient, created = AlertRecipient.objects.get_or_create(
                        alert=alert,
                        user=user
                    )
                    recipient.status = 'acknowledged'
                    recipient.acknowledged_at = timezone.now()
                    recipient.save(update_fields=['status', 'acknowledged_at'])
                    updated_count += 1
                elif action == 'resolve':
                    # 确保预警已确认
                    if alert.status.code != 'acknowledged':
                        alert.status_id = 'acknowledged'
                        alert.acknowledged_at = alert.acknowledged_at or timezone.now()
                        alert.acknowledged_by = alert.acknowledged_by or user
                    
                    # 解决预警
                    alert.status_id = 'resolved'
                    alert.resolved_at = timezone.now()
                    alert.resolved_by = user
                    alert.resolution_note = note if note else alert.resolution_note
                    alert.save(update_fields=[
                        'status', 'acknowledged_at', 'acknowledged_by',
                        'resolved_at', 'resolved_by', 'resolution_note'
                    ])
                    updated_count += 1
            
            return Response({'detail': f'成功操作 {updated_count} 条预警记录'})
        except Exception as e:
            logger.error(f"批量操作预警失败: {str(e)}")
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def statistics(self, request):
        """
        获取预警统计信息
        """
        try:
            user = request.user
            queryset = self.get_queryset()
            
            # 总预警数
            total_alerts = queryset.count()
            
            # 按状态统计
            pending_alerts = queryset.filter(status__code='pending').count()
            acknowledged_alerts = queryset.filter(status__code='acknowledged').count()
            resolved_alerts = queryset.filter(status__code='resolved').count()
            
            # 按级别统计
            timeout_alerts = queryset.filter(alert_level__level=1).count()  # 严重级别
            warning_alerts = queryset.filter(alert_level__level=2).count()  # 警告级别
            
            # 按级别分组统计
            by_level = queryset.values('alert_level__name', 'alert_level__level').annotate(
                count=Count('id')
            ).order_by('alert_level__level')
            level_stats = {item['alert_level__name']: item['count'] for item in by_level}
            
            # 按类型分组统计
            by_type = queryset.values('alert_type__name', 'alert_type__code').annotate(
                count=Count('id')
            )
            type_stats = {item['alert_type__name']: item['count'] for item in by_type}
            
            # 按状态分组统计
            by_status = queryset.values('status__name', 'status__code').annotate(
                count=Count('id')
            )
            status_stats = {item['status__name']: item['count'] for item in by_status}
            
            # 按科室分组统计
            by_department = queryset.values('sample__department__name').annotate(
                department_name=F('sample__department__name'),
                count=Count('id')
            ).order_by('-count')
            department_stats = [
                {'name': item.get('department_name', '未分配'), 'count': item['count']}
                for item in by_department
            ]
            
            # 最近24小时预警数
            recent_alerts = queryset.filter(
                trigger_time__gte=timezone.now() - timedelta(days=1)
            ).count()
            
            # 构建统计响应
            stats = {
                'total_alerts': total_alerts,
                'pending_alerts': pending_alerts,
                'acknowledged_alerts': acknowledged_alerts,
                'resolved_alerts': resolved_alerts,
                'timeout_alerts': timeout_alerts,
                'warning_alerts': warning_alerts,
                'by_level': level_stats,
                'by_type': type_stats,
                'by_status': status_stats,
                'by_department': department_stats,
                'recent_alerts': recent_alerts
            }
            
            return Response(stats)
        except Exception as e:
            logger.error(f"获取预警统计失败: {str(e)}")
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def export(self, request):
        """
        导出预警数据
        """
        try:
            # 获取查询集
            queryset = self.get_queryset()
            
            # 构建导出数据
            data = []
            for alert in queryset:
                data.append({
                    '预警ID': alert.id,
                    '标本条码': alert.sample.barcode if alert.sample else '-',
                    '患者ID': alert.sample.patient_id if alert.sample else '-',
                    '患者姓名': alert.sample.patient_name if alert.sample else '-',
                    '科室': alert.sample.department.name if alert.sample and alert.sample.department else '-',
                    '预警级别': alert.alert_level.name,
                    '预警类型': alert.alert_type.name,
                    '状态': alert.status.name,
                    '触发时间': alert.trigger_time.strftime('%Y-%m-%d %H:%M:%S') if alert.trigger_time else '-',
                    '超时分钟数': alert.timeout_minutes,
                    '描述': alert.description,
                    '是否已读': '是' if alert.is_read else '否',
                    '是否升级': '是' if alert.is_escalated else '否',
                    '确认时间': alert.acknowledged_at.strftime('%Y-%m-%d %H:%M:%S') if alert.acknowledged_at else '-',
                    '确认人': alert.acknowledged_by.name if alert.acknowledged_by else '-',
                    '解决时间': alert.resolved_at.strftime('%Y-%m-%d %H:%M:%S') if alert.resolved_at else '-',
                    '解决人': alert.resolved_by.name if alert.resolved_by else '-',
                    '创建时间': alert.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                    '更新时间': alert.updated_at.strftime('%Y-%m-%d %H:%M:%S')
                })
            
            # 导出Excel
            filename = f'预警数据_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
            response = export_to_excel(data, filename, '预警数据')
            return response
        except Exception as e:
            logger.error(f"导出预警数据失败: {str(e)}")
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class AlertRecipientViewSet(viewsets.ModelViewSet):
    """
    预警接收人管理视图
    """
    queryset = AlertRecipient.objects.filter(is_deleted=False)
    serializer_class = AlertRecipientSerializer
    permission_classes = [IsAuthenticated, AlertRecipientPermission]
    
    def get_serializer_class(self):
        """
        根据操作类型选择序列化器
        """
        if self.action in ['update', 'partial_update']:
            return AlertRecipientUpdateSerializer
        return AlertRecipientSerializer
    
    def get_queryset(self):
        """
        过滤查询集
        """
        queryset = super().get_queryset().filter(is_deleted=False)
        user = self.request.user
        
        # 管理员可以查看所有接收人
        if user.has_role('admin'):
            pass
        # 科室主任可以查看本科室预警的接收人
        elif user.has_role('director') and user.department:
            queryset = queryset.filter(alert__sample__department=user.department)
        # 其他用户只能查看分配给自己的接收记录
        else:
            queryset = queryset.filter(user=user)
        
        return queryset


class AlertPushLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    预警推送日志管理视图
    """
    queryset = AlertPushLog.objects.filter(is_deleted=False)
    serializer_class = AlertPushLogSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['alert__sample__barcode', 'recipient__name', 'channel']
    ordering_fields = ['push_time', 'created_at']
    ordering = ['-push_time']
    
    def get_queryset(self):
        """
        过滤查询集
        """
        queryset = super().get_queryset().filter(is_deleted=False)
        user = self.request.user
        
        # 管理员可以查看所有日志
        if user.has_role('admin'):
            pass
        # 科室主任可以查看本科室预警的推送日志
        elif user.has_role('director') and user.department:
            queryset = queryset.filter(alert__sample__department=user.department)
        # 其他用户只能查看自己的推送日志
        else:
            queryset = queryset.filter(recipient=user)
        
        # 应用过滤条件
        if self.request.query_params:
            alert_id = self.request.query_params.get('alert_id')
            if alert_id:
                queryset = queryset.filter(alert_id=alert_id)
            
            channel = self.request.query_params.get('channel')
            if channel:
                queryset = queryset.filter(channel=channel)
            
            status = self.request.query_params.get('status')
            if status:
                queryset = queryset.filter(status=status)
            
            start_date = self.request.query_params.get('start_date')
            end_date = self.request.query_params.get('end_date')
            if start_date:
                queryset = queryset.filter(push_time__gte=start_date)
            if end_date:
                queryset = queryset.filter(push_time__lte=end_date)
        
        return queryset


class AlertNotificationSettingViewSet(viewsets.ModelViewSet):
    """
    预警通知设置管理视图
    """
    queryset = AlertNotificationSetting.objects.filter(is_deleted=False)
    serializer_class = AlertNotificationSettingSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """
        过滤查询集
        """
        queryset = super().get_queryset().filter(is_deleted=False)
        user = self.request.user
        
        # 管理员可以查看所有设置
        if user.has_role('admin'):
            pass
        # 其他用户只能查看自己的设置
        else:
            queryset = queryset.filter(user=user)
        
        return queryset
    
    def perform_create(self, serializer):
        """
        创建通知设置时，自动关联当前用户
        """
        serializer.save(user=self.request.user)
    
    def create(self, request, *args, **kwargs):
        """
        确保每个用户只有一条通知设置
        """
        # 检查用户是否已有设置
        try:
            existing = AlertNotificationSetting.objects.get(
                user=request.user,
                is_deleted=False
            )
            return Response(
                {'detail': '您已经有通知设置，请通过更新接口修改'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        except AlertNotificationSetting.DoesNotExist:
            # 用户没有设置，创建新设置
            return super().create(request, *args, **kwargs)
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def my_settings(self, request):
        """
        获取当前用户的通知设置
        """
        try:
            setting, created = AlertNotificationSetting.objects.get_or_create(
                user=request.user,
                defaults={
                    'enable_system_notification': True,
                    'enable_sms': False,
                    'enable_email': False,
                    'enable_wechat': False,
                    'enable_phone': False,
                    'notification_threshold': 5
                }
            )
            serializer = self.get_serializer(setting)
            return Response(serializer.data)
        except Exception as e:
            logger.error(f"获取通知设置失败: {str(e)}")
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
