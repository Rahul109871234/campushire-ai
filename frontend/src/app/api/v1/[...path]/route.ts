import { NextRequest } from "next/server";

export const maxDuration = 180;
export const dynamic = "force-dynamic";

const BACKEND_ORIGIN = (process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

async function proxyRequest(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<Response> {
  const { path } = await context.params;
  const targetUrl = `${BACKEND_ORIGIN}/api/v1/${path.join("/")}${req.nextUrl.search}`;

  const headers = new Headers();
  const forwardHeaders = ["content-type", "accept", "x-api-key", "authorization"];
  for (const h of forwardHeaders) {
    const val = req.headers.get(h);
    if (val) headers.set(h, val);
  }

  const init: RequestInit = {
    method: req.method,
    headers,
    signal: AbortSignal.timeout(180_000),
    cache: "no-store",
  };

  if (req.method !== "GET" && req.method !== "HEAD") {
    init.body = await req.arrayBuffer();
  }

  try {
    const upstream = await fetch(targetUrl, init);
    const respHeaders = new Headers();
    const copyBack = ["content-type", "content-disposition", "cache-control"];
    for (const h of copyBack) {
      const val = upstream.headers.get(h);
      if (val) respHeaders.set(h, val);
    }
    const payload = await upstream.arrayBuffer();
    return new Response(payload, {
      status: upstream.status,
      headers: respHeaders,
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Backend proxy request failed";
    return Response.json({ detail: `Backend API proxy error: ${message}` }, { status: 502 });
  }
}

export const GET = proxyRequest;
export const POST = proxyRequest;
export const PUT = proxyRequest;
export const PATCH = proxyRequest;
export const DELETE = proxyRequest;
export const OPTIONS = proxyRequest;
