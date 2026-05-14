from typing import Dict, Any

from src.models.filter_info_model import \
    FilterConditionComplexSearchParams, FilterConditionResponse, FilterConditionCreate, \
    FilterConditionUpdate, FilterConditionSearchParams, ConditionGroup
from src.models.talent_pool_model import TalentFilterConditionComplexSearchParams
from src.sercices.filter_condition_service import FilterConditionService
from fastapi import APIRouter, HTTPException, Query

from src.sercices.talent_info_services import TalentFilterConditionService

# -------------------------- 6. 异步接口实现 --------------------------
filter_router = APIRouter(prefix="/api/v1")
service = FilterConditionService()


# 创建 - POST /
@filter_router.post("/", response_model=FilterConditionResponse, summary="添加条件")
async def create_filter(data: FilterConditionCreate):
    """创建筛选条件"""
    return await service.create_filter(data)


# 删除 - DELETE /item/{id}
@filter_router.delete("/item/{filter_id}", summary="删除")
async def delete_filter(
        filter_id: str,
        permanent: bool = Query(False, description="是否永久删除")
):
    """删除筛选条件"""
    success = await service.delete_filter(filter_id, permanent)
    if not success:
        raise HTTPException(status_code=404, detail="筛选条件不存在")
    return {"message": "删除成功", "id": filter_id}


# 更新 - PUT /item/{id}
@filter_router.put("/item/{filter_id}", response_model=FilterConditionResponse, summary="更新")
async def update_filter(
        filter_id: str,
        data: FilterConditionUpdate
):
    """更新筛选条件"""
    filter_condition = await service.update_filter(filter_id, data)
    if not filter_condition:
        raise HTTPException(status_code=404, detail="筛选条件不存在")
    return filter_condition


@filter_router.put("/item/restore/{filter_id}", summary="逻辑删除的恢复")
async def restore_filter(filter_id: str):
    """
    恢复逻辑删除的筛选条件
    - 只能恢复【逻辑删除】的数据
    - 物理删除的数据无法恢复
    """
    success = await service.restore_filter(filter_id)

    if not success:
        raise HTTPException(
            status_code=404,
            detail="筛选条件不存在 或 未被删除，无法恢复"
        )

    return {
        "message": "恢复成功",
        "id": filter_id
    }


@filter_router.post("/search/complex", response_model=Dict[str, Any])
async def complex_search_filters(
        params: FilterConditionComplexSearchParams
):
    return await service.complex_search(params)
