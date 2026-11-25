import "@fontsource-variable/archivo";
import "@fontsource-variable/ibm-plex-sans";
import "@fontsource-variable/noto-sans-sc";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import { createPinia } from "pinia";
import { createApp } from "vue";
import App from "./App.vue";
import { useUiStore } from "@/stores/ui";
import "./styles/tokens.css";
import "./styles/base.css";

const pinia = createPinia();
const app = createApp(App);
app.use(pinia);
useUiStore(pinia).init();
app.mount("#app");
