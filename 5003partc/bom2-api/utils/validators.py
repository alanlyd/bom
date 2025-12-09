"""
数据验证工具
"""
from functools import wraps
from flask import request
from utils.response import error_response


def validate_json(*required_fields):
    """
    验证JSON请求体中的必填字段
    
    Args:
        required_fields: 必填字段列表
    
    Returns:
        装饰器函数
    """
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if not request.is_json:
                return error_response("请求必须是JSON格式", 400)
            
            data = request.get_json()
            if data is None:
                return error_response("无效的JSON数据", 400)
            
            missing_fields = []
            for field in required_fields:
                if field not in data or data[field] is None or data[field] == '':
                    missing_fields.append(field)
            
            if missing_fields:
                return error_response(
                    f"缺少必填字段: {', '.join(missing_fields)}", 
                    400,
                    {"missing_fields": missing_fields}
                )
            
            return f(*args, **kwargs)
        return wrapper
    return decorator


def validate_pagination(f):
    """
    验证分页参数
    
    Returns:
        装饰器函数
    """
    @wraps(f)
    def wrapper(*args, **kwargs):
        try:
            page = int(request.args.get('page', 1))
            page_size = int(request.args.get('page_size', 20))
            
            if page < 1:
                page = 1
            if page_size < 1:
                page_size = 20
            if page_size > 100:
                page_size = 100
            
            kwargs['page'] = page
            kwargs['page_size'] = page_size
            
        except ValueError:
            return error_response("分页参数必须是整数", 400)
        
        return f(*args, **kwargs)
    return wrapper


def get_pagination_params():
    """
    获取分页参数
    
    Returns:
        tuple: (page, page_size, offset)
    """
    try:
        page = int(request.args.get('page', 1))
        page_size = int(request.args.get('page_size', 20))
        
        if page < 1:
            page = 1
        if page_size < 1:
            page_size = 20
        if page_size > 100:
            page_size = 100
        
        offset = (page - 1) * page_size
        return page, page_size, offset
    except ValueError:
        return 1, 20, 0
