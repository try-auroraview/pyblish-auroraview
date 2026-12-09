export type Stage = "collect" | "validate" | "extract" | "integrate";
export interface Action {
  id: string;
  label: string;
  automatic: boolean;
}
export interface Plugin {
  id: string;
  name: string;
  label: string;
  order: number;
  stage: Stage;
  enabled: boolean;
  optional: boolean;
  background: boolean;
  status: string;
  duration: number;
  actions: Action[];
  help: string;
}
export interface Result {
  current: boolean;
  plugin_id: string;
  instance_id: string | null;
  success: boolean;
  action: string | null;
  duration: number;
  error: string | null;
  traceback: string | null;
  logs: { level: string; message: string }[];
}
export interface Plan {
  id: string;
  plugin_id: string;
  summary: string;
  cause: string;
  action_id: string | null;
}
export interface Session {
  can_select_instances: boolean;
  revision: number;
  status: string;
  mode: string | null;
  message: string;
  plugins: Plugin[];
  instances: {
    id: string;
    name: string;
    label: string;
    family: string;
    publish: boolean;
  }[];
  results: Result[];
  tasks: {
    plugin_id: string;
    instance_id: string | null;
    progress: number;
    message: string;
  }[];
  assistant: {
    status: string;
    configured: boolean;
    provider: string | null;
    plan: Plan | null;
    error?: string;
  };
}
