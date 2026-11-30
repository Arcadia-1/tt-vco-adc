import {
  VisitStatsDurableObject,
  recordPageView,
  queryVisitStats,
  queryAnalyticsSummary,
} from "./analytics.js";

export { VisitStatsDurableObject };

const VISITOR_ID_PATTERN = /^[0-9a-f-]{36}$/i;
const COUNTRY_PATTERN = /^[A-Z]{2}$/;

function apiHeaders(cacheControl = "no-store") {
  return {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Cache-Control": cacheControl,
    "Content-Type": "application/json",
  };
}

function clampDays(raw) {
  const n = Number.parseInt(raw, 10);
  if (!Number.isFinite(n) || n < 1) return 0;
  return Math.min(n, 365);
}

function normalizePath(raw) {
  let p = (typeof raw === "string" && raw ? raw : "/").split("?")[0].split("#")[0];
  if (p === "/index.html") p = "/";
  if (!p.startsWith("/")) p = "/";
  return p.slice(0, 120);
}

function referrerOrigin(raw) {
  if (!raw || typeof raw !== "string") return "";
  try {
    const u = new URL(raw);
    if (u.protocol === "http:" || u.protocol === "https:") return u.hostname;
  } catch {
    // ignore opaque referrers
  }
  return "";
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;

    if (request.method === "OPTIONS" && path.startsWith("/api/")) {
      return new Response(null, { status: 204, headers: apiHeaders() });
    }

    if (request.method === "POST" && path === "/api/hit") {
      const body = await request.json().catch(() => null);
      const visitorId = typeof body?.visitorId === "string" ? body.visitorId : "";
      if (!VISITOR_ID_PATTERN.test(visitorId)) {
        return Response.json({ error: "Invalid visitor ID" }, { status: 400, headers: apiHeaders() });
      }
      const cfCountry = request.headers.get("CF-IPCountry") || "";
      const country =
        (typeof body?.country === "string" && COUNTRY_PATTERN.test(body.country) ? body.country : "") ||
        (COUNTRY_PATTERN.test(cfCountry) ? cfCountry : "");
      const referrer = typeof body?.referrer === "string" ? body.referrer : "";
      const utmSource = typeof body?.utmSource === "string" ? body.utmSource : "";
      const pagePath = normalizePath(typeof body?.path === "string" ? body.path : "");
      const source = utmSource || referrerOrigin(referrer);
      const cf = request.cf || {};
      try {
        const stats = await recordPageView(env.VISIT_STATS, visitorId, {
          country,
          source,
          path: pagePath,
          lat: cf.latitude,
          lng: cf.longitude,
        });
        return Response.json(stats, { headers: apiHeaders() });
      } catch {
        return Response.json({ error: "Visit tracking unavailable" }, { status: 502, headers: apiHeaders() });
      }
    }

    if (request.method === "GET" && path === "/api/stats") {
      const days = clampDays(url.searchParams.get("days"));
      try {
        const stats = await queryVisitStats(env.VISIT_STATS, days);
        return Response.json(stats, { headers: apiHeaders("public, max-age=60") });
      } catch {
        return Response.json({ error: "Visit stats unavailable" }, { status: 502, headers: apiHeaders() });
      }
    }

    if (request.method === "GET" && path === "/api/analytics") {
      try {
        const summary = await queryAnalyticsSummary(env.VISIT_STATS);
        return Response.json(summary, { headers: apiHeaders("no-store") });
      } catch {
        return Response.json({ error: "Analytics unavailable" }, { status: 502, headers: apiHeaders() });
      }
    }

    return Response.json({ error: "Not found" }, { status: 404, headers: apiHeaders() });
  },
};
