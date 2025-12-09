"""
项目管理API
"""
from flask import Blueprint, request, g
from database import execute_query, execute_update, get_db_cursor
from utils.response import success_response, error_response, paginate_response
from utils.validators import validate_json, get_pagination_params
from middleware.auth import (
    jwt_required_custom, 
    admin_required,
    project_permission_required,
    get_user_accessible_projects
)

projects_bp = Blueprint('projects', __name__, url_prefix='/api/projects')


@projects_bp.route('', methods=['GET'])
@jwt_required_custom
def get_projects():
    """
    获取项目列表
    
    管理员可查看所有项目，普通用户只能查看自己参与的项目
    
    Query Parameters:
        - page: 页码（默认1）
        - page_size: 每页数量（默认20）
        - keyword: 搜索关键词
        - status: 项目状态筛选（active/completed/cancelled）
    """
    page, page_size, offset = get_pagination_params()
    keyword = request.args.get('keyword', '')
    status = request.args.get('status')
    
    current_user = g.current_user
    accessible_projects = get_user_accessible_projects(
        g.current_user_id,
        current_user['system_authorization']
    )
    
    # 构建查询条件
    conditions = []
    params = []
    
    if accessible_projects is not None:
        if not accessible_projects:
            return paginate_response([], 0, page, page_size)
        placeholders = ','.join(['%s'] * len(accessible_projects))
        conditions.append(f"p.project_id IN ({placeholders})")
        params.extend(accessible_projects)
    
    if keyword:
        conditions.append("(p.project_id LIKE %s OR p.project_name LIKE %s)")
        params.extend([f'%{keyword}%', f'%{keyword}%'])
    
    if status:
        conditions.append("p.status = %s")
        params.append(status)
    
    where_clause = " AND ".join(conditions) if conditions else "1=1"
    
    # 查询总数
    count_sql = f"SELECT COUNT(*) as total FROM projects p WHERE {where_clause}"
    total = execute_query(count_sql, params[:], fetch_one=True)['total']
    
    # 查询数据
    query_sql = f"""
        SELECT p.project_id, p.project_name, p.status, p.start_date, p.end_date,
               p.description, p.created_by, p.created_at, p.updated_at,
               u.name as created_by_name,
               (SELECT COUNT(*) FROM project_members WHERE project_id = p.project_id) as member_count,
               (SELECT COUNT(*) FROM project_materials WHERE project_id = p.project_id) as material_count,
               (SELECT COUNT(*) FROM project_products WHERE project_id = p.project_id) as product_count
        FROM projects p
        LEFT JOIN users u ON p.created_by = u.user_id
        WHERE {where_clause}
        ORDER BY p.created_at DESC
        LIMIT %s OFFSET %s
    """
    params.extend([page_size, offset])
    projects = execute_query(query_sql, params, fetch_all=True)
    
    return paginate_response(projects, total, page, page_size)


@projects_bp.route('/<project_id>', methods=['GET'])
@project_permission_required('viewer')
def get_project(project_id):
    """
    获取项目详情
    
    需要项目viewer或以上权限
    """
    project = execute_query(
        """
        SELECT p.project_id, p.project_name, p.status, p.start_date, p.end_date,
               p.description, p.created_by, p.created_at, p.updated_at,
               u.name as created_by_name
        FROM projects p
        LEFT JOIN users u ON p.created_by = u.user_id
        WHERE p.project_id = %s
        """,
        (project_id,),
        fetch_one=True
    )
    
    if not project:
        return error_response("项目不存在", 404)
    
    # 获取项目成员
    members = execute_query(
        """
        SELECT pm.user_id, u.name, pm.role, pm.permissions, pm.created_at
        FROM project_members pm
        JOIN users u ON pm.user_id = u.user_id
        WHERE pm.project_id = %s
        ORDER BY pm.role DESC, pm.created_at
        """,
        (project_id,),
        fetch_all=True
    )
    
    # 获取项目物料统计
    material_stats = execute_query(
        """
        SELECT 
            COUNT(*) as total_items,
            SUM(quantity) as total_quantity,
            COUNT(DISTINCT workshop_group) as workshop_count
        FROM project_materials
        WHERE project_id = %s
        """,
        (project_id,),
        fetch_one=True
    )
    
    # 获取项目成品统计
    product_stats = execute_query(
        """
        SELECT 
            COUNT(*) as total_items,
            SUM(quantity) as total_quantity
        FROM project_products
        WHERE project_id = %s
        """,
        (project_id,),
        fetch_one=True
    )
    
    project['members'] = members
    project['material_stats'] = material_stats
    project['product_stats'] = product_stats
    
    return success_response(project)


@projects_bp.route('', methods=['POST'])
@jwt_required_custom
@validate_json('project_id', 'project_name')
def create_project():
    """
    创建项目
    
    Request Body:
        - project_id: 项目ID（合同编号）
        - project_name: 项目名称
        - status: 项目状态（可选，默认active）
        - start_date: 开始日期（可选，格式YYYY-MM-DD）
        - end_date: 结束日期（可选，格式YYYY-MM-DD）
        - description: 项目描述（可选）
    """
    data = request.get_json()
    project_id = data['project_id']
    project_name = data['project_name']
    status = data.get('status', 'active')
    start_date = data.get('start_date')
    end_date = data.get('end_date')
    description = data.get('description')
    
    # 检查项目ID是否已存在
    existing = execute_query(
        "SELECT project_id FROM projects WHERE project_id = %s",
        (project_id,),
        fetch_one=True
    )
    
    if existing:
        return error_response("项目ID已存在", 400)
    
    # 验证状态
    if status not in ('active', 'completed', 'cancelled'):
        return error_response("无效的项目状态", 400)
    
    # 创建项目（触发器会自动添加创建者为项目管理员）
    execute_update(
        """
        INSERT INTO projects (project_id, project_name, status, start_date, end_date, description, created_by)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (project_id, project_name, status, start_date, end_date, description, g.current_user_id)
    )
    
    return success_response({
        'project_id': project_id,
        'project_name': project_name,
        'status': status,
        'created_by': g.current_user_id
    }, "项目创建成功", 201)


@projects_bp.route('/<project_id>', methods=['PUT'])
@project_permission_required('manager')
def update_project(project_id):
    """
    更新项目信息
    
    需要项目manager权限
    
    Request Body:
        - project_name: 项目名称（可选）
        - status: 项目状态（可选）
        - start_date: 开始日期（可选）
        - end_date: 结束日期（可选）
        - description: 项目描述（可选）
    """
    data = request.get_json() or {}
    
    # 检查项目是否存在
    existing = execute_query(
        "SELECT project_id FROM projects WHERE project_id = %s",
        (project_id,),
        fetch_one=True
    )
    
    if not existing:
        return error_response("项目不存在", 404)
    
    # 构建更新字段
    updates = []
    params = []
    
    if 'project_name' in data:
        updates.append("project_name = %s")
        params.append(data['project_name'])
    
    if 'status' in data:
        if data['status'] not in ('active', 'completed', 'cancelled'):
            return error_response("无效的项目状态", 400)
        updates.append("status = %s")
        params.append(data['status'])
    
    if 'start_date' in data:
        updates.append("start_date = %s")
        params.append(data['start_date'])
    
    if 'end_date' in data:
        updates.append("end_date = %s")
        params.append(data['end_date'])
    
    if 'description' in data:
        updates.append("description = %s")
        params.append(data['description'])
    
    if not updates:
        return error_response("没有需要更新的字段", 400)
    
    # 执行更新
    params.append(project_id)
    execute_update(
        f"UPDATE projects SET {', '.join(updates)} WHERE project_id = %s",
        params
    )
    
    return success_response(message="项目更新成功")


@projects_bp.route('/<project_id>', methods=['DELETE'])
@project_permission_required('manager')
def delete_project(project_id):
    """
    删除项目
    
    需要项目manager权限
    注意：删除项目会同时删除所有关联的物料、成品和成员，并更新物料总表
    """
    # 检查项目是否存在
    existing = execute_query(
        "SELECT project_id FROM projects WHERE project_id = %s",
        (project_id,),
        fetch_one=True
    )
    
    if not existing:
        return error_response("项目不存在", 404)
    
    # 使用存储过程删除项目（会自动更新物料总表）
    with get_db_cursor(commit=True) as cursor:
        cursor.callproc('sp_delete_project', [project_id])
    
    return success_response(message="项目删除成功")


# ==================== 项目成员管理 ====================

@projects_bp.route('/<project_id>/members', methods=['GET'])
@project_permission_required('viewer')
def get_project_members(project_id):
    """
    获取项目成员列表
    
    需要项目viewer权限
    """
    members = execute_query(
        """
        SELECT pm.project_id, pm.user_id, u.name, pm.role, pm.permissions, pm.created_at
        FROM project_members pm
        JOIN users u ON pm.user_id = u.user_id
        WHERE pm.project_id = %s
        ORDER BY pm.role DESC, pm.created_at
        """,
        (project_id,),
        fetch_all=True
    )
    
    return success_response(members)


@projects_bp.route('/<project_id>/members', methods=['POST'])
@project_permission_required('manager')
@validate_json('user_id')
def add_project_member(project_id):
    """
    添加项目成员
    
    需要项目manager权限
    
    Request Body:
        - user_id: 用户ID
        - role: 角色（可选，默认member）
        - permissions: 权限配置（可选，JSON格式）
    """
    data = request.get_json()
    user_id = data['user_id']
    role = data.get('role', 'member')
    permissions = data.get('permissions')
    
    # 验证角色
    if role not in ('manager', 'member', 'viewer'):
        return error_response("无效的角色", 400)
    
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
        "SELECT project_id FROM project_members WHERE project_id = %s AND user_id = %s",
        (project_id, user_id),
        fetch_one=True
    )
    
    if existing:
        return error_response("该用户已是项目成员", 400)
    
    # 添加成员
    import json
    permissions_str = json.dumps(permissions) if permissions else None
    execute_update(
        "INSERT INTO project_members (project_id, user_id, role, permissions) VALUES (%s, %s, %s, %s)",
        (project_id, user_id, role, permissions_str)
    )
    
    return success_response({
        'project_id': project_id,
        'user_id': user_id,
        'name': user['name'],
        'role': role
    }, "成员添加成功", 201)


@projects_bp.route('/<project_id>/members/<user_id>', methods=['PUT'])
@project_permission_required('manager')
@validate_json('role')
def update_project_member(project_id, user_id):
    """
    更新项目成员角色
    
    需要项目manager权限
    
    Request Body:
        - role: 新角色
        - permissions: 权限配置（可选）
    """
    data = request.get_json()
    role = data['role']
    permissions = data.get('permissions')
    
    # 验证角色
    if role not in ('manager', 'member', 'viewer'):
        return error_response("无效的角色", 400)
    
    # 检查成员是否存在
    existing = execute_query(
        "SELECT project_id FROM project_members WHERE project_id = %s AND user_id = %s",
        (project_id, user_id),
        fetch_one=True
    )
    
    if not existing:
        return error_response("该用户不是项目成员", 404)
    
    # 更新角色
    import json
    if permissions is not None:
        permissions_str = json.dumps(permissions) if permissions else None
        execute_update(
            "UPDATE project_members SET role = %s, permissions = %s WHERE project_id = %s AND user_id = %s",
            (role, permissions_str, project_id, user_id)
        )
    else:
        execute_update(
            "UPDATE project_members SET role = %s WHERE project_id = %s AND user_id = %s",
            (role, project_id, user_id)
        )
    
    return success_response(message="成员角色更新成功")


@projects_bp.route('/<project_id>/members/<user_id>', methods=['DELETE'])
@project_permission_required('manager')
def remove_project_member(project_id, user_id):
    """
    移除项目成员
    
    需要项目manager权限
    注意：不能移除项目创建者
    """
    # 检查是否是项目创建者
    project = execute_query(
        "SELECT created_by FROM projects WHERE project_id = %s",
        (project_id,),
        fetch_one=True
    )
    
    if project and project['created_by'] == user_id:
        return error_response("不能移除项目创建者", 400)
    
    # 检查成员是否存在
    existing = execute_query(
        "SELECT project_id FROM project_members WHERE project_id = %s AND user_id = %s",
        (project_id, user_id),
        fetch_one=True
    )
    
    if not existing:
        return error_response("该用户不是项目成员", 404)
    
    # 移除成员
    execute_update(
        "DELETE FROM project_members WHERE project_id = %s AND user_id = %s",
        (project_id, user_id)
    )
    
    return success_response(message="成员移除成功")
