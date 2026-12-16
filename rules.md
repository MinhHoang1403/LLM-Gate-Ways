# Quy tắc làm việc

> Áp dụng cho mọi lần viết code, sửa lỗi, giải thích và thao tác Git trong dự án này.
> Nguồn gốc: bộ quy tắc của chủ dự án, đã sắp xếp lại theo nhóm và cụ thể hóa cho dự án LLM Gateway.

---

## 1. Viết code

1.1. **Code sạch, dễ đọc, dễ quản lý.** Hàm ngắn, làm một việc; tên biến, tên hàm nói rõ ý nghĩa (tên trong code viết bằng tiếng Anh theo quy ước của từng ngôn ngữ). Định dạng và kiểm tra bằng công cụ chuẩn của từng ngôn ngữ: Rust `cargo fmt` + `cargo clippy`, Python `ruff`, TypeScript `eslint` + `tsc`.

1.2. **Chú thích tiếng Việt.** Đầu mỗi file ghi file này làm gì. Mỗi hàm, mỗi khối xử lý quan trọng có chú thích tiếng Việt giải thích *làm gì* và *vì sao*, để đọc vào dòng nào cũng hiểu.

1.3. **Tên file, thư mục đúng chức năng.** Ví dụ `answer.rs` chỉ chứa luồng trả lời, `file_search.py` chỉ quản lý tài liệu trên File Search.

1.4. **Không dùng từ ngữ lập kế hoạch trong code, tên file, thư mục, nhánh, commit:** `v1`, `v2`, `s1`, `s2`, `e3`, `phase`, `giai-doan`, `freeze`, `frozen`, `snapshot`, `draft`, `final`... Những từ này chỉ dùng trong lúc lập kế hoạch và trong `CLAUDE.md`.
   - Ngoại lệ: đường dẫn API bắt buộc của bên thứ ba (ví dụ `/v1beta/interactions` của Google).

1.5. **Không hardcode** những thứ hay phải chỉnh:

   | Loại | Để ở đâu |
   |---|---|
   | Hướng dẫn hệ thống (system prompt) | `core/prompts/*.md` |
   | Prompt chấm điểm | `eval/prompts/*.md` |
   | Model, mức suy luận, giới hạn, tên trợ lý, từ khóa cấm, bật/tắt tính năng | `core/config.toml` |
   | Khóa bí mật, mật khẩu, kết nối cơ sở dữ liệu | `.env` ở thư mục gốc (không commit; mẫu ở `.env.example`) |
   | Schema JSON giữa core và api | `core/src/api_types.rs` ↔ `api/app/schemas.py` |
   | Schema JSON giữa api và web | `api/app/schemas.py` ↔ `web/src/lib/api.ts` |

   Code chỉ đọc các file này qua hàm nạp cấu hình, không chép nội dung vào code.

---

## 2. Bám kế hoạch, không làm quá mức

2.1. **Làm đúng nhiệm vụ đang giao**, bám `ke-hoach-llm-gateway.md` và mục "Tiến độ" trong `CLAUDE.md`. Không tự thêm tính năng, không lan man.

2.2. **Chống làm quá mức (overengineering).** Chỉ làm phần cần thiết, hợp lý, đã kiểm chứng. Phần nào kế hoạch xếp vào "Sau MVP" thì không làm khi chưa được yêu cầu.

2.3. **Có nguồn rõ ràng.** Mọi API, tên trường, công thức, thuật toán, kiến trúc, thư viện phải lấy từ tài liệu gốc (tài liệu chính thức của Google, docs.rs, trang chủ thư viện), bài báo khoa học hoặc dự án uy tín. Không tự bịa.
   - Ghi link nguồn trong chú thích code ở chỗ dùng, hoặc trong mục "Nguồn" của kế hoạch.
   - Thứ gì chưa xác nhận được thì ghi rõ "chưa xác nhận" và kiểm tra bằng lời gọi thật trước khi dựa vào.

2.4. **Triển khai chắc chắn, hiệu quả, tối ưu.** Ưu tiên cách đơn giản chạy đúng; chỉ tối ưu khi có số đo cho thấy cần.

---

## 3. Tính năng và cấu hình

3.1. **Mọi provider và tính năng bật sẵn** để chủ dự án test bất cứ lúc nào: Gemini, chế độ Tài liệu, chế độ Chat tự do, tìm web, mọi model trong danh sách, trang Tài liệu. Mặc định trong `config.toml` là bật; chỉ tắt khi chủ dự án yêu cầu.

3.2. Một tính năng không chạy được (ví dụ thiếu quyền ở gói miễn phí) thì báo lỗi rõ ràng cho người dùng, **không âm thầm tắt**.

---

## 4. Sửa lỗi

4.1. **Tìm nguyên nhân gốc trước khi sửa.** Đọc log, tái hiện lỗi, xác định vì sao sai. Không thấy lỗi ở đâu vá ở đó.

4.2. Sửa tận gốc để lỗi không lặp lại; nếu được thì thêm test tái hiện đúng lỗi đó.

4.3. Báo lại: nguyên nhân, cách sửa, đã kiểm tra thế nào.

---

## 5. Môi trường, Git, Docker

5.1. **Một môi trường làm việc duy nhất:** thư mục dự án trên máy, chạy bằng một file `compose.yaml`. Không tạo thêm bản sao dự án, file compose phụ, thư mục thử nghiệm rời rạc. Dữ liệu mẫu cho test chỉ nằm ở `core/tests/fixtures/` và `api/tests/`.

5.2. **Git:**
   - Việc nhỏ: làm thẳng trên `main`.
   - Việc lớn (một tính năng nhiều file, rủi ro): tạo nhánh tên theo chức năng (ví dụ `feature/widget`), làm xong merge vào `main` gọn gàng, xóa nhánh.
   - Mỗi phần việc xong và đã kiểm tra: commit với thông điệp tiếng Việt rõ ràng, push lên GitHub (khi đã có remote).
   - Không commit `.env`, `target/`, file kết quả chạy thử.

5.3. **Docker:**
   - Chỉ dùng 4 service trong `compose.yaml` (web, api, core, db); sửa trên image chính, không sinh thêm container, image thử nghiệm.
   - Chỉ `web` mở cổng ra ngoài.
   - Xong và ổn định thì dọn image cũ không còn dùng (`docker image prune`), không để chiếm tài nguyên.

---

## 6. Giải thích và báo cáo

6.1. **Việt hóa thuật ngữ.** Từ chuyên ngành lần đầu xuất hiện phải có giải thích ngắn trong ngoặc. Ví dụ: SSE (Server-Sent Events, máy chủ đẩy dữ liệu về trình duyệt từng đoạn), embedding (dạng số biểu diễn ý nghĩa của đoạn văn để tìm theo nghĩa).

6.2. Giải thích chức năng theo cách chủ dự án nắm được hệ thống: phần này làm gì, nối với phần nào, vì sao làm vậy.

6.3. **Báo cáo sau mỗi lần làm**, gồm:
   - Đã triển khai được gì
   - Đã thay đổi file nào, thay đổi gì
   - Chức năng nào chạy thành công (đã kiểm tra bằng cách nào)
   - Còn lỗi gì, còn gì chưa kiểm tra
   - Đã commit/push chưa

6.4. Cập nhật mục "Tiến độ" và "Nhật ký" trong `CLAUDE.md` sau mỗi phần việc.
