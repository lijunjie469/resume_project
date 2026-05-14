"""从数据库读取当前激活的大模型配置，回退到 .env"""
import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)


async def get_active_llm_config() -> dict:
    """从数据库读取 is_active=True 的配置，若无则回退 .env"""
    try:
        from src.database.models.llm_provider_model import LLMProvider
        from src.utils.crypto import decrypt
        provider = await LLMProvider.filter(is_active=True).first()
        if provider and provider.api_key:
            api_key = decrypt(provider.api_key) if provider.is_encrypted else provider.api_key
            return {
                "api_key": api_key,
                "base_url": provider.base_url,
                "model_name": provider.model_name or "deepseek-chat",
                "provider_name": provider.name,
            }
    except Exception as e:
        logger.warning(f"读取 LLM 配置失败，回退 .env: {e}")

    return {
        "api_key": os.getenv("DEEPSEEK_API_KEY", ""),
        "base_url": os.getenv("BASE_URL", "https://api.deepseek.com/v1"),
        "model_name": "deepseek-chat",
        "provider_name": "DeepSeek (.env)",
    }


def get_llm_config_sync() -> dict:
    """同步版本：从 .env 读取（用于模块初始化时不能 await 的场景）"""
    try:
        import asyncio
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # 事件循环已在运行，返回 .env 兜底
            return _env_fallback()
        return loop.run_until_complete(get_active_llm_config())
    except RuntimeError:
        return _env_fallback()


def _env_fallback() -> dict:
    return {
        "api_key": os.getenv("DEEPSEEK_API_KEY", ""),
        "base_url": os.getenv("BASE_URL", "https://api.deepseek.com/v1"),
        "model_name": "deepseek-chat",
        "provider_name": "DeepSeek (.env)",
    }
