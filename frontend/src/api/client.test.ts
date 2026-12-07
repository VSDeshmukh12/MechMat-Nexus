import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, buildUrl, describeErrorBody, request } from "./client";
import { cached, clearCache } from "./cache";

const fail = async (p: Promise<unknown>): Promise<ApiError> => (await p.then(() => null, (x) => x)) as ApiError;
const mockFetch = (impl: (...a: unknown[]) => unknown) => vi.stubGlobal("fetch", vi.fn(impl));
const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
afterEach(() => { vi.unstubAllGlobals(); clearCache(); });

describe("buildUrl", () => {
  it("skips empty values and repeats array params", () => {
    const u = buildUrl("/api/materials", { q: "", family: "Steel", has: ["Su", "Ro"], page: 2, x: undefined });
    expect(u).toContain("family=Steel"); expect(u).toContain("has=Su"); expect(u).toContain("has=Ro"); expect(u).toContain("page=2");
    expect(u).not.toContain("q="); expect(u).not.toContain("x=");
  });
});
describe("describeErrorBody", () => {
  it("reads a string detail", () => expect(describeErrorBody({ detail: "nope" }, 404).message).toBe("nope"));
  it("reads a validation list", () => {
    const d = describeErrorBody({ detail: [{ loc: ["body", "weight"], msg: "must be > 0" }] }, 422);
    expect(d.message).toBe("weight: must be > 0"); expect(d.fields[0].loc).toEqual(["body", "weight"]);
  });
  it("falls back for unknown shapes", () => expect(describeErrorBody(null, 500).message).toContain("500"));
});
describe("request", () => {
  it("returns parsed JSON", async () => { mockFetch(async () => json(200, { a: 1 })); expect(await request<{ a: number }>("/x")).toEqual({ a: 1 }); });
  it("maps a network failure to an offline ApiError", async () => {
    mockFetch(async () => { throw new TypeError("fail"); });
    const e = await fail(request("/x")); expect(e).toBeInstanceOf(ApiError); expect(e.kind).toBe("network"); expect(e.isOffline).toBe(true); expect(e.message).toContain("run_api.ps1");
  });
  it("maps HTTP errors with status and message", async () => {
    mockFetch(async () => json(404, { detail: "Unknown material id" }));
    const e = await fail(request("/x")); expect(e.kind).toBe("http"); expect(e.status).toBe(404); expect(e.message).toBe("Unknown material id"); expect(e.isOffline).toBe(false);
  });
  it("accepts a whitelisted status such as the 503 health body", async () => {
    mockFetch(async () => json(503, { status: "unavailable" })); expect(await request("/h", { acceptStatuses: [503] })).toEqual({ status: "unavailable" });
  });
  it("reports invalid JSON on a 200", async () => {
    mockFetch(async () => new Response("<html>", { status: 200 })); const e = await fail(request("/x")); expect(e.kind).toBe("parse");
  });
  it("times out", async () => {
    mockFetch((_u: unknown, init: unknown) => new Promise((_r, rej) => (init as RequestInit).signal!.addEventListener("abort", () => rej(new DOMException("a", "AbortError")))));
    const e = await fail(request("/x", { timeoutMs: 20 })); expect(e.kind).toBe("timeout");
  });
});
describe("cached", () => {
  it("loads once and does not cache failures", async () => {
    const ok = vi.fn(async () => 5); expect(await cached("k", ok)).toBe(5); expect(await cached("k", ok)).toBe(5); expect(ok).toHaveBeenCalledTimes(1);
    let n = 0; const flaky = async () => { if (n++ === 0) throw new Error("x"); return 1; };
    await expect(cached("f", flaky)).rejects.toThrow(); expect(await cached("f", flaky)).toBe(1);
  });
});
