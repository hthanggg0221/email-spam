# Hệ thống phân loại email spam bằng Naive Bayes

Dự án IT3160 gồm mô hình **CountVectorizer + Multinomial Naive Bayes**, Flask API và tiện ích Chrome. Tiện ích phân loại email nhập thủ công, phân tích ảnh hưởng của việc lặp từ khóa và có tùy chọn cảnh báo trong Gmail.

Mô hình hiện tại đạt **98,01% accuracy** và **98,08% F1 cho lớp spam** trên 16.411 email test. Xem [báo cáo thực nghiệm](REPORT.md), [số liệu đầy đủ](artifacts/metrics.json) và [ma trận nhầm lẫn](artifacts/confusion_matrix.png).

## Chạy demo trên Windows

Trong PowerShell, mở thư mục dự án rồi chạy lệnh sau. Workspace hiện có sẵn `.venv` và mô hình đã huấn luyện.

```powershell
.\.venv\Scripts\python.exe -m flask --app email_spam.api run --host 127.0.0.1 --port 5000
```

1. Mở `chrome://extensions` và bật **Developer mode**.
2. Bấm **Load unpacked**, chọn thư mục `extension` rồi mở tiện ích **Kiểm tra email spam** trên thanh công cụ.
3. Dán một email vào popup và bấm **Kiểm tra email**. Mở **Phân tích tần suất từ khóa** để xem điểm spam khi thêm từ hoặc cụm từ `n` lần vào email gốc.
4. Để kiểm tra trực tiếp trong Gmail, bật **Tự động kiểm tra trong Gmail** rồi mở một thư. Tiện ích hiển thị kết quả ngay phía trên nội dung thư hoặc bản nháp và đặt nhãn `HAM`/`SPAM` trên biểu tượng. Tính năng tự động mặc định tắt.

Sau khi cài hoặc cập nhật tiện ích, tải lại tab Gmail đang mở để nạp script mới. Với bản cài qua **Load unpacked**, vào `chrome://extensions` và bấm **Reload** trên thẻ tiện ích trước khi tải lại Gmail.

Nội dung cần kiểm tra được gửi bằng JSON tới Flask trên `127.0.0.1`. Phần tích hợp Gmail chỉ sử dụng nội dung văn bản hiện trong DOM và cảnh báo trên trang. [Cơ chế quyền truy cập của Chrome Extensions](https://developer.chrome.com/docs/extensions/develop/concepts/network-requests)

## Cài đặt và huấn luyện lại

Cần Python 3.12, Chrome và PowerShell. Các lệnh tải thêm dữ liệu nếu máy chưa có bản ZIP. Nguồn dữ liệu là [Phishing Email Dataset trên Kaggle](https://www.kaggle.com/datasets/naserabdullahalam/phishing-email-dataset).

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
New-Item -ItemType Directory -Force data | Out-Null
if (!(Test-Path data/phishing-email-dataset.zip)) {
    curl.exe -fL --retry 2 -o data/phishing-email-dataset.zip https://www.kaggle.com/api/v1/datasets/download/naserabdullahalam/phishing-email-dataset
}
.\.venv\Scripts\python.exe -m email_spam.train
```

Có thể dùng trực tiếp tệp CSV đã giải nén với `-m email_spam.train --data data/phishing_email.csv`. Script lưu pipeline vào `artifacts/model.joblib`, ghi `metrics.json` và tạo ba ảnh biểu đồ. Khởi động lại Flask sau khi thay mô hình để API tải phiên bản vừa huấn luyện.

## API cục bộ

| Phương thức | Endpoint | Nội dung |
| --- | --- | --- |
| `GET` | `/health` | Trả trạng thái tải mô hình. Mã `503` nếu chưa có mô hình. |
| `POST` | `/predict` | Nhận `text`. Trả nhãn `ham` hoặc `spam`, `is_spam`, điểm nhãn dự đoán `prob`/`confidence`, `spam_probability` trong `[0, 1]` và `known_token_count`. |
| `POST` | `/analyze_word_frequency` | Nhận `target_word`, `word_count` từ 0 đến 50 và `base_text` tùy chọn. Trả các điểm từ `n=0` đến `n=word_count`, cùng các token ngoài bộ từ vựng. `confidence` tại endpoint này là điểm spam theo phần trăm, tương ứng `100 × spam_probability`. |

```powershell
$api = 'http://127.0.0.1:5000'
Invoke-RestMethod "$api/health"

$ham = 'Hi Alex, I have attached the notes from our engineering meeting. Please review the project schedule before Thursday. Thanks, Morgan.'
$spam = 'Congratulations! You have won a cash prize. Claim your free reward now. Limited time offer. Click to confirm payment.'
foreach ($sample in @($ham, $spam)) {
    Invoke-RestMethod "$api/predict" -Method Post -ContentType 'application/json' `
        -Body (@{text=$sample} | ConvertTo-Json)
}

$analysis = Invoke-RestMethod "$api/analyze_word_frequency" -Method Post `
    -ContentType 'application/json' `
    -Body (@{target_word='free'; word_count=10; base_text=$ham} | ConvertTo-Json)
$analysis.results | Select-Object n, spam_probability
```

Dữ liệu đầu vào sai định dạng trả `400`. Payload vượt 512 KB trả `413`. Mỗi email dài tối đa 50.000 ký tự trong API. Khi `known_token_count` bằng `0`, điểm phân loại chỉ dựa trên tần suất nhãn trong tập huấn luyện và popup hiển thị trạng thái thiếu từ vựng.
