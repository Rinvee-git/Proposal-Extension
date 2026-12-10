from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.config import settings
from app.core.errors import fail
from app.core.repository import audit, paginate
from app.core.schemas import Page, View
from app.models import AppSetting, AuditLog
from app.modules.ai.ollama import installed_models, selected_model
from app.modules.auth.service import DB, AuditReader, SettingsManager, SettingsReader

router = APIRouter(tags=["settings"])


def external_enabled(db) -> bool:
    setting = db.scalar(select(AppSetting).where(AppSetting.key == "external_ai_enabled"))
    return bool(setting and setting.value.get("enabled"))


def external_configured() -> bool:
    return bool(
        settings.external_base_url
        and settings.external_model
        and settings.external_api_key
        and settings.external_api_key.get_secret_value().strip()
    )


def configured_providers(db) -> list[str]:
    result = ["disabled"]
    if settings.enable_stub_provider:
        result.append("stub")
    if settings.ollama_base_url:
        result.append("ollama")
    if external_enabled(db) and external_configured():
        result.append("external")
    return result


class SettingsView(BaseModel):
    providers: list[str]
    default_provider: str
    ollama_model: str
    external_ai_enabled: bool
    external_configured: bool
    pdf_enabled: bool
    job_workers: int
    ai_timeout_s: int
    pdf_timeout_s: int
    max_upload_mb: int


class SettingsPatch(BaseModel):
    external_ai_enabled: bool | None = None
    confirm_external_transfer: bool = False
    default_provider: str | None = None
    ollama_model: str | None = Field(default=None, min_length=1, max_length=100)


def settings_view(db) -> SettingsView:
    configured = configured_providers(db)
    default = db.scalar(select(AppSetting).where(AppSetting.key == "default_provider"))
    choice = default.value.get("provider") if default else settings.ai_provider
    return SettingsView(
        providers=configured,
        ollama_model=selected_model(db),
        default_provider=choice if choice in configured else "disabled",
        external_ai_enabled=external_enabled(db),
        external_configured=external_configured(),
        pdf_enabled=settings.pdf_enabled,
        job_workers=settings.job_workers,
        ai_timeout_s=settings.ai_timeout_s,
        pdf_timeout_s=settings.pdf_timeout_s,
        max_upload_mb=settings.max_upload_mb,
    )


@router.get("/settings", response_model=SettingsView)
def get_settings(user: SettingsReader, db: DB):
    return settings_view(db)


class OllamaModelsView(BaseModel):
    models: list[str]
    available: bool


@router.get("/settings/ollama-models", response_model=OllamaModelsView)
def get_ollama_models(user: SettingsReader):
    models, available = installed_models()
    return OllamaModelsView(models=models, available=available)


@router.patch("/settings", response_model=SettingsView)
def update(body: SettingsPatch, user: SettingsManager, db: DB):
    if body.ollama_model is not None:
        models, available = installed_models()
        if not available:
            fail(
                "OLLAMA_UNAVAILABLE", "Cannot connect to Ollama. Try again when it is running.", 503
            )
        if body.ollama_model not in models:
            fail("MODEL_UNAVAILABLE", "Choose an installed Ollama model")
    if body.external_ai_enabled is True and not body.confirm_external_transfer:
        fail("CONFIRMATION_REQUIRED", "Confirm that external AI receives document text")
    if body.external_ai_enabled is not None:
        setting = db.scalar(
            select(AppSetting).where(AppSetting.key == "external_ai_enabled").with_for_update()
        )
        if not setting:
            setting = AppSetting(key="external_ai_enabled", value={})
            db.add(setting)
        setting.value = {"enabled": body.external_ai_enabled}
        audit(
            db,
            user,
            "external_ai.enable" if body.external_ai_enabled else "external_ai.disable",
            "settings",
            user.uuid,
        )
        db.flush()
    if body.default_provider is not None:
        if body.default_provider not in configured_providers(db):
            fail("PROVIDER_UNAVAILABLE", "Choose a configured provider")
        setting = db.scalar(
            select(AppSetting).where(AppSetting.key == "default_provider").with_for_update()
        )
        if not setting:
            setting = AppSetting(key="default_provider", value={})
            db.add(setting)
        setting.value = {"provider": body.default_provider}
    if body.ollama_model is not None:
        setting = db.scalar(
            select(AppSetting).where(AppSetting.key == "ollama_model").with_for_update()
        )
        if not setting:
            setting = AppSetting(key="ollama_model", value={})
            db.add(setting)
        setting.value = {"model": body.ollama_model}
        audit(db, user, "ollama.model_change", "settings", user.uuid)
    db.commit()
    return settings_view(db)


class AuditView(View):
    action: str
    entity_type: str
    entity_id: str


@router.get("/settings/audit", response_model=Page[AuditView])
def audit_log(
    user: AuditReader, db: DB, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)
):
    return paginate(db, select(AuditLog).order_by(AuditLog.id.desc()), page, page_size)
