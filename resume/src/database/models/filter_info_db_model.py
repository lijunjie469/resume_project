# # -------------------------- 1. Tortoise ORM 数据模型定义 --------------------------
import uuid
from tortoise import models, fields


class FilterDB(models.Model):
    """基础模型类 """
    id = fields.IntField(pk=True,autoincrement=True,description="主键")

    # 创建/更新信息
    create_by = fields.CharField(max_length=36, null=True, description="创建人")
    update_by = fields.CharField(max_length=36, null=True, description="更新人")
    create_time = fields.DatetimeField(auto_now_add=True, description="创建时间")
    update_time = fields.DatetimeField(auto_now=True, description="更新时间")

    # 逻辑删除字段
    is_deleted = fields.BooleanField(default=False, description="逻辑删除")

    # ===== 核心字段 =====
    filter_params = fields.TextField(description="关键词", default="")
    prompt_key = fields.CharField(max_length=36,description="提示词唯一标识", default="")
    status = fields.BooleanField(default=True, description="状态: True启用/False禁用")

    class Meta:
        table = "talent_filter_db"
        table_description = "人才筛选条件表"



