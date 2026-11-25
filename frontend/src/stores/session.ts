import { defineStore } from "pinia";
import { computed, ref } from "vue";
import {
  getAuthStatus,
  getMe,
  login as loginRequest,
  logout as logoutRequest,
  setup as setupRequest,
} from "@/api/auth";
import type { AuthData, User } from "@/api/auth";
import { setCsrfToken } from "@/api/client";
import { normalizeError } from "@/api/normalize";
import type { AppError } from "@/api/normalize";

export type SessionMode = "unknown" | "authenticated" | "login" | "setup" | "error";

export const useSessionStore = defineStore("session", () => {
  const user = ref<User | null>(null);
  const csrfToken = ref("");
  const authDisabled = ref(false);
  const mode = ref<SessionMode>("unknown");
  const bootError = ref<AppError | null>(null);
  const version = ref("");
  const loading = ref(false);

  let loadPromise: Promise<void> | null = null;

  const isAuthenticated = computed(() => user.value !== null);

  function applyAuth(auth: AuthData): void {
    user.value = auth.user;
    csrfToken.value = auth.csrf_token;
    authDisabled.value = auth.auth_disabled;
    setCsrfToken(auth.csrf_token);
    mode.value = "authenticated";
    bootError.value = null;
  }

  function clear(): void {
    user.value = null;
    csrfToken.value = "";
    authDisabled.value = false;
    setCsrfToken("");
    mode.value = "login";
  }

  async function runLoad(): Promise<void> {
    loading.value = true;
    try {
      applyAuth(await getMe());
    } catch (error) {
      const appError = normalizeError(error);
      if (appError.httpStatus === 401) {
        try {
          const status = await getAuthStatus();
          version.value = status.version;
          mode.value = status.setup_required ? "setup" : "login";
        } catch (statusError) {
          bootError.value = normalizeError(statusError);
          mode.value = "error";
        }
      } else {
        bootError.value = appError;
        mode.value = "error";
      }
    } finally {
      loading.value = false;
    }
  }

  async function load(): Promise<void> {
    if (mode.value !== "unknown") return;
    if (loadPromise) return loadPromise;
    loadPromise = runLoad().finally(() => {
      loadPromise = null;
    });
    return loadPromise;
  }

  async function retry(): Promise<void> {
    mode.value = "unknown";
    bootError.value = null;
    await load();
  }

  async function login(username: string, password: string): Promise<void> {
    applyAuth(await loginRequest(username, password));
  }

  async function setup(username: string, password: string): Promise<void> {
    applyAuth(await setupRequest(username, password));
  }

  async function logout(): Promise<void> {
    try {
      await logoutRequest();
    } finally {
      clear();
    }
  }

  return {
    user,
    csrfToken,
    authDisabled,
    mode,
    bootError,
    version,
    loading,
    isAuthenticated,
    load,
    retry,
    applyAuth,
    clear,
    login,
    setup,
    logout,
  };
});
