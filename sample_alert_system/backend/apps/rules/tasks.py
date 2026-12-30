from django.utils import timezone
from datetime import timedelta
import logging
from django.db.models import Count, Q

from apps.rules.models import TimeoutRule, TimeoutRuleHistory, AlertTriggerNode
from apps.samples.models import SampleType, TestItem, Sample
from apps.alerts.models import Alert, AlertLevel
from apps.accounts.models import User

logger = logging.getLogger(__name__)


def check_rule_consistency():
    """
    检查规则一致性
    确保没有冲突的规则配置，验证所有规则配置的有效性
    """
    logger.info("开始检查规则一致性")
    
    consistency_issues = []
    
    # 检查标本类型的规则冲突
    sample_types = SampleType.objects.all()
    for st in sample_types:
        # 获取该标本类型的所有活跃规则
        rules = TimeoutRule.objects.filter(
            sample_type=st,
            is_active=True,
            is_deleted=False
        ).select_related('test_item')
        
        # 检查通用规则（无特定检验项目）是否重复
        general_rules = rules.filter(test_item__isnull=True)
        if general_rules.count() > 1:
            consistency_issues.append({
                'type': 'duplicate_general_rule',
                'sample_type': st.name,
                'rule_count': general_rules.count(),
                'message': f"标本类型 '{st.name}' 存在 {general_rules.count()} 个重复的通用规则"
            })
        
        # 检查特定检验项目的规则重复
        test_item_counts = rules.exclude(test_item__isnull=True).values('test_item').annotate(count=Count('id'))
        for item in test_item_counts:
            if item['count'] > 1:
                test_item = TestItem.objects.get(id=item['test_item'])
                consistency_issues.append({
                    'type': 'duplicate_test_item_rule',
                    'sample_type': st.name,
                    'test_item': test_item.name,
                    'rule_count': item['count'],
                    'message': f"标本类型 '{st.name}' 的检验项目 '{test_item.name}' 存在 {item['count']} 个重复规则"
                })
    
    # 检查规则引用的有效性
    invalid_rules = check_rule_references()
    consistency_issues.extend(invalid_rules)
    
    # 检查触发节点配置
    node_issues = check_trigger_nodes()
    consistency_issues.extend(node_issues)
    
    # 记录检查结果
    if consistency_issues:
        logger.warning(f"规则一致性检查发现 {len(consistency_issues)} 个问题")
        for issue in consistency_issues:
            logger.warning(f"规则问题: {issue['message']}")
    else:
        logger.info("规则一致性检查通过，未发现问题")
    
    return consistency_issues


def check_rule_references():
    """
    检查规则引用的有效性
    确保规则引用的标本类型和检验项目仍然存在
    """
    issues = []
    
    # 获取所有规则
    rules = TimeoutRule.objects.filter(is_deleted=False)
    
    # 检查标本类型引用
    sample_type_ids = rules.values_list('sample_type_id', flat=True).distinct()
    valid_sample_types = set(SampleType.objects.values_list('id', flat=True))
    invalid_st_ids = set(sample_type_ids) - valid_sample_types
    
    if invalid_st_ids:
        invalid_rules = rules.filter(sample_type_id__in=invalid_st_ids)
        for rule in invalid_rules:
            issues.append({
                'type': 'invalid_sample_type_reference',
                'rule_id': rule.id,
                'rule_name': rule.name,
                'sample_type_id': rule.sample_type_id,
                'message': f"规则 '{rule.name}' (ID: {rule.id}) 引用了不存在的标本类型 (ID: {rule.sample_type_id})"
            })
    
    # 检查检验项目引用
    test_item_rules = rules.exclude(test_item__isnull=True)
    test_item_ids = test_item_rules.values_list('test_item_id', flat=True).distinct()
    valid_test_items = set(TestItem.objects.values_list('id', flat=True))
    invalid_ti_ids = set(test_item_ids) - valid_test_items
    
    if invalid_ti_ids:
        invalid_rules = test_item_rules.filter(test_item_id__in=invalid_ti_ids)
        for rule in invalid_rules:
            issues.append({
                'type': 'invalid_test_item_reference',
                'rule_id': rule.id,
                'rule_name': rule.name,
                'test_item_id': rule.test_item_id,
                'message': f"规则 '{rule.name}' (ID: {rule.id}) 引用了不存在的检验项目 (ID: {rule.test_item_id})"
            })
    
    return issues


def check_trigger_nodes():
    """
    检查预警触发节点配置
    确保触发节点的时间合理，且与规则匹配
    """
    issues = []
    
    # 获取所有触发节点
    nodes = AlertTriggerNode.objects.filter(is_active=True)
    
    for node in nodes:
        # 检查触发时间是否为负数
        if node.trigger_minutes < 0:
            issues.append({
                'type': 'negative_trigger_minutes',
                'node_id': node.id,
                'sample_type': node.sample_type.name,
                'trigger_minutes': node.trigger_minutes,
                'message': f"标本类型 '{node.sample_type.name}' 的触发节点 (ID: {node.id}) 触发时间为负数: {node.trigger_minutes}"
            })
        
        # 检查触发时间是否超过相应规则的超时时间
        # 获取该标本类型的通用规则
        general_rule = TimeoutRule.objects.filter(
            sample_type=node.sample_type,
            test_item__isnull=True,
            is_active=True,
            is_deleted=False
        ).first()
        
        if general_rule and node.trigger_minutes > general_rule.timeout_minutes:
            issues.append({
                'type': 'trigger_exceeds_timeout',
                'node_id': node.id,
                'sample_type': node.sample_type.name,
                'trigger_minutes': node.trigger_minutes,
                'rule_timeout': general_rule.timeout_minutes,
                'message': f"标本类型 '{node.sample_type.name}' 的触发节点 (ID: {node.id}) 触发时间 ({node.trigger_minutes}) 超过通用规则超时时间 ({general_rule.timeout_minutes})"
            })
    
    return issues


def update_rule_history_retention():
    """
    更新规则历史记录保留
    清理过旧的历史记录，只保留最近的版本
    """
    # 每个规则保留的历史版本数量
    RETENTION_COUNT = 20
    
    logger.info(f"开始清理规则历史记录，每个规则保留最近 {RETENTION_COUNT} 个版本")
    
    # 获取所有规则
    rules = TimeoutRule.objects.filter(is_deleted=False)
    
    deleted_count = 0
    
    for rule in rules:
        # 获取该规则的历史记录，按版本倒序
        histories = TimeoutRuleHistory.objects.filter(
            rule=rule
        ).order_by('-version')
        
        # 如果历史记录超过保留数量，删除最旧的
        if histories.count() > RETENTION_COUNT:
            old_histories = histories[RETENTION_COUNT:]
            delete_count = old_histories.count()
            old_histories.delete()
            deleted_count += delete_count
    
    logger.info(f"规则历史记录清理完成，共删除 {deleted_count} 条旧记录")
    return deleted_count


def analyze_rule_effectiveness():
    """
    分析规则有效性
    统计各规则的使用情况和超时率
    """
    logger.info("开始分析规则有效性")
    
    results = []
    
    # 获取所有活跃规则
    active_rules = TimeoutRule.objects.filter(
        is_active=True,
        is_deleted=False
    ).select_related('sample_type', 'test_item')
    
    # 统计时间范围（最近30天）
    start_date = timezone.now() - timedelta(days=30)
    
    for rule in active_rules:
        # 根据规则类型获取符合条件的标本
        if rule.test_item:
            # 特定检验项目的规则
            samples = Sample.objects.filter(
                received_time__gte=start_date,
                sample_type=rule.sample_type,
                test_items__test_item=rule.test_item,
                is_deleted=False
            ).distinct()
        else:
            # 通用规则
            samples = Sample.objects.filter(
                received_time__gte=start_date,
                sample_type=rule.sample_type,
                is_deleted=False
            )
        
        # 计算统计数据
        total_samples = samples.count()
        timeout_samples = samples.filter(is_timeout=True).count()
        
        # 计算超时率
        timeout_rate = (timeout_samples / total_samples * 100) if total_samples > 0 else 0
        
        results.append({
            'rule_id': rule.id,
            'rule_name': rule.name,
            'sample_type': rule.sample_type.name,
            'test_item': rule.test_item.name if rule.test_item else '通用',
            'timeout_minutes': rule.timeout_minutes,
            'total_samples': total_samples,
            'timeout_samples': timeout_samples,
            'timeout_rate': round(timeout_rate, 2),
            'priority': rule.priority
        })
    
    # 按超时率降序排序
    results.sort(key=lambda x: x['timeout_rate'], reverse=True)
    
    logger.info(f"规则有效性分析完成，分析了 {len(results)} 个规则")
    return results


def generate_rule_recommendations():
    """
    生成规则优化建议
    基于超时率和使用情况，提供规则调整建议
    """
    logger.info("开始生成规则优化建议")
    
    recommendations = []
    
    # 获取规则有效性分析结果
    effectiveness_results = analyze_rule_effectiveness()
    
    for result in effectiveness_results:
        rule = TimeoutRule.objects.get(id=result['rule_id'])
        
        # 超时率高于30%的规则，建议调整超时时间或检查流程
        if result['timeout_rate'] > 30 and result['total_samples'] >= 10:
            recommendations.append({
                'rule_id': rule.id,
                'rule_name': rule.name,
                'sample_type': result['sample_type'],
                'test_item': result['test_item'],
                'issue': '高超时率',
                'current_timeout': rule.timeout_minutes,
                'recommended_timeout': max(rule.timeout_minutes * 1.2, rule.timeout_minutes + 30),
                'timeout_rate': result['timeout_rate'],
                'message': f"规则 '{rule.name}' 超时率为 {result['timeout_rate']}%，建议延长超时时间至 {max(rule.timeout_minutes * 1.2, rule.timeout_minutes + 30)} 分钟"
            })
        
        # 超时率低于5%且样本量足够的规则，可能可以缩短超时时间
        elif result['timeout_rate'] < 5 and result['total_samples'] >= 10:
            # 仅建议缩短非关键规则的超时时间
            if rule.priority > 2:  # 优先级3或4（中低优先级）
                recommendations.append({
                    'rule_id': rule.id,
                    'rule_name': rule.name,
                    'sample_type': result['sample_type'],
                    'test_item': result['test_item'],
                    'issue': '低超时率',
                    'current_timeout': rule.timeout_minutes,
                    'recommended_timeout': max(rule.timeout_minutes * 0.8, 30),  # 不低于30分钟
                    'timeout_rate': result['timeout_rate'],
                    'message': f"规则 '{rule.name}' 超时率较低 ({result['timeout_rate']}%)，可考虑缩短超时时间至 {max(rule.timeout_minutes * 0.8, 30)} 分钟，提高工作效率"
                })
        
        # 没有样本的规则，建议检查是否需要保留
        elif result['total_samples'] == 0:
            recommendations.append({
                'rule_id': rule.id,
                'rule_name': rule.name,
                'sample_type': result['sample_type'],
                'test_item': result['test_item'],
                'issue': '未使用',
                'message': f"规则 '{rule.name}' 在过去30天内未匹配任何标本，建议检查是否需要保留或修改规则条件"
            })
    
    logger.info(f"规则优化建议生成完成，共生成 {len(recommendations)} 条建议")
    return recommendations


def auto_adjust_rules():
    """
    自动调整规则（实验性功能）
    基于分析结果自动调整规则参数
    注意：此功能默认不启用，需要配置开关
    """
    from django.conf import settings
    
    # 检查是否启用自动调整
    if not getattr(settings, 'ENABLE_RULE_AUTO_ADJUST', False):
        logger.info("规则自动调整功能未启用，跳过")
        return {'enabled': False, 'message': '功能未启用'}
    
    logger.info("开始自动调整规则")
    
    # 获取建议
    recommendations = generate_rule_recommendations()
    
    adjusted_rules = []
    skipped_rules = []
    
    for rec in recommendations:
        # 只调整高超时率的规则，且增幅不超过50%
        if rec['issue'] == '高超时率':
            try:
                rule = TimeoutRule.objects.get(id=rec['rule_id'])
                
                # 检查调整幅度是否合理
                increase_ratio = rec['recommended_timeout'] / rule.timeout_minutes
                if increase_ratio <= 1.5:  # 增幅不超过50%
                    old_timeout = rule.timeout_minutes
                    rule.timeout_minutes = rec['recommended_timeout']
                    rule.version += 1
                    rule.save(update_fields=['timeout_minutes', 'version'])
                    
                    # 记录历史
                    TimeoutRuleHistory.objects.create(
                        rule=rule,
                        timeout_minutes=rule.timeout_minutes,
                        priority=rule.priority,
                        is_active=rule.is_active,
                        version=rule.version,
                        change_log=f"自动调整超时时间: {old_timeout} -> {rule.timeout_minutes}",
                        changed_by=None  # 系统自动调整
                    )
                    
                    adjusted_rules.append({
                        'rule_id': rule.id,
                        'rule_name': rule.name,
                        'old_timeout': old_timeout,
                        'new_timeout': rule.timeout_minutes
                    })
                    
                    logger.info(f"自动调整规则 '{rule.name}': {old_timeout} -> {rule.timeout_minutes} 分钟")
                else:
                    skipped_rules.append({
                        'rule_id': rec['rule_id'],
                        'rule_name': rec['rule_name'],
                        'reason': f"调整幅度过大 ({increase_ratio * 100 - 100:.1f}%)，需要人工审核"
                    })
            except Exception as e:
                logger.error(f"自动调整规则 {rec['rule_id']} 时出错: {str(e)}")
                skipped_rules.append({
                    'rule_id': rec['rule_id'],
                    'rule_name': rec['rule_name'],
                    'reason': f"调整失败: {str(e)}"
                })
    
    logger.info(f"规则自动调整完成，成功调整 {len(adjusted_rules)} 个规则，跳过 {len(skipped_rules)} 个规则")
    
    return {
        'enabled': True,
        'adjusted_count': len(adjusted_rules),
        'skipped_count': len(skipped_rules),
        'adjusted_rules': adjusted_rules,
        'skipped_rules': skipped_rules
    }
