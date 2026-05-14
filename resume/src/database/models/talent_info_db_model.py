from tortoise import models, fields


# 新增/补全TalentQualified模型（目标人才表）
class TalentQualified(models.Model):
    id = fields.IntField(pk=True, autoincrement=True)
    resume_id = fields.IntField(null=False, description="关联的简历ID")
    filter_id = fields.IntField(null=True, description="关联筛选规则ID（TalentFilterDB.filter_id）")
    name = fields.CharField(max_length=50, null=True, description="姓名")
    phone = fields.CharField(max_length=20, null=True, description="手机号")
    gender = fields.CharField(max_length=10, null=True, description="性别")
    age = fields.IntField(null=True, description="年龄")
    education = fields.CharField(max_length=20, null=True, description="学历")
    major = fields.CharField(max_length=100, null=True, description="专业")
    graduation_school = fields.CharField(max_length=200, null=True, description="毕业院校")
    work_years = fields.IntField(null=True, default=0, description="工作年限")
    job_intention = fields.CharField(max_length=100, null=True, description="应聘岗位")
    avatar_minio_url = fields.CharField(max_length=500, null=True, description="头像MinIO地址")
    pdf_minio_url = fields.CharField(max_length=500, null=True, description="PDF MinIO地址")
    filter_reason = fields.TextField(null=True, description="筛选通过原因")
    filter_conditions = fields.TextField(null=True, description="筛选条件")
    create_time = fields.DatetimeField(auto_now_add=True, description="筛选时间")
    is_deleted = fields.BooleanField(default=False, description="逻辑删除标记")

    class Meta:
        table = "talent_qualified"
        table_description = "符合条件的优质人才表"
        indexes = [
            ("filter_id",),  # 按筛选规则查询
            ("create_time",),  # 按选拔日期查询
            ("name",),  # 按姓名查询
            ("major",),  # 按专业查询
            ("graduation_school",)  # 按毕业院校查询
        ]
        unique_together = (("filter_id", "resume_id"),)  # 避免同一简历重复匹配同一规则




