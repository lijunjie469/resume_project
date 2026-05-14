from enum import Enum
# -------------------------- 2. 枚举定义（复用） --------------------------
class FilterStatusEnum:
    ENABLE = 1      # 启用
    DISABLE = 2     # 禁用
    desc = {
        ENABLE: "启用",
        DISABLE: "禁用"
    }
    all_status = [ENABLE, DISABLE]

# class FilterStatusEnum:
#     ENABLE = 1  # 启用
#     DISABLE = 2  # 禁用
#     DELETE = 3  # 逻辑删除
#     desc = {1: "启用", 2: "禁用", 3: "删除"}


class FilterFieldEnum:
    EDUCATION = "education"  # 学历
    WORK_YEARS = "work_years"  # 工作年限
    CITY = "city"  # 工作城市
    RESUME_STATUS = "resume_status"  # 简历状态
    MAJOR = "major"  # 专业
    AGE = "age"  # 年龄
    all_fields = [EDUCATION, WORK_YEARS, CITY, RESUME_STATUS, MAJOR, AGE]


class FilterOperatorEnum:
    EQ = "="  # 等于
    IN = "IN"  # 包含（多值）
    GT = ">"  # 大于
    LT = "<"  # 小于
    GTE = ">="  # 大于等于
    LTE = "<="  # 小于等于
    LIKE = "LIKE"  # 模糊匹配
    all_operators = [EQ, IN, GT, LT, GTE, LTE, LIKE]





class LogicOperator(str, Enum):
    """逻辑运算符"""
    AND = "AND"
    OR = "OR"


class ComparisonOperator(str, Enum):
    """比较运算符"""
    EQ = "eq"               # 等于
    NE = "ne"               # 不等于
    GT = "gt"               # 大于
    LT = "lt"               # 小于
    GTE = "gte"             # 大于等于
    LTE = "lte"             # 小于等于
    CONTAINS = "contains"   # 字符串包含
    IN = "in"               # 在列表中
    NOT_IN = "not_in"       # 不在列表中
    JSON_CONTAINS = "json_contains"  # JSON包含
