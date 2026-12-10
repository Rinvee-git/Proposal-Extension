import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api, must } from "../lib/api";
import { useSettings } from "../lib/queries";
import { usePermissions } from "../lib/permissions";
import { message, relative } from "../lib/utils";
import {
  Button,
  Card,
  CardTitle,
  ErrorState,
  Field,
  Header,
  Loading,
  Pagination,
  Select,
} from "../components/ui";
import { providerNames } from "./NewConversion";
import { RiseIn, MotionToggle } from "../components/motion";
import { ThemeToggle } from "../components/theme";
export default function Settings() {
  const allowed = usePermissions();
  const canManage = allowed("settings.manage");
  const query = useSettings();
  const client = useQueryClient();
  const [savingModel, setSavingModel] = useState(false);
  const models = useQuery({
    queryKey: ["ollama-models"],
    queryFn: () => must(api.GET("/api/v1/settings/ollama-models")),
    enabled: query.data?.providers.includes("ollama") ?? false,
    staleTime: 30_000,
  });
  if (query.isPending)
    return <Loading variant="settings" label="Loading settings" />;
  if (query.error) return <ErrorState error={query.error} />;
  return (
    <>
      <Header
        title="Settings"
        subtitle="Workspace preferences and drafting configuration"
      />
      <RiseIn stable>
        <Card>
          <CardTitle>Display preferences</CardTitle>
          <ThemeToggle />
          <MotionToggle />
        </Card>
      </RiseIn>
      <RiseIn stable>
        <div className="grid gap-5 lg:grid-cols-2">
          <Card>
            <CardTitle>AI provider</CardTitle>
            <Field htmlFor="default-provider" label="Default drafting provider">
              <Select
                id="default-provider"
                value={query.data.default_provider}
                disabled={!canManage}
                onChange={async (e) => {
                  if (!canManage) return;
                  try {
                    await must(
                      api.PATCH("/api/v1/settings", {
                        body: {
                          default_provider: e.target.value,
                          confirm_external_transfer: false,
                        },
                      }),
                    );
                    void client.invalidateQueries({ queryKey: ["settings"] });
                  } catch (error) {
                    toast.error(message(error));
                  }
                }}
              >
                {query.data.providers.map((kind) => (
                  <option key={kind} value={kind}>
                    {providerNames[kind] || kind}
                  </option>
                ))}
              </Select>
            </Field>
            {query.data.providers.includes("ollama") && (
              <div className="mt-5 border-t border-border pt-5">
                <Field htmlFor="ollama-model" label="Ollama model">
                  <Select
                    id="ollama-model"
                    value={query.data.ollama_model}
                    disabled={
                      !canManage || savingModel || !models.data?.available
                    }
                    onChange={async (e) => {
                      if (!canManage) return;
                      setSavingModel(true);
                      try {
                        await must(
                          api.PATCH("/api/v1/settings", {
                            body: {
                              ollama_model: e.target.value,
                              confirm_external_transfer: false,
                            },
                          }),
                        );
                        await client.invalidateQueries({
                          queryKey: ["settings"],
                        });
                        toast.success("Ollama model updated");
                      } catch (error) {
                        toast.error(message(error));
                      } finally {
                        setSavingModel(false);
                      }
                    }}
                  >
                    {!models.data?.models.includes(query.data.ollama_model) && (
                      <option value={query.data.ollama_model}>
                        {query.data.ollama_model}
                        {models.data?.available ? " (not installed)" : ""}
                      </option>
                    )}
                    {models.data?.models.map((model) => (
                      <option key={model} value={model}>
                        {model}
                      </option>
                    ))}
                  </Select>
                </Field>
                <p className="mt-2 text-[13px] leading-relaxed text-muted">
                  Used when Ollama is selected. The model tag identifies the
                  version and size, for example qwen2.5:1.5b. Changes apply to
                  new drafts and section regeneration; running jobs keep their
                  selected model.
                </p>
                {models.isPending ? (
                  <p role="status" className="mt-2 text-sm text-muted">
                    Loading installed models...
                  </p>
                ) : models.error || !models.data?.available ? (
                  <p role="status" className="mt-2 text-sm text-muted">
                    Cannot connect to Ollama. Start the service, then refresh
                    the model list.
                  </p>
                ) : models.data.models.length === 0 ? (
                  <p role="status" className="mt-2 text-sm text-muted">
                    No models are installed. Install a model in Ollama, then
                    refresh the list.
                  </p>
                ) : !models.data.models.includes(query.data.ollama_model) ? (
                  <p role="status" className="mt-2 text-sm text-muted">
                    The selected model is not installed. Choose an available
                    model before drafting.
                  </p>
                ) : null}
                <Button
                  variant="secondary"
                  className="mt-3"
                  disabled={models.isFetching}
                  onClick={() => void models.refetch()}
                >
                  {models.isFetching
                    ? "Refreshing models..."
                    : "Refresh models"}
                </Button>
              </div>
            )}
            {!canManage && (
              <p className="mt-3 text-sm text-muted">
                AI configuration is read-only. Contact an administrator to
                change the drafting provider.
              </p>
            )}
          </Card>
          <Card>
            <CardTitle>Processing configuration</CardTitle>
            <p className="mb-5 text-[13px] text-muted">
              Managed through environment variables. Restart the app after
              changes.
            </p>
            <dl className="space-y-4 text-sm">
              {[
                ["Job workers", query.data.job_workers],
                ["AI timeout", `${query.data.ai_timeout_s}s`],
                ["PDF timeout", `${query.data.pdf_timeout_s}s`],
                ["Upload limit", `${query.data.max_upload_mb} MB`],
                ["PDF export", query.data.pdf_enabled ? "Enabled" : "Disabled"],
              ].map(([label, value]) => (
                <div
                  className="flex justify-between border-b border-border pb-3"
                  key={label}
                >
                  <dt className="text-muted">{label}</dt>
                  <dd className="font-medium">{value}</dd>
                </div>
              ))}
            </dl>
            {allowed("audit.view") && (
              <Button asChild variant="secondary" className="mt-5">
                <Link to="/settings/audit">View audit log</Link>
              </Button>
            )}
          </Card>
        </div>
      </RiseIn>
    </>
  );
}
export function AuditLog() {
  const [page, setPage] = useState(1);
  const query = useQuery({
    queryKey: ["audit", page],
    queryFn: () =>
      must(api.GET("/api/v1/settings/audit", { params: { query: { page } } })),
  });
  return (
    <>
      <Header
        title="Audit log"
        subtitle="Administrative actions and document-processing activity"
      />
      <Card>
        {query.isPending ? (
          <Loading variant="table" label="Loading audit log" />
        ) : query.error ? (
          <ErrorState error={query.error} />
        ) : (
          <>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Action</th>
                    <th>Entity</th>
                    <th>Public ID</th>
                    <th>When</th>
                  </tr>
                </thead>
                <tbody>
                  {query.data.items.map((event) => (
                    <tr key={event.uuid}>
                      <td className="font-medium">{event.action}</td>
                      <td>{event.entity_type}</td>
                      <td className="font-mono text-xs">{event.entity_id}</td>
                      <td>{relative(event.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              total={query.data.total}
              page={page}
              onChange={setPage}
            />
          </>
        )}
      </Card>
    </>
  );
}
