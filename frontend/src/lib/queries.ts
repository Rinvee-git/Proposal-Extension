import { useQuery } from "@tanstack/react-query";
import { api, must } from "./api";
export function useSettings() {
  return useQuery({
    queryKey: ["settings"],
    queryFn: () => must(api.GET("/api/v1/settings")),
  });
}
export function useTemplates(page = 1, pageSize = 100) {
  return useQuery({
    queryKey: ["templates", page, pageSize],
    queryFn: () =>
      must(
        api.GET("/api/v1/templates", {
          params: { query: { page, page_size: pageSize } },
        }),
      ),
  });
}
export function useJob(uuid?: string) {
  return useQuery({
    queryKey: ["job", uuid],
    queryFn: () =>
      must(
        api.GET("/api/v1/jobs/{uuid}", { params: { path: { uuid: uuid! } } }),
      ),
    enabled: !!uuid,
    refetchInterval: (query) =>
      query.state.data &&
      ["succeeded", "failed", "cancelled"].includes(query.state.data.status)
        ? false
        : 2000,
  });
}
