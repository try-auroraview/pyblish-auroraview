import { beforeEach, describe, expect, it } from "vitest";
import { usePublisher } from "./store";
import type { Session } from "./types";

const session = (revision: number, status = "idle") =>
  ({
    revision,
    status,
    plugins: [],
    instances: [],
    tasks: [],
    results: [],
    assistant: {
      status: "idle",
      configured: false,
      provider: null,
      plan: null,
    },
  }) as unknown as Session;

beforeEach(() =>
  usePublisher.setState({
    session: null,
    selected: null,
    instance: null,
    error: null,
  }),
);
describe("host snapshots", () => {
  it("does not regress after a delayed RPC response", () => {
    usePublisher.getState().accept(session(8, "running"));
    usePublisher.getState().accept(session(7, "idle"));
    expect(usePublisher.getState().session?.status).toBe("running");
  });
  it("accepts progress and AI updates at the same publish revision", () => {
    usePublisher.getState().accept(session(8));
    const snapshot = session(8);
    snapshot.assistant.status = "ready";
    usePublisher.getState().accept(snapshot);
    expect(usePublisher.getState().session?.assistant.status).toBe("ready");
  });
});
