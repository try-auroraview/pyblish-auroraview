import { create } from "zustand";
import type { Session } from "./types";

interface State {
  session: Session | null;
  selected: string | null;
  instance: string | null;
  error: string | null;
  accept: (session: Session) => void;
  select: (selected: string | null) => void;
  filterInstance: (instance: string | null) => void;
  fail: (error: string | null) => void;
}

export const usePublisher = create<State>((set) => ({
  session: null,
  selected: null,
  instance: null,
  error: null,
  accept: (incoming) =>
    set((state) => {
      if (state.session && incoming.revision < state.session.revision)
        return state;
      const selected = incoming.plugins.some((p) => p.id === state.selected)
        ? state.selected
        : ((
            incoming.plugins.find((p) => p.status === "failed") ??
            incoming.plugins[0]
          )?.id ?? null);
      return {
        session: incoming,
        selected,
        instance: incoming.instances.some((i) => i.id === state.instance)
          ? state.instance
          : null,
      };
    }),
  select: (selected) => set({ selected }),
  filterInstance: (instance) => set({ instance }),
  fail: (error) => set({ error }),
}));
