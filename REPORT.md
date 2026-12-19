# Báo cáo thực nghiệm IT3160

## Mục tiêu và kiến trúc

Hệ thống nhận nội dung email, dự đoán `ham` hoặc `spam` và cho phép quan sát điểm spam thay đổi ra sao khi thêm một từ hoặc cụm từ nhiều lần. Luồng sử dụng đi từ popup hoặc trang Gmail qua Flask API đến pipeline scikit-learn. Trong Gmail, tiện ích kiểm tra văn bản của thư đang mở hoặc bản nháp sau khi người dùng bật tính năng.

## Dữ liệu và phương pháp

Thực nghiệm sử dụng `phishing_email.csv`, tệp tổng hợp có hai cột `text_combined` và `label` trong bộ Phishing Email Dataset. Dự án diễn giải nhãn `0` là thư thường (`ham`) và nhãn `1` là spam theo nhãn dương của bộ dữ liệu. Tệp ZIP và mã SHA-256 của lần chạy được ghi trong `metrics.json`. [Nguồn dữ liệu Kaggle](https://www.kaggle.com/datasets/naserabdullahalam/phishing-email-dataset)

Tập gốc có 82.486 email. Quy trình chuẩn hóa Unicode, đưa về chữ thường, thay URL bằng token chung và đếm unigram dài từ hai ký tự. Trước khi chia tập, script loại 2 dòng thiếu nội dung hoặc không sinh token và 433 dòng có cùng chuỗi token với email cùng nhãn. Script loại toàn bộ các dòng có cùng chuỗi token thuộc cả hai nhãn nếu gặp trường hợp này. Lần chạy hiện tại không có dòng xung đột nhãn.

| Tập dữ liệu | Ham | Spam | Tổng |
| --- | ---: | ---: | ---: |
| Gốc | 39.595 | 42.891 | 82.486 |
| Sau khi làm sạch | 39.213 | 42.838 | 82.051 |
| Train | 31.370 | 34.270 | 65.640 |
| Test | 7.843 | 8.568 | 16.411 |

Dữ liệu được chia phân tầng 80/20 với seed 42. `CountVectorizer` chỉ học từ tập train, giữ những token xuất hiện trong ít nhất hai email train (`min_df=2`) và tạo bộ từ vựng 173.572 token. `MultinomialNB(alpha=1)` dùng làm trơn Laplace, cộng 1 vào số lần đếm mỗi token trong mỗi lớp. Mô hình chọn lớp có tổng log-prior và log-likelihood theo số lần xuất hiện của các token lớn nhất.

![Phân bố nhãn và độ dài văn bản sau khi làm sạch](artifacts/dataset.png)

![Các từ thường gặp trong tập huấn luyện theo từng nhãn](artifacts/top_words.png)

Biểu đồ từ vựng ẩn stopword tiếng Anh và token có ký tự ngoài chữ cái để dễ đọc. Mô hình vẫn sử dụng các token đạt `min_df`, bao gồm stopword. Những từ gắn với nguồn dữ liệu như `enron` xuất hiện với tần suất cao trong lớp ham.

## Đánh giá trên tập test

| Lớp | Precision | Recall | F1 | Số mẫu |
| --- | ---: | ---: | ---: | ---: |
| Ham | 97,10% | 98,79% | 97,94% | 7.843 |
| Spam | 98,87% | 97,30% | 98,08% | 8.568 |
| Macro average | 97,99% | 98,05% | 98,01% | 16.411 |

**Accuracy đạt 98,01%.** Baseline luôn dự đoán lớp chiếm đa số trong tập train đạt 52,21% accuracy. Mô hình dự đoán đúng 7.748 thư thường và 8.337 thư spam, gắn nhầm 95 thư thường là spam và bỏ sót 231 thư spam.

![Ma trận nhầm lẫn trên tập test](artifacts/confusion_matrix.png)

## Phân tích từ khóa và kiểm thử

Với mỗi `n` từ 0 đến số lần lặp tối đa, API thêm `n` bản sao của cụm từ vào cùng một email gốc rồi tính lại điểm spam. Kết quả ở `n=0` trùng với điểm của email gốc. Lặp một từ mà mô hình thiên về lớp spam có thể làm điểm tăng mạnh do mỗi lần xuất hiện cộng thêm log-likelihood. Token nằm ngoài bộ từ vựng không đóng góp vào điểm.

Đã kiểm tra API với thư thường, thư spam, cụm từ được lặp, token ngoài bộ từ vựng, đầu vào sai, payload quá lớn và trường hợp thiếu mô hình. Đã chạy tiện ích Manifest V3 trên Chrome for Testing với API Flask thực. Các ca đã chạy gồm dự đoán trong popup, vẽ biểu đồ, cảnh báo khi đọc thư hoặc soạn nháp, đổi nhãn trên biểu tượng và tắt tự động kiểm tra. Phần Gmail dùng HTML mô phỏng cấu trúc DOM của Gmail. Tích hợp trên hộp thư Gmail thật chưa được xác nhận.

## Giới hạn

Kết quả đo trên một phép chia ngẫu nhiên của cùng bộ dữ liệu. Các thư gần trùng hoặc dấu hiệu đặc thù của nguồn vẫn có thể xuất hiện ở cả hai tập. Hiệu năng trên email mới, email tiếng Việt và giao diện Gmail thay đổi còn cần đánh giá riêng. Điểm từ Naive Bayes có thể sát 0 hoặc 1, đặc biệt khi từ xuất hiện lặp lại, và chưa được hiệu chuẩn theo xác suất ngoài thực tế.
