import { Check, Circle, LoaderCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api, must, type Job } from "../lib/api";
import { resultString } from "../lib/utils";
import { Button, CardTitle, Loading } from "./ui";
import { DepthCard, ShimmerProgress, StatusBadge } from "./motion";
const steps = [
  ["extract", "Extract structure"],
  ["split", "Split into chunks"],
  ["draft", "Draft sections"],
  ["validate", "Validate output"],
];
export function JobProgress({
  job,
  refresh,
  loading = false,
}: {
  job?: Job;
  loading?: boolean;
  refresh?: () => void;
}) {
  if (loading)
    return (
      <DepthCard hover={false}>
        <CardTitle>Job progress</CardTitle>
        <Loading variant="list" rows={4} label="Loading job progress" />
      </DepthCard>
    );
  const proposal = job && resultString(job.result, "proposal_uuid");
  return (
    <DepthCard>
      <div className="mb-4 flex items-center justify-between">
        <CardTitle>Job progress</CardTitle>
        <span className="text-sm font-semibold text-primary">
          {job?.progress || 0}%
        </span>
      </div>
      <ShimmerProgress
        value={job?.progress || 0}
        running={job?.status === "running"}
      />
      <ol className="my-6 space-y-5">
        {steps.map(([step, label]) => {
          const events =
            job?.events?.filter(
              (event) =>
                event.step === step || event.step.startsWith(step + ":"),
            ) || [];
          const done =
            step === "draft"
              ? job?.events?.some((event) => event.step === "validate")
              : events.some((event) => event.status === "succeeded");
          const running =
            !done && events.length > 0 && job?.status === "running";
          const status =
            done || job?.status === "succeeded"
              ? "succeeded"
              : events.some((event) => event.status === "failed") && !done
                ? "failed"
                : running
                  ? "running"
                  : "queued";
          const Icon =
            status === "succeeded"
              ? Check
              : status === "running"
                ? LoaderCircle
                : Circle;
          return (
            <li key={step} className="flex items-center gap-3">
              <span
                className={`flex h-7 w-7 items-center justify-center rounded-full ${status === "succeeded" ? "bg-primary-tint text-primary-dark" : "bg-background text-muted"}`}
              >
                <Icon size={15} />
              </span>
              <span className="flex-1 text-sm">{label}</span>
              <span key={status} className="motion-fade">
                <StatusBadge status={status}>
                  {status === "succeeded"
                    ? "Done"
                    : status[0].toUpperCase() + status.slice(1)}
                </StatusBadge>
              </span>
            </li>
          );
        })}
      </ol>
      <p className="text-[13px] leading-relaxed text-muted">
        Progress is saved after each step. If the server restarts, the job
        resumes from the last completed step.
      </p>
      {job && ["running", "queued"].includes(job.status) && (
        <Button
          className="mt-5 w-full"
          variant="secondary"
          onClick={async () => {
            try {
              await must(
                api.POST("/api/v1/jobs/{uuid}/cancel", {
                  params: { path: { uuid: job.uuid } },
                }),
              );
              refresh?.();
            } catch (e) {
              toast.error(String(e));
            }
          }}
          disabled={job.cancel_requested}
        >
          {job.cancel_requested ? "Cancellation requested" : "Cancel job"}
        </Button>
      )}
      {job?.status === "failed" && (
        <p role="alert" className="mt-4 text-sm text-danger">
          {job.error_message}
        </p>
      )}
      {proposal && (
        <Button asChild className="mt-5 w-full">
          <Link to={`/proposals/${proposal}`}>Review proposal</Link>
        </Button>
      )}
    </DepthCard>
  );
}
