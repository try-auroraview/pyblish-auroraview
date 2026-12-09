import { useState } from "react";
import { ArrowUpRight, Search, Terminal } from "lucide-react";
import { activityRows } from "./activity";
import { usePublisher } from "./store";
import type { Session } from "./types";

export function TerminalView({
  session,
  inspect,
}: {
  session: Session | null;
  inspect: (id: string) => void;
}) {
  const { instance, filterInstance } = usePublisher();
  const [plugin, setPlugin] = useState("");
  const [level, setLevel] = useState("");
  const [query, setQuery] = useState("");
  const rows = session
    ? activityRows(session, { plugin, instance, level, query })
    : [];
  return (
    <section className="terminal-view" aria-label="Publish terminal">
      <div className="terminal-heading">
        <div>
          <h2>Terminal</h2>
          <p>Plugin output and errors across this publish session.</p>
        </div>
        <span className="tag">{rows.length} messages</span>
      </div>
      <div className="terminal-tools">
        <label className="search">
          <Search size={14} />
          <input
            aria-label="Search publish output"
            placeholder="Search output…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <select
          aria-label="Log plugin"
          value={plugin}
          onChange={(e) => setPlugin(e.target.value)}
        >
          <option value="">All plugins</option>
          {session?.plugins.map((p) => (
            <option key={p.id} value={p.id}>
              {p.label}
            </option>
          ))}
        </select>
        <select
          aria-label="Log instance"
          value={instance ?? ""}
          onChange={(e) => filterInstance(e.target.value || null)}
        >
          <option value="">All instances</option>
          {session?.instances.map((i) => (
            <option key={i.id} value={i.id}>
              {i.label}
            </option>
          ))}
        </select>
        <select
          aria-label="Log level"
          value={level}
          onChange={(e) => setLevel(e.target.value)}
        >
          <option value="">All levels</option>
          {["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"].map((value) => (
            <option key={value}>{value}</option>
          ))}
        </select>
      </div>
      <div className="terminal-output" tabIndex={0}>
        {rows.length === 0 && (
          <div className="empty">
            <Terminal size={24} />
            <h3>No messages for this selection</h3>
            <p>Run a check or adjust the output filters.</p>
          </div>
        )}
        {rows.map((row) => (
          <article className="terminal-record" key={row.key}>
            <div className="record-heading">
              <span
                className={`log-level ${row.level === "ERROR" || row.level === "CRITICAL" ? "bad" : row.level === "WARNING" ? "warning" : "muted"}`}
              >
                {row.level}
              </span>
              <button onClick={() => inspect(row.pluginId)}>
                {row.plugin}
                <ArrowUpRight size={12} />
              </button>
              <span>{row.instance}</span>
              {!row.current && (
                <span className="previous-result">Previous result</span>
              )}
            </div>
            <p>{row.message}</p>
            {row.traceback && (
              <details>
                <summary>Traceback</summary>
                <pre>{row.traceback}</pre>
              </details>
            )}
          </article>
        ))}
      </div>
      <div className="terminal-foot">
        Showing the latest 200 matching messages. Previous results remain
        available after repair.
      </div>
    </section>
  );
}
