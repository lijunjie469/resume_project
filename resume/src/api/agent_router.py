"""
Agent API 路由 — 多智能体架构入口
"""
import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

logger = logging.getLogger("agent.router")

agent_router = APIRouter(prefix="/api/v1/agent", tags=["Agent"])


class AgentChatRequest(BaseModel):
    message: str = Field(..., description="自然语言指令", min_length=1, max_length=2000)


@agent_router.post("/chat", summary="多智能体对话")
async def agent_chat(req: AgentChatRequest):
    try:
        # 延迟导入，避免启动时 import 链失败导致路由不可见
        from src.agent.orchestrator import run_orchestrator
        result = await run_orchestrator(user_message=req.message)
        return JSONResponse({"code": 200, "message": "success", "data": result})
    except Exception as e:
        logger.error(f"Agent 失败: {e}", exc_info=True)
        return JSONResponse({"code": 500, "message": str(e)}, status_code=500)
