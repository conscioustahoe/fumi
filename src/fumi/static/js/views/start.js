// The screen before a project is open: choose a folder, paste its path or pick a recent one.
import { S } from "../state.js";
import { esc } from "../util.js";

const label = () => (S.picking ? "choosing…" : S.opening ? "opening…" : "open");

export function startHTML() {
  const recent = (S.session?.recent || []).slice(0, 6);
  return `<div class="start">
    <div class="start-logo">fumi</div>
    <p class="quiet">Open a project folder to see its API and flows.</p>
    <form class="open-path" data-form="open"><input name="path" placeholder="click open to choose a folder, or paste its path" autocomplete="off" spellcheck="false"><button class="btn primary" ${S.opening || S.picking ? "disabled" : ""}>${label()}</button></form>
    ${S.openError ? `<div class="issue err">${esc(S.openError)}</div>` : ""}
    ${recent.length ? `<h4 class="row-h">recent<button class="link" data-act="clear-recent">clear</button></h4>${recent.map((r) => `<div class="repo-row" data-act="open-recent" data-path="${esc(r.path)}"><span>${esc(r.name)}</span><span class="quiet mono">${esc(r.path)}</span></div>`).join("")}` : ""}
  </div>`;
}
