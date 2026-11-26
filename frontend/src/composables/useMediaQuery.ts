import { onBeforeUnmount, onMounted, ref, type Ref } from "vue";

export function useMediaQuery(query: string): Ref<boolean> {
  const matches = ref(false);
  let mediaQuery: MediaQueryList | null = null;

  function update(): void {
    matches.value = mediaQuery?.matches ?? false;
  }

  onMounted(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    mediaQuery = window.matchMedia(query);
    matches.value = mediaQuery.matches;
    mediaQuery.addEventListener("change", update);
  });

  onBeforeUnmount(() => {
    mediaQuery?.removeEventListener("change", update);
  });

  return matches;
}
