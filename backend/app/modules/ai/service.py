import json
import time
from pathlib import Path
from typing import Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import AIRun
from app.modules.jobs.service import JobContext, JobFailure

PROMPT_VERSION = "section-v1"
SYSTEM = (
    Path(__file__)
    .with_name("prompts")
    .joinpath(f"{PROMPT_VERSION}.txt")
    .read_text(encoding="utf-8")
)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paragraphs: list[str] = Field(min_length=1, max_length=20)


class AIProvider(Protocol):
    def generate_structured(
        self, *, system: str, prompt: str, schema: type[BaseModel], timeout_s: int
    ) -> BaseModel: ...


class DisabledProvider:
    def generate_structured(
        self, *, system: str, prompt: str, schema: type[BaseModel], timeout_s: int
    ) -> BaseModel:
        raise JobFailure("AI_DISABLED", "AI is disabled; draft this proposal manually")


class StubProvider:
    def generate_structured(
        self, *, system: str, prompt: str, schema: type[BaseModel], timeout_s: int
    ) -> BaseModel:
        label = prompt.split("\n", 1)[0].removeprefix("Section: ")
        return schema.model_validate(
            {
                "paragraphs": [
                    f"{label}: deterministic draft for review. Confirm the research evidence, local needs and implementation details before approval."
                ]
            }
        )


class HTTPProvider:
    def __init__(self, kind: str, transport: httpx.BaseTransport | None = None):
        self.kind = kind
        self.transport = transport
        self.usage: dict = {}

    def generate_structured(
        self, *, system: str, prompt: str, schema: type[BaseModel], timeout_s: int
    ) -> BaseModel:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        if self.kind == "ollama":
            url = settings.ollama_base_url.rstrip("/") + "/api/chat"
            body = {
                "model": settings.ollama_model,
                "messages": messages,
                "stream": False,
                "format": schema.model_json_schema(),
                "options": {"temperature": 0},
            }
            headers = {}
        else:
            if (
                not settings.external_api_key
                or not settings.external_api_key.get_secret_value().strip()
            ):
                raise JobFailure("PROVIDER_UNCONFIGURED", "External AI is not configured")
            url = settings.external_base_url.rstrip("/") + "/chat/completions"
            body = {
                "model": settings.external_model,
                "messages": messages,
                "temperature": 0,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "section_draft",
                        "strict": True,
                        "schema": schema.model_json_schema(),
                    },
                },
            }
            headers = {"Authorization": "Bearer " + settings.external_api_key.get_secret_value()}
        with httpx.Client(
            timeout=timeout_s, transport=self.transport, follow_redirects=False
        ) as client:
            # Bound the response as well as the request. Endpoints are environment controlled.
            with client.stream("POST", url, json=body, headers=headers) as response:
                response.raise_for_status()
                chunks: list[bytes] = []
                length = 0
                for chunk in response.iter_bytes():
                    length += len(chunk)
                    if length > 1024 * 1024:
                        raise JobFailure(
                            "AI_RESPONSE_TOO_LARGE", "AI response exceeded the safety limit"
                        )
                    chunks.append(chunk)
                data = json.loads(b"".join(chunks))
        if self.kind == "ollama":
            raw = data["message"]["content"]
            self.usage = {
                "input_tokens": data.get("prompt_eval_count"),
                "output_tokens": data.get("eval_count"),
            }
        else:
            raw = data["choices"][0]["message"]["content"]
            self.usage = {
                "input_tokens": data.get("usage", {}).get("prompt_tokens"),
                "output_tokens": data.get("usage", {}).get("completion_tokens"),
            }
        return schema.model_validate_json(raw)


def provider(kind: str) -> AIProvider:
    if kind == "disabled":
        return DisabledProvider()
    if kind == "stub" and settings.enable_stub_provider:
        return StubProvider()
    if kind in {"ollama", "external"}:
        return HTTPProvider(kind)
    raise JobFailure("PROVIDER_UNCONFIGURED", "Selected AI provider is unavailable")


def generate(context: JobContext, adapter: AIProvider, kind: str, prompt: str) -> tuple[Draft, int]:
    correction = ""
    for retry in range(settings.ai_validation_retries + 1):
        model = (
            settings.ollama_model
            if kind == "ollama"
            else settings.external_model
            if kind == "external"
            else kind
        )
        # Persist metadata before I/O so a killed call remains explicitly unmeasured.
        with SessionLocal.begin() as db:
            context.owned(db)
            run = AIRun(
                job_id=context.job_id,
                provider=kind,
                model=model[:100],
                prompt_version=PROMPT_VERSION,
                duration_ms=None,
                validation_status="running",
                retry_count=retry,
            )
            db.add(run)
            db.flush()
            run_id = run.id
        started = time.perf_counter()
        valid = False
        result = None
        failure: Exception | None = None
        try:
            result = Draft.model_validate(
                adapter.generate_structured(
                    system=SYSTEM,
                    prompt=prompt + correction,
                    schema=Draft,
                    timeout_s=settings.ai_timeout_s,
                )
            )
            if any(
                not paragraph.strip() or len(paragraph) > 5000 for paragraph in result.paragraphs
            ):
                raise ValueError("Paragraphs must be nonempty and within 5000 characters")
            valid = True
        except (ValidationError, ValueError) as exc:
            failure = exc
            errors = (
                [{"field": list(error["loc"]), "type": error["type"]} for error in exc.errors()]
                if isinstance(exc, ValidationError)
                else [{"error": str(exc)[:300]}]
            )
            correction = (
                "\nValidation failed: "
                + json.dumps(errors)[:1500]
                + ". Return nonempty paragraphs (maximum 20, 5000 characters each), matching the JSON schema exactly."
            )
        except (httpx.HTTPError, KeyError, TypeError):
            failure = JobFailure(
                "AI_REQUEST_FAILED",
                "AI request failed; check the configured endpoint and credentials",
            )
        except JobFailure as exc:
            failure = exc
        elapsed = round((time.perf_counter() - started) * 1000)
        with SessionLocal.begin() as db:
            usage = getattr(adapter, "usage", {})
            recorded = db.get(AIRun, run_id)
            assert recorded
            recorded.duration_ms = elapsed
            recorded.validation_status = (
                "valid"
                if valid
                else "request_failed"
                if isinstance(failure, JobFailure)
                else "invalid"
            )
            recorded.input_tokens = usage.get("input_tokens")
            recorded.output_tokens = usage.get("output_tokens")
        if valid:
            assert result
            return result, run_id
        if isinstance(failure, JobFailure):
            raise failure
    raise JobFailure(
        "AI_VALIDATION_FAILED", "AI output failed validation after the configured retries"
    )
