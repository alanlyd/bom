"""
BOM2 API 主应用
"""
from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from config import get_config
from routes import register_routes


def create_app():
    """创建Flask应用"""
    app = Flask(__name__)
    
    # 加载配置
    config = get_config()
    app.config['JWT_SECRET_KEY'] = config.JWT_SECRET_KEY
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = config.JWT_ACCESS_TOKEN_EXPIRES
    app.config['JWT_REFRESH_TOKEN_EXPIRES'] = config.JWT_REFRESH_TOKEN_EXPIRES
    app.config['JSON_AS_ASCII'] = False  # 支持中文
    
    # 初始化扩展
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    JWTManager(app)
    
    # 注册路由
    register_routes(app)
    
    # 健康检查端点
    @app.route('/health', methods=['GET'])
    def health_check():
        return jsonify({
            'status': 'healthy',
            'service': 'BOM2 API'
        })
    
    # 根路径
    @app.route('/', methods=['GET'])
    def index():
        return jsonify({
            'service': 'BOM2 API',
            'version': '1.0.0',
            'documentation': '/api/docs'
        })
    
    # 全局错误处理
    @app.errorhandler(400)
    def bad_request(e):
        return jsonify({
            'success': False,
            'code': 400,
            'message': '请求参数错误',
            'errors': str(e)
        }), 400
    
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({
            'success': False,
            'code': 404,
            'message': '资源不存在'
        }), 404
    
    @app.errorhandler(500)
    def internal_error(e):
        return jsonify({
            'success': False,
            'code': 500,
            'message': '服务器内部错误',
            'errors': str(e)
        }), 500
    
    return app


if __name__ == '__main__':
    config = get_config()
    app = create_app()
    app.run(
        host=config.HOST,
        port=config.PORT,
        debug=config.DEBUG
    )
