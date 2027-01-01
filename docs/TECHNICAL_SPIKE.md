# Technical Spike — Vạn Kiếp Tu Tiên

## Mục tiêu

Xác minh những năng lực tối thiểu trước khi xây thêm module. Tất cả mục dưới đây đang ở trạng thái **chưa kiểm chứng trên game thật**.

Đã có [bằng chứng source công khai và commit pin](P0_EVIDENCE.md); source evidence không thay thế runtime verification và P0 vẫn chưa hoàn tất.

## Scaffold P0 đã có

`mod/` là spike Mod API v1 tối thiểu: khai báo `mod.yaml`, đăng ký `main.js`, adapter đọc `run.nhanVat`/`tuiDo`, action `thien_dao:spike` và test Node với mock game.

Spike hiện chỉ chứng minh trong mock: đọc kho, tạo draft thay đổi và giữ state gốc không đổi. Inspector mới thêm báo cáo candidate identity, số lượng NPC theo `npc`/`npcList`/`nhanVatKhac` và candidate time fields; `getInventory` không tự tạo `tuiDo` khi đọc.

### Bằng chứng mock đã có

- Ưu tiên `id`, `nhanVatId`, `npcId` hoặc collection key; không suy ra ID từ `ten`/tên hiển thị và deduplicate NPC count giữa các collection.
- Phát hiện candidate time fields mà không đọc/ghi giá trị thời gian thật.
- Kiểm tra inspection và draft transaction không làm thay đổi state mock.
- Prototype Python có regression so sánh quiet time-skip với annual baseline và giới hạn history/world events; đây vẫn chỉ là bằng chứng mock/prototype, không phải kết quả trên game thật.

Các kết quả này chưa chứng minh định danh NPC ổn định qua reload, NPC được duy trì ngoài phạm vi người chơi, chuyển khu vực, bế quan, tua thời gian, save migration hoặc tương thích phiên bản game. Các mục đó vẫn là `cần thử thêm` trên game thật.

| Câu hỏi | Bằng chứng cần có | Phương án nếu không hỗ trợ |
|---|---|---|
| NPC có định danh ổn định không? | ID không đổi qua reload và cập nhật | Tạo mapping ổn định do mod quản lý |
| NPC ngoài phạm vi người chơi có được duy trì không? | Kiểm tra NPC không thuộc save slot chính | Giới hạn mô phỏng hoặc dùng đại diện tổng hợp |
| NPC có bị xóa/tái tạo khi chuyển khu vực không? | So sánh trước/sau chuyển khu vực | Khôi phục từ snapshot mod |
| Đọc/ghi NPC, kho và tài sản | Spike đọc/ghi một NPC và một vật phẩm | Dùng adapter riêng cho từng năng lực |
| Yêu cầu NPC hành động | Quan sát hành động do mod kích hoạt | Dùng sự kiện/gameplay root thay thế |
| Quản lý kho tổ chức | Kiểm tra không nhân bản vật phẩm | Chỉ ghi nhật ký, không tạo vật phẩm |
| Quyền sở hữu và quan hệ tổ chức | Đọc/ghi quan hệ mà game gốc không dùng | Lưu trong dữ liệu mở rộng |
| Bế quan và tua thời gian | Kiểm tra tick, offline và thời gian nhảy | Dùng event-driven simulation và time skip |
| Tiếp tục sau tọa hóa/phi thăng | Kiểm tra kịch bản nhân vật chính kết thúc | Cho phép thế lực tiếp tục bằng thực thể đại diện |
| Dữ liệu mở rộng qua cập nhật | Test migration với hai phiên bản save | Versioned schema và backup bắt buộc |

## Spike tối thiểu

1. Đọc một NPC và in định danh, cảnh giới, kho đồ.
2. Tạo một giao dịch tài sản có hoàn tác và đối soát.
3. Tạo một quan hệ tổ chức do mod quản lý.
4. Chuyển khu vực rồi kiểm tra NPC còn tồn tại không.
5. Mô phỏng nhảy 50 năm mà không tạo hàng triệu thao tác không cần thiết.
6. Save, tải và kiểm tra không nhân bản vật phẩm.

## Ranh giới prototype hiện tại

Prototype Python chỉ chứng minh vòng lặp thiết kế, gồm cả social role, personal contract, favor, world event, personal legacy, scoped reputation, titles, parties, patron influence, elder seats, craft recipes, production batches, trade routes, shipments, war objectives, supply logistics, mercenary contracts, clan assets/ledger, inter-clan marriage, full prototype family links/multigenerational bloodlines/family laws, clan succession/lifecycle, armies, vassal contracts và deterrence. Nó không đọc, ghi hoặc sửa game/save thật và không tuyên bố tương thích với Vạn Kiếp Tu Tiên. Scaffold `mod/` hiện cũng chỉ được kiểm tra bằng Node mock; cần chạy trong game thật trước khi kết luận API hỗ trợ.

## Definition of done cho spike

- Mỗi câu hỏi có kết quả `hỗ trợ`, `hỗ trợ một phần`, `không hỗ trợ` hoặc `cần thử thêm`.
- Có bằng chứng từ test hoặc log, không chỉ giả định.
- Có phương án dự phòng cho năng lực không hỗ trợ.
- GDD v1.0 chỉ được khóa sau khi các ranh giới kỹ thuật được ghi nhận.
