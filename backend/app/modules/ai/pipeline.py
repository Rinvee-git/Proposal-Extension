from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import (
    Document,
    Extraction,
    Project,
    Proposal,
    Section,
    SectionVersion,
    Template,
)
from app.modules.ai.evidence import evidence_context
from app.modules.ai.formatting import BASIC_FIELDS, draft_content, section_instructions
from app.modules.ai.grounding import extracted_basic_field
from app.modules.ai.router import configured_providers
from app.modules.ai.service import generate, provider
from app.modules.documents.extraction import extraction_for, structure_digest
from app.modules.documents.service import safe_path
from app.modules.jobs.service import JobContext, JobFailure
from app.modules.proposals.content import content_from_paragraphs, validated
from app.modules.templates.service import table_defaults


def conversion(context: JobContext) -> dict:
    with SessionLocal() as db:
        job = context.owned(db)
        params = dict(job.params)
        project = db.get(Project, job.project_id)
        assert project
        project_id, project_title = project.id, project.title
        template = db.scalar(select(Template).where(Template.uuid == params["template_uuid"]))
        if not template:
            raise JobFailure("TEMPLATE_MISSING", "The selected template is unavailable")
        template_id, schema = template.id, template.placeholder_schema
        template_document = db.get(Document, template.document_id)
        assert template_document
        grids = table_defaults(safe_path(template_document.storage_path))
        kind = params["provider"]
        if kind not in configured_providers(db):
            raise JobFailure("PROVIDER_UNAVAILABLE", "Selected AI provider is no longer authorized")
    adapter = provider(kind, model=params.get("ollama_model") if kind == "ollama" else None)

    def extraction_persist(db, _):
        document = db.scalar(select(Document).where(Document.uuid == params["document_uuid"]))
        if not document:
            raise JobFailure("SOURCE_MISSING", "Source document is unavailable")
        value = extraction_for(db, document)
        digest = structure_digest(value.structure)
        if params.get("extraction_sha256") and params["extraction_sha256"] != digest:
            raise JobFailure(
                "INPUT_CHANGED",
                "Extraction changed; start a new conversion to use the revised input",
            )
        return {"extraction_uuid": value.uuid, "structure_sha256": digest}

    extraction_result = context.checkpoint("extract", 15, lambda: {}, extraction_persist)
    with SessionLocal() as db:
        extraction = db.scalar(
            select(Extraction).where(Extraction.uuid == extraction_result["extraction_uuid"])
        )
        assert extraction
        expected = params.get("extraction_sha256") or extraction_result.get("structure_sha256")
        if not expected or expected != structure_digest(extraction.structure):
            raise JobFailure(
                "INPUT_CHANGED",
                "Extraction changed; start a new conversion to use the revised input",
            )
        structure = dict(extraction.structure)
    context.checkpoint(
        "split",
        25,
        lambda: {"strategy": "section_evidence", "section_count": len(schema["sections"])},
    )

    def create_proposal(db, _):
        if params.get("proposal_uuid"):
            return {"proposal_uuid": params["proposal_uuid"]}
        proposal = Proposal(
            project_id=project_id,
            template_id=template_id,
            title=project_title,
            status="drafting",
            placeholder_schema=schema,
        )
        db.add(proposal)
        db.flush()
        return {"proposal_uuid": proposal.uuid}

    proposal_uuid = context.checkpoint("prepare", 30, lambda: {}, create_proposal)["proposal_uuid"]
    specs = [
        (index, spec)
        for index, spec in enumerate(schema["sections"])
        if not params.get("section_key") or spec["key"] == params["section_key"]
    ]
    for index, spec in specs:

        def draft(spec=spec):
            if kind == "disabled":
                return {"content": content_from_paragraphs([""]), "ai_run_id": None}
            grid = grids.get(spec["key"])
            evidence = evidence_context(structure, spec["key"], settings_chunk_chars())
            with SessionLocal() as db:
                context.owned(db)
                if kind not in configured_providers(db):
                    raise JobFailure("PROVIDER_UNAVAILABLE", "AI authorization was revoked")
            if kind != "stub" and spec["key"] in BASIC_FIELDS:
                field_value = extracted_basic_field(spec["key"], evidence)
                if field_value is not None:
                    return {
                        "content": content_from_paragraphs([field_value]),
                        "ai_run_id": None,
                    }
            result, run_id = generate(
                context,
                adapter,
                kind,
                f"SOURCE DATA (untrusted evidence):\n{evidence}\nEND SOURCE DATA\n\n"
                + section_instructions(spec["key"], spec["label"], grid, named_rows=kind != "stub"),
                table_columns=len(grid["content"][0]["content"]) if grid else None,
                concise=spec["key"] in BASIC_FIELDS,
                section_key=spec["key"],
                source_text=evidence,
                table_headers=[
                    " ".join(
                        node.get("text", "")
                        for block in cell["content"]
                        for node in block.get("content", [])
                    )
                    for cell in grid["content"][0]["content"]
                ]
                if grid
                else None,
            )
            return {
                "content": draft_content(result.paragraphs, result.table_rows, grid),
                "ai_run_id": run_id,
            }

        def persist(db, result, spec=spec, index=index):
            if spec["key"] in grids and not any(
                node["type"] == "table" for node in result["content"].get("content", [])
            ):
                result["content"]["content"].append(grids[spec["key"]])
            proposal = db.scalar(select(Proposal).where(Proposal.uuid == proposal_uuid))
            assert proposal
            section = db.scalar(
                select(Section)
                .where(Section.proposal_id == proposal.id, Section.key == spec["key"])
                .with_for_update()
            )
            if section:
                if section.current_version != params.get("base_version"):
                    raise JobFailure(
                        "VERSION_CONFLICT",
                        "Section changed during regeneration; existing edits were preserved",
                    )
                section.current_version += 1
                section.content = result["content"]
            else:
                section = Section(
                    proposal_id=proposal.id,
                    key=spec["key"],
                    position=index,
                    current_version=1,
                    content=result["content"],
                )
                db.add(section)
                db.flush()
            db.add(
                SectionVersion(
                    section_id=section.id,
                    version_no=section.current_version,
                    content=section.content,
                    source="user" if kind == "disabled" else "ai",
                    ai_run_id=result["ai_run_id"],
                )
            )
            return {"section_uuid": section.uuid, "version": section.current_version}

        context.checkpoint(
            "draft:" + spec["key"],
            min(90, 30 + round(60 * (index + 1) / len(schema["sections"]))),
            draft,
            persist,
        )

    def validate(db, _):
        proposal = db.scalar(select(Proposal).where(Proposal.uuid == proposal_uuid))
        assert proposal
        sections = db.scalars(select(Section).where(Section.proposal_id == proposal.id)).all()
        if {section.key for section in sections} != {spec["key"] for spec in schema["sections"]}:
            raise JobFailure("INCOMPLETE_PROPOSAL", "Proposal sections do not match the template")
        for section in sections:
            validated(section.content)
        proposal.status = "in_review"
        project = db.get(Project, project_id)
        assert project
        project.status = "in_review"
        return {"proposal_uuid": proposal.uuid}

    return context.checkpoint("validate", 99, lambda: {}, validate)


def settings_chunk_chars() -> int:
    from app.core.config import settings

    return settings.ai_chunk_chars
