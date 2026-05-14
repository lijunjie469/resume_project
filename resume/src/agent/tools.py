"""
共享工具层 —— 7 个底层 Tool，分别配给不同的专业 Agent
"""
import json
import logging
from typing import Dict, Any, List

from src.database.models.talent_pool_db_model import ResumeInfo
from src.database.models.talent_info_db_model import TalentQualified
from src.database.models.kg_info_db_model import ResumeKnowledgeGraph
from src.database.models.filter_info_db_model import FilterDB
from src.sercices.talent_info_services import filter_talents_by_llm
from src.sercices.stats_service import collect_all_stats

logger = logging.getLogger("agent.tools")

# ============================================================================
# T1-T2: 简历解析 Agent 专用
# ============================================================================
async def search_resumes(
    keyword: str = "", education: str = "",
    work_years_min: int = 0, work_years_max: int = 99,
    job_intention: str = "", limit: int = 20,
) -> dict:
    query = ResumeInfo.filter(is_deleted=False)
    if keyword:
        query = query.filter(ResumeInfo.raw_text.icontains(keyword) | ResumeInfo.name.icontains(keyword))
    if education:
        query = query.filter(education__icontains=education)
    if work_years_min > 0:
        query = query.filter(work_years__gte=work_years_min)
    if work_years_max < 99:
        query = query.filter(work_years__lte=work_years_max)
    if job_intention:
        query = query.filter(job_intention__icontains=job_intention)

    total = await query.count()
    rows = await query.limit(limit).values(
        "id", "name", "phone", "gender", "age",
        "education", "work_years", "job_intention", "avatar_minio_url", "create_time"
    )
    for r in rows:
        if r.get("create_time"):
            r["create_time"] = r["create_time"].strftime("%Y-%m-%d %H:%M:%S")
    return {"total": total, "returned": len(rows), "items": rows}


async def get_resume_detail(resume_id: int) -> dict:
    resume = await ResumeInfo.get_or_none(id=resume_id, is_deleted=False)
    if not resume:
        return {"error": f"简历 {resume_id} 不存在或已删除"}
    kg_entries = await ResumeKnowledgeGraph.filter(resume_id=resume_id).values("head", "relation", "tail")
    return {
        "id": resume.id, "name": resume.name, "phone": resume.phone,
        "gender": resume.gender, "age": resume.age, "education": resume.education,
        "work_years": resume.work_years, "job_intention": resume.job_intention,
        "raw_text_preview": (resume.raw_text or "")[:800],
        "avatar_url": resume.avatar_minio_url,
        "knowledge_graph": list(kg_entries),
        "create_time": resume.create_time.strftime("%Y-%m-%d %H:%M:%S") if resume.create_time else None,
    }


# ============================================================================
# T3-T4: 人才筛选 Agent 专用
# ============================================================================
async def run_llm_talent_filter() -> dict:
    qualified = await filter_talents_by_llm()
    if not qualified:
        return {"total_qualified": 0, "message": "筛选完成，无符合条件的人才", "items": []}
    items = [{
        "resume_id": t.get("id"), "name": t.get("name"),
        "education": t.get("education"), "work_years": t.get("work_years"),
        "job_intention": t.get("job_intention"), "filter_reason": t.get("filter_reason", ""),
    } for t in qualified[:50]]
    return {"total_qualified": len(qualified), "items": items}


async def get_qualified_talents(education: str = "", work_years_min: int = 0, limit: int = 20) -> dict:
    query = TalentQualified.filter(is_deleted=False)
    if education:
        query = query.filter(education__icontains=education)
    if work_years_min > 0:
        query = query.filter(work_years__gte=work_years_min)
    total = await query.count()
    rows = await query.order_by("-create_time").limit(limit).values(
        "id", "resume_id", "name", "phone", "gender", "age",
        "education", "work_years", "job_intention", "filter_reason", "create_time"
    )
    for r in rows:
        if r.get("create_time"):
            r["create_time"] = r["create_time"].strftime("%Y-%m-%d %H:%M:%S")
    return {"total": total, "returned": len(rows), "items": rows}


# ============================================================================
# T5: 数据分析 Agent 专用
# ============================================================================
async def get_statistics() -> dict:
    return await collect_all_stats()


# ============================================================================
# T6: 知识图谱 Agent 专用
# ============================================================================
async def search_knowledge_graph(keyword: str = "", relation: str = "", limit: int = 30) -> dict:
    query = ResumeKnowledgeGraph.all()
    if keyword:
        query = query.filter(ResumeKnowledgeGraph.head.icontains(keyword) | ResumeKnowledgeGraph.tail.icontains(keyword))
    if relation:
        query = query.filter(relation__icontains=relation)
    total = await query.count()
    rows = await query.limit(limit).values("id", "resume_id", "head", "relation", "tail")
    return {"total": total, "returned": len(rows), "items": rows}


# ============================================================================
# 工具函数名 → 可调用对象
# ============================================================================
ALL_TOOLS: Dict[str, callable] = {
    "search_resumes": search_resumes,
    "get_resume_detail": get_resume_detail,
    "run_llm_talent_filter": run_llm_talent_filter,
    "get_qualified_talents": get_qualified_talents,
    "get_statistics": get_statistics,
    "search_knowledge_graph": search_knowledge_graph,
}
