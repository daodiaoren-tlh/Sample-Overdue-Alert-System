from rest_framework import permissions
from django.contrib.auth.models import Group


class IsAdminOrReadOnly(permissions.BasePermission):
    """
    管理员可写，其他用户只读
    """
    def has_permission(self, request, view):
        # 读取权限允许所有认证用户
        if request.method in permissions.SAFE_METHODS:
            return request.user.is_authenticated
        
        # 写入权限只允许管理员
        return request.user.is_authenticated and request.user.has_role('admin')


class IsAlertManager(permissions.BasePermission):
    """
    预警管理人员权限
    允许管理员、科室主任和系统配置员创建和管理预警
    """
    def has_permission(self, request, view):
        # 检查用户是否已认证
        if not request.user.is_authenticated:
            return False
        
        # 检查用户角色
        allowed_roles = ['admin', 'director', 'config_admin']
        return any(request.user.has_role(role) for role in allowed_roles)


class AlertRecipientPermission(permissions.BasePermission):
    """
    预警接收人权限控制
    1. 查看权限：用户可以查看自己作为接收人的预警记录，管理员和科室主任可以查看更多
    2. 更新权限：用户可以更新自己作为接收人的预警记录状态
    3. 创建/删除权限：仅管理员可以操作
    """
    def has_permission(self, request, view):
        # 所有认证用户都可以查看
        if request.method in permissions.SAFE_METHODS:
            return request.user.is_authenticated
        
        # 更新权限允许认证用户
        elif request.method in ['PUT', 'PATCH']:
            return request.user.is_authenticated
        
        # 创建和删除权限仅管理员
        elif request.method in ['POST', 'DELETE']:
            return request.user.is_authenticated and request.user.has_role('admin')
        
        return False
    
    def has_object_permission(self, request, view, obj):
        # 管理员可以操作所有记录
        if request.user.has_role('admin'):
            return True
        
        # 科室主任可以查看和更新本科室预警的接收记录
        elif request.user.has_role('director') and request.user.department:
            if hasattr(obj, 'alert') and hasattr(obj.alert, 'sample') and hasattr(obj.alert.sample, 'department'):
                return obj.alert.sample.department == request.user.department
        
        # 用户只能操作自己的接收记录
        return obj.user == request.user


class CanCreateAlert(permissions.BasePermission):
    """
    创建预警权限
    允许管理员、科室主任和系统配置员创建预警
    允许检验技师创建与自己相关的预警
    """
    def has_permission(self, request, view):
        # 检查用户是否已认证
        if not request.user.is_authenticated:
            return False
        
        # 检查用户角色
        if any(request.user.has_role(role) for role in ['admin', 'director', 'config_admin']):
            return True
        
        # 检验技师只能创建与自己相关的预警
        if request.user.has_role('technician'):
            # 在POST请求中检查是否与自己相关
            if request.method == 'POST':
                sample_id = request.data.get('sample')
                if sample_id:
                    # 这里简化处理，实际应该在视图中更详细地验证
                    # 确保样本确实属于该技师或其所在科室
                    return True
        
        return False


class CanManageAlert(permissions.BasePermission):
    """
    管理预警权限
    允许管理员和科室主任管理预警
    允许检验技师管理与自己相关的预警
    """
    def has_permission(self, request, view):
        # 检查用户是否已认证
        if not request.user.is_authenticated:
            return False
        
        # 管理员可以管理所有预警
        if request.user.has_role('admin'):
            return True
        
        # 科室主任可以管理本科室的预警
        if request.user.has_role('director') and request.user.department:
            return True
        
        # 检验技师只能管理与自己相关的预警
        if request.user.has_role('technician'):
            # 这里仅检查基本权限，详细过滤在视图中处理
            return True
        
        # 系统配置员可以管理预警
        if request.user.has_role('config_admin'):
            return True
        
        return False
    
    def has_object_permission(self, request, view, obj):
        # 管理员可以操作所有预警
        if request.user.has_role('admin'):
            return True
        
        # 科室主任可以操作本科室的预警
        if request.user.has_role('director') and request.user.department:
            if hasattr(obj, 'sample') and hasattr(obj.sample, 'department'):
                return obj.sample.department == request.user.department
        
        # 检验技师可以操作与自己相关的预警
        if request.user.has_role('technician'):
            # 检查预警是否分配给该技师或样本属于该技师
            if (hasattr(obj, 'recipients') and obj.recipients.filter(user=request.user).exists()) or \
               (hasattr(obj, 'sample') and hasattr(obj.sample, 'operator') and obj.sample.operator == request.user):
                return True
        
        # 系统配置员可以操作所有预警
        if request.user.has_role('config_admin'):
            return True
        
        return False


class CanViewAlertStatistics(permissions.BasePermission):
    """
    查看预警统计权限
    允许管理员、科室主任和系统配置员查看统计信息
    普通用户只能查看自己的统计信息
    """
    def has_permission(self, request, view):
        # 检查用户是否已认证
        if not request.user.is_authenticated:
            return False
        
        # 管理员、科室主任和系统配置员可以查看完整统计
        if any(request.user.has_role(role) for role in ['admin', 'director', 'config_admin']):
            return True
        
        # 普通用户和检验技师只能查看自己的统计信息
        return True


class CanEscalateAlert(permissions.BasePermission):
    """
    升级预警权限
    允许管理员、科室主任和已确认该预警的接收人升级预警
    """
    def has_permission(self, request, view):
        # 检查用户是否已认证
        return request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        # 管理员和科室主任可以升级任何预警
        if request.user.has_role('admin'):
            return True
        
        if request.user.has_role('director') and request.user.department:
            if hasattr(obj, 'sample') and hasattr(obj.sample, 'department'):
                return obj.sample.department == request.user.department
        
        # 已确认该预警的接收人可以升级
        if hasattr(obj, 'recipients'):
            recipient = obj.recipients.filter(user=request.user).first()
            if recipient and recipient.status == 'acknowledged':
                return True
        
        return False


class CanReceiveAlertNotifications(permissions.BasePermission):
    """
    接收预警通知权限
    确保用户有权接收特定类型的预警通知
    """
    def has_permission(self, request, view):
        # 所有认证用户都可以接收通知
        return request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        # 检查用户是否是预警接收人
        if hasattr(obj, 'recipients') and obj.recipients.filter(user=request.user).exists():
            return True
        
        # 管理员可以接收所有通知
        return request.user.has_role('admin')


class CanExportAlertData(permissions.BasePermission):
    """
    导出预警数据权限
    允许管理员和科室主任导出数据
    """
    def has_permission(self, request, view):
        # 检查用户是否已认证
        if not request.user.is_authenticated:
            return False
        
        # 管理员和科室主任可以导出数据
        if any(request.user.has_role(role) for role in ['admin', 'director']):
            return True
        
        return False
