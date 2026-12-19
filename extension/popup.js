import {requestApi} from "./api.js";

const byId = id => document.getElementById(id);
const email = byId("message");
const percent = new Intl.NumberFormat("vi-VN", {style: "percent", maximumFractionDigits: 1});

async function checkConnection() {
  const status = byId("api-status");
  try {
    await requestApi("/health");
    status.textContent = "Mô hình đã sẵn sàng";
    status.classList.remove("error");
  } catch (error) {
    status.textContent = error.message;
    status.classList.add("error");
  }
}

function bindForm(id, action) {
  const form = byId(id);
  const button = form.querySelector("button");
  const note = byId(`${id}-note`);
  const result = byId(`${id}-result`);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    button.disabled = true;
    note.hidden = true;
    note.classList.remove("error");
    result.hidden = true;
    try {
      const message = await action();
      result.hidden = false;
      if (message) {
        note.textContent = message;
        note.hidden = false;
      }
    } catch (error) {
      note.textContent = error.message;
      note.classList.add("error");
      note.hidden = false;
    } finally {
      button.disabled = false;
      void checkConnection();
    }
  });
}

bindForm("prediction", async () => {
  const result = await requestApi("/predict", {text: email.value});
  const known = result.known_token_count > 0;
  byId("prediction-result").dataset.label = known ? result.label : "unknown";
  byId("verdict").textContent = known
    ? (result.is_spam ? "Có dấu hiệu spam" : "Thư thường (ham)")
    : "Không đủ từ vựng để phân loại";
  byId("spam-score").value = result.spam_probability;
  byId("spam-value").textContent = percent.format(result.spam_probability);
  return known ? "" : "Điểm hiển thị chỉ dựa trên tần suất nhãn trong tập train.";
});

bindForm("frequency", async () => {
  const data = await requestApi("/analyze_word_frequency", {
    target_word: byId("keyword").value,
    word_count: byId("repetitions").valueAsNumber,
    ...(email.value.trim() ? {base_text: email.value} : {}),
  });
  const rows = data.results.map(({n, spam_probability: score}) => {
    const row = document.createElement("li");
    const count = document.createElement("span");
    const bar = document.createElement("progress");
    const value = document.createElement("span");
    count.textContent = n;
    bar.max = 1;
    bar.value = score;
    bar.setAttribute("aria-label", `Điểm spam sau ${n} lần thêm`);
    value.textContent = percent.format(score);
    row.append(count, bar, value);
    return row;
  });
  byId("bars").replaceChildren(...rows);
  if (data.unknown_tokens.length) return `Từ ngoài bộ từ vựng: ${data.unknown_tokens.join(", ")}.`;
  return "";
});

const scan = byId("scan-gmail");
scan.disabled = true;
chrome.storage.local.get({scanGmail: false}).then(({scanGmail}) => {
  scan.checked = scanGmail;
  scan.disabled = false;
});
scan.addEventListener("change", () => chrome.storage.local.set({scanGmail: scan.checked}));
void checkConnection();
