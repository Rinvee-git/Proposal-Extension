import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertCircle, Check, FileText } from "lucide-react";
import { DepthCard, RiseIn, LayerStack } from "../components/motion";
import { toast } from "sonner";
import { api, must, uploadSource, type Structure } from "../lib/api";
import { useJob, useSettings, useTemplates } from "../lib/queries";
import { message } from "../lib/utils";
import { JobProgress } from "../components/JobProgress";
import {
  Badge,
  Button,
  Card,
  CardTitle,
  ErrorState,
  Field,
  Header,
  Input,
  Loading,
  Progress,
  Select,
} from "../components/ui";
export const providerNames: Record<string, string> = {
  disabled: "Disabled (manual drafting)",
  stub: "Deterministic stub (testing)",
  ollama: "Ollama (local)",
  external: "External API (admin-approved)",
};
export default function NewConversion() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File>();
  const [dragging, setDragging] = useState(false);
  const [progress, setProgress] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();
  const [template, setTemplate] = useState("");
  const [provider, setProvider] = useState("");
  const [structure, setStructure] = useState<Structure>();
  const [step, setStep] = useState(id ? 2 : 1);
  const [jobId, setJobId] = useState<string | undefined>(() =>
    id ? sessionStorage.getItem(`project-job:${id}`) || undefined : undefined,
  );
  const input = useRef<HTMLInputElement>(null);
  const settings = useSettings();
  const templates = useTemplates();
  const job = useJob(jobId);
  const project = useQuery({
    queryKey: ["project", id],
    queryFn: () =>
      must(
        api.GET("/api/v1/projects/{uuid}", { params: { path: { uuid: id! } } }),
      ),
    enabled: !!id,
  });
  useEffect(() => {
    if (project.data?.proposal_uuid && !jobId)
      navigate(`/proposals/${project.data.proposal_uuid}`, { replace: true });
  }, [project.data, jobId, navigate]);
  const preview = useQuery({
    queryKey: ["extraction", id],
    queryFn: () =>
      must(
        api.GET("/api/v1/projects/{uuid}/extraction", {
          params: { path: { uuid: id! } },
        }),
      ),
    enabled: !!id && !!project.data?.source_name && !jobId,
  });
  const displayedStructure = structure || preview.data;
  const chosenTemplate =
    template || templates.data?.items.find((t) => t.is_active)?.uuid || "";
  const chosenProvider =
    provider || settings.data?.default_provider || "disabled";
  const activeStep = job.data?.status === "succeeded" ? 4 : jobId ? 3 : step;
  async function upload() {
    if (!file) return;
    setBusy(true);
    setError(undefined);
    try {
      const created = id
        ? { uuid: id }
        : await must(
            api.POST("/api/v1/projects", {
              body: {
                title: title.trim() || file.name.replace(/\.(docx|pdf)$/i, ""),
              },
            }),
          );
      await uploadSource(created.uuid, file, setProgress);
      toast.success("Source document validated and uploaded");
      navigate(`/projects/${created.uuid}`, { replace: true });
      setStep(2);
      if (id) void project.refetch();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }
  async function generate() {
    if (!id || !displayedStructure) return;
    setBusy(true);
    setError(undefined);
    try {
      await must(
        api.PUT("/api/v1/projects/{uuid}/extraction", {
          params: { path: { uuid: id } },
          body: displayedStructure,
        }),
      );
      const started = await must(
        api.POST("/api/v1/projects/{uuid}/conversions", {
          params: { path: { uuid: id } },
          body: { template_uuid: chosenTemplate, provider: chosenProvider },
        }),
      );
      sessionStorage.setItem(`project-job:${id}`, started.uuid);
      setJobId(started.uuid);
      setStep(3);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }
  function choose(candidate?: File) {
    if (!candidate) return;
    if (!/\.(docx|pdf)$/i.test(candidate.name)) {
      setError(new Error("Choose a .docx or .pdf document"));
      return;
    }
    if (
      settings.data &&
      candidate.size > settings.data.max_upload_mb * 1024 ** 2
    ) {
      setError(
        new Error(`Maximum file size is ${settings.data.max_upload_mb} MB`),
      );
      return;
    }
    setError(undefined);
    setFile(candidate);
  }
  if (id && project.isPending)
    return <Loading variant="page" label="Loading research project" />;
  if (project.error)
    return (
      <ErrorState error={project.error} retry={() => void project.refetch()} />
    );
  return (
    <>
      <Header
        title="New conversion"
        subtitle="Upload research, choose a template, review the generated draft"
      >
        <Badge status="running">
          Step {activeStep} of 4:{" "}
          {
            ["Upload", "Extraction preview", "Generate", "Review"][
              activeStep - 1
            ]
          }
        </Badge>
      </Header>
      <nav
        aria-label="Conversion steps"
        className="flex flex-wrap gap-3 border-b border-border pb-5"
      >
        {["Upload", "Extraction preview", "Generate", "Review"].map(
          (name, index) => (
            <span
              key={name}
              className={`flex items-center gap-2 text-[13px] ${index + 1 === activeStep ? "font-semibold text-primary-dark" : "text-muted"}`}
            >
              <span
                className={`flex h-6 w-6 items-center justify-center rounded-full ${index + 1 <= activeStep ? "bg-primary-tint text-primary-dark" : "bg-neutral-soft"}`}
              >
                {index + 1 < activeStep ? <Check size={13} /> : index + 1}
              </span>
              {name}
            </span>
          ),
        )}
      </nav>
      {!!error && <ErrorState error={error} />}
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(300px,2fr)]">
        <div className="space-y-5">
          <RiseIn stable>
            <DepthCard>
              <CardTitle>Source document</CardTitle>
              {!id || !project.data?.source_name ? (
                <>
                  <Field label="Project title" htmlFor="project-title">
                    <Input
                      id="project-title"
                      value={title}
                      onChange={(e) => setTitle(e.target.value)}
                      placeholder="A name for this research project"
                      maxLength={255}
                    />
                  </Field>
                  <div
                    className="motion-drop mt-4 rounded-xl border-2 border-dashed border-border bg-background/50 px-6 py-9 text-center"
                    data-dragging={dragging}
                    onDragOver={(e) => {
                      e.preventDefault();
                      if (!busy) setDragging(true);
                    }}
                    onDragLeave={(e) => {
                      if (
                        !e.currentTarget.contains(
                          e.relatedTarget as Node | null,
                        )
                      )
                        setDragging(false);
                    }}
                    onDrop={(e) => {
                      e.preventDefault();
                      setDragging(false);
                      if (!busy) choose(e.dataTransfer.files[0]);
                    }}
                  >
                    <div className="flex justify-center">
                      <LayerStack running={!busy} />
                    </div>
                    <p className="font-semibold">Drop a .docx or .pdf here</p>
                    <p className="mt-2 text-[13px] text-muted">
                      Type, size and checksum are validated on upload
                    </p>
                    <input
                      ref={input}
                      type="file"
                      accept=".docx,.pdf"
                      className="sr-only"
                      aria-label="Source document"
                      onChange={(e) => choose(e.target.files?.[0])}
                    />
                    <Button
                      className="mt-5"
                      variant="secondary"
                      disabled={busy}
                      onClick={() => input.current?.click()}
                    >
                      Choose file
                    </Button>
                  </div>
                  {file && (
                    <div className="mt-4 flex items-center gap-3 rounded-lg bg-primary-tint p-3">
                      <FileText size={20} className="text-primary" />
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium">
                          {file.name}
                        </p>
                        <p className="text-xs text-muted">
                          {(file.size / 1024).toFixed(1)} KB
                        </p>
                      </div>
                    </div>
                  )}
                  {busy && (
                    <div className="mt-4 space-y-2">
                      <Progress value={progress} />
                      <p className="text-xs text-muted">
                        Uploading {progress}%
                      </p>
                    </div>
                  )}
                  <Button
                    className="mt-5"
                    disabled={!file || busy}
                    onClick={() => void upload()}
                  >
                    {busy ? "Uploading�" : "Upload and preview extraction"}
                  </Button>
                </>
              ) : (
                <div className="flex items-center gap-3 rounded-lg bg-primary-tint p-4">
                  <FileText size={24} className="text-primary" />
                  <div>
                    <p className="text-sm font-semibold">
                      {project.data.source_name}
                    </p>
                    <p className="mt-1 text-[13px] text-muted">
                      Uploaded and validated � {project.data.title}
                    </p>
                  </div>
                </div>
              )}
            </DepthCard>
          </RiseIn>
          {!!id && !jobId && (
            <Card>
              <CardTitle>Extraction preview</CardTitle>
              <p className="mb-5 text-[13px] leading-relaxed text-muted">
                Review the detected research structure. Correct these fields
                before generating your draft; your corrections guide the
                proposal.
              </p>
              {preview.isPending ? (
                <Loading variant="form" label="Loading extraction preview" />
              ) : preview.error ? (
                <ErrorState
                  error={preview.error}
                  retry={() => void preview.refetch()}
                />
              ) : (
                displayedStructure && (
                  <div className="space-y-4">
                    {(
                      [
                        "title",
                        "objectives",
                        "methods",
                        "findings",
                        "recommendations",
                      ] as const
                    ).map((key) => (
                      <Field
                        key={key}
                        label={key[0].toUpperCase() + key.slice(1)}
                        htmlFor={`extraction-${key}`}
                      >
                        <textarea
                          id={`extraction-${key}`}
                          className={key === "title" ? "min-h-16" : ""}
                          value={displayedStructure[key] || ""}
                          maxLength={key === "title" ? 1000 : 100000}
                          onChange={(e) =>
                            setStructure({
                              ...displayedStructure,
                              [key]: e.target.value,
                            })
                          }
                        />
                      </Field>
                    ))}
                  </div>
                )
              )}
            </Card>
          )}
          <RiseIn stable>
            <DepthCard>
              <CardTitle>Options</CardTitle>
              {templates.error ? (
                <ErrorState error={templates.error} />
              ) : settings.error ? (
                <ErrorState error={settings.error} />
              ) : templates.isPending || settings.isPending ? (
                <Loading
                  variant="form"
                  rows={2}
                  label="Loading conversion options"
                />
              ) : (
                <>
                  <div className="grid gap-4 md:grid-cols-2">
                    <Field label="Proposal template" htmlFor="template">
                      <Select
                        id="template"
                        value={chosenTemplate}
                        onChange={(e) => setTemplate(e.target.value)}
                        disabled={!!jobId}
                      >
                        <option value="">Choose a template</option>
                        {templates.data?.items
                          .filter((t) => t.is_active)
                          .map((t) => (
                            <option key={t.uuid} value={t.uuid}>
                              {t.name} � {t.version}
                            </option>
                          ))}
                      </Select>
                    </Field>
                    <Field label="AI provider" htmlFor="provider">
                      <Select
                        id="provider"
                        value={chosenProvider}
                        onChange={(e) => setProvider(e.target.value)}
                        disabled={!!jobId}
                      >
                        {settings.data?.providers.map((kind) => (
                          <option key={kind} value={kind}>
                            {providerNames[kind] || kind}
                          </option>
                        ))}
                      </Select>
                    </Field>
                  </div>
                  {chosenProvider === "ollama" && settings.data && (
                    <p className="mt-3 text-sm text-muted">
                      Ollama model:{" "}
                      <span className="font-medium">
                        {settings.data.ollama_model}
                      </span>
                      . Administrators can change the model in Settings.
                    </p>
                  )}
                  <div
                    className={`mt-4 flex items-start gap-2 rounded-lg p-3 text-[13px] leading-relaxed ${chosenProvider === "external" ? "border border-warning bg-warning-soft text-warning" : "text-muted"}`}
                    role={chosenProvider === "external" ? "alert" : undefined}
                  >
                    <AlertCircle size={16} className="mt-0.5 shrink-0" />
                    <p>
                      External providers send document text off-site and are
                      recorded in the audit log.
                    </p>
                  </div>
                  {!templates.isPending &&
                    !templates.data?.items.some((t) => t.is_active) && (
                      <p className="mt-3 text-sm text-muted">
                        An administrator needs to upload an active template in
                        Templates.
                      </p>
                    )}
                  {!!id && !jobId && (
                    <Button
                      className="mt-4 w-full"
                      disabled={
                        busy ||
                        !displayedStructure ||
                        !chosenTemplate ||
                        !!preview.error
                      }
                      onClick={() => void generate()}
                    >
                      {busy
                        ? "Starting�"
                        : chosenProvider === "disabled"
                          ? "Create manual draft"
                          : "Generate proposal"}
                    </Button>
                  )}
                  {job.data &&
                    ["failed", "cancelled"].includes(job.data.status) && (
                      <Button
                        variant="secondary"
                        className="mt-4"
                        onClick={async () => {
                          try {
                            await must(
                              api.POST("/api/v1/jobs/{uuid}/retry", {
                                params: { path: { uuid: job.data.uuid } },
                              }),
                            );
                            void job.refetch();
                          } catch (e) {
                            toast.error(message(e));
                          }
                        }}
                      >
                        Retry job
                      </Button>
                    )}
                </>
              )}
            </DepthCard>
          </RiseIn>
          <Link
            className="inline-flex min-h-11 items-center text-sm font-medium text-primary"
            to="/projects"
          >
            Back to projects
          </Link>
        </div>
        <div className="space-y-4">
          <JobProgress
            loading={!!jobId && job.isPending}
            job={job.data}
            refresh={() => void job.refetch()}
          />
          {job.error && (
            <ErrorState error={job.error} retry={() => void job.refetch()} />
          )}
        </div>
      </div>
    </>
  );
}
