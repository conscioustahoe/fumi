# Fumi

Fumi is an API client that starts from your OpenAPI file. Open your project and every endpoint is there. Switch branches and Fumi switches with you.

## Why

API clients make you build a collection by hand, and it drifts from the code. Your OpenAPI file already describes the API, so Fumi starts there.

## How it works

- **Endpoints:** Fumi reads the OpenAPI file from your repo, or from the running service. When you switch git branches it reads that branch's file and shows what changed.
- **Signing in:** you sign in through your web app in your own browser, as usual. When you send, Fumi reads that site's cookies from the browser's cookie file on your Mac. The file is encrypted with a key in your macOS Keychain, and macOS asks you once to let Fumi use it. Cookies are read for that one request and never saved. Browsers save a new sign-in to that file about 30 seconds late, so right after you sign in Fumi waits for it.
- **Another site:** if your web app is on app.example.com and the API on api.example.com, set **signed in at** to app.example.com. Fumi reads the cookies there and sends them to the API.
- **Staying signed in:** when the short-lived token expires, Fumi renews it with the refresh token through your spec's `POST .../refresh` endpoint. You sign in again only when the refresh token runs out.
- **The log:** every send is logged to `~/.fumi/fumi.log` with cookie names, never values.

## Install

```bash
uv tool install git+https://github.com/conscioustahoe/fumi
```

## Use

```bash
fumi path/to/your/service
```

Or run `fumi` and click open to choose the folder. Fumi runs at http://127.0.0.1:3737.

![Open a project](docs/images/open.png)

![Endpoints](docs/images/endpoints.png)

![Response](docs/images/response.png)

[Getting started](docs/getting-started.md) · [Design](docs/design.md) · [Apache 2.0](LICENSE)
