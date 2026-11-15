// Z-Waif Companion - content script
// Extracts the current page's context and answers requests from the popup.

function getPageText() {
  const body = document.body;
  if (!body) return "";
  // Prefer article/main content, fall back to the whole body.
  const main = document.querySelector("article, main") || body;
  return (main.innerText || "").replace(/\s+\n/g, "\n").trim().slice(0, 6000);
}

function getSelectionText() {
  const selection = window.getSelection();
  return selection ? selection.toString().trim() : "";
}

function collectContext() {
  return {
    url: location.href,
    title: document.title || "",
    selection: getSelectionText(),
    text: getPageText(),
  };
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (!message || message.type !== "GET_PAGE") {
    return false;
  }
  try {
    sendResponse(collectContext());
  } catch (err) {
    sendResponse({ url: location.href, title: document.title || "", selection: "", text: "", error: String(err) });
  }
  return true; // keep the channel open for the async-ish response
});
