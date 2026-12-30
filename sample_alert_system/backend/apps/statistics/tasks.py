import logging
import datetime
from django.utils import timezone
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from .services import StatisticsService, StatisticsServiceException

logger = logging.getLogger(__name__)

# 创建调度器实例
scheduler = BackgroundScheduler()


def update_daily_statistics_task():
    """
    每日统计数据更新任务
    """
    logger.info("开始执行每日统计数据更新任务")
    try:
        # 调用服务更新统计数据
        StatisticsService.update_daily_statistics()
        logger.info("每日统计数据更新任务执行完成")
    except Exception as e:
        logger.error(f"每日统计数据更新任务执行失败: {str(e)}")


def update_hourly_statistics_task():
    """
    每小时统计数据更新任务
    """
    logger.info("开始执行每小时统计数据更新任务")
    try:
        # 获取当前时间和一小时前的时间范围
        now = timezone.now()
        start_date = now - datetime.timedelta(hours=1)
        end_date = now
        
        # 记录每小时的统计数据
        # 这里可以实现更详细的小时级别统计
        logger.info(f"每小时统计数据更新: {start_date} - {end_date}")
        
    except Exception as e:
        logger.error(f"每小时统计数据更新任务执行失败: {str(e)}")


def clean_old_statistics_task():
    """
    清理旧统计数据任务
    """
    logger.info("开始执行清理旧统计数据任务")
    try:
        # 清理超过90天的临时统计数据
        # 注意：这里应该避免删除核心业务数据
        from .models import SampleStatistics, DepartmentStatistics, ReasonStatistics
        
        # 删除90天前的数据
        cutoff_date = timezone.now() - datetime.timedelta(days=90)
        
        # 清理样本统计数据
        sample_stats_count = SampleStatistics.objects.filter(
            created_at__lt=cutoff_date
        ).delete()[0]
        
        # 清理科室统计数据
        dept_stats_count = DepartmentStatistics.objects.filter(
            date__lt=cutoff_date.date()
        ).delete()[0]
        
        # 清理原因统计数据
        reason_stats_count = ReasonStatistics.objects.filter(
            date__lt=cutoff_date.date()
        ).delete()[0]
        
        logger.info(
            f"清理旧统计数据完成: 样本统计({sample_stats_count})条, "
            f"科室统计({dept_stats_count})条, 原因统计({reason_stats_count})条"
        )
        
    except Exception as e:
        logger.error(f"清理旧统计数据任务执行失败: {str(e)}")


def update_pending_reports_task():
    """
    更新待处理的报表任务
    """
    logger.info("开始执行更新待处理报表任务")
    try:
        from .models import StatisticalReport
        
        # 获取状态为未完成且创建时间超过5分钟的报表
        # (给新创建的报表一些时间，避免频繁重试)
        pending_reports = StatisticalReport.objects.filter(
            is_completed=False,
            created_at__lt=timezone.now() - datetime.timedelta(minutes=5)
        )
        
        logger.info(f"发现 {pending_reports.count()} 个待处理的报表")
        
        # 逐个尝试重新生成
        for report in pending_reports:
            try:
                StatisticsService.generate_statistical_report(report.id)
                logger.info(f"报表 {report.id} 已成功更新")
            except Exception as e:
                logger.error(f"更新报表 {report.id} 失败: {str(e)}")
                # 不中断循环，继续处理其他报表
                
    except Exception as e:
        logger.error(f"更新待处理报表任务执行失败: {str(e)}")


def schedule_statistics_tasks():
    """
    注册并调度所有统计相关的定时任务
    """
    try:
        # 检查调度器是否已运行
        if scheduler.running:
            logger.warning("调度器已经在运行中")
            return
        
        # 添加每日统计更新任务 - 每天凌晨2点执行
        scheduler.add_job(
            update_daily_statistics_task,
            trigger=CronTrigger(hour=2, minute=0),
            id='daily_statistics_update',
            name='每日统计数据更新',
            replace_existing=True
        )
        logger.info("已注册每日统计数据更新任务")
        
        # 添加每小时统计更新任务 - 每小时执行一次
        scheduler.add_job(
            update_hourly_statistics_task,
            trigger=CronTrigger(minute=0),
            id='hourly_statistics_update',
            name='每小时统计数据更新',
            replace_existing=True
        )
        logger.info("已注册每小时统计数据更新任务")
        
        # 添加清理旧统计数据任务 - 每周一凌晨3点执行
        scheduler.add_job(
            clean_old_statistics_task,
            trigger=CronTrigger(day_of_week=0, hour=3, minute=0),
            id='clean_old_statistics',
            name='清理旧统计数据',
            replace_existing=True
        )
        logger.info("已注册清理旧统计数据任务")
        
        # 添加更新待处理报表任务 - 每15分钟执行一次
        scheduler.add_job(
            update_pending_reports_task,
            trigger=IntervalTrigger(minutes=15),
            id='update_pending_reports',
            name='更新待处理报表',
            replace_existing=True
        )
        logger.info("已注册更新待处理报表任务")
        
        # 启动调度器
        scheduler.start()
        logger.info("统计任务调度器已成功启动")
        
    except Exception as e:
        logger.error(f"注册统计定时任务失败: {str(e)}")


def shutdown_statistics_tasks():
    """
    关闭统计任务调度器
    """
    try:
        if scheduler.running:
            scheduler.shutdown(wait=False)
            logger.info("统计任务调度器已成功关闭")
        else:
            logger.info("统计任务调度器未运行")
    except Exception as e:
        logger.error(f"关闭统计任务调度器失败: {str(e)}")


def run_task_manually(task_name):
    """
    手动运行指定的任务
    用于开发和调试
    """
    logger.info(f"手动运行任务: {task_name}")
    
    task_mapping = {
        'update_daily': update_daily_statistics_task,
        'update_hourly': update_hourly_statistics_task,
        'clean_old': clean_old_statistics_task,
        'update_pending': update_pending_reports_task
    }
    
    task_func = task_mapping.get(task_name)
    if task_func:
        try:
            # 直接调用任务函数
            task_func()
            logger.info(f"手动运行任务 {task_name} 成功")
            return True, "任务执行成功"
        except Exception as e:
            error_msg = f"手动运行任务 {task_name} 失败: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    else:
        error_msg = f"未知的任务名称: {task_name}"
        logger.error(error_msg)
        return False, error_msg


# 导出函数供其他模块使用
__all__ = [
    'schedule_statistics_tasks',
    'shutdown_statistics_tasks',
    'run_task_manually',
    'update_daily_statistics_task',
    'update_hourly_statistics_task',
    'clean_old_statistics_task',
    'update_pending_reports_task'
]
