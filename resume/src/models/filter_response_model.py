from pydantic import BaseModel
from typing import Any, Optional

class ResponseModel(BaseModel):
    """通用API响应模型"""
    code: int
    msg: str
    data: Optional[Any] = None