from typing import Optional, Dict, Any, List
import logging
from tortoise.expressions import Q
from enums import LogicOperator, ComparisonOperator
from src.database.models.filter_info_db_model import FilterDB
from src.models.filter_info_model import FilterConditionComplexSearchParams, ConditionGroup, Condition, \
    FilterConditionCreate, FilterConditionUpdate

logger = logging.getLogger(__name__)


class FilterConditionService:
    async def get_filter(self, filter_id: str) -> Optional[FilterDB]:
        """获取单个筛选条件"""
        return await FilterDB.get_or_none(id=filter_id, is_deleted=False)

    async def create_filter(self, data: FilterConditionCreate) -> FilterDB:
        """创建筛选条件"""
        return await FilterDB.create(**data.dict())

    async def update_filter(
            self,
            filter_id: str,
            data: FilterConditionUpdate
    ) -> Optional[FilterDB]:
        """更新筛选条件"""
        filter_condition = await self.get_filter(filter_id)
        if not filter_condition:
            return None

        update_data = data.dict(exclude_unset=True, exclude_none=True)
        if update_data:
            await filter_condition.update_from_dict(update_data).save()

        return filter_condition

    async def complex_search(self, params: FilterConditionComplexSearchParams) -> Dict[str, Any]:
        """复杂条件搜索筛选条件（支持嵌套AND/OR）"""
        query = FilterDB.all() if params.include_deleted else FilterDB.filter(is_deleted=False)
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
            'id', 'status', 'filter_params', 'create_by', 'update_by',
            'create_time', 'update_time', 'is_deleted'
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

        # # 使用组的逻辑操作符连接所有条件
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








# ============================================================================================
