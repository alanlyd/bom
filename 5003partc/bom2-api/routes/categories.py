"""
物料分类管理API
"""
from flask import Blueprint, request, g
from database import execute_query, execute_update
from utils.response import success_response, error_response, paginate_response
from utils.validators import validate_json, get_pagination_params
from middleware.auth import jwt_required_custom, admin_required

categories_bp = Blueprint('categories', __name__, url_prefix='/api/categories')


@categories_bp.route('', methods=['GET'])
@jwt_required_custom
def get_categories():
    """
    获取物料分类列表
    
    Query Parameters:
        - page: 页码（默认1）
        - page_size: 每页数量（默认20）
        - level: 分类层级筛选
        - parent_id: 父分类ID筛选
        - workshop_group: 车间组筛选（仅对第一层有效）
        - keyword: 搜索关键词
        - tree: 是否返回树形结构（true/false，默认false）
    """
    tree_mode = request.args.get('tree', 'false').lower() == 'true'
    
    if tree_mode:
        return get_category_tree()
    
    page, page_size, offset = get_pagination_params()
    level = request.args.get('level')
    parent_id = request.args.get('parent_id')
    workshop_group = request.args.get('workshop_group')
    keyword = request.args.get('keyword', '')
    
    # 构建查询条件
    conditions = []
    params = []
    
    if level:
        conditions.append("level = %s")
        params.append(level)
    
    if parent_id:
        conditions.append("parent_id = %s")
        params.append(parent_id)
    elif parent_id == '':
        conditions.append("parent_id IS NULL")
    
    if workshop_group:
        conditions.append("workshop_group = %s")
        params.append(workshop_group)
    
    if keyword:
        conditions.append("(category_code LIKE %s OR category_name LIKE %s)")
        params.extend([f'%{keyword}%', f'%{keyword}%'])
    
    where_clause = " AND ".join(conditions) if conditions else "1=1"
    
    # 查询总数
    count_sql = f"SELECT COUNT(*) as total FROM material_categories WHERE {where_clause}"
    total = execute_query(count_sql, params[:], fetch_one=True)['total']
    
    # 查询数据
    query_sql = f"""
        SELECT mc.category_id, mc.category_code, mc.category_name, mc.level,
               mc.workshop_group, mc.parent_id, mc.full_path, mc.is_leaf,
               mc.description, mc.created_at, mc.updated_at,
               w.workshop_name,
               pc.category_name as parent_name
        FROM material_categories mc
        LEFT JOIN workshops w ON mc.workshop_group = w.workshop_group
        LEFT JOIN material_categories pc ON mc.parent_id = pc.category_id
        WHERE {where_clause}
        ORDER BY mc.category_code
        LIMIT %s OFFSET %s
    """
    params.extend([page_size, offset])
    categories = execute_query(query_sql, params, fetch_all=True)
    
    return paginate_response(categories, total, page, page_size)


def get_category_tree():
    """
    获取分类树形结构
    """
    # 获取所有分类
    categories = execute_query(
        """
        SELECT mc.category_id, mc.category_code, mc.category_name, mc.level,
               mc.workshop_group, mc.parent_id, mc.full_path, mc.is_leaf,
               mc.description,
               w.workshop_name
        FROM material_categories mc
        LEFT JOIN workshops w ON mc.workshop_group = w.workshop_group
        ORDER BY mc.category_code
        """,
        fetch_all=True
    )
    
    # 构建树形结构
    category_map = {c['category_id']: {**c, 'children': []} for c in categories}
    tree = []
    
    for cat in categories:
        if cat['parent_id'] is None:
            tree.append(category_map[cat['category_id']])
        else:
            parent = category_map.get(cat['parent_id'])
            if parent:
                parent['children'].append(category_map[cat['category_id']])
    
    return success_response(tree)


@categories_bp.route('/<int:category_id>', methods=['GET'])
@jwt_required_custom
def get_category(category_id):
    """
    获取分类详情
    """
    category = execute_query(
        """
        SELECT mc.category_id, mc.category_code, mc.category_name, mc.level,
               mc.workshop_group, mc.parent_id, mc.full_path, mc.is_leaf,
               mc.description, mc.created_at, mc.updated_at,
               w.workshop_name,
               pc.category_name as parent_name
        FROM material_categories mc
        LEFT JOIN workshops w ON mc.workshop_group = w.workshop_group
        LEFT JOIN material_categories pc ON mc.parent_id = pc.category_id
        WHERE mc.category_id = %s
        """,
        (category_id,),
        fetch_one=True
    )
    
    if not category:
        return error_response("分类不存在", 404)
    
    # 获取子分类
    children = execute_query(
        """
        SELECT category_id, category_code, category_name, level, is_leaf
        FROM material_categories
        WHERE parent_id = %s
        ORDER BY category_code
        """,
        (category_id,),
        fetch_all=True
    )
    
    category['children'] = children
    
    return success_response(category)


@categories_bp.route('/by-code/<category_code>', methods=['GET'])
@jwt_required_custom
def get_category_by_code(category_code):
    """
    根据分类编码获取分类
    """
    category = execute_query(
        """
        SELECT mc.category_id, mc.category_code, mc.category_name, mc.level,
               mc.workshop_group, mc.parent_id, mc.full_path, mc.is_leaf,
               mc.description, mc.created_at, mc.updated_at,
               w.workshop_name
        FROM material_categories mc
        LEFT JOIN workshops w ON mc.workshop_group = w.workshop_group
        WHERE mc.category_code = %s
        """,
        (category_code,),
        fetch_one=True
    )
    
    if not category:
        return error_response("分类不存在", 404)
    
    return success_response(category)


@categories_bp.route('', methods=['POST'])
@admin_required
@validate_json('category_code', 'category_name', 'level')
def create_category():
    """
    创建物料分类（仅管理员）
    
    Request Body:
        - category_code: 分类编码
        - category_name: 分类名称
        - level: 分类层级
        - workshop_group: 车间组编号（第一层分类必填）
        - parent_id: 父分类ID（非第一层必填）
        - full_path: 完整路径（可选）
        - is_leaf: 是否叶子节点（可选，默认false）
        - description: 描述（可选）
    """
    data = request.get_json()
    category_code = data['category_code']
    category_name = data['category_name']
    level = data['level']
    workshop_group = data.get('workshop_group')
    parent_id = data.get('parent_id')
    full_path = data.get('full_path')
    is_leaf = data.get('is_leaf', False)
    description = data.get('description')
    
    # 检查分类编码是否已存在
    existing = execute_query(
        "SELECT category_id FROM material_categories WHERE category_code = %s",
        (category_code,),
        fetch_one=True
    )
    
    if existing:
        return error_response("分类编码已存在", 400)
    
    # 验证车间组
    if level == 1 and not workshop_group:
        return error_response("第一层分类必须指定车间组", 400)
    
    if workshop_group:
        workshop = execute_query(
            "SELECT workshop_group FROM workshops WHERE workshop_group = %s",
            (workshop_group,),
            fetch_one=True
        )
        if not workshop:
            return error_response("车间组不存在", 404)
    
    # 验证父分类
    if level > 1 and not parent_id:
        return error_response("非第一层分类必须指定父分类", 400)
    
    if parent_id:
        parent = execute_query(
            "SELECT category_id, level, full_path FROM material_categories WHERE category_id = %s",
            (parent_id,),
            fetch_one=True
        )
        if not parent:
            return error_response("父分类不存在", 404)
        if parent['level'] != level - 1:
            return error_response("父分类层级不匹配", 400)
        # 自动生成完整路径
        if not full_path:
            full_path = f"{parent['full_path']}/{category_name}" if parent['full_path'] else category_name
    elif not full_path:
        full_path = category_name
    
    # 创建分类
    affected, lastrowid = execute_update(
        """
        INSERT INTO material_categories 
        (category_code, category_name, level, workshop_group, parent_id, full_path, is_leaf, description)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (category_code, category_name, level, workshop_group, parent_id, full_path, is_leaf, description)
    )
    
    return success_response({
        'category_id': lastrowid,
        'category_code': category_code,
        'category_name': category_name
    }, "分类创建成功", 201)


@categories_bp.route('/<int:category_id>', methods=['PUT'])
@admin_required
def update_category(category_id):
    """
    更新物料分类（仅管理员）
    
    Request Body:
        - category_name: 分类名称（可选）
        - full_path: 完整路径（可选）
        - is_leaf: 是否叶子节点（可选）
        - description: 描述（可选）
    """
    data = request.get_json() or {}
    
    # 检查分类是否存在
    existing = execute_query(
        "SELECT category_id FROM material_categories WHERE category_id = %s",
        (category_id,),
        fetch_one=True
    )
    
    if not existing:
        return error_response("分类不存在", 404)
    
    # 构建更新字段（不允许修改category_code、level、parent_id、workshop_group）
    updates = []
    params = []
    
    for field in ['category_name', 'full_path', 'is_leaf', 'description']:
        if field in data:
            updates.append(f"{field} = %s")
            params.append(data[field])
    
    if not updates:
        return error_response("没有需要更新的字段", 400)
    
    # 执行更新
    params.append(category_id)
    execute_update(
        f"UPDATE material_categories SET {', '.join(updates)} WHERE category_id = %s",
        params
    )
    
    return success_response(message="分类更新成功")


@categories_bp.route('/<int:category_id>', methods=['DELETE'])
@admin_required
def delete_category(category_id):
    """
    删除物料分类（仅管理员）
    
    注意：如果有子分类，将无法删除
    """
    # 检查分类是否存在
    existing = execute_query(
        "SELECT category_id FROM material_categories WHERE category_id = %s",
        (category_id,),
        fetch_one=True
    )
    
    if not existing:
        return error_response("分类不存在", 404)
    
    # 检查是否有子分类
    child_count = execute_query(
        "SELECT COUNT(*) as count FROM material_categories WHERE parent_id = %s",
        (category_id,),
        fetch_one=True
    )['count']
    
    if child_count > 0:
        return error_response(f"该分类下有{child_count}个子分类，无法删除", 400)
    
    # 删除分类
    execute_update("DELETE FROM material_categories WHERE category_id = %s", (category_id,))
    
    return success_response(message="分类删除成功")
