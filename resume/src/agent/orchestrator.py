"""
协调器 Agent — 多智能体架构的指挥官
接收用户意图 → 分派任务给专业 Agent → 汇总结果 → 自然语言回复
"""
import json
import logging
from typing import Dict, Any, List, AsyncGenerator
from openai import AsyncOpenAI

from src.agent.specialists import SPECIALISTS

logger = logging.getLogger("agent.orchestrator")


async def _get_orch_llm() -> AsyncOpenAI:
    from src.config.llm_config import get_active_llm_config
    config = await get_active_llm_config()
    return AsyncOpenAI(api_key=config["api_key"], base_url=config["base_url"])


async def _get_orch_model() -> str:
    from src.config.llm_config import get_active_llm_config
    config = await get_active_llm_config()
    return config["model_name"]
MAX_ITERATIONS = 8
MAX_SAME_AGENT_CALLS = 2  # 同一 Agent 最多调 2 次，防止死循环

# ============================================================================
# 协调器 System Prompt
# ============================================================================
ORCHESTRATOR_PROMPT = """你是人才管理系统的总协调 Agent，负责理解用户的招聘需求，调度 4 个专业 Agent 协同完成任务。

## 你的团队

| Agent | 专长 | 何时调用 |
|-------|------|----------|
| resume_parser | 简历搜索、查看详情、多份对比 | 用户要找人、看简历、对比候选人 |
| talent_filter | 触发 LLM 智能筛选、查看合格人才 | 用户要筛选、要看合格名单 |
| data_analyst | 全景统计、趋势分析 | 用户要了解整体情况、数据概览 |
| knowledge_graph | 查询人才关系网络 | 用户查技能/院校/关系、问"谁会什么" |

## 工作流

1. **理解意图** — 分析用户真正想要什么
2. **规划步骤** — 决定调哪些 Agent，按什么顺序
3. **分派任务** — 给每个 Agent 清晰的自然语言指令（不是传参数，是描述任务）
4. **汇总结果** — 把各 Agent 返回的内容整合成连贯的回复

## 规则

- 简单问题直接调 1 个 Agent；复杂问题按顺序调多个 Agent
- 调用 Agent 时，用自然语言描述任务，不要传 JSON 参数
- 如果某个 Agent 告知无结果，如实转达并给出替代建议，**不要重复调用同一个 Agent 做相同的事**
- 每个 Agent 最多调用 2 次；如果第 1 次返回无结果或报错，换不同 Agent 或直接告知用户
- 最终回复用中文，结构化呈现（分点、对比表），但不过度格式化
- 不要编造任何数据，所有信息来自 Agent 返回结果"""

# ============================================================================
# 将 4 个 Specialist 包装成协调器的 function calling tools
# ============================================================================
SPECIALIST_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "resume_parser",
            "description": "【简历解析专家】搜索简历池、查看简历详情、对比候选人。用自然语言描述需求，如「帮我找5年经验的Python后端，本科以上，列出前3个的详细信息」。",
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {
                        "type": "string",
                        "description": "用自然语言描述的具体任务，包含搜索条件、需要查看的简历ID、对比要求等",
                    },
                },
                "required": ["task"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "talent_filter",
            "description": "【人才筛选专家】触发LLM智能筛选或查询合格人才库。用自然语言描述需求，如「触发一次全量智能筛选」或「看看已入库的合格人才，过滤学历本科以上」。",
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {
                        "type": "string",
                        "description": "用自然语言描述的具体任务",
                    },
                },
                "required": ["task"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "data_analyst",
            "description": "【数据分析专家】获取系统全景统计数据并分析趋势。用自然语言描述需求，如「现在整体情况怎么样」或「分析一下学历和岗位分布」。",
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {
                        "type": "string",
                        "description": "用自然语言描述的具体任务",
                    },
                },
                "required": ["task"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "knowledge_graph",
            "description": "【知识图谱专家】查询人才关系网络。用自然语言描述需求，如「查一下张三的技能和学历」或「看看谁会FastAPI」。",
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {
                        "type": "string",
                        "description": "用自然语言描述的具体任务",
                    },
                },
                "required": ["task"],
            },
        },
    },
]


async def _call_specialist(name: str, task: str) -> str:
    """调度某个专业 Agent 执行任务，返回其回复文本"""
    specialist = SPECIALISTS.get(name)
    if not specialist:
        return f"[错误] 未知的 Agent: {name}"

    logger.info(f"  >>> 调度 [{name}]: {task[:120]}")
    result = await specialist.run(task)

    output = result.get("result", "")
    iters = result.get("iterations", 0)
    logger.info(f"  <<< [{name}] 完成 ({iters}轮): {output[:150]}")
    return output


# ============================================================================
# 一次性对话
# ============================================================================
async def run_orchestrator(user_message: str) -> dict:
    """
    协调器主循环：
    接收用户消息 → 规划 → 调专业 Agent → 汇总 → 返回
    """
    messages = [
        {"role": "system", "content": ORCHESTRATOR_PROMPT},
        {"role": "user", "content": user_message},
    ]

    agents_called: list = []
    agent_call_count: dict = {}  # 统计每个 Agent 被调次数
    iteration = 0

    while iteration < MAX_ITERATIONS:
        iteration += 1
        logger.info(f"=== Orchestrator iteration {iteration} ===")

        resp = await orchestrator_llm.chat.completions.create(
            model=MODEL,
            temperature=0.3,
            messages=messages,
            tools=SPECIALIST_TOOLS,
            tool_choice="auto",
        )
        choice = resp.choices[0]

        # 情况 A：直接回复
        if choice.finish_reason == "stop" and choice.message.content:
            return {
                "answer": choice.message.content.strip(),
                "agents_called": agents_called,
                "iterations": iteration,
            }

        # 情况 B：调专业 Agent
        if choice.finish_reason == "tool_calls" or choice.message.tool_calls:
            tool_calls = choice.message.tool_calls

            messages.append({
                "role": "assistant",
                "content": choice.message.content or "",
                "tool_calls": [
                    {"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in tool_calls
                ],
            })

            for tc in tool_calls:
                agent_name = tc.function.name
                agent_args = json.loads(tc.function.arguments or "{}")
                task = agent_args.get("task", "")

                # 防重复：同一 Agent 超过上限则拒绝，强制协调器换策略
                agent_call_count[agent_name] = agent_call_count.get(agent_name, 0) + 1
                if agent_call_count[agent_name] > MAX_SAME_AGENT_CALLS:
                    result_text = f"[已达调用上限] {agent_name} 已被调用 {MAX_SAME_AGENT_CALLS} 次，请勿重复调用，直接用已有信息回复用户。"
                    logger.warning(f"  >>> 拒绝重复调用 [{agent_name}] (第{agent_call_count[agent_name]}次)")
                else:
                    # 调度专业 Agent
                    result_text = await _call_specialist(agent_name, task)

                agents_called.append({"agent": agent_name, "task": task[:200]})

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result_text,
                })
            continue

        # 情况 C：其他
        return {
            "answer": choice.message.content or "抱歉，无法完成该请求。",
            "agents_called": agents_called,
            "iterations": iteration,
        }

    return {
        "answer": "任务较为复杂，涉及步骤较多。请尝试将需求拆分为更小的子任务。",
        "agents_called": agents_called,
        "iterations": iteration,
    }


# ============================================================================
# 流式版本
# ============================================================================
async def run_orchestrator_stream(user_message: str) -> AsyncGenerator[str, None]:
    """流式协调器"""
    messages = [
        {"role": "system", "content": ORCHESTRATOR_PROMPT},
        {"role": "user", "content": user_message},
    ]

    iteration = 0

    while iteration < MAX_ITERATIONS:
        iteration += 1

        stream = await orchestrator_llm.chat.completions.create(
            model=MODEL,
            temperature=0.3,
            messages=messages,
            tools=SPECIALIST_TOOLS,
            tool_choice="auto",
            stream=True,
        )

        full_content = ""
        tool_calls_buffer: list = []
        current_tc = {"id": "", "function": {"name": "", "arguments": ""}}

        async for chunk in stream:
            delta = chunk.choices[0].delta if chunk.choices else None
            if delta is None:
                continue
            if delta.content:
                full_content += delta.content
                yield delta.content
            if delta.tool_calls:
                for td in delta.tool_calls:
                    if td.id and td.id != current_tc["id"]:
                        if current_tc["id"]:
                            tool_calls_buffer.append(current_tc)
                        current_tc = {"id": td.id, "function": {"name": td.function.name or "", "arguments": ""}}
                    if td.function and td.function.arguments:
                        current_tc["function"]["arguments"] += td.function.arguments

        if current_tc["id"]:
            tool_calls_buffer.append(current_tc)

        if not tool_calls_buffer:
            return

        # 调专业 Agent
        yield f"\n\n> 正在调度 {len(tool_calls_buffer)} 个专业 Agent...\n\n"

        messages.append({
            "role": "assistant",
            "content": full_content or "",
            "tool_calls": [
                {"id": tc["id"], "type": "function", "function": {"name": tc["function"]["name"], "arguments": tc["function"]["arguments"]}}
                for tc in tool_calls_buffer
            ],
        })

        for tc in tool_calls_buffer:
            agent_name = tc["function"]["name"]
            agent_args = json.loads(tc["function"]["arguments"] or "{}")
            task = agent_args.get("task", "")
            result_text = await _call_specialist(agent_name, task)
            messages.append({"role": "tool", "tool_call_id": tc["id"], "content": result_text})

        continue

    yield "\n\n任务步骤过多，请简化需求后重试。"
