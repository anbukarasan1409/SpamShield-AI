import { NextResponse, type NextRequest } from "next/server";

/**
 * Pass /api requests on to the backend, so that the browser only ever talks to one origin.
 * The address is read for each request, which lets one built image run in any environment.
 */
export function proxy(request: NextRequest) {
  const target = new URL(process.env.SPAMSHIELD_API_URL ?? "http://localhost:8000");
  target.pathname = request.nextUrl.pathname;
  target.search = request.nextUrl.search;
  return NextResponse.rewrite(target);
}

export const config = { matcher: "/api/:path*" };
