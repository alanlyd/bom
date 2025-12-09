"""
车间成员数据访问层
"""
from typing import Optional
from utils.db_utils import execute_query
from models.workshop_member import WorkshopMember
from exceptions.database_exception import DatabaseException


class WorkshopMemberDAO:
    """车间成员数据访问对象"""
    
    @staticmethod
    def find_by_user_and_workshop(user_id: str, workshop_group: int) -> Optional[WorkshopMember]:
        """
        根据用户ID和车间组编号查询车间成员
        
        Args:
            user_id: 用户ID
            workshop_group: 车间组编号
        
        Returns:
            WorkshopMember对象，如果不存在返回None
        """
        sql = """
            SELECT workshop_group, user_id, role
            FROM workshop_members
            WHERE user_id = %s AND workshop_group = %s
            LIMIT 1
        """
        try:
            result = execute_query(sql, (user_id, workshop_group))
            if result:
                return WorkshopMember.from_dict(result[0])
            return None
        except Exception as e:
            raise DatabaseException(f"查询车间成员失败: {str(e)}")
    
    @staticmethod
    def check_is_member(user_id: str, workshop_group: int) -> bool:
        """
        检查用户是否属于该车间
        
        Args:
            user_id: 用户ID
            workshop_group: 车间组编号
        
        Returns:
            True表示是车间成员，False表示不是
        """
        member = WorkshopMemberDAO.find_by_user_and_workshop(user_id, workshop_group)
        return member is not None

