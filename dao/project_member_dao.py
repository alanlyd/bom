"""
项目成员数据访问层
"""
from typing import Optional
from utils.db_utils import execute_query
from models.project_member import ProjectMember
from exceptions.database_exception import DatabaseException


class ProjectMemberDAO:
    """项目成员数据访问对象"""
    
    @staticmethod
    def find_by_user_and_project(user_id: str, project_id: str) -> Optional[ProjectMember]:
        """
        根据用户ID和项目ID查询项目成员
        
        Args:
            user_id: 用户ID
            project_id: 项目ID
        
        Returns:
            ProjectMember对象，如果不存在返回None
        """
        sql = """
            SELECT project_id, user_id, role
            FROM project_members
            WHERE user_id = %s AND project_id = %s
            LIMIT 1
        """
        result = execute_query(sql, (user_id, project_id))
        if result:
            return ProjectMember.from_dict(result[0])
        return None
    
    @staticmethod
    def check_is_manager(user_id: str, project_id: str) -> bool:
        """
        检查用户是否为项目的管理员
        
        Args:
            user_id: 用户ID
            project_id: 项目ID
        
        Returns:
            True表示是管理员，False表示不是
        """
        member = ProjectMemberDAO.find_by_user_and_project(user_id, project_id)
        if member:
            return member.is_manager()
        return False

