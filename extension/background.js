import {requestApi} from "./api.js";

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (!sender.tab || !sender.url?.startsWith("https://mail.google.com/")) return;
  if (message.type === "gmailPredict" && typeof message.text === "string") {
    requestApi("/predict", {text: message.text})
      .then(result => reply({result}), error => reply({error: error.message}));
    return true;
  }
  if (message.type === "gmailBadge") {
    const tabId = sender.tab.id;
    if (message.label === "ham" || message.label === "spam") {
      const spam = message.label === "spam";
      void chrome.action.setBadgeBackgroundColor({tabId, color: spam ? "#b42318" : "#137059"});
      void chrome.action.setBadgeText({tabId, text: spam ? "SPAM" : "HAM"});
    } else {
      void chrome.action.setBadgeText({tabId, text: ""});
    }
  }
});
