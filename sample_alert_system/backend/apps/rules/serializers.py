from rest_framework import serializers
from django.utils import timezone
from apps.rules.models import TimeoutRule, AlertTriggerNode, TimeoutRuleHistory, RuleGroup
from apps.samples.models import SampleType, TestItem


class RuleGroupSerializer(serializers.ModelSerializer):
    """
    规则分组序列化器
    """
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)
    updated_by_username = serializers.CharField(source='updated_by.username', read_only=True)
    
    class Meta:
        model = RuleGroup
        fields = [
            'id', 'name', 'description', 'is_active', 'created_at', 
            'updated_at', 'created_by_username', 'updated_by_username'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by_username', 'updated_by_username']
    
    def create(self, validated_data):
        request = self.context.get('request')
        validated_data['created_by'] = request.user
        validated_data['updated_by'] = request.user
        return super().create(validated_data)
    
    def update(self, instance, validated_data):
        request = self.context.get('request')
        validated_data['updated_by'] = request.user
        return super().update(instance, validated_data)


class AlertTriggerNodeSerializer(serializers.ModelSerializer):
    """
    预警触发节点序列化器
    """
    sample_type_name = serializers.CharField(source='sample_type.name', read_only=True)
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)
    updated_by_username = serializers.CharField(source='updated_by.username', read_only=True)
    
    class Meta:
        model = AlertTriggerNode
        fields = [
            'id', 'sample_type', 'sample_type_name', 'trigger_minutes', 
            'description', 'is_active', 'created_at', 'updated_at',
            'created_by_username', 'updated_by_username'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by_username', 'updated_by_username']
    
    def validate_trigger_minutes(self, value):
        if value < 0:
            raise serializers.ValidationError("触发时间不能为负数")
        return value
    
    def create(self, validated_data):
        request = self.context.get('request')
        validated_data['created_by'] = request.user
        validated_data['updated_by'] = request.user
        return super().create(validated_data)
    
    def update(self, instance, validated_data):
        request = self.context.get('request')
        validated_data['updated_by'] = request.user
        return super().update(instance, validated_data)


class TimeoutRuleSerializer(serializers.ModelSerializer):
    """
    超时规则基础序列化器
    """
    sample_type_name = serializers.CharField(source='sample_type.name', read_only=True)
    test_item_name = serializers.CharField(source='test_item.name', read_only=True, allow_null=True)
    rule_group_name = serializers.CharField(source='rule_group.name', read_only=True, allow_null=True)
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)
    updated_by_username = serializers.CharField(source='updated_by.username', read_only=True)
    
    class Meta:
        model = TimeoutRule
        fields = [
            'id', 'name', 'sample_type', 'sample_type_name', 'test_item', 'test_item_name',
            'timeout_minutes', 'priority', 'is_active', 'description', 'rule_group', 
            'rule_group_name', 'created_at', 'updated_at', 'created_by_username',
            'updated_by_username', 'version'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by_username', 
                           'updated_by_username', 'version']


class TimeoutRuleCreateSerializer(TimeoutRuleSerializer):
    """
    创建超时规则序列化器
    """
    def validate_timeout_minutes(self, value):
        if value <= 0:
            raise serializers.ValidationError("超时时间必须大于0")
        return value
    
    def validate(self, data):
        # 验证规则是否重复
        sample_type = data.get('sample_type')
        test_item = data.get('test_item')
        
        # 检查是否已存在相同的规则（相同标本类型和检验项目）
        existing_rules = TimeoutRule.objects.filter(
            sample_type=sample_type,
            is_active=True,
            is_deleted=False
        )
        
        if test_item:
            existing_rules = existing_rules.filter(test_item=test_item)
        else:
            # 如果是通用规则，需要检查是否已经存在其他通用规则
            existing_rules = existing_rules.filter(test_item__isnull=True)
        
        if existing_rules.exists():
            raise serializers.ValidationError("已存在相同配置的活跃规则")
        
        return data
    
    def create(self, validated_data):
        request = self.context.get('request')
        validated_data['created_by'] = request.user
        validated_data['updated_by'] = request.user
        
        # 创建新规则
        rule = super().create(validated_data)
        
        # 记录规则历史
        create_rule_history(rule, request.user)
        
        return rule


class TimeoutRuleUpdateSerializer(TimeoutRuleSerializer):
    """
    更新超时规则序列化器
    """
    def validate_timeout_minutes(self, value):
        if value <= 0:
            raise serializers.ValidationError("超时时间必须大于0")
        return value
    
    def update(self, instance, validated_data):
        request = self.context.get('request')
        validated_data['updated_by'] = request.user
        validated_data['version'] = instance.version + 1
        
        # 更新规则
        updated_rule = super().update(instance, validated_data)
        
        # 记录规则历史
        create_rule_history(updated_rule, request.user)
        
        return updated_rule


class TimeoutRuleDetailSerializer(TimeoutRuleSerializer):
    """
    超时规则详情序列化器
    """
    # 关联的预警触发节点
    trigger_nodes = AlertTriggerNodeSerializer(
        source='sample_type.alert_trigger_nodes', 
        many=True, 
        read_only=True
    )
    
    class Meta(TimeoutRuleSerializer.Meta):
        fields = TimeoutRuleSerializer.Meta.fields + ['trigger_nodes']


class TimeoutRuleHistorySerializer(serializers.ModelSerializer):
    """
    超时规则历史记录序列化器
    """
    rule_name = serializers.CharField(source='rule.name', read_only=True)
    sample_type_name = serializers.CharField(source='rule.sample_type.name', read_only=True)
    test_item_name = serializers.CharField(source='rule.test_item.name', read_only=True, allow_null=True)
    changed_by_username = serializers.CharField(source='changed_by.username', read_only=True)
    
    class Meta:
        model = TimeoutRuleHistory
        fields = [
            'id', 'rule', 'rule_name', 'sample_type_name', 'test_item_name',
            'timeout_minutes', 'priority', 'is_active', 'version', 'change_log',
            'changed_by_username', 'changed_at'
        ]
        read_only_fields = ['id', 'changed_at']


class RuleCopySerializer(serializers.Serializer):
    """
    复制规则序列化器
    """
    sample_type_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text="要复制到的标本类型ID列表"
    )
    name_suffix = serializers.CharField(
        max_length=50,
        required=False,
        default='_复制',
        help_text="复制后规则名称的后缀"
    )
    is_active = serializers.BooleanField(
        required=False,
        default=False,
        help_text="复制后的规则是否激活"
    )
    
    def validate_sample_type_ids(self, value):
        # 验证标本类型ID是否存在
        existing_ids = SampleType.objects.filter(id__in=value).values_list('id', flat=True)
        if len(existing_ids) != len(value):
            raise serializers.ValidationError("部分标本类型ID不存在")
        return value


class RuleBatchActivateSerializer(serializers.Serializer):
    """
    批量激活/停用规则序列化器
    """
    rule_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=True,
        help_text="要操作的规则ID列表"
    )
    is_active = serializers.BooleanField(
        required=True,
        help_text="是否激活"
    )
    
    def validate_rule_ids(self, value):
        # 验证规则ID是否存在
        existing_ids = TimeoutRule.objects.filter(id__in=value).values_list('id', flat=True)
        if len(existing_ids) != len(value):
            raise serializers.ValidationError("部分规则ID不存在")
        return value


def create_rule_history(rule, user):
    """
    创建规则历史记录
    """
    TimeoutRuleHistory.objects.create(
        rule=rule,
        timeout_minutes=rule.timeout_minutes,
        priority=rule.priority,
        is_active=rule.is_active,
        version=rule.version,
        change_log=f"修改规则: {rule.name}",
        changed_by=user
    )


class RuleConflictCheckSerializer(serializers.Serializer):
    """
    规则冲突检查序列化器
    """
    sample_type_id = serializers.IntegerField(required=True)
    test_item_id = serializers.IntegerField(required=False, allow_null=True)
    rule_id = serializers.IntegerField(required=False, allow_null=True)  # 用于更新时排除自身
    
    def validate(self, data):
        sample_type_id = data.get('sample_type_id')
        test_item_id = data.get('test_item_id')
        rule_id = data.get('rule_id')
        
        # 验证标本类型是否存在
        if not SampleType.objects.filter(id=sample_type_id).exists():
            raise serializers.ValidationError({"sample_type_id": "标本类型不存在"})
        
        # 如果指定了检验项目，验证是否存在
        if test_item_id and not TestItem.objects.filter(id=test_item_id).exists():
            raise serializers.ValidationError({"test_item_id": "检验项目不存在"})
        
        # 检查是否存在冲突规则
        conflict_rules = TimeoutRule.objects.filter(
            sample_type_id=sample_type_id,
            is_active=True,
            is_deleted=False
        )
        
        if test_item_id:
            conflict_rules = conflict_rules.filter(test_item_id=test_item_id)
        else:
            conflict_rules = conflict_rules.filter(test_item__isnull=True)
        
        if rule_id:
            conflict_rules = conflict_rules.exclude(id=rule_id)
        
        if conflict_rules.exists():
            return {
                **data,
                "has_conflict": True,
                "conflict_rule": TimeoutRuleSerializer(conflict_rules.first()).data
            }
        
        return {**data, "has_conflict": False}
