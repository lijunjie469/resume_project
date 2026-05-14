from fastapi import APIRouter, HTTPException, Depends

from src.core.security import verify_password, create_access_token, get_current_user
from src.database.models.user_model import User
from src.models.auth_model import LoginRequest, TokenResponse, UserResponse

auth_router = APIRouter(prefix="/api/v1/auth", tags=["认证管理"])


@auth_router.post("/login", response_model=TokenResponse, summary="用户登录")
async def login(data: LoginRequest):
    user = await User.get_or_none(username=data.username, is_active=True)
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    access_token = create_access_token(data={"sub": str(user.id)})
    return TokenResponse(access_token=access_token)


@auth_router.get("/me", response_model=UserResponse, summary="获取当前用户信息")
async def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse(id=current_user.id, username=current_user.username, is_active=current_user.is_active)
