import { describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { useReviewBatch } from "@/composables/useReviewBatch";
import type { Series } from "@/domain/series";

function series(id: number, provider: string | null = "tmdb"): Series {
  return {
    id,
    library_id: 1,
    folder_path: `/tv/${id}`,
    parsed_title: `Show ${id}`,
    parsed_year: null,
    media_type: "tv",
    provider: provider as Series["provider"],
    provider_subject_id: provider ? String(id) : null,
    match_state: provider ? "matched" : "unmatched",
    confidence: provider ? 0.9 : null,
    locked: false,
    title: null,
    original_title: null,
    overview: null,
    premiered_date: null,
    status: null,
    rating: null,
    votes: null,
    genres: [],
    studios: [],
    external_ids: {},
    poster_url: null,
    fanart_url: null,
    total_seasons: null,
    total_episodes: null,
    last_scraped_at_ms: null,
    seasons: [],
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

const task = { id: 1, type: "scrape", status: "pending", progress: 0, created_at_ms: 1 } as never;

describe("useReviewBatch", () => {
  it("runs items serially and locks before scraping", async () => {
    const order: string[] = [];
    const firstMatch = deferred<Series>();
    const batch = useReviewBatch({
      match: vi.fn(async (item) => {
        order.push(`match:${item.id}`);
        if (item.id === 1) return firstMatch.promise;
        return item;
      }),
      scrape: vi.fn(async (item) => {
        order.push(`scrape:${item.id}`);
        return task;
      }),
    });

    const run = batch.start([series(1), series(2)]);
    await Promise.resolve();
    expect(order).toEqual(["match:1"]);
    firstMatch.resolve(series(1));
    await run;

    expect(order).toEqual(["match:1", "scrape:1", "match:2", "scrape:2"]);
    expect(batch.items.value.map((item) => item.status)).toEqual(["done", "done"]);
  });

  it("marks unmatched items as skipped without calling the api", async () => {
    const match = vi.fn(async (item: Series) => item);
    const scrape = vi.fn(async () => task);
    const batch = useReviewBatch({ match, scrape });

    await batch.start([series(1, null), series(2)]);

    expect(batch.items.value[0]).toMatchObject({
      status: "skipped",
      skipReason: "noCurrentMatch",
    });
    expect(match).toHaveBeenCalledTimes(1);
    expect(batch.items.value[1]!.status).toBe("done");
  });

  it("keeps the lock when scraping fails", async () => {
    const batch = useReviewBatch({
      match: vi.fn(async (item: Series) => item),
      scrape: vi.fn(async () => {
        throw new AppError(42201, "TMDB 429", 422);
      }),
    });

    await batch.start([series(1)]);

    expect(batch.items.value[0]).toMatchObject({ status: "failed", locked: true });
    expect(batch.items.value[0]!.error?.message).toBe("TMDB 429");
  });

  it("stops queued items but lets the submitted item finish", async () => {
    const firstMatch = deferred<Series>();
    const scrape = vi.fn(async () => task);
    const batch = useReviewBatch({
      match: vi.fn(async (item: Series) => (item.id === 1 ? firstMatch.promise : item)),
      scrape,
    });

    const run = batch.start([series(1), series(2), series(3)]);
    await Promise.resolve();
    batch.stop();
    firstMatch.resolve(series(1));
    await run;

    expect(batch.items.value.map((item) => item.status)).toEqual(["skipped", "skipped", "skipped"]);
    expect(scrape).not.toHaveBeenCalled();
  });

  it("caps a batch at 20 items", async () => {
    const batch = useReviewBatch({
      match: vi.fn(async (item: Series) => item),
      scrape: vi.fn(async () => task),
    });
    await batch.start(Array.from({ length: 25 }, (_, index) => series(index + 1)));
    expect(batch.items.value).toHaveLength(20);
  });
});
