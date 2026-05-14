from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """登录请求"""
    username: str = Field(..., description="用户名", min_length=1, max_length=64)
    password: str = Field(..., description="密码", min_length=1, max_length=128)


class TokenResponse(BaseModel):
    """Token 响应"""
    access_token: str = Field(..., description="JWT Access Token")
    token_type: str = Field("bearer", description="Token 类型")


class UserResponse(BaseModel):
    """用户信息响应"""
    id: int = Field(..., description="用户ID")
    username: str = Field(..., description="用户名")
    is_active: bool = Field(..., description="是否启用")
