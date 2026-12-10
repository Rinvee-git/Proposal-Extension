import httpx
from pydantic import BaseModel, ValidationError
from sqlalchemy import select

from app.core.config import settings
from app.models import AppSetting


class InstalledModel(BaseModel):
    name: str


class ModelList(BaseModel):
    models: list[InstalledModel]


def selected_model(db) -> str:
    choice = db.scalar(select(AppSetting).where(AppSetting.key == "ollama_model"))
    return choice.value["model"] if choice else settings.ollama_model


def installed_models() -> tuple[list[str], bool]:
    if not settings.ollama_base_url:
        return [], False
    try:
        with httpx.Client(timeout=5, follow_redirects=False) as client:
            response = client.get(settings.ollama_base_url.rstrip("/") + "/api/tags")
            response.raise_for_status()
            data = ModelList.model_validate(response.json())
        return sorted({model.name for model in data.models if model.name}), True
    except (httpx.HTTPError, ValueError, ValidationError):
        return [], False
