import { beforeEach, describe, expect, it } from "vitest";
import { cached, clearCache } from "./cache";
import { ApiError } from "./client";

const abortable = (signal: AbortSignal, value: string, ms = 20) => new Promise<string>((res, rej) => {
  const t = setTimeout(() => res(value), ms);
  signal.addEventListener("abort", () => { clearTimeout(t); rej(new DOMException("aborted", "AbortError")); });
});

describe("cached() with aborted first caller (React StrictMode scenario)", () => {
  beforeEach(() => clearCache());
  it("second caller still gets data when the first caller aborts the shared request", async () => {
    const c1 = new AbortController(); const c2 = new AbortController();
    const first = cached("k", () => abortable(c1.signal, "from-first"));
    c1.abort();                                              // StrictMode cleanup of the first effect
    const second = cached("k", () => abortable(c2.signal, "from-second"));
    await expect(first).rejects.toBeDefined();
    await expect(second).resolves.toBe("from-second");
  });
  it("normal sharing still works: two callers, one request", async () => {
    let calls = 0; const c = new AbortController();
    const a = cached("k2", () => { calls++; return abortable(c.signal, "v"); }); const b = cached("k2", () => { calls++; return abortable(c.signal, "v"); });
    expect(await a).toBe("v"); expect(await b).toBe("v"); expect(calls).toBe(1);
  });
  it("real errors are not swallowed and are not cached", async () => {
    await expect(cached("k3", () => Promise.reject(new ApiError("http", "boom")))).rejects.toThrow("boom");
    await expect(cached("k3", () => Promise.resolve("ok"))).resolves.toBe("ok");
  });
});
