import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ServiceStatus } from "./service-status";

type Status = "ok" | "unavailable";

function readyResponse(status: string, overrides: Partial<Record<string, Status>> = {}) {
  const component = (name: string, required: boolean) => ({
    name,
    status: overrides[name] ?? "ok",
    required,
  });
  return {
    data: {
      status,
      version: "2.0.0",
      components: [
        component("database", true),
        component("redis", false),
        component("worker", false),
        component("model", false),
      ],
    },
    meta: { request_id: "0123456789abcdef" },
  };
}

function respondWith(body: unknown, init?: ResponseInit) {
  return vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValue(new Response(typeof body === "string" ? body : JSON.stringify(body), init));
}

function renderStatus() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ServiceStatus />
    </QueryClientProvider>,
  );
}

afterEach(cleanup);

describe("ServiceStatus", () => {
  it("says that it is checking before the first answer", () => {
    vi.spyOn(globalThis, "fetch").mockReturnValue(new Promise(() => {}));
    renderStatus();
    expect(screen.getByRole("status").textContent).toContain("Checking");
  });

  it("lists every service when all are running", async () => {
    const fetch = respondWith(readyResponse("ok"));
    renderStatus();
    expect(await screen.findByText("All services are running")).toBeTruthy();
    const items = screen.getAllByRole("listitem");
    expect(items).toHaveLength(4);
    items.forEach((item) => expect(within(item).getByText("Running")).toBeTruthy());
    expect(fetch.mock.calls[0]?.[0]).toBe("/api/v1/system/ready");
  });

  it("explains what still works when an optional service is missing", async () => {
    respondWith(readyResponse("degraded", { model: "unavailable" }));
    renderStatus();
    expect(await screen.findByText("Running with reduced features")).toBeTruthy();
    const model = screen.getByRole("listitem", { name: "Detection model" });
    expect(within(model).getByText("Not available")).toBeTruthy();
    expect(within(model).getByText(/rules only/)).toBeTruthy();
  });

  it("shows which service failed when the API answers 503", async () => {
    respondWith(readyResponse("unavailable", { database: "unavailable" }), { status: 503 });
    renderStatus();
    expect(await screen.findByText("Not ready")).toBeTruthy();
    const database = screen.getByRole("listitem", { name: "Database" });
    expect(within(database).getByText("Not available")).toBeTruthy();
  });

  it.each([
    ["an HTML error page", "<html>Bad gateway</html>", { status: 502 }],
    ["an unexpected shape", { data: { status: "ok" } }, { status: 200 }],
  ])("says that the API cannot be reached after %s", async (_, body, init) => {
    respondWith(body, init);
    renderStatus();
    expect(await screen.findByText("The API cannot be reached")).toBeTruthy();
    expect(screen.queryAllByRole("listitem")).toHaveLength(0);
  });

  it("says that the API cannot be reached when the network fails", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    renderStatus();
    expect(await screen.findByText("The API cannot be reached")).toBeTruthy();
  });
});
