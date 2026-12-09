import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import * as Tabs from "@radix-ui/react-tabs";
import {
  ArrowRight,
  Box,
  Check,
  CheckCheck,
  ChevronDown,
  Circle,
  CircleAlert,
  Cpu,
  FileBox,
  Layers,
  LoaderCircle,
  Play,
  RotateCcw,
  Search,
  Sparkles,
  Square,
  Terminal,
  X,
} from "lucide-react";
import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import { bridge, command } from "./bridge";
import { usePublisher } from "./store";
import { metadataEntries } from "./metadata";
import type { Plugin, Session, Stage } from "./types";
import "./style.css";

const stages: Stage[] = ["collect", "validate", "extract", "integrate"];
const labels = ["Collect", "Validate", "Extract", "Integrate"];
const busyStates = ["running", "stopping"];

function Status({ value }: { value: string }) {
  if (value === "passed") return <Check size={15} className="good" />;
  if (value === "failed") return <CircleAlert size={15} className="bad" />;
  if (value === "running")
    return <LoaderCircle size={15} className="spin accent" />;
  return <Circle size={13} className="muted" />;
}

function Metadata({ busy }: { busy: boolean }) {
  const [values, setValues] = useState({ asset: "", comment: "", version: 1 });
  useEffect(() => {
    let live = true;
    const off = bridge.on<{
      object_id: string;
      values: Record<string, unknown>;
    }>("qt.signal", (data) => {
      const key = data.object_id;
      if (["asset", "comment", "version"].includes(key)) {
        setValues((old) => ({
          ...old,
          [key]: data.values[key === "version" ? "value" : "text"],
        }));
      }
    });
    const offMetadata = bridge.on<unknown>("publisher.metadata", (patch) => {
      if (!live) return;
      try {
        if (
          busyStates.includes(usePublisher.getState().session?.status ?? "")
        ) {
          throw new Error("Stop the current operation before editing metadata");
        }
        for (const [key, value] of metadataEntries(patch)) update(key, value);
      } catch (error) {
        usePublisher.getState().fail(String(error));
      }
    });
    void bridge
      .whenReady()
      .then(async () => {
        const response = await bridge.call<{
          objects: { id: string; values: Record<string, unknown> }[];
        }>("qt.list_objects");
        if (!live) return;
        const next = { asset: "", comment: "", version: 1 };
        for (const item of response.objects) {
          if (item.id === "asset" || item.id === "comment")
            next[item.id] = String(item.values.text ?? "");
          if (item.id === "version")
            next.version = Number(item.values.value ?? 1);
        }
        setValues(next);
      })
      .catch((error) => usePublisher.getState().fail(String(error)));
    return () => {
      live = false;
      off();
      offMetadata();
    };
  }, []);
  const update = (key: string, value: string | number) => {
    setValues((old) => ({ ...old, [key]: value }));
    void command("qt.set_property", {
      object_id: key,
      property: key === "version" ? "value" : "text",
      value,
    });
  };
  return (
    <div className="metadata">
      <label>
        ASSET
        <input
          disabled={busy}
          aria-label="Asset name"
          value={values.asset}
          maxLength={500}
          onChange={(e) => update("asset", e.target.value)}
        />
      </label>
      <label className="comment">
        PUBLISH NOTE
        <input
          disabled={busy}
          aria-label="Publish note"
          placeholder="Add a note for this version"
          maxLength={500}
          value={values.comment}
          onChange={(e) => update("comment", e.target.value)}
        />
      </label>
      <label className="version">
        VERSION
        <input
          disabled={busy}
          aria-label="Version"
          type="number"
          min={1}
          max={9999}
          value={values.version}
          onChange={(e) => {
            const value = e.target.valueAsNumber;
            if (Number.isInteger(value) && value >= 1 && value <= 9999)
              update("version", value);
          }}
        />
      </label>
      <span className="sync">
        <Layers size={13} /> Qt linked
      </span>
    </div>
  );
}

function AssistantPanel({
  plugin,
  session,
}: {
  plugin: Plugin;
  session: Session;
}) {
  const ai = session.assistant;
  const analysing = ai.status === "analysing";
  const busy = busyStates.includes(session.status);
  const plan = ai.plan?.plugin_id === plugin.id ? ai.plan : null;
  return (
    <section className="assistant">
      <div className="section-title">
        <Sparkles size={15} />
        <span>Error assistant</span>
        <span className="tag">OPT IN</span>
      </div>
      <p className="muted">
        Analyse this failure and use the plugin’s repair actions.
      </p>
      {!ai.configured && (
        <p className="notice">
          AI is not configured. Set an analysis provider in the Python host to
          enable it. Plugin repairs below work independently.
        </p>
      )}
      <button
        className="secondary full"
        disabled={
          !ai.configured || analysing || busy || plugin.status !== "failed"
        }
        onClick={() =>
          void command("assistant.analyse", { plugin_id: plugin.id })
        }
      >
        {analysing ? (
          <LoaderCircle size={14} className="spin" />
        ) : (
          <Sparkles size={14} />
        )}
        {analysing ? "Analysing…" : "Analyse error"}
        <ArrowRight size={14} />
      </button>
      <small className="muted disclosure">
        Sends the error summary and allowed action names to your configured
        provider. No scene or file contents.
      </small>
      {ai.error && (
        <p role="alert" className="notice bad">
          {ai.error}
        </p>
      )}
      {plan && (
        <div className="analysis-result">
          <strong>{plan.summary}</strong>
          <p>{plan.cause}</p>
          {plan.action_id && (
            <button
              className="primary full"
              disabled={busy}
              onClick={() =>
                void command("assistant.apply", { plan_id: plan.id })
              }
            >
              <CheckCheck size={15} /> Apply &amp; revalidate
            </button>
          )}
        </div>
      )}
    </section>
  );
}

function Details({
  plugin,
  session,
  close,
}: {
  plugin: Plugin;
  session: Session;
  close: () => void;
}) {
  const instance = usePublisher((s) => s.instance);
  const results = session.results.filter(
    (r) =>
      r.plugin_id === plugin.id &&
      (!instance || r.instance_id === instance || r.instance_id === null),
  );
  const current = results.filter((r) => r.current);
  const latest = current.find((r) => !r.success) ?? current[current.length - 1];
  const logs = results.flatMap((r) => r.logs).slice(-200);
  const busy = busyStates.includes(session.status);
  return (
    <aside className="details">
      <div className="detail-head">
        <button
          className="close-inspector"
          aria-label="Close inspector"
          onClick={close}
        >
          <X size={16} />
        </button>
        <span className="eyebrow">PLUGIN INSPECTOR</span>
        <h2>{plugin.label}</h2>
        <div className="detail-meta">
          <Status value={plugin.status} />
          <span>{plugin.status}</span>
          <span className="mono">{plugin.duration.toFixed(0)} ms</span>
        </div>
      </div>
      <Tabs.Root defaultValue="overview">
        <Tabs.List className="tabs" aria-label="Plugin details">
          <Tabs.Trigger value="overview">Overview</Tabs.Trigger>
          <Tabs.Trigger value="logs">
            Logs <span>{logs.length}</span>
          </Tabs.Trigger>
        </Tabs.List>
        <Tabs.Content value="overview" className="tab-content">
          {latest?.error && (
            <div className="failure">
              <CircleAlert size={16} />
              <div>
                <strong>Validation needs attention</strong>
                <p>{latest.error}</p>
                <details>
                  <summary>
                    Traceback <ChevronDown size={12} />
                  </summary>
                  <pre>{latest.traceback}</pre>
                </details>
              </div>
            </div>
          )}
          <p className="description">
            {plugin.help || "This plugin has no description."}
          </p>
          <dl>
            <div>
              <dt>Stage</dt>
              <dd>{plugin.stage}</dd>
            </div>
            <div>
              <dt>Execution</dt>
              <dd>{plugin.background ? "Background → host" : "Host thread"}</dd>
            </div>
            <div>
              <dt>Results</dt>
              <dd>{results.length}</dd>
            </div>
          </dl>
          {plugin.actions.length > 0 && (
            <section className="repairs">
              <span className="eyebrow">PLUGIN ACTIONS</span>
              {plugin.actions.map((action) => (
                <button
                  className="secondary full"
                  key={action.id}
                  disabled={busy}
                  onClick={() =>
                    void command("publisher.repair", {
                      plugin_id: plugin.id,
                      action_id: action.id,
                    })
                  }
                >
                  <RotateCcw size={14} />
                  {action.label}
                  <ArrowRight size={14} />
                </button>
              ))}
            </section>
          )}
          {(plugin.status === "failed" ||
            session.assistant.plan?.plugin_id === plugin.id) && (
            <AssistantPanel plugin={plugin} session={session} />
          )}
        </Tabs.Content>
        <Tabs.Content value="logs" className="tab-content">
          <div className="log-heading">
            <Terminal size={14} /> {logs.length} captured messages
          </div>
          {logs.length === 0 && (
            <p className="muted">No log messages for this selection.</p>
          )}
          <div className="logs">
            {logs.map((log, index) => (
              <div key={index}>
                <span className={log.level === "ERROR" ? "bad" : "muted"}>
                  {log.level}
                </span>
                <p>{log.message}</p>
              </div>
            ))}
          </div>
        </Tabs.Content>
      </Tabs.Root>
    </aside>
  );
}

function App() {
  const {
    session,
    selected,
    select,
    instance,
    filterInstance,
    error,
    fail,
    accept,
  } = usePublisher();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Stage | "all">("all");
  const [inspector, setInspector] = useState(window.innerWidth > 850);
  useEffect(() => {
    let live = true;
    const off = bridge.on<Session>("publisher.changed", (snapshot) => {
      if (live) accept(snapshot);
    });
    const offFocus = bridge.on<{ plugin_id: string; section?: "assistant" }>(
      "publisher.focus",
      (request) => {
        if (
          !live ||
          !usePublisher
            .getState()
            .session?.plugins.some((p) => p.id === request.plugin_id)
        )
          return;
        usePublisher.getState().select(request.plugin_id);
        setInspector(true);
        requestAnimationFrame(() => {
          const target =
            request.section === "assistant"
              ? document.querySelector(".assistant")
              : document.querySelector(".detail-head");
          target?.scrollIntoView({ block: "start", behavior: "smooth" });
        });
      },
    );
    void bridge
      .whenReady()
      .then(async () => {
        await bridge.call("publisher.ready");
        const snapshot = await bridge.call<Session>("publisher.snapshot");
        if (live) accept(snapshot);
      })
      .catch((error) => {
        if (live) fail(String(error));
      });
    return () => {
      live = false;
      off();
      offFocus();
    };
  }, [accept, fail]);
  const busy = !!session && busyStates.includes(session.status);
  const plugin = session?.plugins.find((p) => p.id === selected);
  const all = session?.plugins ?? [];
  const visible = all.filter(
    (p) =>
      (filter === "all" || p.stage === filter) &&
      p.label.toLowerCase().includes(query.toLowerCase()),
  );
  const passed = all.filter((p) => p.status === "passed").length;
  const failed = all.filter((p) => p.status === "failed").length;
  return (
    <div className="app">
      <header>
        <div className="brand">
          <div className="brand-mark">
            <Layers size={20} />
          </div>
          <div>
            <h1>
              Pyblish<span>AuroraView</span>
            </h1>
            <p>ASSET PUBLISHER</p>
          </div>
        </div>
        <div className="header-state">
          <span className={`led ${session ? "online" : ""}`} />
          {session ? "HOST CONNECTED" : "CONNECTING TO HOST"}
        </div>
      </header>
      {error && (
        <div className="error-banner" role="alert">
          <CircleAlert size={16} />
          <span>{error}</span>
          <button aria-label="Dismiss error" onClick={() => fail(null)}>
            <X size={15} />
          </button>
        </div>
      )}
      <Metadata busy={busy} />
      <nav className="pipeline" aria-label="Publishing stages">
        <button
          className={filter === "all" ? "active all-stages" : "all-stages"}
          onClick={() => setFilter("all")}
        >
          <Layers size={15} /> All stages
        </button>
        {stages.map((value, index) => {
          const members = all.filter((p) => p.stage === value);
          const status = members.some((p) => p.status === "failed")
            ? "failed"
            : members.length > 0 && members.every((p) => p.status === "passed")
              ? "passed"
              : members.some((p) =>
                    session?.tasks.some((t) => t.plugin_id === p.id),
                  )
                ? "running"
                : "pending";
          return (
            <button
              key={value}
              className={filter === value ? "active" : ""}
              onClick={() => setFilter(value)}
            >
              <span className="stage-number">0{index + 1}</span>
              <span>{labels[index]}</span>
              <Status value={status} />
            </button>
          );
        })}
      </nav>
      <main>
        <aside className="instances">
          <div className="rail-title">
            <span>INSTANCES</span>
            <span className="count">{session?.instances.length ?? 0}</span>
          </div>
          <button
            className={!instance ? "instance active" : "instance"}
            onClick={() => filterInstance(null)}
          >
            <Layers size={16} />
            <span>
              All instances<small>Entire publish context</small>
            </span>
          </button>
          <div className="instance-list">
            {session?.instances.map((item) => (
              <div className="instance-row" key={item.id}>
                <button
                  className={
                    item.id === instance ? "instance active" : "instance"
                  }
                  onClick={() => filterInstance(item.id)}
                >
                  <FileBox size={16} />
                  <span>
                    {item.label}
                    <small>
                      {item.family}
                      {!item.publish ? " · disabled" : ""}
                    </small>
                  </span>
                  {session.results.some(
                    (r) => r.instance_id === item.id && r.current && !r.success,
                  ) && <span className="error-dot" />}
                </button>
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
              </div>
            ))}
          </div>
          {!session?.instances.length && (
            <p className="rail-empty">Instances appear after collection.</p>
          )}
          <div className="rail-foot">
            <Box size={14} /> Pyblish pipeline
          </div>
        </aside>
        <section className="workspace">
          <div className="workspace-heading">
            <div>
              <span className="eyebrow">PUBLISH PIPELINE</span>
              <h2>
                {filter === "all"
                  ? session?.status === "failed"
                    ? "Resolve checks to continue."
                    : "Your publish pipeline."
                  : `${labels[stages.indexOf(filter)]} plugins`}
              </h2>
            </div>
            <span className="tag">{all.length} PLUGINS</span>
          </div>
          <div className="search">
            <Search size={15} />
            <input
              aria-label="Find a plugin"
              placeholder="Find a plugin…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <span>{visible.length}</span>
          </div>
          <div className="plugin-list" aria-label="Plugins">
            {visible.map((item) => (
              <div
                key={item.id}
                className={`plugin ${selected === item.id ? "selected" : ""}`}
              >
                <button
                  className="plugin-select"
                  onClick={() => {
                    select(item.id);
                    setInspector(true);
                  }}
                >
                  <Status value={item.status} />
                  <span className="plugin-label">
                    {item.label}
                    <small>
                      {item.stage}
                      <span>·</span>
                      {item.background ? "Parallel compute" : "Host thread"}
                    </small>
                  </span>
                  {item.background && <Cpu size={14} className="muted" />}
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
            {visible.length === 0 && (
              <div className="empty">
                <Layers size={28} />
                <h3>
                  {all.length
                    ? "No matching plugins"
                    : "Your pipeline starts here"}
                </h3>
                <p>
                  {all.length
                    ? "Try another search or stage."
                    : "Register Pyblish plugins in the Python host, or launch with --demo."}
                </p>
              </div>
            )}
          </div>
          {session && session.tasks.length > 0 && (
            <div className="task-tray">
              <span className="eyebrow">
                <Cpu size={13} /> {session.tasks.length} CONCURRENT TASKS
              </span>
              {session.tasks.map((task, index) => (
                <div className="task" key={`${task.instance_id}-${index}`}>
                  <span>
                    {session.instances.find((i) => i.id === task.instance_id)
                      ?.label ?? "Context"}
                  </span>
                  <progress
                    max={1}
                    value={task.progress}
                    aria-label={`Task progress ${index + 1}`}
                  />
                  <span className="mono">
                    {Math.round(task.progress * 100)}%
                  </span>
                </div>
              ))}
            </div>
          )}
          <div className="workspace-bottom">
            <span>
              <Check size={13} className="good" /> {passed} passed
            </span>
            <span>
              <CircleAlert size={13} className={failed ? "bad" : "muted"} />{" "}
              {failed} failed
            </span>
            <span className="muted">
              {all.length - passed - failed} pending
            </span>
          </div>
        </section>
        {plugin && session && inspector && (
          <Details
            key={plugin.id}
            plugin={plugin}
            session={session}
            close={() => setInspector(false)}
          />
        )}
      </main>
      <footer>
        <div className="run-status">
          <Status
            value={
              failed
                ? "failed"
                : busy
                  ? "running"
                  : session?.status === "published"
                    ? "passed"
                    : "pending"
            }
          />
          <span>
            {session?.message ?? "Waiting for the AuroraView bridge…"}
          </span>
        </div>
        <div className="footer-actions">
          <button
            className="quiet"
            disabled={!session || busy}
            onClick={() => void command("publisher.reset")}
          >
            <RotateCcw size={14} /> Reset
          </button>
          {busy ? (
            <button
              className="stop"
              disabled={session?.status === "stopping"}
              onClick={() => void command("publisher.stop")}
            >
              <Square size={14} /> Stop
            </button>
          ) : (
            <>
              <button
                className="secondary"
                disabled={!session || session.status === "published"}
                onClick={() =>
                  void command("publisher.start", { mode: "validate" })
                }
              >
                <CheckCheck size={15} /> Validate
              </button>
              <button
                className="primary"
                disabled={!session || session.status !== "validated"}
                onClick={() =>
                  void command("publisher.start", { mode: "publish" })
                }
              >
                <Play size={14} fill="currentColor" /> Publish
              </button>
            </>
          )}
        </div>
      </footer>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
