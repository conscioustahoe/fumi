// Picking an endpoint, editing its request and sending it.
import { api } from "./api.js";
import * as branch from "./branch.js";
import { leaveEditing } from "./flows.js";
import { render, renderMain } from "./render.js";
import { blocking, draft, isVarName, toSend, urlPath } from "./request.js";
import { READS, S, curEnv, op, ops } from "./state.js";
import { esc, toast } from "./util.js";
import { askName, closeOverlay, confirmProtected } from "./views/overlay.js";

export function pickOp(id) {
  closeOverlay();
  leaveEditing();
  S.flowId = null;
  S.opId = id;
  S.tab = op().body ? "body" : "params";
  if (S.response?.opId !== id) S.response = null;
  render();
  branch.saveSoon();
}

export async function send(confirm) {
  const o = op();
  if (!o || S.flowId || S.sending || blocking(o).length) return;
  const env = curEnv();
  if (env.protected && !READS.includes(o.method) && confirm !== env.name) {
    return confirmProtected(`<span class="m ${esc(o.method)}">${esc(o.method)}</span> ${esc(o.summary)}`, env.base_url + urlPath(o), env, send);
  }
  S.sending = true;
  renderMain();
  try {
    S.response = { opId: o.id, ...(await api.send({ env: env.name, confirm, ...toSend(o) })) };
  } catch (e) {
    S.response = { opId: o.id, error: e.message };
  }
  S.sending = false;
  S.waiting = null;
  renderMain();
  branch.saveSoon();
}

// A name for the value at path: the key itself, or for an id the name the spec gives it.
// data.id from /api/payees/{payee_id}/payment-methods is payment_method_id, the name later paths use,
// so fields with that name fill in by themselves.
function suggestName(o, path) {
  const keys = path.split(".");
  const key = keys[keys.length - 1];
  if (key !== "id") return isVarName(key) ? key : "value";
  const parent = keys.slice(0, -1).reverse().find((k) => !/^\d+$/.test(k) && !["data", "result", "results", "items"].includes(k));
  if (parent) return `${singular(snake(parent))}_id`;
  return idParam(o.path) || `${singular(snake(o.path.split("/").filter((s) => s && !s.startsWith("{")).pop() || "item"))}_id`;
}

const snake = (text) => text.replace(/([a-z\d])([A-Z])/g, "$1_$2").replace(/\W+/g, "_").toLowerCase();
const singular = (word) => word.replace(/ies$/, "y").replace(/(?<![su])s$/, "");
const isParam = (part) => /^\{\w+\}$/.test(part);

// The id parameter of the resource a path returns. Its last fixed segment names it, unless that is an
// action on a collection: /payment-methods/pay-to-bank and /payment-methods/default answer with payment methods.
// A plural segment is a collection of its own, so the search stops there.
function idParam(path) {
  const parts = path.split("/").filter(Boolean);
  let i = parts.length - 1;
  while (i >= 0 && isParam(parts[i])) i--;
  for (; i >= 0 && !isParam(parts[i]); i--) {
    const name = paramAfter(parts[i]);
    if (name) return name;
    if (singular(snake(parts[i])) !== snake(parts[i])) return null;
  }
  return null;
}

// The path parameter that follows segment in any endpoint, like payee_id in /api/payees/{payee_id}.
function paramAfter(segment) {
  for (const { path } of ops()) {
    const parts = path.split("/");
    const i = parts.indexOf(segment);
    if (i >= 0 && isParam(parts[i + 1] || "")) return parts[i + 1].slice(1, -1);
  }
  return null;
}

// Clicking a value in the response: capture it on this request from now on, and set it right away.
function captureLeaf(t) {
  const o = op();
  const { path, value } = t.dataset;
  askName(`capture ${path} as`, suggestName(o, path), async (name) => {
    const d = draft(o);
    d.captures = [...d.captures.filter(([n]) => n !== name), [name, path]];
    try {
      S.ws = await api.setCaptured(name, value);
      toast(`{{${name}}} = ${value.length > 30 ? value.slice(0, 30) + "…" : value}`);
    } catch (e) { toast(e.message); }
    S.tab = "capture";
    render();
    branch.saveSoon();
  });
}

export const clicks = {
  "capture-leaf": (t) => captureLeaf(t),
  op: (t) => pickOp(t.dataset.op),
  send: () => send(),
  "clear-response": () => { S.response = null; renderMain(); branch.saveSoon(); },
  tab: (t) => { S.tab = t.dataset.tab; renderMain(); branch.saveSoon(); },
  rtab: (t) => { S.respTab = t.dataset.tab; renderMain(); },
  toggle: (t) => t.parentElement.classList.toggle("collapsed"),
  "add-header": () => { draft(op()).headers.push(["", ""]); renderMain(); },
  "add-capture": () => { draft(op()).captures.push(["", ""]); renderMain(); },
  "remove-row": (t) => { draft(op())[t.dataset.list].splice(+t.dataset.i, 1); renderMain(); branch.saveSoon(); },
};

// Typing in the request editor. Returns true when the input was one of its fields.
export function onInput(t) {
  const o = op();
  if (!o || S.flowId) return false;
  const d = draft(o);
  if (t.dataset.param !== undefined) d.params[t.dataset.param] = t.value;
  else if (t.dataset.hk !== undefined) d.headers[+t.dataset.hk][0] = t.value;
  else if (t.dataset.hv !== undefined) d.headers[+t.dataset.hv][1] = t.value;
  else if (t.dataset.ck !== undefined) d.captures[+t.dataset.ck][0] = t.value;
  else if (t.dataset.cv !== undefined) d.captures[+t.dataset.cv][1] = t.value;
  else return false;
  return true;
}
