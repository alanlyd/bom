"""
用户管理API
"""
from flask import Blueprint, request, g
from werkzeug.security import generate_password_hash
from database import execute_query, execute_update
from utils.response import success_response, error_response, paginate_response
from utils.validators import validate_json, get_pagination_params
from middleware.auth import jwt_required_custom, admin_required

users_bp = Blueprint('users', __name__, url_prefix='/api/users')


@users_bp.route('', methods=['GET'])
@admin_required
def get_users():
    """
    获取用户列表（仅管理员）
    
    Query Parameters:
        - page: 页码（默认1）
        - page_size: 每页数量（默认20，最大100）
        - keyword: 搜索关键词（用户ID或姓名）
        - system_authorization: 筛选系统权限
        - is_active: 筛选激活状态
    """
    page, page_size, offset = get_pagination_params()
    keyword = request.args.get('keyword', '')
    system_auth = request.args.get('system_authorization')
    is_active = request.args.get('is_active')
    
    # 构建查询条件
    conditions = []
    params = []
    
    if keyword:
        conditions.append("(user_id LIKE %s OR name LIKE %s)")
        params.extend([f'%{keyword}%', f'%{keyword}%'])
    
    if system_auth:
        conditions.append("system_authorization = %s")
        params.append(system_auth)
    
    if is_active is not None:
        conditions.append("is_active = %s")
        params.append(is_active == 'true' or is_active == '1')
    
    where_clause = " AND ".join(conditions) if conditions else "1=1"
    
    # 查询总数
    count_sql = f"SELECT COUNT(*) as total FROM users WHERE {where_clause}"
    total = execute_query(count_sql, params, fetch_one=True)['total']
    
    # 查询数据
    query_sql = f"""
        SELECT user_id, name, info, system_authorization, is_active, created_at, updated_at
        FROM users
        WHERE {where_clause}
        ORDER BY created_at DESC
        LIMIT %s OFFSET %s
    """
    params.extend([page_size, offset])
    users = execute_query(query_sql, params, fetch_all=True)
    
    return paginate_response(users, total, page, page_size)


@users_bp.route('/<user_id>', methods=['GET'])
@jwt_required_custom
def get_user(user_id):
    """
    获取用户详情
    
    管理员可查看所有用户，普通用户只能查看自己
    """
    current_user = g.current_user
    
    # 非管理员只能查看自己
    if current_user['system_authorization'] != 'admin' and current_user['user_id'] != user_id:
        return error_response("无权查看其他用户信息", 403)
    
    user = execute_query(
        """
        SELECT user_id, name, info, system_authorization, is_active, created_at, updated_at
        FROM users WHERE user_id = %s
        """,
        (user_id,),
        fetch_one=True
    )
    
    if not user:
        return error_response("用户不存在", 404)
    
    # 获取用户参与的项目数量
    project_count = execute_query(
        "SELECT COUNT(*) as count FROM project_members WHERE user_id = %s",
        (user_id,),
        fetch_one=True
    )['count']
    
    # 获取用户所属的车间数量
    workshop_count = execute_query(
        "SELECT COUNT(*) as count FROM workshop_members WHERE user_id = %s",
        (user_id,),
        fetch_one=True
    )['count']
    
    user['project_count'] = project_count
    user['workshop_count'] = workshop_count
    
    return success_response(user)


@users_bp.route('', methods=['POST'])
@admin_required
@validate_json('user_id', 'name', 'password')
def create_user():
    """
    创建用户（仅管理员）
    
    Request Body:
        - user_id: 用户ID
        - name: 用户姓名
        - password: 密码
        - info: 用户信息（可选）
        - system_authorization: 系统权限（可选，默认user）
    """
    data = request.get_json()
    user_id = data['user_id']
    name = data['name']
    password = data['password']
    info = data.get('info')
    system_auth = data.get('system_authorization', 'user')
    
    # 检查用户ID是否已存在
    existing = execute_query(
        "SELECT user_id FROM users WHERE user_id = %s",
        (user_id,),
        fetch_one=True
    )
    
    if existing:
        return error_response("用户ID已存在", 400)
    
    # 验证密码长度
    if len(password) < 6:
        return error_response("密码长度不能少于6位", 400)
    
    # 验证系统权限
    if system_auth not in ('admin', 'user'):
        return error_response("无效的系统权限", 400)
    
    # 创建用户
    password_hash = generate_password_hash(password)
    execute_update(
        """
        INSERT INTO users (user_id, name, password, info, system_authorization)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (user_id, name, password_hash, info, system_auth)
    )
    
    return success_response({
        'user_id': user_id,
        'name': name,
        'system_authorization': system_auth
    }, "用户创建成功", 201)


@users_bp.route('/<user_id>', methods=['PUT'])
@admin_required
@validate_json()
def update_user(user_id):
    """
    更新用户信息（仅管理员）
    
    Request Body:
        - name: 用户姓名（可选）
        - info: 用户信息（可选）
        - system_authorization: 系统权限（可选）
        - is_active: 是否激活（可选）
    """
    data = request.get_json()
    
    # 检查用户是否存在
    existing = execute_query(
        "SELECT user_id FROM users WHERE user_id = %s",
        (user_id,),
        fetch_one=True
    )
    
    if not existing:
        return error_response("用户不存在", 404)
    
    # 构建更新字段
    updates = []
    params = []
    
    if 'name' in data:
        updates.append("name = %s")
        params.append(data['name'])
    
    if 'info' in data:
        updates.append("info = %s")
        params.append(data['info'])
    
    if 'system_authorization' in data:
        if data['system_authorization'] not in ('admin', 'user'):
            return error_response("无效的系统权限", 400)
        updates.append("system_authorization = %s")
        params.append(data['system_authorization'])
    
    if 'is_active' in data:
        updates.append("is_active = %s")
        params.append(data['is_active'])
    
    if not updates:
        return error_response("没有需要更新的字段", 400)
    
    # 执行更新
    params.append(user_id)
    execute_update(
        f"UPDATE users SET {', '.join(updates)} WHERE user_id = %s",
        params
    )
    
    return success_response(message="用户更新成功")


@users_bp.route('/<user_id>', methods=['DELETE'])
@admin_required
def delete_user(user_id):
    """
    删除用户（仅管理员）
    
    注意：删除用户会同时删除其在项目和车间中的成员关系
    """
    # 不能删除自己
    if g.current_user_id == user_id:
        return error_response("不能删除自己", 400)
    
    # 检查用户是否存在
    existing = execute_query(
        "SELECT user_id FROM users WHERE user_id = %s",
        (user_id,),
        fetch_one=True
    )
    
    if not existing:
        return error_response("用户不存在", 404)
    
    # 检查用户是否是项目创建者
    project_count = execute_query(
        "SELECT COUNT(*) as count FROM projects WHERE created_by = %s",
        (user_id,),
        fetch_one=True
    )['count']
    
    if project_count > 0:
        return error_response(f"该用户创建了{project_count}个项目，无法删除", 400)
    
    # 删除用户（级联删除会自动处理project_members和workshop_members）
    execute_update("DELETE FROM users WHERE user_id = %s", (user_id,))
    
    return success_response(message="用户删除成功")


@users_bp.route('/<user_id>/reset-password', methods=['POST'])
@admin_required
@validate_json('new_password')
def reset_password(user_id):
    """
    重置用户密码（仅管理员）
    
    Request Body:
        - new_password: 新密码
    """
    data = request.get_json()
    new_password = data['new_password']
    
    # 检查用户是否存在
    existing = execute_query(
        "SELECT user_id FROM users WHERE user_id = %s",
        (user_id,),
        fetch_one=True
    )
    
    if not existing:
        return error_response("用户不存在", 404)
    
    # 验证密码长度
    if len(new_password) < 6:
        return error_response("密码长度不能少于6位", 400)
    
    # 更新密码
    password_hash = generate_password_hash(new_password)
    execute_update(
        "UPDATE users SET password = %s WHERE user_id = %s",
        (password_hash, user_id)
    )
    
    return success_response(message="密码重置成功")
