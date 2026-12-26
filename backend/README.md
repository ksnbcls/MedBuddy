# MedBuddy 后端（阶段 1：基础骨架）

本目录是 MedBuddy 的 Python 后端基础骨架，技术方向为：

- Python 3.13
- FastAPI + Uvicorn
- Pydantic v2 + pydantic-settings
- SQLAlchemy 2.0（同步模式）+ PyMySQL
- MySQL 8.0.16，数据库 `medbuddy`

本阶段只提供应用入口、健康检查、数据库连接、ORM 基础和现有数据库只读验证。**不包含**登录、JWT、患者/医生/MDT 业务接口、AI 接入、支付、前端修改、自动建表或数据库迁移。

## 目录

```text
backend/
├─ app/
│  ├─ main.py                  FastAPI 应用入口
│  ├─ core/
│  │  └─ config.py             从 backend/.env 加载配置，构造数据库 URL
│  ├─ db/
│  │  ├─ base.py               DeclarativeBase
│  │  └─ session.py            Engine、SessionLocal、get_db、SELECT 1 检查
│  ├─ api/
│  │  ├─ router.py             /api 路由注册
│  │  └─ health.py             健康检查接口
│  └─ models/                  4 张核心表的 ORM 映射
├─ tests/                      配置、健康检查、数据库结构、ORM 映射测试
├─ requirements.txt            固定版本依赖
├─ pytest.ini                  测试目录配置
├─ .env.example                配置模板（不含真实密钥）
├─ .env                        本地运行配置（已 gitignore，不可提交）
├─ .gitignore
└─ README.md
```

## 1. 环境与依赖

当前 `.venv` 使用 Python 3.13.0，已安装并验证的依赖版本见 `requirements.txt`。

```powershell
cd D:\biyesheji\MedBuddy\backend
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

不要把依赖安装到全局 Python，也不要复用 `code/MDAgents-main/.venv`。

## 2. 配置

从 `.env.example` 复制生成 `backend/.env`，填写本机数据库连接信息。配置项如下：

| 变量 | 说明 | 示例/默认 |
|---|---|---|
| `APP_NAME` | OpenAPI 标题 | `MedBuddy API` |
| `APP_VERSION` | 应用版本 | `0.1.0` |
| `API_PREFIX` | API 统一前缀 | `/api` |
| `DB_HOST` | MySQL 地址 | `127.0.0.1` |
| `DB_PORT` | MySQL 端口 | `3306` |
| `DB_NAME` | 数据库名 | `medbuddy` |
| `DB_USER` | 数据库账号 | `medbuddy_app` |
| `DB_PASSWORD` | 数据库密码 | 不要提交真实值 |
| `DB_CONNECT_TIMEOUT` | 连接超时（秒） | `5` |
| `DB_POOL_SIZE` | 连接池大小 | `5` |
| `DB_MAX_OVERFLOW` | 连接池溢出数 | `10` |
| `DB_POOL_RECYCLE` | 连接回收时间（秒） | `1800` |
| `DB_POOL_TIMEOUT` | 连接池等待超时（秒） | `30` |

安全说明：

- `backend/.env` 已加入 `.gitignore`，不得提交。
- **当前本地验证阶段临时使用本机 root 账号**，仅用于本机连接现有 `medbuddy` 数据库，不属于正式部署方案。
- 阶段 1 没有创建数据库账号，也没有修改 MySQL 权限。
- 正式方案应使用最小权限的专用应用账号；该事项留待后续确认。

## 3. 启动

在 `backend` 目录执行：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- Swagger UI：http://127.0.0.1:8000/docs
- 服务健康检查：`GET http://127.0.0.1:8000/api/health`
- 数据库连接检查：`GET http://127.0.0.1:8000/api/health/db`

响应示例：

```json
{"status": "ok"}
```

```json
{"status": "ok", "database": "ok"}
```

数据库不可用时，`/api/health/db` 返回 HTTP 503：

```json
{"status": "error", "database": "unavailable"}
```

接口不会返回数据库密码、连接串、驱动异常文本或 API Key。

## 4. 测试

先确认 `backend/.env` 可用，再执行：

```powershell
cd D:\biyesheji\MedBuddy\backend
.\.venv\Scripts\python.exe -m pytest -v
```

测试只做只读检查，不会执行 INSERT、UPDATE、DELETE、CREATE、ALTER、DROP，也不会初始化角色、权限或演示账号。

如果当前 Windows 环境限制 pytest 缓存目录写入，可改为：

```powershell
.\.venv\Scripts\python.exe -m pytest -v -p no:cacheprovider
```

## 5. 数据库安全约束

- 现有 `medbuddy` 数据库共 27 张表，连接前已存在。
- 当前仅映射 4 张核心表：`account`、`patient`、`ai_consultation`、`ai_consultation_message`。
- 不使用 `Base.metadata.create_all()`。
- 不引入 Alembic。
- 不在应用启动时自动建表或初始化数据。
- 数据库结构以现有 MySQL 实例为准，前端和 SQL 文件在本阶段不做修改。
- 如果后续业务需要修改表结构，必须先单独提出并获确认。

## 6. 本阶段不包含

- 登录、注册、JWT、RBAC 实现；
- 患者、医生、医患关系、MDT、报告、支付等业务接口；
- MDAgents 适配或 DeepSeek 模型调用；
- 前端联调；
- Redis、Celery、消息队列；
- 自动创建数据库账号或修改 MySQL 权限。
