// The drawer at the bottom: where the spec comes from, the environments, and the variables in play.
import { S, browserLabel, curEnv } from "../state.js";
import { $, esc } from "../util.js";

const host = (url) => url.replace(/^https?:\/\//, "");

export function renderDrawer() {
  const env = curEnv();
  $("#drawer").innerHTML = `
    <div class="drawer-h" data-act="drawer"><span>environment</span><span class="quiet">${esc(env.name)}${env.protected ? " · protected" : ""}</span><span class="spacer"></span><span class="quiet">${S.drawerOpen ? "−" : "+"}</span></div>
    ${S.drawerOpen ? `<div class="drawer-body envs">${listHTML(env)}${formHTML(env)}</div>` : ""}`;
}

function sourceHTML() {
  const src = S.ws.spec || { kind: "file", where: "" };
  const opt = (k, l) => `<option value="${k}" ${src.kind === k ? "selected" : ""}>${l}</option>`;
  return `<h4>spec</h4>
    <form data-form="source" class="row new-env"><select name="kind">${opt("file", "file in the project")}${opt("url", "from the service")}</select>
      <input class="line mono" name="where" value="${esc(src.where)}" placeholder="${src.kind === "url" ? "/openapi.json" : "openapi.json"}" spellcheck="false"><button class="link">use</button></form>
    <p class="quiet small">From the service, Fumi asks the selected environment with its sign-in.</p>`;
}

function capturedHTML() {
  const got = Object.entries(S.ws.captured);
  if (!got.length) return "";
  return `<h4 class="row-h">captured<button type="button" class="link" data-act="clear-captured">clear</button></h4>
    <table class="kv">${got.map(([k, v]) => `<tr><td>${esc(k)}</td><td title="${esc(v)}">${esc(v)}</td>
      <td><button type="button" class="link" data-act="forget-captured" data-name="${esc(k)}" title="remove ${esc(k)}">remove</button></td></tr>`).join("")}</table>`;
}

function listHTML(env) {
  return `<div class="drawer-col">
    ${sourceHTML()}
    <h4>environments</h4>
    ${S.ws.envs.map((e) => `<div class="env-row ${e.name === env.name ? "sel" : ""}" data-act="pick-env" data-env="${esc(e.name)}"><span>${esc(e.name)}</span><span class="quiet mono">${esc(host(e.base_url))}</span></div>`).join("")}
    <form data-form="new-env" class="row new-env"><input class="line" name="name" placeholder="name" spellcheck="false"><input class="line mono" name="base_url" placeholder="https://api.example.com" spellcheck="false"><button class="link">add</button></form>
    ${capturedHTML()}
  </div>`;
}

const valuesText = (values) => Object.entries(values || {}).map(([k, v]) => `${k} = ${v}`).join("\n");

function formHTML(env) {
  const a = env.auth || { type: "none" };
  const show = (type) => (a.type === type ? "" : "hidden");
  const opt = (value, label, current) => `<option value="${value}" ${current === value ? "selected" : ""}>${label}</option>`;
  return `<form class="drawer-col" data-form="env">
    <h4>${esc(env.name)} ${S.ws.envs.length > 1 ? `<button type="button" class="link" data-act="delete-env">delete</button>` : ""}</h4>
    <label class="field"><span>base url</span><input class="line mono" name="base_url" value="${esc(env.base_url)}" spellcheck="false"></label>
    <label class="field"><span>sign in with</span><select name="auth">
      ${opt("none", "nothing", a.type)}${opt("browser", "my browser session", a.type)}${opt("api_key", "an API key", a.type)}</select></label>
    <label class="field ${show("browser")}" data-show="browser"><span>browser</span><select name="browser">
      ${["brave", "chrome", "arc", "edge"].map((b) => opt(b, browserLabel(b), a.browser || "brave")).join("")}</select></label>
    <label class="field ${show("browser")}" data-show="browser"><span>signed in at</span><input class="line mono" name="signed_in_at" value="${esc(a.signed_in_at || "")}" placeholder="${esc(host(env.base_url).split("/")[0])}" spellcheck="false"></label>
    <label class="field ${show("browser")}" data-show="browser"><span>login path</span><input class="line mono" name="login_path" value="${esc(a.login_path || "")}" placeholder="/superuser/auth/oauth/login" spellcheck="false"></label>
    <label class="field ${show("api_key")}" data-show="api_key"><span>header</span><input class="line mono" name="header" value="${esc(a.header || "X-API-Key")}"></label>
    <label class="field ${show("api_key")}" data-show="api_key"><span>key</span><input class="line mono" type="password" name="api_key" autocomplete="off" placeholder="${env.secrets.includes("api_key") ? "saved · type to replace" : "paste the key"}"></label>
    <label class="field check"><input type="checkbox" name="protected" ${env.protected ? "checked" : ""}><span>protected: type the name before any write</span></label>
    <label class="field top"><span>values</span><textarea class="line mono" name="values" rows="3" placeholder="entity_id = ent_123" spellcheck="false">${esc(valuesText(env.values))}</textarea></label>
    <div class="actions left"><button class="btn primary">save</button></div>
    <p class="quiet small ${show("browser")}" data-show="browser">Sign in through your web app in that browser. Fumi reads its cookies for the site you signed in at when you send, and never saves them. When a session expires Fumi links to the login path.</p>
    <p class="quiet small">Shared with the team in fumi/project.json: base URL, how it signs in, protected. Only on this Mac: keys, browser and values.</p>
  </form>`;
}
