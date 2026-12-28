// @vitest-environment node
import { NextRequest } from "next/server";
import { afterEach, describe, expect, it, vi } from "vitest";

import { proxy } from "./proxy";

afterEach(() => vi.unstubAllEnvs());

const rewriteTarget = (url: string) =>
  proxy(new NextRequest(url)).headers.get("x-middleware-rewrite");

describe("proxy", () => {
  it("sends API requests to the address configured at run time", () => {
    vi.stubEnv("SPAMSHIELD_API_URL", "http://api:8000");
    expect(rewriteTarget("https://app.example/api/v1/system/ready?x=1")).toBe(
      "http://api:8000/api/v1/system/ready?x=1",
    );
  });

  it("uses the local API by default", () => {
    vi.stubEnv("SPAMSHIELD_API_URL", undefined);
    expect(rewriteTarget("http://localhost:3000/api/v1/system/health")).toBe(
      "http://localhost:8000/api/v1/system/health",
    );
  });

  it("cannot be steered to another host by the path", () => {
    vi.stubEnv("SPAMSHIELD_API_URL", "http://api:8000");
    const target = rewriteTarget("https://app.example/api//evil.example/x");
    expect(new URL(target ?? "").host).toBe("api:8000");
  });
});
