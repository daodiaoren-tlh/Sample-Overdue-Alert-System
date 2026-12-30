from rest_framework import viewsets, status, mixins
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from django.db import transaction
from django.utils import timezone
import datetime

from apps.samples.models import (
    SampleType,
    TestItem,
    Sample,
    SampleTestItem,
    SampleBatch
)
from apps.samples.serializers import (
    SampleTypeSerializer,
    TestItemSerializer,
    SampleCreateSerializer,
    SampleUpdateSerializer,
    SampleDetailSerializer,
    SampleListSerializer,
    SampleBatchCreateSerializer,
    SampleBatchSerializer,
    BarcodeScanSerializer,
    SampleQuickCreateSerializer
)
from apps.accounts.permissions import HasRolePermission


class SampleTypeViewSet(viewsets.ModelViewSet):
    """标本类型管理视图集"""
    queryset = SampleType.objects.all().order_by('priority', 'created_at')
    serializer_class = SampleTypeSerializer
    permission_classes = [IsAuthenticated, HasRolePermission(['admin', 'technician', 'director'])]
    filter_backends = [DjangoFilterBackend, SearchFilter]
    filterset_fields = ['is_active']
    search_fields = ['name', 'code', 'description']


class TestItemViewSet(viewsets.ModelViewSet):
    """检验项目管理视图集"""
    queryset = TestItem.objects.all().order_by('name')
    serializer_class = TestItemSerializer
    permission_classes = [IsAuthenticated, HasRolePermission(['admin', 'technician', 'director'])]
    filter_backends = [DjangoFilterBackend, SearchFilter]
    filterset_fields = ['department', 'is_active']
    search_fields = ['name', 'code', 'description']


class SampleViewSet(viewsets.ModelViewSet):
    """标本管理视图集"""
    queryset = Sample.objects.select_related('sample_type', 'operator').prefetch_related('test_items__test_item').all()
    permission_classes = [IsAuthenticated, HasRolePermission(['admin', 'technician', 'director'])]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['sample_type', 'status', 'priority', 'batch', 'created_at']
    search_fields = ['barcode', 'remarks']
    ordering_fields = ['created_at', 'received_time', 'collection_time']
    ordering = ['-created_at']
    
    def get_serializer_class(self):
        """根据不同操作返回不同的序列化器"""
        if self.action == 'create':
            return SampleCreateSerializer
        elif self.action == 'update' or self.action == 'partial_update':
            return SampleUpdateSerializer
        elif self.action == 'retrieve':
            return SampleDetailSerializer
        elif self.action == 'scan_barcode':
            return BarcodeScanSerializer
        elif self.action == 'quick_create':
            return SampleQuickCreateSerializer
        return SampleListSerializer
    
    @action(detail=False, methods=['post'], url_path='scan-barcode')
    def scan_barcode(self, request):
        """条码扫描接口"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        barcode = serializer.validated_data['barcode']
        
        # 检查标本是否存在
        try:
            sample = Sample.objects.select_related('sample_type', 'operator').prefetch_related('test_items__test_item').get(barcode=barcode)
            return Response(SampleDetailSerializer(sample).data, status=status.HTTP_200_OK)
        except Sample.DoesNotExist:
            # 标本不存在，可以返回空数据结构
            return Response({
                'exists': False,
                'barcode': barcode,
                'message': '标本不存在，请先创建'
            }, status=status.HTTP_404_NOT_FOUND)
    
    @action(detail=False, methods=['post'], url_path='quick-create')
    def quick_create(self, request):
        """快速创建标本接口"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        with transaction.atomic():
            # 创建标本
            sample = Sample.objects.create(
                barcode=serializer.validated_data['barcode'],
                sample_type_id=serializer.validated_data['sample_type_id'],
                priority=serializer.validated_data['priority'],
                collection_time=serializer.validated_data['collection_time'],
                received_time=timezone.now(),
                status='pending',
                operator=request.user
            )
            
            # 关联检验项目
            test_item_ids = serializer.validated_data['test_item_ids']
            for item_id in test_item_ids:
                SampleTestItem.objects.create(
                    sample=sample,
                    test_item_id=item_id,
                    status='pending'
                )
        
        return Response(SampleDetailSerializer(sample).data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['patch'], url_path='update-status')
    def update_status(self, request, pk=None):
        """更新标本状态"""
        sample = self.get_object()
        new_status = request.data.get('status')
        
        if not new_status:
            return Response({'detail': '未提供状态参数'}, status=status.HTTP_400_BAD_REQUEST)
        
        # 验证状态转换
        valid_transitions = {
            'pending': ['processing', 'completed', 'cancelled'],
            'processing': ['completed', 'cancelled'],
            'completed': [],
            'cancelled': []
        }
        
        if new_status not in valid_transitions.get(sample.status, []):
            return Response(
                {'detail': f'状态不能从{sample.get_status_display()}直接转换为{new_status}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # 更新状态
        sample.status = new_status
        if new_status == 'completed':
            sample.completed_at = timezone.now()
        sample.save()
        
        # 如果标本完成，同时更新所有检验项目状态
        if new_status == 'completed':
            sample.test_items.update(status='completed', completed_at=timezone.now())
        
        return Response(SampleDetailSerializer(sample).data, status=status.HTTP_200_OK)
    
    @action(detail=False, methods=['get'], url_path='pending-count')
    def pending_count(self, request):
        """获取待处理标本数量统计"""
        pending_count = Sample.objects.filter(status='pending').count()
        processing_count = Sample.objects.filter(status='processing').count()
        
        # 获取各标本类型的待处理数量
        type_counts = []
        for sample_type in SampleType.objects.filter(is_active=True):
            count = Sample.objects.filter(sample_type=sample_type, status='pending').count()
            if count > 0:
                type_counts.append({
                    'type_id': sample_type.id,
                    'type_name': sample_type.name,
                    'count': count
                })
        
        return Response({
            'pending_count': pending_count,
            'processing_count': processing_count,
            'type_counts': type_counts
        }, status=status.HTTP_200_OK)
    
    @action(detail=False, methods=['get'], url_path='today-summary')
    def today_summary(self, request):
        """获取今日标本统计摘要"""
        today = timezone.now().date()
        today_start = timezone.make_aware(datetime.datetime.combine(today, datetime.time.min))
        
        total_received = Sample.objects.filter(received_time__gte=today_start).count()
        completed = Sample.objects.filter(received_time__gte=today_start, status='completed').count()
        pending = Sample.objects.filter(received_time__gte=today_start, status='pending').count()
        processing = Sample.objects.filter(received_time__gte=today_start, status='processing').count()
        timeout = Sample.objects.filter(received_time__gte=today_start, is_timeout=True).count()
        
        return Response({
            'total_received': total_received,
            'completed': completed,
            'pending': pending,
            'processing': processing,
            'timeout': timeout,
            'completion_rate': completed / total_received * 100 if total_received > 0 else 0
        }, status=status.HTTP_200_OK)


class SampleTestItemViewSet(viewsets.ModelViewSet):
    """标本检验项目管理视图集"""
    queryset = SampleTestItem.objects.select_related('sample', 'test_item').all()
    serializer_class = SampleTestItemSerializer
    permission_classes = [IsAuthenticated, HasRolePermission(['admin', 'technician'])]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['sample', 'test_item', 'status']
    
    @action(detail=True, methods=['patch'], url_path='update-result')
    def update_result(self, request, pk=None):
        """更新检验结果"""
        item = self.get_object()
        result = request.data.get('result')
        status = request.data.get('status')
        
        if result is not None:
            item.result = result
        
        if status:
            valid_statuses = ['pending', 'processing', 'completed']
            if status not in valid_statuses:
                return Response({'detail': '无效的状态值'}, status=status.HTTP_400_BAD_REQUEST)
            
            item.status = status
            if status == 'completed':
                item.completed_at = timezone.now()
                item.operator = request.user
        
        item.save()
        
        # 检查标本是否所有检验项目都已完成
        sample = item.sample
        all_completed = sample.test_items.filter(status='completed').count() == sample.test_items.count()
        if all_completed and sample.status != 'completed':
            sample.status = 'completed'
            sample.completed_at = timezone.now()
            sample.save()
        
        return Response(self.get_serializer(item).data, status=status.HTTP_200_OK)


class SampleBatchViewSet(viewsets.ModelViewSet):
    """标本批次管理视图集"""
    queryset = SampleBatch.objects.select_related('operator').all().order_by('-created_at')
    permission_classes = [IsAuthenticated, HasRolePermission(['admin', 'technician', 'director'])]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['batch_no', 'description']
    ordering_fields = ['created_at']
    ordering = ['-created_at']
    
    def get_serializer_class(self):
        """根据不同操作返回不同的序列化器"""
        if self.action == 'create':
            return SampleBatchCreateSerializer
        return SampleBatchSerializer
    
    @action(detail=True, methods=['get'], url_path='samples')
    def batch_samples(self, request, pk=None):
        """获取批次内的所有标本"""
        batch = self.get_object()
        samples = Sample.objects.filter(batch=batch).select_related('sample_type', 'operator').prefetch_related('test_items__test_item')
        
        # 应用查询参数
        barcode = request.query_params.get('barcode')
        status = request.query_params.get('status')
        sample_type = request.query_params.get('sample_type')
        
        if barcode:
            samples = samples.filter(barcode__icontains=barcode)
        if status:
            samples = samples.filter(status=status)
        if sample_type:
            samples = samples.filter(sample_type_id=sample_type)
        
        serializer = SampleListSerializer(samples, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    @action(detail=True, methods=['patch'], url_path='complete-all')
    def complete_all(self, request, pk=None):
        """完成批次内所有标本"""
        batch = self.get_object()
        now = timezone.now()
        
        with transaction.atomic():
            # 更新所有标本状态
            samples = Sample.objects.filter(batch=batch, status__in=['pending', 'processing'])
            samples.update(status='completed', completed_at=now)
            
            # 更新所有检验项目状态
            SampleTestItem.objects.filter(
                sample__in=samples,
                status__in=['pending', 'processing']
            ).update(status='completed', completed_at=now, operator=request.user)
        
        return Response({
            'message': f'成功完成批次 {batch.batch_no} 中的 {samples.count()} 个标本',
            'completed_count': samples.count()
        }, status=status.HTTP_200_OK)
    
    @action(detail=False, methods=['post'], url_path='export-template')
    def export_template(self, request):
        """导出批量导入模板"""
        # 这里将在后续实现文件导出功能
        return Response({
            'message': '模板导出功能将在后续实现'
        }, status=status.HTTP_200_OK)
    
    @action(detail=False, methods=['post'], url_path='import-batch')
    def import_batch(self, request):
        """批量导入标本"""
        # 这里将在后续实现文件导入功能
        return Response({
            'message': '批量导入功能将在后续实现'
        }, status=status.HTTP_200_OK)
