import { z } from "zod";

const meta = z.object({ request_id: z.string() });

const errorEnvelope = z.object({
  error: z.object({ code: z.string(), message: z.string() }),
  meta,
});

/** A failed API call. `requestId` helps to find the matching server log entry. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly code: string,
    readonly requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** Call the API and check that the answer has the expected shape. */
export async function apiRequest<T>(
  path: string,
  schema: z.ZodType<T>,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`/api/v1${path}`, init);
  const body: unknown = await response.json().catch(() => null);

  const success = z.object({ data: schema, meta }).safeParse(body);
  if (success.success) return success.data.data;

  const failure = errorEnvelope.safeParse(body);
  if (failure.success) {
    const { error, meta } = failure.data;
    throw new ApiError(error.message, error.code, meta.request_id);
  }
  throw new ApiError("The API sent an unexpected answer.", "unexpected_response");
}
