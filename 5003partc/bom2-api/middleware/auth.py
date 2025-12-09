"""
认证和授权中间件
"""
from functools import wraps
from flask import request, g
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity, get_jwt
from database import execute_query
from utils.response import error_response


def jwt_required_custom(f):
    """
    JWT认证装饰器
    验证JWT token并将用户信息存入g对象
    """
    @wraps(f)
    def wrapper(*args, **kwargs):
        try:
            verify_jwt_in_request()
            user_id = get_jwt_identity()
            
            # 查询用户信息
            user = execute_query(
                "SELECT user_id, name, system_authorization, is_active FROM users WHERE user_id = %s",
                (user_id,),
                fetch_one=True
            )
            
            if not user:
                return error_response("用户不存在", 401)
            
            if not user.get('is_active'):
                return error_response("用户已被禁用", 403)
            
            g.current_user = user
            g.current_user_id = user_id
            
        except Exception as e:
            return error_response(f"认证失败: {str(e)}", 401)
        
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    """
    管理员权限装饰器
    需要先通过jwt_required_custom验证
    """
    @wraps(f)
    @jwt_required_custom
    def wrapper(*args, **kwargs):
        if g.current_user.get('system_authorization') != 'admin':
            return error_response("需要管理员权限", 403)
        return f(*args, **kwargs)
    return wrapper


def project_permission_required(permission_level='viewer'):
    """
    项目权限装饰器
    
    Args:
        permission_level: 所需权限级别
            - 'viewer': 查看者（可查看项目）
            - 'member': 成员（可编辑项目物料）
            - 'manager': 管理员（可管理项目成员、删除项目）
    
    Returns:
        装饰器函数
    """
    permission_hierarchy = {
        'viewer': 0,
        'member': 1,
        'manager': 2
    }
    
    required_level = permission_hierarchy.get(permission_level, 0)
    
    def decorator(f):
        @wraps(f)
        @jwt_required_custom
        def wrapper(*args, **kwargs):
            # 系统管理员拥有所有权限
            if g.current_user.get('system_authorization') == 'admin':
                return f(*args, **kwargs)
            
            # 获取项目ID（从URL参数或请求体中）
            project_id = kwargs.get('project_id')
            if not project_id:
                data = request.get_json(silent=True) or {}
                project_id = data.get('project_id')
            
            if not project_id:
                return error_response("缺少项目ID", 400)
            
            # 查询用户在项目中的角色
            member = execute_query(
                """
                SELECT role FROM project_members 
                WHERE project_id = %s AND user_id = %s
                """,
                (project_id, g.current_user_id),
                fetch_one=True
            )
            
            if not member:
                return error_response("您不是该项目的成员", 403)
            
            user_level = permission_hierarchy.get(member['role'], 0)
            
            if user_level < required_level:
                return error_response(f"需要{permission_level}或更高权限", 403)
            
            g.project_role = member['role']
            return f(*args, **kwargs)
        return wrapper
    return decorator


def workshop_permission_required(permission_level='viewer'):
    """
    车间权限装饰器
    
    Args:
        permission_level: 所需权限级别
            - 'viewer': 查看者
            - 'member': 成员
            - 'manager': 管理员
    
    Returns:
        装饰器函数
    """
    permission_hierarchy = {
        'viewer': 0,
        'member': 1,
        'manager': 2
    }
    
    required_level = permission_hierarchy.get(permission_level, 0)
    
    def decorator(f):
        @wraps(f)
        @jwt_required_custom
        def wrapper(*args, **kwargs):
            # 系统管理员拥有所有权限
            if g.current_user.get('system_authorization') == 'admin':
                return f(*args, **kwargs)
            
            # 获取车间组ID
            workshop_group = kwargs.get('workshop_group')
            if not workshop_group:
                data = request.get_json(silent=True) or {}
                workshop_group = data.get('workshop_group')
            
            if not workshop_group:
                return error_response("缺少车间组ID", 400)
            
            # 查询用户在车间中的角色
            member = execute_query(
                """
                SELECT role FROM workshop_members 
                WHERE workshop_group = %s AND user_id = %s
                """,
                (workshop_group, g.current_user_id),
                fetch_one=True
            )
            
            if not member:
                return error_response("您不是该车间的成员", 403)
            
            user_level = permission_hierarchy.get(member['role'], 0)
            
            if user_level < required_level:
                return error_response(f"需要{permission_level}或更高权限", 403)
            
            g.workshop_role = member['role']
            return f(*args, **kwargs)
        return wrapper
    return decorator


def get_user_accessible_projects(user_id, system_auth):
    """
    获取用户可访问的项目列表
    
    Args:
        user_id: 用户ID
        system_auth: 系统权限
    
    Returns:
        项目ID列表，如果是管理员返回None（表示所有项目）
    """
    if system_auth == 'admin':
        return None  # 管理员可访问所有项目
    
    projects = execute_query(
        "SELECT project_id FROM project_members WHERE user_id = %s",
        (user_id,),
        fetch_all=True
    )
    return [p['project_id'] for p in projects]


def get_user_accessible_workshops(user_id, system_auth):
    """
    获取用户可访问的车间列表
    
    Args:
        user_id: 用户ID
        system_auth: 系统权限
    
    Returns:
        车间组ID列表，如果是管理员返回None（表示所有车间）
    """
    if system_auth == 'admin':
        return None  # 管理员可访问所有车间
    
    workshops = execute_query(
        "SELECT workshop_group FROM workshop_members WHERE user_id = %s",
        (user_id,),
        fetch_all=True
    )
    return [w['workshop_group'] for w in workshops]
