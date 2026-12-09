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
  Dialog,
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
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  async function enable(value: boolean) {
    if (!canManage) return;
    setBusy(true);
    try {
      await must(
        api.PATCH("/api/v1/settings", {
          body: {
            external_ai_enabled: value,
            confirm_external_transfer: value,
          },
        }),
      );
      await client.invalidateQueries({ queryKey: ["settings"] });
      setConfirm(false);
      toast.success("AI privacy setting updated");
    } catch (e) {
      toast.error(message(e));
    } finally {
      setBusy(false);
    }
  }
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
            {!canManage && (
              <p className="mt-3 text-sm text-muted">
                AI configuration is read-only. Contact an administrator to
                change the provider or data-transfer settings.
              </p>
            )}
            <div className="mt-6 border-t border-border pt-5">
              <h3 className="text-sm font-semibold">
                External AI data transfer
              </h3>
              <p className="mt-2 text-[13px] leading-relaxed text-muted">
                External providers receive research text off-site. Administrator
                consent is required and each conversion is recorded in the audit
                log.
              </p>
              <p className="mt-3 text-[13px] text-muted">
                Endpoint credentials:{" "}
                {query.data.external_configured
                  ? "configured"
                  : "not configured in environment"}
              </p>
              {canManage ? (
                <Button
                  variant={
                    query.data.external_ai_enabled ? "secondary" : "default"
                  }
                  className="mt-4"
                  disabled={busy}
                  onClick={() =>
                    query.data.external_ai_enabled
                      ? void enable(false)
                      : setConfirm(true)
                  }
                >
                  {query.data.external_ai_enabled
                    ? "Disable external AI"
                    : "Enable external AI"}
                </Button>
              ) : (
                <p className="mt-4 text-sm font-medium">
                  External AI:{" "}
                  {query.data.external_ai_enabled ? "Enabled" : "Disabled"}
                </p>
              )}
            </div>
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
      <Dialog
        open={confirm}
        onOpenChange={setConfirm}
        title="Allow off-site document processing?"
      >
        <p className="text-sm leading-relaxed text-muted">
          Enabling external AI allows configured providers to receive document
          text. Confirm that your institution approves the provider and the data
          transfer. Conversion activity will be recorded in the audit log.
        </p>
        <div className="mt-6 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirm(false)}>
            Cancel
          </Button>
          <Button disabled={busy} onClick={() => void enable(true)}>
            Confirm and enable
          </Button>
        </div>
      </Dialog>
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
