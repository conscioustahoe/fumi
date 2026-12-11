// The one state object and the lookups every view shares.

export const S = {
  view: "loading", // loading | start | work
  boot: null, // which run of the Fumi server this page came from
  session: null,
  openError: null,
  opening: false,
  picking: false, // the Mac file window is open
  ws: null,
  opId: null, // the endpoint shown, when no flow is
  flowId: null, // the flow shown
  tab: "body",
  respTab: "body",
  filter: "",
  collapsed: {}, // tag or "tag/prefix" -> folded. Prefix groups start folded
  drafts: {}, // opId -> { params: {name: value}, headers: [[k, v]], body: string, captures: [[name, path]] }
  response: null, // { opId, ...result } for the open endpoint
  sending: false,
  waiting: null, // what Fumi is waiting on before it can send, while it sends
  runs: {}, // flowId -> the last run's result
  running: false,
  runStep: 0, // which step's response the flow view shows
  editing: null, // { flowId, index, previous } while a flow step is open in the request editor
  drawerOpen: false,
  fresh: new Set(), // op ids the last reload added
  branchLoaded: null, // branch whose UI state is in S.drafts
};

export const READS = ["GET", "HEAD", "OPTIONS"];

export const ops = () => (S.ws ? S.ws.ops : []);
export const op = (id = S.opId) => ops().find((o) => o.id === id);
export const flows = () => (S.ws ? S.ws.flows : []);
export const flow = (id = S.flowId) => flows().find((f) => f.id === id);
export const curEnv = () => S.ws?.envs.find((e) => e.name === S.ws.env);

const BROWSERS = { brave: "Brave", chrome: "Chrome", arc: "Arc", edge: "Edge" };
export const browserLabel = (b) => BROWSERS[b] || b;

// [header name, what fills it] for the open environment or null when it signs nothing.
export function authHint(env) {
  const a = env?.auth || { type: "none" };
  if (a.type === "browser") return ["Cookie", `your ${browserLabel(a.browser)} session${a.signed_in_at ? ` from ${a.signed_in_at}` : ""}, read at send time`];
  if (a.type === "api_key") return [a.header || "X-API-Key", env.secrets.includes("api_key") ? "saved key ••••" : "no key saved yet"];
  return null;
}
