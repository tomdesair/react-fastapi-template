import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "@/components/app/App";
import type { Counter } from "@/services/counters";
import type { Links, Page } from "@/services/hateoas";

function withLinks(item: Omit<Counter, "links">): Counter {
  return {
    ...item,
    links: {
      self: { href: `/api/v1/counters/${item.id}`, method: "GET" },
      collection: { href: "/api/v1/counters", method: "GET" },
      increment: {
        href: `/api/v1/counters/${item.id}/increment`,
        method: "POST",
      },
      delete: { href: `/api/v1/counters/${item.id}`, method: "DELETE" },
    },
  };
}

function buildPage(
  items: Counter[],
  page: number,
  pageSize: number,
  totalItems: number,
): Page<Counter> {
  const totalPages = totalItems === 0 ? 0 : Math.ceil(totalItems / pageSize);
  const links: Links = {
    self: {
      href: `/api/v1/counters?page=${page}&pageSize=${pageSize}`,
      method: "GET",
    },
    create: { href: "/api/v1/counters", method: "POST" },
  };
  if (page > 1) {
    links.previous = {
      href: `/api/v1/counters?page=${page - 1}&pageSize=${pageSize}`,
      method: "GET",
    };
  }
  if (page < totalPages) {
    links.next = {
      href: `/api/v1/counters?page=${page + 1}&pageSize=${pageSize}`,
      method: "GET",
    };
  }
  return { items, page, pageSize, totalItems, totalPages, links };
}

describe("App", () => {
  let queryClient: QueryClient;
  let counters: Counter[];
  let pageSize: number;

  beforeEach(() => {
    // Each test owns its persisted-record model and query client so mutation
    // cache state cannot leak between otherwise independent user flows.
    counters = [withLinks({ id: 1, color: "#0000ff", value: 0 })];
    pageSize = 9;
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
        mutations: { retry: false },
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = new URL(input.toString(), "http://localhost");
        // Model DELETE first because its 204 body intentionally differs from
        // the JSON representations returned by every other counter endpoint.
        if (init?.method === "DELETE") {
          const parts = url.pathname.split("/");
          const id = Number(parts[parts.length - 1]);
          counters = counters.filter((counter) => counter.id !== id);
          return new Response(null, { status: 204 });
        }

        // Duplicate colors exercise the real 409 error path surfaced by the
        // service rather than allowing the UI mock to become too permissive.
        if (url.pathname === "/api/v1/counters" && init?.method === "POST") {
          const { color } = JSON.parse(init.body as string) as {
            color: string;
          };
          if (counters.some((counter) => counter.color === color)) {
            return Response.json(
              { detail: "Color is already used. Pick another color." },
              { status: 409 },
            );
          }
          const created = withLinks({
            id: Math.max(0, ...counters.map((item) => item.id)) + 1,
            color,
            value: 0,
          });
          counters.push(created);
          return Response.json(created, { status: 201 });
        }

        // The increment branch mutates the in-memory server model so query
        // invalidation proves the UI reads refreshed data from the API layer.
        if (url.pathname.endsWith("/increment")) {
          const parts = url.pathname.split("/");
          const id = Number(parts[parts.length - 2]);
          const counter = counters.find((item) => item.id === id);
          if (counter) {
            counter.value += 1;
            return Response.json(counter);
          }
        }

        const page = Number(url.searchParams.get("page") ?? "1");
        const start = (page - 1) * pageSize;
        return Response.json(
          buildPage(
            counters.slice(start, start + pageSize),
            page,
            pageSize,
            counters.length,
          ),
        );
      }),
    );
  });

  afterEach(() => {
    cleanup();
    queryClient.clear();
    vi.unstubAllGlobals();
  });

  it("loads and increments every persisted counter", async () => {
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>,
    );

    expect(await screen.findByLabelText("Value 0")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Increment Counter" }));

    await waitFor(() => {
      expect(screen.getByLabelText("Value 1")).toBeTruthy();
    });
  });

  it("adds a counter from the color picker and reports duplicate colors", async () => {
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("#0000ff")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Red" }));
    expect(await screen.findByText("#ef4444")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Red" }));
    expect(
      await screen.findByText("Color is already used. Pick another color."),
    ).toBeTruthy();
    expect(
      screen.queryByRole("button", { name: "Add new counter" }),
    ).toBeNull();
  });

  it("deletes a counter card", async () => {
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>,
    );

    expect(await screen.findByLabelText("Value 0")).toBeTruthy();
    fireEvent.click(
      screen.getByRole("button", { name: "Delete #0000ff counter" }),
    );

    await waitFor(() => {
      expect(screen.queryByLabelText("Value 0")).toBeNull();
    });
  });

  it("follows next and previous links and steps back when deleting the last item on a page", async () => {
    pageSize = 1;
    counters = [
      withLinks({ id: 1, color: "#0000ff", value: 0 }),
      withLinks({ id: 2, color: "#ef4444", value: 0 }),
    ];

    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("#0000ff")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Previous" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("#ef4444")).toBeTruthy();

    fireEvent.click(
      screen.getByRole("button", { name: "Delete #ef4444 counter" }),
    );
    expect(await screen.findByText("#0000ff")).toBeTruthy();
  });
});
