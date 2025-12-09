"""
项目物料（BOMItem）管理API
"""
from flask import Blueprint, request, g
from database import execute_query, execute_update, get_db_cursor
from utils.response import success_response, error_response, paginate_response
from utils.validators import validate_json, get_pagination_params
from middleware.auth import (
    jwt_required_custom,
    project_permission_required,
    get_user_accessible_projects
)

project_materials_bp = Blueprint('project_materials', __name__, url_prefix='/api/project-materials')


@project_materials_bp.route('', methods=['GET'])
@jwt_required_custom
def get_project_materials():
    """
    获取项目物料列表
    
    Query Parameters:
        - page: 页码（默认1）
        - page_size: 每页数量（默认20）
        - project_id: 项目ID（必填，管理员可不填查看所有）
        - workshop_group: 车间组筛选
        - keyword: 搜索关键词（物料编码或名称）
    """
    page, page_size, offset = get_pagination_params()
    project_id = request.args.get('project_id')
    workshop_group = request.args.get('workshop_group')
    keyword = request.args.get('keyword', '')
    
    current_user = g.current_user
    accessible_projects = get_user_accessible_projects(
        g.current_user_id,
        current_user['system_authorization']
    )
    
    # 构建查询条件
    conditions = []
    params = []
    
    # 非管理员必须指定项目ID或只能查看自己有权限的项目
    if accessible_projects is not None:
        if project_id:
            if project_id not in accessible_projects:
                return error_response("无权查看该项目", 403)
            conditions.append("pm.project_id = %s")
            params.append(project_id)
        else:
            if not accessible_projects:
                return paginate_response([], 0, page, page_size)
            placeholders = ','.join(['%s'] * len(accessible_projects))
            conditions.append(f"pm.project_id IN ({placeholders})")
            params.extend(accessible_projects)
    elif project_id:
        conditions.append("pm.project_id = %s")
        params.append(project_id)
    
    if workshop_group:
        conditions.append("pm.workshop_group = %s")
        params.append(workshop_group)
    
    if keyword:
        conditions.append("(pm.material_code LIKE %s OR pm.name LIKE %s)")
        params.extend([f'%{keyword}%', f'%{keyword}%'])
    
    where_clause = " AND ".join(conditions) if conditions else "1=1"
    
    # 查询总数
    count_sql = f"SELECT COUNT(*) as total FROM project_materials pm WHERE {where_clause}"
    total = execute_query(count_sql, params[:], fetch_one=True)['total']
    
    # 查询数据
    query_sql = f"""
        SELECT pm.project_material_id, pm.project_id, pm.material_code, pm.name,
               pm.specification, pm.unit, pm.quantity, pm.notes, pm.workshop_group,
               pm.created_at, pm.updated_at,
               w.workshop_name,
               p.project_name
        FROM project_materials pm
        LEFT JOIN workshops w ON pm.workshop_group = w.workshop_group
        LEFT JOIN projects p ON pm.project_id = p.project_id
        WHERE {where_clause}
        ORDER BY pm.project_id, pm.material_code, pm.name
        LIMIT %s OFFSET %s
    """
    params.extend([page_size, offset])
    materials = execute_query(query_sql, params, fetch_all=True)
    
    return paginate_response(materials, total, page, page_size)


@project_materials_bp.route('/<int:project_material_id>', methods=['GET'])
@jwt_required_custom
def get_project_material(project_material_id):
    """
    获取项目物料详情
    """
    material = execute_query(
        """
        SELECT pm.project_material_id, pm.project_id, pm.material_code, pm.name,
               pm.specification, pm.unit, pm.quantity, pm.notes, pm.workshop_group,
               pm.created_at, pm.updated_at,
               w.workshop_name,
               p.project_name
        FROM project_materials pm
        LEFT JOIN workshops w ON pm.workshop_group = w.workshop_group
        LEFT JOIN projects p ON pm.project_id = p.project_id
        WHERE pm.project_material_id = %s
        """,
        (project_material_id,),
        fetch_one=True
    )
    
    if not material:
        return error_response("项目物料不存在", 404)
    
    # 检查权限
    current_user = g.current_user
    accessible_projects = get_user_accessible_projects(
        g.current_user_id,
        current_user['system_authorization']
    )
    
    if accessible_projects is not None and material['project_id'] not in accessible_projects:
        return error_response("无权查看该项目物料", 403)
    
    return success_response(material)


@project_materials_bp.route('', methods=['POST'])
@jwt_required_custom
@validate_json('project_id', 'name', 'workshop_group', 'quantity')
def create_project_material():
    """
    创建项目物料
    
    需要项目member或以上权限
    
    Request Body:
        - project_id: 项目ID
        - material_code: 物料编码（可选）
        - name: 物料名称
        - specification: 规格（可选）
        - unit: 单位（可选）
        - quantity: 数量
        - notes: 备注（可选）
        - workshop_group: 车间组编号
    """
    data = request.get_json()
    project_id = data['project_id']
    
    # 检查项目权限
    current_user = g.current_user
    if current_user['system_authorization'] != 'admin':
        member = execute_query(
            "SELECT role FROM project_members WHERE project_id = %s AND user_id = %s",
            (project_id, g.current_user_id),
            fetch_one=True
        )
        if not member:
            return error_response("您不是该项目的成员", 403)
        if member['role'] == 'viewer':
            return error_response("viewer角色无法添加物料", 403)
    
    # 检查项目是否存在
    project = execute_query(
        "SELECT project_id FROM projects WHERE project_id = %s",
        (project_id,),
        fetch_one=True
    )
    if not project:
        return error_response("项目不存在", 404)
    
    # 检查车间是否存在
    workshop = execute_query(
        "SELECT workshop_group FROM workshops WHERE workshop_group = %s",
        (data['workshop_group'],),
        fetch_one=True
    )
    if not workshop:
        return error_response("车间不存在", 404)
    
    material_code = data.get('material_code')
    name = data['name']
    specification = data.get('specification')
    unit = data.get('unit')
    quantity = data['quantity']
    notes = data.get('notes')
    workshop_group = data['workshop_group']
    
    # 检查是否已存在相同物料
    existing = execute_query(
        """
        SELECT project_material_id FROM project_materials 
        WHERE project_id = %s AND material_code <=> %s AND name = %s AND specification <=> %s
        """,
        (project_id, material_code, name, specification),
        fetch_one=True
    )
    
    if existing:
        return error_response("该项目中已存在相同的物料", 400)
    
    # 创建项目物料（触发器会自动更新物料总表）
    affected, lastrowid = execute_update(
        """
        INSERT INTO project_materials 
        (project_id, material_code, name, specification, unit, quantity, notes, workshop_group)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (project_id, material_code, name, specification, unit, quantity, notes, workshop_group)
    )
    
    return success_response({
        'project_material_id': lastrowid,
        'project_id': project_id,
        'material_code': material_code,
        'name': name,
        'quantity': quantity
    }, "项目物料创建成功", 201)


@project_materials_bp.route('/<int:project_material_id>', methods=['PUT'])
@jwt_required_custom
def update_project_material(project_material_id):
    """
    更新项目物料
    
    需要项目member或以上权限
    
    Request Body:
        - material_code: 物料编码（可选）
        - name: 物料名称（可选）
        - specification: 规格（可选）
        - unit: 单位（可选）
        - quantity: 数量（可选）
        - notes: 备注（可选）
        - workshop_group: 车间组编号（可选）
    """
    data = request.get_json() or {}
    
    # 查询现有物料
    material = execute_query(
        "SELECT project_id, material_code, name, specification FROM project_materials WHERE project_material_id = %s",
        (project_material_id,),
        fetch_one=True
    )
    
    if not material:
        return error_response("项目物料不存在", 404)
    
    project_id = material['project_id']
    
    # 检查项目权限
    current_user = g.current_user
    if current_user['system_authorization'] != 'admin':
        member = execute_query(
            "SELECT role FROM project_members WHERE project_id = %s AND user_id = %s",
            (project_id, g.current_user_id),
            fetch_one=True
        )
        if not member:
            return error_response("您不是该项目的成员", 403)
        if member['role'] == 'viewer':
            return error_response("viewer角色无法修改物料", 403)
    
    # 如果更新车间组，检查车间是否存在
    if 'workshop_group' in data:
        workshop = execute_query(
            "SELECT workshop_group FROM workshops WHERE workshop_group = %s",
            (data['workshop_group'],),
            fetch_one=True
        )
        if not workshop:
            return error_response("车间不存在", 404)
    
    # 构建更新字段
    updates = []
    params = []
    
    for field in ['material_code', 'name', 'specification', 'unit', 'quantity', 'notes', 'workshop_group']:
        if field in data:
            updates.append(f"{field} = %s")
            params.append(data[field])
    
    if not updates:
        return error_response("没有需要更新的字段", 400)
    
    # 执行更新（触发器会自动更新物料总表）
    params.append(project_material_id)
    execute_update(
        f"UPDATE project_materials SET {', '.join(updates)} WHERE project_material_id = %s",
        params
    )
    
    return success_response(message="项目物料更新成功")


@project_materials_bp.route('/<int:project_material_id>', methods=['DELETE'])
@jwt_required_custom
def delete_project_material(project_material_id):
    """
    删除项目物料
    
    需要项目member或以上权限
    """
    # 查询现有物料
    material = execute_query(
        "SELECT project_id FROM project_materials WHERE project_material_id = %s",
        (project_material_id,),
        fetch_one=True
    )
    
    if not material:
        return error_response("项目物料不存在", 404)
    
    project_id = material['project_id']
    
    # 检查项目权限
    current_user = g.current_user
    if current_user['system_authorization'] != 'admin':
        member = execute_query(
            "SELECT role FROM project_members WHERE project_id = %s AND user_id = %s",
            (project_id, g.current_user_id),
            fetch_one=True
        )
        if not member:
            return error_response("您不是该项目的成员", 403)
        if member['role'] == 'viewer':
            return error_response("viewer角色无法删除物料", 403)
    
    # 删除物料（触发器会自动更新物料总表）
    execute_update(
        "DELETE FROM project_materials WHERE project_material_id = %s",
        (project_material_id,)
    )
    
    return success_response(message="项目物料删除成功")


@project_materials_bp.route('/batch', methods=['POST'])
@jwt_required_custom
@validate_json('project_id', 'materials')
def batch_create_project_materials():
    """
    批量创建项目物料
    
    需要项目member或以上权限
    
    Request Body:
        - project_id: 项目ID
        - materials: 物料列表，每项包含：
            - material_code: 物料编码（可选）
            - name: 物料名称
            - specification: 规格（可选）
            - unit: 单位（可选）
            - quantity: 数量
            - notes: 备注（可选）
            - workshop_group: 车间组编号
    """
    data = request.get_json()
    project_id = data['project_id']
    materials = data['materials']
    
    if not materials or not isinstance(materials, list):
        return error_response("materials必须是非空数组", 400)
    
    # 检查项目权限
    current_user = g.current_user
    if current_user['system_authorization'] != 'admin':
        member = execute_query(
            "SELECT role FROM project_members WHERE project_id = %s AND user_id = %s",
            (project_id, g.current_user_id),
            fetch_one=True
        )
        if not member:
            return error_response("您不是该项目的成员", 403)
        if member['role'] == 'viewer':
            return error_response("viewer角色无法添加物料", 403)
    
    # 检查项目是否存在
    project = execute_query(
        "SELECT project_id FROM projects WHERE project_id = %s",
        (project_id,),
        fetch_one=True
    )
    if not project:
        return error_response("项目不存在", 404)
    
    # 验证并插入物料
    success_count = 0
    errors = []
    
    with get_db_cursor(commit=True) as cursor:
        for idx, item in enumerate(materials):
            try:
                # 验证必填字段
                if 'name' not in item or 'workshop_group' not in item or 'quantity' not in item:
                    errors.append(f"第{idx+1}项缺少必填字段(name/workshop_group/quantity)")
                    continue
                
                cursor.execute(
                    """
                    INSERT INTO project_materials 
                    (project_id, material_code, name, specification, unit, quantity, notes, workshop_group)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE quantity = quantity + VALUES(quantity)
                    """,
                    (
                        project_id,
                        item.get('material_code'),
                        item['name'],
                        item.get('specification'),
                        item.get('unit'),
                        item['quantity'],
                        item.get('notes'),
                        item['workshop_group']
                    )
                )
                success_count += 1
            except Exception as e:
                errors.append(f"第{idx+1}项插入失败: {str(e)}")
    
    return success_response({
        'success_count': success_count,
        'error_count': len(errors),
        'errors': errors
    }, f"批量导入完成，成功{success_count}条，失败{len(errors)}条")


# ==================== 项目物料统计 ====================

@project_materials_bp.route('/stats/by-project/<project_id>', methods=['GET'])
@project_permission_required('viewer')
def get_project_material_stats(project_id):
    """
    获取项目物料统计
    
    按车间分组统计物料数量和种类
    """
    stats = execute_query(
        """
        SELECT 
            pm.workshop_group,
            w.workshop_name,
            COUNT(*) as item_count,
            SUM(pm.quantity) as total_quantity
        FROM project_materials pm
        LEFT JOIN workshops w ON pm.workshop_group = w.workshop_group
        WHERE pm.project_id = %s
        GROUP BY pm.workshop_group, w.workshop_name
        ORDER BY pm.workshop_group
        """,
        (project_id,),
        fetch_all=True
    )
    
    # 总计
    total = execute_query(
        """
        SELECT 
            COUNT(*) as item_count,
            SUM(quantity) as total_quantity
        FROM project_materials
        WHERE project_id = %s
        """,
        (project_id,),
        fetch_one=True
    )
    
    return success_response({
        'by_workshop': stats,
        'total': total
    })
