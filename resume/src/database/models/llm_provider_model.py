"""大模型提供商配置表"""
from tortoise import models, fields


class LLMProvider(models.Model):
    """大模型 API 配置"""
    id = fields.IntField(pk=True, autoincrement=True, description="主键ID")
    name = fields.CharField(max_length=64, description="提供商名称")
    api_key = fields.CharField(max_length=256, default="", description="API Key")
    base_url = fields.CharField(max_length=256, description="API Base URL")
    model_name = fields.CharField(max_length=64, default="", description="模型名称")
    is_preset = fields.BooleanField(default=False, description="是否为预设（预设不可删除）")
    is_active = fields.BooleanField(default=False, description="当前激活的提供商")
    is_encrypted = fields.BooleanField(default=False, description="api_key 是否已加密")

    create_time = fields.DatetimeField(auto_now_add=True, description="创建时间")
    update_time = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "llm_provider"
        table_description = "大模型提供商配置"
