"""
路由模块
"""
from routes.auth import auth_bp
from routes.users import users_bp
from routes.workshops import workshops_bp
from routes.projects import projects_bp
from routes.project_materials import project_materials_bp
from routes.project_products import project_products_bp
from routes.materials import materials_bp
from routes.categories import categories_bp


def register_routes(app):
    """注册所有路由蓝图"""
    app.register_blueprint(auth_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(workshops_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(project_materials_bp)
    app.register_blueprint(project_products_bp)
    app.register_blueprint(materials_bp)
    app.register_blueprint(categories_bp)
