import {
  Box,
  Check,
  Circle,
  CircleAlert,
  Cpu,
  FileBox,
  Layers,
  LoaderCircle,
} from "lucide-react";
import { command } from "./bridge";
import { usePublisher } from "./store";
import type { Plugin, Session, Stage } from "./types";

export const stages: Stage[] = ["collect", "validate", "extract", "integrate"];
export const stageLabels = ["Collect", "Validate", "Extract", "Integrate"];

export function Status({ value }: { value: string }) {
  if (value === "passed") return <Check size={15} className="good" />;
  if (value === "failed") return <CircleAlert size={15} className="bad" />;
  if (value === "running")
    return <LoaderCircle size={15} className="spin accent" />;
  return <Circle size={13} className="muted" />;
}

export function Instances({ session }: { session: Session | null }) {
  const { instance, filterInstance } = usePublisher();
  const families = [
    ...new Set(session?.instances.map((item) => item.family) ?? []),
  ];
  return (
    <aside className="instances" aria-label="Publish instances">
      <div className="pane-heading">
        <h2>Instances</h2>
        <span className="count">{session?.instances.length ?? 0}</span>
      </div>
      <button
        className={!instance ? "instance active" : "instance"}
        aria-pressed={!instance}
        onClick={() => filterInstance(null)}
      >
        <Layers size={16} />
        <span>
          Context<small>All instances</small>
        </span>
      </button>
      <div className="instance-list">
        {families.map((family) => (
          <section key={family} aria-label={`${family} instances`}>
            <h3 className="family-heading">
              {family}
              <span>
                {
                  session?.instances.filter((item) => item.family === family)
                    .length
                }
              </span>
            </h3>
            {session?.instances
              .filter((item) => item.family === family)
              .map((item) => (
                <div className="instance-row" key={item.id}>
                  <input
                    type="checkbox"
                    aria-label={`Publish ${item.label}`}
                    checked={item.publish}
                    disabled={!session.can_select_instances}
                    onChange={(e) =>
                      void command("publisher.set_instance", {
                        instance_id: item.id,
                        enabled: e.target.checked,
                      })
                    }
                  />
                  <button
                    className={
                      item.id === instance ? "instance active" : "instance"
                    }
                    aria-pressed={item.id === instance}
                    onClick={() => filterInstance(item.id)}
                  >
                    <FileBox size={15} />
                    <span>{item.label}</span>
                    {session.results.some(
                      (r) =>
                        r.instance_id === item.id && r.current && !r.success,
                    ) && <span className="error-dot" aria-label="Has errors" />}
                  </button>
                </div>
              ))}
          </section>
        ))}
      </div>
      {!session?.instances.length && (
        <p className="rail-empty">
          Collect to discover the instances in your context.
        </p>
      )}
      <div className="rail-foot">
        <Box size={14} /> Pyblish context
      </div>
    </aside>
  );
}

export function PluginGroups({
  plugins,
  session,
  inspect,
}: {
  plugins: Plugin[];
  session: Session | null;
  inspect: (id: string) => void;
}) {
  const selected = usePublisher((s) => s.selected);
  const busy = session?.status === "running" || session?.status === "stopping";
  return (
    <div className="plugin-list" aria-label="Plugins">
      {stages.map((stage, index) => {
        const members = plugins.filter((plugin) => plugin.stage === stage);
        if (!members.length) return null;
        return (
          <section
            className="plugin-group"
            key={stage}
            aria-label={`${stageLabels[index]} plugins`}
          >
            <div className="group-heading">
              <h3>{stageLabels[index]}</h3>
              <span>
                {members.filter((p) => p.status === "passed").length} /{" "}
                {members.length}
              </span>
            </div>
            {members.map((item) => (
              <div
                key={item.id}
                className={`plugin ${selected === item.id ? "selected" : ""}`}
              >
                <button
                  className="plugin-select"
                  aria-pressed={selected === item.id}
                  onClick={() => inspect(item.id)}
                >
                  <Status value={item.status} />
                  <span className="plugin-label">{item.label}</span>
                  {item.background && (
                    <span
                      className="execution-kind"
                      title="Detached computation on workers; results applied on the host thread"
                    >
                      <Cpu size={12} /> Parallel
                    </span>
                  )}
                  <span className="duration mono">
                    {item.duration
                      ? `${(item.duration / 1000).toFixed(2)} s`
                      : "—"}
                  </span>
                </button>
                {item.optional && (
                  <input
                    type="checkbox"
                    aria-label={`Enable ${item.label}`}
                    checked={item.enabled}
                    disabled={busy || session?.status !== "idle"}
                    onChange={(e) =>
                      void command("publisher.set_plugin", {
                        plugin_id: item.id,
                        enabled: e.target.checked,
                      })
                    }
                  />
                )}
              </div>
            ))}
          </section>
        );
      })}
    </div>
  );
}

export function TaskTray({ session }: { session: Session | null }) {
  if (!session?.tasks.length) return null;
  return (
    <div className="task-tray">
      <div className="section-title">
        <Cpu size={14} />
        <span>{session.tasks.length} parallel tasks</span>
        <span className="muted">Processing</span>
      </div>
      {session.tasks.map((task, index) => (
        <div className="task" key={`${task.instance_id}-${index}`}>
          <span>
            {session.instances.find((i) => i.id === task.instance_id)?.label ??
              "Context"}
          </span>
          <progress
            max={1}
            value={task.progress}
            aria-label={`Task progress ${index + 1}`}
          />
          <span className="mono">{Math.round(task.progress * 100)}%</span>
        </div>
      ))}
    </div>
  );
}
