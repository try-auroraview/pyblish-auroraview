import { createAuroraView } from "@auroraview/sdk";
import { usePublisher } from "./store";
import type { Session } from "./types";

export const bridge = createAuroraView();

export async function command(
  method: string,
  params?: Record<string, unknown>,
) {
  const store = usePublisher.getState();
  store.fail(null);
  try {
    await bridge.call(method, params);
    store.accept(await bridge.call<Session>("publisher.snapshot"));
  } catch (error) {
    store.fail(error instanceof Error ? error.message : String(error));
  }
}
