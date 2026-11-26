import type { components } from "./schema";
import { api } from "./client";
import { request } from "./normalize";

export type AuthData = components["schemas"]["AuthData"];
export type AuthStatus = components["schemas"]["AuthStatusOut"];
export type User = components["schemas"]["UserOut"];

export function getAuthStatus(): Promise<AuthStatus> {
  return request<AuthStatus>(api.GET("/api/v1/auth/status"));
}

export function getMe(): Promise<AuthData> {
  return request<AuthData>(api.GET("/api/v1/auth/me"));
}

export function login(username: string, password: string): Promise<AuthData> {
  return request<AuthData>(
    api.POST("/api/v1/auth/login", {
      body: { username, password },
    }),
  );
}

export function setup(username: string, password: string): Promise<AuthData> {
  return request<AuthData>(
    api.POST("/api/v1/setup", {
      body: { username, password },
    }),
  );
}

export async function logout(): Promise<void> {
  await request<{ ok: boolean }>(api.POST("/api/v1/auth/logout"));
}

export async function changePassword(
  currentPassword: string,
  newPassword: string,
): Promise<void> {
  await request<{ ok: boolean }>(
    api.POST("/api/v1/auth/password", {
      body: { current_password: currentPassword, new_password: newPassword },
    }),
  );
}
