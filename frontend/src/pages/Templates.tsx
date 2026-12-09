import { useState } from "react";
import { toast } from "sonner";
import { api, must, type Schemas, type Template } from "../lib/api";
import { useTemplates } from "../lib/queries";
import { usePermissions } from "../lib/permissions";
import { message } from "../lib/utils";
import {
  Badge,
  Button,
  Card,
  Dialog,
  Empty,
  ErrorState,
  Field,
  Header,
  Input,
  Loading,
  Pagination,
} from "../components/ui";
const example = JSON.stringify(
  {
    sections: [
      { key: "rationale", label: "Rationale" },
      { key: "objectives", label: "Objectives" },
      { key: "target_beneficiaries", label: "Target beneficiaries" },
      { key: "activities", label: "Activities" },
      { key: "budget", label: "Budget" },
      { key: "evaluation", label: "Evaluation" },
    ],
  },
  null,
  2,
);
export default function Templates() {
  const canManage = usePermissions()("templates.manage");
  const [page, setPage] = useState(1);
  const query = useTemplates(page, 20);
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<Template>();
  const [name, setName] = useState("");
  const [version, setVersion] = useState("1");
  const [schema, setSchema] = useState(example);
  const [file, setFile] = useState<File>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();
  function edit(template?: Template) {
    setSelected(template);
    setName(template?.name || "");
    setVersion(template?.version || "1");
    setSchema(
      template ? JSON.stringify(template.placeholder_schema, null, 2) : example,
    );
    setFile(undefined);
    setError(undefined);
    setOpen(true);
  }
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!canManage) return;
    setBusy(true);
    setError(undefined);
    try {
      const parsed: Schemas["PlaceholderSchema"] = JSON.parse(schema);
      if (selected) {
        await must(
          api.PATCH("/api/v1/templates/{uuid}", {
            params: { path: { uuid: selected.uuid } },
            body: { name, placeholder_schema: parsed },
          }),
        );
      } else {
        if (!file) throw new Error("Choose a DOCX template");
        const form = new FormData();
        form.append("file", file);
        form.append("name", name);
        form.append("version", version);
        form.append("placeholder_schema", JSON.stringify(parsed));
        await must(
          api.POST("/api/v1/templates", {
            body: {
              file: file as unknown as string,
              name,
              version,
              placeholder_schema: JSON.stringify(parsed),
            },
            bodySerializer: () => form,
          }),
        );
      }
      setOpen(false);
      void query.refetch();
      toast.success("Template saved");
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Header
        title="Templates"
        subtitle="Institution formats and the sections they require"
      >
        {canManage && <Button onClick={() => edit()}>Upload template</Button>}
      </Header>
      <Card>
        {canManage ? (
          <p className="mb-5 text-sm leading-relaxed text-muted">
            Use <code>{"{{ title }}"}</code> for the title and{" "}
            <code>{"{{p rationale }}"}</code> for section subdocuments. Put each
            section placeholder in its own paragraph. Upload a new version to
            revise a template already used by a proposal.
          </p>
        ) : (
          <p className="mb-5 text-sm leading-relaxed text-muted">
            Browse available institution templates and view their section
            schemas. Administrators manage template uploads and availability.
          </p>
        )}
        {query.isPending ? (
          <Loading variant="table" label="Loading templates" />
        ) : query.error ? (
          <ErrorState error={query.error} />
        ) : !query.data.items.length ? (
          <Empty title="No templates yet">
            {canManage
              ? "Upload your institution’s Word template and define its section placeholders."
              : "Contact an administrator to add an institution template."}
          </Empty>
        ) : (
          <>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Template</th>
                    <th>Version</th>
                    <th>Sections</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {query.data.items.map((template) => (
                    <tr key={template.uuid}>
                      <td className="font-semibold">{template.name}</td>
                      <td>{template.version}</td>
                      <td>{template.placeholder_schema.sections.length}</td>
                      <td>
                        <Badge
                          status={template.is_active ? "succeeded" : "neutral"}
                        >
                          {template.is_active ? "Active" : "Inactive"}
                        </Badge>
                      </td>
                      <td>
                        <div className="flex gap-2">
                          <Button
                            variant="secondary"
                            onClick={() => edit(template)}
                          >
                            View schema
                          </Button>
                          {canManage && (
                            <Button
                              variant="ghost"
                              onClick={async () => {
                                try {
                                  await must(
                                    api.PATCH("/api/v1/templates/{uuid}", {
                                      params: { path: { uuid: template.uuid } },
                                      body: { is_active: !template.is_active },
                                    }),
                                  );
                                  void query.refetch();
                                } catch (e) {
                                  toast.error(message(e));
                                }
                              }}
                            >
                              {template.is_active ? "Deactivate" : "Activate"}
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              total={query.data.total}
              onChange={setPage}
            />
          </>
        )}
      </Card>
      <Dialog
        open={open}
        onOpenChange={setOpen}
        title={selected ? "Template schema" : "Upload template"}
      >
        <form onSubmit={(event) => void submit(event)} className="space-y-4">
          {!!error && <ErrorState error={error} />}
          <Field htmlFor="template-name" label="Name">
            <Input
              id="template-name"
              value={name}
              maxLength={255}
              onChange={(e) => setName(e.target.value)}
              required
              readOnly={!canManage}
            />
          </Field>
          {!selected && (
            <>
              <Field htmlFor="template-version" label="Version">
                <Input
                  id="template-version"
                  value={version}
                  maxLength={40}
                  onChange={(e) => setVersion(e.target.value)}
                  required
                />
              </Field>
              <Field htmlFor="template-file" label="DOCX template">
                <Input
                  id="template-file"
                  type="file"
                  accept=".docx"
                  onChange={(e) => setFile(e.target.files?.[0])}
                  required
                />
              </Field>
            </>
          )}
          <Field htmlFor="template-schema" label="Placeholder schema (JSON)">
            <textarea
              id="template-schema"
              className="min-h-64 font-mono text-xs"
              value={schema}
              onChange={(e) => setSchema(e.target.value)}
              required
              readOnly={!canManage}
            />
          </Field>
          {canManage && (
            <Button disabled={busy}>
              {busy ? "Saving…" : "Save template"}
            </Button>
          )}
        </form>
      </Dialog>
    </>
  );
}
