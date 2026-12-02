import { onBeforeUnmount, onMounted, type Ref } from "vue";

export type DismissReason = "outside" | "escape";

/**
 * Closes a lightweight popup when the user presses outside of it or hits Escape.
 *
 * Only active while `isOpen()` returns true, so a closed popup costs nothing.
 * `close` receives the reason so callers can move focus back to the trigger on
 * Escape without stealing focus on an outside click.
 */
export function useDismissable(
  root: Ref<HTMLElement | null | undefined>,
  isOpen: () => boolean,
  close: (reason: DismissReason) => void,
): void {
  function onPointerDown(event: Event): void {
    if (!isOpen()) return;
    const element = root.value;
    const target = event.target;
    if (!element || !(target instanceof Node)) return;
    if (!element.contains(target)) close("outside");
  }

  function onKeyDown(event: KeyboardEvent): void {
    if (event.key !== "Escape" || !isOpen()) return;
    close("escape");
  }

  onMounted(() => {
    document.addEventListener("pointerdown", onPointerDown, true);
    document.addEventListener("keydown", onKeyDown);
  });

  onBeforeUnmount(() => {
    document.removeEventListener("pointerdown", onPointerDown, true);
    document.removeEventListener("keydown", onKeyDown);
  });
}
