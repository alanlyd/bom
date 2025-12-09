"""
物料分类数据访问层
"""
from typing import Optional, List, Dict, Any
from utils.db_utils import execute_query
from models.material_category import MaterialCategory
from exceptions.database_exception import DatabaseException


class MaterialCategoryDAO:
    """物料分类数据访问对象"""
    
    @staticmethod
    def find_by_category_code(category_code: str) -> Optional[MaterialCategory]:
        """
        根据分类编码查询分类
        
        Args:
            category_code: 分类编码
        
        Returns:
            MaterialCategory对象，如果不存在返回None
        """
        sql = """
            SELECT 
                category_id, category_code, category_name, level,
                workshop_group, parent_id, full_path, is_leaf, description
            FROM material_categories
            WHERE category_code = %s
            LIMIT 1
        """
        try:
            result = execute_query(sql, (category_code,))
            if result:
                return MaterialCategory.from_dict(result[0])
            return None
        except Exception as e:
            raise DatabaseException(f"查询分类失败: {str(e)}")
    
    @staticmethod
    def find_by_category_id(category_id: int) -> Optional[MaterialCategory]:
        """
        根据分类ID查询分类
        
        Args:
            category_id: 分类ID
        
        Returns:
            MaterialCategory对象，如果不存在返回None
        """
        sql = """
            SELECT 
                category_id, category_code, category_name, level,
                workshop_group, parent_id, full_path, is_leaf, description
            FROM material_categories
            WHERE category_id = %s
            LIMIT 1
        """
        try:
            result = execute_query(sql, (category_id,))
            if result:
                return MaterialCategory.from_dict(result[0])
            return None
        except Exception as e:
            raise DatabaseException(f"查询分类失败: {str(e)}")
    
    @staticmethod
    def find_children_by_parent_id(parent_id: int) -> List[MaterialCategory]:
        """
        根据父分类ID查询所有子分类
        
        Args:
            parent_id: 父分类ID
        
        Returns:
            子分类列表
        """
        sql = """
            SELECT 
                category_id, category_code, category_name, level,
                workshop_group, parent_id, full_path, is_leaf, description
            FROM material_categories
            WHERE parent_id = %s
            ORDER BY category_code
        """
        try:
            result = execute_query(sql, (parent_id,))
            return [MaterialCategory.from_dict(row) for row in result]
        except Exception as e:
            raise DatabaseException(f"查询子分类失败: {str(e)}")
    
    @staticmethod
    def find_all_descendants(category_id: int) -> List[int]:
        """
        递归查找所有子分类ID（包括子分类的子分类）
        
        Args:
            category_id: 分类ID
        
        Returns:
            所有子分类ID列表（包括自身）
        """
        all_ids = [category_id]
        
        def get_children_recursive(parent_id: int):
            """递归获取子分类"""
            children = MaterialCategoryDAO.find_children_by_parent_id(parent_id)
            for child in children:
                all_ids.append(child.category_id)
                get_children_recursive(child.category_id)
        
        try:
            get_children_recursive(category_id)
            return all_ids
        except Exception as e:
            raise DatabaseException(f"查询所有子分类失败: {str(e)}")
    
    @staticmethod
    def find_all_descendants_by_code(category_code: str) -> List[str]:
        """
        根据分类编码查找所有子分类编码（使用LIKE查询，更高效）
        
        Args:
            category_code: 分类编码
        
        Returns:
            所有子分类编码列表（包括自身）
        """
        sql = """
            SELECT category_code
            FROM material_categories
            WHERE category_code LIKE %s
            ORDER BY category_code
        """
        try:
            # 使用 LIKE 'category_code%' 查询所有以该分类编码开头的分类
            pattern = f"{category_code}%"
            result = execute_query(sql, (pattern,))
            return [row['category_code'] for row in result]
        except Exception as e:
            raise DatabaseException(f"查询所有子分类编码失败: {str(e)}")

