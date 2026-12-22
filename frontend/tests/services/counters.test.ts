import { afterEach, describe, expect, it, vi } from "vitest";

import {
  COUNTERS_COLLECTION_HREF,
  createCounter,
  deleteCounter,
  getCounters,
  incrementCounter,
} from "@/services/counters";
import type { Counter } from "@/services/counters";
import type { Page } from "@/services/hateoas";

function makeCounter(overrides: Partial<Counter> = {}): Counter {
  const id = overrides.id ?? 1;
  return {
    id,
    color: "#0000ff",
    value: 3,
    links: {
      self: { href: `/api/v1/counters/${id}`, method: "GET" },
      collection: { href: COUNTERS_COLLECTION_HREF, method: "GET" },
      increment: { href: `/api/v1/counters/${id}/increment`, method: "POST" },
      delete: { href: `/api/v1/counters/${id}`, method: "DELETE" },
    },
    ...overrides,
  };
}

afterEach(() => {
  // Every service call owns its mocked network contract; restoring fetch avoids
  // a response from one operation affecting later assertions.
  vi.unstubAllGlobals();
});

describe("counter service", () => {
  it("gets a page of counters", async () => {
    const page: Page<Counter> = {
      items: [makeCounter()],
      page: 1,
      pageSize: 9,
      totalItems: 1,
      totalPages: 1,
      links: {
        self: { href: "/api/v1/counters?page=1&pageSize=9", method: "GET" },
        create: { href: COUNTERS_COLLECTION_HREF, method: "POST" },
      },
    };
    const fetchMock = vi.fn().mockResolvedValue(Response.json(page));
    vi.stubGlobal("fetch", fetchMock);

    await expect(getCounters()).resolves.toEqual(page);
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/counters");
  });

  it("follows the provided pagination href", async () => {
    const page: Page<Counter> = {
      items: [],
      page: 2,
      pageSize: 9,
      totalItems: 10,
      totalPages: 2,
      links: {
        self: { href: "/api/v1/counters?page=2&pageSize=9", method: "GET" },
      },
    };
    const fetchMock = vi.fn().mockResolvedValue(Response.json(page));
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      getCounters("/api/v1/counters?page=2&pageSize=9"),
    ).resolves.toEqual(page);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/counters?page=2&pageSize=9",
    );
  });

  it("creates a counter using the advertised create link", async () => {
    const counter = makeCounter({ id: 2, color: "#ef4444", value: 0 });
    const fetchMock = vi
      .fn()
      .mockResolvedValue(Response.json(counter, { status: 201 }));
    vi.stubGlobal("fetch", fetchMock);

    const createLink = {
      href: COUNTERS_COLLECTION_HREF,
      method: "POST" as const,
    };
    await expect(createCounter(createLink, "#ef4444")).resolves.toEqual(
      counter,
    );
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/counters", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ color: "#ef4444" }),
    });
  });

  it("increments a counter using its link relation", async () => {
    const counter = makeCounter({ value: 4 });
    const fetchMock = vi.fn().mockResolvedValue(Response.json(counter));
    vi.stubGlobal("fetch", fetchMock);

    await expect(incrementCounter(counter.links.increment)).resolves.toEqual(
      counter,
    );
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/counters/1/increment", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ amount: 1 }),
    });
  });

  it("deletes a counter using its link relation", async () => {
    const counter = makeCounter();
    const fetchMock = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(deleteCounter(counter.links.delete)).resolves.toBeUndefined();
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/counters/1", {
      method: "DELETE",
    });
  });

  it("rejects cross-origin links before calling fetch", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      deleteCounter({
        href: "https://evil.example/api/v1/counters/1",
        method: "DELETE",
      }),
    ).rejects.toThrow(/Invalid link href/);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("surfaces API validation details", async () => {
    // Domain errors must expose FastAPI's safe string detail so the UI can tell
    // the user how to correct a duplicate color.
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          Response.json(
            { detail: "Color is already used. Pick another color." },
            { status: 409 },
          ),
        ),
    );

    await expect(
      createCounter(
        { href: COUNTERS_COLLECTION_HREF, method: "POST" },
        "#0000ff",
      ),
    ).rejects.toThrow("Color is already used. Pick another color.");
  });

  it("uses a fallback error for non-JSON responses", async () => {
    // Infrastructure layers may replace a FastAPI response with plain text;
    // callers still need a stable operation-specific message in that case.
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response("Service unavailable", {
          status: 503,
          headers: { "Content-Type": "text/plain" },
        }),
      ),
    );

    await expect(getCounters()).rejects.toThrow("Failed to fetch counters.");
  });
});
