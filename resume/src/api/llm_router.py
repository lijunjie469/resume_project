"""大模型 KEY 管理接口"""
import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

from src.database.models.llm_provider_model import LLMProvider
from src.utils.crypto import encrypt, decrypt

logger = logging.getLogger(__name__)
llm_router = APIRouter(prefix="/api/v1")

# 预设的 3 个大模型
PRESETS = [
    {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model_name": "deepseek-chat",
    },
    {
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model_name": "gpt-4o",
    },
    {
        "name": "智谱 GLM",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model_name": "glm-4",
    },
]


class LLMProviderCreate(BaseModel):
    name: str
    api_key: str
    base_url: str
    model_name: str = ""


class LLMProviderUpdate(BaseModel):
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model_name: Optional[str] = None


# ====================== 初始化预设 ======================
async def seed_presets():
    """插入预设的 3 个大模型（仅首次）"""
    for p in PRESETS:
        exists = await LLMProvider.filter(name=p["name"], is_preset=True).exists()
        if not exists:
            await LLMProvider.create(
                name=p["name"],
                api_key="",
                base_url=p["base_url"],
                model_name=p["model_name"],
                is_preset=True,
                is_active=False,
            )
            logger.info(f"已创建预设模型：{p['name']}")


# ====================== 接口 ======================
@llm_router.get("/llm/providers", summary="获取所有大模型提供商")
async def list_providers():
    providers = await LLMProvider.all().order_by("is_preset", "id")
    return JSONResponse({
        "code": 200,
        "data": [
            {
                "id": p.id,
                "name": p.name,
                "api_key": "已设置 ***" if p.api_key else "",
                "base_url": p.base_url,
                "model_name": p.model_name,
                "is_preset": p.is_preset,
                "is_active": p.is_active,
                "is_encrypted": p.is_encrypted,
            }
            for p in providers
        ]
    })


@llm_router.post("/llm/providers", summary="添加自定义大模型")
async def create_provider(body: LLMProviderCreate):
    provider = await LLMProvider.create(
        name=body.name,
        api_key=encrypt(body.api_key),
        base_url=body.base_url,
        model_name=body.model_name,
        is_preset=False,
        is_active=False,
        is_encrypted=True,
    )
    return JSONResponse({
        "code": 200,
        "message": "添加成功",
        "data": {"id": provider.id, "name": provider.name}
    })


@llm_router.put("/llm/providers/{provider_id}", summary="更新大模型配置")
async def update_provider(provider_id: int, body: LLMProviderUpdate):
    provider = await LLMProvider.get_or_none(id=provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="提供商不存在")

    if body.api_key is not None:
        provider.api_key = encrypt(body.api_key)
        provider.is_encrypted = True
    if body.base_url is not None:
        provider.base_url = body.base_url
    if body.model_name is not None:
        provider.model_name = body.model_name
    await provider.save()

    return JSONResponse({"code": 200, "message": "更新成功"})


@llm_router.delete("/llm/providers/{provider_id}", summary="删除大模型提供商")
async def delete_provider(provider_id: int):
    provider = await LLMProvider.get_or_none(id=provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="提供商不存在")
    if provider.is_preset:
        raise HTTPException(status_code=400, detail="预设模型不可删除")

    await provider.delete()
    return JSONResponse({"code": 200, "message": "删除成功"})


@llm_router.post("/llm/providers/{provider_id}/activate", summary="激活某个大模型")
async def activate_provider(provider_id: int):
    provider = await LLMProvider.get_or_none(id=provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="提供商不存在")
    if not provider.api_key:
        raise HTTPException(status_code=400, detail="请先填写 API Key")

    # 取消所有激活，再激活当前
    await LLMProvider.filter(is_active=True).update(is_active=False)
    provider.is_active = True
    await provider.save()

    return JSONResponse({"code": 200, "message": f"已切换到 {provider.name}"})


@llm_router.post("/llm/providers/{provider_id}/test", summary="测试大模型连接")
async def test_provider(provider_id: int):
    provider = await LLMProvider.get_or_none(id=provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="提供商不存在")
    if not provider.api_key:
        raise HTTPException(status_code=400, detail="请先填写 API Key")

    try:
        import httpx
        api_key = decrypt(provider.api_key) if provider.is_encrypted else provider.api_key
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{provider.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": provider.model_name or "gpt-3.5-turbo",
                    "messages": [{"role": "user", "content": "Hi"}],
                    "max_tokens": 5,
                },
            )
            if resp.status_code == 200:
                return JSONResponse({"code": 200, "message": "连接成功"})
            else:
                return JSONResponse({"code": 400, "message": f"连接失败: HTTP {resp.status_code} {resp.text[:200]}"})
    except Exception as e:
        return JSONResponse({"code": 400, "message": f"连接失败: {str(e)}"})
