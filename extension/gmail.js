const COMPOSE = '[contenteditable="true"][role="textbox"][g_editable="true"], '
  + '[contenteditable="true"][role="textbox"][aria-multiline="true"]';
const MESSAGE_BODY = '.a3s, [data-message-id] [role="document"]';
const MAX_LENGTH = 50000;
let enabled = false;
let timer;
let current;
let banner;

function visibleElements(selector, root = document) {
  return [...root.querySelectorAll(selector)].filter(element =>
    element.checkVisibility({checkVisibilityCSS: true}) && !element.closest('[aria-hidden="true"]')
  );
}

function currentEmail() {
  const drafts = visibleElements(COMPOSE);
  const activeDraft = drafts.find(element => element.closest('[role="dialog"]')?.contains(document.activeElement)
    || element.contains(document.activeElement));
  const message = visibleElements(MESSAGE_BODY).findLast(element => element.innerText.trim());
  const compose = activeDraft || (message ? null : drafts.at(-1));
  const route = location.href;
  if (compose) {
    const body = compose.innerText.trim();
    const subject = compose.closest('[role="dialog"]')?.querySelector('input[name="subjectbox"]')?.value;
    return {element: compose, route, text: body ? [subject, body].filter(Boolean).join("\n").slice(0, MAX_LENGTH) : ""};
  }
  if (!message) return null;
  const mailView = message.closest('[role="main"]') || document;
  const subject = visibleElements("h2.hP, h2[data-thread-perm-id]", mailView).at(-1)?.innerText;
  const text = [subject, message.innerText].filter(Boolean).join("\n").trim().slice(0, MAX_LENGTH);
  return {element: message, route, text};
}

function setBadge(label) {
  void chrome.runtime.sendMessage({type: "gmailBadge", label}).catch(() => {});
}

function removeBanner() {
  banner?.remove();
  banner = undefined;
}

function showStatus(email, state, text) {
  if (!banner) {
    banner = document.createElement("div");
    banner.className = "local-spam-check-status";
    banner.setAttribute("role", "status");
  }
  banner.dataset.state = state;
  banner.textContent = text;
  if (!banner.isConnected) email.element.before(banner);
}

function sameEmail(a, b) {
  return a?.element === b?.element && a?.route === b?.route && a?.text === b?.text;
}

async function scan() {
  timer = undefined;
  if (!enabled) return;
  const email = currentEmail();
  if (sameEmail(email, current)) {
    if (banner && !banner.isConnected) email.element.before(banner);
    return;
  }
  current = email;
  removeBanner();
  setBadge(null);
  if (!email?.text) return;

  showStatus(email, "pending", "Đang kiểm tra email…");
  const response = await chrome.runtime.sendMessage({type: "gmailPredict", text: email.text}).catch(() => null);
  if (!enabled || current !== email) return;
  if (!sameEmail(email, currentEmail())) {
    current = undefined;
    schedule();
    return;
  }
  if (!response?.result) {
    showStatus(email, "unknown", response?.error || "Không kiểm tra được email. Hãy tải lại Gmail.");
    return;
  }
  const result = response.result;
  if (!result.known_token_count) {
    showStatus(email, "unknown", "Không đủ từ vựng để phân loại email này.");
    return;
  }
  setBadge(result.label);
  const label = result.is_spam ? "Có dấu hiệu spam" : "Thư thường (ham)";
  const score = new Intl.NumberFormat("vi-VN", {style: "percent", maximumFractionDigits: 1});
  showStatus(email, result.label, `${label} · Điểm spam ${score.format(result.spam_probability)}`);
}

function schedule() {
  if (enabled && timer === undefined) timer = setTimeout(scan, 300);
}

const observer = new MutationObserver(schedule);

function setEnabled(value) {
  if (enabled === value) return;
  enabled = value;
  if (enabled) {
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: ["aria-hidden", "hidden", "class", "style"],
    });
    schedule();
    return;
  }
  observer.disconnect();
  clearTimeout(timer);
  timer = undefined;
  current = undefined;
  removeBanner();
  setBadge(null);
}

document.addEventListener("input", event => {
  if (!enabled || !event.target.closest(`${COMPOSE}, input[name="subjectbox"]`)) return;
  clearTimeout(timer);
  timer = setTimeout(scan, 650);
});
document.addEventListener("focusin", schedule);
window.addEventListener("hashchange", schedule);
chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "local" && changes.scanGmail) setEnabled(changes.scanGmail.newValue === true);
});
chrome.storage.local.get({scanGmail: false}).then(({scanGmail}) => setEnabled(scanGmail));
