import { ref } from "vue";
import { normalizeError, type AppError } from "@/api/normalize";
import type { Series } from "@/domain/series";
import type { Task } from "@/domain/task";

export const MAX_BATCH_ITEMS = 20;

export type ReviewBatchStatus = "queued" | "locking" | "scraping" | "done" | "failed" | "skipped";

export type ReviewBatchSkipReason = "noCurrentMatch" | null;

export interface ReviewBatchItem {
  seriesId: number;
  title: string;
  status: ReviewBatchStatus;
  locked: boolean;
  error: AppError | null;
  skipReason: ReviewBatchSkipReason;
}

export interface ReviewBatchDeps {
  match(series: Series): Promise<Series>;
  scrape(series: Series): Promise<Task>;
}

export function useReviewBatch(deps: ReviewBatchDeps) {
  const items = ref<ReviewBatchItem[]>([]);
  const running = ref(false);
  const stopped = ref(false);

  async function start(seriesList: Series[]): Promise<void> {
    if (running.value) return;

    running.value = true;
    stopped.value = false;
    items.value = seriesList.slice(0, MAX_BATCH_ITEMS).map((series) => ({
      seriesId: series.id,
      title: series.title?.trim() || series.parsed_title,
      status: "queued",
      locked: false,
      error: null,
      skipReason: null,
    }));

    const byId = new Map(seriesList.map((series) => [series.id, series]));

    for (const item of items.value) {
      if (stopped.value) {
        item.status = "skipped";
        continue;
      }

      const series = byId.get(item.seriesId);
      if (!series || !series.provider || !series.provider_subject_id) {
        item.status = "skipped";
        item.skipReason = "noCurrentMatch";
        continue;
      }

      item.status = "locking";
      try {
        await deps.match(series);
        item.locked = true;
      } catch (error) {
        item.status = "failed";
        item.error = normalizeError(error);
        continue;
      }

      if (stopped.value) {
        item.status = "skipped";
        continue;
      }

      item.status = "scraping";
      try {
        await deps.scrape(series);
        item.status = "done";
      } catch (error) {
        item.status = "failed";
        item.error = normalizeError(error);
      }
    }

    running.value = false;
  }

  function stop(): void {
    if (!running.value) return;
    stopped.value = true;
    for (const item of items.value) {
      if (item.status === "queued") item.status = "skipped";
    }
  }

  function reset(): void {
    if (running.value) return;
    items.value = [];
    stopped.value = false;
  }

  return { items, running, stopped, start, stop, reset };
}
