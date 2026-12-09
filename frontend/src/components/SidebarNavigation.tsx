import {
  FolderOpen,
  LayoutTemplate,
  ListChecks,
  Settings,
  Users,
} from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import type { CSSProperties } from "react";

const links = [
  {
    to: "/projects",
    label: "Projects",
    Icon: FolderOpen,
    permission: "projects.view",
  },
  {
    to: "/templates",
    label: "Templates",
    Icon: LayoutTemplate,
    permission: "templates.view",
  },
  { to: "/jobs", label: "Jobs", Icon: ListChecks, permission: "jobs.view" },
  { to: "/users", label: "Users", Icon: Users, permission: "users.manage" },
  {
    to: "/settings",
    label: "Settings",
    Icon: Settings,
    permission: "settings.view",
  },
];

export function SidebarNavigation({
  permissions,
  onNavigate,
}: {
  permissions: string[];
  onNavigate: () => void;
}) {
  const { pathname } = useLocation();
  const visible = links.filter((link) => permissions.includes(link.permission));
  const index = visible.findIndex(
    ({ to }) =>
      pathname === to ||
      pathname.startsWith(`${to}/`) ||
      (to === "/projects" && pathname.startsWith("/proposals/")),
  );
  return (
    <nav
      className="sidebar-switch-nav"
      aria-label="Workspace navigation"
      data-selected={index >= 0}
      style={{ "--nav-index": Math.max(0, index) } as CSSProperties}
    >
      <span className="sidebar-glass-indicator" aria-hidden="true">
        <span className="sidebar-glass-lens" />
      </span>
      {visible.map(({ to, label, Icon }, position) => (
        <Link
          key={to}
          to={to}
          onClick={onNavigate}
          aria-current={position === index ? "page" : undefined}
          className="sidebar-switch-link"
        >
          <Icon size={18} aria-hidden="true" />
          {label}
        </Link>
      ))}
    </nav>
  );
}
