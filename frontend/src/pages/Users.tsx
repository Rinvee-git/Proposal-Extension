import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, must, type Schemas } from "../lib/api";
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
  Select,
} from "../components/ui";

type ManagedUser = Schemas["ManagedUserView"];
type Role = Schemas["CreateUser"]["role"];
const roles = { author: "User", reviewer: "Reviewer", admin: "Admin" };

export default function Users() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<ManagedUser>();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("author");
  const [active, setActive] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => must(api.GET("/api/v1/auth/me")),
  });
  const query = useQuery({
    queryKey: ["users", page, search],
    queryFn: () =>
      must(
        api.GET("/api/v1/users", {
          params: { query: { page, page_size: 20, search } },
        }),
      ),
  });
  const protectedAccount =
    selected?.protected || selected?.uuid === me.data?.uuid;
  function edit(user?: ManagedUser) {
    setSelected(user);
    setEmail(user?.email ?? "");
    setRole((user?.role as Role) ?? "author");
    setActive(user?.is_active ?? true);
    setPassword("");
    setError(undefined);
    setOpen(true);
  }
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      if (selected) {
        await must(
          api.PATCH("/api/v1/users/{uuid}", {
            params: { path: { uuid: selected.uuid } },
            body: {
              role,
              is_active: active,
              ...(password ? { password } : {}),
            },
          }),
        );
      } else {
        await must(
          api.POST("/api/v1/users", { body: { email, password, role } }),
        );
      }
      setPassword("");
      setOpen(false);
      await query.refetch();
      toast.success(selected ? "Account updated" : "Account created");
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Header
        title="Users"
        subtitle="Manage accounts, roles, and workspace access"
      >
        <Button onClick={() => edit()}>Create account</Button>
      </Header>
      <Card>
        <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
          <p className="max-w-xl text-sm leading-relaxed text-muted">
            New institutional Google sign-ins receive User access. Only
            administrators can change roles or create password accounts.
          </p>
          <div className="w-full sm:w-72">
            <Field label="Search by email" htmlFor="user-search">
              <Input
                id="user-search"
                type="search"
                maxLength={254}
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value);
                  setPage(1);
                }}
              />
            </Field>
          </div>
        </div>
        {query.isPending ? (
          <Loading variant="table" label="Loading users" />
        ) : query.error ? (
          <ErrorState error={query.error} retry={() => void query.refetch()} />
        ) : !query.data.items.length ? (
          <Empty title="No accounts found">
            Try a different email or create an account.
          </Empty>
        ) : (
          <>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Email</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>Google sign-in</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {query.data.items.map((user) => (
                    <tr key={user.uuid}>
                      <td className="font-semibold">
                        {user.email}
                        {user.protected && (
                          <span className="mt-1 block text-xs font-normal text-muted">
                            Owner administrator
                          </span>
                        )}
                      </td>
                      <td>
                        {roles[user.role as keyof typeof roles] ?? user.role}
                      </td>
                      <td>
                        <Badge
                          status={user.is_active ? "succeeded" : "neutral"}
                        >
                          {user.is_active ? "Active" : "Disabled"}
                        </Badge>
                      </td>
                      <td>{user.google_linked ? "Linked" : "Not linked"}</td>
                      <td>
                        <Button
                          variant="secondary"
                          aria-label={`Manage ${user.email}`}
                          onClick={() => edit(user)}
                        >
                          Manage
                        </Button>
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
        onOpenChange={(value) => {
          if (!busy) {
            setOpen(value);
            if (!value) setPassword("");
          }
        }}
        title={selected ? "Manage account" : "Create account"}
      >
        <form onSubmit={(event) => void submit(event)} className="space-y-4">
          {!!error && <ErrorState error={error} />}
          <Field label="Email address" htmlFor="account-email">
            <Input
              id="account-email"
              type="email"
              autoComplete="off"
              required
              maxLength={254}
              disabled={!!selected || busy}
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </Field>
          <Field label="Role" htmlFor="account-role">
            <Select
              id="account-role"
              value={role}
              disabled={protectedAccount || busy}
              onChange={(event) => setRole(event.target.value as Role)}
            >
              {Object.entries(roles).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </Field>
          <p className="text-xs leading-relaxed text-muted">
            Users manage their own projects. Reviewers can review all projects.
            Admins also manage users, templates, and settings.
          </p>
          {selected && (
            <Field label="Account access" htmlFor="account-active">
              <Select
                id="account-active"
                value={String(active)}
                disabled={protectedAccount || busy}
                onChange={(event) => setActive(event.target.value === "true")}
              >
                <option value="true">Active</option>
                <option value="false">Disabled</option>
              </Select>
            </Field>
          )}
          {selected?.uuid !== me.data?.uuid && (
            <Field
              label={selected ? "New password (optional)" : "Password"}
              htmlFor="account-password"
            >
              <Input
                id="account-password"
                type="password"
                autoComplete="new-password"
                required={!selected}
                minLength={12}
                maxLength={512}
                disabled={busy}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </Field>
          )}
          <p className="text-xs leading-relaxed text-muted">
            {selected
              ? "Role, access, and password changes sign the account out of existing sessions."
              : "Use at least 12 characters. Share the credentials securely; no email is sent automatically."}
          </p>
          {protectedAccount && (
            <p className="text-sm text-muted">
              This administrator cannot be disabled or demoted.
            </p>
          )}
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="secondary"
              disabled={busy}
              onClick={() => {
                setOpen(false);
                setPassword("");
              }}
            >
              Cancel
            </Button>
            <Button disabled={busy}>
              {busy ? "Saving…" : selected ? "Save changes" : "Create account"}
            </Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
