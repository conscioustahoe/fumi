# Design

## Rules

- **The spec is the contract.** Fumi never starts or imports the service. It reads the OpenAPI file, or asks the running service for it.
- **One address.** The server listens on 127.0.0.1:3737. No dynamic ports and no other hosts.
- **Share the team's part, keep yours.** A project's environments and flows live in its repo under `fumi/` so the team shares them. Keys, browser choice, personal values and UI state live in `~/.fumi` and never reach the repo.
- **A broken spec never blanks the screen.** You keep the last good copy and see the error. A broken `fumi/project.json` is never overwritten.
- **Untrusted by default.** Spec text and responses reach the page only through one escaping helper.
- **Small modules with one job each.** Routes stay thin. Logic lives in plain modules that are easy to test.

## Server

Python with FastAPI and uvicorn. It reads the spec and watches it and sends requests with httpx. The browser never calls the target API directly.

| Module | Job |
|---|---|
| `cli.py` | The `fumi` command. Fixed host and port |
| `server.py` | HTTP routes. Validates input and hands off |
| `security.py` | Loopback host and origin checks |
| `picker.py` | Shows the Mac file window to choose a project folder. The browser's picker never gives a path |
| `project.py` | The repo's shared settings in `fumi/project.json` and finding a spec in the folder |
| `workspace.py` | The open project: reload it and watch the spec, `fumi/` and git HEAD |
| `sources.py` | Where the spec comes from: a file, or the service at a URL path |
| `spec.py` | Checks a document is OpenAPI 3 and says why when it isn't |
| `openapi.py` | Flattens a spec into the operations the UI lists and diffs two of them |
| `gitinfo.py` | Read-only git queries |
| `envs.py` | Environments: the shared half in the repo, the private half in `~/.fumi`, and the protected write rule |
| `variables.py` | Fills `{{name}}` and captures values from a response by a simple path |
| `outgoing.py` | Builds the request for an endpoint from what was filled in for it |
| `dispatch.py` | Sends one request in an environment. Single sends and flow steps both go through it |
| `flows.py` | Flow files in `fumi/flows/` |
| `runner.py` | Runs a flow's steps in order and stops at the first failure |
| `auth.py` | Signs a request with a browser session or an API key |
| `browser_cookies.py` | Reads a Chromium browser's cookies for one host at send time |
| `sender.py` | Sends one HTTP request. Never retries |
| `events.py` | Pushes changes to open tabs over server-sent events |
| `files.py` | Atomic JSON reads and writes |
| `store.py` | Fumi's private files in `~/.fumi`. Mode 600 |

## Security

No token and no link to paste. The server answers only Fumi's own page:

- The Host header must be a loopback name so a web page can't reach Fumi through DNS rebinding.
- A request from another site's page carries that site's Origin and Fumi refuses it.
- Every API call carries an `X-Fumi` header. Another site can't add a custom header without a CORS preflight and Fumi answers no preflight.

Secret values never leave the server. The UI sees only their names.

Every open tab follows the one open project. Page files are served with `no-cache`, and a tab reloads itself when it reconnects to a Fumi that restarted.

## UI

Plain HTML and CSS and JavaScript served as native ES modules. No Node and no build step.

| File | Job |
|---|---|
| `js/app.js` | Entry point. Routes DOM events to each module's handlers |
| `js/render.js` | Draws the page or just the main area from the state |
| `js/project.js` | Opening and closing a project and keeping tabs in step |
| `js/sending.js` | Picking an endpoint, editing its request and sending it |
| `js/envs.js` | The drawer's actions: spec source, environments, captured values |
| `js/flows.js` | Adding steps, editing and ordering them, running a flow |
| `js/state.js` | The one state object and shared lookups |
| `js/request.js` | The draft being edited, what blocks sending it, and turning it into a flow step |
| `js/groups.js` | Grouping endpoints by tag and, in a big tag, by path prefix |
| `js/branch.js` | Saving and restoring UI state per branch |
| `js/api.js` | Calls to the local server |
| `js/views/*.js` | One file per screen region. Views render and never call the server |
