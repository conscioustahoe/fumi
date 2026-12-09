// The drawer's actions: where the spec comes from, environments and their values, captured variables.
import { api } from "./api.js";
import { render } from "./render.js";
import { S, curEnv } from "./state.js";
import { toast } from "./util.js";
import { renderDrawer } from "./views/drawer.js";

export async function switchEnv(name) {
  if (!S.ws || name === S.ws.env) return;
  try { S.ws = await api.setActiveEnv(name); render(); toast(name); } catch (e) { toast(e.message); }
}

export function cycleEnv() {
  const names = S.ws.envs.map((x) => x.name);
  switchEnv(names[(names.indexOf(S.ws.env) + 1) % names.length]);
}

// "name = value" per line. Blank lines and lines without "=" are skipped.
function parseValues(text) {
  return Object.fromEntries(text.split("\n").map((l) => l.split(/=(.*)/s)).filter((p) => p.length > 1 && p[0].trim())
    .map(([k, v]) => [k.trim(), v.trim()]));
}

const sharedAuth = (a) => ({ type: a.type, header: a.header || "X-API-Key", login_path: a.login_path || "", signed_in_at: a.signed_in_at || "" });

async function saveEnv(f) {
  const env = curEnv();
  const auth = { type: f.auth.value, header: f.header.value.trim() || "X-API-Key", login_path: f.login_path.value.trim(), signed_in_at: f.signed_in_at.value.trim() };
  const body = { base_url: f.base_url.value.trim(), protected: f.protected.checked, auth, browser: f.browser.value, values: parseValues(f.values.value) };
  try {
    let ws = await api.putEnv(env.name, body);
    if (auth.type === "api_key" && f.api_key.value.trim()) ws = await api.putSecret(env.name, "api_key", f.api_key.value.trim());
    S.ws = ws; render(); toast(`${env.name} saved`);
  } catch (e) { toast(e.message); }
}

async function addEnv(f) {
  const name = f.name.value.trim();
  const cur = curEnv();
  try {
    await api.putEnv(name, { base_url: f.base_url.value.trim(), protected: name === "prod", auth: sharedAuth(cur.auth), browser: cur.auth.browser });
    S.ws = await api.setActiveEnv(name); render(); toast(`${name} added`);
  } catch (e) { toast(e.message); }
}

async function deleteEnv() {
  const name = S.ws.env;
  if (!confirm(`Delete the ${name} environment and its saved key?`)) return;
  try { S.ws = await api.deleteEnv(name); render(); toast(`${name} deleted`); } catch (e) { toast(e.message); }
}

async function setSource(f) {
  try { S.ws = await api.setSource(f.kind.value, f.where.value.trim()); render(); } catch (e) { toast(e.message); }
}

async function updateCaptured(pending) {
  try { S.ws = await pending; render(); } catch (e) { toast(e.message); }
}

export const clicks = {
  drawer: () => { S.drawerOpen = !S.drawerOpen; renderDrawer(); },
  "drawer-open": () => { S.drawerOpen = true; renderDrawer(); },
  "pick-env": (t) => switchEnv(t.dataset.env),
  "delete-env": () => deleteEnv(),
  "clear-captured": () => updateCaptured(api.clearCaptured()),
  "forget-captured": (t) => updateCaptured(api.forgetCaptured(t.dataset.name)),
};

export const forms = { env: saveEnv, "new-env": addEnv, source: setSource };
