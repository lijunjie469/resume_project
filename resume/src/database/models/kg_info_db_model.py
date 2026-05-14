from tortoise import models, fields


class ResumeKnowledgeGraph(models.Model):
    """简历知识图谱表（实体关系）"""
    id = fields.IntField(pk=True, autoincrement=True)
    resume_id = fields.IntField(description="关联简历ID")  # 对应 resume_info.id
    head = fields.CharField(max_length=128, description="头实体：如 张三")
    relation = fields.CharField(max_length=128, description="关系：如 毕业于")
    tail = fields.CharField(max_length=255, description="尾实体：如 清华大学")
    create_time = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "resume_knowledge_graph"
        using = "default"


