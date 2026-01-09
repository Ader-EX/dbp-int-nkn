from pydantic import BaseModel


class GrafanaAlert(BaseModel):
    status: str
    alerts: list
