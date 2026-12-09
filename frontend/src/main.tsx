import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import * as Tabs from "@radix-ui/react-tabs";
import {
  ArrowRight,
  CheckCheck,
  ChevronDown,
  CircleAlert,
  Layers,
  ListTree,
  LoaderCircle,
  PanelRight,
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
import {
  Instances,
  PluginGroups,
  Status,
  TaskTray,
  stages,
  stageLabels,
} from "./pipeline";
import { TerminalView } from "./terminal";
import type { Plugin, Session, Stage } from "./types";
import "./style.css";

const busyStates = ["running", "stopping"];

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
        Asset
        <input
          disabled={busy}
          aria-label="Asset name"
          value={values.asset}
          maxLength={500}
          onChange={(e) => update("asset", e.target.value)}
        />
      </label>
      <label className="comment">
        Comment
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
        Version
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
          AI is not configured. Plugin actions are available independently.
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
        <span className="eyebrow">Plugin details</span>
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
  const { session, selected, select, instance, error, fail, accept } =
    usePublisher();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Stage | "all">("all");
  const [inspector, setInspector] = useState(false);
  const [view, setView] = useState("overview");
  useEffect(() => {
    let live = true;
    const off = bridge.on<Session>("publisher.changed", (snapshot) => {
      if (live) accept(snapshot);
    });
    const offView = bridge.on<{ view: string }>("publisher.view", (request) => {
      if (live && ["overview", "terminal"].includes(request?.view))
        setView(request.view);
    });
    const offFocus = bridge.on<{ plugin_id: string; section?: "assistant" }>(
      "publisher.focus",
      (request) => {
        if (
          !live ||
          !usePublisher
            .getState()
            .session?.plugins.some((p) => p.id === request?.plugin_id)
        )
          return;
        usePublisher.getState().select(request.plugin_id);
        setView("overview");
        setInspector(true);
        requestAnimationFrame(() => {
          const target = document.querySelector(
            request.section === "assistant" ? ".assistant" : ".detail-head",
          );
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
      offView();
      offFocus();
    };
  }, [accept, fail]);
  const inspect = (id: string) => {
    select(id);
    setInspector(true);
    setView("overview");
  };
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
  const instanceLabel = session?.instances.find(
    (i) => i.id === instance,
  )?.label;
  return (
    <Tabs.Root className="app" value={view} onValueChange={setView}>
      <header>
        <div className="brand">
          <Layers size={20} />
          <h1>
            Pyblish<span>AuroraView</span>
          </h1>
        </div>
        <Tabs.List className="view-tabs" aria-label="Publisher views">
          <Tabs.Trigger value="overview">
            <ListTree size={15} />
            Overview
          </Tabs.Trigger>
          <Tabs.Trigger value="terminal">
            <Terminal size={15} />
            Terminal
          </Tabs.Trigger>
        </Tabs.List>
        <div className="header-state">
          <span className={`led ${session ? "online" : ""}`} />
          {session ? "Connected" : "Connecting"}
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
      <Tabs.Content value="overview" className="overview">
        <main>
          <Instances session={session} />
          <section className="workspace" aria-label="Publishing plugins">
            <div className="pane-heading workspace-heading">
              <div className="pane-title">
                <h2>Plugins</h2>
                <span className="count">{all.length}</span>
                {instanceLabel && (
                  <span className="selection-label">/ {instanceLabel}</span>
                )}
              </div>
              <label className="search">
                <Search size={14} />
                <input
                  aria-label="Find a plugin"
                  placeholder="Find a plugin…"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </label>
              <button
                className="icon-button"
                aria-label="Toggle plugin details"
                aria-pressed={inspector}
                disabled={!plugin}
                onClick={() => setInspector(!inspector)}
                title="Plugin details"
              >
                <PanelRight size={16} />
              </button>
            </div>
            <nav className="pipeline" aria-label="Publishing stages">
              <button
                className={filter === "all" ? "active" : ""}
                aria-pressed={filter === "all"}
                onClick={() => setFilter("all")}
              >
                All
              </button>
              {stages.map((stage, index) => (
                <button
                  key={stage}
                  className={filter === stage ? "active" : ""}
                  aria-pressed={filter === stage}
                  onClick={() => setFilter(stage)}
                >
                  {stageLabels[index]}
                  {all.some(
                    (p) => p.stage === stage && p.status === "failed",
                  ) && <span className="error-dot" />}
                </button>
              ))}
            </nav>
            {visible.length ? (
              <PluginGroups
                plugins={visible}
                session={session}
                inspect={inspect}
              />
            ) : (
              <div className="empty">
                <Layers size={24} />
                <h3>
                  {all.length ? "No matching plugins" : "No plugins discovered"}
                </h3>
                <p>
                  {all.length
                    ? "Try another search or stage."
                    : "Register Pyblish plugins or launch with --demo."}
                </p>
              </div>
            )}
            <TaskTray session={session} />
            <div className="workspace-bottom">
              <span>
                <Status value="passed" />
                {passed} passed
              </span>
              <span>
                <Status value={failed ? "failed" : "pending"} />
                {failed} failed
              </span>
              <span>{all.length - passed - failed} pending</span>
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
      </Tabs.Content>
      <Tabs.Content value="terminal" className="terminal-page">
        <TerminalView session={session} inspect={inspect} />
      </Tabs.Content>
      <Metadata busy={busy} />
      <progress
        className="publish-progress"
        data-busy={busy}
        max={Math.max(all.length, 1)}
        value={passed + failed}
        aria-label="Plugin completion"
      />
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
          <span>{session?.message ?? "Waiting for the host…"}</span>
        </div>
        <div className="footer-actions">
          <button
            className="quiet"
            disabled={!session || busy}
            onClick={() => void command("publisher.reset")}
          >
            <RotateCcw size={14} />
            Reset
          </button>
          {busy ? (
            <button
              className="stop"
              disabled={session?.status === "stopping"}
              onClick={() => void command("publisher.stop")}
            >
              <Square size={14} />
              Stop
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
                <CheckCheck size={15} />
                Validate
              </button>
              <button
                className="primary"
                disabled={!session || session.status !== "validated"}
                onClick={() =>
                  void command("publisher.start", { mode: "publish" })
                }
              >
                <Play size={14} fill="currentColor" />
                Publish
              </button>
            </>
          )}
        </div>
      </footer>
    </Tabs.Root>
  );
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
