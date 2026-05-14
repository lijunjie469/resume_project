from tortoise import models, fields
from tortoise.contrib.pydantic import pydantic_model_creator


# ====================== 数据库模型 ======================
class ResumeInfo(models.Model):
    """简历信息表"""
    id = fields.IntField(pk=True, autoincrement=True, description="主键ID")
    original_filename = fields.CharField(max_length=255, null=True, description="PDF原文件名")
    raw_text = fields.TextField(null=True, description="PDF原始文本")
    name = fields.CharField(max_length=64, null=True, description="姓名")
    phone = fields.CharField(max_length=20, null=True, description="手机号")
    gender = fields.CharField(max_length=8, null=True, description="性别")
    age = fields.IntField(null=True, description="年龄")
    education = fields.CharField(max_length=32, null=True, description="学历")
    work_years = fields.IntField(null=True, description="工作年限")
    job_intention = fields.CharField(max_length=128, null=True, description="应聘岗位")
    avatar_minio_url = fields.CharField(max_length=512, null=True, description="人像图片MinIO地址")
    pdf_minio_url = fields.CharField(max_length=512, null=True, description="人像pdfMinIO地址")
    create_time = fields.DatetimeField(auto_now_add=True, description="创建时间")
    update_time = fields.DatetimeField(auto_now=True, description="更新时间")
    is_deleted = fields.BooleanField(default=False, description="逻辑删除标记")

    class Meta:
        table = "resume_info"
        table_description = "简历原始信息表"
        using = "default"  # 核心：指定使用default数据库连接


# 生成 Pydantic 模型（用于分页返回格式化）
ResumeInfo_Pydantic = pydantic_model_creator(ResumeInfo, name="ResumeInfo")
