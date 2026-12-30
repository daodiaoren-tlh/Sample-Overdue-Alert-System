from rest_framework import serializers
from django.utils import timezone
from django.db.models import Count, Sum, Avg, Q
from apps.accounts.models import User, Department
from apps.samples.models import SampleType, TestItem
from apps.processing.models import DelayReason, ProcessingStatus
from .models import (
    StatisticsDimension,
    TimeRange,
    StatisticalReport,
    ChartType,
    SampleStatistics,
    DepartmentStatistics,
    ReasonStatistics
)


class StatisticsDimensionSerializer(serializers.ModelSerializer):
    """
    统计维度序列化器
    """
    dimension_type_display = serializers.CharField(
        source='get_dimension_type_display',
        read_only=True
    )
    
    class Meta:
        model = StatisticsDimension
        fields = [
            'id', 'name', 'dimension_type', 'dimension_type_display',
            'is_active', 'display_order', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class TimeRangeSerializer(serializers.ModelSerializer):
    """
    时间范围序列化器
    """
    range_type_display = serializers.CharField(
        source='get_range_type_display',
        read_only=True
    )
    
    class Meta:
        model = TimeRange
        fields = [
            'id', 'name', 'range_type', 'range_type_display',
            'days_offset', 'is_active', 'display_order', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class ChartTypeSerializer(serializers.ModelSerializer):
    """
    图表类型序列化器
    """
    chart_type_display = serializers.CharField(
        source='get_chart_type_display',
        read_only=True
    )
    
    class Meta:
        model = ChartType
        fields = [
            'id', 'name', 'chart_type', 'chart_type_display',
            'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class SampleStatisticsSerializer(serializers.ModelSerializer):
    """
    标本统计数据序列化器
    """
    department_name = serializers.CharField(
        source='department.name',
        read_only=True
    )
    sample_type_name = serializers.CharField(
        source='sample_type.name',
        read_only=True
    )
    test_item_name = serializers.CharField(
        source='test_item.name',
        read_only=True
    )
    
    class Meta:
        model = SampleStatistics
        fields = [
            'id', 'date', 'department', 'department_name',
            'sample_type', 'sample_type_name', 'test_item', 'test_item_name',
            'total_received', 'completed_samples', 'timeout_samples',
            'avg_processing_time', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class DepartmentStatisticsSerializer(serializers.ModelSerializer):
    """
    科室统计汇总序列化器
    """
    department_name = serializers.CharField(
        source='department.name',
        read_only=True
    )
    
    class Meta:
        model = DepartmentStatistics
        fields = [
            'id', 'date', 'department', 'department_name',
            'total_samples', 'timeout_samples', 'timeout_rate',
            'avg_processing_time', 'top_timeout_items',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class ReasonStatisticsSerializer(serializers.ModelSerializer):
    """
    超时原因统计序列化器
    """
    reason_name = serializers.CharField(
        source='reason.name',
        read_only=True
    )
    department_name = serializers.CharField(
        source='department.name',
        read_only=True
    )
    
    class Meta:
        model = ReasonStatistics
        fields = [
            'id', 'date', 'reason', 'reason_name', 'count',
            'percentage', 'department', 'department_name',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class StatisticalReportSerializer(serializers.ModelSerializer):
    """
    统计报表记录序列化器
    """
    dimension_name = serializers.CharField(
        source='dimension.name',
        read_only=True
    )
    time_range_name = serializers.CharField(
        source='time_range.name',
        read_only=True
    )
    generated_by_name = serializers.CharField(
        source='generated_by.username',
        read_only=True
    )
    report_type_display = serializers.CharField(
        source='get_report_type_display',
        read_only=True
    )
    
    class Meta:
        model = StatisticalReport
        fields = [
            'id', 'title', 'report_type', 'report_type_display',
            'dimension', 'dimension_name', 'time_range', 'time_range_name',
            'custom_start_date', 'custom_end_date', 'generated_by',
            'generated_by_name', 'total_samples', 'timeout_samples',
            'timeout_rate', 'avg_processing_time', 'data_json',
            'export_file_path', 'export_file_name', 'is_completed',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class StatisticalReportCreateSerializer(serializers.ModelSerializer):
    """
    创建统计报表的序列化器
    """
    class Meta:
        model = StatisticalReport
        fields = [
            'title', 'report_type', 'dimension', 'time_range',
            'custom_start_date', 'custom_end_date'
        ]
    
    def validate(self, data):
        # 验证自定义时间范围
        if data.get('time_range') and data['time_range'].range_type == 'custom':
            if not data.get('custom_start_date') or not data.get('custom_end_date'):
                raise serializers.ValidationError("自定义时间范围必须指定开始和结束时间")
            if data['custom_start_date'] > data['custom_end_date']:
                raise serializers.ValidationError("开始时间不能晚于结束时间")
        return data
    
    def create(self, validated_data):
        # 设置生成人
        validated_data['generated_by'] = self.context['request'].user
        # 初始化报表状态
        validated_data['is_completed'] = False
        validated_data['total_samples'] = 0
        validated_data['timeout_samples'] = 0
        validated_data['timeout_rate'] = 0.0
        validated_data['avg_processing_time'] = 0.0
        validated_data['data_json'] = {}
        return super().create(validated_data)


class DashboardDataSerializer(serializers.Serializer):
    """
    仪表盘数据序列化器
    """
    # 概览数据
    overview = serializers.DictField(read_only=True)
    # 趋势数据
    trends = serializers.DictField(read_only=True)
    # 科室排行
    department_ranking = serializers.ListField(read_only=True)
    # 超时原因分布
    reason_distribution = serializers.ListField(read_only=True)
    # 检验项目统计
    test_item_statistics = serializers.ListField(read_only=True)


class ChartDataSerializer(serializers.Serializer):
    """
    图表数据序列化器
    """
    chart_type = serializers.CharField()
    title = serializers.CharField()
    xAxis = serializers.DictField()
    yAxis = serializers.DictField(required=False)
    series = serializers.ListField()
    legend = serializers.DictField(required=False)
    tooltip = serializers.DictField(required=False)
    colors = serializers.ListField(child=serializers.CharField(), required=False)


class TimeRangeRequestSerializer(serializers.Serializer):
    """
    时间范围请求参数序列化器
    """
    time_range = serializers.CharField(
        required=False,
        default='today',
        help_text='预定义时间范围: today, yesterday, this_week, last_week, this_month, last_month'
    )
    start_date = serializers.DateTimeField(required=False, help_text='自定义开始时间')
    end_date = serializers.DateTimeField(required=False, help_text='自定义结束时间')
    
    def validate(self, data):
        # 验证自定义时间范围
        if data['time_range'] == 'custom':
            if not data.get('start_date') or not data.get('end_date'):
                raise serializers.ValidationError("自定义时间范围必须指定开始和结束时间")
            if data['start_date'] > data['end_date']:
                raise serializers.ValidationError("开始时间不能晚于结束时间")
        return data


class StatisticsQuerySerializer(serializers.Serializer):
    """
    统计查询参数序列化器
    """
    # 基础参数
    time_range = serializers.CharField(
        required=False,
        default='today'
    )
    start_date = serializers.DateTimeField(required=False)
    end_date = serializers.DateTimeField(required=False)
    
    # 过滤参数
    departments = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text='科室ID列表'
    )
    sample_types = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text='标本类型ID列表'
    )
    test_items = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text='检验项目ID列表'
    )
    
    # 排序参数
    order_by = serializers.CharField(
        required=False,
        default='-count',
        help_text='排序字段'
    )
    
    # 分页参数
    page = serializers.IntegerField(
        required=False,
        default=1,
        help_text='页码'
    )
    page_size = serializers.IntegerField(
        required=False,
        default=20,
        help_text='每页数量'
    )
    
    def validate(self, data):
        # 验证时间范围
        if data['time_range'] == 'custom':
            if not data.get('start_date') or not data.get('end_date'):
                raise serializers.ValidationError("自定义时间范围必须指定开始和结束时间")
            if data['start_date'] > data['end_date']:
                raise serializers.ValidationError("开始时间不能晚于结束时间")
        
        # 验证分页参数
        if data.get('page', 1) < 1:
            data['page'] = 1
        if data.get('page_size', 20) < 1 or data.get('page_size') > 100:
            data['page_size'] = 20
        
        return data


class ExportReportSerializer(serializers.Serializer):
    """
    导出报表参数序列化器
    """
    report_id = serializers.IntegerField(help_text='报表ID')
    export_format = serializers.ChoiceField(
        choices=['excel', 'pdf', 'csv'],
        default='excel',
        help_text='导出格式'
    )


class DepartmentPerformanceSerializer(serializers.Serializer):
    """
    科室绩效统计序列化器
    """
    department_id = serializers.IntegerField()
    department_name = serializers.CharField()
    total_samples = serializers.IntegerField()
    completed_samples = serializers.IntegerField()
    timeout_samples = serializers.IntegerField()
    timeout_rate = serializers.FloatField()
    avg_processing_time = serializers.FloatField()
    completion_rate = serializers.FloatField()
    performance_score = serializers.FloatField()


class TestItemAnalysisSerializer(serializers.Serializer):
    """
    检验项目分析序列化器
    """
    test_item_id = serializers.IntegerField()
    test_item_name = serializers.CharField()
    total_samples = serializers.IntegerField()
    timeout_count = serializers.IntegerField()
    timeout_rate = serializers.FloatField()
    avg_processing_time = serializers.FloatField()
    max_processing_time = serializers.FloatField()
    min_processing_time = serializers.FloatField()


class TrendDataPointSerializer(serializers.Serializer):
    """
    趋势数据点序列化器
    """
    date = serializers.DateField()
    total_samples = serializers.IntegerField()
    timeout_samples = serializers.IntegerField()
    timeout_rate = serializers.FloatField()
    avg_processing_time = serializers.FloatField()


class StatisticsSummarySerializer(serializers.Serializer):
    """
    统计汇总序列化器
    """
    # 标本统计
    total_samples = serializers.IntegerField()
    completed_samples = serializers.IntegerField()
    timeout_samples = serializers.IntegerField()
    normal_samples = serializers.IntegerField()
    
    # 比率统计
    timeout_rate = serializers.FloatField()
    completion_rate = serializers.FloatField()
    
    # 时间统计
    avg_processing_time = serializers.FloatField()
    max_processing_time = serializers.FloatField()
    min_processing_time = serializers.FloatField()
    
    # 时间范围
    time_range = serializers.DictField()


class CustomChartDataSerializer(serializers.Serializer):
    """
    自定义图表数据序列化器
    """
    # 图表配置
    chart_config = serializers.DictField()
    # 数据源配置
    data_source = serializers.DictField()
    # 过滤条件
    filters = serializers.DictField(required=False)
    
    def validate_chart_config(self, value):
        required_fields = ['chart_type', 'title']
        for field in required_fields:
            if field not in value:
                raise serializers.ValidationError(f"图表配置缺少必要字段: {field}")
        return value
    
    def validate_data_source(self, value):
        required_fields = ['source_type']
        for field in required_fields:
            if field not in value:
                raise serializers.ValidationError(f"数据源配置缺少必要字段: {field}")
        return value


class StatisticsConfigSerializer(serializers.Serializer):
    """
    统计配置序列化器
    """
    # 统计维度配置
    dimensions = StatisticsDimensionSerializer(many=True, read_only=True)
    # 时间范围配置
    time_ranges = TimeRangeSerializer(many=True, read_only=True)
    # 图表类型配置
    chart_types = ChartTypeSerializer(many=True, read_only=True)
    # 科室列表
    departments = serializers.ListField(read_only=True)
    # 标本类型列表
    sample_types = serializers.ListField(read_only=True)
    # 检验项目列表
    test_items = serializers.ListField(read_only=True)
    # 超时原因列表
    delay_reasons = serializers.ListField(read_only=True)
