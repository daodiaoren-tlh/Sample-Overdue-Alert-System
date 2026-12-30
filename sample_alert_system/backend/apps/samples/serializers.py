from rest_framework import serializers
from apps.samples.models import (
    SampleType,
    TestItem,
    Sample,
    SampleTestItem,
    SampleBatch
)
from apps.accounts.models import Department
from django.utils import timezone
import re


class SampleTypeSerializer(serializers.ModelSerializer):
    """标本类型序列化器"""
    
    class Meta:
        model = SampleType
        fields = ['id', 'name', 'code', 'description', 'priority', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']
    
    def validate_code(self, value):
        """验证标本类型编码的唯一性"""
        if self.instance:
            if SampleType.objects.filter(code=value).exclude(id=self.instance.id).exists():
                raise serializers.ValidationError("标本类型编码已存在")
        else:
            if SampleType.objects.filter(code=value).exists():
                raise serializers.ValidationError("标本类型编码已存在")
        return value


class TestItemSerializer(serializers.ModelSerializer):
    """检验项目序列化器"""
    department_name = serializers.CharField(source='department.name', read_only=True)
    
    class Meta:
        model = TestItem
        fields = [
            'id', 'name', 'code', 'department', 'department_name',
            'description', 'unit', 'reference_range', 'is_active',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'department_name']
    
    def validate_code(self, value):
        """验证检验项目编码的唯一性"""
        if self.instance:
            if TestItem.objects.filter(code=value).exclude(id=self.instance.id).exists():
                raise serializers.ValidationError("检验项目编码已存在")
        else:
            if TestItem.objects.filter(code=value).exists():
                raise serializers.ValidationError("检验项目编码已存在")
        return value


class SampleTestItemSerializer(serializers.ModelSerializer):
    """标本检验项目关联序列化器"""
    test_item_name = serializers.CharField(source='test_item.name', read_only=True)
    test_item_code = serializers.CharField(source='test_item.code', read_only=True)
    
    class Meta:
        model = SampleTestItem
        fields = [
            'id', 'test_item', 'test_item_name', 'test_item_code',
            'result', 'status', 'completed_at', 'operator'
        ]
        read_only_fields = ['id', 'test_item_name', 'test_item_code']


class SampleCreateSerializer(serializers.ModelSerializer):
    """标本创建序列化器"""
    test_items = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(queryset=TestItem.objects.filter(is_active=True)),
        write_only=True, required=True
    )
    
    class Meta:
        model = Sample
        fields = [
            'id', 'barcode', 'sample_type', 'priority', 'collection_time',
            'received_time', 'status', 'operator', 'remarks', 'test_items'
        ]
        read_only_fields = ['id', 'status']
    
    def validate_barcode(self, value):
        """验证条码号格式和唯一性"""
        # 验证条码号格式
        if not re.match(r'^[A-Za-z0-9-]+$', value):
            raise serializers.ValidationError("条码号只能包含字母、数字和连字符")
        
        # 验证条码号唯一性
        if Sample.objects.filter(barcode=value).exists():
            raise serializers.ValidationError("该条码号的标本已存在")
        
        return value
    
    def validate_collection_time(self, value):
        """验证采集时间不能晚于当前时间"""
        if value and value > timezone.now():
            raise serializers.ValidationError("采集时间不能晚于当前时间")
        return value
    
    def validate_test_items(self, value):
        """验证检验项目列表"""
        if not value:
            raise serializers.ValidationError("至少需要选择一个检验项目")
        if len(value) > len(set(value)):
            raise serializers.ValidationError("检验项目不能重复")
        return value
    
    def create(self, validated_data):
        """创建标本并关联检验项目"""
        test_items = validated_data.pop('test_items')
        sample = Sample.objects.create(**validated_data)
        
        # 创建标本-检验项目关联
        for test_item in test_items:
            SampleTestItem.objects.create(
                sample=sample,
                test_item=test_item,
                status='pending'
            )
        
        return sample


class SampleUpdateSerializer(serializers.ModelSerializer):
    """标本更新序列化器"""
    
    class Meta:
        model = Sample
        fields = [
            'sample_type', 'priority', 'collection_time',
            'received_time', 'status', 'operator', 'remarks'
        ]
    
    def validate_collection_time(self, value):
        """验证采集时间不能晚于当前时间"""
        if value and value > timezone.now():
            raise serializers.ValidationError("采集时间不能晚于当前时间")
        return value
    
    def validate_status(self, value):
        """验证状态转换的合法性"""
        current_status = self.instance.status
        valid_transitions = {
            'pending': ['processing', 'completed', 'cancelled'],
            'processing': ['completed', 'cancelled'],
            'completed': [],
            'cancelled': []
        }
        
        if current_status != value:
            if value not in valid_transitions.get(current_status, []):
                raise serializers.ValidationError(f"状态不能从{current_status}直接转换为{value}")
        
        return value


class SampleDetailSerializer(serializers.ModelSerializer):
    """标本详情序列化器"""
    sample_type_name = serializers.CharField(source='sample_type.name', read_only=True)
    sample_type_code = serializers.CharField(source='sample_type.code', read_only=True)
    operator_name = serializers.CharField(source='operator.username', read_only=True, allow_null=True)
    test_items = SampleTestItemSerializer(many=True, read_only=True)
    is_timeout = serializers.BooleanField(read_only=True)
    remaining_time = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = Sample
        fields = [
            'id', 'barcode', 'sample_type', 'sample_type_name', 'sample_type_code',
            'priority', 'collection_time', 'received_time', 'status',
            'operator', 'operator_name', 'remarks', 'test_items',
            'is_timeout', 'remaining_time', 'created_at', 'updated_at'
        ]


class SampleListSerializer(serializers.ModelSerializer):
    """标本列表序列化器"""
    sample_type_name = serializers.CharField(source='sample_type.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    test_items_count = serializers.IntegerField(read_only=True)
    is_timeout = serializers.BooleanField(read_only=True)
    remaining_time = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = Sample
        fields = [
            'id', 'barcode', 'sample_type_name', 'priority', 'priority_display',
            'collection_time', 'received_time', 'status', 'status_display',
            'test_items_count', 'is_timeout', 'remaining_time', 'created_at'
        ]


class SampleBatchCreateSerializer(serializers.ModelSerializer):
    """标本批次创建序列化器"""
    samples = serializers.ListField(
        child=serializers.DictField(),
        write_only=True, required=True
    )
    
    class Meta:
        model = SampleBatch
        fields = ['id', 'batch_no', 'description', 'operator', 'samples', 'created_at']
        read_only_fields = ['id', 'created_at']
    
    def validate_samples(self, value):
        """验证批量导入的标本数据"""
        if not value:
            raise serializers.ValidationError("批次中至少需要包含一个标本")
        
        # 验证条码号唯一性
        barcodes = [sample.get('barcode') for sample in value if 'barcode' in sample]
        if len(barcodes) != len(set(barcodes)):
            raise serializers.ValidationError("批次中存在重复的条码号")
        
        # 验证条码号不与现有标本冲突
        existing_barcodes = Sample.objects.filter(barcode__in=barcodes).values_list('barcode', flat=True)
        if existing_barcodes:
            raise serializers.ValidationError(f"以下条码号的标本已存在: {', '.join(existing_barcodes)}")
        
        return value
    
    def create(self, validated_data):
        """创建标本批次并批量创建标本"""
        samples_data = validated_data.pop('samples')
        batch = SampleBatch.objects.create(**validated_data)
        
        # 批量创建标本
        for sample_data in samples_data:
            # 处理检验项目
            test_items_data = sample_data.pop('test_items', [])
            sample = Sample.objects.create(**sample_data, batch=batch)
            
            # 关联检验项目
            for item_id in test_items_data:
                try:
                    test_item = TestItem.objects.get(id=item_id, is_active=True)
                    SampleTestItem.objects.create(
                        sample=sample,
                        test_item=test_item,
                        status='pending'
                    )
                except TestItem.DoesNotExist:
                    continue
        
        return batch


class SampleBatchSerializer(serializers.ModelSerializer):
    """标本批次序列化器"""
    operator_name = serializers.CharField(source='operator.username', read_only=True)
    samples_count = serializers.IntegerField(read_only=True)
    status_summary = serializers.JSONField(read_only=True)
    
    class Meta:
        model = SampleBatch
        fields = [
            'id', 'batch_no', 'description', 'operator', 'operator_name',
            'samples_count', 'status_summary', 'created_at', 'updated_at'
        ]


class BarcodeScanSerializer(serializers.Serializer):
    """条码扫描序列化器"""
    barcode = serializers.CharField(
        required=True,
        max_length=100,
        help_text="扫描的条码号"
    )
    
    def validate_barcode(self, value):
        """验证条码格式"""
        if not re.match(r'^[A-Za-z0-9-]+$', value):
            raise serializers.ValidationError("无效的条码格式")
        return value


class SampleQuickCreateSerializer(serializers.Serializer):
    """标本快速创建序列化器"""
    barcode = serializers.CharField(required=True, max_length=100)
    sample_type_id = serializers.IntegerField(required=True)
    test_item_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=True
    )
    collection_time = serializers.DateTimeField(required=True)
    priority = serializers.ChoiceField(
        choices=Sample.PRIORITY_CHOICES,
        default='normal'
    )
    
    def validate_sample_type_id(self, value):
        """验证标本类型是否存在"""
        if not SampleType.objects.filter(id=value, is_active=True).exists():
            raise serializers.ValidationError("指定的标本类型不存在或已禁用")
        return value
    
    def validate_test_item_ids(self, value):
        """验证检验项目是否存在"""
        valid_items = TestItem.objects.filter(id__in=value, is_active=True).values_list('id', flat=True)
        if len(valid_items) != len(value):
            raise serializers.ValidationError("部分检验项目不存在或已禁用")
        return value
