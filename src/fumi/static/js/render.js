// Drawing the whole page, or just the main area, from S.
import { syncVars } from "./request.js";
import { S, op } from "./state.js";
import { $ } from "./util.js";
import { renderDrawer } from "./views/drawer.js";
import { renderFlow } from "./views/flow.js";
import { renderBanner, renderHeader } from "./views/header.js";
import { renderMain as renderRequest } from "./views/request.js";
import { renderSidebar } from "./views/sidebar.js";
import { startHTML } from "./views/start.js";

export function renderMain() {
  if (S.flowId) return renderFlow();
  if (op()) syncVars(op()); // the endpoint is about to show: its fields follow the variables there are now
  renderRequest();
}

export function render() {
  document.body.dataset.view = S.view;
  if (S.view === "work") {
    renderHeader(); renderBanner(); renderSidebar(); renderMain(); renderDrawer();
    return;
  }
  document.body.classList.remove("protected");
  ["#header", "#banner", "#sidebar", "#drawer"].forEach((s) => ($(s).innerHTML = ""));
  $("#main").innerHTML = S.view === "start" ? startHTML() : `<div class="empty">…</div>`;
}

// Everything but the main area, which may hold an editor the user is typing in.
export function renderChrome() {
  renderHeader(); renderBanner(); renderSidebar(); renderDrawer();
}
