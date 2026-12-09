import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { Download, History, RotateCcw } from "lucide-react";
import { toast } from "sonner";
import { api, must, type Proposal, type Version } from "../lib/api";
import { useJob, useSettings } from "../lib/queries";
import { message, relative, resultString } from "../lib/utils";
import {
  Badge,
  Button,
  Card,
  CardTitle,
  Dialog,
  ErrorState,
  Header,
  Loading,
  Select,
} from "../components/ui";
import {
  ContentPreview,
  SectionEditor,
  type EditorHandle,
} from "../components/SectionEditor";
import { providerNames } from "./NewConversion";
import { DepthCard, RiseIn, StatusBadge } from "../components/motion";
export default function ProposalEditor() {
  const { id = "" } = useParams();
  const client = useQueryClient();
  const settings = useSettings();
  const query = useQuery({
    queryKey: ["proposal", id],
    queryFn: () =>
      must(
        api.GET("/api/v1/proposals/{uuid}", { params: { path: { uuid: id } } }),
      ),
  });
  const [active, setActive] = useState("");
  const [versionPage, setVersionPage] = useState(1);
  const [status, setStatus] = useState("");
  const [preview, setPreview] = useState<Version>();
  const [provider, setProvider] = useState("");
  const [busy, setBusy] = useState(false);
  const [review, setReview] = useState<{
    format: "docx" | "pdf";
    proposal: Proposal;
  }>();
  const [acknowledged, setAcknowledged] = useState(false);
  const [exportError, setExportError] = useState("");
  const [jobId, setJobId] = useState<string>();
  const [jobKind, setJobKind] = useState("");
  const job = useJob(jobId);
  const notified = useRef("");
  const previousVersion = useRef<Record<string, number>>({});
  const [newVersion, setNewVersion] = useState(0);
  const editor = useRef<EditorHandle>(null);
  const section = query.data?.sections.find(
    (s) => s.key === (active || query.data.sections[0]?.key),
  );
  const sectionKey = section?.key;
  const versions = useQuery({
    queryKey: ["versions", id, section?.key, versionPage],
    queryFn: () =>
      must(
        api.GET("/api/v1/proposals/{uuid}/sections/{key}/versions", {
          params: {
            path: { uuid: id, key: section!.key },
            query: { page: versionPage },
          },
        }),
      ),
    enabled: !!section,
  });
  useEffect(() => {
    if (!sectionKey || versionPage !== 1) return;
    const latest = versions.data?.items[0]?.version_no || 0;
    const previous = previousVersion.current[sectionKey];
    if (previous && latest > previous) setNewVersion(latest);
    if (latest) previousVersion.current[sectionKey] = latest;
    const timer = setTimeout(() => setNewVersion(0), 200);
    return () => clearTimeout(timer);
  }, [versions.data, sectionKey, versionPage]);
  useEffect(() => {
    if (
      job.data &&
      ["succeeded", "failed", "cancelled"].includes(job.data.status) &&
      notified.current !== job.data.uuid
    ) {
      notified.current = job.data.uuid;
      if (job.data.status === "succeeded") {
        toast.success(
          jobKind === "regenerate" ? "Section regenerated" : "Export ready",
        );
        void client.invalidateQueries({ queryKey: ["proposal", id] });
        void client.invalidateQueries({ queryKey: ["versions", id] });
      } else toast.error(job.data.error_message || "Job cancelled");
    }
  }, [job.data, jobKind, client, id]);
  const download =
    job.data?.status === "succeeded" &&
    resultString(job.data.result, "document_uuid");
  const working = job.data && ["running", "queued"].includes(job.data.status);
  async function prepareExport(format: "docx" | "pdf") {
    setBusy(true);
    try {
      await editor.current?.flush();
      const proposal = await must(
        api.GET("/api/v1/proposals/{uuid}", {
          params: { path: { uuid: id } },
        }),
      );
      setAcknowledged(false);
      setExportError("");
      setReview({ format, proposal });
    } catch (e) {
      toast.error(message(e));
    } finally {
      setBusy(false);
    }
  }
  async function exportFile() {
    if (!review || !acknowledged) return;
    const { format, proposal } = review;
    setBusy(true);
    try {
      await editor.current?.flush();
      const created = await must(
        api.POST("/api/v1/proposals/{uuid}/exports", {
          params: { path: { uuid: id } },
          body: {
            format,
            human_reviewed: true,
            reviewed_versions: Object.fromEntries(
              proposal.sections.map((s) => [s.key, s.current_version]),
            ),
          },
        }),
      );
      setJobId(created.uuid);
      setJobKind("export");
      setReview(undefined);
      toast.info(`Export ${format.toUpperCase()} queued`);
    } catch (e) {
      setExportError(message(e));
    } finally {
      setBusy(false);
    }
  }
  if (query.isPending)
    return <Loading variant="editor" label="Loading proposal" />;
  if (query.error)
    return (
      <ErrorState error={query.error} retry={() => void query.refetch()} />
    );
  if (!section)
    return (
      <ErrorState
        error={
          new Error(
            "This proposal has no completed sections yet. Check Jobs for conversion progress.",
          )
        }
      />
    );
  return (
    <>
      <Header
        title={query.data.title}
        subtitle={status || `Draft v${section.current_version} — saved`}
      >
        <Button
          variant="secondary"
          disabled={busy || !!working}
          onClick={() => void prepareExport("docx")}
        >
          <Download size={16} />
          Export DOCX
        </Button>
        {settings.data?.pdf_enabled && (
          <Button
            disabled={busy || !!working}
            onClick={() => void prepareExport("pdf")}
          >
            <Download size={16} />
            Export PDF
          </Button>
        )}
      </Header>
      {job.data && (
        <div
          role="status"
          className="glass-panel flex flex-wrap items-center gap-3 rounded-lg border border-border bg-surface px-4 py-3 text-sm"
        >
          <StatusBadge status={job.data.status}>
            {jobKind === "regenerate" ? "Regeneration" : "Export"}:{" "}
            {job.data.status}
          </StatusBadge>
          <span className="text-muted">{job.data.progress}%</span>
          {download && (
            <a
              className="inline-flex min-h-11 items-center font-semibold text-primary"
              href={`/api/v1/documents/${download}/download`}
            >
              Download file
            </a>
          )}
          {job.data.error_message && (
            <span className="text-danger">{job.data.error_message}</span>
          )}
          {jobKind === "regenerate" && job.data.status === "succeeded" && (
            <Button
              variant="secondary"
              onClick={async () => {
                await editor.current?.flush();
                const fresh = await must(
                  api.GET("/api/v1/proposals/{uuid}/sections/{key}", {
                    params: { path: { uuid: id, key: section.key } },
                  }),
                );
                editor.current?.replace(fresh);
                await query.refetch();
              }}
            >
              Load regenerated section
            </Button>
          )}
        </div>
      )}
      <div className="grid items-start gap-5 xl:grid-cols-[210px_minmax(0,1fr)_260px]">
        <RiseIn stable>
          <Card className="p-3">
            <h2 className="mb-3 px-2 pt-2 text-[15px] font-bold">Sections</h2>
            <nav
              aria-label="Proposal sections"
              className="flex flex-wrap gap-1 xl:block"
            >
              {query.data.placeholder_schema.sections.map((spec) => (
                <button
                  className={`glass-nav min-h-11 w-full rounded-lg px-3 py-3 text-left text-sm ${section.key === spec.key ? "bg-primary-tint font-semibold text-primary-dark" : "text-muted hover:bg-background"}`}
                  key={spec.key}
                  aria-current={section.key === spec.key ? "true" : undefined}
                  onClick={async () => {
                    try {
                      await editor.current?.flush();
                      setStatus("");
                      setActive(spec.key);
                      setVersionPage(1);
                    } catch (e) {
                      toast.error(message(e));
                    }
                  }}
                >
                  {spec.label}
                </button>
              ))}
            </nav>
          </Card>
        </RiseIn>
        <SectionEditor
          key={section.uuid}
          ref={editor}
          uuid={id}
          section={section}
          onStatus={setStatus}
        />
        <aside className="space-y-5 ">
          <RiseIn stable>
            <DepthCard>
              <CardTitle>Draft source</CardTitle>
              <Badge status={section.source === "ai" ? "running" : "neutral"}>
                {section.source === "ai" ? "AI draft" : "Edited"}
              </Badge>
              <dl className="my-4 space-y-3 text-[13px]">
                <div className="flex justify-between gap-2">
                  <dt className="text-muted">Provider</dt>
                  <dd>{section.provider || "Manual"}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-muted">Validation</dt>
                  <dd>{section.validation_status}</dd>
                </div>
              </dl>
              <label
                className="mb-2 block text-[13px] font-medium"
                htmlFor="regenerate-provider"
              >
                Regenerate with
              </label>
              <Select
                id="regenerate-provider"
                value={
                  provider || settings.data?.default_provider || "disabled"
                }
                onChange={(e) => setProvider(e.target.value)}
              >
                {settings.data?.providers.map((kind) => (
                  <option key={kind} value={kind}>
                    {providerNames[kind] || kind}
                  </option>
                ))}
              </Select>
              {(provider || settings.data?.default_provider) === "external" && (
                <p
                  role="alert"
                  className="mt-3 rounded-lg bg-warning-soft p-3 text-[13px] text-warning"
                >
                  Document text will be sent off-site.
                </p>
              )}
              <Button
                variant="secondary"
                className="mt-4 w-full"
                disabled={busy || !!working}
                onClick={async () => {
                  setBusy(true);
                  try {
                    await editor.current?.flush();
                    const latest = await must(
                      api.GET("/api/v1/proposals/{uuid}/sections/{key}", {
                        params: { path: { uuid: id, key: section.key } },
                      }),
                    );
                    const created = await must(
                      api.POST(
                        "/api/v1/proposals/{uuid}/sections/{key}/regenerate",
                        {
                          params: { path: { uuid: id, key: section.key } },
                          body: {
                            provider:
                              provider ||
                              settings.data?.default_provider ||
                              "disabled",
                            base_version: latest.current_version,
                          },
                        },
                      ),
                    );
                    setJobId(created.uuid);
                    setJobKind("regenerate");
                    toast.info(
                      "Regeneration queued. Previous versions are retained.",
                    );
                  } catch (e) {
                    toast.error(message(e));
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                <RotateCcw size={15} />
                Regenerate section
              </Button>
            </DepthCard>
          </RiseIn>
          <RiseIn stable delay={80}>
            <DepthCard>
              <CardTitle>
                <span className="flex items-center gap-2">
                  <History size={16} />
                  Versions
                </span>
              </CardTitle>
              {versions.isPending ? (
                <Loading
                  variant="list"
                  label="Loading version history"
                  rows={3}
                />
              ) : versions.error ? (
                <ErrorState error={versions.error} />
              ) : (
                <div>
                  <ul className="space-y-1">
                    {versions.data.items.map((version) => (
                      <li
                        key={version.version_no}
                        className={
                          newVersion === version.version_no
                            ? "motion-version"
                            : undefined
                        }
                      >
                        <button
                          className="glass-nav min-h-11 w-full rounded-lg px-2 py-3 text-left hover:bg-background"
                          onClick={() => setPreview(version)}
                        >
                          <span className="block text-sm font-medium">
                            v{version.version_no} ·{" "}
                            {version.source === "ai" ? "AI draft" : "You"}
                          </span>
                          <span className="mt-1 block text-xs text-muted">
                            {relative(version.created_at)}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                  {versions.data.total > 20 && (
                    <div className="mt-3 border-t border-border pt-3">
                      <div className="flex gap-2">
                        <Button
                          variant="secondary"
                          className="flex-1 px-2"
                          disabled={versionPage === 1}
                          onClick={() => setVersionPage(versionPage - 1)}
                        >
                          Previous
                        </Button>
                        <Button
                          variant="secondary"
                          className="flex-1 px-2"
                          disabled={versionPage * 20 >= versions.data.total}
                          onClick={() => setVersionPage(versionPage + 1)}
                        >
                          Next
                        </Button>
                      </div>
                      <p className="mt-2 text-center text-xs text-muted">
                        Page {versionPage} · {versions.data.total} versions
                      </p>
                    </div>
                  )}
                </div>
              )}
            </DepthCard>
          </RiseIn>
        </aside>
      </div>
      <Dialog
        open={!!review}
        onOpenChange={(open) => {
          if (!open && !busy) setReview(undefined);
        }}
        title="Review before export"
      >
        <p className="text-sm text-muted">
          Review every section in the editor and verify the facts, activities,
          budget and evaluation. AI drafts require your judgement before export.
        </p>
        <ul className="my-4 space-y-2 text-sm" aria-label="Versions to export">
          {review?.proposal.sections.map((s) => (
            <li key={s.key}>
              {review.proposal.placeholder_schema.sections.find(
                (spec) => spec.key === s.key,
              )?.label || s.key}
              {" ? "}v{s.current_version}
            </li>
          ))}
        </ul>
        <label className="flex min-h-11 cursor-pointer items-center gap-3 text-sm">
          <input
            type="checkbox"
            checked={acknowledged}
            onChange={(e) => setAcknowledged(e.target.checked)}
          />
          I have reviewed every section at the listed versions.
        </label>
        {exportError && (
          <p role="alert" className="my-3 text-sm text-danger">
            {exportError}
          </p>
        )}
        <div className="mt-4 flex flex-wrap gap-3">
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => setReview(undefined)}
          >
            Back to editing
          </Button>
          <Button
            disabled={busy || !acknowledged}
            onClick={() => void exportFile()}
          >
            {busy
              ? "Queuing export..."
              : `Confirm ${review?.format.toUpperCase()} export`}
          </Button>
        </div>
      </Dialog>
      <Dialog
        open={!!preview}
        onOpenChange={(open) => {
          if (!open) setPreview(undefined);
        }}
        title={`Version ${preview?.version_no} preview`}
      >
        {preview && (
          <>
            <ContentPreview
              key={preview.version_no}
              content={preview.content}
            />
            <Button
              className="mt-4"
              onClick={async () => {
                try {
                  await editor.current?.flush();
                  const latest = await must(
                    api.GET("/api/v1/proposals/{uuid}/sections/{key}", {
                      params: { path: { uuid: id, key: section.key } },
                    }),
                  );
                  const saved = await must(
                    api.POST(
                      "/api/v1/proposals/{uuid}/sections/{key}/restore/{version}",
                      {
                        params: {
                          path: {
                            uuid: id,
                            key: section.key,
                            version: preview.version_no,
                          },
                        },
                        body: { base_version: latest.current_version },
                      },
                    ),
                  );
                  editor.current?.replace(saved);
                  await query.refetch();
                  await versions.refetch();
                  setPreview(undefined);
                  toast.success("Version restored as a new revision");
                } catch (e) {
                  toast.error(message(e));
                }
              }}
            >
              Restore this version
            </Button>
          </>
        )}
      </Dialog>
    </>
  );
}
