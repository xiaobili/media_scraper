import { z } from "zod";

export interface PagedData<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export function pagedSchema<T extends z.ZodType>(item: T) {
  return z.object({
    items: z.array(item),
    total: z.number().int(),
    page: z.number().int(),
    page_size: z.number().int(),
  });
}
