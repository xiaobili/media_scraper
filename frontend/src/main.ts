import "@fontsource-variable/archivo";
import "@fontsource-variable/ibm-plex-sans";
import "@fontsource-variable/noto-sans-sc";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import { VueQueryPlugin } from "@tanstack/vue-query";
import { createPinia } from "pinia";
import { createApp } from "vue";
import App from "./App.vue";
import { createQueryClient } from "@/api/query-client";
import { i18n } from "@/i18n";
import { createAppRouter } from "@/router";
import { installGuards, installUnauthorizedRedirect } from "@/router/guards";
import { useSessionStore } from "@/stores/session";
import { useUiStore } from "@/stores/ui";
import "./styles/app.css";
import "./styles/tokens.css";
import "./styles/base.css";

const pinia = createPinia();
const router = createAppRouter();
const app = createApp(App);
app.use(pinia);
app.use(router);
app.use(i18n);
app.use(VueQueryPlugin, { queryClient: createQueryClient() });

const session = useSessionStore(pinia);
installGuards(router, session);
installUnauthorizedRedirect(router, session);
useUiStore(pinia).init();

document.title = i18n.global.t("app.name");
app.mount("#app");
