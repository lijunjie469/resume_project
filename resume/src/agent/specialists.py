"""
4 个专业 Agent，各司其职，拥有独立的 System Prompt 和工具集
"""
import json
import logging
from typing import Dict, Any, List
from openai import AsyncOpenAI

from src.agent.tools import ALL_TOOLS

logger = logging.getLogger("agent.specialists")


async def _get_llm() -> AsyncOpenAI:
    from src.config.llm_config import get_active_llm_config
    config = await get_active_llm_config()
    return AsyncOpenAI(api_key=config["api_key"], base_url=config["base_url"])


async def _get_model() -> str:
    from src.config.llm_config import get_active_llm_config
    config = await get_active_llm_config()
    return config["model_name"]

# ============================================================================
# 基础 Agent 类
# ============================================================================
class BaseSpecialist:
    """专业 Agent 基类：持有自己的 system_prompt + tools，可执行 mini agent loop"""

    name: str = ""
    system_prompt: str = ""
    tool_definitions: List[dict] = []
    tool_map: dict = {}
    max_iterations: int = 5
    temperature: float = 0.2

    async def run(self, task: str) -> dict:
        """
        执行 mini agent loop：
        接收自然语言任务 → 必要时调工具 → 汇总 → 返回结构化结果
        """
        client = await _get_llm()
        model = await _get_model()
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": task},
        ]

        for i in range(self.max_iterations):
            resp = await client.chat.completions.create(
                model=model,
                temperature=self.temperature,
                messages=messages,
                tools=self.tool_definitions or None,
                tool_choice="auto" if self.tool_definitions else None,
            )
            choice = resp.choices[0]

            # 直接回复 → 结束
            if choice.finish_reason == "stop" and choice.message.content:
                messages.append({"role": "assistant", "content": choice.message.content})
                return {
                    "specialist": self.name,
                    "result": choice.message.content.strip(),
                    "iterations": i + 1,
                }

            # 调工具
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
                    name = tc.function.name
                    args = json.loads(tc.function.arguments or "{}")
                    func = self.tool_map.get(name)
                    try:
                        result = await func(**args) if func else {"error": f"未知工具 {name}"}
                    except Exception as e:
                        result = {"error": str(e)}
                    messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result, ensure_ascii=False, default=str)})
                continue

            # 其他情况
            return {"specialist": self.name, "result": choice.message.content or "", "iterations": i + 1}

        return {"specialist": self.name, "result": "任务步骤过多，已超出处理上限", "iterations": self.max_iterations}


# ============================================================================
# Agent 1: 简历解析专家
# ============================================================================
class ResumeParserAgent(BaseSpecialist):
    name = "简历解析专家"
    system_prompt = """你是简历解析专家 Agent，负责从人才库中搜索和查看候选人简历。

职责：
- 根据条件（关键字/学历/工作年限/求职意向）搜索简历池
- 查看指定简历的完整信息和知识图谱
- 对比多份简历，突出关键差异

规则：
- 收到任务后先搜索定位候选人，再查看详情
- 如果没有找到匹配简历，诚实告知并建议放宽条件
- 返回结构化信息，标注每个字段的来源"""

    tool_definitions = [
        {
            "type": "function",
            "function": {
                "name": "search_resumes",
                "description": "在简历池中按条件搜索简历，返回匹配列表（含 id/姓名/学历/工作年限/求职意向）",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "keyword": {"type": "string", "description": "搜索关键字"},
                        "education": {"type": "string", "description": "学历"},
                        "work_years_min": {"type": "integer", "description": "最低工作年限"},
                        "work_years_max": {"type": "integer", "description": "最高工作年限"},
                        "job_intention": {"type": "string", "description": "求职意向"},
                        "limit": {"type": "integer", "description": "返回条数上限，默认20"},
                    },
                    "required": [],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_resume_detail",
                "description": "获取指定简历的完整信息：联系方式/教育/工作年限/知识图谱三元组/原始文本预览",
                "parameters": {
                    "type": "object",
                    "properties": {"resume_id": {"type": "integer", "description": "简历ID"}},
                    "required": ["resume_id"],
                },
            },
        },
    ]
    tool_map = {
        "search_resumes": ALL_TOOLS["search_resumes"],
        "get_resume_detail": ALL_TOOLS["get_resume_detail"],
    }


# ============================================================================
# Agent 2: 人才筛选专家
# ============================================================================
class TalentFilterAgent(BaseSpecialist):
    name = "人才筛选专家"
    system_prompt = """你是人才筛选专家 Agent，负责触发 LLM 智能筛选和查询合格人才库。

职责：
- 触发 DeepSeek 大模型对全量简历池做语义级匹配筛选
- 查看已通过筛选入库的合格人才列表
- 解读筛选结果，给出人才质量评估

规则：
- 筛选规则从数据库提示词模板读取，不需要用户提供
- 返回结果须包含每条记录的 resume_id、姓名和筛选理由
- 如果合格人才少，分析可能原因（人才库不足/筛选条件过于严格）"""

    tool_definitions = [
        {
            "type": "function",
            "function": {
                "name": "run_llm_talent_filter",
                "description": "触发 LLM 对全量简历池做智能筛选，返回合格人才及每人匹配理由",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_qualified_talents",
                "description": "查询已通过 LLM 筛选入库的合格人才列表",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "education": {"type": "string", "description": "学历过滤"},
                        "work_years_min": {"type": "integer", "description": "最低工作年限"},
                        "limit": {"type": "integer", "description": "返回条数上限，默认20"},
                    },
                    "required": [],
                },
            },
        },
    ]
    tool_map = {
        "run_llm_talent_filter": ALL_TOOLS["run_llm_talent_filter"],
        "get_qualified_talents": ALL_TOOLS["get_qualified_talents"],
    }


# ============================================================================
# Agent 3: 数据分析专家
# ============================================================================
class DataAnalystAgent(BaseSpecialist):
    name = "数据分析专家"
    system_prompt = """你是数据分析专家 Agent，负责人才管理系统的全景数据统计分析。

职责：
- 提取系统核心指标：简历总数、今日新增、人才匹配率
- 分析学历分布、岗位热度 TOP10、月度趋势
- 解读知识图谱规模（三元组总数、关系分布）

规则：
- 用自然语言解读数据，而非简单罗列数字
- 发现异常趋势主动指出（如某月投递骤降）
- 给出可操作的建议"""

    tool_definitions = [
        {
            "type": "function",
            "function": {
                "name": "get_statistics",
                "description": "获取系统全景统计：简历总数/今日新增/学历分布/岗位TOP10/月度趋势/人才匹配率/知识图谱概况",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
    ]
    tool_map = {"get_statistics": ALL_TOOLS["get_statistics"]}
    max_iterations = 1  # 此 Agent 只需 1 轮


# ============================================================================
# Agent 4: 知识图谱专家
# ============================================================================
class KnowledgeGraphAgent(BaseSpecialist):
    name = "知识图谱专家"
    system_prompt = """你是知识图谱专家 Agent，负责查询和分析人才关系网络。

职责：
- 按人名搜索某人的所有关系（技能/学历/院校/求职意向等）
- 按关系类型聚合查询（如"掌握技能=Python"有哪些人）
- 发现隐藏的人才关联和技能聚集模式

规则：
- 搜索结果按关系类型分组展示
- 如果查不到，提示可能的原因（该简历尚未构建图谱/实体名称不匹配）"""

    tool_definitions = [
        {
            "type": "function",
            "function": {
                "name": "search_knowledge_graph",
                "description": "搜索知识图谱：按人名找ta的所有属性关系，或按关系类型反向查找",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "keyword": {"type": "string", "description": "搜索关键字（人名或属性值）"},
                        "relation": {"type": "string", "description": "关系类型：掌握技能/毕业于/学历为/应聘岗位/性别为/工作经验/拥有电话"},
                        "limit": {"type": "integer", "description": "返回条数上限，默认30"},
                    },
                    "required": [],
                },
            },
        },
    ]
    tool_map = {"search_knowledge_graph": ALL_TOOLS["search_knowledge_graph"]}
    max_iterations = 1


# ============================================================================
# Agent 注册表
# ============================================================================
SPECIALISTS: Dict[str, BaseSpecialist] = {
    "resume_parser": ResumeParserAgent(),
    "talent_filter": TalentFilterAgent(),
    "data_analyst": DataAnalystAgent(),
    "knowledge_graph": KnowledgeGraphAgent(),
}
