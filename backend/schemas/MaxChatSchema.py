from pydantic import BaseModel, HttpUrl
from typing import Optional
from datetime import datetime

class MaxChatAccountCreate(BaseModel):
    name: str
    maxchat_url: str
    access_token: str

class MaxChatAccountUpdate(BaseModel):
    name: Optional[str] = None
    maxchat_url: Optional[str] = None
    access_token: Optional[str] = None

class MaxChatAccountResponse(BaseModel):
    id: int
    name: str
    maxchat_url: str
    access_token: str
    last_used_at: Optional[datetime] = None

    class Config:
        from_attributes = True