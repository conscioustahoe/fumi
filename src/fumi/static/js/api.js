// Talking to the local fumi server. Every call carries X-Fumi so the server knows it is Fumi's own page.

export class ApiError extends Error {}

async function call(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: {
      "X-Fumi": "1",
      ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new ApiError(typeof data.detail === "string" ? data.detail : `${res.status} ${res.statusText}`);
    err.status = res.status;
    throw err;
  }
  return data;
}

const q = encodeURIComponent;

export const api = {
  session: () => call("GET", "/api/session"),
  clearRecent: () => call("DELETE", "/api/recent"),
  pick: () => call("POST", "/api/pick", {}),
  open: (path) => call("POST", "/api/open", { path }),
  close: () => call("POST", "/api/close", {}),
  reload: () => call("POST", "/api/reload", {}),
  setSource: (kind, where) => call("PUT", "/api/spec-source", { kind, where }),
  setActiveEnv: (name) => call("PUT", "/api/env/active", { name }),
  putEnv: (name, env) => call("PUT", `/api/envs/${q(name)}`, env),
  deleteEnv: (name) => call("DELETE", `/api/envs/${q(name)}`),
  putSecret: (env, key, value) => call("PUT", `/api/envs/${q(env)}/secrets/${q(key)}`, { value }),
  branchState: (branch) => call("GET", `/api/branch-state?branch=${q(branch)}`),
  saveBranchState: (branch, data) => call("PUT", `/api/branch-state?branch=${q(branch)}`, data),
  send: (req) => call("POST", "/api/send", req),
  setCaptured: (name, value) => call("PUT", `/api/captured/${q(name)}`, { value }),
  clearCaptured: () => call("DELETE", "/api/captured"),
  forgetCaptured: (name) => call("DELETE", `/api/captured/${q(name)}`),
  createFlow: (flow) => call("POST", "/api/flows", flow),
  saveFlow: (id, flow) => call("PUT", `/api/flows/${q(id)}`, flow),
  deleteFlow: (id) => call("DELETE", `/api/flows/${q(id)}`),
  runFlow: (id, env, confirm) => call("POST", `/api/flows/${q(id)}/run`, { env, confirm }),
};

export function events(onEvent) {
  const es = new EventSource("/api/events");
  es.onmessage = (e) => onEvent(JSON.parse(e.data));
  return es;
}
