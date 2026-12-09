import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Activity, ClipboardCheck, FileCheck2, Plus } from "lucide-react";
import { api, must } from "../lib/api";
import { relative } from "../lib/utils";
import {
  DepthCard,
  RiseIn,
  LayerStack,
  StatusBadge,
} from "../components/motion";
import {
  Button,
  Card,
  CardTitle,
  Empty,
  ErrorState,
  Header,
  Loading,
  Pagination,
} from "../components/ui";
export const statusLabels: Record<string, string> = {
  uploaded: "Uploaded",
  converting: "Converting",
  in_review: "In review",
  exported: "Exported",
  failed: "Failed",
  cancelled: "Cancelled",
};
export default function Projects() {
  const [page, setPage] = useState(1);
  const query = useQuery({
    queryKey: ["projects", page],
    queryFn: () =>
      must(api.GET("/api/v1/projects", { params: { query: { page } } })),
    refetchInterval: 10000,
  });
  const stats = useQuery({
    queryKey: ["project-stats"],
    queryFn: () => must(api.GET("/api/v1/projects/stats")),
    refetchInterval: 10000,
  });
  return (
    <>
      <Header
        title="Projects"
        subtitle="Research documents and their extension proposals"
      >
        <LayerStack />
        <Button asChild>
          <Link to="/projects/new">
            <Plus size={17} />
            New conversion
          </Link>
        </Button>
      </Header>
      <div className="grid gap-4 md:grid-cols-3">
        {[
          { label: "Running jobs", key: "running_jobs", icon: Activity },
          {
            label: "Awaiting review",
            key: "awaiting_review",
            icon: ClipboardCheck,
          },
          { label: "Exported", key: "exported", icon: FileCheck2 },
        ].map((item, index) => (
          <RiseIn key={item.key} delay={80 * (index + 1)}>
            <DepthCard tilt>
              <div className="flex items-center justify-between">
                <span className="text-sm text-muted">{item.label}</span>
                <item.icon size={18} className="text-primary" />
              </div>
              <div className="mt-4 text-3xl font-semibold tracking-tight text-navy">
                {stats.isPending ? (
                  <Loading
                    variant="stat"
                    label={`Loading ${item.label.toLowerCase()}`}
                  />
                ) : stats.data ? (
                  (stats.data[item.key] ?? 0)
                ) : (
                  "\u2014"
                )}
              </div>
            </DepthCard>
          </RiseIn>
        ))}
      </div>
      {stats.error && (
        <ErrorState error={stats.error} retry={() => void stats.refetch()} />
      )}
      <RiseIn stable delay={240}>
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <CardTitle>Recent projects</CardTitle>
            <span className="text-xs text-muted">
              Your research, ready for impact
            </span>
          </div>
          {query.isPending ? (
            <Loading variant="table" label="Loading projects" />
          ) : query.error ? (
            <ErrorState
              error={query.error}
              retry={() => void query.refetch()}
            />
          ) : !query.data.items.length ? (
            <Empty title="Start with a research document">
              <p>
                Upload completed research and turn its findings into a practical
                extension proposal.
              </p>
              <Button asChild className="mt-5">
                <Link to="/projects/new">New conversion</Link>
              </Button>
            </Empty>
          ) : (
            <>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Project</th>
                      <th>Status</th>
                      <th>Template</th>
                      <th>Updated</th>
                    </tr>
                  </thead>
                  <tbody>
                    {query.data.items.map((project) => (
                      <tr key={project.uuid} className="hover:bg-background/60">
                        <td>
                          <Link
                            className="block min-h-11 min-w-48 py-1"
                            to={
                              project.proposal_uuid
                                ? `/proposals/${project.proposal_uuid}`
                                : `/projects/${project.uuid}`
                            }
                          >
                            <span className="font-semibold">
                              {project.title}
                            </span>
                            <span className="mt-1 block text-[13px] text-muted">
                              {project.source_name || "No document uploaded"}
                            </span>
                          </Link>
                        </td>
                        <td>
                          <StatusBadge status={project.status}>
                            {statusLabels[project.status] || project.status}
                          </StatusBadge>
                        </td>
                        <td className="text-muted">
                          {project.template_name || "—"}
                        </td>
                        <td className="whitespace-nowrap text-muted">
                          {relative(project.updated_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination
                page={page}
                onChange={setPage}
                total={query.data.total}
              />
            </>
          )}
        </Card>
      </RiseIn>
      <p className="text-center text-xs text-muted">
        Every proposal is a draft. Review the evidence and institution
        requirements before sharing.
      </p>
    </>
  );
}
