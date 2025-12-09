"""
数据库连接模块
"""
import pymysql
from pymysql.cursors import DictCursor
from contextlib import contextmanager
from config import get_config


config = get_config()


def get_db_connection():
    """获取数据库连接"""
    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        charset='utf8mb4',
        cursorclass=DictCursor,
        autocommit=False
    )


@contextmanager
def get_db_cursor(commit=True):
    """
    数据库游标上下文管理器
    
    Args:
        commit: 是否自动提交事务
    
    Yields:
        cursor: 数据库游标
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        yield cursor
        if commit:
            conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cursor.close()
        conn.close()


def execute_query(sql, params=None, fetch_one=False, fetch_all=True):
    """
    执行查询语句
    
    Args:
        sql: SQL语句
        params: 参数
        fetch_one: 是否只获取一条记录
        fetch_all: 是否获取所有记录
    
    Returns:
        查询结果
    """
    with get_db_cursor(commit=False) as cursor:
        cursor.execute(sql, params)
        if fetch_one:
            return cursor.fetchone()
        if fetch_all:
            return cursor.fetchall()
        return None


def execute_update(sql, params=None):
    """
    执行更新语句（INSERT, UPDATE, DELETE）
    
    Args:
        sql: SQL语句
        params: 参数
    
    Returns:
        affected_rows: 影响的行数
        lastrowid: 最后插入的ID
    """
    with get_db_cursor(commit=True) as cursor:
        affected_rows = cursor.execute(sql, params)
        return affected_rows, cursor.lastrowid


def execute_many(sql, params_list):
    """
    批量执行更新语句
    
    Args:
        sql: SQL语句
        params_list: 参数列表
    
    Returns:
        affected_rows: 影响的行数
    """
    with get_db_cursor(commit=True) as cursor:
        affected_rows = cursor.executemany(sql, params_list)
        return affected_rows


def call_procedure(proc_name, params=None):
    """
    调用存储过程
    
    Args:
        proc_name: 存储过程名称
        params: 参数列表
    
    Returns:
        查询结果
    """
    with get_db_cursor(commit=True) as cursor:
        cursor.callproc(proc_name, params or [])
        return cursor.fetchall()
