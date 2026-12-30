from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.rules.views import (
    TimeoutRuleViewSet,
    AlertTriggerNodeViewSet,
    TimeoutRuleHistoryViewSet,
    RuleGroupViewSet,
    RuleConfigurationView
)

# 创建路由器
router = DefaultRouter()

# 注册超时规则视图集
router.register(r'timeout-rules', TimeoutRuleViewSet, basename='timeout-rule')

# 注册预警触发节点视图集
router.register(r'alert-trigger-nodes', AlertTriggerNodeViewSet, basename='alert-trigger-node')

# 注册规则历史记录视图集
router.register(r'timeout-rule-histories', TimeoutRuleHistoryViewSet, basename='timeout-rule-history')

# 注册规则分组视图集
router.register(r'rule-groups', RuleGroupViewSet, basename='rule-group')

# 注册规则配置视图
router.register(r'rule-config', RuleConfigurationView, basename='rule-config')

# 定义额外的路由
urlpatterns = [
    # 包含路由器生成的URLs
    path('', include(router.urls)),
    
    # 超时规则特殊操作
    path('timeout-rules/<int:pk>/copy/', TimeoutRuleViewSet.as_view({'post': 'copy_rule'}), 
         name='timeout-rule-copy'),
    path('timeout-rules/batch-activate/', TimeoutRuleViewSet.as_view({'post': 'batch_activate'}), 
         name='timeout-rule-batch-activate'),
    path('timeout-rules/check-conflict/', TimeoutRuleViewSet.as_view({'post': 'check_conflict'}), 
         name='timeout-rule-check-conflict'),
    path('timeout-rules/active-rules/', TimeoutRuleViewSet.as_view({'get': 'active_rules'}), 
         name='timeout-rule-active-rules'),
    path('timeout-rules/usage-statistics/', TimeoutRuleViewSet.as_view({'get': 'rule_usage_statistics'}), 
         name='timeout-rule-usage-statistics'),
    
    # 规则历史回滚操作
    path('timeout-rule-histories/<int:pk>/rollback/', TimeoutRuleHistoryViewSet.as_view({'post': 'rollback'}), 
         name='timeout-rule-history-rollback'),
    
    # 规则分组活跃列表
    path('rule-groups/active-list/', RuleGroupViewSet.as_view({'get': 'active_list'}), 
         name='rule-group-active-list'),
    
    # 预警触发节点按标本类型过滤
    path('alert-trigger-nodes/by-sample-type/', AlertTriggerNodeViewSet.as_view({'get': 'by_sample_type'}), 
         name='alert-trigger-node-by-sample-type'),
    
    # 规则配置模板
    path('rule-config/config-template/', RuleConfigurationView.as_view({'get': 'config_template'}), 
         name='rule-config-template'),
    path('rule-config/test-item-by-sample-type/', RuleConfigurationView.as_view({'get': 'test_item_by_sample_type'}), 
         name='rule-config-test-item-by-sample-type'),
]

# 提供清晰的URL名称前缀，方便引用
app_name = 'rules'
