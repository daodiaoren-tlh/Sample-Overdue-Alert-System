from rest_framework import serializers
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
import json
import re
from django.core.validators import URLValidator

User = get_user_model()


class SystemConfigSerializer(serializers.ModelSerializer):
    """
    系统配置序列化器
    """
    created_by = serializers.CharField(source='created_by.username', read_only=True)
    updated_by = serializers.CharField(source='updated_by.username', read_only=True)
    
    class Meta:
        model = SystemConfig
        fields = (
            'id', 'key', 'value', 'config_type', 'description', 
            'is_active', 'is_encrypted', 'is_system',
            'created_by', 'updated_by', 'created_at', 'updated_at'
        )
        read_only_fields = ('created_by', 'updated_by', 'created_at', 'updated_at')
    
    def validate_key(self, value):
        """
        验证配置键的格式
        """
        # 配置键只能包含字母、数字、下划线和点
        if not re.match(r'^[a-zA-Z0-9_\.]+$', value):
            raise serializers.ValidationError('配置键只能包含字母、数字、下划线和点')
        return value
    
    def validate_value(self, value):
        """
        根据配置类型验证值的格式
        """
        config_type = self.initial_data.get('config_type', 'string')
        
        if config_type == 'number':
            try:
                float(value)
            except ValueError:
                raise serializers.ValidationError('数字类型配置必须是有效的数字')
        elif config_type == 'boolean':
            if value.lower() not in ['true', 'false', '1', '0']:
                raise serializers.ValidationError('布尔类型配置必须是true、false、1或0')
        elif config_type == 'json':
            try:
                json.loads(value)
            except json.JSONDecodeError:
                raise serializers.ValidationError('JSON类型配置必须是有效的JSON格式')
        elif config_type == 'file':
            # 简单的文件路径验证
            if not value or not isinstance(value, str):
                raise serializers.ValidationError('文件路径不能为空且必须是字符串')
        
        return value
    
    def create(self, validated_data):
        """
        创建配置时设置创建人和更新人
        """
        validated_data['created_by'] = self.context['request'].user
        validated_data['updated_by'] = self.context['request'].user
        return super().create(validated_data)
    
    def update(self, instance, validated_data):
        """
        更新配置时设置更新人
        """
        validated_data['updated_by'] = self.context['request'].user
        return super().update(instance, validated_data)


class SystemConfigCreateSerializer(SystemConfigSerializer):
    """
    创建系统配置的序列化器
    """
    class Meta(SystemConfigSerializer.Meta):
        extra_kwargs = {
            'key': {'required': True},
            'value': {'required': True},
            'config_type': {'required': True}
        }


class SystemConfigUpdateSerializer(SystemConfigSerializer):
    """
    更新系统配置的序列化器
    """
    key = serializers.CharField(read_only=True)
    
    class Meta(SystemConfigSerializer.Meta):
        pass


class OperationLogSerializer(serializers.ModelSerializer):
    """
    操作日志序列化器
    """
    user = serializers.CharField(source='user.username', read_only=True)
    action_type_display = serializers.CharField(source='get_action_type_display', read_only=True)
    result_display = serializers.CharField(source='get_result_display', read_only=True)
    
    class Meta:
        model = OperationLog
        fields = (
            'id', 'user', 'username', 'action_type', 'action_type_display',
            'action_module', 'action_desc', 'result', 'result_display',
            'ip_address', 'user_agent', 'details', 'error_message',
            'execution_time', 'created_at'
        )
        read_only_fields = ('created_at',)


class OperationLogListSerializer(serializers.ModelSerializer):
    """
    操作日志列表序列化器（简化版）
    """
    user = serializers.CharField(source='user.username', read_only=True)
    action_type_display = serializers.CharField(source='get_action_type_display', read_only=True)
    result_display = serializers.CharField(source='get_result_display', read_only=True)
    
    class Meta:
        model = OperationLog
        fields = (
            'id', 'user', 'username', 'action_type', 'action_type_display',
            'action_module', 'action_desc', 'result', 'result_display',
            'ip_address', 'created_at'
        )
        read_only_fields = ('created_at',)


class DataBackupSerializer(serializers.ModelSerializer):
    """
    数据备份序列化器
    """
    created_by = serializers.CharField(source='created_by.username', read_only=True)
    backup_type_display = serializers.CharField(source='get_backup_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    file_size_readable = serializers.SerializerMethodField(read_only=True)
    
    class Meta:
        model = DataBackup
        fields = (
            'id', 'backup_type', 'backup_type_display', 'filename', 'file_path',
            'file_size', 'file_size_readable', 'status', 'status_display',
            'created_by', 'start_time', 'end_time', 'backup_duration',
            'backup_log', 'error_message', 'created_at',
            'file_exists'
        )
        read_only_fields = ('created_at', 'file_size_readable', 'file_exists')
    
    def get_file_size_readable(self, obj):
        """
        将文件大小转换为人类可读格式
        """
        size = obj.file_size
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.2f} {unit}"
            size /= 1024.0
        return f"{size:.2f} PB"


class DataBackupCreateSerializer(serializers.ModelSerializer):
    """
    创建数据备份的序列化器
    """
    class Meta:
        model = DataBackup
        fields = ('backup_type', 'filename', 'file_path')
    
    def validate_backup_type(self, value):
        """
        验证备份类型
        """
        valid_types = [choice[0] for choice in DataBackup.BACKUP_TYPES]
        if value not in valid_types:
            raise serializers.ValidationError(f'无效的备份类型，必须是: {valid_types}')
        return value


class BackupScheduleSerializer(serializers.ModelSerializer):
    """
    备份计划序列化器
    """
    frequency_display = serializers.CharField(source='get_frequency_display', read_only=True)
    backup_type_display = serializers.CharField(source='get_backup_type_display', read_only=True)
    
    class Meta:
        model = BackupSchedule
        fields = (
            'id', 'name', 'frequency', 'frequency_display', 'schedule_time',
            'day_of_week', 'day_of_month', 'backup_type', 'backup_type_display',
            'retention_days', 'is_active', 'last_execution', 'next_execution',
            'created_at', 'updated_at'
        )
        read_only_fields = ('created_at', 'updated_at', 'last_execution', 'next_execution')
    
    def validate(self, data):
        """
        验证计划时间配置的一致性
        """
        frequency = data.get('frequency')
        day_of_week = data.get('day_of_week')
        day_of_month = data.get('day_of_month')
        
        if frequency == 'weekly' and (not day_of_week or day_of_week < 1 or day_of_week > 7):
            raise serializers.ValidationError('每周备份必须指定有效的星期几(1-7)')
        
        if frequency == 'monthly' and (not day_of_month or day_of_month < 1 or day_of_month > 31):
            raise serializers.ValidationError('每月备份必须指定有效的日期(1-31)')
        
        return data


class InterfaceConfigSerializer(serializers.ModelSerializer):
    """
    接口配置序列化器
    """
    interface_type_display = serializers.CharField(source='get_interface_type_display', read_only=True)
    
    class Meta:
        model = InterfaceConfig
        fields = (
            'id', 'name', 'interface_type', 'interface_type_display', 'base_url',
            'api_key', 'username', 'password', 'timeout', 'headers',
            'extra_config', 'is_active', 'last_test_time', 'is_connected',
            'created_at', 'updated_at'
        )
        read_only_fields = ('created_at', 'updated_at', 'last_test_time', 'is_connected')
    
    def validate_base_url(self, value):
        """
        验证基础URL格式
        """
        if value:
            validator = URLValidator()
            try:
                validator(value)
            except serializers.ValidationError:
                raise serializers.ValidationError('无效的URL格式')
        return value
    
    def validate_timeout(self, value):
        """
        验证超时时间
        """
        if value <= 0:
            raise serializers.ValidationError('超时时间必须大于0')
        if value > 300:
            raise serializers.ValidationError('超时时间不能超过300秒')
        return value
    
    def validate(self, data):
        """
        验证接口配置的完整性
        """
        interface_type = data.get('interface_type')
        
        # LIS系统接口必须有基础URL
        if interface_type == 'lis' and not data.get('base_url'):
            raise serializers.ValidationError('LIS系统接口必须配置基础URL')
        
        # 短信服务可能需要API密钥或用户名密码
        if interface_type == 'sms':
            if not (data.get('api_key') or (data.get('username') and data.get('password'))):
                raise serializers.ValidationError('短信服务接口必须配置API密钥或用户名密码')
        
        # 微信服务需要额外配置
        if interface_type == 'wechat' and not data.get('extra_config'):
            raise serializers.ValidationError('微信服务接口必须配置额外参数')
        
        return data


class InterfaceConfigCreateSerializer(InterfaceConfigSerializer):
    """
    创建接口配置的序列化器
    """
    class Meta(InterfaceConfigSerializer.Meta):
        extra_kwargs = {
            'name': {'required': True},
            'interface_type': {'required': True}
        }


class InterfaceConfigUpdateSerializer(InterfaceConfigSerializer):
    """
    更新接口配置的序列化器
    """
    interface_type = serializers.CharField(read_only=True)
    
    class Meta(InterfaceConfigSerializer.Meta):
        pass


class SystemVersionSerializer(serializers.ModelSerializer):
    """
    系统版本序列化器
    """
    class Meta:
        model = SystemVersion
        fields = (
            'id', 'version', 'release_date', 'description', 'changelog',
            'is_current', 'download_url', 'created_at'
        )
        read_only_fields = ('created_at',)
    
    def validate_version(self, value):
        """
        验证版本号格式（简单的语义化版本验证）
        """
        # 简单的版本号格式验证：主版本.次版本.修订号
        if not re.match(r'^\d+(\.\d+){1,2}$', value):
            raise serializers.ValidationError('版本号格式应为：主版本.次版本.修订号（如1.0.0）')
        return value
    
    def validate_download_url(self, value):
        """
        验证下载URL格式
        """
        if value:
            validator = URLValidator()
            try:
                validator(value)
            except serializers.ValidationError:
                raise serializers.ValidationError('无效的URL格式')
        return value
    
    def create(self, validated_data):
        """
        创建新版本时，将旧版本的is_current设置为False
        """
        if validated_data.get('is_current', True):
            # 将所有现有版本设置为非当前版本
            SystemVersion.objects.filter(is_current=True).update(is_current=False)
        return super().create(validated_data)
    
    def update(self, instance, validated_data):
        """
        更新版本时，如果设置为当前版本，将其他版本设置为非当前版本
        """
        if 'is_current' in validated_data and validated_data['is_current']:
            # 将所有其他版本设置为非当前版本
            SystemVersion.objects.filter(is_current=True).exclude(id=instance.id).update(is_current=False)
        return super().update(instance, validated_data)


class SystemVersionCreateSerializer(SystemVersionSerializer):
    """
    创建系统版本的序列化器
    """
    class Meta(SystemVersionSerializer.Meta):
        extra_kwargs = {
            'version': {'required': True},
            'release_date': {'required': True}
        }


class SystemInfoSerializer(serializers.Serializer):
    """
    系统信息序列化器
    """
    current_version = serializers.CharField()
    system_name = serializers.CharField()
    system_desc = serializers.CharField()
    running_since = serializers.DateTimeField()
    total_users = serializers.IntegerField()
    active_users = serializers.IntegerField()
    total_alerts = serializers.IntegerField()
    pending_alerts = serializers.IntegerField()
    database_status = serializers.CharField()
    disk_usage = serializers.JSONField()
    memory_usage = serializers.JSONField()
    cpu_usage = serializers.FloatField()
    uptime = serializers.CharField()


class SystemHealthSerializer(serializers.Serializer):
    """
    系统健康状态序列化器
    """
    status = serializers.CharField()  # 'healthy', 'warning', 'critical'
    message = serializers.CharField()
    checks = serializers.JSONField()
    
    class Meta:
        fields = ('status', 'message', 'checks')


class SystemConfigBatchUpdateSerializer(serializers.Serializer):
    """
    批量更新系统配置的序列化器
    """
    configs = serializers.ListField(
        child=serializers.DictField(
            child=serializers.CharField(),
            required_fields=['key', 'value']
        )
    )
    
    def validate_configs(self, value):
        """
        验证配置列表
        """
        if not value:
            raise serializers.ValidationError('配置列表不能为空')
        
        for config in value:
            if 'key' not in config or 'value' not in config:
                raise serializers.ValidationError('每个配置项必须包含key和value')
            # 验证键格式
            if not re.match(r'^[a-zA-Z0-9_\.]+$', config['key']):
                raise serializers.ValidationError(f'配置键 {config["key"]} 格式无效')
        
        return value
