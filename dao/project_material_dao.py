"""
项目物料数据访问层
"""
from typing import List, Dict, Any, Optional
from utils.db_utils import execute_insert, execute_insert_many, execute_query, execute_delete
from models.project_material import ProjectMaterial
from exceptions.database_exception import DatabaseException


class ProjectMaterialDAO:
    """项目物料数据访问对象"""
    
    @staticmethod
    def insert_one(project_material: ProjectMaterial) -> int:
        """
        插入单条项目物料记录
        
        Args:
            project_material: ProjectMaterial对象
        
        Returns:
            插入的记录ID
        """
        sql = """
            INSERT INTO project_materials 
            (project_id, material_code, name, specification, unit, quantity, notes, workshop_group)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            project_material.project_id,
            project_material.material_code,
            project_material.name,
            project_material.specification,
            project_material.unit,
            project_material.quantity,
            project_material.notes,
            project_material.workshop_group
        )
        try:
            return execute_insert(sql, params)
        except Exception as e:
            raise DatabaseException(f"插入项目物料失败: {str(e)}")
    
    @staticmethod
    def insert_batch(project_materials: List[ProjectMaterial]) -> int:
        """
        批量插入项目物料记录
        
        Args:
            project_materials: ProjectMaterial对象列表
        
        Returns:
            插入的记录数
        """
        if not project_materials:
            return 0
        
        sql = """
            INSERT INTO project_materials 
            (project_id, material_code, name, specification, unit, quantity, notes, workshop_group)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        params_list = [
            (
                pm.project_id,
                pm.material_code,
                pm.name,
                pm.specification,
                pm.unit,
                pm.quantity,
                pm.notes,
                pm.workshop_group
            )
            for pm in project_materials
        ]
        try:
            return execute_insert_many(sql, params_list)
        except Exception as e:
            raise DatabaseException(f"批量插入项目物料失败: {str(e)}")
    
    @staticmethod
    def find_by_project(project_id: str) -> List[Dict[str, Any]]:
        """
        查询项目的所有物料
        
        Args:
            project_id: 项目ID
        
        Returns:
            物料列表
        """
        sql = """
            SELECT 
                project_material_id,
                project_id,
                material_code,
                name,
                specification,
                unit,
                quantity,
                notes,
                workshop_group,
                created_at,
                updated_at
            FROM project_materials
            WHERE project_id = %s
            ORDER BY project_material_id
        """
        return execute_query(sql, (project_id,))
    
    @staticmethod
    def find_by_project_with_option(sql: str, params: tuple) -> List[Dict[str, Any]]:
        """
        使用自定义SQL查询项目的物料
        
        Args:
            sql: SQL查询语句
            params: SQL参数元组
        
        Returns:
            物料列表
        """
        try:
            return execute_query(sql, params)
        except Exception as e:
            raise DatabaseException(f"查询项目物料失败: {str(e)}")
    
    @staticmethod
    def count_by_project(project_id: str) -> int:
        """
        统计项目的物料总数
        
        Args:
            project_id: 项目ID
        
        Returns:
            物料总数
        """
        sql = "SELECT COUNT(*) as total FROM project_materials WHERE project_id = %s"
        try:
            result = execute_query(sql, (project_id,))
            if result:
                return result[0].get('total', 0)
            return 0
        except Exception as e:
            raise DatabaseException(f"统计项目物料数量失败: {str(e)}")
    
    @staticmethod
    def find_by_workshop_group(workshop_group: int) -> List[Dict[str, Any]]:
        """
        查询某个车间的所有物料（从Materials表查询）
        
        Args:
            workshop_group: 车间组编号
        
        Returns:
            物料列表，包含：
            - material_code: 物料编码
            - name: 物料名称
            - specification: 规格
            - unit: 单位
            - total_quantity: 总数量
            - manufacturer: 制造商
            - used_in_projects: 使用该物料的项目数量
            - project_names: 使用该物料的项目名称列表（逗号分隔）
        """
        sql = """
            SELECT 
                m.material_code,
                m.name,
                m.specification,
                m.unit,
                m.total_quantity,
                m.manufacturer,
                COUNT(pm.project_id) as used_in_projects,
                GROUP_CONCAT(DISTINCT p.project_name) as project_names
            FROM materials m
            LEFT JOIN project_materials pm ON m.material_code = pm.material_code 
                                          AND m.name = pm.name 
                                          AND m.workshop_group = pm.workshop_group
            LEFT JOIN projects p ON pm.project_id = p.project_id
            WHERE m.workshop_group = %s
            GROUP BY m.material_code, m.name, m.specification, m.workshop_group
            ORDER BY m.material_code
        """
        try:
            return execute_query(sql, (workshop_group,))
        except Exception as e:
            raise DatabaseException(f"查询车间物料失败: {str(e)}")
    
    @staticmethod
    def find_by_category_code(category_code: str) -> List[Dict[str, Any]]:
        """
        根据分类编码查询物料（使用material_code LIKE查询，包括所有子分类）
        
        Args:
            category_code: 分类编码
        
        Returns:
            物料列表
        """
        sql = """
            SELECT 
                project_material_id,
                project_id,
                material_code,
                name,
                specification,
                unit,
                quantity,
                notes,
                workshop_group,
                created_at,
                updated_at
            FROM project_materials
            WHERE material_code LIKE %s
            ORDER BY project_material_id
        """
        try:
            # 使用 LIKE 'category_code%' 查询所有以该分类编码开头的物料编码
            pattern = f"{category_code}%"
            return execute_query(sql, (pattern,))
        except Exception as e:
            raise DatabaseException(f"根据分类查询物料失败: {str(e)}")
    
    @staticmethod
    def count_by_category_code(category_code: str) -> int:
        """
        统计分类下的物料总数（使用material_code LIKE查询）
        
        Args:
            category_code: 分类编码
        
        Returns:
            物料总数
        """
        sql = "SELECT COUNT(*) as total FROM project_materials WHERE material_code LIKE %s"
        try:
            # 使用 LIKE 'category_code%' 查询所有以该分类编码开头的物料编码
            pattern = f"{category_code}%"
            result = execute_query(sql, (pattern,))
            if result:
                return result[0].get('total', 0)
            return 0
        except Exception as e:
            raise DatabaseException(f"统计分类物料数量失败: {str(e)}")
    
    @staticmethod
    def find_workshop_statistics() -> List[Dict[str, Any]]:
        """
        查询所有车间的统计信息
        
        Returns:
            车间统计列表，包含：
            - workshop_group: 车间组编号
            - workshop_name: 车间名称
            - material_types: 物料种类数
            - total_quantity: 总数量
            - active_projects: 活跃项目数
        """
        sql = """
            SELECT 
                w.workshop_group,
                w.workshop_name,
                COUNT(DISTINCT m.material_code) as material_types,
                SUM(m.total_quantity) as total_quantity,
                COUNT(DISTINCT p.project_id) as active_projects
            FROM workshops w
            LEFT JOIN materials m ON w.workshop_group = m.workshop_group
            LEFT JOIN project_materials pm ON m.material_code = pm.material_code 
                                          AND m.name = pm.name 
                                          AND m.workshop_group = pm.workshop_group
            LEFT JOIN projects p ON pm.project_id = p.project_id AND p.status = 'active'
            GROUP BY w.workshop_group, w.workshop_name
            ORDER BY w.workshop_group
        """
        try:
            return execute_query(sql, ())
        except Exception as e:
            raise DatabaseException(f"查询车间统计失败: {str(e)}")
    
    @staticmethod
    def find_project_material_summary() -> List[Dict[str, Any]]:
        """
        查询项目物料需求汇总
        
        Returns:
            项目物料需求汇总列表，包含：
            - project_id: 项目ID
            - project_name: 项目名称
            - status: 项目状态
            - material_count: 物料种类数
            - total_required_quantity: 总需求数量
        """
        sql = """
            SELECT 
                p.project_id,
                p.project_name,
                p.status,
                COUNT(pm.project_material_id) as material_count,
                SUM(m.total_quantity) as total_required_quantity
            FROM projects p
            LEFT JOIN project_materials pm ON p.project_id = pm.project_id
            LEFT JOIN materials m ON pm.material_code = m.material_code 
                                 AND pm.name = m.name 
                                 AND pm.workshop_group = m.workshop_group
            GROUP BY p.project_id, p.project_name, p.status
            ORDER BY p.project_id
        """
        try:
            return execute_query(sql, ())
        except Exception as e:
            raise DatabaseException(f"查询项目物料需求汇总失败: {str(e)}")
    
    @staticmethod
    def find_by_project_and_material_code(project_id: str, material_code: str) -> List[Dict[str, Any]]:
        """
        根据项目ID和物料编码查询项目物料
        
        Args:
            project_id: 项目ID
            material_code: 物料编码
        
        Returns:
            物料列表
        """
        sql = """
            SELECT 
                project_material_id,
                project_id,
                material_code,
                name,
                specification,
                unit,
                quantity,
                notes,
                workshop_group,
                created_at,
                updated_at
            FROM project_materials
            WHERE project_id = %s AND material_code = %s
            ORDER BY project_material_id
        """
        try:
            return execute_query(sql, (project_id, material_code))
        except Exception as e:
            raise DatabaseException(f"查询项目物料失败: {str(e)}")
    
    @staticmethod
    def delete_by_project_and_material_code(project_id: str, material_code: str) -> int:
        """
        根据项目ID和物料编码删除项目物料
        
        注意：如果同一物料编码有多条记录（不同name或specification），会删除所有匹配的记录
        
        Args:
            project_id: 项目ID
            material_code: 物料编码
        
        Returns:
            删除的记录数
        
        Raises:
            DatabaseException: 删除失败时抛出异常
        """
        sql = """
            DELETE FROM project_materials
            WHERE project_id = %s AND material_code = %s
        """
        try:
            return execute_delete(sql, (project_id, material_code))
        except Exception as e:
            raise DatabaseException(f"删除项目物料失败: {str(e)}")

