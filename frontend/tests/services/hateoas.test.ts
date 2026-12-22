import { describe, expect, it } from "vitest";

import { validateLink } from "@/services/hateoas";

describe("validateLink", () => {
  it("accepts same-origin relative paths with an allowed method", () => {
    const link = {
      href: "/api/v1/counters?page=2&pageSize=9",
      method: "GET" as const,
    };
    expect(validateLink(link, ["GET"])).toEqual(link);
  });

  it.each([
    "https://evil.example/api/v1/counters",
    "//evil.example/api/v1/counters",
    "api/v1/counters",
    "/api/v1/counters\nHost: evil.example",
  ])("rejects invalid href %s", (href) => {
    expect(() => validateLink({ href, method: "GET" }, ["GET"])).toThrow(
      /Invalid link href/,
    );
  });

  it("rejects unexpected HTTP methods", () => {
    expect(() =>
      validateLink({ href: "/api/v1/counters/1", method: "GET" }, ["DELETE"]),
    ).toThrow("Unexpected link method: GET");
  });
});
