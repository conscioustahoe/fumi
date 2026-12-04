// The sidebar: flows first, then endpoints grouped by tag and, in a big tag, by path prefix.
import { groupKeys, groupOps } from "../groups.js";
import { S, flows, ops } from "../state.js";
import { $, esc } from "../util.js";

export const matches = (o, q) => !q || [o.summary, o.path, o.id, o.tag].some((x) => x.toLowerCase().includes(q));

const subFolded = (sub, q) => !q && S.collapsed[sub.key] !== false && !sub.ops.some((o) => o.id === S.opId);

export const allKeys = () => groupKeys(groupOps(ops()));
export const allFolded = () => groupOps(ops()).every((g) => S.collapsed[g.tag]);

export function renderSidebar() {
  const q = S.filter.toLowerCase();
  const groups = groupOps(ops().filter((o) => matches(o, q)));
  const shownFlows = flows().filter((f) => !q || f.name.toLowerCase().includes(q));
  const hadFocus = document.activeElement?.id === "filter";
  const fold = groups.length > 1 && !q ? `<button class="link fold" data-act="fold-all">${allFolded() ? "expand all" : "collapse all"}</button>` : "";
  $("#sidebar").innerHTML = `
    <div class="search"><input id="filter" placeholder="search  ⌘K" value="${esc(S.filter)}" autocomplete="off">${fold}</div>
    <div class="side-scroll">
      ${flowsHTML(shownFlows, q)}
      ${groups.map((g) => groupHTML(g, q)).join("")}
      ${groups.length ? "" : `<div class="quiet pad">${ops().length ? "no matches" : "no endpoints"}</div>`}
    </div>`;
  if (hadFocus) {
    const i = $("#filter");
    i.focus();
    i.setSelectionRange(i.value.length, i.value.length);
  }
}

function flowsHTML(list, q) {
  if (q && !list.length) return "";
  const rows = list.map((f) => `<div class="flow-row ${f.id === S.flowId ? "sel" : ""}" data-act="flow" data-flow="${esc(f.id)}">
    <span class="m ${f.error ? "DELETE" : ""}">${f.error ? "broken" : `${f.steps.length} step${f.steps.length === 1 ? "" : "s"}`}</span><span class="name">${esc(f.name)}</span></div>`).join("");
  return `<div class="tag-row">Flows</div>${rows || '<div class="quiet hint">Open an endpoint and use “add to flow”.</div>'}`;
}

const label = (s) => s[0].toUpperCase() + s.slice(1);

function opRow(o, indent = false) {
  return `<div class="op-row ${indent ? "in-sub" : ""} ${o.id === S.opId && !S.flowId ? "sel" : ""} ${o.deprecated ? "stale" : ""}" data-act="op" data-op="${esc(o.id)}" title="${esc(o.method)} ${esc(o.path)}">
    <span class="m ${esc(o.method)}">${esc(o.method)}</span><span class="name">${esc(o.summary)}</span></div>`;
}

function groupHTML(g, q) {
  const all = [...g.ops, ...g.subs.flatMap((s) => s.ops)];
  const fresh = all.some((o) => S.fresh.has(o.id));
  const head = `<div class="tag-row" data-act="tag" data-tag="${esc(g.tag)}">${esc(label(g.tag))}${fresh ? '<span class="new" title="New since the last read"></span>' : ""}</div>`;
  if (S.collapsed[g.tag] && !q) return head;
  const subs = g.subs.map((s) => {
    const folded = subFolded(s, q);
    const row = `<div class="sub-row" data-act="tag" data-tag="${esc(s.key)}"><span class="caret">${folded ? "▸" : "▾"}</span>${esc(s.name)}<span class="quiet">${s.ops.length}</span></div>`;
    return row + (folded ? "" : s.ops.map((o) => opRow(o, true)).join(""));
  }).join("");
  return head + subs + g.ops.map((o) => opRow(o)).join("");
}

// Folding: a tag starts open, a prefix group starts folded.
export function toggleGroup(key) {
  const isSub = key.includes("/") && groupOps(ops()).some((g) => g.subs.some((s) => s.key === key));
  const folded = isSub ? S.collapsed[key] !== false : !!S.collapsed[key];
  S.collapsed[key] = !folded;
}

export function foldAll() {
  const fold = !allFolded();
  S.collapsed = Object.fromEntries(allKeys().map((k) => [k, fold]));
}
