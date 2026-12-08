# Local AI verification - 8 December 2026

## Scope and result

A clearly labeled synthetic community-garden study was uploaded through the running API. No real research sample was supplied. Local Ollama with `qwen2.5:1.5b` generated one QF-EX02 proposal containing all 28 sections and six populated editable grids. The final conversion completed in **467.9 seconds**; 28 audited calls passed schema validation, with 461,582 ms total recorded inference time. The populated grids have 4, 14, 6, 5, 4 and 7 columns. DOCX export and download succeeded. These results establish the pipeline and structure, not content accuracy or approval readiness. IDs and observations are in [local-ai.json](local-ai.json).

The test used section-v4 prompts, a 4096-token context, maximum 1024 output tokens, two CPU threads, one parallel inference and a 2304 MB service memory limit. The local runtime used the community CPU image `alpine/ollama`, runtime 0.40.21; the repository override still defaults to the official image. This is one warm-model conversion on an 8 GB Windows host under memory pressure, not a capacity benchmark. Loading the model can add substantial time. The model was unloaded after testing to release idle memory; the service remains available and reloads it on demand.

## Corrections and checks

Separate basic-field and narrative/table schemas replaced the initial generic draft contract. Missing basic data is marked For confirmation, including model answers that merely echo a form label. Source data precedes the final section task. Table row widths, output sizes, retries and audit metadata are validated. Earlier synthetic prompt-tuning runs were canceled or failed and are not counted as passes.

The real export exposed a floating source budget table overlapping the footer and oversized paragraph indents inside source cells. Filled bound tables now flow inline, repeat their retained header rows and keep data rows together. Filled-cell paragraph indents are reset so text can use the cell width. Borders, column widths, source text, four media assets and signature blocks remain. The final DOCX was exported again through the API, rendered with native Windows LibreOffice and inspected on all nine pages using Poppler. The corrected budget table stays out of the footer. Narrow timetable columns still wrap long text heavily. Header/footer artwork visibility in the LibreOffice PDF is inconsistent across pages; the source references and media remain in the DOCX. Native Microsoft Word rendering was not tested. PDF export remains disabled in this local deployment.

Eleven focused backend tests passed, including provider contracts, all six institution grids, schema bounds, missing fields and export pagination properties. Ruff passed; mypy passed all 30 app source files. The final indentation-only correction additionally passed the seven template/AI tests. The app, database and Ollama services were checked healthy.

## Content limitations

The 1.5B model is usable for editable draft assistance, but this test did not pass editorial or factual review. It repeated prose, produced incomplete sentences near schema length limits, repeated table labels as data and placed some values under the wrong columns. It also suggested unsupported two-hour sessions, a six-month duration and a $5,000 budget in narrative text despite missing source evidence. Schema-valid does not mean factually correct. The basic-information budget correctly remained For confirmation, and budget-grid amounts remained open, so cross-section consistency also needs review.

Do not submit the synthetic output or treat automatic conversion as approval. Review every section and table, remove unsupported claims, confirm names, dates and costs, and finish the fixed activity metadata, checkboxes and signatures in Word. Larger real documents and multiple-chunk factual consistency were not evaluated by this test. Research remains on the local Ollama deployment; external AI consent was not enabled.
