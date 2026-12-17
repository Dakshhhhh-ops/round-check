// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { api, ApiError, request, session } from "../api";

afterEach(() => { vi.unstubAllGlobals(); sessionStorage.clear(); });

const reply = (status: number, body: unknown) => vi.stubGlobal("fetch", vi.fn(async () => new Response(body === null ? null : JSON.stringify(body), { status })));

test("server error body becomes ApiError with message and next step", async () => {
  reply(400, { error: { code: "file_too_large", message: "deck.pdf is 34 MB; the limit is 20 MB per file.", next_step: "Save a smaller copy.", details: { limit_mb: 20 } } });
  const e = await request<ApiError>("POST", "/x").catch((x: ApiError) => x);
  expect(e).toBeInstanceOf(ApiError);
  expect(e).toMatchObject({ code: "file_too_large", status: 400, next_step: "Save a smaller copy.", details: { limit_mb: 20 } });
  expect(e.message).toMatch(/20 MB/);
});

test("non-JSON failure still gives a plain message", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("<html>502</html>", { status: 502 })));
  const e = await request<ApiError>("GET", "/x").catch((x: ApiError) => x);
  expect(e).toMatchObject({ code: "internal", status: 502 });
  expect(e.next_step).not.toBe("");
});

test("network failure is reported as unreachable server", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("Failed to fetch"); }));
  const e = await request<ApiError>("GET", "/x").catch((x: ApiError) => x);
  expect(e).toMatchObject({ code: "network", status: 0 });
});

test("session id from sessionStorage is used in the path; 204 returns nothing", async () => {
  session.set("abc");
  const f = vi.fn(async () => new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", f);
  expect(await api.deleteSession()).toBeUndefined();
  expect(f).toHaveBeenCalledWith("/api/sessions/abc", expect.objectContaining({ method: "DELETE" }));
});

test("what-if run always sends confirmed: true with the plan id", async () => {
  session.set("s1");
  const f = vi.fn(async () => new Response("{}", { status: 200 }));
  vi.stubGlobal("fetch", f);
  await api.run(3);
  expect(JSON.parse((f.mock.calls[0] as unknown as [string, RequestInit])[1].body as string)).toEqual({ plan_id: 3, confirmed: true });
});
