from rest_framework import viewsets, filters, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
import logging

from apps.rules.models import TimeoutRule, AlertTriggerNode, TimeoutRuleHistory, RuleGroup
from apps.rules.serializers import (
    TimeoutRuleCreateSerializer,
    TimeoutRuleUpdateSerializer,
    TimeoutRuleDetailSerializer,
    TimeoutRuleSerializer,
    TimeoutRuleHistorySerializer,
    AlertTriggerNodeSerializer,
    RuleGroupSerializer,
    RuleCopySerializer,
    RuleBatchActivateSerializer,
    RuleConflictCheckSerializer
)
from apps.accounts.permissions import IsAdminOrDirector, IsTechnician
from apps.samples.models import SampleType, TestItem

logger = logging.getLogger(__name__)


class RuleGroupViewSet(viewsets.ModelViewSet):
    """
    规则分组管理视图集
    """
    queryset = RuleGroup.objects.filter(is_deleted=False).order_by('-created_at')
    serializer_class = RuleGroupSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrDirector]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'description']
    ordering_fields = ['created_at', 'updated_at', 'name']
    ordering = ['-created_at']
    
    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def active_list(self, request):
        """
        获取活跃的规则分组列表
        """
        active_groups = self.queryset.filter(is_active=True)
        serializer = self.get_serializer(active_groups, many=True)
        return Response(serializer.data)


class AlertTriggerNodeViewSet(viewsets.ModelViewSet):
    """
    预警触发节点管理视图集
    """
    queryset = AlertTriggerNode.objects.filter(is_active=True).order_by('sample_type', 'trigger_minutes')
    serializer_class = AlertTriggerNodeSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrDirector]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['sample_type__name', 'description']
    ordering_fields = ['sample_type', 'trigger_minutes', 'created_at']
    ordering = ['sample_type', 'trigger_minutes']
    
    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def by_sample_type(self, request):
        """
        根据标本类型获取触发节点
        """
        sample_type_id = request.query_params.get('sample_type_id')
        if not sample_type_id:
            return Response({"error": "标本类型ID不能为空"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            nodes = self.queryset.filter(sample_type_id=sample_type_id)
            serializer = self.get_serializer(nodes, many=True)
            return Response(serializer.data)
        except Exception as e:
            logger.error(f"获取触发节点失败: {str(e)}")
            return Response({"error": "获取触发节点失败"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class TimeoutRuleViewSet(viewsets.ModelViewSet):
    """
    超时规则管理视图集
    """
    queryset = TimeoutRule.objects.filter(is_deleted=False).order_by('-priority', 'sample_type', 'test_item')
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'sample_type__name', 'test_item__name', 'description']
    ordering_fields = ['priority', 'timeout_minutes', 'sample_type', 'test_item', 'created_at']
    ordering = ['-priority', 'sample_type__name', 'test_item__name']
    
    def get_permissions(self):
        """
        根据不同操作设置不同权限
        """
        if self.action in ['create', 'update', 'partial_update', 'destroy', 
                          'copy_rule', 'batch_activate', 'check_conflict']:
            return [permissions.IsAuthenticated(), IsAdminOrDirector()]
        return [permissions.IsAuthenticated()]
    
    def get_serializer_class(self):
        """
        根据不同操作返回不同序列化器
        """
        if self.action == 'create':
            return TimeoutRuleCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return TimeoutRuleUpdateSerializer
        elif self.action == 'retrieve':
            return TimeoutRuleDetailSerializer
        return TimeoutRuleSerializer
    
    def perform_destroy(self, instance):
        """
        软删除规则
        """
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.save(update_fields=['is_deleted', 'deleted_at'])
        
        # 记录操作日志
        logger.info(f"规则被删除: {instance.name} (ID: {instance.id})")
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated, IsAdminOrDirector])
    def copy_rule(self, request, pk=None):
        """
        复制规则
        """
        rule = self.get_object()
        serializer = RuleCopySerializer(data=request.data)
        
        if serializer.is_valid():
            data = serializer.validated_data
            sample_type_ids = data.get('sample_type_ids', [])
            name_suffix = data.get('name_suffix', '_复制')
            is_active = data.get('is_active', False)
            
            # 如果没有指定标本类型，则为当前规则的标本类型创建副本
            if not sample_type_ids:
                sample_type_ids = [rule.sample_type.id]
            
            copied_rules = []
            with transaction.atomic():
                for st_id in sample_type_ids:
                    # 检查目标标本类型是否已有相同配置的规则
                    existing = TimeoutRule.objects.filter(
                        sample_type_id=st_id,
                        test_item=rule.test_item,
                        is_active=True,
                        is_deleted=False
                    ).exists()
                    
                    if not existing:
                        # 创建新规则
                        new_rule = TimeoutRule.objects.create(
                            name=f"{rule.name}{name_suffix}",
                            sample_type_id=st_id,
                            test_item=rule.test_item,
                            timeout_minutes=rule.timeout_minutes,
                            priority=rule.priority,
                            is_active=is_active,
                            description=f"{rule.description}\n(从规则{rule.id}复制)",
                            rule_group=rule.rule_group,
                            created_by=request.user,
                            updated_by=request.user
                        )
                        
                        # 记录规则历史
                        TimeoutRuleHistory.objects.create(
                            rule=new_rule,
                            timeout_minutes=new_rule.timeout_minutes,
                            priority=new_rule.priority,
                            is_active=new_rule.is_active,
                            version=new_rule.version,
                            change_log=f"从规则{rule.id}复制",
                            changed_by=request.user
                        )
                        
                        copied_rules.append(new_rule)
            
            # 返回复制的规则
            return Response({
                "message": f"成功复制 {len(copied_rules)} 个规则",
                "rules": TimeoutRuleSerializer(copied_rules, many=True).data
            }, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAuthenticated, IsAdminOrDirector])
    def batch_activate(self, request):
        """
        批量激活/停用规则
        """
        serializer = RuleBatchActivateSerializer(data=request.data)
        
        if serializer.is_valid():
            data = serializer.validated_data
            rule_ids = data['rule_ids']
            is_active = data['is_active']
            
            updated_count = 0
            with transaction.atomic():
                for rule_id in rule_ids:
                    try:
                        rule = TimeoutRule.objects.get(id=rule_id, is_deleted=False)
                        
                        # 记录原始状态
                        old_active = rule.is_active
                        
                        # 更新状态
                        rule.is_active = is_active
                        rule.updated_by = request.user
                        rule.version += 1
                        rule.save(update_fields=['is_active', 'updated_by', 'version'])
                        
                        # 记录历史
                        TimeoutRuleHistory.objects.create(
                            rule=rule,
                            timeout_minutes=rule.timeout_minutes,
                            priority=rule.priority,
                            is_active=rule.is_active,
                            version=rule.version,
                            change_log=f"{'激活' if is_active else '停用'}规则",
                            changed_by=request.user
                        )
                        
                        updated_count += 1
                    except TimeoutRule.DoesNotExist:
                        continue
            
            return Response({
                "message": f"成功{'激活' if is_active else '停用'} {updated_count} 个规则",
                "updated_count": updated_count
            }, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAuthenticated, IsAdminOrDirector])
    def check_conflict(self, request):
        """
        检查规则冲突
        """
        serializer = RuleConflictCheckSerializer(data=request.data)
        
        if serializer.is_valid():
            data = serializer.validated_data
            return Response(data, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def active_rules(self, request):
        """
        获取所有激活的规则，用于标本检查
        """
        active_rules = self.queryset.filter(is_active=True)
        
        # 可选过滤参数
        sample_type_id = request.query_params.get('sample_type_id')
        test_item_id = request.query_params.get('test_item_id')
        
        if sample_type_id:
            active_rules = active_rules.filter(sample_type_id=sample_type_id)
        
        if test_item_id:
            # 先查找特定检验项目的规则
            specific_rules = active_rules.filter(test_item_id=test_item_id)
            # 如果没有特定规则，则查找通用规则
            if not specific_rules.exists() and sample_type_id:
                active_rules = active_rules.filter(test_item__isnull=True)
            else:
                active_rules = specific_rules
        else:
            # 如果没有指定检验项目，只获取通用规则
            active_rules = active_rules.filter(test_item__isnull=True)
        
        serializer = TimeoutRuleSerializer(active_rules, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def rule_usage_statistics(self, request):
        """
        获取规则使用统计
        """
        # 统计各种状态的规则数量
        total_rules = self.queryset.count()
        active_rules = self.queryset.filter(is_active=True).count()
        inactive_rules = total_rules - active_rules
        
        # 按标本类型统计
        by_sample_type = [
            {
                'sample_type': st.name,
                'rule_count': TimeoutRule.objects.filter(sample_type=st, is_deleted=False).count(),
                'active_count': TimeoutRule.objects.filter(sample_type=st, is_active=True, is_deleted=False).count()
            }
            for st in SampleType.objects.all()
        ]
        
        return Response({
            'total_rules': total_rules,
            'active_rules': active_rules,
            'inactive_rules': inactive_rules,
            'by_sample_type': by_sample_type
        })


class TimeoutRuleHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    规则历史记录视图集
    """
    queryset = TimeoutRuleHistory.objects.order_by('-changed_at')
    serializer_class = TimeoutRuleHistorySerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['rule__name', 'rule__sample_type__name', 'change_log']
    ordering_fields = ['changed_at', 'version', 'rule__name']
    ordering = ['-changed_at']
    
    def get_queryset(self):
        """
        根据规则ID过滤
        """
        queryset = super().get_queryset()
        rule_id = self.request.query_params.get('rule_id')
        if rule_id:
            queryset = queryset.filter(rule_id=rule_id)
        return queryset
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated, IsAdminOrDirector])
    def rollback(self, request, pk=None):
        """
        回滚到指定的规则历史版本
        """
        history = self.get_object()
        rule = history.rule
        
        with transaction.atomic():
            # 记录当前版本作为历史
            TimeoutRuleHistory.objects.create(
                rule=rule,
                timeout_minutes=rule.timeout_minutes,
                priority=rule.priority,
                is_active=rule.is_active,
                version=rule.version + 1,
                change_log=f"回滚到版本 {history.version}",
                changed_by=request.user
            )
            
            # 更新规则
            rule.timeout_minutes = history.timeout_minutes
            rule.priority = history.priority
            rule.is_active = history.is_active
            rule.version += 1
            rule.updated_by = request.user
            rule.save(update_fields=[
                'timeout_minutes', 'priority', 'is_active', 'version', 'updated_by'
            ])
        
        logger.info(f"规则 {rule.name} 已回滚到版本 {history.version}")
        
        return Response({
            "message": f"成功回滚到版本 {history.version}",
            "rule": TimeoutRuleSerializer(rule).data
        }, status=status.HTTP_200_OK)


class RuleConfigurationView(viewsets.ViewSet):
    """
    规则配置相关视图
    """
    permission_classes = [permissions.IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def config_template(self, request):
        """
        获取规则配置模板
        用于前端创建规则时提供下拉选项
        """
        # 获取所有标本类型
        sample_types = SampleType.objects.values('id', 'name')
        
        # 获取所有检验项目
        test_items = TestItem.objects.values('id', 'name', 'sample_type_id')
        
        # 获取所有规则分组
        rule_groups = RuleGroup.objects.filter(is_active=True).values('id', 'name')
        
        # 优先级选项
        priority_options = [
            {'value': 1, 'label': '最高'},  # 1为最高优先级
            {'value': 2, 'label': '高'},   
            {'value': 3, 'label': '中'},   
            {'value': 4, 'label': '低'}    # 4为最低优先级
        ]
        
        return Response({
            'sample_types': list(sample_types),
            'test_items': list(test_items),
            'rule_groups': list(rule_groups),
            'priority_options': priority_options
        })
    
    @action(detail=False, methods=['get'])
    def test_item_by_sample_type(self, request):
        """
        根据标本类型获取检验项目
        """
        sample_type_id = request.query_params.get('sample_type_id')
        if not sample_type_id:
            return Response({"error": "标本类型ID不能为空"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            test_items = TestItem.objects.filter(sample_type_id=sample_type_id).values('id', 'name')
            return Response(list(test_items))
        except Exception as e:
            logger.error(f"获取检验项目失败: {str(e)}")
            return Response({"error": "获取检验项目失败"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
