import type { Session } from "./types";

export interface ActivityRow {
  key: string;
  pluginId: string;
  plugin: string;
  instance: string;
  level: string;
  message: string;
  traceback: string | null;
  current: boolean;
}

export function activityRows(
  session: Session,
  filters: {
    plugin: string;
    instance: string | null;
    level: string;
    query: string;
  },
): ActivityRow[] {
  const query = filters.query.trim().toLowerCase();
  return session.results
    .flatMap((result, index) => {
      if (filters.plugin && result.plugin_id !== filters.plugin) return [];
      if (
        filters.instance &&
        result.instance_id !== null &&
        result.instance_id !== filters.instance
      )
        return [];
      const plugin =
        session.plugins.find((p) => p.id === result.plugin_id)?.label ??
        result.plugin_id;
      const instance =
        session.instances.find((i) => i.id === result.instance_id)?.label ??
        "Context";
      const entries = result.logs.map((log) => ({
        ...log,
        traceback: null as string | null,
      }));
      if (result.error)
        entries.push({
          level: "ERROR",
          message: result.error,
          traceback: result.traceback,
        });
      return entries.map((entry, entryIndex) => ({
        ...entry,
        key: `${index}-${entryIndex}`,
        pluginId: result.plugin_id,
        plugin,
        instance,
        current: result.current,
      }));
    })
    .filter(
      (row) =>
        (!filters.level || row.level === filters.level) &&
        (!query ||
          `${row.plugin} ${row.instance} ${row.message}`
            .toLowerCase()
            .includes(query)),
    )
    .slice(-200);
}
