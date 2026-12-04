// The request being edited: its draft, what blocks sending it and the URL it will hit.
// A flow step is a draft with an endpoint, so steps are made from drafts and opened as drafts here.
import { S, curEnv } from "./state.js";
import { esc } from "./util.js";

const VAR = /\{\{\s*([A-Za-z_][\w.-]*)\s*\}\}/g;
export const isVarName = (text) => /^[A-Za-z_][\w.-]*$/.test(text);

export function draft(o) {
  if (!S.drafts[o.id]) {
    const params = {};
    o.params.forEach((p) => { if (p.example !== null && p.example !== undefined && p.in !== "path") params[p.name] = String(p.example); });
    S.drafts[o.id] = {
      params,
      headers: [],
      body: o.body ? (o.body.example === null ? "" : JSON.stringify(o.body.example, null, 2)) : "",
      captures: [],
    };
  }
  S.drafts[o.id].captures ||= []; // drafts saved by an older Fumi had none
  return S.drafts[o.id];
}

// Values a {{name}} can take right now: the environment's own, then what earlier sends captured.
export const knownVars = () => ({ ...(curEnv()?.values || {}), ...(S.ws?.captured || {}) });
export const varsIn = (text) => [...String(text || "").matchAll(VAR)].map((m) => m[1]);

// Fields named like a known variable follow it: an empty one gets {{name}}, and one Fumi filled goes
// empty again once the variable is gone. A field is filled at most once while the variable lasts,
// so a value the user clears or changes stays as they left it.
export function syncVars(o) {
  const d = draft(o);
  const known = knownVars();
  d.filled ||= {};
  let changed = false;
  // The new value for a field called name at key, or undefined to leave it.
  const next = (key, name, value) => {
    if (!(name in known)) {
      if (d.filled[key] && value === `{{${name}}}`) { delete d.filled[key]; return ""; }
      if (d.filled[key]) delete d.filled[key]; // changed by hand: fill again when the variable comes back
      return undefined;
    }
    if (String(value || "").trim() || d.filled[key]) return undefined;
    d.filled[key] = true;
    return `{{${name}}}`;
  };
  o.params.forEach((p) => {
    const v = next(`param:${p.name}`, p.name, d.params[p.name]);
    if (v !== undefined) { d.params[p.name] = v; changed = true; }
  });
  if (o.body && d.body.trim()) {
    let body;
    try { body = JSON.parse(d.body); } catch { return changed; } // a bare {{variable}} or a typo: leave the text alone
    let bodyChanged = false;
    const walk = (node, at) => {
      if (!node || typeof node !== "object") return;
      Object.entries(node).forEach(([k, val]) => {
        const v = typeof val === "string" && !Array.isArray(node) ? next(`body:${at}${k}`, k, val) : undefined;
        if (v !== undefined) { node[k] = v; bodyChanged = true; } else walk(val, `${at}${k}.`);
      });
    };
    walk(body, "");
    if (bodyChanged) { d.body = JSON.stringify(body, null, 2); changed = true; }
  }
  return changed;
}

// Errors block the send. Warnings only point things out.
export function problems(o) {
  const d = draft(o);
  const out = [];
  o.params.filter((p) => p.required && !(d.params[p.name] || "").trim())
    .forEach((p) => out.push({ level: "err", msg: `${p.in} parameter "${p.name}" is required` }));
  const known = knownVars();
  const texts = [...Object.values(d.params), ...d.headers.flat(), o.body ? d.body : ""];
  [...new Set(texts.flatMap(varsIn))].filter((n) => !(n in known))
    .forEach((n) => out.push({ level: "warn", msg: `No value for {{${n}}} yet. Capture it or set it on the environment` }));
  d.captures.filter(([n, p]) => n.trim() && !p.trim())
    .forEach(([n]) => out.push({ level: "err", msg: `Capture "${n}" needs a path in the response` }));
  if (!o.body) return out;
  const text = d.body.trim();
  if (!text) {
    if (o.body.required) out.push({ level: "err", msg: "Body is required" });
    return out;
  }
  let parsed;
  try { parsed = JSON.parse(text.replace(VAR, "0")); } catch (e) { out.push({ level: "err", msg: `Body is not valid JSON: ${e.message}` }); }
  if (parsed && typeof parsed === "object" && !Array.isArray(parsed) && o.body.media.includes("json")) {
    Object.entries(o.body.fields).filter(([k, f]) => f.required && !(k in parsed))
      .forEach(([k]) => out.push({ level: "err", msg: `Missing required field "${k}"` }));
    if (!o.body.open) {
      Object.keys(parsed).filter((k) => !(k in o.body.fields))
        .forEach((k) => out.push({ level: "warn", msg: `Unknown field "${k}" (not in the spec)`, field: k }));
    }
  }
  return out;
}

export const blocking = (o) => problems(o).filter((p) => p.level === "err");

// The URL as text, for the confirmation dialog. Variables stay as {{name}}.
export function urlPath(o) {
  const d = draft(o);
  return o.path.replace(/\{(\w+)\}/g, (m, name) => (d.params[name] || "").trim() || m);
}

// A value with each {{variable}} marked: known ones show their value on hover, unknown ones are red.
export function valueHTML(v) {
  const known = knownVars();
  return esc(v).replace(VAR, (m, n) =>
    `<span class="var ${n in known ? "" : "unres"}" title="${n in known ? `${esc(n)} = ${esc(known[n])}` : `no value for ${esc(n)} yet`}">${m}</span>`);
}

export function urlHTML(o) {
  const d = draft(o);
  const path = esc(o.path).replace(/\{(\w+)\}/g, (m, name) => {
    const v = (d.params[name] || "").trim();
    return v
      ? `<span class="var" title="path parameter ${esc(name)}">${valueHTML(v)}</span>`
      : `<span class="var unres" title="fill in ${esc(name)} in params">{${esc(name)}}</span>`;
  });
  const query = o.params.filter((p) => p.in === "query" && (d.params[p.name] || "") !== "");
  const qs = query.length ? "?" + query.map((p) => `${esc(p.name)}=${valueHTML(d.params[p.name])}`).join("&amp;") : "";
  return `<span class="quiet">${esc(S.ws.base_url)}</span>${path}${qs}`;
}

const capturesOf = (d) => Object.fromEntries(d.captures.filter(([n, p]) => n.trim() && p.trim()).map(([n, p]) => [n.trim(), p.trim()]));

// What the server needs to send this request. It builds the URL and fills the variables.
export function toSend(o) {
  const d = draft(o);
  return {
    op: o.id,
    params: Object.fromEntries(Object.entries(d.params).filter(([, v]) => v !== "")),
    headers: d.headers.filter(([k]) => k.trim()),
    body: o.body ? d.body : null,
    captures: capturesOf(d),
  };
}

// A flow step from what is filled in for o. expect is the status the last send got, when there was one.
export function toStep(o, expect) {
  const { op, params, headers, body, captures } = toSend(o);
  return { op, params, headers, ...(body ? { body } : {}), captures, ...(expect ? { expect: { status: expect } } : {}) };
}

// The draft a step opens as in the request editor.
export function fromStep(step) {
  const body = step.body === undefined ? "" : typeof step.body === "string" ? step.body : JSON.stringify(step.body, null, 2);
  return { params: { ...step.params }, headers: step.headers.map((h) => [...h]), body, captures: Object.entries(step.captures || {}) };
}
