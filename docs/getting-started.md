# Getting started

## Install

You need [uv](https://docs.astral.sh/uv/).

```bash
uv tool install git+https://github.com/conscioustahoe/fumi
```

## Run

```bash
fumi path/to/your/service
```

Or run `fumi` and click **open** to choose the project folder in the Mac file window. You can also paste its path. Fumi always uses port 3737.

Fumi finds the first `openapi*.json` in the folder. To read it from elsewhere open **environment** at the bottom and set **spec**: another file in the project, or a path on the running service like `/openapi.json`. From the service Fumi asks the selected environment with its sign-in, so a spec behind a login works too.

## No OpenAPI file yet

Most frameworks can write one. With FastAPI:

```bash
python -c "import json; from app.main import app; print(json.dumps(app.openapi()))" > openapi.json
```

Keep it in your repo and Fumi follows it across branches. Or point Fumi at the running service and it reads the spec again after each branch switch.

## Signing in

Open **environment** at the bottom.

- **My browser session.** Sign in to your app in Brave or Chrome or Arc or Edge. Fumi uses that session when it sends. Nothing is copied or saved.
- **An API key.** Paste it once. It stays on your Mac and is never shown again.

If your web app signs in on its own site and calls an API on another, like app.example.com and api.example.com, set **signed in at** to the web app's site. Fumi reads the session there and sends it to the API.

When the short-lived token from your sign-in expires, Fumi renews it with the refresh token through the spec's `POST .../refresh` endpoint, so you don't sign in again until the refresh token runs out. Then Fumi links to the **login path**, if you set one.

## What's shared and what's yours

Fumi keeps the team's part in your repo under `fumi/`:

- `fumi/project.json`: where the spec comes from and the environments (name, base URL, how it signs in, protected)
- `fumi/flows/*.json`: one file per flow

Your part stays in `~/.fumi`: keys, which browser to read cookies from, your own variable values, the environment you have selected and per-branch UI state.

## Variables

Open an endpoint's **capture** tab and name a value in the response: `entity_id` from `id`, or from `data.0.id`. After the next send `{{entity_id}}` works in any parameter, header or body. Values you set on an environment under **values** work the same way. You can also click a value in a response to capture it. Empty fields named like a captured value, such as `payee_id`, fill in with `{{payee_id}}` by themselves. The environment drawer lists captured values: **remove** drops one and **clear** drops them all. **clear** next to a response takes it off the screen.

## Flows

Fill in a request, send it once and click **add to flow**. Add the next request the same way. Open the flow from the sidebar and click **run** (⌘↵). Steps run in order and stop at the first one that fails. A step passes on any 2xx unless you set **expect**. A run can use values you captured before it, and what its steps capture is kept for your next requests.

## Working on Fumi

```bash
git clone https://github.com/conscioustahoe/fumi && cd fumi
uv sync
uv run pytest
uv run fumi path/to/openapi.json
```
