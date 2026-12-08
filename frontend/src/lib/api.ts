import createClient from "openapi-fetch";
import type { components, paths } from "../api.generated";
export const api = createClient<paths>({ credentials: "same-origin" });
api.use({
  async onResponse({ response }) {
    if (!response.ok) {
      let text = `Request failed (${response.status})`;
      try {
        const body = await response.clone().json();
        text = body.error?.message || text;
      } catch {
        /* retain safe status */
      }
      if (response.status === 429) {
        const seconds = Number(response.headers.get("Retry-After") || 60);
        text += ` Try again in ${Number.isFinite(seconds) && seconds > 0 ? Math.ceil(seconds) : 60} seconds.`;
      }
      if (response.status === 401 && location.pathname !== "/login")
        location.assign("/login");
      throw new Error(text);
    }
    return response;
  },
});
export async function must<T>(request: Promise<{ data?: T }>): Promise<T> {
  const response = await request;
  if (response.data === undefined)
    throw new Error("The server returned no data.");
  return response.data;
}
export type Schemas = components["schemas"];
export type User = Schemas["UserView"];
export type Project = Schemas["ProjectView"];
export type Job = Schemas["JobView"];
export type Template = Schemas["TemplateView"];
export type Proposal = Schemas["ProposalView"];
export type Section = Schemas["SectionView"];
export type Version = Schemas["VersionView"];
export type Settings = Schemas["SettingsView"];
export type Structure = Schemas["Structure"];
export function uploadSource(
  uuid: string,
  file: File,
  progress: (value: number) => void,
): Promise<Schemas["DocumentView"]> {
  const route: keyof paths = "/api/v1/projects/{uuid}/documents";
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", route.replace("{uuid}", encodeURIComponent(uuid)));
    xhr.responseType = "json";
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable)
        progress(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onerror = () =>
      reject(new Error("Upload interrupted. Please try again."));
    xhr.onload = () =>
      xhr.status >= 200 && xhr.status < 300
        ? resolve(xhr.response)
        : reject(new Error(xhr.response?.error?.message || "Upload failed"));
    const data = new FormData();
    data.append("file", file);
    xhr.send(data);
  });
}
