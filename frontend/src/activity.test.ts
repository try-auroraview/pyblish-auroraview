import { describe, expect, it } from "vitest";
import { activityRows } from "./activity";
import type { Session } from "./types";

const session = {
  plugins: [{ id: "check", label: "Check review" }],
  instances: [{ id: "asset", label: "Asset 01" }],
  results: [
    {
      plugin_id: "check",
      instance_id: null,
      current: false,
      logs: [],
      error: "Review required",
      traceback: "ValidationError",
    },
    {
      plugin_id: "check",
      instance_id: "asset",
      current: true,
      logs: [{ level: "INFO", message: "Review approved" }],
      error: null,
    },
  ],
} as unknown as Session;
const filters = { plugin: "", instance: null, level: "", query: "" };

describe("publish terminal", () => {
  it("keeps a repaired error and its traceback alongside current output", () => {
    const rows = activityRows(session, filters);
    expect(rows.map((r) => r.message)).toEqual([
      "Review required",
      "Review approved",
    ]);
    expect(rows[0]).toMatchObject({
      current: false,
      level: "ERROR",
      traceback: "ValidationError",
      instance: "Context",
    });
  });
  it("filters actual messages, includes context errors and preserves plugin navigation", () => {
    expect(
      activityRows(session, {
        ...filters,
        instance: "asset",
        level: "ERROR",
        query: "REVIEW",
      }),
    ).toMatchObject([{ pluginId: "check", message: "Review required" }]);
    expect(activityRows(session, { ...filters, plugin: "unknown" })).toEqual(
      [],
    );
  });
  it("bounds rendered output to the latest 200 matching messages", () => {
    const large = {
      ...session,
      results: [
        {
          ...session.results[1],
          logs: Array.from({ length: 250 }, (_, i) => ({
            level: "INFO",
            message: `message ${i}`,
          })),
        },
      ],
    };
    const rows = activityRows(large, filters);
    expect(rows).toHaveLength(200);
    expect(rows[0].message).toBe("message 50");
    expect(rows[199].message).toBe("message 249");
  });
});
