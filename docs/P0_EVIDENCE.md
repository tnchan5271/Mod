## P0 evidence — nguồn công khai và ranh giới xác minh

**Trạng thái:** đã thu thập bằng chứng source; **chưa hoàn tất kiểm chứng API/save trên game thật**. Không có game runtime, full save thật hoặc log runtime trong sandbox. Không commit save thật hoặc dữ liệu nhạy cảm.

### Nguồn đã đối chiếu

- [vktt-trainer-mod — npc.js](https://github.com/thaiho110/vktt-trainer-mod/blob/af9655763092981e49d4db2bb4804e6b2e7b333a/src/core/npc.js), commit `af9655763092981e49d4db2bb4804e6b2e7b333a`.
- [vktt-trainer-mod — snapshot.js](https://github.com/thaiho110/vktt-trainer-mod/blob/af9655763092981e49d4db2bb4804e6b2e7b333a/src/core/snapshot.js), cùng commit.
- [Nghich-Thien-Cai-Menh v4.9.0 — main.js](https://github.com/manhvile/Nghich-Thien-Cai-Menh/blob/e9a3d25ce524d354437c5f5f4d221a2e68e9d67e/releases/v4.9.0/main.js), commit `e9a3d25ce524d354437c5f5f4d221a2e68e9d67e`.
- [Nghich-Thien-Cai-Menh — README](https://github.com/manhvile/Nghich-Thien-Cai-Menh#readme): tài liệu bản API `0.3.6e` và nhiều ghi chú “chưa kiểm thử trực tiếp trên game live”.

### Bằng chứng source có thể dùng cho thiết kế adapter

| Hạng mục | Bằng chứng source | Giới hạn bắt buộc |
|---|---|---|
| Nhân vật chính và NPC | Code đọc `run.nhanVat` và `run.npc`; trainer có `knownNpcIds(run)` | Chưa chứng minh ID ổn định sau reload, chuyển khu vực hoặc migration |
| Gia phả native | Trainer đọc `run.family.members`, NPC `parents`, `generation`, `danhPhan`; mod mẫu đọc `run.birth` và các nhánh gia đình | Chưa chứng minh schema đầy đủ, quyền ghi hoặc cách game duy trì quan hệ qua thế hệ |
| Dữ liệu mở rộng | Mod mẫu đọc/ghi `run.modData` | Chưa chứng minh đầy đủ save migration, backup và tương thích phiên bản |
| Huyết mạch | Mod mẫu đề cập `kinhMach.huyetGoc` và `kinhMach.huyetThem` | Chưa xác nhận ý nghĩa, giới hạn và API ghi an toàn của từng field |
| Danh tính NPC | Mod mẫu dùng `run.seed`, `run.kiep`, NPC `goc`, `namSinh` để khoá danh tính | Chưa chứng minh bộ khoá này đủ cho mọi NPC/save |
| Thời gian | Code đọc `run.nam` và candidate time fields | Chưa có bằng chứng API tua 50 năm hoặc xử lý offline/time skip |
| Ảnh chụp nhân vật | Trainer `snapshot.js` tạo JSON cho `run.nhanVat` và lưu slot trong `localStorage` | Đây là character snapshot, **không phải full game save**; không đủ để kết luận save/load toàn cục an toàn |
| Ghi draft | Mod mẫu dùng `tt.game.dev(ctx => ...)` và một số API core | Chưa chứng minh quyền ghi trên game thật, hoàn tác hoặc chống nhân bản tài sản |

### P0 còn phải làm trên runtime thật

1. Ghi nhận game version/build và một full save đã được người sở hữu xuất, đã loại thông tin cá nhân/credential.
2. Đối chiếu schema `run`, `npc`, `family`, `birth`, `modData`, inventory và time fields trên runtime; lưu log đọc, không lưu save vào repo.
3. Thử ID NPC qua reload, chuyển khu vực, đổi kiếp và cập nhật mod; ghi rõ trường hợp ID đổi.
4. Thử export/import full save trên bản sao, đối soát số lượng vật phẩm/tài sản trước–sau và khôi phục khi schema lỗi.
5. Thử bế quan, offline và tua thời gian với event-driven simulation; đo số thao tác thay vì giả định.
6. Chỉ sau khi các bước trên có bằng chứng runtime mới được đổi trạng thái từ `cần thử thêm` sang `hỗ trợ` hoặc `hỗ trợ một phần`.

Cho tới khi có các bằng chứng này, P0 vẫn là **chưa hoàn tất** và prototype không tuyên bố tương thích với Vạn Kiếp Tu Tiên.
