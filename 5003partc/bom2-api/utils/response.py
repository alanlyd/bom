"""
统一响应格式工具
"""
from flask import jsonify
from datetime import datetime, date
import json


class DateTimeEncoder(json.JSONEncoder):
    """日期时间JSON编码器"""
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.strftime('%Y-%m-%d %H:%M:%S')
        if isinstance(obj, date):
            return obj.strftime('%Y-%m-%d')
        return super().default(obj)


def success_response(data=None, message="操作成功", code=200):
    """
    成功响应
    
    Args:
        data: 返回数据
        message: 提示信息
        code: HTTP状态码
    
    Returns:
        Flask Response对象
    """
    response = {
        "success": True,
        "code": code,
        "message": message,
        "data": data
    }
    return jsonify(response), code


def error_response(message="操作失败", code=400, errors=None):
    """
    错误响应
    
    Args:
        message: 错误信息
        code: HTTP状态码
        errors: 详细错误列表
    
    Returns:
        Flask Response对象
    """
    response = {
        "success": False,
        "code": code,
        "message": message,
        "errors": errors
    }
    return jsonify(response), code


def paginate_response(data, total, page, page_size, message="查询成功"):
    """
    分页响应
    
    Args:
        data: 返回数据列表
        total: 总记录数
        page: 当前页码
        page_size: 每页大小
        message: 提示信息
    
    Returns:
        Flask Response对象
    """
    total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
    response = {
        "success": True,
        "code": 200,
        "message": message,
        "data": {
            "items": data,
            "pagination": {
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages,
                "has_next": page < total_pages,
                "has_prev": page > 1
            }
        }
    }
    return jsonify(response), 200
