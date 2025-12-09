"""
物料总表查询API
"""
from flask import Blueprint, request, g
from database import execute_query, call_procedure
from utils.response import success_response, error_response, paginate_response
from utils.validators import get_pagination_params
from middleware.auth import (
    jwt_required_custom,
    get_user_accessible_workshops
)

materials_bp = Blueprint('materials', __name__, url_prefix='/api/materials')


@materials_bp.route('', methods=['GET'])
@jwt_required_custom
def get_materials():
    """
    获取物料总表列表
    
    Query Parameters:
        - page: 页码（默认1）
        - page_size: 每页数量（默认20）
        - workshop_group: 车间组筛选
        - keyword: 搜索关键词（物料编码或名称）
        - min_quantity: 最小数量筛选
        - max_quantity: 最大数量筛选
    """
    page, page_size, offset = get_pagination_params()
    workshop_group = request.args.get('workshop_group')
    keyword = request.args.get('keyword', '')
    min_quantity = request.args.get('min_quantity')
    max_quantity = request.args.get('max_quantity')
    
    current_user = g.current_user
    accessible_workshops = get_user_accessible_workshops(
        g.current_user_id,
        current_user['system_authorization']
    )
    
    # 构建查询条件
    conditions = []
    params = []
    
    # 非管理员只能查看自己有权限的车间物料
    if accessible_workshops is not None:
        if workshop_group:
            if int(workshop_group) not in accessible_workshops:
                return error_response("无权查看该车间物料", 403)
            conditions.append("m.workshop_group = %s")
            params.append(workshop_group)
        else:
            if not accessible_workshops:
                return paginate_response([], 0, page, page_size)
            placeholders = ','.join(['%s'] * len(accessible_workshops))
            conditions.append(f"m.workshop_group IN ({placeholders})")
            params.extend(accessible_workshops)
    elif workshop_group:
        conditions.append("m.workshop_group = %s")
        params.append(workshop_group)
    
    if keyword:
        conditions.append("(m.material_code LIKE %s OR m.name LIKE %s)")
        params.extend([f'%{keyword}%', f'%{keyword}%'])
    
    if min_quantity:
        conditions.append("m.total_quantity >= %s")
        params.append(int(min_quantity))
    
    if max_quantity:
        conditions.append("m.total_quantity <= %s")
        params.append(int(max_quantity))
    
    where_clause = " AND ".join(conditions) if conditions else "1=1"
    
    # 查询总数
    count_sql = f"SELECT COUNT(*) as total FROM materials m WHERE {where_clause}"
    total = execute_query(count_sql, params[:], fetch_one=True)['total']
    
    # 查询数据
    query_sql = f"""
        SELECT m.material_id, m.material_code, m.name, m.specification, m.unit,
               m.total_quantity, m.notes, m.workshop_group, m.manufacturer,
               m.technical_parameters, m.last_updated, m.created_at,
               w.workshop_name
        FROM materials m
        LEFT JOIN workshops w ON m.workshop_group = w.workshop_group
        WHERE {where_clause}
        ORDER BY m.material_code, m.name
        LIMIT %s OFFSET %s
    """
    params.extend([page_size, offset])
    materials = execute_query(query_sql, params, fetch_all=True)
    
    return paginate_response(materials, total, page, page_size)


@materials_bp.route('/<int:material_id>', methods=['GET'])
@jwt_required_custom
def get_material(material_id):
    """
    获取物料详情
    """
    material = execute_query(
        """
        SELECT m.material_id, m.material_code, m.name, m.specification, m.unit,
               m.total_quantity, m.notes, m.workshop_group, m.manufacturer,
               m.technical_parameters, m.last_updated, m.created_at,
               w.workshop_name
        FROM materials m
        LEFT JOIN workshops w ON m.workshop_group = w.workshop_group
        WHERE m.material_id = %s
        """,
        (material_id,),
        fetch_one=True
    )
    
    if not material:
        return error_response("物料不存在", 404)
    
    # 检查权限
    current_user = g.current_user
    accessible_workshops = get_user_accessible_workshops(
        g.current_user_id,
        current_user['system_authorization']
    )
    
    if accessible_workshops is not None and material['workshop_group'] not in accessible_workshops:
        return error_response("无权查看该物料", 403)
    
    # 获取该物料在各项目中的使用情况
    usage = execute_query(
        """
        SELECT pm.project_id, p.project_name, pm.quantity, pm.created_at
        FROM project_materials pm
        JOIN projects p ON pm.project_id = p.project_id
        WHERE pm.material_code <=> %s AND pm.name = %s AND pm.specification <=> %s
        ORDER BY pm.created_at DESC
        """,
        (material['material_code'], material['name'], material['specification']),
        fetch_all=True
    )
    
    material['project_usage'] = usage
    
    return success_response(material)


@materials_bp.route('/by-workshop/<int:workshop_group>', methods=['GET'])
@jwt_required_custom
def get_materials_by_workshop(workshop_group):
    """
    按车间获取物料列表（使用存储过程）
    
    只返回数量大于0的物料
    """
    current_user = g.current_user
    accessible_workshops = get_user_accessible_workshops(
        g.current_user_id,
        current_user['system_authorization']
    )
    
    # 检查权限
    if accessible_workshops is not None and workshop_group not in accessible_workshops:
        return error_response("无权查看该车间物料", 403)
    
    # 调用存储过程
    materials = call_procedure('sp_get_workshop_materials', [workshop_group])
    
    return success_response(materials)


@materials_bp.route('/stats', methods=['GET'])
@jwt_required_custom
def get_material_stats():
    """
    获取物料统计信息
    
    Query Parameters:
        - workshop_group: 车间组筛选（可选）
    """
    workshop_group = request.args.get('workshop_group')
    
    current_user = g.current_user
    accessible_workshops = get_user_accessible_workshops(
        g.current_user_id,
        current_user['system_authorization']
    )
    
    # 构建查询条件
    conditions = []
    params = []
    
    if accessible_workshops is not None:
        if workshop_group:
            if int(workshop_group) not in accessible_workshops:
                return error_response("无权查看该车间统计", 403)
            conditions.append("workshop_group = %s")
            params.append(workshop_group)
        else:
            if not accessible_workshops:
                return success_response({
                    'total_count': 0,
                    'total_quantity': 0,
                    'by_workshop': []
                })
            placeholders = ','.join(['%s'] * len(accessible_workshops))
            conditions.append(f"workshop_group IN ({placeholders})")
            params.extend(accessible_workshops)
    elif workshop_group:
        conditions.append("workshop_group = %s")
        params.append(workshop_group)
    
    where_clause = " AND ".join(conditions) if conditions else "1=1"
    
    # 总体统计
    total_stats = execute_query(
        f"""
        SELECT 
            COUNT(*) as total_count,
            COALESCE(SUM(total_quantity), 0) as total_quantity,
            COUNT(DISTINCT workshop_group) as workshop_count
        FROM materials
        WHERE {where_clause}
        """,
        params[:],
        fetch_one=True
    )
    
    # 按车间统计
    by_workshop = execute_query(
        f"""
        SELECT 
            m.workshop_group,
            w.workshop_name,
            COUNT(*) as material_count,
            COALESCE(SUM(m.total_quantity), 0) as total_quantity
        FROM materials m
        LEFT JOIN workshops w ON m.workshop_group = w.workshop_group
        WHERE {where_clause.replace('workshop_group', 'm.workshop_group')}
        GROUP BY m.workshop_group, w.workshop_name
        ORDER BY m.workshop_group
        """,
        params,
        fetch_all=True
    )
    
    return success_response({
        'total_count': total_stats['total_count'],
        'total_quantity': total_stats['total_quantity'],
        'workshop_count': total_stats['workshop_count'],
        'by_workshop': by_workshop
    })


@materials_bp.route('/search', methods=['GET'])
@jwt_required_custom
def search_materials():
    """
    搜索物料（用于自动补全）
    
    Query Parameters:
        - q: 搜索关键词
        - workshop_group: 车间组筛选（可选）
        - limit: 返回数量限制（默认10，最大50）
    """
    q = request.args.get('q', '')
    workshop_group = request.args.get('workshop_group')
    limit = min(int(request.args.get('limit', 10)), 50)
    
    if not q or len(q) < 1:
        return success_response([])
    
    current_user = g.current_user
    accessible_workshops = get_user_accessible_workshops(
        g.current_user_id,
        current_user['system_authorization']
    )
    
    # 构建查询条件
    conditions = ["(m.material_code LIKE %s OR m.name LIKE %s)"]
    params = [f'%{q}%', f'%{q}%']
    
    if accessible_workshops is not None:
        if workshop_group:
            if int(workshop_group) not in accessible_workshops:
                return error_response("无权搜索该车间物料", 403)
            conditions.append("m.workshop_group = %s")
            params.append(workshop_group)
        else:
            if not accessible_workshops:
                return success_response([])
            placeholders = ','.join(['%s'] * len(accessible_workshops))
            conditions.append(f"m.workshop_group IN ({placeholders})")
            params.extend(accessible_workshops)
    elif workshop_group:
        conditions.append("m.workshop_group = %s")
        params.append(workshop_group)
    
    where_clause = " AND ".join(conditions)
    
    materials = execute_query(
        f"""
        SELECT m.material_id, m.material_code, m.name, m.specification, m.unit,
               m.workshop_group, w.workshop_name
        FROM materials m
        LEFT JOIN workshops w ON m.workshop_group = w.workshop_group
        WHERE {where_clause}
        ORDER BY m.name
        LIMIT %s
        """,
        params + [limit],
        fetch_all=True
    )
    
    return success_response(materials)
