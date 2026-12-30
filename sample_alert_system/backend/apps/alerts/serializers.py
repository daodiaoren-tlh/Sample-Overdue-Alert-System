from rest_framework import serializers
from django.utils import timezone
from apps.alerts.models import (
    Alert, AlertRecipient, AlertPushLog, AlertNotificationSetting,
    AlertLevel, AlertStatus, AlertType
)
from apps.samples.models import Sample
from apps.accounts.models import User
import logging

logger = logging.getLogger(__name__)


class AlertLevelSerializer(serializers.ModelSerializer):
    """
    预警级别序列化器
    """
    class Meta:
        model = AlertLevel
        fields = ['id', 'name', 'level', 'description', 'color_code']
        read_only_fields = ['id']


class AlertStatusSerializer(serializers.ModelSerializer):
    """
    预警状态序列化器
    """
    class Meta:
        model = AlertStatus
        fields = ['id', 'name', 'code', 'description']
        read_only_fields = ['id']


class AlertTypeSerializer(serializers.ModelSerializer):
    """
    预警类型序列化器
    """
    class Meta:
        model = AlertType
        fields = ['id', 'name', 'code', 'description']
        read_only_fields = ['id']


class SampleBriefSerializer(serializers.ModelSerializer):
    """
    标本简要信息序列化器
    """
    sample_type_name = serializers.CharField(source='sample_type.name', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    operator_name = serializers.CharField(source='operator.name', read_only=True)
    
    class Meta:
        model = Sample
        fields = [
            'id', 'barcode', 'sample_type_name', 'patient_id', 'patient_name',
            'department_name', 'received_time', 'status', 'operator_name',
            'is_timeout', 'remaining_time'
        ]


class AlertRecipientSerializer(serializers.ModelSerializer):
    """
    预警接收人序列化器
    """
    user_name = serializers.CharField(source='user.name', read_only=True)
    user_role = serializers.SerializerMethodField(read_only=True)
    
    class Meta:
        model = AlertRecipient
        fields = [
            'id', 'alert', 'user', 'user_name', 'user_role', 'status',
            'acknowledged_at', 'is_escalated', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'user_name', 'user_role']
    
    def get_user_role(self, obj):
        """
        获取用户角色
        """
        roles = obj.user.roles.values_list('name', flat=True)
        return list(roles) if roles else []


class AlertRecipientUpdateSerializer(serializers.ModelSerializer):
    """
    更新预警接收状态序列化器
    """
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)
    
    class Meta:
        model = AlertRecipient
        fields = ['status', 'comment']
    
    def update(self, instance, validated_data):
        """
        更新接收状态
        """
        status = validated_data.get('status')
        comment = validated_data.get('comment', '')
        
        # 如果状态变为已确认，记录确认时间
        if status == 'acknowledged' and instance.status != 'acknowledged':
            instance.acknowledged_at = timezone.now()
        
        instance.status = status
        instance.comment = comment
        instance.save(update_fields=['status', 'acknowledged_at', 'comment'])
        
        # 检查是否所有接收人都已确认
        check_all_recipients_acknowledged(instance.alert)
        
        return instance


class AlertPushLogSerializer(serializers.ModelSerializer):
    """
    预警推送日志序列化器
    """
    recipient_name = serializers.CharField(source='recipient.name', read_only=True)
    channel_name = serializers.SerializerMethodField(read_only=True)
    
    class Meta:
        model = AlertPushLog
        fields = [
            'id', 'alert', 'recipient', 'recipient_name', 'channel', 'channel_name',
            'status', 'push_time', 'failure_reason', 'retry_count', 'created_at'
        ]
        read_only_fields = ['id', 'created_at', 'recipient_name', 'channel_name']
    
    def get_channel_name(self, obj):
        """
        获取推送渠道名称
        """
        channel_map = {
            'system': '系统内通知',
            'sms': '短信',
            'email': '邮件',
            'wechat': '微信',
            'phone': '电话'
        }
        return channel_map.get(obj.channel, obj.channel)


class AlertCreateSerializer(serializers.ModelSerializer):
    """
    创建预警序列化器
    """
    class Meta:
        model = Alert
        fields = [
            'sample', 'alert_level', 'alert_type', 'status', 'trigger_minutes',
            'timeout_minutes', 'description', 'is_escalated', 'is_read'
        ]
        read_only_fields = ['is_read', 'status']
    
    def create(self, validated_data):
        """
        创建预警并自动分配接收人
        """
        request = self.context.get('request')
        
        # 设置默认值
        validated_data['created_by'] = request.user if request else None
        validated_data['status'] = 'pending'
        validated_data['is_read'] = False
        
        # 创建预警
        alert = super().create(validated_data)
        
        # 自动分配接收人
        assign_alert_recipients(alert)
        
        # 触发推送
        from apps.alerts.tasks import push_alert_notifications
        push_alert_notifications(alert.id)
        
        return alert


class AlertUpdateSerializer(serializers.ModelSerializer):
    """
    更新预警序列化器
    """
    class Meta:
        model = Alert
        fields = [
            'status', 'alert_level', 'description', 'is_escalated', 
            'is_read', 'acknowledged_by', 'acknowledged_at',
            'resolved_by', 'resolved_at', 'resolution_note'
        ]
    
    def update(self, instance, validated_data):
        """
        更新预警状态
        """
        request = self.context.get('request')
        
        # 如果状态变更为已确认
        if 'status' in validated_data and validated_data['status'] == 'acknowledged':
            if not instance.acknowledged_at:
                validated_data['acknowledged_at'] = timezone.now()
            if not instance.acknowledged_by and request:
                validated_data['acknowledged_by'] = request.user
        
        # 如果状态变更为已解决
        elif 'status' in validated_data and validated_data['status'] == 'resolved':
            if not instance.resolved_at:
                validated_data['resolved_at'] = timezone.now()
            if not instance.resolved_by and request:
                validated_data['resolved_by'] = request.user
        
        # 更新修改人
        validated_data['updated_by'] = request.user if request else None
        
        return super().update(instance, validated_data)


class AlertListSerializer(serializers.ModelSerializer):
    """
    预警列表序列化器
    """
    sample = SampleBriefSerializer(read_only=True)
    alert_level_name = serializers.CharField(source='alert_level.name', read_only=True)
    alert_level_color = serializers.CharField(source='alert_level.color_code', read_only=True)
    alert_type_name = serializers.CharField(source='alert_type.name', read_only=True)
    status_name = serializers.CharField(source='status.name', read_only=True)
    recipient_count = serializers.SerializerMethodField(read_only=True)
    acknowledged_count = serializers.SerializerMethodField(read_only=True)
    
    class Meta:
        model = Alert
        fields = [
            'id', 'sample', 'alert_level_name', 'alert_level_color',
            'alert_type_name', 'status_name', 'trigger_time',
            'timeout_minutes', 'description', 'is_escalated',
            'is_read', 'recipient_count', 'acknowledged_count',
            'created_at', 'updated_at'
        ]
    
    def get_recipient_count(self, obj):
        """
        获取接收人数
        """
        return obj.recipients.count()
    
    def get_acknowledged_count(self, obj):
        """
        获取已确认接收人数
        """
        return obj.recipients.filter(status='acknowledged').count()


class AlertDetailSerializer(serializers.ModelSerializer):
    """
    预警详情序列化器
    """
    sample = SampleBriefSerializer(read_only=True)
    alert_level = AlertLevelSerializer(read_only=True)
    alert_type = AlertTypeSerializer(read_only=True)
    status = AlertStatusSerializer(read_only=True)
    recipients = AlertRecipientSerializer(many=True, read_only=True)
    push_logs = AlertPushLogSerializer(many=True, read_only=True)
    created_by_name = serializers.CharField(source='created_by.name', read_only=True)
    updated_by_name = serializers.CharField(source='updated_by.name', read_only=True)
    acknowledged_by_name = serializers.CharField(source='acknowledged_by.name', read_only=True)
    resolved_by_name = serializers.CharField(source='resolved_by.name', read_only=True)
    
    class Meta:
        model = Alert
        fields = [
            'id', 'sample', 'alert_level', 'alert_type', 'status',
            'trigger_time', 'trigger_minutes', 'timeout_minutes',
            'description', 'is_escalated', 'is_read', 'recipients',
            'push_logs', 'acknowledged_by', 'acknowledged_by_name',
            'acknowledged_at', 'resolved_by', 'resolved_by_name',
            'resolved_at', 'resolution_note', 'created_by_name',
            'updated_by_name', 'created_at', 'updated_at'
        ]


class AlertNotificationSettingSerializer(serializers.ModelSerializer):
    """
    预警通知设置序列化器
    """
    user_name = serializers.CharField(source='user.name', read_only=True)
    
    class Meta:
        model = AlertNotificationSetting
        fields = [
            'id', 'user', 'user_name', 'enable_system_notification',
            'enable_sms', 'enable_email', 'enable_wechat', 'enable_phone',
            'notification_threshold', 'dnd_start_time', 'dnd_end_time',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'user_name']
    
    def validate_notification_threshold(self, value):
        """
        验证通知阈值
        """
        if value < 0:
            raise serializers.ValidationError("通知阈值不能为负数")
        return value
    
    def update(self, instance, validated_data):
        """
        更新通知设置
        """
        # 确保非管理员用户不能修改其他用户的设置
        request = self.context.get('request')
        if request and instance.user != request.user:
            from apps.accounts.permissions import IsAdmin
            if not IsAdmin().has_permission(request, None):
                raise serializers.ValidationError("无权修改其他用户的通知设置")
        
        return super().update(instance, validated_data)


class AlertBatchActionSerializer(serializers.Serializer):
    """
    预警批量操作序列化器
    """
    alert_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=True,
        help_text="要操作的预警ID列表"
    )
    action = serializers.ChoiceField(
        choices=['mark_read', 'mark_unread', 'acknowledge', 'resolve'],
        required=True,
        help_text="操作类型：标记已读、标记未读、确认、解决"
    )
    note = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
        help_text="操作备注"
    )
    
    def validate_alert_ids(self, value):
        """
        验证预警ID是否存在
        """
        existing_ids = Alert.objects.filter(id__in=value).values_list('id', flat=True)
        if len(existing_ids) != len(value):
            raise serializers.ValidationError("部分预警ID不存在")
        return value


class AlertStatisticsSerializer(serializers.Serializer):
    """
    预警统计序列化器
    """
    total_alerts = serializers.IntegerField()
    pending_alerts = serializers.IntegerField()
    acknowledged_alerts = serializers.IntegerField()
    resolved_alerts = serializers.IntegerField()
    timeout_alerts = serializers.IntegerField()
    warning_alerts = serializers.IntegerField()
    by_level = serializers.DictField()
    by_type = serializers.DictField()
    by_status = serializers.DictField()
    by_department = serializers.ListField(child=serializers.DictField())
    recent_alerts = serializers.IntegerField()


class AlertEscalationSerializer(serializers.Serializer):
    """
    预警升级序列化器
    """
    alert_id = serializers.IntegerField(required=True)
    escalation_reason = serializers.CharField(
        max_length=500,
        required=True,
        help_text="升级原因"
    )
    additional_recipients = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text="额外接收人ID列表"
    )
    
    def validate_alert_id(self, value):
        """
        验证预警是否存在
        """
        if not Alert.objects.filter(id=value).exists():
            raise serializers.ValidationError("预警不存在")
        return value
    
    def validate_additional_recipients(self, value):
        """
        验证额外接收人是否存在
        """
        if value:
            existing_ids = User.objects.filter(id__in=value).values_list('id', flat=True)
            if len(existing_ids) != len(value):
                raise serializers.ValidationError("部分接收人ID不存在")
        return value


def assign_alert_recipients(alert):
    """
    为预警分配接收人
    """
    try:
        recipients = []
        sample = alert.sample
        
        # 获取负责该标本的检验技师
        if sample.operator and sample.operator.has_role('technician'):
            recipients.append(sample.operator)
        
        # 获取标本类型相关的科室主任
        if sample.department:
            dept_directors = User.objects.filter(
                department=sample.department,
                roles__name='director'
            )
            recipients.extend(dept_directors)
        
        # 如果是严重级别预警，添加系统管理员
        if alert.alert_level.level <= 2:  # 严重或警告级别
            admins = User.objects.filter(roles__name='admin')
            recipients.extend(admins)
        
        # 去重
        recipients = list(set(recipients))
        
        # 创建预警接收人记录
        for user in recipients:
            AlertRecipient.objects.create(
                alert=alert,
                user=user,
                status='pending'
            )
            
    except Exception as e:
        logger.error(f"为预警 {alert.id} 分配接收人时出错: {str(e)}")


def check_all_recipients_acknowledged(alert):
    """
    检查是否所有接收人都已确认预警
    如果都已确认，自动更新预警状态为已确认
    """
    try:
        recipients = alert.recipients.filter(is_deleted=False)
        if recipients.exists() and all(r.status == 'acknowledged' for r in recipients):
            if alert.status.code != 'acknowledged':
                alert.status_id = 'acknowledged'
                alert.acknowledged_at = timezone.now()
                alert.save(update_fields=['status', 'acknowledged_at'])
    except Exception as e:
        logger.error(f"检查预警接收状态时出错: {str(e)}")
