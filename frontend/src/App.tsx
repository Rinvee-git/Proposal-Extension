import {
  lazy,
  Suspense,
  useState,
  useEffect,
  useRef,
  useCallback,
} from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createBrowserRouter,
  Link,
  NavLink,
  Navigate,
  Outlet,
  RouterProvider,
  useOutletContext,
  useBlocker,
  useLocation,
} from "react-router-dom";
import {
  FolderOpen,
  LayoutTemplate,
  ListChecks,
  LogOut,
  Menu,
  Settings as SettingsIcon,
  X,
} from "lucide-react";
import { api, must, type User } from "./lib/api";
import { Button, Loading } from "./components/ui";
import { SaveBeforeNavigation } from "./lib/navigation";
import { MotionProvider, MotionToggle } from "./components/motion";
import Login from "./pages/Login";
import { Logo } from "./components/brand/Logo";
import { ThemeProvider, ThemeToggle } from "./components/theme";
import Projects from "./pages/Projects";
import NewConversion from "./pages/NewConversion";
import Jobs from "./pages/Jobs";
import Templates from "./pages/Templates";
import Settings, { AuditLog } from "./pages/Settings";
const ProposalEditor = lazy(() => import("./pages/ProposalEditor"));
function Shell() {
  const route = useLocation();
  const saveRef = useRef<() => Promise<void>>();
  const registerSave = useCallback((save: () => Promise<void>) => {
    saveRef.current = save;
    return () => {
      if (saveRef.current === save) saveRef.current = undefined;
    };
  }, []);
  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      !!saveRef.current && currentLocation.pathname !== nextLocation.pathname,
  );
  useEffect(() => {
    if (blocker.state === "blocked") {
      void (async () => {
        try {
          await saveRef.current?.();
          blocker.proceed();
        } catch {
          blocker.reset();
        }
      })();
    }
  }, [blocker]);

  const user = useQuery({
    queryKey: ["me"],
    queryFn: () => must(api.GET("/api/v1/auth/me")),
    retry: false,
  });
  const [menu, setMenu] = useState(false);
  const client = useQueryClient();
  if (user.isPending)
    return (
      <main className="p-8">
        <Loading />
      </main>
    );
  if (user.error) return <Navigate to="/login" replace />;
  const links = [
    { to: "/projects", label: "Projects", icon: FolderOpen },
    { to: "/templates", label: "Templates", icon: LayoutTemplate, admin: true },
    { to: "/jobs", label: "Jobs", icon: ListChecks },
    { to: "/settings", label: "Settings", icon: SettingsIcon, admin: true },
  ];
  return (
    <ThemeProvider key={user.data.uuid} userId={user.data.uuid}>
      <MotionProvider userId={user.data.uuid}>
        <div className="app-glow min-h-screen">
          <div className="flex items-center justify-between border-b border-border bg-surface px-5 py-3 md:hidden">
            <Link to="/projects" className="font-bold text-primary-dark">
              <Logo size={32} />
            </Link>
            <Button
              variant="ghost"
              className="px-3"
              aria-label="Toggle navigation"
              aria-expanded={menu}
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X size={22} /> : <Menu size={22} />}
            </Button>
          </div>
          {menu && (
            <button
              className="fixed inset-0 z-20 bg-overlay/20 md:hidden"
              aria-label="Close navigation"
              onClick={() => setMenu(false)}
            />
          )}
          <aside
            className={`fixed bottom-0 left-0 top-0 z-30 flex w-56 flex-col border-r border-border bg-surface px-3 pb-5 pt-8 transition-transform md:translate-x-0 ${menu ? "translate-x-0" : "-translate-x-full"}`}
          >
            <Link
              to="/projects"
              className="mb-10 flex items-start gap-2.5 px-3"
            >
              <Logo />
            </Link>
            <p className="mb-3 px-3 text-[11px] font-semibold uppercase tracking-[.13em] text-muted">
              Workspace
            </p>
            <nav className="space-y-1">
              {links
                .filter((link) => !link.admin || user.data.role === "admin")
                .map((link) => (
                  <NavLink
                    key={link.to}
                    to={link.to}
                    onClick={() => setMenu(false)}
                    className={({ isActive }) =>
                      `motion-nav flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm ${isActive ? "bg-primary-tint font-semibold text-primary-dark" : "text-muted hover:bg-background"}`
                    }
                  >
                    <link.icon size={18} />
                    {link.label}
                  </NavLink>
                ))}
            </nav>
            <div className="mt-auto border-t border-border px-2 pt-5">
              <p className="truncate text-[13px] font-semibold">
                {user.data.email}
              </p>
              <p className="mt-1 text-xs capitalize text-muted">
                {user.data.role}
              </p>
              <ThemeToggle compact />
              <MotionToggle compact />
              <Button
                variant="ghost"
                className="mt-3 w-full justify-start px-0"
                onClick={async () => {
                  await must(api.POST("/api/v1/auth/logout"));
                  client.clear();
                  location.assign("/login");
                }}
              >
                <LogOut size={16} />
                Sign out
              </Button>
            </div>
          </aside>
          <main className="mx-auto flex max-w-[1900px] flex-col gap-5 px-5 py-7 md:ml-56 md:px-9 md:py-8">
            <Suspense fallback={<Loading />}>
              <SaveBeforeNavigation.Provider value={registerSave}>
                <div
                  key={route.pathname}
                  className={`${route.pathname.startsWith("/proposals/") ? "" : "motion-route"} flex flex-col gap-5`}
                >
                  <Outlet context={user.data} />
                </div>
              </SaveBeforeNavigation.Provider>
            </Suspense>
          </main>
        </div>
      </MotionProvider>
    </ThemeProvider>
  );
}
function AdminOnly() {
  const user = useOutletContext<User>();
  return user.role === "admin" ? (
    <Outlet />
  ) : (
    <Navigate to="/projects" replace />
  );
}
const router = createBrowserRouter([
  { path: "/login", element: <Login /> },
  {
    element: <Shell />,
    children: [
      { path: "/", element: <Navigate to="/projects" replace /> },
      { path: "/projects", element: <Projects /> },
      { path: "/projects/new", element: <NewConversion key="new" /> },
      { path: "/projects/:id", element: <NewConversion /> },
      { path: "/proposals/:id", element: <ProposalEditor /> },
      { path: "/jobs", element: <Jobs /> },
      {
        element: <AdminOnly />,
        children: [
          { path: "/templates", element: <Templates /> },
          { path: "/settings", element: <Settings /> },
          { path: "/settings/audit", element: <AuditLog /> },
        ],
      },
      {
        path: "*",
        element: (
          <div>
            <h1 className="text-2xl font-bold">Page not found</h1>
            <Button asChild className="mt-5">
              <Link to="/projects">Back to projects</Link>
            </Button>
          </div>
        ),
      },
    ],
  },
]);
export default function App() {
  return <RouterProvider router={router} />;
}
