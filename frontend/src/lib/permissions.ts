import { useQuery } from "@tanstack/react-query";
import { api, must, type User } from "./api";

export function can(user: User | undefined, permission: string): boolean {
  return user?.permissions?.includes(permission) ?? false;
}

export function usePermissions() {
  const query = useQuery({
    queryKey: ["me"],
    queryFn: () => must(api.GET("/api/v1/auth/me")),
  });
  return (permission: string) => can(query.data, permission);
}
