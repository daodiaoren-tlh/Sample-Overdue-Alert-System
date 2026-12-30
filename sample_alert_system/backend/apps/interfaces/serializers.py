from rest_framework import serializers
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
from django.utils.translation import gettext_lazy as _
import json
from rest_framework.exceptions import ValidationError


class InterfaceTypeSerializer(serializers.ModelSerializer):
    """
    接口类型序列化器
    """
    class Meta:
        model = InterfaceType
        fields = [
            'id', 'name', 'code', 'description', 
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']
    
    def validate_code(self, value):
        """
        验证接口类型代码的唯一性
        """
        if self.instance:
            if InterfaceType.objects.exclude(id=self.instance.id).filter(code=value).exists():
                raise serializers.ValidationError(_('接口类型代码已存在'))
        else:
            if InterfaceType.objects.filter(code=value).exists():
                raise serializers.ValidationError(_('接口类型代码已存在'))
        return value


class InterfaceConnectionSerializer(serializers.ModelSerializer):
    """
    接口连接配置序列化器
    """
    interface_type_name = serializers.CharField(source='interface_type.name', read_only=True)
    interface_type_code = serializers.CharField(source='interface_type.code', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    auth_type_display = serializers.CharField(source='get_auth_type_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True, default=None)
    updated_by_name = serializers.CharField(source='updated_by.username', read_only=True, default=None)
    
    class Meta:
        model = InterfaceConnection
        fields = [
            'id', 'name', 'interface_type', 'interface_type_name', 'interface_type_code',
            'base_url', 'endpoint', 'status', 'status_display', 'auth_type', 'auth_type_display',
            'username', 'password', 'api_key', 'token_url', 'client_id', 'client_secret',
            'config_data', 'is_default', 'created_by', 'created_by_name', 'updated_by', 
            'updated_by_name', 'created_at', 'updated_at', 'last_connected_at', 'error_message',
            'full_url'
        ]
        read_only_fields = ['created_at', 'updated_at', 'last_connected_at', 'full_url']
    
    def validate(self, data):
        """
        验证接口连接配置
        """
        # 根据认证类型验证必填字段
        auth_type = data.get('auth_type')
        
        if auth_type == InterfaceConnection.AuthenticationType.BASIC:
            if not data.get('username') or not data.get('password'):
                raise serializers.ValidationError(_('基本认证需要提供用户名和密码'))
        elif auth_type == InterfaceConnection.AuthenticationType.API_KEY:
            if not data.get('api_key'):
                raise serializers.ValidationError(_('API Key认证需要提供API Key'))
        elif auth_type == InterfaceConnection.AuthenticationType.OAUTH2:
            required_fields = ['token_url', 'client_id', 'client_secret']
            for field in required_fields:
                if not data.get(field):
                    raise serializers.ValidationError(_(f'OAuth2认证需要提供{field}'))
        
        # 验证唯一性约束
        name = data.get('name')
        interface_type = data.get('interface_type')
        
        if name and interface_type:
            if self.instance:
                query = InterfaceConnection.objects.exclude(id=self.instance.id)
            else:
                query = InterfaceConnection.objects.all()
            
            if query.filter(name=name, interface_type=interface_type).exists():
                raise serializers.ValidationError(_('相同接口类型下的接口名称不能重复'))
        
        # 验证默认接口设置
        if data.get('is_default'):
            if interface_type:
                if self.instance:
                    query = InterfaceConnection.objects.exclude(id=self.instance.id)
                else:
                    query = InterfaceConnection.objects.all()
                
                # 将同类型的其他默认接口取消默认
                query.filter(interface_type=interface_type, is_default=True).update(is_default=False)
        
        return data
    
    def to_representation(self, instance):
        """
        添加完整URL到序列化输出
        """
        representation = super().to_representation(instance)
        representation['full_url'] = instance.get_full_url()
        return representation


class InterfaceOperationSerializer(serializers.ModelSerializer):
    """
    接口操作定义序列化器
    """
    interface_type_name = serializers.CharField(source='interface_type.name', read_only=True)
    interface_type_code = serializers.CharField(source='interface_type.code', read_only=True)
    
    class Meta:
        model = InterfaceOperation
        fields = [
            'id', 'name', 'code', 'interface_type', 'interface_type_name', 'interface_type_code',
            'endpoint', 'method', 'request_schema', 'response_schema', 'description', 
            'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']
    
    def validate_code(self, value):
        """
        验证操作代码的唯一性
        """
        if self.instance:
            if InterfaceOperation.objects.exclude(id=self.instance.id).filter(code=value).exists():
                raise serializers.ValidationError(_('操作代码已存在'))
        else:
            if InterfaceOperation.objects.filter(code=value).exists():
                raise serializers.ValidationError(_('操作代码已存在'))
        return value
    
    def validate_request_schema(self, value):
        """
        验证请求参数模式是否为有效的JSON
        """
        return self._validate_json_schema(value)
    
    def validate_response_schema(self, value):
        """
        验证响应参数模式是否为有效的JSON
        """
        return self._validate_json_schema(value)
    
    def _validate_json_schema(self, value):
        """
        辅助方法：验证JSON模式
        """
        if value is None:
            return {}
        elif isinstance(value, str):
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                raise serializers.ValidationError(_('无效的JSON格式'))
        elif isinstance(value, dict):
            return value
        else:
            raise serializers.ValidationError(_('必须是有效的JSON对象'))


class InterfaceLogSerializer(serializers.ModelSerializer):
    """
    接口调用日志序列化器
    """
    interface_name = serializers.CharField(source='interface.name', read_only=True, default=None)
    operation_name = serializers.CharField(source='operation.name', read_only=True, default=None)
    operation_code = serializers.CharField(source='operation.code', read_only=True, default=None)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    triggered_by_name = serializers.CharField(source='triggered_by.username', read_only=True, default=None)
    
    class Meta:
        model = InterfaceLog
        fields = [
            'id', 'interface', 'interface_name', 'operation', 'operation_name', 'operation_code',
            'request_url', 'request_method', 'request_headers', 'request_body',
            'response_status', 'response_headers', 'response_body', 'status', 'status_display',
            'execution_time', 'error_message', 'triggered_by', 'triggered_by_name',
            'related_entity', 'related_entity_id', 'created_at', 'completed_at'
        ]
        read_only_fields = '__all__'


class InterfaceLogListSerializer(serializers.ModelSerializer):
    """
    接口调用日志列表序列化器（简化版，用于列表展示）
    """
    interface_name = serializers.CharField(source='interface.name', read_only=True, default=None)
    operation_name = serializers.CharField(source='operation.name', read_only=True, default=None)
    operation_code = serializers.CharField(source='operation.code', read_only=True, default=None)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = InterfaceLog
        fields = [
            'id', 'interface_name', 'operation_code', 'operation_name',
            'request_url', 'request_method', 'status', 'status_display',
            'execution_time', 'error_message', 'related_entity', 'related_entity_id',
            'created_at', 'completed_at'
        ]
        read_only_fields = '__all__'


class LISInterfaceConfigSerializer(serializers.ModelSerializer):
    """
    LIS系统接口配置序列化器
    """
    interface_name = serializers.CharField(source='interface.name', read_only=True)
    
    class Meta:
        model = LISInterfaceConfig
        fields = [
            'id', 'interface', 'interface_name', 'lis_system_type', 'query_interval',
            'auto_sync_enabled', 'last_sync_at', 'sync_batch_size', 'timeout_threshold',
            'ignore_specimen_types', 'custom_mapping'
        ]
        read_only_fields = ['last_sync_at']
    
    def validate_query_interval(self, value):
        """
        验证查询间隔必须为正数
        """
        if value <= 0:
            raise serializers.ValidationError(_('查询间隔必须为正数'))
        return value
    
    def validate_sync_batch_size(self, value):
        """
        验证同步批次大小必须为正数
        """
        if value <= 0:
            raise serializers.ValidationError(_('同步批次大小必须为正数'))
        return value
    
    def validate_timeout_threshold(self, value):
        """
        验证超时阈值必须为正数
        """
        if value <= 0:
            raise serializers.ValidationError(_('超时阈值必须为正数'))
        return value


class NotificationInterfaceConfigSerializer(serializers.ModelSerializer):
    """
    通知接口配置序列化器
    """
    interface_name = serializers.CharField(source='interface.name', read_only=True)
    notification_type_display = serializers.CharField(source='get_notification_type_display', read_only=True)
    
    class Meta:
        model = NotificationInterfaceConfig
        fields = [
            'id', 'interface', 'interface_name', 'notification_type', 'notification_type_display',
            'template_id', 'template_params', 'rate_limit', 'max_retries', 'retry_interval', 'is_active'
        ]
    
    def validate_rate_limit(self, value):
        """
        验证速率限制必须为非负数
        """
        if value < 0:
            raise serializers.ValidationError(_('速率限制不能为负数'))
        return value
    
    def validate_max_retries(self, value):
        """
        验证最大重试次数必须为非负数
        """
        if value < 0:
            raise serializers.ValidationError(_('最大重试次数不能为负数'))
        return value
    
    def validate_retry_interval(self, value):
        """
        验证重试间隔必须为非负数
        """
        if value < 0:
            raise serializers.ValidationError(_('重试间隔不能为负数'))
        return value


class InterfaceMappingSerializer(serializers.ModelSerializer):
    """
    接口数据映射序列化器
    """
    interface_operation_name = serializers.CharField(source='interface_operation.name', read_only=True)
    interface_operation_code = serializers.CharField(source='interface_operation.code', read_only=True)
    
    class Meta:
        model = InterfaceMapping
        fields = [
            'id', 'interface_operation', 'interface_operation_name', 'interface_operation_code',
            'source_field', 'target_field', 'field_type', 'default_value', 'transformation_rule',
            'is_required', 'description'
        ]
    
    def validate(self, data):
        """
        验证数据映射配置
        """
        source_field = data.get('source_field')
        target_field = data.get('target_field')
        interface_operation = data.get('interface_operation')
        
        if not source_field or not target_field:
            raise serializers.ValidationError(_('源字段和目标字段都不能为空'))
        
        # 验证相同操作下的源字段唯一性
        if interface_operation:
            if self.instance:
                query = InterfaceMapping.objects.exclude(id=self.instance.id)
            else:
                query = InterfaceMapping.objects.all()
            
            if query.filter(interface_operation=interface_operation, source_field=source_field).exists():
                raise serializers.ValidationError(_('相同操作下的源字段不能重复'))
        
        return data


class InterfaceCallbackSerializer(serializers.ModelSerializer):
    """
    接口回调配置序列化器
    """
    class Meta:
        model = InterfaceCallback
        fields = [
            'id', 'name', 'callback_url', 'secret_key', 'event_type', 'http_method',
            'request_format', 'is_active', 'max_retries', 'retry_interval',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']
    
    def validate_max_retries(self, value):
        """
        验证最大重试次数必须为非负数
        """
        if value < 0:
            raise serializers.ValidationError(_('最大重试次数不能为负数'))
        return value
    
    def validate_retry_interval(self, value):
        """
        验证重试间隔必须为非负数
        """
        if value < 0:
            raise serializers.ValidationError(_('重试间隔不能为负数'))
        return value
    
    def validate_callback_url(self, value):
        """
        验证回调URL格式
        """
        if not value.startswith(('http://', 'https://')):
            raise serializers.ValidationError(_('回调URL必须以http://或https://开头'))
        return value


class CallbackLogSerializer(serializers.ModelSerializer):
    """
    回调执行日志序列化器
    """
    callback_name = serializers.CharField(source='callback.name', read_only=True, default=None)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = CallbackLog
        fields = [
            'id', 'callback', 'callback_name', 'event_type', 'event_data',
            'request_url', 'request_method', 'request_headers', 'request_body',
            'response_status', 'response_body', 'status', 'status_display',
            'retry_count', 'next_retry_at', 'error_message', 'created_at', 'completed_at'
        ]
        read_only_fields = '__all__'


class CallbackLogListSerializer(serializers.ModelSerializer):
    """
    回调执行日志列表序列化器（简化版，用于列表展示）
    """
    callback_name = serializers.CharField(source='callback.name', read_only=True, default=None)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = CallbackLog
        fields = [
            'id', 'callback_name', 'event_type', 'status', 'status_display',
            'retry_count', 'next_retry_at', 'error_message', 'created_at', 'completed_at'
        ]
        read_only_fields = '__all__'


class InterfaceTestRequestSerializer(serializers.Serializer):
    """
    接口测试请求序列化器
    """
    interface_id = serializers.IntegerField(required=True, label=_('接口连接ID'))
    operation_id = serializers.IntegerField(required=True, label=_('操作ID'))
    request_params = serializers.DictField(required=False, default=dict, label=_('请求参数'))
    request_headers = serializers.DictField(required=False, default=dict, label=_('请求头'))
    
    def validate_interface_id(self, value):
        """
        验证接口连接是否存在
        """
        try:
            interface = InterfaceConnection.objects.get(id=value)
            return value
        except InterfaceConnection.DoesNotExist:
            raise serializers.ValidationError(_('接口连接不存在'))
    
    def validate_operation_id(self, value):
        """
        验证操作是否存在
        """
        try:
            operation = InterfaceOperation.objects.get(id=value)
            return value
        except InterfaceOperation.DoesNotExist:
            raise serializers.ValidationError(_('操作不存在'))
    
    def validate(self, data):
        """
        验证接口和操作是否匹配
        """
        interface = InterfaceConnection.objects.get(id=data['interface_id'])
        operation = InterfaceOperation.objects.get(id=data['operation_id'])
        
        if interface.interface_type != operation.interface_type:
            raise serializers.ValidationError(_('接口连接和操作的接口类型不匹配'))
        
        return data


class LISDataSyncRequestSerializer(serializers.Serializer):
    """
    LIS数据同步请求序列化器
    """
    interface_id = serializers.IntegerField(required=True, label=_('接口连接ID'))
    start_time = serializers.DateTimeField(required=False, label=_('开始时间'))
    end_time = serializers.DateTimeField(required=False, label=_('结束时间'))
    batch_size = serializers.IntegerField(required=False, default=100, label=_('批次大小'))
    force_sync = serializers.BooleanField(required=False, default=False, label=_('强制同步'))
    
    def validate_batch_size(self, value):
        """
        验证批次大小必须为正数
        """
        if value <= 0:
            raise serializers.ValidationError(_('批次大小必须为正数'))
        return value


class NotificationSendRequestSerializer(serializers.Serializer):
    """
    发送通知请求序列化器
    """
    interface_id = serializers.IntegerField(required=True, label=_('接口连接ID'))
    recipients = serializers.ListField(required=True, label=_('接收者列表'), 
                                     child=serializers.CharField(max_length=200))
    subject = serializers.CharField(required=False, max_length=500, label=_('标题'))
    content = serializers.CharField(required=True, label=_('内容'))
    template_params = serializers.DictField(required=False, default=dict, label=_('模板参数'))
    related_entity = serializers.CharField(required=False, max_length=200, label=_('关联实体'))
    related_entity_id = serializers.CharField(required=False, max_length=200, label=_('关联实体ID'))
    
    def validate_interface_id(self, value):
        """
        验证接口连接是否存在且为通知类型
        """
        try:
            interface = InterfaceConnection.objects.get(id=value)
            # 检查是否有关联的通知配置
            if not hasattr(interface, 'notification_config'):
                raise serializers.ValidationError(_('该接口不是通知接口'))
            return value
        except InterfaceConnection.DoesNotExist:
            raise serializers.ValidationError(_('接口连接不存在'))
    
    def validate_recipients(self, value):
        """
        验证接收者列表
        """
        if not value or len(value) == 0:
            raise serializers.ValidationError(_('接收者列表不能为空'))
        return value
