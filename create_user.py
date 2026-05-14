"""
快速创建用户脚本
使用方法: python create_user.py
"""
import asyncio
import sys
sys.path.insert(0, r'd:\0430resume\pythonProject2222')

from tortoise import Tortoise
from src.config.settings import TORTOISE_ORM
from src.core.security import hash_password
from src.database.models.user_model import User


async def create_user():
    # 初始化数据库
    await Tortoise.init(config=TORTOISE_ORM)
    await Tortoise.generate_schemas()

    # 创建用户
    username = "admin"
    password = "admin123"

    # 检查用户是否已存在
    existing_user = await User.get_or_none(username=username)
    if existing_user:
        print(f"✓ 用户 '{username}' 已存在")
        print(f"  用户名: {existing_user.username}")
        print(f"  状态: {'启用' if existing_user.is_active else '禁用'}")
        await Tortoise.close_connections()
        return

    # 创建新用户
    hashed_pwd = hash_password(password)
    user = await User.create(
        username=username,
        hashed_password=hashed_pwd,
        is_active=True
    )

    print("✓ 用户创建成功！")
    print(f"  用户名: {user.username}")
    print(f"  密码: {password}")
    print(f"  ID: {user.id}")
    print(f"\n现在可以用这个账号登录了！")

    await Tortoise.close_connections()


if __name__ == "__main__":
    asyncio.run(create_user())
