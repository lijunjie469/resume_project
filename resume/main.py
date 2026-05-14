from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from starlette.middleware.cors import CORSMiddleware
from tortoise.contrib.fastapi import register_tortoise
from src.config.settings import TORTOISE_ORM
from src.api.talent_pool_router import api_router
from src.api.talent_info_router import api_talent_router
from src.api.filter_condition_router import filter_router
from src.api.auth_router import auth_router
from src.api.stats_router import stats_router
from src.api.agent_router import agent_router
from src.api.llm_router import llm_router, seed_presets
from src.database.models.user_model import User
from src.core.security import hash_password

# ====================== 全局配置 ======================
app = FastAPI(
    title="人才管理系统 — AI 智能招聘平台",
    version="2.0",
    description="LLM 驱动的简历解析、智能筛选、知识图谱、AI 图表 + Agent 智能助手",
)

# ====================== 初始化 ======================
register_tortoise(
    app,
    config=TORTOISE_ORM,
    generate_schemas=True,
    add_exception_handlers=True
)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境中应指定具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 注册路由
app.include_router(auth_router, tags=["认证管理"])
app.include_router(stats_router, tags=["数据统计"])
app.include_router(filter_router,tags=["筛选条件管理"])
app.include_router(api_router,tags=["简历入库"])
app.include_router(api_talent_router,tags=["简历筛选入人才库和查询"])
app.include_router(agent_router,tags=["Agent 智能助手"])
app.include_router(llm_router, tags=["大模型管理"])

# 自定义 OpenAPI 文档生成，优化文件上传字段显示
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title="人才管理系统 — AI 智能招聘平台",
        version="2.0",
        description="LLM 驱动的简历解析、智能筛选、知识图谱、AI 图表 + Agent 智能助手",
        routes=app.routes,
    )

    # 修复文件上传端点的 OpenAPI 文档
    paths_to_fix = [
        "/api/v1/resume/batch-parse-and-save",
        "/api/v1/resume/upload",
        "/api/v1/resume/test-upload"
    ]

    for path in paths_to_fix:
        if path in openapi_schema.get("paths", {}):
            post_op = openapi_schema["paths"][path].get("post", {})
            if "requestBody" in post_op:
                # 简化为直接的文件数组，不显示 "Add string item"
                post_op["requestBody"]["content"] = {
                    "multipart/form-data": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "files": {
                                    "type": "array",
                                    "items": {
                                        "type": "string",
                                        "format": "binary"
                                    }
                                }
                            },
                            "required": ["files"]
                        }
                    }
                }

    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi


@app.on_event("startup")
async def startup():
    await seed_presets()
    # 创建默认用户
    default_user = await User.get_or_none(username="admin")
    if not default_user:
        await User.create(
            username="admin",
            hashed_password=hash_password("admin123"),
            is_active=True
        )
        print("✓ 默认用户已创建: admin / admin123")


# ====================== 运行服务 ======================
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app="main:app", host="127.0.0.1", port=8000, reload=True)
