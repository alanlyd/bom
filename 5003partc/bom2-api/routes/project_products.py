"""
项目成品管理API
"""
from flask import Blueprint, request, g
from database import execute_query, execute_update
from utils.response import success_response, error_response, paginate_response
from utils.validators import validate_json, get_pagination_params
from middleware.auth import (
    jwt_required_custom,
    project_permission_required,
    get_user_accessible_projects
)

project_products_bp = Blueprint('project_products', __name__, url_prefix='/api/project-products')


@project_products_bp.route('', methods=['GET'])
@jwt_required_custom
def get_project_products():
    """
    获取项目成品列表
    
    Query Parameters:
        - page: 页码（默认1）
        - page_size: 每页数量（默认20）
        - project_id: 项目ID（管理员可不填）
        - keyword: 搜索关键词
    """
    page, page_size, offset = get_pagination_params()
    project_id = request.args.get('project_id')
    keyword = request.args.get('keyword', '')
    
    current_user = g.current_user
    accessible_projects = get_user_accessible_projects(
        g.current_user_id,
        current_user['system_authorization']
    )
    
    # 构建查询条件
    conditions = []
    params = []
    
    if accessible_projects is not None:
        if project_id:
            if project_id not in accessible_projects:
                return error_response("无权查看该项目", 403)
            conditions.append("pp.project_id = %s")
            params.append(project_id)
        else:
            if not accessible_projects:
                return paginate_response([], 0, page, page_size)
            placeholders = ','.join(['%s'] * len(accessible_projects))
            conditions.append(f"pp.project_id IN ({placeholders})")
            params.extend(accessible_projects)
    elif project_id:
        conditions.append("pp.project_id = %s")
        params.append(project_id)
    
    if keyword:
        conditions.append("(pp.product_code LIKE %s OR pp.name LIKE %s)")
        params.extend([f'%{keyword}%', f'%{keyword}%'])
    
    where_clause = " AND ".join(conditions) if conditions else "1=1"
    
    # 查询总数
    count_sql = f"SELECT COUNT(*) as total FROM project_products pp WHERE {where_clause}"
    total = execute_query(count_sql, params[:], fetch_one=True)['total']
    
    # 查询数据
    query_sql = f"""
        SELECT pp.product_code, pp.project_id, pp.name, pp.specification,
               pp.unit, pp.quantity, pp.notes, pp.created_at, pp.updated_at,
               p.project_name
        FROM project_products pp
        LEFT JOIN projects p ON pp.project_id = p.project_id
        WHERE {where_clause}
        ORDER BY pp.project_id, pp.product_code
        LIMIT %s OFFSET %s
    """
    params.extend([page_size, offset])
    products = execute_query(query_sql, params, fetch_all=True)
    
    return paginate_response(products, total, page, page_size)


@project_products_bp.route('/<project_id>/<product_code>', methods=['GET'])
@project_permission_required('viewer')
def get_project_product(project_id, product_code):
    """
    获取项目成品详情
    """
    product = execute_query(
        """
        SELECT pp.product_code, pp.project_id, pp.name, pp.specification,
               pp.unit, pp.quantity, pp.notes, pp.created_at, pp.updated_at,
               p.project_name
        FROM project_products pp
        LEFT JOIN projects p ON pp.project_id = p.project_id
        WHERE pp.project_id = %s AND pp.product_code = %s
        """,
        (project_id, product_code),
        fetch_one=True
    )
    
    if not product:
        return error_response("项目成品不存在", 404)
    
    return success_response(product)


@project_products_bp.route('', methods=['POST'])
@jwt_required_custom
@validate_json('product_code', 'project_id', 'name')
def create_project_product():
    """
    创建项目成品
    
    需要项目member或以上权限
    
    Request Body:
        - product_code: 产品物料编码
        - project_id: 项目ID
        - name: 产品名称
        - specification: 规格（可选）
        - unit: 单位（可选）
        - quantity: 数量（可选，默认0）
        - notes: 备注（可选）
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
            return error_response("viewer角色无法添加成品", 403)
    
    # 检查项目是否存在
    project = execute_query(
        "SELECT project_id FROM projects WHERE project_id = %s",
        (project_id,),
        fetch_one=True
    )
    if not project:
        return error_response("项目不存在", 404)
    
    product_code = data['product_code']
    name = data['name']
    specification = data.get('specification')
    unit = data.get('unit')
    quantity = data.get('quantity', 0)
    notes = data.get('notes')
    
    # 检查是否已存在
    existing = execute_query(
        "SELECT product_code FROM project_products WHERE project_id = %s AND product_code = %s",
        (project_id, product_code),
        fetch_one=True
    )
    
    if existing:
        return error_response("该项目中已存在相同编码的成品", 400)
    
    # 创建项目成品
    execute_update(
        """
        INSERT INTO project_products (product_code, project_id, name, specification, unit, quantity, notes)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (product_code, project_id, name, specification, unit, quantity, notes)
    )
    
    return success_response({
        'product_code': product_code,
        'project_id': project_id,
        'name': name
    }, "项目成品创建成功", 201)


@project_products_bp.route('/<project_id>/<product_code>', methods=['PUT'])
@project_permission_required('member')
def update_project_product(project_id, product_code):
    """
    更新项目成品
    
    需要项目member或以上权限
    
    Request Body:
        - name: 产品名称（可选）
        - specification: 规格（可选）
        - unit: 单位（可选）
        - quantity: 数量（可选）
        - notes: 备注（可选）
    """
    data = request.get_json() or {}
    
    # 检查成品是否存在
    existing = execute_query(
        "SELECT product_code FROM project_products WHERE project_id = %s AND product_code = %s",
        (project_id, product_code),
        fetch_one=True
    )
    
    if not existing:
        return error_response("项目成品不存在", 404)
    
    # 构建更新字段
    updates = []
    params = []
    
    for field in ['name', 'specification', 'unit', 'quantity', 'notes']:
        if field in data:
            updates.append(f"{field} = %s")
            params.append(data[field])
    
    if not updates:
        return error_response("没有需要更新的字段", 400)
    
    # 执行更新
    params.extend([project_id, product_code])
    execute_update(
        f"UPDATE project_products SET {', '.join(updates)} WHERE project_id = %s AND product_code = %s",
        params
    )
    
    return success_response(message="项目成品更新成功")


@project_products_bp.route('/<project_id>/<product_code>', methods=['DELETE'])
@project_permission_required('member')
def delete_project_product(project_id, product_code):
    """
    删除项目成品
    
    需要项目member或以上权限
    """
    # 检查成品是否存在
    existing = execute_query(
        "SELECT product_code FROM project_products WHERE project_id = %s AND product_code = %s",
        (project_id, product_code),
        fetch_one=True
    )
    
    if not existing:
        return error_response("项目成品不存在", 404)
    
    # 删除成品
    execute_update(
        "DELETE FROM project_products WHERE project_id = %s AND product_code = %s",
        (project_id, product_code)
    )
    
    return success_response(message="项目成品删除成功")
