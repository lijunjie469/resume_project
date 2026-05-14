from typing import Dict, List
import logging

logger = logging.getLogger(__name__)


def build_knowledge_graph(entities: Dict) -> List[Dict]:
    kg = []
    name = entities.get("name") or "未知人才"

    relations = [
        ("phone", "拥有电话"),
        ("gender", "性别为"),
        ("age", "年龄为"),
        ("education", "学历为"),
        ("work_years", "工作经验"),
        ("job_intention", "应聘岗位"),
        ("graduation_school", "毕业于"),
    ]

    for field, rel in relations:
        val = entities.get(field)
        if val:
            kg.append({"head": name, "relation": rel, "tail": str(val)})

    skills = entities.get("skills", [])
    for skill in skills:
        kg.append({"head": name, "relation": "掌握技能", "tail": skill})

    return kg

