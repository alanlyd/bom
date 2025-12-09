"""
BOM2 API 测试脚本

使用方法：
1. 确保API服务正在运行
2. 运行: python test_api.py

测试前请确保数据库中有初始数据：
- 至少一个用户（用于登录测试）
- 至少一个车间
"""
import requests
import json
from datetime import datetime


# 配置
BASE_URL = "http://localhost:5000"
API_URL = f"{BASE_URL}/api"

# 测试用户
TEST_USER_ID = "admin"
TEST_PASSWORD = "123456"

# 存储测试过程中的数据
test_data = {
    "access_token": None,
    "refresh_token": None,
    "created_project_id": None,
    "created_user_id": None,
    "created_material_id": None
}


def log(message, level="INFO"):
    """打印日志"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [{level}] {message}")


def test_request(method, endpoint, data=None, params=None, auth=True, expected_status=None):
    """
    执行测试请求
    
    Args:
        method: HTTP方法
        endpoint: API端点
        data: 请求体数据
        params: 查询参数
        auth: 是否需要认证
        expected_status: 期望的状态码列表
    
    Returns:
        response: 响应对象
    """
    url = f"{API_URL}{endpoint}"
    headers = {"Content-Type": "application/json"}
    
    if auth and test_data["access_token"]:
        headers["Authorization"] = f"Bearer {test_data['access_token']}"
    
    try:
        if method == "GET":
            response = requests.get(url, headers=headers, params=params)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data)
        elif method == "PUT":
            response = requests.put(url, headers=headers, json=data)
        elif method == "DELETE":
            response = requests.delete(url, headers=headers)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        # 验证状态码
        if expected_status:
            if response.status_code not in expected_status:
                log(f"FAIL: {method} {endpoint} - Expected {expected_status}, got {response.status_code}", "ERROR")
                log(f"Response: {response.text}", "ERROR")
                return None
        
        return response
    
    except Exception as e:
        log(f"FAIL: {method} {endpoint} - {str(e)}", "ERROR")
        return None


def test_health():
    """测试健康检查"""
    log("Testing: Health Check")
    response = requests.get(f"{BASE_URL}/health")
    if response.status_code == 200:
        log("PASS: Health Check", "SUCCESS")
        return True
    else:
        log(f"FAIL: Health Check - Status {response.status_code}", "ERROR")
        return False


# ==================== 认证测试 ====================

def test_login():
    """测试登录"""
    log("Testing: Login")
    response = test_request(
        "POST", "/auth/login",
        data={"user_id": TEST_USER_ID, "password": TEST_PASSWORD},
        auth=False,
        expected_status=[200]
    )
    
    if response:
        data = response.json()
        test_data["access_token"] = data["data"]["access_token"]
        test_data["refresh_token"] = data["data"]["refresh_token"]
        log(f"PASS: Login - User: {data['data']['user']['name']}", "SUCCESS")
        return True
    return False


def test_login_wrong_password():
    """测试错误密码登录"""
    log("Testing: Login with wrong password")
    response = test_request(
        "POST", "/auth/login",
        data={"user_id": TEST_USER_ID, "password": "wrong_password"},
        auth=False,
        expected_status=[401]
    )
    
    if response:
        log("PASS: Login with wrong password rejected", "SUCCESS")
        return True
    return False


def test_get_current_user():
    """测试获取当前用户信息"""
    log("Testing: Get Current User")
    response = test_request("GET", "/auth/me", expected_status=[200])
    
    if response:
        data = response.json()
        log(f"PASS: Get Current User - {data['data']['user']['name']}", "SUCCESS")
        return True
    return False


def test_refresh_token():
    """测试刷新令牌"""
    log("Testing: Refresh Token")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {test_data['refresh_token']}"
    }
    response = requests.post(f"{API_URL}/auth/refresh", headers=headers)
    
    if response.status_code == 200:
        data = response.json()
        test_data["access_token"] = data["data"]["access_token"]
        log("PASS: Refresh Token", "SUCCESS")
        return True
    else:
        log(f"FAIL: Refresh Token - Status {response.status_code}", "ERROR")
        return False


# ==================== 用户管理测试 ====================

def test_get_users():
    """测试获取用户列表"""
    log("Testing: Get Users")
    response = test_request("GET", "/users", expected_status=[200])
    
    if response:
        data = response.json()
        log(f"PASS: Get Users - Total: {data['data']['pagination']['total']}", "SUCCESS")
        return True
    return False


def test_create_user():
    """测试创建用户"""
    log("Testing: Create User")
    test_user_id = f"test_user_{datetime.now().strftime('%H%M%S')}"
    response = test_request(
        "POST", "/users",
        data={
            "user_id": test_user_id,
            "name": "测试用户",
            "password": "123456"
        },
        expected_status=[201]
    )
    
    if response:
        test_data["created_user_id"] = test_user_id
        log(f"PASS: Create User - {test_user_id}", "SUCCESS")
        return True
    return False


def test_get_user():
    """测试获取用户详情"""
    log("Testing: Get User")
    if not test_data["created_user_id"]:
        log("SKIP: No created user to get", "WARNING")
        return True
    
    response = test_request(
        "GET", f"/users/{test_data['created_user_id']}",
        expected_status=[200]
    )
    
    if response:
        log("PASS: Get User", "SUCCESS")
        return True
    return False


def test_update_user():
    """测试更新用户"""
    log("Testing: Update User")
    if not test_data["created_user_id"]:
        log("SKIP: No created user to update", "WARNING")
        return True
    
    response = test_request(
        "PUT", f"/users/{test_data['created_user_id']}",
        data={"name": "测试用户更新"},
        expected_status=[200]
    )
    
    if response:
        log("PASS: Update User", "SUCCESS")
        return True
    return False


def test_delete_user():
    """测试删除用户"""
    log("Testing: Delete User")
    if not test_data["created_user_id"]:
        log("SKIP: No created user to delete", "WARNING")
        return True
    
    response = test_request(
        "DELETE", f"/users/{test_data['created_user_id']}",
        expected_status=[200]
    )
    
    if response:
        log("PASS: Delete User", "SUCCESS")
        return True
    return False


# ==================== 车间管理测试 ====================

def test_get_workshops():
    """测试获取车间列表"""
    log("Testing: Get Workshops")
    response = test_request("GET", "/workshops", expected_status=[200])
    
    if response:
        data = response.json()
        log(f"PASS: Get Workshops - Total: {data['data']['pagination']['total']}", "SUCCESS")
        return True
    return False


# ==================== 项目管理测试 ====================

def test_create_project():
    """测试创建项目"""
    log("Testing: Create Project")
    project_id = f"TEST_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    response = test_request(
        "POST", "/projects",
        data={
            "project_id": project_id,
            "project_name": "测试项目",
            "description": "这是一个测试项目"
        },
        expected_status=[201]
    )
    
    if response:
        test_data["created_project_id"] = project_id
        log(f"PASS: Create Project - {project_id}", "SUCCESS")
        return True
    return False


def test_get_projects():
    """测试获取项目列表"""
    log("Testing: Get Projects")
    response = test_request("GET", "/projects", expected_status=[200])
    
    if response:
        data = response.json()
        log(f"PASS: Get Projects - Total: {data['data']['pagination']['total']}", "SUCCESS")
        return True
    return False


def test_get_project():
    """测试获取项目详情"""
    log("Testing: Get Project")
    if not test_data["created_project_id"]:
        log("SKIP: No created project to get", "WARNING")
        return True
    
    response = test_request(
        "GET", f"/projects/{test_data['created_project_id']}",
        expected_status=[200]
    )
    
    if response:
        log("PASS: Get Project", "SUCCESS")
        return True
    return False


def test_update_project():
    """测试更新项目"""
    log("Testing: Update Project")
    if not test_data["created_project_id"]:
        log("SKIP: No created project to update", "WARNING")
        return True
    
    response = test_request(
        "PUT", f"/projects/{test_data['created_project_id']}",
        data={"project_name": "测试项目更新", "status": "active"},
        expected_status=[200]
    )
    
    if response:
        log("PASS: Update Project", "SUCCESS")
        return True
    return False


def test_get_project_members():
    """测试获取项目成员"""
    log("Testing: Get Project Members")
    if not test_data["created_project_id"]:
        log("SKIP: No created project", "WARNING")
        return True
    
    response = test_request(
        "GET", f"/projects/{test_data['created_project_id']}/members",
        expected_status=[200]
    )
    
    if response:
        log("PASS: Get Project Members", "SUCCESS")
        return True
    return False


# ==================== 项目物料测试 ====================

def test_create_project_material():
    """测试创建项目物料"""
    log("Testing: Create Project Material")
    if not test_data["created_project_id"]:
        log("SKIP: No created project", "WARNING")
        return True
    
    # 先获取一个车间
    workshop_response = test_request("GET", "/workshops", expected_status=[200])
    if not workshop_response:
        log("SKIP: No workshops available", "WARNING")
        return True
    
    workshops = workshop_response.json()["data"]["items"]
    if not workshops:
        log("SKIP: No workshops available", "WARNING")
        return True
    
    workshop_group = workshops[0]["workshop_group"]
    
    response = test_request(
        "POST", "/project-materials",
        data={
            "project_id": test_data["created_project_id"],
            "name": "测试物料",
            "specification": "测试规格",
            "unit": "个",
            "quantity": 10,
            "workshop_group": workshop_group
        },
        expected_status=[201]
    )
    
    if response:
        data = response.json()
        test_data["created_material_id"] = data["data"]["project_material_id"]
        log(f"PASS: Create Project Material - ID: {test_data['created_material_id']}", "SUCCESS")
        return True
    return False


def test_get_project_materials():
    """测试获取项目物料列表"""
    log("Testing: Get Project Materials")
    response = test_request(
        "GET", "/project-materials",
        params={"project_id": test_data["created_project_id"]} if test_data["created_project_id"] else None,
        expected_status=[200]
    )
    
    if response:
        data = response.json()
        log(f"PASS: Get Project Materials - Total: {data['data']['pagination']['total']}", "SUCCESS")
        return True
    return False


def test_update_project_material():
    """测试更新项目物料"""
    log("Testing: Update Project Material")
    if not test_data["created_material_id"]:
        log("SKIP: No created material", "WARNING")
        return True
    
    response = test_request(
        "PUT", f"/project-materials/{test_data['created_material_id']}",
        data={"quantity": 20, "notes": "更新测试"},
        expected_status=[200]
    )
    
    if response:
        log("PASS: Update Project Material", "SUCCESS")
        return True
    return False


def test_delete_project_material():
    """测试删除项目物料"""
    log("Testing: Delete Project Material")
    if not test_data["created_material_id"]:
        log("SKIP: No created material", "WARNING")
        return True
    
    response = test_request(
        "DELETE", f"/project-materials/{test_data['created_material_id']}",
        expected_status=[200]
    )
    
    if response:
        log("PASS: Delete Project Material", "SUCCESS")
        return True
    return False


# ==================== 物料总表测试 ====================

def test_get_materials():
    """测试获取物料总表"""
    log("Testing: Get Materials")
    response = test_request("GET", "/materials", expected_status=[200])
    
    if response:
        data = response.json()
        log(f"PASS: Get Materials - Total: {data['data']['pagination']['total']}", "SUCCESS")
        return True
    return False


def test_get_material_stats():
    """测试获取物料统计"""
    log("Testing: Get Material Stats")
    response = test_request("GET", "/materials/stats", expected_status=[200])
    
    if response:
        data = response.json()
        log(f"PASS: Get Material Stats - Total: {data['data']['total_count']}", "SUCCESS")
        return True
    return False


def test_search_materials():
    """测试搜索物料"""
    log("Testing: Search Materials")
    response = test_request(
        "GET", "/materials/search",
        params={"q": "测试"},
        expected_status=[200]
    )
    
    if response:
        log("PASS: Search Materials", "SUCCESS")
        return True
    return False


# ==================== 物料分类测试 ====================

def test_get_categories():
    """测试获取物料分类"""
    log("Testing: Get Categories")
    response = test_request("GET", "/categories", expected_status=[200])
    
    if response:
        data = response.json()
        log(f"PASS: Get Categories - Total: {data['data']['pagination']['total']}", "SUCCESS")
        return True
    return False


def test_get_category_tree():
    """测试获取分类树"""
    log("Testing: Get Category Tree")
    response = test_request(
        "GET", "/categories",
        params={"tree": "true"},
        expected_status=[200]
    )
    
    if response:
        log("PASS: Get Category Tree", "SUCCESS")
        return True
    return False


# ==================== 清理测试数据 ====================

def test_delete_project():
    """测试删除项目"""
    log("Testing: Delete Project")
    if not test_data["created_project_id"]:
        log("SKIP: No created project to delete", "WARNING")
        return True
    
    response = test_request(
        "DELETE", f"/projects/{test_data['created_project_id']}",
        expected_status=[200]
    )
    
    if response:
        log("PASS: Delete Project", "SUCCESS")
        return True
    return False


# ==================== 主测试函数 ====================

def run_tests():
    """运行所有测试"""
    log("=" * 60)
    log("BOM2 API Test Suite")
    log("=" * 60)
    
    tests = [
        # 健康检查
        test_health,
        
        # 认证测试
        test_login,
        test_login_wrong_password,
        test_get_current_user,
        test_refresh_token,
        
        # 用户管理测试
        test_get_users,
        test_create_user,
        test_get_user,
        test_update_user,
        test_delete_user,
        
        # 车间管理测试
        test_get_workshops,
        
        # 项目管理测试
        test_create_project,
        test_get_projects,
        test_get_project,
        test_update_project,
        test_get_project_members,
        
        # 项目物料测试
        test_create_project_material,
        test_get_project_materials,
        test_update_project_material,
        test_delete_project_material,
        
        # 物料总表测试
        test_get_materials,
        test_get_material_stats,
        test_search_materials,
        
        # 物料分类测试
        test_get_categories,
        test_get_category_tree,
        
        # 清理测试数据
        test_delete_project,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            if test():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            log(f"FAIL: {test.__name__} - Exception: {str(e)}", "ERROR")
            failed += 1
    
    log("=" * 60)
    log(f"Test Results: {passed} passed, {failed} failed")
    log("=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    # 检查是否需要先创建测试用户
    print("\n注意：运行测试前，请确保：")
    print(f"1. API服务正在运行 ({BASE_URL})")
    print(f"2. 数据库中存在测试用户 (user_id: {TEST_USER_ID}, password: {TEST_PASSWORD})")
    print("3. 数据库中至少有一个车间\n")
    
    input("按Enter键开始测试...")
    
    success = run_tests()
    exit(0 if success else 1)
