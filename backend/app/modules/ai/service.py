import json
import re
import time
from pathlib import Path
from typing import Annotated, Any, Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, create_model

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import AIRun
from app.modules.ai.grounding import grounded_field, review_draft
from app.modules.ai.tables import ROW_FIELDS, review_table_rows
from app.modules.jobs.service import JobContext, JobFailure

PROMPT_VERSION = "section-v6"
SYSTEM = (
    Path(__file__)
    .with_name("prompts")
    .joinpath(f"{PROMPT_VERSION}.txt")
    .read_text(encoding="utf-8")
)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paragraphs: list[str] = Field(min_length=1, max_length=20)
    table_rows: list[
        Annotated[list[Annotated[str, Field(max_length=1000)]], Field(min_length=1, max_length=20)]
    ] = Field(default_factory=list, max_length=99)


class BasicFieldDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str = Field(min_length=1, max_length=180)


def basic_field_content(value: BasicFieldDraft, prompt: str) -> Draft:
    labels = re.findall(r"^Section: (.*)$", prompt, re.MULTILINE)
    if labels and value.value.strip().casefold() == labels[-1].strip().casefold():
        # A copied form label supplies no value. Preserve it as an explicit open item.
        return Draft(paragraphs=["For confirmation"])
    return Draft(paragraphs=[value.value])


def structured_schema(schema: type[BaseModel]) -> dict:
    value = schema.model_json_schema()
    # Strict compatible endpoints require every property, even defaulted arrays.
    value["required"] = list(value.get("properties", {}))
    return value


def section_schema(
    columns: int | None, section_key: str = "", *, named_rows: bool = False
) -> type[BaseModel]:
    paragraph_limit = (
        400
        if columns or section_key in {"general_objective", "specific_objectives", "objectives"}
        else 900
    )
    paragraphs = list[Annotated[str, Field(min_length=1, max_length=paragraph_limit)]]
    max_paragraphs = {
        "general_objective": 1,
        "specific_objectives": 6,
        "objectives": 6,
        "implementation_strategies": 6,
        "monitoring_evaluation": 6,
        "expected_outcomes": 6,
        "rationale": 4,
    }.get(section_key, 4)
    if columns is None:
        return create_model(
            "NarrativeDraft",
            __base__=Draft,
            paragraphs=(paragraphs, Field(min_length=1, max_length=max_paragraphs)),
            table_rows=(list[list[str]], Field(default_factory=list, max_length=0)),
        )
    row: Any = Annotated[
        list[Annotated[str, Field(max_length=1000)]], Field(min_length=columns, max_length=columns)
    ]
    fields = ROW_FIELDS.get(section_key, ())
    if named_rows and len(fields) == columns:
        definitions: dict[str, Any] = {
            name: (str, Field(min_length=1, max_length=1000)) for name in fields
        }
        row = create_model("ProposalRow", __config__=ConfigDict(extra="forbid"), **definitions)
    return create_model(
        "TableDraft",
        __base__=Draft,
        paragraphs=(paragraphs, Field(min_length=1, max_length=1)),
        table_rows=(
            list[row],
            Field(min_length=1, max_length=12 if section_key == "budget_requirements" else 6),
        ),
    )


def normalize_draft(value: BaseModel, section_key: str) -> Draft:
    data = value.model_dump()
    fields = ROW_FIELDS.get(section_key, ())
    data["table_rows"] = [
        [row[name] for name in fields] if isinstance(row, dict) and fields else row
        for row in data.get("table_rows", [])
    ]
    return Draft.model_validate(data)


class AIProvider(Protocol):
    def generate_structured(
        self, *, system: str, prompt: str, schema: type[BaseModel], timeout_s: int
    ) -> BaseModel: ...


def review_sentences(paragraphs: list[str]) -> None:
    for paragraph in paragraphs:
        text = paragraph.rstrip().rstrip('"\u201d\u2019)')
        if text.casefold() == "for confirmation":
            continue
        if not text.endswith((".", "!", "?")):
            raise ValueError(
                "Complete each sentence with ending punctuation. Use shorter text so it fits the response limit."
            )


class DisabledProvider:
    def generate_structured(
        self, *, system: str, prompt: str, schema: type[BaseModel], timeout_s: int
    ) -> BaseModel:
        raise JobFailure("AI_DISABLED", "AI is disabled; draft this proposal manually")


class StubProvider:
    def generate_structured(
        self, *, system: str, prompt: str, schema: type[BaseModel], timeout_s: int
    ) -> BaseModel:
        labels = re.findall(r"^Section: (.*)$", prompt, re.MULTILINE)
        label = labels[-1] if labels else "Draft"
        if "value" in schema.model_fields:
            return schema.model_validate({"value": "For confirmation (test)"})
        columns = re.search(r"exactly (\d+) cells per row", prompt)
        return schema.model_validate(
            {
                "paragraphs": [
                    f"{label}: deterministic draft for review. Confirm the research evidence, local needs and implementation details before approval."
                ],
                "table_rows": [["For confirmation (test)"] * int(columns[1])] if columns else [],
            }
        )


class HTTPProvider:
    def __init__(
        self, kind: str, transport: httpx.BaseTransport | None = None, model: str | None = None
    ):
        self.kind = kind
        self.model = model or (
            settings.ollama_model if kind == "ollama" else settings.external_model
        )
        self.transport = transport
        self.usage: dict = {}

    def generate_structured(
        self, *, system: str, prompt: str, schema: type[BaseModel], timeout_s: int
    ) -> BaseModel:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        if self.kind == "ollama":
            url = settings.ollama_base_url.rstrip("/") + "/api/chat"
            body = {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "format": structured_schema(schema),
                "options": {
                    "temperature": 0,
                    "num_ctx": settings.ollama_context_size,
                    "num_predict": settings.ollama_max_output_tokens,
                    "num_thread": settings.ollama_threads,
                },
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
                "model": self.model,
                "messages": messages,
                "temperature": 0,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "section_draft",
                        "strict": True,
                        "schema": structured_schema(schema),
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
            if data.get("done_reason") == "length":
                raise ValueError(
                    "Response reached the output limit. Use shorter complete sentences and fewer rows."
                )
            raw = data["message"]["content"]
            self.usage = {
                "input_tokens": data.get("prompt_eval_count"),
                "output_tokens": data.get("eval_count"),
            }
        else:
            if data["choices"][0].get("finish_reason") == "length":
                raise ValueError(
                    "Response reached the output limit. Use shorter complete sentences and fewer rows."
                )
            raw = data["choices"][0]["message"]["content"]
            self.usage = {
                "input_tokens": data.get("usage", {}).get("prompt_tokens"),
                "output_tokens": data.get("usage", {}).get("completion_tokens"),
            }
        return schema.model_validate_json(raw)


def provider(kind: str, model: str | None = None) -> AIProvider:
    if kind == "disabled":
        return DisabledProvider()
    if kind == "stub" and settings.enable_stub_provider:
        return StubProvider()
    if kind in {"ollama", "external"}:
        return HTTPProvider(kind, model=model)
    raise JobFailure("PROVIDER_UNCONFIGURED", "Selected AI provider is unavailable")


def generate(
    context: JobContext,
    adapter: AIProvider,
    kind: str,
    prompt: str,
    table_columns: int | None = None,
    concise: bool = False,
    section_key: str = "",
    source_text: str = "",
    table_headers: list[str] | None = None,
) -> tuple[Draft, int]:
    correction = ""
    previous_errors: list[dict] = []
    for retry in range(settings.ai_validation_retries + 1):
        model = adapter.model if isinstance(adapter, HTTPProvider) else kind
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
            raw_result = adapter.generate_structured(
                system=SYSTEM,
                prompt=prompt + correction,
                schema=BasicFieldDraft
                if concise
                else section_schema(table_columns, section_key, named_rows=kind != "stub"),
                timeout_s=settings.ai_timeout_s,
            )
            result = (
                basic_field_content(BasicFieldDraft.model_validate(raw_result), prompt)
                if concise
                else normalize_draft(raw_result, section_key)
            )
            if not concise:
                label = re.findall(r"^Section: (.*)$", prompt, re.MULTILINE)
                result.paragraphs = list(
                    dict.fromkeys(
                        p.strip()
                        for p in result.paragraphs
                        if p.strip()
                        and (not label or p.strip().casefold() != label[-1].strip().casefold())
                    )
                )
                if not result.paragraphs:
                    raise ValueError("Supply section content, not a copy of the form label.")
                if any(p.endswith((",", ";", ":", "-")) for p in result.paragraphs):
                    raise ValueError(
                        "Complete each sentence. Use shorter text so it fits the response limit."
                    )
            if source_text and kind != "stub":
                if not concise:
                    review_sentences(result.paragraphs)
                if concise:
                    known = grounded_field(section_key, source_text)
                    if known:
                        result = Draft(paragraphs=[known])
                review_draft(result.paragraphs, result.table_rows, source_text, section_key)
                if table_headers:
                    result.table_rows = review_table_rows(
                        section_key, result.table_rows, table_headers, source_text
                    )
            if any(
                not paragraph.strip() or len(paragraph) > 5000 for paragraph in result.paragraphs
            ):
                raise ValueError("Paragraphs must be nonempty and within 5000 characters")
            if table_columns is None and result.table_rows:
                raise ValueError("This section has no table; return an empty table_rows array")
            if table_columns is not None and (
                not result.table_rows or any(len(row) != table_columns for row in result.table_rows)
            ):
                raise ValueError(
                    f"Return at least one table row with exactly {table_columns} cells"
                )
            if (
                sum(len(text) for text in result.paragraphs)
                + sum(len(cell) for row in result.table_rows for cell in row)
                > 90000
            ):
                raise ValueError("Section content exceeds 90000 characters")
            valid = True
        except (ValidationError, ValueError) as exc:
            failure = exc
            errors = (
                [{"field": list(error["loc"]), "type": error["type"]} for error in exc.errors()]
                if isinstance(exc, ValidationError)
                else [{"error": str(exc)[:300]}]
            )
            previous_errors.extend(errors)
            correction = (
                "\nValidation failed: "
                + json.dumps(previous_errors[-4:])[:1500]
                + (
                    '. Return only {"value":"..."}; use For confirmation if the field is absent. Do not return paragraphs or table_rows.'
                    if concise
                    else ". Correct the reported issue. Follow the section-specific task. Use For confirmation for unsupported facts. Return complete concise sentences and table_rows matching the JSON schema."
                )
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
        "AI_VALIDATION_FAILED",
        f"AI output for {section_key or 'this section'} failed validation after the configured retries. "
        "Review the extracted evidence or select a more capable model, then retry.",
    )
