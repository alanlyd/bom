# BOM2 API 文档

## 概述

BOM2 API 是一个物料清单管理系统的后端接口，提供用户认证、项目管理、物料管理等功能。

**基础URL**: `http://localhost:5000/api`

## 认证

### JWT Token

大部分API需要在请求头中携带JWT Token进行认证：

```
Authorization: Bearer <access_token>
```

### 权限级别

- **admin**: 系统管理员，拥有所有权限
- **user**: 普通用户，权限受项目/车间角色限制

### 项目角色

- **manager**: 项目管理员，可管理成员、删除项目
- **member**: 项目成员，可编辑物料
- **viewer**: 查看者，只能查看

### 车间角色

- **manager**: 车间管理员
- **member**: 车间成员
- **viewer**: 车间查看者

---

## 统一响应格式

### 成功响应

```json
{
  "success": true,
  "code": 200,
  "message": "操作成功",
  "data": {}
}
```

### 错误响应

```json
{
  "success": false,
  "code": 400,
  "message": "错误信息",
  "errors": null
}
```

### 分页响应

```json
{
  "success": true,
  "code": 200,
  "message": "查询成功",
  "data": {
    "items": [],
    "pagination": {
      "total": 100,
      "page": 1,
      "page_size": 20,
      "total_pages": 5,
      "has_next": true,
      "has_prev": false
    }
  }
}
```

---

## 认证接口

### 用户登录

**POST** `/api/auth/login`

**请求体:**
```json
{
  "user_id": "string",
  "password": "string"
}
```

**成功响应:**
```json
{
  "success": true,
  "code": 200,
  "message": "登录成功",
  "data": {
    "access_token": "string",
    "refresh_token": "string",
    "user": {
      "user_id": "string",
      "name": "string",
      "info": "string",
      "system_authorization": "admin|user"
    }
  }
}
```

---

### 刷新令牌

**POST** `/api/auth/refresh`

**请求头:**
```
Authorization: Bearer <refresh_token>
```

**成功响应:**
```json
{
  "success": true,
  "code": 200,
  "message": "令牌刷新成功",
  "data": {
    "access_token": "string"
  }
}
```

---

### 获取当前用户信息

**GET** `/api/auth/me`

**需要认证:** 是

**成功响应:**
```json
{
  "success": true,
  "code": 200,
  "data": {
    "user": {
      "user_id": "string",
      "name": "string",
      "info": "string",
      "system_authorization": "admin|user",
      "created_at": "datetime",
      "updated_at": "datetime"
    },
    "projects": [
      {
        "project_id": "string",
        "project_name": "string",
        "status": "string",
        "role": "manager|member|viewer"
      }
    ],
    "workshops": [
      {
        "workshop_group": "int",
        "workshop_name": "string",
        "role": "manager|member|viewer"
      }
    ]
  }
}
```

---

### 修改密码

**POST** `/api/auth/change-password`

**需要认证:** 是

**请求体:**
```json
{
  "old_password": "string",
  "new_password": "string"
}
```

---

## 用户管理接口

### 获取用户列表

**GET** `/api/users`

**需要认证:** 是  
**权限要求:** admin

**查询参数:**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| page | int | 否 | 页码，默认1 |
| page_size | int | 否 | 每页数量，默认20，最大100 |
| keyword | string | 否 | 搜索关键词（用户ID或姓名） |
| system_authorization | string | 否 | 筛选系统权限 |
| is_active | bool | 否 | 筛选激活状态 |

---

### 获取用户详情

**GET** `/api/users/{user_id}`

**需要认证:** 是  
**权限要求:** admin或本人

---

### 创建用户

**POST** `/api/users`

**需要认证:** 是  
**权限要求:** admin

**请求体:**
```json
{
  "user_id": "string",
  "name": "string",
  "password": "string",
  "info": "string",
  "system_authorization": "admin|user"
}
```

---

### 更新用户

**PUT** `/api/users/{user_id}`

**需要认证:** 是  
**权限要求:** admin

**请求体:**
```json
{
  "name": "string",
  "info": "string",
  "system_authorization": "admin|user",
  "is_active": "boolean"
}
```

---

### 删除用户

**DELETE** `/api/users/{user_id}`

**需要认证:** 是  
**权限要求:** admin

---

### 重置用户密码

**POST** `/api/users/{user_id}/reset-password`

**需要认证:** 是  
**权限要求:** admin

**请求体:**
```json
{
  "new_password": "string"
}
```

---

## 车间管理接口

### 获取车间列表

**GET** `/api/workshops`

**需要认证:** 是

**查询参数:**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| page | int | 否 | 页码 |
| page_size | int | 否 | 每页数量 |
| keyword | string | 否 | 搜索关键词 |

---

### 获取车间详情

**GET** `/api/workshops/{workshop_group}`

**需要认证:** 是

---

### 创建车间

**POST** `/api/workshops`

**需要认证:** 是  
**权限要求:** admin

**请求体:**
```json
{
  "workshop_group": "int",
  "workshop_name": "string",
  "manager": "string",
  "description": "string"
}
```

---

### 更新车间

**PUT** `/api/workshops/{workshop_group}`

**需要认证:** 是  
**权限要求:** admin

**请求体:**
```json
{
  "workshop_name": "string",
  "manager": "string",
  "description": "string"
}
```

---

### 删除车间

**DELETE** `/api/workshops/{workshop_group}`

**需要认证:** 是  
**权限要求:** admin

---

### 获取车间成员

**GET** `/api/workshops/{workshop_group}/members`

**需要认证:** 是

---

### 添加车间成员

**POST** `/api/workshops/{workshop_group}/members`

**需要认证:** 是  
**权限要求:** admin

**请求体:**
```json
{
  "user_id": "string",
  "role": "manager|member|viewer"
}
```

---

### 更新车间成员角色

**PUT** `/api/workshops/{workshop_group}/members/{user_id}`

**需要认证:** 是  
**权限要求:** admin

**请求体:**
```json
{
  "role": "manager|member|viewer"
}
```

---

### 移除车间成员

**DELETE** `/api/workshops/{workshop_group}/members/{user_id}`

**需要认证:** 是  
**权限要求:** admin

---

## 项目管理接口

### 获取项目列表

**GET** `/api/projects`

**需要认证:** 是

**查询参数:**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| page | int | 否 | 页码 |
| page_size | int | 否 | 每页数量 |
| keyword | string | 否 | 搜索关键词 |
| status | string | 否 | 项目状态：active/completed/cancelled |

---

### 获取项目详情

**GET** `/api/projects/{project_id}`

**需要认证:** 是  
**权限要求:** 项目viewer或以上

---

### 创建项目

**POST** `/api/projects`

**需要认证:** 是

**请求体:**
```json
{
  "project_id": "string",
  "project_name": "string",
  "status": "active|completed|cancelled",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "description": "string"
}
```

---

### 更新项目

**PUT** `/api/projects/{project_id}`

**需要认证:** 是  
**权限要求:** 项目manager

**请求体:**
```json
{
  "project_name": "string",
  "status": "active|completed|cancelled",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "description": "string"
}
```

---

### 删除项目

**DELETE** `/api/projects/{project_id}`

**需要认证:** 是  
**权限要求:** 项目manager

---

### 获取项目成员

**GET** `/api/projects/{project_id}/members`

**需要认证:** 是  
**权限要求:** 项目viewer

---

### 添加项目成员

**POST** `/api/projects/{project_id}/members`

**需要认证:** 是  
**权限要求:** 项目manager

**请求体:**
```json
{
  "user_id": "string",
  "role": "manager|member|viewer",
  "permissions": {}
}
```

---

### 更新项目成员角色

**PUT** `/api/projects/{project_id}/members/{user_id}`

**需要认证:** 是  
**权限要求:** 项目manager

**请求体:**
```json
{
  "role": "manager|member|viewer",
  "permissions": {}
}
```

---

### 移除项目成员

**DELETE** `/api/projects/{project_id}/members/{user_id}`

**需要认证:** 是  
**权限要求:** 项目manager

---

## 项目物料接口（BOMItem）

### 获取项目物料列表

**GET** `/api/project-materials`

**需要认证:** 是

**查询参数:**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| page | int | 否 | 页码 |
| page_size | int | 否 | 每页数量 |
| project_id | string | 否 | 项目ID（非管理员必填） |
| workshop_group | int | 否 | 车间组筛选 |
| keyword | string | 否 | 搜索关键词 |

---

### 获取项目物料详情

**GET** `/api/project-materials/{project_material_id}`

**需要认证:** 是

---

### 创建项目物料

**POST** `/api/project-materials`

**需要认证:** 是  
**权限要求:** 项目member或以上

**请求体:**
```json
{
  "project_id": "string",
  "material_code": "string",
  "name": "string",
  "specification": "string",
  "unit": "string",
  "quantity": "int",
  "notes": "string",
  "workshop_group": "int"
}
```

---

### 更新项目物料

**PUT** `/api/project-materials/{project_material_id}`

**需要认证:** 是  
**权限要求:** 项目member或以上

**请求体:**
```json
{
  "material_code": "string",
  "name": "string",
  "specification": "string",
  "unit": "string",
  "quantity": "int",
  "notes": "string",
  "workshop_group": "int"
}
```

---

### 删除项目物料

**DELETE** `/api/project-materials/{project_material_id}`

**需要认证:** 是  
**权限要求:** 项目member或以上

---

### 批量创建项目物料

**POST** `/api/project-materials/batch`

**需要认证:** 是  
**权限要求:** 项目member或以上

**请求体:**
```json
{
  "project_id": "string",
  "materials": [
    {
      "material_code": "string",
      "name": "string",
      "specification": "string",
      "unit": "string",
      "quantity": "int",
      "notes": "string",
      "workshop_group": "int"
    }
  ]
}
```

---

### 获取项目物料统计

**GET** `/api/project-materials/stats/by-project/{project_id}`

**需要认证:** 是  
**权限要求:** 项目viewer

---

## 物料总表接口

### 获取物料列表

**GET** `/api/materials`

**需要认证:** 是

**查询参数:**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| page | int | 否 | 页码 |
| page_size | int | 否 | 每页数量 |
| workshop_group | int | 否 | 车间组筛选 |
| keyword | string | 否 | 搜索关键词 |
| min_quantity | int | 否 | 最小数量 |
| max_quantity | int | 否 | 最大数量 |

---

### 获取物料详情

**GET** `/api/materials/{material_id}`

**需要认证:** 是

---

### 按车间获取物料

**GET** `/api/materials/by-workshop/{workshop_group}`

**需要认证:** 是

---

### 获取物料统计

**GET** `/api/materials/stats`

**需要认证:** 是

**查询参数:**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| workshop_group | int | 否 | 车间组筛选 |

---

### 搜索物料

**GET** `/api/materials/search`

**需要认证:** 是

**查询参数:**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| q | string | 是 | 搜索关键词 |
| workshop_group | int | 否 | 车间组筛选 |
| limit | int | 否 | 返回数量限制，默认10 |

---

## 项目成品接口

### 获取项目成品列表

**GET** `/api/project-products`

**需要认证:** 是

**查询参数:**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| page | int | 否 | 页码 |
| page_size | int | 否 | 每页数量 |
| project_id | string | 否 | 项目ID |
| keyword | string | 否 | 搜索关键词 |

---

### 获取项目成品详情

**GET** `/api/project-products/{project_id}/{product_code}`

**需要认证:** 是  
**权限要求:** 项目viewer

---

### 创建项目成品

**POST** `/api/project-products`

**需要认证:** 是  
**权限要求:** 项目member或以上

**请求体:**
```json
{
  "product_code": "string",
  "project_id": "string",
  "name": "string",
  "specification": "string",
  "unit": "string",
  "quantity": "int",
  "notes": "string"
}
```

---

### 更新项目成品

**PUT** `/api/project-products/{project_id}/{product_code}`

**需要认证:** 是  
**权限要求:** 项目member或以上

**请求体:**
```json
{
  "name": "string",
  "specification": "string",
  "unit": "string",
  "quantity": "int",
  "notes": "string"
}
```

---

### 删除项目成品

**DELETE** `/api/project-products/{project_id}/{product_code}`

**需要认证:** 是  
**权限要求:** 项目member或以上

---

## 物料分类接口

### 获取分类列表

**GET** `/api/categories`

**需要认证:** 是

**查询参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| page | int | 否 | 页码 |
| page_size | int | 否 | 每页数量 |
| level | int | 否 | 分类层级筛选 |
| parent_id | int | 否 | 父分类ID筛选 |
| workshop_group | int | 否 | 车间组筛选 |
| keyword | string | 否 | 搜索关键词 |
| tree | bool | 否 | 是否返回树形结构 |

---

### 获取分类详情

**GET** `/api/categories/{category_id}`

**需要认证:** 是

---

### 根据编码获取分类

**GET** `/api/categories/by-code/{category_code}`

**需要认证:** 是

---

### 创建分类

**POST** `/api/categories`

**需要认证:** 是  
**权限要求:** admin

**请求体:**
```json
{
  "category_code": "string",
  "category_name": "string",
  "level": "int",
  "workshop_group": "int",
  "parent_id": "int",
  "full_path": "string",
  "is_leaf": "boolean",
  "description": "string"
}
```

---

### 更新分类

**PUT** `/api/categories/{category_id}`

**需要认证:** 是  
**权限要求:** admin

**请求体:**
```json
{
  "category_name": "string",
  "full_path": "string",
  "is_leaf": "boolean",
  "description": "string"
}
```

---

### 删除分类

**DELETE** `/api/categories/{category_id}`

**需要认证:** 是  
**权限要求:** admin

---

## 错误码说明

| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 201 | 创建成功 |
| 400 | 请求参数错误 |
| 401 | 未认证或认证失败 |
| 403 | 权限不足 |
| 404 | 资源不存在 |
| 500 | 服务器内部错误 |

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量（可选）

创建 `.env` 文件：

```
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=root
DB_NAME=bom2
JWT_SECRET_KEY=your-secret-key
DEBUG=True
PORT=5000
```

### 3. 启动服务

```bash
python app.py
```

### 4. 运行测试

```bash
python test_api.py
```

---

## 注意事项

1. **物料总表自动更新**: 项目物料的增删改会通过数据库触发器自动更新物料总表
2. **项目创建者**: 创建项目时，创建者自动成为项目manager
3. **权限检查**: 非管理员用户只能访问自己有权限的项目和车间数据
4. **密码安全**: 密码使用werkzeug的generate_password_hash加密存储
