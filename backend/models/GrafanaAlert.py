from datetime import datetime
from pydantic import BaseModel
from sqlalchemy import Column, DateTime, Integer, String

from database import Base


class MaxChatAccounts(Base):
    __tablename__ = "maxchat_accounts"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=True)
    maxchat_url = Column(String(150), nullable=False)
    access_token = Column(String(150), nullable=False)
    last_used_at = Column(DateTime, nullable=True, default=None)

class GrafanaAlert(BaseModel):
    status: str
    alerts: list
