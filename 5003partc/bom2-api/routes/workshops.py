"""
车间管理API
"""
from flask import Blueprint, request, g
from database import execute_query, execute_update
from utils.response import success_response, error_response, paginate_response
from utils.validators import validate_json, get_pagination_params
from middleware.auth import (
    jwt_required_custom, 
    admin_required,
    workshop_permission_required,
    get_user_accessible_workshops
)

workshops_bp = Blueprint('workshops', __name__, url_prefix='/api/workshops')


@workshops_bp.route('', methods=['GET'])
@jwt_required_custom
def get_workshops():
    """
    获取车间列表
    
    管理员可查看所有车间，普通用户只能查看自己所属的车间
    
    Query Parameters:
        - page: 页码（默认1）
        - page_size: 每页数量（默认20）
        - keyword: 搜索关键词
    """
    page, page_size, offset = get_pagination_params()
    keyword = request.args.get('keyword', '')
    
    current_user = g.current_user
    accessible_workshops = get_user_accessible_workshops(
        g.current_user_id, 
        current_user['system_authorization']
    )
    
    # 构建查询条件
    conditions = []
    params = []
    
    if accessible_workshops is not None:
        if not accessible_workshops:
            return paginate_response([], 0, page, page_size)
        placeholders = ','.join(['%s'] * len(accessible_workshops))
        conditions.append(f"w.workshop_group IN ({placeholders})")
        params.extend(accessible_workshops)
    
    if keyword:
        conditions.append("(w.workshop_name LIKE %s OR w.description LIKE %s)")
        params.extend([f'%{keyword}%', f'%{keyword}%'])
    
    where_clause = " AND ".join(conditions) if conditions else "1=1"
    
    # 查询总数
    count_sql = f"SELECT COUNT(*) as total FROM workshops w WHERE {where_clause}"
    total = execute_query(count_sql, params[:], fetch_one=True)['total']
    
    # 查询数据
    query_sql = f"""
        SELECT w.workshop_group, w.workshop_name, w.manager, w.description,
               w.created_at, w.updated_at,
               u.name as manager_name,
               (SELECT COUNT(*) FROM workshop_members WHERE workshop_group = w.workshop_group) as member_count
        FROM workshops w
        LEFT JOIN users u ON w.manager = u.user_id
        WHERE {where_clause}
        ORDER BY w.workshop_group
        LIMIT %s OFFSET %s
    """
    params.extend([page_size, offset])
    workshops = execute_query(query_sql, params, fetch_all=True)
    
    return paginate_response(workshops, total, page, page_size)


@workshops_bp.route('/<int:workshop_group>', methods=['GET'])
@jwt_required_custom
def get_workshop(workshop_group):
    """
    获取车间详情
    """
    current_user = g.current_user
    accessible_workshops = get_user_accessible_workshops(
        g.current_user_id,
        current_user['system_authorization']
    )
    
    # 检查权限
    if accessible_workshops is not None and workshop_group not in accessible_workshops:
        return error_response("无权查看该车间", 403)
    
    workshop = execute_query(
        """
        SELECT w.workshop_group, w.workshop_name, w.manager, w.description,
               w.created_at, w.updated_at,
               u.name as manager_name
        FROM workshops w
        LEFT JOIN users u ON w.manager = u.user_id
        WHERE w.workshop_group = %s
        """,
        (workshop_group,),
        fetch_one=True
    )
    
    if not workshop:
        return error_response("车间不存在", 404)
    
    # 获取车间成员
    members = execute_query(
        """
        SELECT wm.user_id, u.name, wm.role, wm.created_at
        FROM workshop_members wm
        JOIN users u ON wm.user_id = u.user_id
        WHERE wm.workshop_group = %s
        ORDER BY wm.role DESC, wm.created_at
        """,
        (workshop_group,),
        fetch_all=True
    )
    
    workshop['members'] = members
    
    return success_response(workshop)


@workshops_bp.route('', methods=['POST'])
@admin_required
@validate_json('workshop_group', 'workshop_name')
def create_workshop():
    """
    创建车间（仅管理员）
    
    Request Body:
        - workshop_group: 车间组编号
        - workshop_name: 车间名称
        - manager: 车间管理员ID（可选）
        - description: 车间描述（可选）
    """
    data = request.get_json()
    workshop_group = data['workshop_group']
    workshop_name = data['workshop_name']
    manager = data.get('manager')
    description = data.get('description')
    
    # 检查车间组是否已存在
    existing = execute_query(
        "SELECT workshop_group FROM workshops WHERE workshop_group = %s",
        (workshop_group,),
        fetch_one=True
    )
    
    if existing:
        return error_response("车间组编号已存在", 400)
    
    # 如果指定了管理员，检查用户是否存在
    if manager:
        user = execute_query(
            "SELECT user_id FROM users WHERE user_id = %s",
            (manager,),
            fetch_one=True
        )
        if not user:
            return error_response("指定的管理员用户不存在", 400)
    
    # 创建车间
    execute_update(
        """
        INSERT INTO workshops (workshop_group, workshop_name, manager, description)
        VALUES (%s, %s, %s, %s)
        """,
        (workshop_group, workshop_name, manager, description)
    )
    
    # 如果指定了管理员，自动添加为车间成员
    if manager:
        execute_update(
            """
            INSERT INTO workshop_members (workshop_group, user_id, role)
            VALUES (%s, %s, 'manager')
            """,
            (workshop_group, manager)
        )
    
    return success_response({
        'workshop_group': workshop_group,
        'workshop_name': workshop_name
    }, "车间创建成功", 201)


@workshops_bp.route('/<int:workshop_group>', methods=['PUT'])
@admin_required
def update_workshop(workshop_group):
    """
    更新车间信息（仅管理员）
    
    Request Body:
        - workshop_name: 车间名称（可选）
        - manager: 车间管理员ID（可选）
        - description: 车间描述（可选）
    """
    data = request.get_json() or {}
    
    # 检查车间是否存在
    existing = execute_query(
        "SELECT workshop_group FROM workshops WHERE workshop_group = %s",
        (workshop_group,),
        fetch_one=True
    )
    
    if not existing:
        return error_response("车间不存在", 404)
    
    # 构建更新字段
    updates = []
    params = []
    
    if 'workshop_name' in data:
        updates.append("workshop_name = %s")
        params.append(data['workshop_name'])
    
    if 'manager' in data:
        if data['manager']:
            user = execute_query(
                "SELECT user_id FROM users WHERE user_id = %s",
                (data['manager'],),
                fetch_one=True
            )
            if not user:
                return error_response("指定的管理员用户不存在", 400)
        updates.append("manager = %s")
        params.append(data['manager'])
    
    if 'description' in data:
        updates.append("description = %s")
        params.append(data['description'])
    
    if not updates:
        return error_response("没有需要更新的字段", 400)
    
    # 执行更新
    params.append(workshop_group)
    execute_update(
        f"UPDATE workshops SET {', '.join(updates)} WHERE workshop_group = %s",
        params
    )
    
    return success_response(message="车间更新成功")


@workshops_bp.route('/<int:workshop_group>', methods=['DELETE'])
@admin_required
def delete_workshop(workshop_group):
    """
    删除车间（仅管理员）
    
    注意：如果有物料或项目物料关联到该车间，将无法删除
    """
    # 检查车间是否存在
    existing = execute_query(
        "SELECT workshop_group FROM workshops WHERE workshop_group = %s",
        (workshop_group,),
        fetch_one=True
    )
    
    if not existing:
        return error_response("车间不存在", 404)
    
    # 检查是否有物料关联
    material_count = execute_query(
        "SELECT COUNT(*) as count FROM materials WHERE workshop_group = %s",
        (workshop_group,),
        fetch_one=True
    )['count']
    
    if material_count > 0:
        return error_response(f"该车间有{material_count}个物料关联，无法删除", 400)
    
    # 检查是否有项目物料关联
    project_material_count = execute_query(
        "SELECT COUNT(*) as count FROM project_materials WHERE workshop_group = %s",
        (workshop_group,),
        fetch_one=True
    )['count']
    
    if project_material_count > 0:
        return error_response(f"该车间有{project_material_count}个项目物料关联，无法删除", 400)
    
    # 删除车间（级联删除会自动处理workshop_members）
    execute_update("DELETE FROM workshops WHERE workshop_group = %s", (workshop_group,))
    
    return success_response(message="车间删除成功")


# ==================== 车间成员管理 ====================

@workshops_bp.route('/<int:workshop_group>/members', methods=['GET'])
@jwt_required_custom
def get_workshop_members(workshop_group):
    """
    获取车间成员列表
    """
    current_user = g.current_user
    accessible_workshops = get_user_accessible_workshops(
        g.current_user_id,
        current_user['system_authorization']
    )
    
    # 检查权限
    if accessible_workshops is not None and workshop_group not in accessible_workshops:
        return error_response("无权查看该车间", 403)
    
    members = execute_query(
        """
        SELECT wm.workshop_group, wm.user_id, u.name, wm.role, wm.created_at
        FROM workshop_members wm
        JOIN users u ON wm.user_id = u.user_id
        WHERE wm.workshop_group = %s
        ORDER BY wm.role DESC, wm.created_at
        """,
        (workshop_group,),
        fetch_all=True
    )
    
    return success_response(members)


@workshops_bp.route('/<int:workshop_group>/members', methods=['POST'])
@admin_required
@validate_json('user_id')
def add_workshop_member(workshop_group):
    """
    添加车间成员（仅管理员）
    
    Request Body:
        - user_id: 用户ID
        - role: 角色（可选，默认viewer）
    """
    data = request.get_json()
    user_id = data['user_id']
    role = data.get('role', 'viewer')
    
    # 验证角色
    if role not in ('manager', 'member', 'viewer'):
        return error_response("无效的角色", 400)
    
    # 检查车间是否存在
    workshop = execute_query(
        "SELECT workshop_group FROM workshops WHERE workshop_group = %s",
        (workshop_group,),
        fetch_one=True
    )
    
    if not workshop:
        return error_response("车间不存在", 404)
    
    # 检查用户是否存在
    user = execute_query(
        "SELECT user_id, name FROM users WHERE user_id = %s",
        (user_id,),
        fetch_one=True
    )
    
    if not user:
        return error_response("用户不存在", 404)
    
    # 检查是否已经是成员
    existing = execute_query(
        "SELECT workshop_group FROM workshop_members WHERE workshop_group = %s AND user_id = %s",
        (workshop_group, user_id),
        fetch_one=True
    )
    
    if existing:
        return error_response("该用户已是车间成员", 400)
    
    # 添加成员
    execute_update(
        "INSERT INTO workshop_members (workshop_group, user_id, role) VALUES (%s, %s, %s)",
        (workshop_group, user_id, role)
    )
    
    return success_response({
        'workshop_group': workshop_group,
        'user_id': user_id,
        'name': user['name'],
        'role': role
    }, "成员添加成功", 201)


@workshops_bp.route('/<int:workshop_group>/members/<user_id>', methods=['PUT'])
@admin_required
@validate_json('role')
def update_workshop_member(workshop_group, user_id):
    """
    更新车间成员角色（仅管理员）
    
    Request Body:
        - role: 新角色
    """
    data = request.get_json()
    role = data['role']
    
    # 验证角色
    if role not in ('manager', 'member', 'viewer'):
        return error_response("无效的角色", 400)
    
    # 检查成员是否存在
    existing = execute_query(
        "SELECT workshop_group FROM workshop_members WHERE workshop_group = %s AND user_id = %s",
        (workshop_group, user_id),
        fetch_one=True
    )
    
    if not existing:
        return error_response("该用户不是车间成员", 404)
    
    # 更新角色
    execute_update(
        "UPDATE workshop_members SET role = %s WHERE workshop_group = %s AND user_id = %s",
        (role, workshop_group, user_id)
    )
    
    return success_response(message="成员角色更新成功")


@workshops_bp.route('/<int:workshop_group>/members/<user_id>', methods=['DELETE'])
@admin_required
def remove_workshop_member(workshop_group, user_id):
    """
    移除车间成员（仅管理员）
    """
    # 检查成员是否存在
    existing = execute_query(
        "SELECT workshop_group FROM workshop_members WHERE workshop_group = %s AND user_id = %s",
        (workshop_group, user_id),
        fetch_one=True
    )
    
    if not existing:
        return error_response("该用户不是车间成员", 404)
    
    # 移除成员
    execute_update(
        "DELETE FROM workshop_members WHERE workshop_group = %s AND user_id = %s",
        (workshop_group, user_id)
    )
    
    return success_response(message="成员移除成功")
