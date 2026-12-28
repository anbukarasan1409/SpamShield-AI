import { z } from "zod";

import { apiRequest } from "@/lib/api";

const readiness = z.object({
  status: z.enum(["ok", "degraded", "unavailable"]),
  version: z.string(),
  components: z.array(
    z.object({
      name: z.string(),
      status: z.enum(["ok", "unavailable"]),
      required: z.boolean(),
    }),
  ),
});

export type Readiness = z.infer<typeof readiness>;

/** A 503 answer still lists the services, so it counts as a successful call. */
export const getReadiness = (signal?: AbortSignal) =>
  apiRequest("/system/ready", readiness, { signal });
