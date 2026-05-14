"""
数据统计服务 — 汇总简历、人才、学历、岗位、知识图谱等维度数据
"""
from datetime import datetime, timedelta
from tortoise import connections
from src.database.models.talent_pool_db_model import ResumeInfo
from src.database.models.talent_info_db_model import TalentQualified
from src.database.models.kg_info_db_model import ResumeKnowledgeGraph


async def _raw_query(sql: str) -> list[dict]:
    """执行原生 SQL 并返回 dict 列表"""
    conn = connections.get("default")
    rows = await conn.execute_query_dict(sql)
    return rows


async def collect_all_stats() -> dict:
    """收集全部统计数据，打包供 LLM 使用"""
    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # ---- 简历维度 ----
    total_resumes = await ResumeInfo.filter(is_deleted=False).count()
    today_new = await ResumeInfo.filter(is_deleted=False, create_time__gte=today_start).count()

    # 月度上传趋势（最近12个月）
    resume_rows = await _raw_query(
        "SELECT DATE_FORMAT(create_time, '%Y-%m') AS month, COUNT(*) AS count "
        "FROM resume_info WHERE is_deleted=0 "
        "GROUP BY month ORDER BY month DESC LIMIT 12"
    )
    resume_trend = list(reversed(resume_rows))

    # 学历分布
    education_dist = await _raw_query(
        "SELECT education AS label, COUNT(*) AS count "
        "FROM resume_info WHERE is_deleted=0 AND education IS NOT NULL AND education!='' "
        "GROUP BY education"
    )

    # 求职意向 TOP10
    job_ranking = await _raw_query(
        "SELECT job_intention AS label, COUNT(*) AS count "
        "FROM resume_info WHERE is_deleted=0 AND job_intention IS NOT NULL AND job_intention!='' "
        "GROUP BY job_intention ORDER BY count DESC LIMIT 10"
    )

    # ---- 人才维度 ----
    total_talents = await TalentQualified.filter(is_deleted=False).count()

    talent_rows = await _raw_query(
        "SELECT DATE_FORMAT(create_time, '%Y-%m') AS month, COUNT(*) AS count "
        "FROM talent_qualified WHERE is_deleted=0 "
        "GROUP BY month ORDER BY month DESC LIMIT 12"
    )
    talent_trend = list(reversed(talent_rows))

    match_rate = round(total_talents / total_resumes * 100, 1) if total_resumes > 0 else 0.0

    # ---- 知识图谱维度 ----
    total_kg = await ResumeKnowledgeGraph.all().count()
    kg_relations = await _raw_query(
        "SELECT relation AS label, COUNT(*) AS count "
        "FROM resume_knowledge_graph "
        "GROUP BY relation ORDER BY count DESC LIMIT 10"
    )

    return {
        "summary": {
            "total_resumes": total_resumes,
            "today_new": today_new,
            "total_talents": total_talents,
            "match_rate": match_rate,
            "total_kg": total_kg,
        },
        "resume_trend": resume_trend,
        "education_distribution": education_dist,
        "job_ranking": job_ranking,
        "talent_trend": talent_trend,
        "kg_relations": kg_relations,
    }
