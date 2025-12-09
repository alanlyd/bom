"""
认证相关API
"""
from flask import Blueprint, request, g
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt_identity
)
from werkzeug.security import generate_password_hash, check_password_hash
from database import execute_query, execute_update
from utils.response import success_response, error_response
from utils.validators import validate_json
from middleware.auth import jwt_required_custom

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')


@auth_bp.route('/login', methods=['POST'])
@validate_json('user_id', 'password')
def login():
    """
    用户登录
    
    Request Body:
        - user_id: 用户ID
        - password: 密码
    
    Returns:
        - access_token: 访问令牌
        - refresh_token: 刷新令牌
        - user: 用户信息
    """
    data = request.get_json()
    user_id = data['user_id']
    password = data['password']

    # 查询用户
    user = execute_query(
        """
        SELECT user_id, name, password, info, system_authorization, is_active 
        FROM users WHERE user_id = %s
        """,
        (user_id,),
        fetch_one=True
    )

    if not user:
        return error_response("用户名或密码错误", 401)

    if not user.get('is_active'):
        return error_response("用户已被禁用", 403)

    # 验证密码
    if user['password'] != password:
        return error_response("用户名或密码错误", 401)

    # 生成令牌
    access_token = create_access_token(
        identity=user_id,
        additional_claims={
            'name': user['name'],
            'system_authorization': user['system_authorization']
        }
    )
    refresh_token = create_refresh_token(identity=user_id)

    # 返回用户信息（不包含密码）
    user_info = {
        'user_id': user['user_id'],
        'name': user['name'],
        'info': user['info'],
        'system_authorization': user['system_authorization']
    }

    return success_response({
        'access_token': access_token,
        'refresh_token': refresh_token,
        'user': user_info
    }, "登录成功")


@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """
    刷新访问令牌
    
    Headers:
        - Authorization: Bearer <refresh_token>
    
    Returns:
        - access_token: 新的访问令牌
    """
    user_id = get_jwt_identity()

    # 查询用户信息
    user = execute_query(
        "SELECT name, system_authorization, is_active FROM users WHERE user_id = %s",
        (user_id,),
        fetch_one=True
    )

    if not user or not user.get('is_active'):
        return error_response("用户不存在或已被禁用", 401)

    access_token = create_access_token(
        identity=user_id,
        additional_claims={
            'name': user['name'],
            'system_authorization': user['system_authorization']
        }
    )

    return success_response({
        'access_token': access_token
    }, "令牌刷新成功")


@auth_bp.route('/me', methods=['GET'])
@jwt_required_custom
def get_current_user():
    """
    获取当前登录用户信息
    
    Returns:
        - user: 用户信息
        - projects: 用户参与的项目
        - workshops: 用户所属的车间
    """
    user_id = g.current_user_id

    # 获取用户详细信息
    user = execute_query(
        """
        SELECT user_id, name, info, system_authorization, created_at, updated_at 
        FROM users WHERE user_id = %s
        """,
        (user_id,),
        fetch_one=True
    )

    # 获取用户参与的项目
    projects = execute_query(
        """
        SELECT p.project_id, p.project_name, p.status, pm.role
        FROM project_members pm
        JOIN projects p ON pm.project_id = p.project_id
        WHERE pm.user_id = %s
        ORDER BY p.created_at DESC
        """,
        (user_id,),
        fetch_all=True
    )

    # 获取用户所属的车间
    workshops = execute_query(
        """
        SELECT w.workshop_group, w.workshop_name, wm.role
        FROM workshop_members wm
        JOIN workshops w ON wm.workshop_group = w.workshop_group
        WHERE wm.user_id = %s
        ORDER BY w.workshop_group
        """,
        (user_id,),
        fetch_all=True
    )

    return success_response({
        'user': user,
        'projects': projects,
        'workshops': workshops
    })


@auth_bp.route('/change-password', methods=['POST'])
@jwt_required_custom
@validate_json('old_password', 'new_password')
def change_password():
    """
    修改密码
    
    Request Body:
        - old_password: 旧密码
        - new_password: 新密码
    """
    data = request.get_json()
    user_id = g.current_user_id
    old_password = data['old_password']
    new_password = data['new_password']

    # 验证新密码长度
    if len(new_password) < 6:
        return error_response("新密码长度不能少于6位", 400)

    # 查询当前密码
    user = execute_query(
        "SELECT password FROM users WHERE user_id = %s",
        (user_id,),
        fetch_one=True
    )

    if not check_password_hash(user['password'], old_password):
        return error_response("旧密码错误", 400)

    # 更新密码
    new_password_hash = generate_password_hash(new_password)
    execute_update(
        "UPDATE users SET password = %s WHERE user_id = %s",
        (new_password_hash, user_id)
    )

    return success_response(message="密码修改成功")
