// Fumi UI entry point: routes DOM events to each module's handlers and starts the page.
// Views only render and never call the server. Modules own their actions and say which clicks and forms they handle.
import { api, events } from "./api.js";
import * as branch from "./branch.js";
import * as envs from "./envs.js";
import * as flowActions from "./flows.js";
import * as project from "./project.js";
import { render } from "./render.js";
import * as sending from "./sending.js";
import { S, op } from "./state.js";
import { $, esc } from "./util.js";
import { refreshValidity } from "./views/request.js";
import { closeOverlay, openPalette } from "./views/overlay.js";
import { foldAll, renderSidebar, toggleGroup } from "./views/sidebar.js";

const CLICKS = {
  ...project.clicks,
  ...sending.clicks,
  ...envs.clicks,
  ...flowActions.clicks,
  tag: (t) => { toggleGroup(t.dataset.tag); renderSidebar(); },
  "fold-all": () => { foldAll(); renderSidebar(); },
  close: () => closeOverlay(),
};

const FORMS = { ...project.forms, ...envs.forms };

document.addEventListener("click", (e) => {
  const t = e.target.closest("[data-act]");
  if (!t) { if (e.target.id === "overlay") closeOverlay(); return; }
  CLICKS[t.dataset.act]?.(t);
});

document.addEventListener("submit", (e) => {
  e.preventDefault();
  FORMS[e.target.dataset.form]?.(e.target);
});

document.addEventListener("change", (e) => {
  const t = e.target;
  if (t.dataset.act === "env") return envs.switchEnv(t.value);
  if (t.dataset.expect !== undefined) return flowActions.setExpect(+t.dataset.expect, t.value);
  if (t.name === "auth" && t.closest('form[data-form="env"]')) {
    t.form.querySelectorAll("[data-show]").forEach((el) => el.classList.toggle("hidden", el.dataset.show !== t.value));
  }
});

document.addEventListener("input", (e) => {
  const t = e.target;
  if (t.id === "filter") { S.filter = t.value; return renderSidebar(); }
  if (t.closest("#drawer") || !sending.onInput(t)) return;
  refreshValidity(op());
  branch.saveSoon();
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeOverlay();
  if (!(e.metaKey || e.ctrlKey) || S.view !== "work") return;
  if (e.key === "Enter") { e.preventDefault(); return S.flowId ? flowActions.runFlow() : sending.send(); }
  if (e.key === "k") { e.preventDefault(); openPalette(sending.pickOp); }
  if (e.key === "e") { e.preventDefault(); envs.cycleEnv(); }
});

window.addEventListener("beforeunload", () => branch.saveNow());

async function boot() {
  try {
    S.session = await api.session();
  } catch (e) {
    $("#main").innerHTML = `<div class="empty"><span class="bad">Can't reach fumi: ${esc(e.message)}</span></div>`;
    return;
  }
  S.boot = S.session.boot;
  events(project.onEvent);
  if (S.session.workspace) return project.enter(S.session.workspace);
  S.view = "start";
  render();
}

boot();
