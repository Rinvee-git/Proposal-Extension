# Operations and deployment

## Deployment

Use Docker Compose v2 and a Docker engine. The default file defines only app and db. Copy .env.example to .env, generate unique secrets, set ALLOWED_ORIGINS to the exact public origin (scheme, host and port), and run `docker compose -f docker-compose.yml up --build -d --wait`. The explicit file selects the two-service deployment even if a local COMPOSE_FILE opts into an optional override. `docker compose ps` should show both healthy. The entrypoint applies Alembic migrations before one Uvicorn process starts. Do not increase Uvicorn process count: each process would create another job pool and LibreOffice semaphore.

Use HTTPS through the host's existing ingress and set COOKIE_SECURE=true for public deployments. The default false setting supports localhost HTTP. The database has no published port in the default configuration. Persistent volumes hold InnoDB data and filesystem documents separately. App runs with UID/GID 10001; its storage mount must remain writable. The lean build omits LibreOffice. Set PDF_ENABLED=true and rebuild to enable both its installation and API/UI controls. Rebuilding after changing this flag is required.

After first bootstrap, remove BOOTSTRAP_PASSWORD from the environment if desired; existing users are preserved. Add authors/reviewers with `docker compose exec -it app python scripts/manage_user.py person@example.org --role author`; this prompts for the password without putting it in shell arguments. Reviewers can read/edit all projects; authors see their own; administrators additionally manage templates/settings/audit. There is no public self-registration. To reset a password, use an institution-approved administrator procedure and increment token_version to revoke sessions.

All variables are documented in .env.example. AI keys live only in environment secrets. Empty external credentials do not authorize use. An administrator must separately enable external AI in Settings, after a data-transfer confirmation. Revoking the flag stops queued jobs and further calls within running jobs; a call already sent cannot be recalled. Ollama is omitted from default Compose: use `docker compose -f docker-compose.yml -f docker-compose.ollama.yml up --build -d` if desired, and pull the configured model into that optional service, or point OLLAMA_BASE_URL to an existing server.

## Local AI proposal generation

The optional Ollama service runs a real model locally and requires no API key. Configure `.env` with `AI_PROVIDER=ollama`, `ENABLE_STUB_PROVIDER=false`, `OLLAMA_BASE_URL=http://ollama:11434`, `OLLAMA_MODEL=qwen2.5:1.5b` and `AI_TIMEOUT_S=300`. The [Qwen2.5 model library](https://ollama.com/library/qwen2.5) lists the 1.5B model at 986 MB. It is a modest starting model for limited hardware, not a claim of institutional drafting quality. Default context is 4096 tokens, output limit 1024 tokens, two CPU threads, one loaded model and one parallel inference. The optional service has a 2304 MB memory cap. Tune after measuring your own workload; CPU-only generation can take minutes for a complete proposal.

```powershell
docker compose -f docker-compose.yml -f docker-compose.ollama.yml up -d ollama
docker compose -f docker-compose.yml -f docker-compose.ollama.yml exec ollama ollama pull qwen2.5:1.5b
docker compose -f docker-compose.yml -f docker-compose.ollama.yml up --build -d app
```

The official image remains the default. On a CPU-only machine, `OLLAMA_IMAGE=alpine/ollama:latest` selects a smaller community-maintained image; its [source Dockerfile](https://github.com/alpine-docker/ollama/blob/master/Dockerfile) copies Ollama's CPU runtime and removes GPU backends. Pin the image digest for a reproducible installation. Models persist in the `ollama_data` volume. The inference endpoint is internal to the Compose network and is not published on the host.

In Settings, choose **Ollama (local)** as the default provider. Existing database settings take precedence over the initial environment default. Start a New conversion, upload the research, review extraction, keep QF-EX02 selected and click Generate proposal. One proposal contains all 28 sections and six editable tables. Section-v4 field-specific prompts plus JSON schemas require the correct table column counts. The app validates and saves generated prose and rows as versioned sections; no manual copying into Word is required. Export DOCX applies the institution's form. Fixed activity metadata, checklist ticks and signatures still require final completion in Word. Unknown facts should be marked For confirmation. A basic-field answer that only copies the form label is replaced with For confirmation. Structural validation does not establish factual correctness; check the proposed activities, institutional alignment, schedules and budget before approval. The [local AI verification](measurements/local-ai.md) records the tested flow and observed content limitations.

If you prefer ordinary `docker compose` commands on this local setup, add `COMPOSE_FILE=docker-compose.yml;docker-compose.ollama.yml` and `COMPOSE_PATH_SEPARATOR=;` to `.env`. This explicitly opts that deployment into the third service; fresh installations without these values still use only app and db. The API's external-provider consent flag remains separate and is not enabled for local Ollama.

## Capacity and observability

Start with one job worker and the documented small DB pool. Memory limits and MySQL values are starting configurations, not demonstrated optima. Tune from repeated benchmarks. Keep performance_schema enabled while measuring. To disable it after collecting a baseline, set performance_schema=OFF in low-memory.cnf and restart db during a maintenance window; instrumentation measurements will then be unavailable. Its memory is part of the DB footprint.

GET /api/v1/health is liveness; GET /api/v1/health/ready checks MySQL. Jobs shows progress, attempts, errors, cancellation and retries. Completed steps are committed with job events; heartbeats extend leases. On process startup and periodically, expired running jobs requeue or exhaust attempts. Ownership tokens fence old workers from checkpoint/final writes. Shutdown requests stop new claims; unfinished jobs are recovered after lease expiration. Cancellation is cooperative between steps, so an active provider/LibreOffice call may finish first. A retry preserves completed checkpoints; use a new conversion when input/template choices change. An extraction digest prevents retries from mixing completed sections with revised evidence (INPUT_CHANGED). Regeneration retries cannot overwrite versions edited since its request.

Auth, upload and provider failures use safe structured API errors. Do not enable request-body logging or HTTP debug logging around document/AI traffic. AI telemetry stores only provider/model/version, durations, optional usage counts and validation/retry status. Audit entries contain entity IDs and actions. Secrets and full research text are absent from these logs. MySQL query parameters are hidden in engine errors.

## Backup and restore

Run on the Docker host from the repository root, with the same Compose project/environment used for deployment:

```text
python scripts/backup.py backup /secure/backups/proposal-2026-12-07
python scripts/backup.py verify /secure/backups/proposal-2026-12-07
python scripts/backup.py restore /secure/backups/proposal-2026-12-07 --confirm-restore
```

The backup command stops app writes/workers, dumps InnoDB with mysqldump --single-transaction, copies storage from the stopped app container, hashes the backup and restarts app in a finally block. The DB stays running. Restrict access to backups: research text and password hashes are sensitive. Retain encrypted off-host copies according to institutional policy. Do not put backups in the repository or inside the source storage tree. Backup/restore requires the existing app container to exist; create the deployment first when restoring to a new host.

Restore verifies checksums before stopping the app, imports SQL into the configured database, copies files and restarts app. It overwrites current DB records; take a fresh backup first. Existing unreferenced storage files are retained rather than silently deleted. Restore to an isolated deployment before a production restore and verify login, project counts, document hashes and an export. The integration test dumps a dedicated MySQL test database, restores into a second test database and verifies records/document hashes. The Compose transport was additionally tested in the disposable proposal-revalidation project: a post-backup probe was removed by restore, the saved project count returned, and all stored-document SHA-256 values matched (measurements/2026-12-09-compose-restore.json).

Filesystem/database failures can leave orphan files if a process dies after writing a file but before committing metadata. During maintenance, reconcile storage paths against documents.storage_path and remove only confirmed unreferenced, sufficiently old files after backup. No automatic retention/deletion is enabled; the institution must choose a retention policy.

## Upgrade and rollback

1. Record the deployed commit/image and back up DB plus storage.
2. Fetch/build the reviewed release and run checks against a disposable MySQL 8.4 instance.
3. Stop app writes, deploy the new app image and let its entrypoint upgrade migrations. Keep MySQL data/storage volumes.
4. Check readiness, login, draft/edit/export and recovery; review job failures.
5. If schema compatibility is uncertain, rollback by restoring the matching pre-upgrade DB/storage backup and old image. Do not downgrade a live schema blindly. Never use `docker compose down -v` on a deployment with needed data.

The 2026-12-09 disposable MySQL 8.4.13 deployment passed real app-container SIGKILL/restart recovery with checkpoint reuse, lean/PDF image builds, reviewed DOCX/PDF exports and Compose restore. The injected-crash test used an 8-second lease; the product default remains 60 seconds. Re-run these checks for your release and host. `python scripts/verify_deployment.py --env-file .local/revalidation.env --restart --report docs/measurements/<date>-deployment.json` intentionally targets only the disposable proposal-revalidation project; prepare its isolated benchmark environment first. Never point these destructive restore/test operations at institutional data.

## Display preferences

Use the sidebar Theme selector for System, Light or Dark. Theme and Reduce motion choices are saved per account in this browser, with separate guest preferences on Login. The OS reduced-motion setting always wins. Administrators can also change these display preferences in Settings. Browser storage restrictions preserve session-only behavior. See [royal blue theme verification](measurements/ui-theme.md) for contrast and before/after measurements. OAuth discovery currently advertises no providers; Google sign-in remains unavailable.


## MySQL configuration and export upgrade notes

MySQL ignores world-writable configuration files, which Windows bind mounts may appear to be. The db wrapper mounts the source read-only outside the include directory, copies it to /etc/mysql/conf.d/low-memory.cnf, sets mode 0644 and execs the official entrypoint. Runtime values were verified, not assumed from Compose configuration. Keep the wrapper/config mounts together when customizing deployment. No third service is involved.

Export API clients must now provide human_reviewed=true and the complete reviewed_versions map. See templates.md. Failed/queued legacy exports without a recorded reviewer fail with REVIEW_REQUIRED; review in the editor and create a new export. Existing exported files remain available. The new review contract uses existing job metadata and audit rows; no schema migration is introduced by it.

Brand icons are generated offline with python scripts/prepare_brand.py. Vite's build losslessly recompresses only its output PNG copies and records /brand/asset-sizes.json. Supplied artwork/master are unchanged. All mascot rendering uses Logo.tsx. Stable form/table/editor wrappers have no entrance animation; display preferences continue to control decorative motion.
