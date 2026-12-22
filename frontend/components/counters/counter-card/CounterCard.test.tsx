import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { CounterCard } from "@/components/counters/counter-card/CounterCard";

// React Testing Library does not otherwise guarantee DOM isolation between
// standalone Vitest tests when automatic cleanup is not configured.
afterEach(cleanup);

const defaultLinks = {
  self: { href: "/api/v1/counters/1", method: "GET" as const },
  collection: { href: "/api/v1/counters", method: "GET" as const },
  increment: { href: "/api/v1/counters/1/increment", method: "POST" as const },
  delete: { href: "/api/v1/counters/1", method: "DELETE" as const },
};

it("shows a counter and passes link relations to handlers", () => {
  // Exercise both callbacks from the same rendered card to verify that action
  // wiring forwards server-provided relations rather than raw IDs.
  const onIncrement = vi.fn();
  const onDelete = vi.fn();

  render(
    <CounterCard
      counter={{ id: 1, color: "#ef4444", value: 3, links: defaultLinks }}
      disabled={false}
      onIncrement={onIncrement}
      onDelete={onDelete}
    />,
  );

  expect(screen.getByLabelText("Value 3")).toBeTruthy();
  expect(screen.getByText("#ef4444")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Increment Counter" }));
  expect(onIncrement).toHaveBeenCalledWith(defaultLinks.increment);
  fireEvent.click(
    screen.getByRole("button", { name: "Delete #ef4444 counter" }),
  );
  expect(onDelete).toHaveBeenCalledWith(defaultLinks.delete);
});

it("hides actions whose relations are absent", () => {
  render(
    <CounterCard
      counter={{
        id: 1,
        color: "#0000ff",
        value: 2,
        links: { self: defaultLinks.self },
      }}
      disabled={false}
      onIncrement={vi.fn()}
      onDelete={vi.fn()}
    />,
  );

  expect(
    screen.queryByRole("button", { name: "Increment Counter" }),
  ).toBeNull();
  expect(
    screen.queryByRole("button", { name: "Delete #0000ff counter" }),
  ).toBeNull();
});

it("disables counter updates while a mutation is pending", () => {
  // The shared pending flag is a race guard: mutation controls must remain
  // keyboard- and pointer-disabled until query invalidation settles.
  render(
    <CounterCard
      counter={{ id: 1, color: "#0000ff", value: 0, links: defaultLinks }}
      disabled
      onIncrement={vi.fn()}
      onDelete={vi.fn()}
    />,
  );

  expect(
    screen.getByRole<HTMLButtonElement>("button", {
      name: "Increment Counter",
    }).disabled,
  ).toBe(true);
});
