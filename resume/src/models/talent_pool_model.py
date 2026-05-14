from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Union, Any
from datetime import datetime
from enums import LogicOperator, ComparisonOperator

# ====================== 数据校验模型 ======================
class ResumeSchema(BaseModel):
    """简历字段校验规则"""
    name: str = Field(None, description="姓名，纯中文")
    phone: str = Field(None, description="手机号，仅数字")
    gender: str = Field(None, description="性别，男/女")
    age: int = Field(None, description="年龄，整数")
    education: str = Field(None, description="学历，大专/本科/大学本科/硕士/博士/高中/中专")
    work_years: int = Field(None, description="工作年限，整数")
    job_intention: str = Field(None, description="应聘岗位/求职意向")


# 定义LLM筛选结果的模型
class QualifiedTalentItem(BaseModel):
    resume_id: int = Field(description="简历ID（与resume_info表的id一致）")
    filter_reason: str = Field(description="筛选通过的原因")


class TalentLLMFilterResult(BaseModel):
    qualified_talents: List[QualifiedTalentItem] = Field(description="符合条件的人才列表")
    total_qualified: int = Field(description="符合条件的总人数")


class TalentCondition(BaseModel):
    """单个条件模型"""
    field: str = Field(..., description="字段名")
    operator: ComparisonOperator = Field(..., description="操作符")
    value: Any = Field(..., description="值")
    logic: LogicOperator = Field(LogicOperator.AND, description="与上一个条件的逻辑关系")


class TalentConditionGroup(BaseModel):
    """条件组模型（支持嵌套）"""
    logic: LogicOperator = Field(LogicOperator.AND, description="组内条件的逻辑关系")
    conditions: List[Union[TalentCondition, "TalentConditionGroup"]] = Field(..., description="条件列表")


class TalentFilterConditionComplexSearchParams(BaseModel):
    """筛选条件复杂搜索参数Schema"""
    condition_group: Optional[TalentConditionGroup] = Field(None, description="复合条件组")
    page: int = Field(1, description="页码", ge=1)
    page_size: int = Field(20, description="每页数量", ge=1, le=100)
    order_by: str = Field("create_time", description="排序字段")
    order_dir: str = Field("DESC", description="排序方向")





# -------------------------- 5. 请求/响应模型（复用） --------------------------
class TalentResponseModel(BaseModel):
    code: int = Field(description="响应码 200-成功 500-失败")
    msg: str = Field(description="响应信息")
    data: Optional[Dict] = Field(description="响应数据")


class TalentFilterItemRequest(BaseModel):
    filter_field: str = Field(description="筛选字段（如education）")
    filter_operator: str = Field(description="运算符（如IN）")
    filter_value: str = Field(description="筛选值（多值用逗号分隔）")
    sort_num: int = Field(default=0, description="排序号")


class TalentFilterAddRequest(BaseModel):
    filter_name: str = Field(description="筛选条件名称")
    create_user: str = Field(description="创建人")
    filter_status: int = Field(default=1, description="状态 1-启用 2-禁用")
    remark: str = Field(default="", description="备注")
    item_list: List[TalentFilterItemRequest] = Field(description="筛选明细列表")


class TalentFilterUpdateRequest(BaseModel):
    filter_id: int = Field(description="筛选条件ID")
    update_user: str = Field(description="修改人")
    filter_name: Optional[str] = Field(default=None, description="新名称")
    filter_status: Optional[int] = Field(default=None, description="新状态")
    remark: Optional[str] = Field(default=None, description="新备注")
    item_list: Optional[List[TalentFilterItemRequest]] = Field(default=None, description="新的筛选明细列表")


class TalentFilterDeleteRequest(BaseModel):
    filter_id: int = Field(description="筛选条件ID")
    update_user: str = Field(description="修改人")


class TalentFilterItem(BaseModel):
    field: str
    value: str


class TalentFilterPageQuery(BaseModel):
    filter_name: Optional[str] = Field(default=None, description="筛选名称（模糊）")
    filter_status_list: Optional[List[int]] = Field(default=None, description="状态列表（如[1,2]）")
    filter_field: Optional[str] = Field(default=None, description="筛选字段")
    filter_value: Optional[str] = Field(default=None, description="筛选值")
    start_time: Optional[str] = Field(default=None, description="创建开始时间（格式：2026-01-01）")
    end_time: Optional[str] = Field(default=None, description="创建结束时间（格式：2026-03-31）")
    page_num: int = Field(default=1, description="页码")
    page_size: int = Field(default=10, description="页大小")


#==================================================================================


class TalentFilterConditionBase(BaseModel):
    """筛选条件基础Schema"""
    filter_params: Optional[str] = Field(default="", description="过滤条件参数")
    # prompt_params: Optional[str] = Field(default="", description="提示词参数")
    status: bool = Field(True, description="状态: True启用/False禁用")


class TalentFilterConditionResponse(TalentFilterConditionBase):
    """筛选条件响应Schema"""
    id: int = Field(..., description="UUID")
    create_time: datetime = Field(..., description="创建时间")
    update_time: datetime = Field(..., description="更新时间")

    class Config:
        from_attributes = True


class TalentFilterConditionCreate(TalentFilterConditionBase):
    """创建筛选条件请求Schema"""
    create_by: Optional[str] = Field(None, description="创建人")
    update_by: Optional[str] = Field(None, description="更新人")
    filter_params: str = Field(..., description="过滤条件参数")
    prompt_key: str = Field(..., description="过滤条件参数")

    @validator('filter_params')
    def validate_filter_params(cls, v):
        if not v or v.strip() == "":
            raise ValueError('filter_params cannot be empty')
        return v


class TalentFilterConditionUpdate(BaseModel):
    """更新筛选条件请求Schema"""
    filter_params: Optional[str] = Field(None, description="过滤条件参数")
    create_by: Optional[str] = Field(None, description="创建人")
    update_by: Optional[str] = Field(None, description="更新人")
    # prompt_params: Optional[str] = Field(None, description="提示词参数")
    status: Optional[bool] = Field(None, description="状态: True启用/False禁用")


class TalentFilterConditionSearchParams(BaseModel):
    """筛选条件简单搜索参数Schema"""
    status: Optional[bool] = Field(None, description="是否启用")
    has_prompt: Optional[bool] = Field(None, description="是否有提示词")
    filter_key: Optional[str] = Field(None, description="要搜索的filter_params中的键")
    filter_value: Optional[Any] = Field(None, description="要搜索的值")
    page: int = Field(1, description="页码", ge=1)
    page_size: int = Field(20, description="每页数量", ge=1, le=100)
    order_by: str = Field("create_time", description="排序字段")
    order_dir: str = Field("DESC", description="排序方向 ASC/DESC")
