import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api, must } from "../lib/api";
import { message, relative, resultString } from "../lib/utils";
import { RiseIn } from "../components/motion";
import {
  Badge,
  Button,
  Card,
  Empty,
  ErrorState,
  Header,
  Loading,
  Pagination,
  Progress,
  Select,
} from "../components/ui";
export default function Jobs() {
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const query = useQuery({
    queryKey: ["jobs", status, page],
    queryFn: () =>
      must(
        api.GET("/api/v1/jobs", {
          params: { query: { page, status: status || undefined } },
        }),
      ),
    refetchInterval: (query) =>
      query.state.data?.items.some((job) =>
        ["queued", "running"].includes(job.status),
      )
        ? 2000
        : false,
  });
  return (
    <>
      <Header title="Jobs" subtitle="Monitor conversion and export progress">
        <label className="sr-only" htmlFor="job-filter">
          Filter status
        </label>
        <Select
          id="job-filter"
          className="w-44"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
        >
          <option value="">All statuses</option>
          {["queued", "running", "succeeded", "failed", "cancelled"].map(
            (s) => (
              <option key={s}>{s}</option>
            ),
          )}
        </Select>
        <Button variant="secondary" onClick={() => void query.refetch()}>
          Refresh
        </Button>
      </Header>
      <RiseIn stable>
        <Card>
          {query.isPending ? (
            <Loading variant="table" label="Loading jobs" />
          ) : query.error ? (
            <ErrorState
              error={query.error}
              retry={() => void query.refetch()}
            />
          ) : !query.data.items.length ? (
            <Empty title="No jobs to show">
              Conversions and exports appear here once started.
            </Empty>
          ) : (
            <>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Type</th>
                      <th>Status</th>
                      <th>Progress</th>
                      <th>Attempts</th>
                      <th>Started</th>
                      <th>Duration</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {query.data.items.map((job) => (
                      <tr key={job.uuid}>
                        <td className="font-medium">
                          {job.type.replace("_", " ")}
                        </td>
                        <td>
                          <Badge status={job.status}>{job.status}</Badge>
                          {job.error_message && (
                            <p className="mt-2 max-w-56 text-xs text-danger">
                              {job.error_message}
                            </p>
                          )}
                        </td>
                        <td className="min-w-32">
                          <Progress value={job.progress} />
                          <span className="mt-1 block text-xs text-muted">
                            {job.progress}%
                          </span>
                        </td>
                        <td>
                          {job.attempts}/{job.max_attempts}
                        </td>
                        <td className="whitespace-nowrap text-muted">
                          {job.started_at ? relative(job.started_at) : "Queued"}
                        </td>
                        <td>
                          {job.started_at && job.completed_at
                            ? `${Math.max(0, (new Date(job.completed_at).getTime() - new Date(job.started_at).getTime()) / 1000).toFixed(1)}s`
                            : "—"}
                        </td>
                        <td>
                          <div className="flex gap-2">
                            {[
                              "queued",
                              "running",
                              "failed",
                              "cancelled",
                            ].includes(job.status) && (
                              <Button
                                variant="secondary"
                                disabled={
                                  job.cancel_requested &&
                                  job.status === "running"
                                }
                                onClick={async () => {
                                  try {
                                    if (
                                      ["failed", "cancelled"].includes(
                                        job.status,
                                      )
                                    )
                                      await must(
                                        api.POST("/api/v1/jobs/{uuid}/retry", {
                                          params: { path: { uuid: job.uuid } },
                                        }),
                                      );
                                    else
                                      await must(
                                        api.POST("/api/v1/jobs/{uuid}/cancel", {
                                          params: { path: { uuid: job.uuid } },
                                        }),
                                      );
                                    void query.refetch();
                                  } catch (e) {
                                    toast.error(message(e));
                                  }
                                }}
                              >
                                {["failed", "cancelled"].includes(job.status)
                                  ? "Retry"
                                  : "Cancel"}
                              </Button>
                            )}
                            {resultString(job.result, "proposal_uuid") && (
                              <Button asChild variant="secondary">
                                <Link
                                  to={`/proposals/${resultString(job.result, "proposal_uuid")}`}
                                >
                                  Review
                                </Link>
                              </Button>
                            )}
                            {resultString(job.result, "document_uuid") && (
                              <Button asChild variant="secondary">
                                <a
                                  href={`/api/v1/documents/${resultString(job.result, "document_uuid")}/download`}
                                >
                                  Download
                                </a>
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
                total={query.data.total}
                page={page}
                onChange={setPage}
              />
            </>
          )}
        </Card>
      </RiseIn>
    </>
  );
}
