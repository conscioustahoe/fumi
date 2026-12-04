// Modals: the ⌘K palette, typing a protected environment's name, adding to a flow and naming one.
import { ops } from "../state.js";
import { $, esc } from "../util.js";
import { matches } from "./sidebar.js";

function show(html) {
  $("#overlay").innerHTML = html;
  $("#overlay").classList.add("on");
}

export function closeOverlay() {
  $("#overlay").classList.remove("on");
  $("#overlay").innerHTML = "";
}

export function openPalette(onPick) {
  show(`<div class="modal palette"><input id="pal-in" placeholder="jump to…" autocomplete="off"><div class="list" id="pal-list"></div></div>`);
  const input = $("#pal-in");
  let sel = 0;
  let items = [];
  const draw = () => {
    items = ops().filter((o) => matches(o, input.value.toLowerCase()));
    sel = Math.min(sel, Math.max(items.length - 1, 0));
    $("#pal-list").innerHTML = items.map((o, n) => `<div class="item ${n === sel ? "on" : ""}" data-act="op" data-op="${esc(o.id)}"><span class="m ${esc(o.method)}">${esc(o.method)}</span><span>${esc(o.summary)}</span><span class="op mono">${esc(o.path)}</span></div>`).join("");
  };
  input.addEventListener("input", () => { sel = 0; draw(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { sel = Math.min(sel + 1, items.length - 1); draw(); e.preventDefault(); }
    if (e.key === "ArrowUp") { sel = Math.max(sel - 1, 0); draw(); e.preventDefault(); }
    if (e.key === "Enter" && items[sel]) onPick(items[sel].id);
  });
  draw();
  input.focus();
}

// Calls onConfirm only after the user types the environment's name. titleHTML is already escaped.
export function confirmProtected(titleHTML, detail, env, onConfirm) {
  show(`<div class="modal danger"><div class="mh">${titleHTML} on ${esc(env.name)}</div>
    <div class="mb"><p class="quiet">${esc(detail)}</p><p class="quiet">type <b>${esc(env.name)}</b> to send</p><input class="big" id="confirm-in" autocomplete="off" spellcheck="false"></div>
    <div class="mf"><button class="link" data-act="close">cancel</button><button class="btn primary" id="confirm-go" disabled>send</button></div></div>`);
  const input = $("#confirm-in");
  const go = $("#confirm-go");
  input.focus();
  input.addEventListener("input", () => (go.disabled = input.value !== env.name));
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !go.disabled) go.click(); });
  go.addEventListener("click", () => { closeOverlay(); onConfirm(env.name); });
}

// Asks for a name. onDone gets the trimmed text.
export function askName(title, value, onDone) {
  show(`<div class="modal"><div class="mh">${esc(title)}</div>
    <div class="mb"><input class="big" id="name-in" value="${esc(value)}" autocomplete="off" spellcheck="false"></div>
    <div class="mf"><button class="link" data-act="close">cancel</button><button class="btn primary" id="name-go">save</button></div></div>`);
  const input = $("#name-in");
  const go = () => { if (input.value.trim()) { closeOverlay(); onDone(input.value.trim()); } };
  input.focus();
  input.select();
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
  $("#name-go").addEventListener("click", go);
}

// Lists the flows to add a step to, plus a new one. onPick gets a flow id, or null with a name for a new flow.
export function chooseFlow(list, onPick) {
  show(`<div class="modal palette"><div class="mh">add to flow</div><div class="list">
    ${list.filter((f) => !f.error).map((f) => `<div class="item" data-pick="${esc(f.id)}"><span>${esc(f.name)}</span><span class="op quiet">${f.steps.length} steps</span></div>`).join("")}
    </div><div class="mb row"><input class="line" id="new-flow" placeholder="new flow name" autocomplete="off"><button class="btn primary" id="new-go">new flow</button></div></div>`);
  $("#overlay").querySelectorAll("[data-pick]").forEach((el) => el.addEventListener("click", () => { closeOverlay(); onPick(el.dataset.pick); }));
  const input = $("#new-flow");
  const create = () => { if (input.value.trim()) { closeOverlay(); onPick(null, input.value.trim()); } };
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") create(); });
  $("#new-go").addEventListener("click", create);
  input.focus();
}
