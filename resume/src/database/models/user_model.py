from tortoise import models, fields


class User(models.Model):
    """用户账号表"""
    id = fields.IntField(pk=True, autoincrement=True, description="主键ID")
    username = fields.CharField(max_length=64, unique=True, description="用户名")
    hashed_password = fields.CharField(max_length=256, description="哈希密码")
    is_active = fields.BooleanField(default=True, description="是否启用")
    create_time = fields.DatetimeField(auto_now_add=True, description="创建时间")
    update_time = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "user_account"
        table_description = "用户账号表"
        using = "default"
