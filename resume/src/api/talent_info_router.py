# 原有导入保持不变
from typing import Dict, Any
import logging

from dotenv import load_dotenv
from fastapi import HTTPException, APIRouter
from fastapi.responses import JSONResponse
from src.database.models.talent_info_db_model import TalentQualified
from src.models.filter_info_model import FilterConditionComplexSearchParams
from src.models.talent_pool_model import TalentFilterConditionComplexSearchParams
from src.sercices.talent_info_services import filter_talents_by_llm, save_qualified_talents_to_db, logger, \
    TalentFilterConditionService

# ====================== 全局配置 ======================
load_dotenv()
api_talent_router = APIRouter(prefix="/api/v1")
service = TalentFilterConditionService()


# # ====================== 新增：筛选人才接口 ======================
@api_talent_router.post("/filter-by-llm", summary="大模型筛选人才池并写入优质人才表")
# async def filter_talents_api(filter_conditions: str):
async def filter_talents_api():
    """
    示例筛选条件：
    - "工作年限≥3年 且 学历本科及以上 且 应聘Python开发"
    - "年龄25-35岁 且 学历硕士 且 应聘算法工程师"
    """
    try:
        # 1. 大模型筛选人才
        # qualified_talents = await filter_talents_by_llm(filter_conditions)
        qualified_talents = await filter_talents_by_llm()

        # 2. 写入优质人才表
        # await save_qualified_talents_to_db(qualified_talents, filter_conditions)
        await save_qualified_talents_to_db(qualified_talents)

        # 3. 构造返回结果
        return JSONResponse({
            "code": 200,
            "message": f"筛选完成，共找到{len(qualified_talents)}名符合条件的人才并成功录入人才库",
            "data": {
                "total_qualified": len(qualified_talents),
                # "filter_conditions": filter_conditions,
                "qualified_talents": [
                    {
                        "resume_id": t["id"],
                        "name": t["name"],
                        "education": t["education"],
                        "work_years": t["work_years"],
                        "job_intention": t["job_intention"],
                        "filter_reason": t["filter_reason"]
                    } for t in qualified_talents
                ]
            }
        })
    except Exception as e:
        logger.error(f"筛选失败：{str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"筛选失败：{str(e)}")


# ====================== 新增：查询筛选后的人才接口 ======================
@api_talent_router.get("/talent/qualified", summary="查询筛选后的优质人才")
async def get_qualified_talents():
    # 1. 获取所有合格人才
    talents = await TalentQualified.all().filter(is_deleted=False)

    # 2. 格式化数据（自动处理时间，解决JSON序列化错误）
    result = []
    for t in talents:
        result.append({
            "id": t.id,
            "resume_id": t.resume_id,
            "name": t.name,
            "filter_id": t.filter_id,
            "filter_reason": t.filter_reason,
            # 强制把时间转成字符串，永不报错
            "create_time": t.create_time.strftime("%Y-%m-%d %H:%M:%S") if hasattr(t,
                                                                                  "create_time") and t.create_time else None,
            "update_time": t.update_time.strftime("%Y-%m-%d %H:%M:%S") if hasattr(t,
                                                                                  "update_time") and t.update_time else None,
        })

    # 3. 返回正常 JSON
    return JSONResponse({
        "code": 200,
        "msg": "success",
        "data": result
    })


# # 复杂搜索 - POST /search/complex
@api_talent_router.post("/search/complex/talent", response_model=Dict[str, Any])
async def complex_search_filters(
        params: FilterConditionComplexSearchParams
):
    return await service.complex_search(params)


# ====================== 数据库去重接口 ======================
@api_talent_router.post("/talent/clean-duplicates", summary="清理优质人才表中的重复记录")
async def clean_talent_duplicates():
    """
    扫描优质人才表，找出所有重复的人才（相同手机号的多条记录）
    保留最新的记录，删除其他的旧记录
    """
    all_talents = await TalentQualified.all().filter(is_deleted=False)

    # 按 name + phone 分组
    talent_groups: dict = {}
    for talent in all_talents:
        key = (talent.name or "", talent.phone or "")
        if not talent.phone:
            continue
        talent_groups.setdefault(key, []).append(talent)

    duplicate_groups = []
    to_delete_ids = []
    cleaned_count = 0

    for key, talents in talent_groups.items():
        if len(talents) > 1:
            sorted_talents = sorted(talents, key=lambda x: x.create_time, reverse=True)
            latest = sorted_talents[0]
            to_delete = sorted_talents[1:]

            duplicate_groups.append({
                "name": latest.name,
                "phone": latest.phone,
                "total_count": len(talents),
                "kept_id": latest.id,
                "kept_create_time": latest.create_time.strftime("%Y-%m-%d %H:%M:%S"),
                "deleted_ids": [t.id for t in to_delete],
                "deleted_count": len(to_delete)
            })

            for talent in to_delete:
                to_delete_ids.append(talent.id)
                cleaned_count += 1

    if to_delete_ids:
        await TalentQualified.filter(id__in=to_delete_ids).update(is_deleted=True)

    return JSONResponse({
        "code": 200,
        "message": f"清理完成：去重 {cleaned_count} 条",
        "data": {
            "cleaned_count": cleaned_count,
            "duplicate_groups_count": len(duplicate_groups),
            "duplicate_groups": duplicate_groups
        }
    })


# ====================== 物理清理接口 ======================
@api_talent_router.post("/talent/physical-clean", summary="物理删除所有已逻辑删除或无姓名/电话的人才")
async def physical_clean_talents():
    """物理删除 talent_qualified 表中 is_deleted=True 的记录，以及缺少姓名或电话号码的记录"""
    from tortoise.expressions import Q
    deleted_count = await TalentQualified.filter(
        Q(is_deleted=True) | Q(name__isnull=True) | Q(name='') | Q(phone__isnull=True) | Q(phone='')
    ).delete()
    return JSONResponse({
        "code": 200,
        "message": f"物理清理完成：删除了 {deleted_count} 条记录",
        "data": {"deleted_count": deleted_count}
    })
