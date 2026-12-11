// Opening and closing a project, and keeping every open tab on the same one.
import { api } from "./api.js";
import * as branch from "./branch.js";
import { render, renderChrome, renderMain } from "./render.js";
import { syncVars } from "./request.js";
import { S, flow, op, ops } from "./state.js";
import { toast } from "./util.js";
import { refreshValidity } from "./views/request.js";

export async function openProject(path) {
  S.opening = true; S.openError = null; render();
  try {
    await enter(await api.open(path));
  } catch (e) {
    S.openError = e.message;
  }
  S.opening = false;
  render();
}

// No path typed: ask the server to show the Mac file window, then open what was chosen.
export async function chooseProject() {
  S.picking = true; S.openError = null; render();
  let path = null;
  try {
    path = (await api.pick()).path;
  } catch (e) {
    S.openError = e.message;
  }
  S.picking = false;
  if (path) return openProject(path);
  render();
}

const isOpen = (ws) => S.view === "work" && S.ws?.folder === ws.folder && S.branchLoaded === ws.branch;

export async function enter(ws) {
  if (isOpen(ws)) { S.ws = ws; return render(); } // this tab already shows it, e.g. the open event came first
  Object.assign(S, { ws, view: "work", opId: null, flowId: null, response: null, fresh: new Set(), runs: {}, editing: null });
  await branch.load(ws.branch);
  render();
}

async function toStart() {
  Object.assign(S, { ws: null, branchLoaded: null, openError: null, editing: null, view: "start" });
  S.session = await api.session();
  render();
}

export async function closeProject() {
  await branch.saveNow();
  await api.close();
  await toStart();
}

// A reload from disk or the service. On a branch switch the old branch's UI state is saved and the new one's restored.
async function onSpec(e) {
  const next = e.workspace;
  const switched = S.branchLoaded && next.branch !== S.branchLoaded;
  if (switched) await branch.saveNow();
  S.ws = next;
  if (e.diff) S.fresh = new Set(e.diff.added.map((a) => a.id));
  if (switched) await branch.load(next.branch);
  else if (S.opId && !op(S.opId)) S.opId = null;
  if (S.flowId && !flow(S.flowId)) S.flowId = null;
  if (!S.opId && !S.flowId && ops().length) S.opId = ops()[0].id;
  render();
  const d = e.diff;
  if (next.error) toast(`couldn't read the spec${next.git ? ` on ${next.branch}` : ""}`);
  else if (d && (d.added.length || d.removed.length)) {
    const counts = [d.added.length && `+${d.added.length}`, d.removed.length && `−${d.removed.length}`].filter(Boolean).join(" ");
    toast(`${next.git ? next.branch + " · " : ""}${counts} endpoints`);
  } else if (switched) toast(next.branch);
}

// Anything else about the project changed: environments, flows, captured values. Keep the editor as it is.
function onWorkspace(ws) {
  S.ws = ws;
  if (S.flowId && !flow(S.flowId)) S.flowId = null;
  renderChrome();
  if (S.flowId || (op() && syncVars(op()))) renderMain(); // a variable came or went: a field on screen may follow it
  else if (op()) refreshValidity(op());
}

export function onEvent(e) {
  if (e.type === "hello") {
    if (S.boot && e.boot !== S.boot) location.reload(); // Fumi restarted, maybe with new page code
    S.boot = e.boot;
    return;
  }
  if (e.type === "waiting") { S.waiting = e.message; return S.sending ? renderMain() : null; }
  if (e.type === "open") return enter(e.workspace);
  if (e.type === "close") return S.view === "work" ? toStart() : null;
  if (S.view !== "work" || e.workspace?.folder !== S.ws?.folder) return;
  if (e.type === "spec") return onSpec(e);
  if (e.type === "workspace") return onWorkspace(e.workspace);
}

export const clicks = {
  "open-recent": (t) => openProject(t.dataset.path),
  "clear-recent": async () => {
    try { S.session.recent = (await api.clearRecent()).recent; render(); } catch (e) { toast(e.message); }
  },
  "close-project": () => closeProject(),
  reload: () => api.reload().catch((err) => toast(err.message)),
};

export const forms = {
  open: (f) => { const path = f.path.value.trim(); return path ? openProject(path) : chooseProject(); },
};
