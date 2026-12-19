const API = "http://127.0.0.1:5000";

export async function requestApi(path, body) {
  let response;
  try {
    const options = body === undefined ? {} : {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(body),
    };
    response = await fetch(`${API}${path}`, {
      ...options,
      signal: AbortSignal.timeout(6000),
      credentials: "omit",
      redirect: "error",
    });
  } catch {
    throw new Error("Không kết nối được API ở 127.0.0.1:5000. Hãy kiểm tra cửa sổ chạy Flask.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || (response.status === 503 ? "Chưa tải mô hình." : "API trả về lỗi."));
  }
  return data;
}
