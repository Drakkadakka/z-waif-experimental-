// Z-Waif Companion - popup logic

const statusEl = document.getElementById("status");
const answerEl = document.getElementById("answer");

function setStatus(text) {
  statusEl.textContent = text;
}

function getActiveTab() {
  return new Promise((resolve) => {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => resolve(tabs[0]));
  });
}

function sendToTab(tabId, message) {
  return new Promise((resolve) => {
    chrome.tabs.sendMessage(tabId, message, (response) => resolve(response || {}));
  });
}

function sendToBackground(message) {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage(message, (response) => resolve(response || {}));
  });
}

async function currentContext() {
  const tab = await getActiveTab();
  if (!tab) return { url: "", title: "", selection: "", text: "" };
  const context = await sendToTab(tab.id, { type: "GET_PAGE" });
  return { url: context.url || tab.url, title: context.title || tab.title, selection: context.selection || "", text: context.text || "" };
}

document.getElementById("ask").addEventListener("click", async () => {
  const question = document.getElementById("question").value.trim() || "What is this page about?";
  setStatus("Working...");
  answerEl.textContent = "";
  const context = await currentContext();
  await sendToBackground({ type: "PUSH_CONTEXT", context });
  const result = await sendToBackground({ type: "ASK", question, url: context.url });
  if (result.ok) {
    answerEl.textContent = result.answer;
    setStatus("Done.");
  } else {
    setStatus(`Error: ${result.error}`);
  }
});

document.getElementById("summarize").addEventListener("click", async () => {
  setStatus("Working...");
  answerEl.textContent = "";
  const context = await currentContext();
  await sendToBackground({ type: "PUSH_CONTEXT", context });
  const result = await sendToBackground({ type: "SUMMARIZE" });
  if (result.ok) {
    answerEl.textContent = result.answer;
    setStatus("Done.");
  } else {
    setStatus(`Error: ${result.error}`);
  }
});

document.getElementById("push").addEventListener("click", async () => {
  const context = await currentContext();
  const result = await sendToBackground({ type: "PUSH_CONTEXT", context });
  setStatus(result.ok ? `Context sent for ${context.url}` : `Error: ${result.error}`);
});
