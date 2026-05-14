"""简历批量解析异步任务跟踪表"""
from tortoise import models, fields


class ParseTask(models.Model):
    """批量解析任务"""
    id = fields.IntField(pk=True, autoincrement=True, description="任务ID")

    # 任务状态: pending / processing / completed / failed / partial
    status = fields.CharField(max_length=20, default="pending", description="任务状态")

    # 进度统计
    total_files = fields.IntField(default=0, description="文件总数")
    success_count = fields.IntField(default=0, description="成功数")
    skipped_count = fields.IntField(default=0, description="跳过数（重复）")
    failed_count = fields.IntField(default=0, description="失败数")

    # 结果存为 JSON
    results_json = fields.TextField(default="[]", description="处理结果明细 JSON")

    # 错误信息
    error_message = fields.TextField(default="", description="全局错误信息")

    create_time = fields.DatetimeField(auto_now_add=True, description="创建时间")
    update_time = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "parse_task"
        table_description = "简历批量解析异步任务"
