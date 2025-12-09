"""
项目数据访问层
"""
from typing import Optional, Dict, Any
from utils.db_utils import execute_query, execute_delete, get_db_connection
from exceptions.database_exception import DatabaseException


class ProjectDAO:
    """项目数据访问对象"""
    
    @staticmethod
    def find_by_id(project_id: str) -> Optional[Dict[str, Any]]:
        """
        根据项目ID查询项目
        
        Args:
            project_id: 项目ID
        
        Returns:
            项目信息字典，如果不存在返回None
        """
        sql = """
            SELECT project_id, project_name, status, start_date, end_date, 
                   description, created_by, created_at, updated_at
            FROM projects
            WHERE project_id = %s
            LIMIT 1
        """
        result = execute_query(sql, (project_id,))
        if result:
            return result[0]
        return None
    
    @staticmethod
    def delete_project(project_id: str) -> int:
        """
        删除项目
        
        注意：为了确保触发器正常工作，需要先手动删除子表数据：
        1. 先删除 project_materials（触发器会自动更新 materials 表）
        2. 再删除 project_products
        3. 最后删除 projects（CASCADE 会自动删除 project_members）
        
        这样做的原因是：外键 CASCADE 删除时，触发器可能不会触发，
        所以需要手动删除 project_materials 以确保触发器正常工作。
        
        Args:
            project_id: 项目ID
        
        Returns:
            影响的行数（通常为1）
        
        Raises:
            DatabaseException: 删除失败时抛出异常
        """
        with get_db_connection() as conn:
            cursor = conn.cursor()
            try:
                # 1. 先删除 project_materials（确保触发器触发，更新 materials 表）
                cursor.execute(
                    "DELETE FROM project_materials WHERE project_id = %s",
                    (project_id,)
                )
                
                # 2. 删除 project_products
                cursor.execute(
                    "DELETE FROM project_products WHERE project_id = %s",
                    (project_id,)
                )
                
                # 3. 最后删除 projects（CASCADE 会自动删除 project_members）
                affected_rows = cursor.execute(
                    "DELETE FROM projects WHERE project_id = %s",
                    (project_id,)
                )
                
                conn.commit()
                return affected_rows
            except Exception as e:
                conn.rollback()
                raise DatabaseException(f"删除项目失败: {str(e)}")
            finally:
                cursor.close()

