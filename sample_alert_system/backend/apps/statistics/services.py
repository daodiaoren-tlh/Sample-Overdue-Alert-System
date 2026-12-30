import logging
import datetime
from collections import defaultdict
from django.utils import timezone
from django.db.models import Count, Sum, Avg, Q, F, Func, Value
from django.db.models.functions import TruncDay, TruncWeek, TruncMonth
from apps.accounts.models import Department
from apps.samples.models import Sample, SampleType, TestItem
from apps.processing.models import ProcessingStatus, DelayReason, ProcessingRecord
from apps.alerts.models import Alert, AlertStatus
from .models import (
    StatisticsDimension,
    TimeRange,
    StatisticalReport,
    SampleStatistics,
    DepartmentStatistics,
    ReasonStatistics
)

logger = logging.getLogger(__name__)


class StatisticsServiceException(Exception):
    """
    统计服务异常
    """
    pass


class StatisticsService:
    """
    统计分析服务类
    """
    
    @staticmethod
    def get_date_range(time_range_type, start_date=None, end_date=None):
        """
        根据时间范围类型获取开始和结束日期
        """
        now = timezone.now()
        
        if time_range_type == 'today':
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end_date = now.replace(hour=23, minute=59, second=59, microsecond=999999)
        elif time_range_type == 'yesterday':
            yesterday = now - datetime.timedelta(days=1)
            start_date = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
            end_date = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
        elif time_range_type == 'this_week':
            # 获取本周一
            monday = now - datetime.timedelta(days=now.weekday())
            start_date = monday.replace(hour=0, minute=0, second=0, microsecond=0)
            end_date = now.replace(hour=23, minute=59, second=59, microsecond=999999)
        elif time_range_type == 'last_week':
            # 获取上周
            last_monday = now - datetime.timedelta(days=now.weekday() + 7)
            last_sunday = last_monday + datetime.timedelta(days=6)
            start_date = last_monday.replace(hour=0, minute=0, second=0, microsecond=0)
            end_date = last_sunday.replace(hour=23, minute=59, second=59, microsecond=999999)
        elif time_range_type == 'this_month':
            # 获取本月第一天
            first_day = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            start_date = first_day
            end_date = now.replace(hour=23, minute=59, second=59, microsecond=999999)
        elif time_range_type == 'last_month':
            # 获取上个月
            if now.month == 1:
                last_month = now.replace(year=now.year-1, month=12)
            else:
                last_month = now.replace(month=now.month-1)
            
            # 上个月第一天
            first_day = last_month.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            
            # 上个月最后一天
            if last_month.month == 12:
                last_day = last_month.replace(day=31, hour=23, minute=59, second=59, microsecond=999999)
            else:
                last_day = last_month.replace(month=last_month.month+1, day=1)
                last_day = last_day - datetime.timedelta(seconds=1)
            
            start_date = first_day
            end_date = last_day
        elif time_range_type == 'custom' and start_date and end_date:
            # 确保开始时间为当天0点，结束时间为当天23:59:59
            start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
            end_date = end_date.replace(hour=23, minute=59, second=59, microsecond=999999)
        else:
            raise StatisticsServiceException(f"无效的时间范围类型: {time_range_type}")
        
        return start_date, end_date
    
    @staticmethod
    def generate_dashboard_data(time_range='today', start_date=None, end_date=None):
        """
        生成仪表盘数据
        """
        try:
            # 获取时间范围
            start_date, end_date = StatisticsService.get_date_range(
                time_range, start_date, end_date
            )
            
            # 获取概览数据
            overview = StatisticsService.get_overview_statistics(
                start_date, end_date
            )
            
            # 获取趋势数据
            trends = StatisticsService.get_trend_statistics(
                start_date, end_date, time_unit='daily'
            )
            
            # 获取科室排行
            department_ranking = StatisticsService.get_department_ranking(
                start_date, end_date, limit=10
            )
            
            # 获取超时原因分布
            reason_distribution = StatisticsService.get_reason_distribution(
                start_date, end_date
            )
            
            # 获取检验项目统计
            test_item_statistics = StatisticsService.get_test_item_statistics(
                start_date, end_date, limit=10
            )
            
            return {
                'overview': overview,
                'trends': trends,
                'department_ranking': department_ranking,
                'reason_distribution': reason_distribution,
                'test_item_statistics': test_item_statistics,
                'time_range': {
                    'start_date': start_date,
                    'end_date': end_date,
                    'type': time_range
                }
            }
            
        except Exception as e:
            logger.error(f"生成仪表盘数据失败: {str(e)}")
            raise StatisticsServiceException(f"生成仪表盘数据失败: {str(e)}")
    
    @staticmethod
    def get_overview_statistics(start_date, end_date):
        """
        获取概览统计数据
        """
        try:
            # 标本统计
            sample_query = Sample.objects.filter(
                created_at__range=(start_date, end_date)
            )
            
            total_samples = sample_query.count()
            
            # 已完成标本
            completed_samples = sample_query.filter(
                status=ProcessingStatus.COMPLETED
            ).count()
            
            # 超时标本
            timeout_samples = sample_query.filter(
                status=ProcessingStatus.OVERDUE
            ).count()
            
            # 正常标本
            normal_samples = total_samples - timeout_samples
            
            # 超时率
            timeout_rate = (timeout_samples / total_samples * 100) if total_samples > 0 else 0
            
            # 完成率
            completion_rate = (completed_samples / total_samples * 100) if total_samples > 0 else 0
            
            # 平均处理时间 (分钟)
            avg_processing_time = sample_query.filter(
                status=ProcessingStatus.COMPLETED
            ).aggregate(
                avg_time=Avg('processing_time')
            )['avg_time'] or 0
            
            # 最长处理时间
            max_processing_time = sample_query.filter(
                status=ProcessingStatus.COMPLETED
            ).aggregate(
                max_time=Avg('processing_time')
            )['max_time'] or 0
            
            # 最短处理时间
            min_processing_time = sample_query.filter(
                status=ProcessingStatus.COMPLETED
            ).aggregate(
                min_time=Avg('processing_time')
            )['min_time'] or 0
            
            # 预警统计
            alert_query = Alert.objects.filter(
                created_at__range=(start_date, end_date)
            )
            
            total_alerts = alert_query.count()
            resolved_alerts = alert_query.filter(
                status=AlertStatus.RESOLVED
            ).count()
            pending_alerts = alert_query.filter(
                status=AlertStatus.PENDING
            ).count()
            
            return {
                'sample_statistics': {
                    'total_samples': total_samples,
                    'completed_samples': completed_samples,
                    'timeout_samples': timeout_samples,
                    'normal_samples': normal_samples,
                    'timeout_rate': round(timeout_rate, 2),
                    'completion_rate': round(completion_rate, 2)
                },
                'processing_time': {
                    'avg_processing_time': round(avg_processing_time, 2),
                    'max_processing_time': round(max_processing_time, 2),
                    'min_processing_time': round(min_processing_time, 2)
                },
                'alert_statistics': {
                    'total_alerts': total_alerts,
                    'resolved_alerts': resolved_alerts,
                    'pending_alerts': pending_alerts
                }
            }
            
        except Exception as e:
            logger.error(f"获取概览统计失败: {str(e)}")
            return {
                'sample_statistics': {
                    'total_samples': 0,
                    'completed_samples': 0,
                    'timeout_samples': 0,
                    'normal_samples': 0,
                    'timeout_rate': 0,
                    'completion_rate': 0
                },
                'processing_time': {
                    'avg_processing_time': 0,
                    'max_processing_time': 0,
                    'min_processing_time': 0
                },
                'alert_statistics': {
                    'total_alerts': 0,
                    'resolved_alerts': 0,
                    'pending_alerts': 0
                }
            }
    
    @staticmethod
    def get_trend_statistics(start_date, end_date, time_unit='daily'):
        """
        获取趋势统计数据
        time_unit: daily, weekly, monthly
        """
        try:
            # 根据时间单位选择截断方式
            if time_unit == 'daily':
                trunc_func = TruncDay('created_at')
                date_format = '%Y-%m-%d'
            elif time_unit == 'weekly':
                trunc_func = TruncWeek('created_at')
                date_format = '%Y-W%U'  # 年-周格式
            elif time_unit == 'monthly':
                trunc_func = TruncMonth('created_at')
                date_format = '%Y-%m'
            else:
                raise StatisticsServiceException(f"无效的时间单位: {time_unit}")
            
            # 获取标本趋势
            sample_trends = Sample.objects.filter(
                created_at__range=(start_date, end_date)
            ).annotate(
                date=trunc_func
            ).values('date').annotate(
                total_samples=Count('id'),
                timeout_samples=Count('id', filter=Q(status=ProcessingStatus.OVERDUE)),
                completed_samples=Count('id', filter=Q(status=ProcessingStatus.COMPLETED)),
                avg_processing_time=Avg('processing_time')
            ).order_by('date')
            
            # 格式化趋势数据
            formatted_trends = []
            for trend in sample_trends:
                formatted_trends.append({
                    'date': trend['date'].strftime(date_format),
                    'total_samples': trend['total_samples'],
                    'timeout_samples': trend['timeout_samples'],
                    'normal_samples': trend['total_samples'] - trend['timeout_samples'],
                    'completed_samples': trend['completed_samples'],
                    'timeout_rate': round(
                        (trend['timeout_samples'] / trend['total_samples'] * 100) 
                        if trend['total_samples'] > 0 else 0, 
                        2
                    ),
                    'avg_processing_time': round(trend['avg_processing_time'] or 0, 2)
                })
            
            return {
                'time_unit': time_unit,
                'trends': formatted_trends,
                'start_date': start_date.strftime(date_format),
                'end_date': end_date.strftime(date_format)
            }
            
        except Exception as e:
            logger.error(f"获取趋势统计失败: {str(e)}")
            return {
                'time_unit': time_unit,
                'trends': [],
                'start_date': start_date.strftime('%Y-%m-%d'),
                'end_date': end_date.strftime('%Y-%m-%d')
            }
    
    @staticmethod
    def get_department_ranking(start_date, end_date, limit=10):
        """
        获取科室排行数据
        """
        try:
            # 获取科室统计
            department_stats = Sample.objects.filter(
                created_at__range=(start_date, end_date),
                department__isnull=False
            ).values('department', 'department__name').annotate(
                total_samples=Count('id'),
                timeout_samples=Count('id', filter=Q(status=ProcessingStatus.OVERDUE)),
                avg_processing_time=Avg('processing_time')
            ).order_by('-timeout_samples')[:limit]
            
            # 格式化数据
            ranking = []
            for i, stat in enumerate(department_stats, 1):
                timeout_rate = (stat['timeout_samples'] / stat['total_samples'] * 100) \
                    if stat['total_samples'] > 0 else 0
                    
                ranking.append({
                    'rank': i,
                    'department_id': stat['department'],
                    'department_name': stat['department__name'],
                    'total_samples': stat['total_samples'],
                    'timeout_samples': stat['timeout_samples'],
                    'timeout_rate': round(timeout_rate, 2),
                    'avg_processing_time': round(stat['avg_processing_time'] or 0, 2)
                })
            
            return ranking
            
        except Exception as e:
            logger.error(f"获取科室排行失败: {str(e)}")
            return []
    
    @staticmethod
    def get_reason_distribution(start_date, end_date):
        """
        获取超时原因分布
        """
        try:
            # 获取超时标本的原因分布
            reason_stats = ProcessingRecord.objects.filter(
                created_at__range=(start_date, end_date),
                status=ProcessingStatus.OVERDUE,
                delay_reason__isnull=False
            ).values('delay_reason', 'delay_reason__name').annotate(
                count=Count('id')
            ).order_by('-count')
            
            # 计算总数
            total_count = sum(stat['count'] for stat in reason_stats)
            
            # 格式化数据
            distribution = []
            for stat in reason_stats:
                percentage = (stat['count'] / total_count * 100) if total_count > 0 else 0
                distribution.append({
                    'reason_id': stat['delay_reason'],
                    'reason_name': stat['delay_reason__name'],
                    'count': stat['count'],
                    'percentage': round(percentage, 2)
                })
            
            # 合并其他占比较小的原因
            if len(distribution) > 10:  # 只保留前10个，其他归为"其他"
                top_reasons = distribution[:9]
                other_count = sum(stat['count'] for stat in distribution[9:])
                other_percentage = (other_count / total_count * 100) if total_count > 0 else 0
                
                top_reasons.append({
                    'reason_id': 0,
                    'reason_name': '其他',
                    'count': other_count,
                    'percentage': round(other_percentage, 2)
                })
                distribution = top_reasons
            
            return distribution
            
        except Exception as e:
            logger.error(f"获取超时原因分布失败: {str(e)}")
            return []
    
    @staticmethod
    def get_test_item_statistics(start_date, end_date, limit=10):
        """
        获取检验项目统计
        """
        try:
            # 获取检验项目统计
            test_item_stats = Sample.objects.filter(
                created_at__range=(start_date, end_date),
                test_item__isnull=False
            ).values('test_item', 'test_item__name').annotate(
                total_samples=Count('id'),
                timeout_samples=Count('id', filter=Q(status=ProcessingStatus.OVERDUE)),
                avg_processing_time=Avg('processing_time')
            ).order_by('-timeout_samples')[:limit]
            
            # 格式化数据
            statistics = []
            for stat in test_item_stats:
                timeout_rate = (stat['timeout_samples'] / stat['total_samples'] * 100) \
                    if stat['total_samples'] > 0 else 0
                    
                statistics.append({
                    'test_item_id': stat['test_item'],
                    'test_item_name': stat['test_item__name'],
                    'total_samples': stat['total_samples'],
                    'timeout_samples': stat['timeout_samples'],
                    'timeout_rate': round(timeout_rate, 2),
                    'avg_processing_time': round(stat['avg_processing_time'] or 0, 2)
                })
            
            return statistics
            
        except Exception as e:
            logger.error(f"获取检验项目统计失败: {str(e)}")
            return []
    
    @staticmethod
    def generate_statistical_report(report_id):
        """
        生成统计报表
        """
        try:
            # 获取报表记录
            report = StatisticalReport.objects.get(id=report_id)
            
            # 检查是否已经生成
            if report.is_completed:
                logger.warning(f"报表 {report_id} 已经生成完成")
                return report
            
            # 获取时间范围
            if report.time_range and report.time_range.range_type != 'custom':
                start_date, end_date = StatisticsService.get_date_range(
                    report.time_range.range_type
                )
            else:
                start_date = report.custom_start_date
                end_date = report.custom_end_date
                
                if not start_date or not end_date:
                    raise StatisticsServiceException("报表时间范围无效")
            
            # 根据维度生成报表数据
            data_json = {}
            
            if report.dimension:
                # 按指定维度统计
                if report.dimension.dimension_type == 'department':
                    data_json['department_statistics'] = StatisticsService.get_department_statistics(
                        start_date, end_date
                    )
                elif report.dimension.dimension_type == 'test_item':
                    data_json['test_item_statistics'] = StatisticsService.get_test_item_statistics(
                        start_date, end_date, limit=1000
                    )
                elif report.dimension.dimension_type == 'delay_reason':
                    data_json['reason_statistics'] = StatisticsService.get_reason_distribution(
                        start_date, end_date
                    )
                elif report.dimension.dimension_type == 'time':
                    data_json['time_trends'] = StatisticsService.get_trend_statistics(
                        start_date, end_date, time_unit='daily'
                    )
            else:
                # 生成综合报表
                data_json['overview'] = StatisticsService.get_overview_statistics(
                    start_date, end_date
                )
                data_json['department_statistics'] = StatisticsService.get_department_statistics(
                    start_date, end_date
                )
                data_json['test_item_statistics'] = StatisticsService.get_test_item_statistics(
                    start_date, end_date, limit=50
                )
                data_json['reason_statistics'] = StatisticsService.get_reason_distribution(
                    start_date, end_date
                )
                data_json['time_trends'] = StatisticsService.get_trend_statistics(
                    start_date, end_date, time_unit='daily'
                )
            
            # 更新报表数据
            report.total_samples = data_json['overview']['sample_statistics']['total_samples'] \
                if 'overview' in data_json else 0
            report.timeout_samples = data_json['overview']['sample_statistics']['timeout_samples'] \
                if 'overview' in data_json else 0
            report.timeout_rate = data_json['overview']['sample_statistics']['timeout_rate'] \
                if 'overview' in data_json else 0
            report.avg_processing_time = data_json['overview']['processing_time']['avg_processing_time'] \
                if 'overview' in data_json else 0
            report.data_json = data_json
            report.is_completed = True
            report.save()
            
            logger.info(f"报表 {report_id} 生成完成")
            return report
            
        except StatisticalReport.DoesNotExist:
            raise StatisticsServiceException(f"报表 {report_id} 不存在")
        except Exception as e:
            logger.error(f"生成统计报表失败: {str(e)}")
            # 更新报表状态为失败
            if 'report' in locals():
                report.is_completed = False
                report.data_json = {'error': str(e)}
                report.save()
            raise StatisticsServiceException(f"生成统计报表失败: {str(e)}")
    
    @staticmethod
    def get_department_statistics(start_date, end_date):
        """
        获取科室统计详情
        """
        try:
            # 获取科室统计
            department_stats = Sample.objects.filter(
                created_at__range=(start_date, end_date),
                department__isnull=False
            ).values('department', 'department__name').annotate(
                total_samples=Count('id'),
                timeout_samples=Count('id', filter=Q(status=ProcessingStatus.OVERDUE)),
                completed_samples=Count('id', filter=Q(status=ProcessingStatus.COMPLETED)),
                avg_processing_time=Avg('processing_time')
            ).order_by('-total_samples')
            
            # 格式化数据
            statistics = []
            for stat in department_stats:
                timeout_rate = (stat['timeout_samples'] / stat['total_samples'] * 100) \
                    if stat['total_samples'] > 0 else 0
                completion_rate = (stat['completed_samples'] / stat['total_samples'] * 100) \
                    if stat['total_samples'] > 0 else 0
                
                # 计算绩效分数 (满分100)
                # 超时率越低，完成率越高，分数越高
                performance_score = 100
                performance_score -= min(timeout_rate * 2, 50)  # 超时率最多扣50分
                performance_score -= min((100 - completion_rate), 30)  # 完成率最多扣30分
                
                statistics.append({
                    'department_id': stat['department'],
                    'department_name': stat['department__name'],
                    'total_samples': stat['total_samples'],
                    'timeout_samples': stat['timeout_samples'],
                    'completed_samples': stat['completed_samples'],
                    'timeout_rate': round(timeout_rate, 2),
                    'completion_rate': round(completion_rate, 2),
                    'avg_processing_time': round(stat['avg_processing_time'] or 0, 2),
                    'performance_score': round(max(0, performance_score), 2)
                })
            
            return statistics
            
        except Exception as e:
            logger.error(f"获取科室统计失败: {str(e)}")
            return []
    
    @staticmethod
    def export_report_to_excel(report_id):
        """
        将报表导出为Excel文件
        """
        try:
            import pandas as pd
            from openpyxl import Workbook
            from openpyxl.utils.dataframe import dataframe_to_rows
            import os
            import tempfile
            
            # 获取报表
            report = StatisticalReport.objects.get(id=report_id)
            
            if not report.is_completed:
                raise StatisticsServiceException("报表尚未生成完成")
            
            # 创建Excel文件
            wb = Workbook()
            
            # 添加概览工作表
            ws_overview = wb.active
            ws_overview.title = "概览统计"
            
            # 写入概览数据
            if 'overview' in report.data_json:
                overview_data = report.data_json['overview']
                
                ws_overview.append(["概览统计数据"])
                ws_overview.append(["统计时间范围:", 
                                  report.start_date.strftime("%Y-%m-%d"), "至", 
                                  report.end_date.strftime("%Y-%m-%d")])
                ws_overview.append([])
                
                ws_overview.append(["标本统计"])
                ws_overview.append(["指标", "数值"])
                
                sample_stats = overview_data['sample_statistics']
                ws_overview.append(["标本总数", sample_stats['total_samples']])
                ws_overview.append(["已完成标本", sample_stats['completed_samples']])
                ws_overview.append(["超时标本", sample_stats['timeout_samples']])
                ws_overview.append(["正常标本", sample_stats['normal_samples']])
                ws_overview.append(["超时率", f"{sample_stats['timeout_rate']}%"])
                ws_overview.append(["完成率", f"{sample_stats['completion_rate']}%"])
                
                ws_overview.append([])
                ws_overview.append(["处理时间统计"])
                ws_overview.append(["指标", "数值(分钟)"])
                
                time_stats = overview_data['processing_time']
                ws_overview.append(["平均处理时间", time_stats['avg_processing_time']])
                ws_overview.append(["最长处理时间", time_stats['max_processing_time']])
                ws_overview.append(["最短处理时间", time_stats['min_processing_time']])
            
            # 添加科室统计工作表
            if 'department_statistics' in report.data_json:
                ws_department = wb.create_sheet("科室统计")
                
                ws_department.append(["科室统计数据"])
                ws_department.append(["科室", "标本总数", "超时标本", "已完成标本", 
                                    "超时率", "完成率", "平均处理时间", "绩效分数"])
                
                for stat in report.data_json['department_statistics']:
                    ws_department.append([
                        stat['department_name'],
                        stat['total_samples'],
                        stat['timeout_samples'],
                        stat['completed_samples'],
                        f"{stat['timeout_rate']}%",
                        f"{stat['completion_rate']}%",
                        stat['avg_processing_time'],
                        stat['performance_score']
                    ])
            
            # 添加检验项目统计工作表
            if 'test_item_statistics' in report.data_json:
                ws_test_item = wb.create_sheet("检验项目统计")
                
                ws_test_item.append(["检验项目统计数据"])
                ws_test_item.append(["检验项目", "标本总数", "超时标本", "超时率", "平均处理时间"])
                
                for stat in report.data_json['test_item_statistics']:
                    ws_test_item.append([
                        stat['test_item_name'],
                        stat['total_samples'],
                        stat['timeout_samples'],
                        f"{stat['timeout_rate']}%",
                        stat['avg_processing_time']
                    ])
            
            # 添加超时原因统计工作表
            if 'reason_statistics' in report.data_json:
                ws_reason = wb.create_sheet("超时原因统计")
                
                ws_reason.append(["超时原因统计数据"])
                ws_reason.append(["超时原因", "次数", "占比"])
                
                for stat in report.data_json['reason_statistics']:
                    ws_reason.append([
                        stat['reason_name'],
                        stat['count'],
                        f"{stat['percentage']}%"
                    ])
            
            # 创建临时文件
            temp_dir = tempfile.gettempdir()
            filename = f"report_{report.id}_{timezone.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            filepath = os.path.join(temp_dir, filename)
            
            # 保存Excel文件
            wb.save(filepath)
            
            # 更新报表文件路径
            report.export_file_path = filepath
            report.export_file_name = filename
            report.save()
            
            return filepath, filename
            
        except ImportError:
            raise StatisticsServiceException("缺少Excel导出所需的库，请安装pandas和openpyxl")
        except StatisticalReport.DoesNotExist:
            raise StatisticsServiceException(f"报表 {report_id} 不存在")
        except Exception as e:
            logger.error(f"导出Excel报表失败: {str(e)}")
            raise StatisticsServiceException(f"导出Excel报表失败: {str(e)}")
    
    @staticmethod
    def update_daily_statistics():
        """
        更新每日统计数据
        定时任务调用此方法
        """
        try:
            # 获取昨天的日期范围
            yesterday = timezone.now() - datetime.timedelta(days=1)
            start_date = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
            end_date = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
            
            # 按科室统计
            department_stats = Sample.objects.filter(
                created_at__range=(start_date, end_date),
                department__isnull=False
            ).values('department').annotate(
                total_samples=Count('id'),
                timeout_samples=Count('id', filter=Q(status=ProcessingStatus.OVERDUE)),
                avg_processing_time=Avg('processing_time')
            )
            
            for stat in department_stats:
                # 计算超时率
                timeout_rate = (stat['timeout_samples'] / stat['total_samples'] * 100) \
                    if stat['total_samples'] > 0 else 0
                
                # 获取超时最多的检验项目
                top_timeout_items = Sample.objects.filter(
                    created_at__range=(start_date, end_date),
                    department_id=stat['department'],
                    status=ProcessingStatus.OVERDUE,
                    test_item__isnull=False
                ).values('test_item', 'test_item__name').annotate(
                    count=Count('id')
                ).order_by('-count')[:5]
                
                # 创建或更新科室统计记录
                DepartmentStatistics.objects.update_or_create(
                    date=start_date.date(),
                    department_id=stat['department'],
                    defaults={
                        'total_samples': stat['total_samples'],
                        'timeout_samples': stat['timeout_samples'],
                        'timeout_rate': timeout_rate,
                        'avg_processing_time': stat['avg_processing_time'] or 0,
                        'top_timeout_items': list(top_timeout_items)
                    }
                )
            
            # 按超时原因统计
            reason_stats = ProcessingRecord.objects.filter(
                created_at__range=(start_date, end_date),
                status=ProcessingStatus.OVERDUE,
                delay_reason__isnull=False
            ).values('delay_reason', 'department').annotate(
                count=Count('id')
            )
            
            # 计算每个科室的总数
            department_total = defaultdict(int)
            for stat in reason_stats:
                department_id = stat['department'] or 0
                department_total[department_id] += stat['count']
            
            # 创建或更新原因统计记录
            for stat in reason_stats:
                department_id = stat['department']
                total = department_total[department_id or 0]
                percentage = (stat['count'] / total * 100) if total > 0 else 0
                
                ReasonStatistics.objects.update_or_create(
                    date=start_date.date(),
                    reason_id=stat['delay_reason'],
                    department_id=department_id,
                    defaults={
                        'count': stat['count'],
                        'percentage': percentage
                    }
                )
            
            logger.info(f"已更新 {start_date.date()} 的统计数据")
            
        except Exception as e:
            logger.error(f"更新每日统计数据失败: {str(e)}")
            raise StatisticsServiceException(f"更新每日统计数据失败: {str(e)}")


# 导出服务类供其他模块使用
__all__ = ['StatisticsService', 'StatisticsServiceException']
