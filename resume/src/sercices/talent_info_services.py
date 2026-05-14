# ====================== 新增：大模型筛选核心函数 ======================
from langchain.output_parsers import OutputFixingParser
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate

from src.database.models.filter_info_db_model import FilterDB
from src.models.filter_info_model import ConditionGroup, FilterConditionComplexSearchParams, FilterConditionUpdate, \
    FilterConditionCreate, Condition
from src.models.talent_pool_model import TalentLLMFilterResult, TalentFilterConditionCreate, TalentFilterConditionUpdate, \
    TalentFilterConditionComplexSearchParams, TalentConditionGroup, TalentCondition
from src.sercices.talent_pool_services import get_llm_client
from enums import LogicOperator, ComparisonOperator
from typing import Dict, Any
from src.database.models.talent_info_db_model import TalentQualified
from src.database.models.talent_pool_db_model import ResumeInfo
from fastapi import HTTPException
from typing import List, Optional
from tortoise.expressions import Q  # 导入Q对象实现复杂条件
# from src.models.filter_info_model import ConditionGroup, Condition
# 新增：添加日志（关键！用于排查数据流向）
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# 初始化日志（便于调试）
logging.basicConfig(level=logging.INFO)


# async def filter_talents_by_llm(filter_conditions: str) -> List[Dict]:
async def filter_talents_by_llm() -> List[Dict]:
    """
    从人才池（ResumeInfo）筛选符合条件的人才
    :param filter_conditions: 自然语言筛选条件（如"工作年限≥3年 且 学历本科及以上 且 应聘Python开发"）
    :return: 符合条件的人才字典列表
    """
    # ================================================================================================
    # 步骤1：读取人才池所有数据
    talent_pool = await ResumeInfo.all().values(
        "id", "name", "age", "education", "work_years",
        "job_intention", "avatar_minio_url", "pdf_minio_url"
    )
    if not talent_pool:
        logger.warning("人才池（resume_info）无数据")
        return []

    # 步骤2：拼接人才数据
    talents_text = ""
    for idx, talent in enumerate(talent_pool):
        talents_text += f"""
        人才{idx + 1}：
        简历ID：{talent['id'] or 0}
        姓名：{talent['name'] or '未知'}
        年龄：{talent['age'] or '未知'}
        学历：{talent['education'] or '未知'}
        工作年限：{talent['work_years'] or 0}年
        应聘岗位：{talent['job_intention'] or '未知'}
        ---
        """

    # ==============================================================================
    #  核心改造：从数据库读取提示词
    # ==============================================================================
    try:
        prompt_config = await FilterDB.get(prompt_key="filter_talent_prompt")
        '''1. 只输出符合条件的人才。
2. 必须严格按照指定的 JSON 格式输出，不要多余解释、不要额外文字。
3. 必须包含 resume_id（简历ID）和 filter_reason（筛选理由）。
4. 如果没有符合条件的人才，返回空列表。'''
        template_content = prompt_config.filter_params
    except Exception as e:
        logger.error(f"读取提示词失败：{str(e)}")
        raise HTTPException(status_code=500, detail="提示词配置不存在，请先在后台添加")

    # 步骤3：LLM 解析器（不变）
    parser = JsonOutputParser(pydantic_object=TalentLLMFilterResult)
    fixing_parser = OutputFixingParser.from_llm(
        llm=await get_llm_client(),
        parser=parser,
        max_retries=3
    )

    # =======================
    #  使用从数据库加载的提示词
    # =======================

    '''请严格按照以下要求筛选人才池中的人才，并返回标准JSON格式结果：
    人才池数据：{talents_text}### 强制要求 ###1. 仅返回JSON字符串，无任何多余文字（如```json、注释、说明）；
    2. JSON结构必须包含：- qualified_talents：数组，每个元素包含resume_id（整数，对应人才的简历ID）、filter_reason（字符串）；- total_qualified：整数，qualified_talents的长度；
    3. resume_id必须与人才池中的简历ID完全一致（纯数字）；
    4. 无符合条件人才时，qualified_talents为空数组，total_qualified为0；
    5. filter_reason需简要说明该人才符合条件的原因（如：工作年限4年≥3年，学历本科，应聘Python开发）。
    {format_instructions}
    '''

    prompt = PromptTemplate(
        template=template_content,  # 从数据库来
        # input_variables=["filter_conditions", "talents_text"],
        input_variables=["talents_text"],
        partial_variables={"format_instructions": parser.get_format_instructions()}
    )

    # 步骤4：调用 LLM（自动修复JSON）
    input_prompt = prompt.format(
        # filter_conditions=filter_conditions,
        talents_text=talents_text
    )
    logger.info(f"LLM提示词：{input_prompt[:500]}...")

    try:
        llm_result = await fixing_parser.ainvoke(input_prompt)
    except Exception as e:
        logger.error(f"大模型解析错误：{str(e)}")
        raise HTTPException(status_code=500, detail="大模型筛选失败，请稍后重试")

    logger.info(f"LLM筛选结果：{llm_result}")

    # 步骤5：匹配结果（不变）
    # 将 Pydantic 模型转换为字典
    if hasattr(llm_result, 'model_dump'):
        llm_result_dict = llm_result.model_dump()
    elif hasattr(llm_result, 'dict'):
        llm_result_dict = llm_result.dict()
    else:
        llm_result_dict = llm_result if isinstance(llm_result, dict) else {}

    qualified_talents_list = llm_result_dict.get("qualified_talents", [])
    qualified_resume_ids = []
    for item in qualified_talents_list:
        try:
            rid = int(item.get("resume_id", 0))
            if rid > 0:
                qualified_resume_ids.append(rid)
        except:
            continue

    qualified_talents = []
    for talent in talent_pool:
        tid = talent["id"]
        if tid in qualified_resume_ids:
            reason = "无"
            for item in qualified_talents_list:
                try:
                    if int(item.get("resume_id")) == tid:
                        reason = item.get("filter_reason", "无")
                        break
                except:
                    continue
            talent["filter_reason"] = reason
            # talent["filter_conditions"] = filter_conditions
            qualified_talents.append(talent)

    logger.info(f"筛选完成，符合条件人数：{len(qualified_talents)}")
    return qualified_talents


# ===============================================================================================
async def save_qualified_talents_to_db(qualified_talents: List[Dict]):
    """
    将筛选后的人才写入目标表（TalentQualified）
    :param qualified_talents: 符合条件的人才字典列表
    # :param filter_conditions: 筛选条件
    """
    if not qualified_talents:
        logger.warning("无符合条件的人才，无需写入数据库")
        return

    for talent in qualified_talents:
        resume_id = talent.get("id")
        if not resume_id:
            logger.warning("简历ID为空，跳过写入")
            continue

        # 校验：姓名和电话缺一不可
        name = talent.get("name")
        phone = talent.get("phone")
        if not name or not phone:
            logger.warning(f"跳过姓名或电话缺失的人才：resume_id={resume_id}")
            continue

        # 去重：如果已存在则更新，不存在则新增
        exists = await TalentQualified.filter(resume_id=resume_id).exists()
        talent_data = {
            "resume_id": resume_id,
            "name": talent.get("name"),
            "phone": talent.get("phone"),
            "gender": talent.get("gender"),
            "age": talent.get("age"),
            "education": talent.get("education"),
            "work_years": talent.get("work_years"),
            "job_intention": talent.get("job_intention"),
            "avatar_minio_url": talent.get("avatar_minio_url"),
            "pdf_minio_url": talent.get("pdf_minio_url"),
            "filter_reason": talent.get("filter_reason"),
            # "filter_conditions": filter_conditions
        }

        if not exists:
            await TalentQualified.create(**talent_data)
            logger.info(f"新增优质人才：resume_id={resume_id}，姓名={talent.get('name')}")
        else:
            await TalentQualified.filter(resume_id=resume_id).update(**talent_data)
            logger.info(f"更新优质人才：resume_id={resume_id}，姓名={talent.get('name')}")








class TalentFilterConditionService:
    async def complex_search(self, params: FilterConditionComplexSearchParams) -> Dict[str, Any]:
        """复杂条件搜索筛选条件（支持嵌套AND/OR）"""
        query = TalentQualified.filter(is_deleted=False)
        print('================执行')
        print('params', params)
        if params.condition_group:
            q_object = await self._build_condition_group(params.condition_group)
            if q_object:
                query = query.filter(q_object)

        print('查询条件的结果：', query.sql())

        total = await query.count()
        order_by_str = f"-{params.order_by}" if params.order_dir.upper() == "DESC" else params.order_by

        results = await query.order_by(order_by_str).offset(
            (params.page - 1) * params.page_size
        ).limit(params.page_size).values(
            'id', 'name', 'phone', 'gender', 'age',
            'education', 'work_years', 'job_intention'
        )

        total_pages = (total + params.page_size - 1) // params.page_size if total > 0 else 0

        return {
            'success': True,
            'data': results,
            'pagination': {
                'current_page': params.page,
                'page_size': params.page_size,
                'total_items': total,
                'total_pages': total_pages,
                'has_next': params.page < total_pages,
                'has_prev': params.page > 1
            }
        }





    # ========== 辅助方法 ==========
    async def _build_condition_group(self, group: ConditionGroup) -> Optional[Q]:
        """递归构建条件组"""
        q_objects = []

        for condition in group.conditions:
            if isinstance(condition, ConditionGroup):
                sub_q = await self._build_condition_group(condition)
                if sub_q:
                    q_objects.append(sub_q)
            else:
                q = await self._build_single_condition(condition)
                if q:
                    q_objects.append(q)

        print('递归获取的条件：', q_objects)

        if not q_objects:
            return None

        # 从第一个条件开始构建
        result = q_objects[0]

        # 遍历剩余的条件
        for i in range(1, len(q_objects)):
            # 获取对应的原始条件对象
            current_condition = group.conditions[i]

            # 判断当前条件类型，决定使用哪个logic
            if isinstance(current_condition, Condition):
                use_logic = current_condition.logic  # 单个条件用自己的logic
            else:
                use_logic = group.logic  # 子组用组的logic

            # 根据logic拼接
            if use_logic == LogicOperator.AND:
                result &= q_objects[i]
            else:
                result |= q_objects[i]

        # 使用组的逻辑操作符连接所有条件
        # first_q = q_objects[0]
        # for i in range(1, len(q_objects)):
        #     if group.logic == LogicOperator.AND:
        #         first_q &= q_objects[i]
        #     else:
        #         first_q |= q_objects[i]
        #
        # return first_q

        return result


    async def _build_single_condition(self, cond: Condition) -> Optional[Q]:
        """构建单个条件"""
        field, op, value = cond.field, cond.operator, cond.value

        # 尝试自动转换数据类型
        processed_value = self._convert_field_value(field, value)
        # 处理普通字段
        op_map = {
            ComparisonOperator.EQ: (field, processed_value),
            ComparisonOperator.NE: (f"{field}__not", processed_value),
            ComparisonOperator.GT: (f"{field}__gt", processed_value),
            ComparisonOperator.LT: (f"{field}__lt", processed_value),
            ComparisonOperator.GTE: (f"{field}__gte", processed_value),
            ComparisonOperator.LTE: (f"{field}__lte", processed_value),
            ComparisonOperator.CONTAINS: (f"{field}__icontains", processed_value),
            ComparisonOperator.IN: (f"{field}__in", processed_value),
            ComparisonOperator.NOT_IN: (f"{field}__not_in", processed_value),
        }

        if op in op_map:
            key, val = op_map[op]
            return Q(**{key: val}) if op != ComparisonOperator.NE else ~Q(**{key: val})
        return None

    def _convert_field_value(self, field: str, value: Any) -> Any:
        """根据字段名尝试转换值的类型"""
        # 定义需要特殊处理的字段及其类型
        field_type_mapping = {
            'status': int,
            'id': int,
            'page': int,
            # 添加其他需要类型转换的字段
        }

        if field in field_type_mapping and isinstance(value, str):
            try:
                return field_type_mapping[field](value)
            except (ValueError, TypeError):
                # 转换失败则返回原值
                return value

        return value
    async def delete_filter(self, filter_id: str, permanent: bool = False) -> bool:
        """删除筛选条件"""
        filter_condition = await FilterDB.get_or_none(id=filter_id)
        if not filter_condition:
            return False

        if permanent:
            await filter_condition.delete()
        else:
            filter_condition.is_deleted = True
            await filter_condition.save()

        return True

    # ===================== 新增：逻辑恢复 =====================
    async def restore_filter(self, filter_id: str) -> bool:
        """
        逻辑恢复筛选条件
        把 is_deleted = True 改回 False
        """
        # 不管是否删除，都能查到
        filter_condition = await FilterDB.get_or_none(id=filter_id)
        if not filter_condition:
            return False

        # 只有已经被逻辑删除的才能恢复
        if not filter_condition.is_deleted:
            return False  # 本来就没删，直接返回

        # 恢复
        filter_condition.is_deleted = False
        await filter_condition.save()

        return True