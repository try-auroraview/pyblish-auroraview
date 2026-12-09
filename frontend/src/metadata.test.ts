import { describe, expect, it } from "vitest";
import { metadataEntries } from "./metadata";

describe("host-driven metadata form updates", () => {
  it("accepts only the same fields and values as the visible form", () => {
    expect(metadataEntries({ comment: "Web to Qt", version: 13 })).toEqual([
      ["comment", "Web to Qt"],
      ["version", 13],
    ]);
  });
  it("rejects malformed values before returning any field to dispatch", () => {
    for (const value of [
      null,
      [],
      { version: true },
      { version: 1.5 },
      { version: 10000 },
      { comment: "x".repeat(501) },
      { comment: "valid", arbitrary_method: "exec" },
    ]) {
      expect(() => metadataEntries(value)).toThrow();
    }
  });
});
