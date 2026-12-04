// The main area for a flow: its steps on the left and the selected step's last response on the right.
import { valueHTML } from "../request.js";
import { S, flow, op } from "../state.js";
import { $, esc } from "../util.js";
import { resultHTML } from "./response.js";

export function renderFlow() {
  const f = flow();
  if (!f) { $("#main").innerHTML = `<div class="empty">pick a flow</div>`; return; }
  const run = S.runs[f.id];
  $("#main").innerHTML = `
    <div class="split">
      <div class="pane">
        <div class="pane-h">
          <div class="title-row"><h2>${esc(f.name)}</h2><span class="sub mono">fumi/flows/${esc(f.id)}.json</span>
            <button class="link" data-act="rename-flow">rename</button><button class="link" data-act="delete-flow">delete</button></div>
          <div class="urlbar"><div class="urlbox"><span class="quiet">${f.steps.length} step${f.steps.length === 1 ? "" : "s"} on ${esc(S.ws.env)}</span></div>
            <button class="btn primary" data-act="run-flow" ${S.running || !f.steps.length || f.error ? "disabled" : ""}>${S.running ? "running…" : "run"}</button></div>
        </div>
        ${f.error ? `<div class="issue err">${esc(f.error)}</div>` : ""}
        ${run?.error ? `<div class="issue err">${esc(run.error)}</div>` : ""}
        <div class="tab-body steps">${f.steps.map((s, i) => stepHTML(s, i, f, run)).join("") || '<div class="empty">no steps yet</div>'}</div>
      </div>
      <div class="pane">${runPaneHTML(f, run)}</div>
    </div>`;
}

function stepHTML(step, i, f, run) {
  const o = op(step.op);
  const res = run?.steps.find((r) => r.index === i);
  const mark = !res ? "" : res.ok ? `<span class="status s2">${res.result.status}</span>` : `<span class="bad" title="${esc(res.why)}">✕</span>`;
  const caps = Object.keys(step.captures || {}).map((n) => `<span class="chip">→ ${esc(n)}</span>`).join("");
  const params = Object.entries(step.params || {}).map(([k, v]) => `<span class="mono quiet">${esc(k)}=</span><span class="mono">${valueHTML(v)}</span>`).join(" ");
  return `<div class="step ${res && S.runStep === i ? "sel" : ""} ${o ? "" : "gone"}" ${res ? `data-act="pick-step" data-step="${i}"` : ""}>
    <div class="step-h"><span class="num">${i + 1}</span><span class="m ${esc(o?.method || "")}">${esc(o?.method || "?")}</span>
      <span class="name">${esc(o?.summary || `${step.op} isn't in the spec`)}</span><span class="spacer"></span>${mark}</div>
    <div class="step-b">${params}${caps}
      <label class="expect" title="the status this step must answer with. Empty means any 2xx">expect <input data-expect="${i}" value="${esc(step.expect?.status || "")}" placeholder="2xx" inputmode="numeric"></label></div>
    <div class="step-tools">
      <button class="link" data-act="edit-step" data-step="${i}" ${o ? "" : "disabled"}>edit</button>
      <button class="link" data-act="move-step" data-step="${i}" data-by="-1" ${i ? "" : "disabled"}>↑</button>
      <button class="link" data-act="move-step" data-step="${i}" data-by="1" ${i < f.steps.length - 1 ? "" : "disabled"}>↓</button>
      <button class="link" data-act="remove-step" data-step="${i}">remove</button></div>
    ${res && !res.ok ? `<div class="issue err">${esc(res.why)}</div>` : ""}
  </div>`;
}

function runPaneHTML(f, run) {
  if (S.running) return `<div class="empty">running…</div>`;
  if (!run || !run.steps.length) return `<div class="empty">run the flow to see each step's response</div>`;
  const res = run.steps.find((r) => r.index === S.runStep) || run.steps[run.steps.length - 1];
  const caps = Object.entries(run.captured);
  const summary = `<div class="run-sum ${run.ok ? "ok" : "bad"}">${run.ok ? "passed" : `stopped at step ${run.steps.length}`} on ${esc(run.env)}
    ${caps.length ? `<div class="captured">${caps.map(([k, v]) => `<span class="chip" title="${esc(v)}">${esc(k)} = ${esc(v.length > 30 ? v.slice(0, 30) + "…" : v)}</span>`).join("")}</div>` : ""}</div>`;
  return `${summary}<div class="quiet small step-of">step ${res.index + 1}</div>${resultHTML(res.result, { clear: "clear-run" })}`;
}
