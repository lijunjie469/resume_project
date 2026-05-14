from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import List, Dict, Optional, Any


# 响应体模型（对应数据库模型的字段映射）
class TalentQualifiedResponse(BaseModel):
    """合格人才筛选结果响应体模型"""

    # ===== 原始简历 =====
    resume_id: str = Field(..., max_length=36, description="原始简历ID")
    original_file_name: str = Field(..., max_length=200, description="原始文件名")

    # ===== MinIO文件路径 =====
    file_url: str = Field(..., max_length=500, description="PDF文件MinIO路径")
    photo_url: Optional[str] = Field(None, max_length=500, description="人像图片MinIO路径")

    # ===== 主要字段 =====
    id: str = Field(..., description="UUID")
    name: str = Field(..., max_length=50, description="姓名")
    gender: Optional[str] = Field(None, max_length=10, description="性别")
    birthday: Optional[date] = Field(None, description="出生日期")
    phone: Optional[str] = Field(None, max_length=20, description="手机号")
    email: Optional[str] = Field(None, max_length=100, description="邮箱")
    school: Optional[str] = Field(None, max_length=100, description="毕业院校")
    # education: Optional[str] = Field(None, max_length=20, description="学历")
    major: Optional[str] = Field(None, max_length=100, description="专业")
    graduation_year: Optional[int] = Field(None, description="毕业年份")
    current_company: Optional[str] = Field(None, max_length=100, description="当前公司")
    current_position: Optional[str] = Field(None, max_length=100, description="当前职位")
    work_years: Optional[float] = Field(None, description="工作年限")
    # skills: List = Field(default_factory=list, description="技能列表")  # 若需指定类型可写 List[str]
    expected_salary: Optional[str] = Field(None, max_length=50, description="期望薪资")

    # ===== 原始完整JSON =====
    full_data: Dict = Field(default_factory=dict, description="大模型提取的完整原始数据")

    # ===== 向量化 =====
    vector_id: Optional[str] = Field(None, max_length=100, description="向量ID")

    # ===== 筛选信息 =====
    filter_id: Optional[str] = Field(None, max_length=36, description="使用的筛选条件ID")
    match_score: float = Field(default=0.0, description="匹配度(0-100)")
    qualified_date: date = Field(..., description="筛选通过日期")  # auto_now_add 对应接口返回时必传

    # ===== 招聘流程状态 =====
    status: str = Field(
        default="待联系",
        max_length=20,
        description="待联系/已联系/面试中/已录用/已淘汰"
    )
    status_update_time: datetime = Field(..., description="状态更新时间")  # auto_now 对应接口返回时必传

    # ===== 备注 =====
    remarks: Optional[str] = Field(None, description="备注")
    tags: List = Field(default_factory=list, description="标签")  # 若需指定类型可写 List[str]

    create_by: Optional[str] = Field(None, max_length=36, description="创建人ID")
    update_by: Optional[str] = Field(None, max_length=36, description="更新人ID")
    create_time: Optional[datetime] = Field(None, description="创建时间")  # auto_now_add 自动生成，接口返回可选
    update_time: Optional[datetime] = Field(None, description="更新时间")  # auto_now 自动更新，接口返回可选

    # 教育经历（数组）
    education: List[Dict[str, Any]] = Field(default_factory=list, description="教育经历列表")

    # 技能（对象）
    skills: Dict[str, List[str]] = Field(default_factory=dict, description="技能对象")

    # 工作经历（数组）
    work_experience: List[Dict[str, Any]] = Field(default_factory=list, description="工作经历列表")

    # 项目经历（数组）
    project_experience: List[Dict[str, Any]] = Field(default_factory=list, description="项目经历列表")

    # 证书（数组）
    certificates: List[str] = Field(default_factory=list, description="证书列表")

    # 标签（数组）
    tags: List[str] = Field(default_factory=list, description="标签列表")

    class Config:
        """配置项：支持ORM模型实例直接转换为Pydantic模型"""
        from_attributes = True  # Pydantic v2 替代原 orm_mode = True
        json_encoders = {
            date: lambda v: v.isoformat(),  # 日期字段JSON序列化
            datetime: lambda v: v.isoformat()  # 时间字段JSON序列化
        }


# 多条件查询条件模型类
class DynamicQueryItem(BaseModel):
    relation: str  # 为 and/or/not
    field: str
    entity: str | int | float
