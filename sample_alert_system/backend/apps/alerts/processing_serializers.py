from rest_framework import serializers
from django.utils import timezone
from apps.alerts.processing_models import (
    AlertProcessingRecord,
    AlertProcessingEfficiency,
    AlertDelegation,
    AlertAction
)
from apps.alerts.models import Alert, AlertRecipient
from apps.accounts.models import User
from apps.samples.models import Sample
import json
import logging

logger = logging.getLogger(__name__)


class AlertProcessingRecordSerializer(serializers.ModelSerializer):
    """
    预警处理记录序列化器
    """
    # 关联对象的序列化
    processor_name = serializers.SerializerMethodField(read_only=True)
    delegated_to_name = serializers.SerializerMethodField(read_only=True)
    processing_type_display = serializers.SerializerMethodField(read_only=True)
    old_status_display = serializers.SerializerMethodField(read_only=True)
    new_status_display = serializers.SerializerMethodField(read_only=True)
    
    class Meta:
        model = AlertProcessingRecord
        fields = [
            'id', 'alert', 'processor', 'processor_name', 'processing_type',
            'processing_type_display', 'old_status', 'old_status_display',
            'new_status', 'new_status_display', 'comment', 'delegated_to',
            'delegated_to_name', 'processing_time', 'response_time_seconds',
            'processing_metadata', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'processing_time', 'created_at', 'updated_at']
    
    def get_processor_name(self, obj):
        """
        获取处理人名称
        """
        return obj.processor.name if obj.processor else '系统'
    
    def get_delegated_to_name(self, obj):
        """
        获取被委托人名称
        """
        return obj.delegated_to.name if obj.delegated_to else None
    
    def get_processing_type_display(self, obj):
        """
        获取处理类型显示文本
        """
        return dict(obj.PROCESSING_TYPES).get(obj.processing_type, obj.processing_type)
    
    def get_old_status_display(self, obj):
        """
        获取原状态显示文本
        """
        if not obj.old_status:
            return None
        return dict(Alert.STATUS_CHOICES).get(obj.old_status, obj.old_status)
    
    def get_new_status_display(self, obj):
        """
        获取新状态显示文本
        """
        if not obj.new_status:
            return None
        return dict(Alert.STATUS_CHOICES).get(obj.new_status, obj.new_status)
    
    def create(self, validated_data):
        """
        创建处理记录
        """
        # 验证预警是否存在
        alert = validated_data.get('alert')
        if not alert:
            raise serializers.ValidationError("预警不存在")
        
        # 验证处理人权限
        if 'processor' in validated_data:
            processor = validated_data['processor']
            # 检查处理人是否有权限处理该预警
            # 1. 系统管理员可以处理所有预警
            if processor.has_perm('alerts.admin_alert'):
                pass
            # 2. 预警接收人可以处理预警
            elif not AlertRecipient.objects.filter(
                alert=alert,
                user=processor
            ).exists():
                raise serializers.ValidationError("您不是该预警的接收人，无权处理")
        
        # 处理特殊的处理类型
        processing_type = validated_data.get('processing_type')
        
        # 如果是委托处理，需要额外验证
        if processing_type == 'delegate' and 'delegated_to' in validated_data:
            # 验证被委托人是否存在且激活
            delegated_to = validated_data['delegated_to']
            if not delegated_to.is_active:
                raise serializers.ValidationError("被委托人账户未激活")
        
        # 保存处理记录
        record = super().create(validated_data)
        
        # 记录日志
        logger.info(
            f"创建预警处理记录: 预警ID={record.alert.id}, "
            f"处理人={record.processor_name}, 处理类型={record.processing_type_display}"
        )
        
        return record


class AlertProcessingRecordCreateSerializer(serializers.Serializer):
    """
    创建预警处理记录的专用序列化器
    """
    processing_type = serializers.ChoiceField(
        choices=[pt[0] for pt in AlertProcessingRecord.PROCESSING_TYPES],
        required=True,
        label='处理类型'
    )
    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        label='处理备注'
    )
    delegated_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_active=True),
        required=False,
        allow_null=True,
        label='委托给'
    )
    processing_metadata = serializers.JSONField(
        required=False,
        allow_null=True,
        default=dict,
        label='处理元数据'
    )
    
    def validate(self, data):
        """
        验证数据
        """
        processing_type = data.get('processing_type')
        
        # 如果是委托处理，必须提供被委托人
        if processing_type == 'delegate' and not data.get('delegated_to'):
            raise serializers.ValidationError("委托处理必须指定被委托人")
        
        # 如果不是委托处理，不应该有被委托人
        if processing_type != 'delegate' and data.get('delegated_to'):
            raise serializers.ValidationError("只有委托处理可以指定被委托人")
        
        # 验证元数据格式
        if 'processing_metadata' in data and data['processing_metadata']:
            try:
                # 确保是有效的JSON
                if not isinstance(data['processing_metadata'], (dict, list)):
                    raise serializers.ValidationError("处理元数据必须是有效的JSON对象或数组")
            except (ValueError, TypeError):
                raise serializers.ValidationError("处理元数据格式无效")
        
        return data


class AlertProcessingEfficiencySerializer(serializers.ModelSerializer):
    """
    预警处理效率序列化器
    """
    # 关联对象的序列化
    primary_processor_name = serializers.SerializerMethodField(read_only=True)
    involved_processor_names = serializers.SerializerMethodField(read_only=True)
    efficiency_status_display = serializers.SerializerMethodField(read_only=True)
    time_to_acknowledge_formatted = serializers.SerializerMethodField(read_only=True)
    time_to_resolve_formatted = serializers.SerializerMethodField(read_only=True)
    total_processing_time_formatted = serializers.SerializerMethodField(read_only=True)
    
    class Meta:
        model = AlertProcessingEfficiency
        fields = [
            'id', 'alert', 'time_to_acknowledge_seconds',
            'time_to_acknowledge_formatted', 'time_to_resolve_seconds',
            'time_to_resolve_formatted', 'total_processing_time_seconds',
            'total_processing_time_formatted', 'processing_count',
            'escalated_count', 'delegates_count', 'primary_processor',
            'primary_processor_name', 'involved_processors',
            'involved_processor_names', 'efficiency_rating',
            'efficiency_status', 'efficiency_status_display',
            'completed_at', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'created_at', 'updated_at', 'processing_count',
            'escalated_count', 'delegates_count', 'primary_processor',
            'involved_processors', 'efficiency_rating',
            'efficiency_status', 'completed_at'
        ]
    
    def get_primary_processor_name(self, obj):
        """
        获取主要处理人名称
        """
        return obj.primary_processor.name if obj.primary_processor else None
    
    def get_involved_processor_names(self, obj):
        """
        获取参与处理人的名称列表
        """
        return [user.name for user in obj.involved_processors.all()]
    
    def get_efficiency_status_display(self, obj):
        """
        获取效率状态显示文本
        """
        status_mapping = {
            'timely': '及时',
            'delayed': '延迟',
            'overdue': '逾期'
        }
        return status_mapping.get(obj.efficiency_status, obj.efficiency_status)
    
    def format_time_seconds(self, seconds):
        """
        格式化时间（秒）为可读格式
        """
        if seconds is None:
            return ''
            
        hours, remainder = divmod(seconds, 3600)
        minutes, secs = divmod(remainder, 60)
        
        if hours > 0:
            return f"{hours}小时{minutes}分钟{secs}秒"
        elif minutes > 0:
            return f"{minutes}分钟{secs}秒"
        else:
            return f"{secs}秒"
    
    def get_time_to_acknowledge_formatted(self, obj):
        """
        获取格式化的确认响应时间
        """
        return self.format_time_seconds(obj.time_to_acknowledge_seconds)
    
    def get_time_to_resolve_formatted(self, obj):
        """
        获取格式化的解决响应时间
        """
        return self.format_time_seconds(obj.time_to_resolve_seconds)
    
    def get_total_processing_time_formatted(self, obj):
        """
        获取格式化的总处理时间
        """
        return self.format_time_seconds(obj.total_processing_time_seconds)


class AlertDelegationSerializer(serializers.ModelSerializer):
    """
    预警委托记录序列化器
    """
    # 关联对象的序列化
    delegator_name = serializers.SerializerMethodField(read_only=True)
    delegatee_name = serializers.SerializerMethodField(read_only=True)
    alert_summary = serializers.SerializerMethodField(read_only=True)
    status_display = serializers.SerializerMethodField(read_only=True)
    
    class Meta:
        model = AlertDelegation
        fields = [
            'id', 'alert', 'alert_summary', 'delegator', 'delegator_name',
            'delegatee', 'delegatee_name', 'status', 'status_display',
            'delegated_at', 'accepted_at', 'completed_at', 'reason',
            'deadline', 'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'delegated_at', 'accepted_at', 'completed_at',
            'created_at', 'updated_at'
        ]
    
    def get_delegator_name(self, obj):
        """
        获取委托人名称
        """
        return obj.delegator.name if obj.delegator else '系统'
    
    def get_delegatee_name(self, obj):
        """
        获取被委托人名称
        """
        return obj.delegatee.name if obj.delegatee else None
    
    def get_alert_summary(self, obj):
        """
        获取预警摘要信息
        """
        return {
            'id': obj.alert.id,
            'title': obj.alert.title,
            'alert_level': obj.alert.alert_level.level,
            'alert_type': obj.alert.alert_type.name,
            'trigger_time': obj.alert.trigger_time.isoformat() if obj.alert.trigger_time else None
        }
    
    def get_status_display(self, obj):
        """
        获取状态显示文本
        """
        return dict(obj.STATUS_CHOICES).get(obj.status, obj.status)
    
    def validate(self, data):
        """
        验证委托数据
        """
        alert = data.get('alert')
        delegator = data.get('delegator')
        delegatee = data.get('delegatee')
        deadline = data.get('deadline')
        
        # 验证预警状态
        if alert and alert.status.code not in ['triggered', 'acknowledged']:
            raise serializers.ValidationError("只能委托未解决的预警")
        
        # 验证委托人和被委托人不能是同一人
        if delegator and delegatee and delegator == delegatee:
            raise serializers.ValidationError("不能将预警委托给自己")
        
        # 验证截止时间
        if deadline and deadline <= timezone.now():
            raise serializers.ValidationError("截止时间必须晚于当前时间")
        
        # 验证被委托人是否有处理预警的权限
        if delegatee and not delegatee.has_perm('alerts.process_alert'):
            raise serializers.ValidationError("被委托人没有处理预警的权限")
        
        return data
    
    def create(self, validated_data):
        """
        创建委托记录
        """
        delegation = super().create(validated_data)
        
        # 创建处理记录
        AlertProcessingRecord.objects.create(
            alert=delegation.alert,
            processor=delegation.delegator,
            processing_type='delegate',
            comment=f"委托给{delegation.delegatee_name}处理，原因: {delegation.reason or '未说明'}",
            delegated_to=delegation.delegatee
        )
        
        # 记录日志
        logger.info(
            f"创建预警委托记录: 预警ID={delegation.alert.id}, "
            f"委托人={delegation.delegator_name}, 被委托人={delegation.delegatee_name}"
        )
        
        return delegation


class AlertDelegationActionSerializer(serializers.Serializer):
    """
    委托操作（接受/拒绝）序列化器
    """
    reason = serializers.CharField(
        required=False,
        allow_blank=True,
        label='原因'
    )
    
    def validate(self, data):
        """
        验证数据
        """
        # 验证操作是否合法
        if 'context' in self and 'delegation' in self.context:
            delegation = self.context['delegation']
            user = self.context['request'].user
            
            # 验证委托状态
            if delegation.status != 'pending':
                raise serializers.ValidationError(f"委托已被{delegation.get_status_display()}，无法操作")
            
            # 验证用户身份
            if delegation.delegatee != user:
                raise serializers.ValidationError("只有被委托人可以操作")
        
        return data


class AlertActionSerializer(serializers.ModelSerializer):
    """
    预警处理动作序列化器
    """
    # 显示信息
    action_type_display = serializers.SerializerMethodField(read_only=True)
    
    class Meta:
        model = AlertAction
        fields = [
            'id', 'name', 'code', 'action_type', 'action_type_display',
            'is_active', 'requires_confirmation', 'description',
            'action_config', 'required_permissions', 'trigger_conditions',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_action_type_display(self, obj):
        """
        获取动作类型显示文本
        """
        return dict(obj.ACTION_TYPES).get(obj.action_type, obj.action_type)
    
    def validate(self, data):
        """
        验证动作数据
        """
        # 验证动作代码唯一性
        code = data.get('code')
        if code:
            instance = self.instance
            existing = AlertAction.objects.filter(code=code).first()
            if existing and (not instance or existing.id != instance.id):
                raise serializers.ValidationError("动作代码已存在")
        
        # 验证动作配置格式
        if 'action_config' in data and data['action_config']:
            try:
                # 确保是有效的JSON
                if not isinstance(data['action_config'], dict):
                    raise serializers.ValidationError("动作配置必须是有效的JSON对象")
            except (ValueError, TypeError):
                raise serializers.ValidationError("动作配置格式无效")
        
        # 验证触发条件格式
        if 'trigger_conditions' in data and data['trigger_conditions']:
            try:
                # 确保是有效的JSON
                if not isinstance(data['trigger_conditions'], dict):
                    raise serializers.ValidationError("触发条件必须是有效的JSON对象")
            except (ValueError, TypeError):
                raise serializers.ValidationError("触发条件格式无效")
        
        # 验证所需权限格式
        if 'required_permissions' in data and data['required_permissions']:
            try:
                # 确保是有效的JSON数组
                if not isinstance(data['required_permissions'], list):
                    raise serializers.ValidationError("所需权限必须是有效的JSON数组")
            except (ValueError, TypeError):
                raise serializers.ValidationError("所需权限格式无效")
        
        return data


class AlertActionExecuteSerializer(serializers.Serializer):
    """
    执行动作的序列化器
    """
    action_id = serializers.PrimaryKeyRelatedField(
        queryset=AlertAction.objects.filter(is_active=True),
        required=True,
        label='动作ID'
    )
    action_params = serializers.JSONField(
        required=False,
        default=dict,
        label='动作参数'
    )
    confirm_execution = serializers.BooleanField(
        required=False,
        default=False,
        label='确认执行'
    )
    
    def validate(self, data):
        """
        验证动作执行数据
        """
        action = data.get('action_id')
        confirm_execution = data.get('confirm_execution')
        
        # 验证需要确认的动作
        if action.requires_confirmation and not confirm_execution:
            raise serializers.ValidationError("此动作需要确认执行")
        
        # 验证用户权限
        if 'context' in self and 'request' in self.context:
            user = self.context['request'].user
            can_execute, error_msg = action.can_execute(user, self.context.get('alert'))
            if not can_execute:
                raise serializers.ValidationError(error_msg)
        
        # 验证动作参数格式
        if 'action_params' in data and data['action_params']:
            try:
                # 确保是有效的JSON
                if not isinstance(data['action_params'], dict):
                    raise serializers.ValidationError("动作参数必须是有效的JSON对象")
            except (ValueError, TypeError):
                raise serializers.ValidationError("动作参数格式无效")
        
        return data


class AlertProcessingBulkActionSerializer(serializers.Serializer):
    """
    预警批量处理序列化器
    """
    alert_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=True,
        min_length=1,
        label='预警ID列表'
    )
    action_type = serializers.ChoiceField(
        choices=['acknowledge', 'resolve', 'reject', 'mark_read', 'mark_unread'],
        required=True,
        label='处理类型'
    )
    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        label='处理备注'
    )
    
    def validate_alert_ids(self, value):
        """
        验证预警ID列表
        """
        # 验证预警是否存在且未被删除
        alerts = Alert.objects.filter(id__in=value, is_deleted=False)
        if len(alerts) != len(value):
            # 找出不存在的预警ID
            existing_ids = set(alerts.values_list('id', flat=True))
            invalid_ids = [aid for aid in value if aid not in existing_ids]
            raise serializers.ValidationError(f"以下预警不存在或已删除: {invalid_ids}")
        
        return value
    
    def validate(self, data):
        """
        验证批量操作数据
        """
        alert_ids = data.get('alert_ids')
        action_type = data.get('action_type')
        
        # 获取预警对象
        alerts = Alert.objects.filter(id__in=alert_ids)
        
        # 验证用户权限
        if 'context' in self and 'request' in self.context:
            user = self.context['request'].user
            
            # 检查用户是否有权限处理所有预警
            for alert in alerts:
                # 系统管理员可以处理所有预警
                if user.has_perm('alerts.admin_alert'):
                    continue
                
                # 检查是否是预警接收人
                if not AlertRecipient.objects.filter(alert=alert, user=user).exists():
                    raise serializers.ValidationError(
                        f"您不是预警 {alert.id} 的接收人，无权处理"
                    )
        
        # 验证预警状态是否适合执行操作
        valid_status_mapping = {
            'acknowledge': ['triggered'],
            'resolve': ['triggered', 'acknowledged'],
            'reject': ['triggered', 'acknowledged'],
            'mark_read': ['triggered', 'acknowledged'],
            'mark_unread': ['triggered', 'acknowledged']
        }
        
        valid_statuses = valid_status_mapping.get(action_type, [])
        for alert in alerts:
            if alert.status.code not in valid_statuses:
                raise serializers.ValidationError(
                    f"预警 {alert.id} 的状态不适合执行 {action_type} 操作"
                )
        
        return data
