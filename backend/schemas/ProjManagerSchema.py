from pydantic import BaseModel
from typing import Any, Dict, List, Optional

class ProjectExperienceBase(BaseModel):
    no_sales_order: str
    customer_name: str
    project_name: str
    project_year: str
    consulting_manager_id:int
    category: str


class ProjectExperienceCreate(ProjectExperienceBase):
    pass


class ProjectExperienceUpdate(BaseModel):
    consulting_manager_id: Optional[int] = None


class ProjectExperienceResponse(ProjectExperienceBase):
    id: int
    consulting_manager_id: Optional[int]
    consulting_manager_name: Optional[str]
    class Config:
        orm_mode = True

class ImportResult(BaseModel):
    successful_imports: int
    failed_imports: int
    message : str
  