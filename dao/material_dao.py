"""
物料数据访问层
"""
from typing import Optional, Dict, Any, List
from utils.db_utils import execute_query
from models.material import Material
from exceptions.database_exception import DatabaseException


class MaterialDAO:
    """物料数据访问对象"""
    
    @staticmethod
    def find_by_id(material_id: int) -> Optional[Material]:
        """
        根据物料ID查询
        
        Args:
            material_id: 物料ID
        
        Returns:
            Material对象，如果不存在返回None
        """
        sql = """
            SELECT material_id, material_code, name, specification, unit
            FROM materials
            WHERE material_id = %s
        """
        result = execute_query(sql, (material_id,))
        if result:
            return Material.from_dict(result[0])
        return None
    
    @staticmethod
    def find_by_code(material_code: str) -> Optional[Material]:
        """
        根据物料编码查询
        
        Args:
            material_code: 物料编码
        
        Returns:
            Material对象，如果不存在返回None
        """
        sql = """
            SELECT material_id, material_code, name, specification, unit, workshop_group
            FROM materials
            WHERE material_code = %s
            LIMIT 1
        """
        result = execute_query(sql, (material_code,))
        if result:
            return Material.from_dict(result[0])
        return None
    
    @staticmethod
    def find_by_name_and_spec(name: str, specification: str) -> Optional[Material]:
        """
        根据物料名称、规格查询（用于精确匹配）
        
        Args:
            name: 物料名称
            specification: 规格
        
        Returns:
            Material对象，如果不存在返回None
        """
        sql = """
            SELECT material_id, material_code, name, specification, unit, workshop_group
            FROM materials
            WHERE name = %s
              AND specification = %s
            LIMIT 1
        """
        result = execute_query(sql, (name, specification))
        if result:
            return Material.from_dict(result[0])
        return None
    
    @staticmethod
    def get_workshop_group(material_code: Optional[str] = None, 
                          name: Optional[str] = None,
                          specification: Optional[str] = None) -> Optional[int]:
        """
        从materials表中查询workshop_group
        
        Args:
            material_code: 物料编码（优先使用）
            name: 物料名称
            specification: 规格
        
        Returns:
            workshop_group值，如果找不到返回None
        """
        # 优先使用material_code查询
        if material_code:
            sql = """
                SELECT workshop_group
                FROM materials
                WHERE material_code = %s
                LIMIT 1
            """
            result = execute_query(sql, (material_code,))
            if result and result[0].get('workshop_group'):
                return result[0]['workshop_group']
        
        # 如果没有material_code或查询失败，使用name和specification查询
        if name and specification:
            sql = """
                SELECT workshop_group
                FROM materials
                WHERE name = %s
                  AND specification = %s
                LIMIT 1
            """
            result = execute_query(sql, (name, specification))
            if result and result[0].get('workshop_group'):
                return result[0]['workshop_group']
        
        # 如果只有name，也尝试查询
        if name:
            sql = """
                SELECT workshop_group
                FROM materials
                WHERE name = %s
                LIMIT 1
            """
            result = execute_query(sql, (name,))
            if result and result[0].get('workshop_group'):
                return result[0]['workshop_group']
        
        return None
    
    @staticmethod
    def compare_material(material_code: Optional[str], name: str, 
                        specification: Optional[str], unit: Optional[str]) -> Dict[str, Any]:
        """
        比对物料信息
        
        Args:
            material_code: 物料编码（必填，用于判断是否存在）
            name: 物料名称
            specification: 规格（可选）
            unit: 单位（可选）
        
        Returns:
            比对结果字典，包含：
            - found: 是否找到物料（基于material_code）
            - material: Material对象（如果找到）
            - matches: 匹配情况字典（name_match, specification_match, unit_match）
            - error: 错误信息（如果material_code为空或不存在）
        """
        result = {
            'found': False,
            'material': None,
            'matches': {
                'name_match': False,
                'specification_match': False,
                'unit_match': False
            },
            'error': None
        }
        
        # material_code是判断是否存在的唯一根据
        if not material_code:
            result['error'] = "物料编码不能为空"
            return result
        
        # 使用material_code查询
        material = MaterialDAO.find_by_code(material_code)
        if not material:
            result['error'] = f"物料编码 '{material_code}' 在数据库中不存在"
            return result
        
        # 找到了物料，比对其他字段
        result['found'] = True
        result['material'] = material
        # 比对信息
        matches = material.compare(name, specification or '', unit or '')
        result['matches'] = matches
        
        return result

