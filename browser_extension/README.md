# Z-Waif Companion (browser extension)

Ask your Z-Waif AI about the page you're viewing. The extension is a thin
client that sends the current page's context to the local **browser bridge**
server and shows the answer.

## How it works

```
Browser tab  ->  content.js  ->  popup.js  ->  background.js
                                                   |
                                                   v
                                   Z-Waif browser bridge
                                   http://127.0.0.1:8765
                                                   |
                                                   v
                                      LLM provider (Oobabooga / local)
```

* `content.js` extracts the page title, URL, selected text and page text.
* `popup.js` provides the Ask / Summarise / Send-context buttons.
* `background.js` forwards requests to the bridge.
* The **server side** lives in `utils/browser_bridge.py`.

## Run the bridge server

The bridge starts with the app automatically when `MODULE_BROWSER_BRIDGE=ON`
(see `main.py`), or run it standalone:

```bash
python -m utils.browser_bridge_server
```

> Note: if standalone execution is not available in your build, start the app
> with `MODULE_BROWSER_BRIDGE=ON` so `utils.browser_bridge.start_server_in_thread()`
> is invoked. Default address: `http://127.0.0.1:8765`.

## Install (Chrome / Edge)

1. Open `chrome://extensions` (or `edge://extensions`).
2. Enable **Developer mode**.
3. Click **Load unpacked** and select this `browser_extension/` folder.

## Install (Firefox)

1. Open `about:debugging#/runtime/this-firefox`.
2. Click **Load Temporary Add-on** and select `manifest.json` in this folder.
   (Firefox supports Manifest V3 with the `background.service_worker` key in
   recent versions; if it complains, set `background.scripts` instead.)

## Endpoints used

| Method | Path             | Purpose                          |
| ------ | ---------------- | -------------------------------- |
| POST   | `/api/context`   | Send the current page context    |
| POST   | `/api/ask`       | Ask a question about the page    |
| POST   | `/api/summarize` | Summarise the current page       |
| GET    | `/api/context`   | Get the last stored context      |
| GET    | `/health`        | Health/status probe              |
