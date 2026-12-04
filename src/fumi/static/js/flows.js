// Flows: adding the open request as a step, editing and ordering steps, and running them.
import { api } from "./api.js";
import * as branch from "./branch.js";
import { render, renderMain } from "./render.js";
import { blocking, fromStep, toStep } from "./request.js";
import { READS, S, curEnv, flow, flows, op } from "./state.js";
import { esc, toast } from "./util.js";
import { askName, chooseFlow, closeOverlay, confirmProtected } from "./views/overlay.js";

async function save(f, changes) {
  try {
    S.ws = await api.saveFlow(f.id, { name: f.name, steps: f.steps, ...changes });
    render();
  } catch (e) { toast(e.message); }
}

export function pickFlow(id) {
  closeOverlay();
  leaveEditing();
  S.flowId = id;
  S.runStep = 0;
  render();
  branch.saveSoon();
}

function addToFlow() {
  const o = op();
  const last = S.response?.opId === o.id && S.response.status ? S.response.status : null;
  const step = toStep(o, last);
  chooseFlow(flows(), async (id, name) => {
    try {
      if (id) {
        const f = flow(id);
        S.ws = await api.saveFlow(id, { name: f.name, steps: [...f.steps, step] });
        toast(`added to ${f.name}`);
      } else {
        const made = await api.createFlow({ name, steps: [step] });
        S.ws = made.workspace;
        toast(`${name} created`);
      }
      render();
    } catch (e) { toast(e.message); }
  });
}

// ---- editing one step in the request editor ----

function editStep(i) {
  const f = flow();
  const step = f.steps[i];
  const o = op(step.op);
  S.editing = { flowId: f.id, index: i, previous: S.drafts[o.id] ? structuredClone(S.drafts[o.id]) : null };
  S.drafts[o.id] = fromStep(step);
  Object.assign(S, { flowId: null, opId: o.id, response: null, tab: o.body ? "body" : "params" });
  render();
}

// Stop editing a step: the endpoint gets its own draft back.
export function leaveEditing() {
  if (!S.editing) return;
  const { previous } = S.editing;
  if (previous) S.drafts[S.opId] = previous;
  else delete S.drafts[S.opId];
  S.editing = null;
}

function backToFlow() {
  const { flowId } = S.editing;
  leaveEditing();
  S.flowId = flowId;
}

async function saveStep() {
  if (blocking(op()).length) return;
  const f = flow(S.editing.flowId);
  const steps = [...f.steps];
  steps[S.editing.index] = { ...toStep(op()), ...(f.steps[S.editing.index].expect ? { expect: f.steps[S.editing.index].expect } : {}) };
  backToFlow();
  await save(f, { steps });
}

// ---- the flow view ----

function moveStep(i, by) {
  const f = flow();
  const steps = [...f.steps];
  [steps[i], steps[i + by]] = [steps[i + by], steps[i]];
  save(f, { steps });
}

function removeStep(i) {
  const f = flow();
  save(f, { steps: f.steps.filter((_, n) => n !== i) });
}

export function setExpect(i, value) {
  const f = flow();
  const status = parseInt(value, 10);
  const steps = f.steps.map((s, n) => {
    if (n !== i) return s;
    const { expect, ...rest } = s;
    return status ? { ...rest, expect: { status } } : rest;
  });
  save(f, { steps });
}

async function deleteFlow() {
  const f = flow();
  if (!confirm(`Delete the flow "${f.name}"? Its file in fumi/flows goes too.`)) return;
  try {
    S.ws = await api.deleteFlow(f.id);
    S.flowId = null;
    render();
  } catch (e) { toast(e.message); }
}

export async function runFlow(confirm) {
  const f = flow();
  if (!f || S.running) return;
  const env = curEnv();
  const writes = f.steps.some((s) => op(s.op) && !READS.includes(op(s.op).method));
  if (env.protected && writes && confirm !== env.name) {
    return confirmProtected(`run <b>${esc(f.name)}</b>`, `${f.steps.length} steps, some of them writes`, env, runFlow);
  }
  S.running = true;
  renderMain();
  try {
    S.runs[f.id] = await api.runFlow(f.id, env.name, confirm);
    const run = S.runs[f.id];
    S.runStep = run.steps.length ? run.steps[run.steps.length - 1].index : 0;
  } catch (e) {
    S.runs[f.id] = { ok: false, env: env.name, steps: [], captured: {}, error: e.message };
  }
  S.running = false;
  renderMain();
}

export const clicks = {
  flow: (t) => pickFlow(t.dataset.flow),
  "add-to-flow": () => addToFlow(),
  "edit-step": (t) => editStep(+t.dataset.step),
  "save-step": () => saveStep(),
  "cancel-step": () => { backToFlow(); render(); },
  "move-step": (t) => moveStep(+t.dataset.step, +t.dataset.by),
  "remove-step": (t) => removeStep(+t.dataset.step),
  "pick-step": (t) => { S.runStep = +t.dataset.step; renderMain(); },
  "rename-flow": () => askName("rename flow", flow().name, (name) => save(flow(), { name })),
  "delete-flow": () => deleteFlow(),
  "run-flow": () => runFlow(),
  "clear-run": () => { delete S.runs[S.flowId]; S.runStep = 0; renderMain(); },
};
