# Kế hoạch: đăng nhập, workspace và phân quyền

> Phần 2 trong hướng "nhúng vào website bán hàng" (CLAUDE.md, Nhật ký 16/12/2026).
> Trạng thái: **đã làm xong** (17/12/2026), chủ dự án duyệt 5 điểm ở mục 10 theo đề xuất. Chỗ làm khác bản thiết kế ghi ở mục 11.
> Làm xong phần này thì bỏ câu "Không có đăng nhập" trong CLAUDE.md và kế hoạch MVP.

## 0. Mục tiêu

- Ai cũng tự **đăng ký** được, nhưng tài khoản mới chỉ là **tài khoản thường**.
- Có **một admin chính** (người lập trình):
  - tạo **workspace** cho từng cửa hàng;
  - bổ nhiệm **admin workspace** (trưởng cửa hàng) và bỏ quyền admin;
  - thấy và quản lý mọi tài khoản.
- **Admin workspace** tạo tài khoản **nhân viên**, và chỉ thấy, chỉ quản lý người trong workspace của mình.
- Nhân viên cập nhật kho và nạp tài liệu của cửa hàng mình.
- **Cửa hàng A không bao giờ thấy, tìm, hay hỏi trúng dữ liệu của cửa hàng B**, kể cả khi đoán được mã (id) của dữ liệu đó.

Thuật ngữ:

- **Workspace:** không gian làm việc riêng của một cửa hàng. Gồm kho tài liệu, tài liệu, thành viên và hội thoại của cửa hàng đó.
- **Phiên đăng nhập (session):** bản ghi trên máy chủ cho biết trình duyệt nào đang đăng nhập bằng tài khoản nào.
- **Cookie:** mẩu dữ liệu nhỏ trình duyệt tự gửi kèm mỗi yêu cầu.

## 1. Vai trò

| Vai | Có bao nhiêu | Thuộc workspace | Tạo bằng cách nào |
|---|---|---|---|
| **Admin chính** | Đúng 1 | Không cố định; chọn workspace nào thì làm việc trong workspace đó | Lệnh trên máy chủ (mục 6.1), không tạo qua giao diện |
| **Admin workspace** | Nhiều; một workspace có thể có nhiều admin | Đúng 1 | Admin chính bổ nhiệm từ một tài khoản trong workspace |
| **Nhân viên** | Nhiều | Đúng 1 | Admin workspace (hoặc admin chính) tạo; hoặc admin chính đưa tài khoản thường vào workspace |
| **Tài khoản thường** | Nhiều | Không | Tự đăng ký |

Một tài khoản chỉ thuộc tối đa **một** workspace. Chuỗi nhiều chi nhánh dùng một workspace với nhiều kho; tách thành nhiều workspace thì mỗi người cần một tài khoản riêng. Cách này đơn giản và ít chỗ sai nhất (quy tắc 2.2). Sau này muốn một người ở nhiều workspace thì thêm bảng thành viên.

## 2. Bảng quyền

Nguyên tắc chung (OWASP Authorization Cheat Sheet):

- **Mặc định từ chối:** hành động nào không có trong bảng dưới thì bị chặn.
- **Kiểm tra trên máy chủ ở mọi yêu cầu.** Việc giao diện ẩn nút chỉ cho tiện, không phải là lớp bảo vệ.

### 2.1. Tài khoản và workspace

| Hành động | Admin chính | Admin workspace | Nhân viên | Thường |
|---|---|---|---|---|
| Xem danh sách tài khoản | Tất cả | Chỉ người trong workspace mình | – | – |
| Tạo tài khoản nhân viên | Ở mọi workspace | Trong workspace mình | – | – |
| Đặt lại mật khẩu người khác | Mọi tài khoản (trừ chính mình) | Nhân viên trong workspace mình | – | – |
| Khóa / mở khóa tài khoản | Mọi tài khoản (trừ chính mình) | Nhân viên trong workspace mình | – | – |
| Đưa một người ra khỏi workspace | Mọi workspace | Nhân viên trong workspace mình | – | – |
| Đưa tài khoản thường vào workspace, chuyển workspace | ✅ | – | – | – |
| **Cấp / bỏ quyền admin workspace** | ✅ | – | – | – |
| Xóa tài khoản | ✅ | – | – | – |
| Tạo, đổi tên, tạm dừng, xóa workspace | ✅ | – | – | – |
| Xem nhật ký thao tác (mục 5) | Tất cả | Workspace mình | – | – |
| Đổi mật khẩu của chính mình, đăng xuất | ✅ | ✅ | ✅ | ✅ |

Các quy tắc chống xung đột:

- Admin workspace **không** đụng được tới admin khác (kể cả cùng workspace), tới admin chính, hay tới chính mình (khóa, đưa ra ngoài). Nhờ vậy hai trưởng cửa hàng không khóa lẫn nhau được.
- Không ai khóa, xóa, hạ quyền được **admin chính** qua giao diện. Chỉ đổi được bằng lệnh trên máy chủ.
- Không ai tự khóa hay tự xóa chính mình (tránh tự nhốt mình ngoài hệ thống).
- Bỏ quyền admin của người cuối cùng trong workspace vẫn được phép. Giao diện cảnh báo "workspace sẽ không còn admin"; khi đó admin chính vẫn quản lý được.

### 2.2. Dữ liệu

| Hành động | Admin chính | Admin workspace | Nhân viên | Thường |
|---|---|---|---|---|
| Chat tự do | ✅ | ✅ | ✅ | ✅ (có giới hạn số câu mỗi ngày, mục 7) |
| Chat chế độ Tài liệu | Trong workspace đang chọn | Kho của workspace mình | Kho của workspace mình | – |
| Xem kho, tài liệu | Mọi workspace (chọn từng cái) | Workspace mình | Workspace mình | – |
| Tạo kho, đổi tên, bật/tắt kho; nạp, xóa tài liệu | ✅ | ✅ | ✅ | – |
| **Xóa cả kho** | ✅ | ✅ | – (đề xuất; xem mục 10) | – |
| Xem hội thoại | Của mình | Của mình | Của mình | Của mình |

Hội thoại là riêng tư: **không ai đọc được hội thoại của người khác, kể cả admin chính.** Đây là quyền tối thiểu theo OWASP Multi-Tenant Security Cheat Sheet ("tenant administrator rights must not grant platform-wide audit access").

## 3. Tách dữ liệu giữa các cửa hàng

Dữ liệu cửa hàng A có thể lọt sang B ở bốn chỗ: **cơ sở dữ liệu, Gemini File Search, hội thoại và bộ nhớ đệm ở trình duyệt.** Mỗi chỗ có lớp chặn riêng:

### Lớp 1. Workspace luôn lấy từ phiên đăng nhập

- Mỗi yêu cầu: đọc cookie → tìm phiên → đọc lại tài khoản trong cơ sở dữ liệu → xác định `(tài khoản, workspace, vai)`.
- **Không bao giờ** tin workspace hay vai do trình duyệt gửi lên (OWASP Multi-Tenant: "treat client-supplied tenant identifiers as selectors only").
- Riêng admin chính được gửi kèm workspace muốn xem. Máy chủ vẫn kiểm tra lại người gửi có đúng là admin chính không, và ghi vào nhật ký.
- Đọc lại tài khoản ở mỗi yêu cầu nên **đổi vai, khóa, chuyển workspace có hiệu lực ngay ở yêu cầu kế tiếp.** Thêm vào đó, mọi phiên của người bị đổi đều bị thu hồi và họ phải đăng nhập lại (OWASP Session Management: cấp phiên mới khi quyền thay đổi).

### Lớp 2. Mọi truy vấn đều lọc theo workspace

- Các bảng `stores`, `documents`, `conversations` có thêm cột `workspace_id`; `conversations` thêm cả `user_id`.
- Mọi truy vấn đi qua một vài hàm dùng chung, ví dụ "lấy kho theo id **trong workspace X**". Không route nào tự viết truy vấn không lọc.
- Đối tượng có thật nhưng thuộc workspace khác thì trả **404**, giống hệt khi không tồn tại. Như vậy không lộ là nó có thật (OWASP IDOR và Multi-Tenant).
- Kho chỉ định khi nạp tài liệu phải thuộc workspace của người nạp.

### Lớp 3. Postgres tự chặn bằng RLS (Row-Level Security)

RLS là cơ chế Postgres tự lọc từng dòng dữ liệu theo điều kiện, kể cả khi code quên lọc. OWASP ghi rõ lọc trong code chỉ là lớp phụ, "not a complete tenant-isolation boundary".

- api chuyển sang kết nối bằng một tài khoản Postgres riêng (`llm_app`), **không phải superuser và không có quyền BYPASSRLS** (quyền vượt qua RLS). Trước đây api dùng `POSTGRES_USER`, là superuser nên RLS không có tác dụng; lệnh `app.cli chuan-bi-db` (chạy mỗi lần api khởi động) tạo `llm_app` và cấp quyền trên bảng.
- Migration và các việc của hệ thống (đồng bộ lúc khởi động) vẫn chạy bằng tài khoản chủ bảng.
- Đầu mỗi giao dịch, api đặt `app.user_id` và `app.workspace_id` (`set_config(..., true)`, chỉ sống trong giao dịch). Chính sách RLS: `stores`, `documents` chỉ cho thấy dòng có `workspace_id` trùng; `conversations` phải đúng người và đúng workspace; `messages` không có cột `workspace_id`, chỉ cho thấy tin nhắn của hội thoại thấy được. **Không đặt thì không thấy dòng nào.** Theo OWASP: thiếu thì phải lỗi, không được trả dữ liệu không lọc.
- Test bắt buộc chạy trên Postgres thật, không phải SQLite: hai workspace dùng chung các kết nối trong bể kết nối, kiểm tra không lẫn dữ liệu.

### Lớp 4. Gemini chỉ tìm trong kho của workspace

- Mọi kho của mọi cửa hàng nằm chung trong một dự án Google (một API key). File Search chỉ tìm trong các kho được ghi tên trong lời gọi (`file_search_store_names`).
- api chỉ gửi cho core **các kho đang bật của đúng workspace** người hỏi, lấy qua lớp 2 và 3. Core không giữ danh sách kho.
- Tài liệu của Google không viết thẳng câu "chỉ tìm trong các kho được nêu". Mình đã kiểm bằng lời gọi thật: tắt kho thì câu hỏi không còn trúng tài liệu của kho đó. Đã **kiểm lại bằng lời gọi thật với hai workspace** (mục 11).
- Đồng bộ lúc khởi động: kho có trên Google mà chưa có trong cơ sở dữ liệu thì vào mục **"Chưa gán"**, chỉ admin chính thấy và gán cho workspace. Không còn tự đưa vào workspace nào cả (bản trước tự nhận kho, đã sửa).

### Lớp 5. Trình duyệt

- Đăng nhập, đăng xuất hay đổi tài khoản thì **tải lại toàn bộ trang**. Cách này xóa sạch bộ nhớ đệm TanStack Query và runtime chat, nên người sau không thấy danh sách hội thoại hay tài liệu của người trước trên cùng máy.
- Không lưu mã phiên trong localStorage (OWASP Session Management). Lựa chọn giao diện (model, chế độ) vẫn ở localStorage vì không phải dữ liệu riêng.

### Hội thoại khi đổi workspace

Hội thoại gắn với `(người dùng, workspace)` lúc tạo, vì câu trả lời chứa dữ liệu của cửa hàng.

- Người bị đưa ra khỏi workspace A, hay chuyển sang B, thì **hội thoại ở A bị xóa**. Hộp xác nhận ghi rõ điều này.
- Như vậy dữ liệu của A không đi theo người đó sang B, và không còn hội thoại "mồ côi" mà không ai được xem.

## 4. Đăng nhập và phiên

Theo OWASP (Password Storage, Session Management, CSRF, Authentication Cheat Sheet), NIST SP 800-63B-4 và hướng dẫn bảo mật của FastAPI:

| Mục | Thiết kế | Nguồn |
|---|---|---|
| Băm mật khẩu | Argon2id qua thư viện `pwdlib` (`PasswordHash.recommended()`); tham số không thấp hơn m=19 MiB, t=2, p=1 | FastAPI tutorial dùng `pwdlib[argon2]`; OWASP Password Storage |
| Tên đăng nhập | 3–32 ký tự `a-z 0-9 . _ -`, không phân biệt hoa thường, duy nhất toàn hệ thống | – |
| Mật khẩu | Tối thiểu **15 ký tự** (mục 10), tối đa 128; mọi ký tự kể cả dấu tiếng Việt và khoảng trắng; **không** bắt chữ hoa, số, ký tự đặc biệt; không bắt đổi định kỳ; chặn mật khẩu chứa tên đăng nhập hoặc tên hệ thống, và mật khẩu phổ biến | NIST 800-63B-4: "minimum of 15 characters", "SHALL NOT impose other composition rules", có danh sách chặn |
| Báo lỗi đăng nhập | Một câu chung "Tên đăng nhập hoặc mật khẩu không đúng" cho mọi trường hợp; tài khoản không tồn tại vẫn chạy so sánh với một mã băm giả để thời gian trả lời như nhau | OWASP Authentication; FastAPI tutorial (dummy hash) |
| Chống đoán mật khẩu | Sai 10 lần liên tiếp thì khóa tài khoản 15 phút; ngoài ra giới hạn theo IP: 30 lần đăng nhập sai và 5 lần đăng ký mỗi giờ | OWASP: đếm theo tài khoản; NIST: tối đa 100 lần. Con số là lựa chọn của mình |
| Mã phiên | 256 bit ngẫu nhiên (`secrets.token_urlsafe(32)`); cơ sở dữ liệu chỉ lưu SHA-256 của mã | OWASP Session Management (≥ 128 bit, lưu bản băm) |
| Cookie | `HttpOnly`, `SameSite=Lax`, `Path=/`, không đặt `Domain`; thêm `Secure` và tên `__Host-` khi có HTTPS (phần 4) | OWASP Session Management |
| Thời hạn phiên | Không tick "Ghi nhớ": phiên mất khi đóng trình duyệt, tối đa 12 giờ. Có tick: 30 ngày, tự hết sau 7 ngày không dùng | OWASP để mức cụ thể tùy ứng dụng. Mốc NIST cho AAL1 **chưa xác nhận**, kiểm trước khi code |
| Cấp phiên mới | Khi đăng nhập, đổi mật khẩu (đồng thời đăng xuất mọi máy khác), đổi vai | OWASP Session Management |
| Đổi mật khẩu | Phải nhập mật khẩu hiện tại | OWASP Authentication |
| CSRF | Chặn POST/PATCH/DELETE có `Sec-Fetch-Site: cross-site`; trình duyệt không gửi header đó thì kiểm `Origin`; thêm mã chống CSRF lưu trong phiên, gửi qua header `X-CSRF-Token` | OWASP CSRF ("fallback ... mandatory", synchronizer token) |
| Thư viện | Tự viết (khoảng 300 dòng). Không dùng fastapi-users vì dự án này "now in maintenance mode" | README fastapi-users |

CSRF (giả mạo yêu cầu từ trang khác) là kiểu tấn công: trang lạ khiến trình duyệt đang đăng nhập gửi yêu cầu thay bạn.

`SameSite=Lax` thay cho `Strict`: theo OWASP, `Strict` làm người bấm link từ trang khác (ví dụ từ website cửa hàng) tới hệ thống thấy mình chưa đăng nhập. Phần chống CSRF đã có các lớp ở dòng trên.

## 5. Nhật ký thao tác

Bảng `audit_logs`: ai, lúc nào, làm gì, với ai hoặc cái gì, ở workspace nào.

Ghi lại:

- tạo, khóa, xóa tài khoản;
- đặt lại mật khẩu;
- cấp, bỏ quyền admin;
- chuyển workspace;
- tạo, xóa workspace, kho, tài liệu;
- **mọi thao tác của admin chính trong workspace của cửa hàng** (OWASP Multi-Tenant: "audit each one");
- đăng nhập sai bị khóa.

Không ghi mật khẩu hay mã phiên.

## 6. Luồng chính

### 6.1. Lần đầu và admin chính

- Tạo admin chính bằng lệnh trên máy chủ, có hỏi mật khẩu:

  ```powershell
  docker compose exec -it api python -m app.cli tao-admin-chinh
  ```

  Lệnh từ chối nếu đã có admin chính.

- Không dùng cách "người đăng ký đầu tiên là admin". Khi đưa lên mạng ở phần 4, người lạ có thể đăng ký trước bạn.
- Quên mật khẩu admin chính: lệnh `dat-lai-mat-khau`.
- Nâng cấp từ bản hiện tại:
  - migration tạo workspace **"Thời Trang Mây"** chứa kho `thoi-trang-may` cùng 6 tài liệu;
  - hội thoại cũ chưa có chủ; lệnh `tao-admin-chinh` gán chúng cho admin chính.

### 6.2. Cửa hàng A (đúng ví dụ của bạn)

1. Admin chính vào **Quản trị hệ thống → Workspace → Tạo workspace** "Cửa hàng A".
2. Trưởng cửa hàng tự đăng ký (là tài khoản thường). Admin chính tìm tài khoản đó, chọn **Đưa vào workspace: Cửa hàng A**, rồi **Cấp quyền admin**.
3. Trưởng cửa hàng đăng nhập lại, thấy mục **Quản trị** (chỉ có người của cửa hàng A) và trang **Tài liệu** của cửa hàng A.
4. Trưởng cửa hàng **Tạo tài khoản nhân viên**: tên đăng nhập và mật khẩu tạm. Nhân viên bị buộc đổi mật khẩu ở lần đăng nhập đầu.
5. Nhân viên tạo kho, nạp tài liệu, hỏi. Chỉ tìm trong kho của cửa hàng A.
6. Làm tương tự cho cửa hàng B. Cửa hàng B không thấy cửa hàng A ở bất kỳ màn hình hay route nào.

### 6.3. Tài khoản thường

- Đăng ký xong thì **tự đăng nhập**.
- Chỉ dùng được Chat tự do, có giới hạn câu mỗi ngày.
- Không thấy trang Tài liệu hay Quản trị.

## 7. Hạn mức Gemini dùng chung

Mọi cửa hàng dùng chung một API key, nên một cửa hàng (hay người đăng ký tự do) hỏi dồn dập sẽ làm cả hệ thống bị 429.

- **Phần này:** giới hạn số câu trong 24 giờ theo vai (thường 30, thành viên workspace 300, admin chính không giới hạn), chỉnh bằng `DAILY_MESSAGES_USER`, `DAILY_MESSAGES_MEMBER` trong `.env`. Mỗi lần gửi câu hỏi (kể cả Tạo lại) ghi một dòng vào bảng `usage_events` (có RLS theo người dùng). Ban đầu đếm từ bảng `messages`, nhưng xóa hội thoại (xóa luôn tin nhắn) hay bấm Tạo lại (không lưu câu hỏi mới) là lách được; đã sửa 17/12/2026 (migration `c3a8e1f4b2d7`).
- Thêm công tắc `allow_registration` để tắt đăng ký tự do khi cần.
- **Phần 4:** hạn mức theo workspace, trần chi tiêu, và gói trả phí.

## 8. Giao diện

Dùng **ui-ux-pro-max** khi thiết kế và **impeccable** (shape trước khi code, rồi audit và polish sau) khi dựng. Giữ phong cách đã chọn trong `web/DESIGN.md`: nền trắng, chữ và logo đen, viền mảnh, Be Vietnam Pro.

### 8.1. Cuối thanh bên

- **Chưa đăng nhập:** hai nút ngang hàng, **Đăng nhập** (nền đen) và **Đăng ký** (viền). Thanh bên thu gọn thì còn một nút biểu tượng người dùng.
- **Đã đăng nhập:**
  - một dòng gồm ô chữ viết tắt tên, tên hiển thị, và bên dưới là tên workspace kèm nhãn vai;
  - bấm vào mở menu: **Quản trị hệ thống** (chỉ admin), **Đổi mật khẩu**, **Đăng xuất**;
  - admin chính có thêm ô **chọn workspace** đang làm việc.

### 8.2. Hộp thoại Đăng ký / Đăng nhập (Dialog của shadcn)

- **Đăng ký:** Tên hiển thị, Tên đăng nhập, Mật khẩu.
  - Ô mật khẩu có nút hiện/ẩn, nên không cần ô nhập lại.
  - Dưới ô mật khẩu có dòng đếm "12/15 ký tự" và gợi ý dùng cụm từ.
- **Đăng nhập:** Tên đăng nhập, Mật khẩu, ô tick **Ghi nhớ đăng nhập**.
- Hai hộp thoại chuyển qua lại bằng link "Chưa có tài khoản? Đăng ký".
- Theo ui-ux-pro-max:
  - mỗi ô có nhãn thật, không chỉ chữ mờ;
  - lỗi hiện ngay dưới ô (gắn `aria-describedby`);
  - bấm gửi mà lỗi thì con trỏ nhảy về tóm tắt lỗi;
  - nút có trạng thái đang xử lý;
  - **cho dán và cho trình quản lý mật khẩu tự điền** (`autocomplete="username"`, `new-password`, `current-password`).
- Đăng ký thành công: tự đăng nhập, tải lại trang.

### 8.3. Chưa đăng nhập

Màn chat hiện lời chào và hai nút Đăng nhập / Đăng ký thay cho ô nhập, để người lạ không dùng hạn mức Gemini (mục 10).

**Đổi ngày 18/12/2026** (chủ dự án yêu cầu, để nhà tuyển dụng thử được dự án khi deploy): người chưa đăng nhập tự thành **khách dùng thử**, xem mục 12. Màn hình chào chỉ còn hiện khi tắt chế độ dùng thử hoặc api từ chối tạo khách.

### 8.4. Trang Quản trị hệ thống (`/quan-tri`, chỉ admin thấy)

- **Tài khoản:**
  - bảng gồm tên, tên đăng nhập, workspace, vai (nhãn chữ, không chỉ dựa vào màu), trạng thái, lần đăng nhập gần nhất, menu thao tác;
  - có ô tìm kiếm; admin chính có thêm bộ lọc theo workspace;
  - mỗi tài khoản một dòng trong danh sách (không dùng bảng), nên điện thoại không tràn;
  - menu chỉ hiện những thao tác người đó được làm (bảng quyền ở mục 2).
- **Workspace** (chỉ admin chính):
  - danh sách gồm số thành viên, kho, tài liệu;
  - tạo, đổi tên, tạm dừng, xóa. Xóa phải **gõ lại tên workspace** để xác nhận, vì xóa luôn kho trên Google.
  - mục **Chưa gán** chứa các kho trên Google chưa thuộc workspace nào.
- **Nhật ký:** danh sách thao tác, mới nhất ở trên.

## 9. Thay đổi từng khối

| Khối | Thay đổi |
|---|---|
| db | Bảng mới `users`, `sessions`, `workspaces`, `audit_logs`, `usage_events`; cột `workspace_id` ở `stores`, `documents`, `conversations`; `user_id` ở `conversations`; tài khoản Postgres `llm_app` và chính sách RLS (migration) |
| api | `auth` (đăng ký, đăng nhập, đăng xuất, `me`, đổi mật khẩu), `admin/users`, `admin/workspaces`, `admin/audit`; hàm dùng chung xác định người dùng hiện tại; sửa mọi route cũ theo bảng quyền; lệnh `app.cli`; chống CSRF; giới hạn số câu theo vai |
| core | Không đổi (đã nhận danh sách kho theo từng câu hỏi) |
| web | Nút và hộp thoại đăng nhập/đăng ký, menu người dùng, màn chưa đăng nhập, trang Quản trị, ô chọn workspace cho admin chính, trang Tài liệu theo workspace |
| compose, `.env` | Thêm `APP_DB_PASSWORD` (mật khẩu tài khoản `llm_app`); `DATABASE_URL` của api dùng `llm_app`, migration dùng tài khoản chủ bảng |
| eval | `run_eval.py` đăng nhập bằng một tài khoản thành viên Thời Trang Mây (`EVAL_USERNAME`, `EVAL_PASSWORD` trong `.env`) |

### Kiểm tra

- **Ma trận quyền:**
  - mỗi route × mỗi vai (chưa đăng nhập, thường, nhân viên, admin workspace, admin chính) → đúng mã trả về;
  - **người ở cửa hàng A gọi mọi route với id của cửa hàng B → 404.**
- **RLS:** chạy trên Postgres, quên lọc trong code vẫn không thấy dữ liệu workspace khác.
- **Phiên:** khóa tài khoản, đổi vai, đổi mật khẩu thì phiên cũ hết hiệu lực; giới hạn số lần đăng nhập sai; chặn CSRF.
- **Gọi thật:** hai workspace, mỗi bên một kho có câu trả lời khác nhau; hỏi từ A không bao giờ trích file của B.
- **Trình duyệt:** toàn bộ ví dụ ở mục 6.2, đăng xuất rồi đăng nhập tài khoản khác trên cùng máy, giao diện điện thoại.

Ước tính **3–4 ngày**, làm trên nhánh `feature/dang-nhap-phan-quyen`.

## 10. Điểm cần chủ dự án quyết định

Mỗi điểm đều có đề xuất mặc định; nếu bạn không đổi thì làm theo đề xuất.

1. **Người chưa đăng nhập có được chat không?** Đề xuất: **không**, để người lạ không dùng hạn mức Gemini.
2. **Tài khoản thường có được Chat tự do không?** Đề xuất: **có**, giới hạn 30 câu mỗi ngày.
3. **Độ dài mật khẩu tối thiểu:** đề xuất **15 ký tự** theo NIST và OWASP (khi không có xác thực hai lớp), khuyến khích dùng cụm từ như "ao thun may xanh 2026". Có thể hạ xuống 8, nhưng sẽ yếu hơn so với hai nguồn này. *Cập nhật 17/12/2026:* chủ dự án hạ xuống **11** (`PASSWORD_MIN_LENGTH=11` trong `.env`); mặc định trong code vẫn là 15.
4. **Nhân viên có được xóa cả kho không?** Đề xuất: **không**, chỉ admin xóa. Nhân viên vẫn tạo kho, nạp và xóa từng tài liệu.
5. **Có làm lớp RLS của Postgres (lớp 3) không?** Đề xuất: **có**. Đây là lớp chặn cuối khi code có sơ suất. Thêm khoảng nửa ngày, và test phải chạy trên Postgres.

## 11. Đã làm (17/12/2026)

Khác bản thiết kế:

- Giới hạn số câu để trong `.env` thay vì `core/config.toml`: api đếm và chặn, core không biết người dùng.
- `messages` không thêm cột `workspace_id`; RLS lọc qua hội thoại (mục 3, lớp 3).
- Thêm bảng `usage_events` để đếm số câu (mục 7), không đếm từ `messages`.
- Danh sách tài khoản là danh sách dòng, không phải bảng.
- Tài khoản mang mật khẩu tạm chỉ thấy hộp thoại đổi mật khẩu (api trả 403 mọi route khác tới khi đổi).

Đã kiểm:

- api 60 test (SQLite): ma trận quyền theo vai, hai cửa hàng gọi id của nhau → 404, phiên, khóa tài khoản, CSRF. Thử bỏ từng bộ lọc (tài khoản, kho) và bỏ kiểm CSRF thì test báo lỗi.
- Postgres thật bằng tài khoản `llm_app`: không phải superuser, không BYPASSRLS; chưa đặt phạm vi thì không thấy dòng nào; ghi dòng sang workspace khác bị chặn; không đọc được `alembic_version`.
- Gọi Gemini thật với hai cửa hàng, mỗi bên một kho riêng: hỏi từ cửa hàng này không trích file của cửa hàng kia.
- Trình duyệt: khách, đăng ký (lỗi từng ô, tự đăng nhập), tài khoản thường chỉ Chat tự do, nhân viên hỏi tài liệu và không có Xóa kho, admin chính chọn workspace, tạo cửa hàng và tài khoản, cấp quyền admin, mật khẩu tạm bắt đổi, admin cửa hàng chỉ thấy người của mình, xóa cửa hàng phải gõ tên, điện thoại 375px.

## 12. Khách dùng thử (18/12/2026)

Đảo lại điểm "khách không chat" ở mục 10 theo yêu cầu chủ dự án. Chủ dự án chọn: mỗi khách một cửa hàng riêng, có kho mẫu chỉ đọc, giới hạn vừa phải, cho bật Tìm web như tài khoản thường.

- **Mô hình:** `POST /api/auth/guest` tạo tài khoản `khach-xxxxxxxx` (`users.is_guest`, mật khẩu ngẫu nhiên không ai biết, không đăng nhập lại bằng tên được) và cửa hàng `Khách xxxxxxxx` (`workspaces.is_guest`), khách là admin cửa hàng đó; phiên dài như "Ghi nhớ". Mọi lớp tách dữ liệu ở mục 3 (lọc theo workspace, RLS, chỉ gửi kho của workspace cho Gemini) áp dụng y như cửa hàng thật, nên không cần đường đi riêng.
- **Vai `guest`:** `is_admin` của cửa hàng mình (tạo, xóa kho), nhưng không vào được `/api/admin/*` (chỉ kiểm vai admin chính, admin cửa hàng), không đổi mật khẩu.
- **Kho mẫu:** `workspaces.is_demo` (admin chính bật ở mục Cửa hàng). Ở chế độ Tài liệu, api gửi cho core các kho đang bật của khách cộng các kho đang bật của cửa hàng mẫu. Chỉ khách có thêm kho mẫu; nhân viên cửa hàng vẫn chỉ tìm kho của mình. `GET /api/documents/demo` cho khách xem danh sách tệp mẫu.
- **Giới hạn** (`.env`, mặc định ở `api/app/config.py`): số câu mỗi khách và trần chung của mọi khách (đếm trong `usage_events`), số kho, số tệp, MB mỗi tệp, tổng MB của mọi khách (giữ dưới 1 GB lưu trữ miễn phí của File Search), số khách mới mỗi IP mỗi giờ.
- **Tự dọn:** api chạy nền mỗi giờ (lần đầu lúc khởi động), xóa khách có phiên dùng gần nhất cũ hơn `GUEST_RETENTION_DAYS`: kho trên Google trước, lỗi thì để lần sau; rồi cửa hàng (khóa ngoại xóa kho, tài liệu, hội thoại) và tài khoản.
- **Trang Quản trị** không liệt kê khách và cửa hàng của khách, không sửa được chúng (404). Thao tác của khách không ghi nhật ký quản trị (`audit` bỏ qua khách), để nhiều khách không làm ngập nhật ký.
- **Gửi song song:** "kiểm giới hạn rồi ghi" (tạo kho, nạp tệp) của khách chạy trong một khóa (`guests.limit_guard`), vì giao diện gửi nhiều tệp cùng lúc và không khóa thì mọi yêu cầu cùng lọt qua giới hạn (rà soát 18/12 tìm ra: 6 tệp song song lọt qua giới hạn 2). Khóa trong bộ nhớ, đúng khi api chạy một tiến trình.
- **Câu hỏi gợi ý** (`GUEST_SAMPLE_QUESTIONS`) viết theo kho mẫu: api trả cho khách và người thuộc cửa hàng mẫu, cửa hàng khác không có.
- **Chưa xác nhận:** tài liệu Google không ghi giới hạn số File Search store mỗi dự án; trần `GUEST_TOTAL_MB` và tự dọn giữ số kho nhỏ.
- **Khác:** tài khoản thường tự đăng ký vẫn chỉ Chat tự do, trong khi khách có cả chế độ Tài liệu.

## Nguồn

- OWASP Cheat Sheets:
  - Password Storage: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
  - Session Management: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
  - CSRF Prevention: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
  - Authentication: https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html
  - Multi-Tenant Security: https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html
  - IDOR Prevention: https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html
  - Authorization: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- NIST SP 800-63B-4: https://pages.nist.gov/800-63-4/sp800-63b.html
- FastAPI, mật khẩu với pwdlib: https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/
- FastAPI, `APIKeyCookie`: https://fastapi.tiangolo.com/reference/security/
- pwdlib: https://frankie567.github.io/pwdlib/
- fastapi-users (đang ở chế độ chỉ bảo trì): https://github.com/fastapi-users/fastapi-users
- Gemini File Search (tên kho có phạm vi toàn cục, dung lượng tính theo dự án, kho nên dưới 20 GB): https://aistudio.google.com/docs/file-search
