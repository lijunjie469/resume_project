import os
import json
import logging
from fastapi import APIRouter
from pydantic import BaseModel, Field
from openai import OpenAI
from src.sercices.stats_service import collect_all_stats

logger = logging.getLogger(__name__)
stats_router = APIRouter(prefix="/api/v1/stats", tags=["数据统计"])


def _get_client() -> OpenAI:
    from src.config.llm_config import get_active_llm_config
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        config = loop.run_until_complete(get_active_llm_config())
    except RuntimeError:
        from src.config.llm_config import _env_fallback
        config = _env_fallback()
    return OpenAI(api_key=config["api_key"], base_url=config["base_url"])


class AIChartRequest(BaseModel):
    question: str = Field("", description="用户想要的图表样式，留空则由AI自主决定")


CHART_SYSTEM_PROMPT = """你是一个精通 ECharts 和数据分析的专家。你会收到人才管理系统的统计数据，需要生成 ECharts 配置和洞察分析。

## 规则
1. 如果用户指定了图表要求，严格按要求生成。
2. 如果用户没有要求，从数据中选出最有价值的维度，用最合适的图表类型呈现。
3. echart_option 必须是合法的 ECharts option 对象。
4. 顶级必须设置 color 数组，每个数据项使用不同颜色，配色方案：
   ['#3B82F6','#10B981','#F59E0B','#EF4444','#8B5CF6','#EC4899','#06B6D4','#84CC16','#F97316','#6366F1']
   如果数据项超过10个，循环使用。
5. 饼图的每个扇区必须有独立的 itemStyle.color，不能所有扇区同色。
6. 图表要有标题、图例（legend）、tooltip。
7. 文字标签（label）要清晰可读，饼图使用 {b}: {c}（{d}%）格式。

## 返回格式（纯 JSON，无 markdown 标记）
{
  "title": "图表标题",
  "echarts_option": { ... 完整 ECharts 配置 ... },
  "insight": "数据洞察分析（2-4句话）",
  "suggestion": "行动建议（为空或1-2句话）"
}"""


@stats_router.post("/ai-chart")
async def ai_chart(req: AIChartRequest):
    """AI 驱动的图表生成接口"""
    stats = await collect_all_stats()

    user_prompt = json.dumps(stats, ensure_ascii=False, indent=2)
    if req.question.strip():
        user_prompt += f"\n\n用户要求：{req.question.strip()}"
    else:
        user_prompt += "\n\n请从数据中选出最有价值的维度，用最合适的图表类型呈现。"

    logger.info(f"AI Chart 请求: question='{req.question}'")
    c = _get_client()
    response = c.chat.completions.create(
        model=os.getenv("LLM_MODEL", "deepseek-chat"),
        messages=[
            {"role": "system", "content": CHART_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        response_format={"type": "json_object"},
    )
    content = response.choices[0].message.content

    try:
        result = json.loads(content)
    except json.JSONDecodeError:
        logger.error(f"DeepSeek 返回非 JSON: {content[:500]}")
        return {"error": "AI 返回格式异常，请重试", "raw": content[:500]}

    option = result.get("echarts_option", {})

    # 强制注入颜色方案，确保饼图每扇区不同色
    COLOR_PALETTE = [
        '#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6',
        '#EC4899', '#06B6D4', '#84CC16', '#F97316', '#6366F1',
    ]
    option.setdefault("color", COLOR_PALETTE)
    # 饼图 series 每项强制设置 itemStyle.color
    for series in option.get("series", []):
        if series.get("type") == "pie" and "data" in series:
            for i, item in enumerate(series["data"]):
                if isinstance(item, dict):
                    item.setdefault("itemStyle", {})["color"] = COLOR_PALETTE[i % len(COLOR_PALETTE)]

    return {
        "title": result.get("title", ""),
        "echarts_option": option,
        "insight": result.get("insight", ""),
        "suggestion": result.get("suggestion", ""),
    }
