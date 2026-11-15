// Z-Waif Companion - background service worker
// Thin helper that talks to the local Z-Waif browser bridge.

const BRIDGE_URL = "http://127.0.0.1:8765";

async function pushContext(context) {
  const response = await fetch(`${BRIDGE_URL}/api/context`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(context),
  });
  return response.json();
}

async function ask(question, url) {
  const response = await fetch(`${BRIDGE_URL}/api/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, url }),
  });
  return response.json();
}

async function summarize() {
  const response = await fetch(`${BRIDGE_URL}/api/summarize`, { method: "POST" });
  return response.json();
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (!message || !message.type) return false;

  (async () => {
    try {
      if (message.type === "PUSH_CONTEXT") {
        sendResponse(await pushContext(message.context));
      } else if (message.type === "ASK") {
        sendResponse(await ask(message.question, message.url));
      } else if (message.type === "SUMMARIZE") {
        sendResponse(await summarize());
      } else {
        sendResponse({ ok: false, error: "unknown message type" });
      }
    } catch (err) {
      sendResponse({ ok: false, error: `Is Z-Waif running? (${err})` });
    }
  })();

  return true; // async response
});
