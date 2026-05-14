import os
from dotenv import load_dotenv

load_dotenv()

# JWT 配置
SECRET_KEY = "talent-management-system-secret-key-2024"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

# 数据库配置（替换为你的MySQL信息）
TORTOISE_ORM = {
    "connections": {
        "default": {
            "engine": "tortoise.backends.mysql",
            "credentials": {
                "host": "127.0.0.1",
                "port": 3306,
                "user": "root",
                "password": "123456",
                "database": "talents",
                "charset": "utf8mb4"
            }
        }
    },
    "apps": {
        "models": {
            "models": ['src.database.models.talent_pool_db_model',
                       'src.database.models.talent_info_db_model',
                       'src.database.models.filter_info_db_model',
                       'src.database.models.kg_info_db_model',
                       'src.database.models.user_model',
                       'src.database.models.parse_task_db_model',
                       'src.database.models.llm_provider_model',
                       'aerich.models'],
            "default_connection": "default",
        }
    }
}
