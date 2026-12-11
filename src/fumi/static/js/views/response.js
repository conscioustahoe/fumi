// A response: status line then body as a foldable JSON tree plus headers and cookies.
// The request view shows the open endpoint's last response. The flow view shows a step's.
import { S } from "../state.js";
import { esc, fmtSize } from "../util.js";

const TABS = [["body", "body"], ["headers", "headers"], ["cookies", "cookies"]];

export function responseHTML(o) {
  if (S.sending) return `<div class="empty">${esc(S.waiting || "sending…")}</div>`;
  const r = S.response && S.response.opId === o.id ? S.response : null;
  return r ? resultHTML(r, { capturable: true, clear: "clear-response" }) : `<div class="empty">⌘↵ to send</div>`;
}

// capturable: values in the body can be clicked to save them as variables.
// clear: the action of a button that takes this result off the screen.
export function resultHTML(r, { capturable = false, clear = null } = {}) {
  const clearBtn = clear ? `<button class="link" data-act="${clear}">clear</button>` : "";
  if (r.error) return `<div class="empty"><span class="bad">${esc(r.error)}</span>${errorHelp(r)}${clearBtn ? `<p>${clearBtn}</p>` : ""}</div>`;
  return `<div class="pane-h"><div class="resp-meta">
      <span class="status s${String(r.status)[0]}">${r.status}</span><span class="quiet">${esc(r.reason)}</span>
      <span class="quiet">${r.ms} ms · ${fmtSize(r.size)}${r.truncated ? " · truncated" : ""}</span>
      <span class="spacer"></span>${sentWith(r)}${clearBtn}
    </div>${refusedHTML(r)}${capturedHTML(r)}</div>
    <div class="tabs">${TABS.map(([k, l]) => `<button class="tab ${S.respTab === k ? "on" : ""}" data-act="rtab" data-tab="${k}">${l}</button>`).join("")}</div>
    <div class="tab-body">${capturable && S.respTab === "body" && r.json != null ? '<p class="quiet small">click a value to capture it</p>' : ""}${tabHTML(r, capturable)}</div>`;
}

function errorHelp(r) {
  if (r.auth_error) return `<p><button class="link" data-act="drawer-open">environment settings</button></p>`;
  if (r.missing) return `<p class="quiet">Capture it from an earlier response, or set it under values in the <button class="link" data-act="drawer-open">environment</button>.</p>`;
  return "";
}

function refusedHTML(r) {
  if (!r.session_refused) return "";
  const { message, login_url: url } = r.session_refused;
  const where = url ? `<a href="${esc(url)}" target="_blank" rel="noopener">Sign in again</a>` : "Sign in again in your browser";
  return `<div class="issue err">${esc(message)} ${where}.</div>`;
}

function capturedHTML(r) {
  const got = Object.entries(r.captured || {});
  const errs = r.capture_errors || [];
  if (!got.length && !errs.length) return "";
  return `<div class="captured">${got.map(([k, v]) => `<span class="chip" title="${esc(v)}">${esc(k)} = ${esc(v.length > 40 ? v.slice(0, 40) + "…" : v)}</span>`).join("")}
    ${errs.map((e) => `<div class="issue warn">${esc(e)}</div>`).join("")}</div>`;
}

function sentWith(r) {
  const a = r.auth;
  const title = a ? `${a.kind === "cookies" ? "cookies" : "key"} from ${a.from}: ${a.names.join(", ")}` : "no credentials sent";
  const label = a ? ` · ${a.kind === "cookies" ? a.from.split(" ")[0] + " session" + (a.renewed ? ", renewed" : "") : "api key"}` : "";
  return `<span class="quiet" title="${esc(title)}">${esc(r.env || "")}${esc(label)}</span>`;
}

function cookiesHTML(r) {
  const a = r.auth?.kind === "cookies" ? r.auth : null;
  const from = a ? `from ${a.from} for ${a.site}${a.renewed ? ", session renewed" : ""}${a.expired ? ", session expired" : ""}` : "";
  const sent = a ? `<table class="kv">${a.names.map((n) => `<tr><td>${esc(n)}</td><td class="plain">${esc(from)}</td></tr>`).join("")}</table>`
    : `<div class="empty">none</div>`;
  const got = r.cookies.length ? `<table class="kv">${r.cookies.map((c) => `<tr><td>${esc(c.name)}</td><td class="plain">${esc(c.domain)}${esc(c.path)} · ${esc(c.expires)}</td></tr>`).join("")}</table>`
    : `<div class="empty">none</div>`;
  return `<p class="quiet small">sent</p>${sent}<p class="quiet small">set by the response</p>${got}`;
}

function tabHTML(r, capturable) {
  if (S.respTab === "headers") return `<table class="kv">${r.headers.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join("")}</table>`;
  if (S.respTab === "cookies") return cookiesHTML(r);
  if (r.json !== null && r.json !== undefined) return `<div class="json ${capturable ? "capturable" : ""}">${jsonTree(r.json, null, true, [], capturable)}</div>`;
  return r.text ? `<pre class="raw">${esc(r.text)}</pre>` : `<div class="empty">empty body</div>`;
}

// path is the list of keys to v, the same path a capture uses: data.0.id
function jsonTree(v, key, last, path, capturable) {
  const k = key === null || typeof key === "number" ? "" : `<span class="k">"${esc(key)}"</span>: `;
  const comma = last ? "" : ",";
  if (v && typeof v === "object") {
    const arr = Array.isArray(v);
    const entries = arr ? v.map((x, i) => [i, x]) : Object.entries(v);
    const [open, close] = arr ? ["[", "]"] : ["{", "}"];
    if (!entries.length) return `<div class="line">${k}${open}${close}${comma}</div>`;
    const kids = entries.map(([ck, cv], i) => jsonTree(cv, ck, i === entries.length - 1, [...path, ck], capturable)).join("");
    return `<div class="node"><span class="caret" data-act="toggle">▾</span>${k}${open}<span class="ellipsis"> … ${entries.length} ${arr ? "items" : "keys"} ${close}${comma}</span><div class="children">${kids}</div><span class="close">${close}${comma}</span></div>`;
  }
  const cls = typeof v === "string" ? "s" : typeof v === "number" ? "n" : "b";
  const shown = typeof v === "string" ? `"${esc(v)}"` : esc(JSON.stringify(v));
  const text = typeof v === "string" ? v : JSON.stringify(v);
  const act = capturable && path.length ? ` data-act="capture-leaf" data-path="${esc(path.join("."))}" data-value="${esc(text)}" title="capture ${esc(path.join("."))}"` : "";
  return `<div class="line">${k}<span class="leaf ${cls}"${act}>${shown}</span>${comma}</div>`;
}
