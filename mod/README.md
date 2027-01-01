# Thiên Đạo — Mod API v1 L1 Core

## Phát hiện từ nguồn công khai

- Game **Vạn Kiếp Tu Tiên / Myriad Fates: Path to Immortality** có **Mod API v1**.
- Mod mẫu `thaiho110/vktt-trainer-mod` dùng `mod.yaml`, `main.js` ES module, `mod.addAction`, `mod.log`, `mod.ui.toast`, `tuTien.state().run.nhanVat` và `env.run.nhanVat` trong action.
- Bundle nghiên cứu `TD_GAME_API_RESEARCH.zip` là bản **0.3.7a**, API **1**; bảng dữ liệu `tu-tien-bang-0.3.7d.zip` là bản **0.3.7d**. Đây là bằng chứng source/data, chưa phải xác nhận một save đang chạy.
- Manifest hiện nhắm `game_version: 0.3.7a`. Cần kiểm tra build đang chạy trước khi cài mod thật.

Nguồn tham khảo:
- [vktt-trainer-mod](https://github.com/thaiho110/vktt-trainer-mod)
- [Nghich-Thien-Cai-Menh](https://github.com/manhvile/Nghich-Thien-Cai-Menh)
- [Trang game](https://van-kiep-tu-tien.vuhaiquan2k1.workers.dev/)

Đã đối chiếu thêm source ở commit pin trong [P0 evidence](../docs/P0_EVIDENCE.md): có candidate `run.npc`, `run.family.members`, `run.modData`, NPC `parents/generation` và character snapshot. Đây chỉ là bằng chứng source; full save thật, quyền ghi, migration, time skip và runtime compatibility vẫn chưa được xác minh.

## Cấu trúc mod

```text
mod.yaml                      Khai báo id, api_version, game_version và script
main.js                       Đăng ký mod vào window.tuTienMods với boot/ready
src/core/runtime.js           Composition root và lifecycle của mod
src/core/core.js              L1 core composition và read-only sync/report
src/core/lifecycle.js         Boot/ready/destroy idempotent và cleanup
src/core/module-registry.js   Module dependencies, start/stop và retry
src/core/config.js            Cấu hình read-only và giới hạn inspection
src/core/registry.js          Entity registry chỉ đọc canonical run.npc
src/core/entity-lifecycle.js  Đồng bộ NPC/player reference và thay đổi
src/core/clock.js             Nhận biết thời gian và chặn backwards/duplicate
src/core/processing-guard.js  Bounded duplicate-processing guard
src/core/consistency.js       Kiểm tra identity, inventory và modData
src/core/diagnostics.js       Bounded error/info log
src/core/performance.js       Bounded timing metrics cho explicit operations
src/core/persistence.js       Đọc/migrate modData trên draft, không ghi live state
src/core/inspect.js           Inspection cũ và native inspection read-only
src/core/actions.js           Actions inspect, draft, core-sync và core-report
src/core/game.js              Adapter đọc run, nhân vật, kho, NPC, log và toast
src/core/spike.js             Technical spike cũ và action thien_dao:spike
test/                         Test Node dùng mock game, không cần dependency
```

## Phạm vi hiện tại

- `boot`/`ready` được bảo vệ khỏi đăng ký lặp; `destroy` chạy cleanup theo thứ tự ngược và idempotent.
- Module registry hỗ trợ dependency order, phát hiện cycle/missing dependency và retry khi boot thất bại.
- `thien_dao:inspect` đọc `run.nhanVat`, `run.npc`, inventory và candidate time fields; registry giới hạn mặc định tối đa 500 entry và báo `truncated` khi bị cắt.
- `run.npc` là canonical collection cho registry mới. `npcList` và `nhanVatKhac` chỉ được giữ trong inspection cũ như diagnostic, không được coi là API đã xác nhận.
- Entity lifecycle theo dõi thêm/cập nhật/xóa NPC và thay đổi player bằng stable ID; khi inspection bị cắt hoặc thiếu collection, nó không suy ra removal/death.
- Clock đọc `run.nam` và candidate time fields; duplicate sample và backwards year bị chặn cho tới khi core được reset ở biên save/load.
- Consistency checker báo identity, inventory và modData schema vấn đề; error log và performance meter đều có giới hạn bộ nhớ.
- `thien_dao:core-sync` và `thien_dao:core-report` chỉ tạo báo cáo read-only, không quét NPC mỗi khung hình.
- `thien_dao:draft` đọc `run.modData.thien_dao`, migrate schema trên bản clone và báo `live_unchanged`; không tạo `modData`, không ghi state và không gọi save.
- `thien_dao:spike` được giữ để tương thích regression cũ; nó chỉ clone inventory và không ghi save thật.
- Chưa có bằng chứng ID ổn định qua reload, NPC ngoài phạm vi người chơi, migration save thật, time skip hoặc tương thích với mod khác.

## Chạy kiểm tra

Yêu cầu Node.js 22 trở lên:

```bash
cd mod
npm test
npm run check
```

Test dùng mock game; chưa thay thế kiểm chứng trên game/save thật.

## Đóng gói

Chỉ đóng gói `mod.yaml`, `main.js`, `src/` vào ZIP để cài qua **Cấu hình → Mods** của game. Không đóng gói `test/`, `node_modules/` hoặc `dist/`. Cần sao lưu save trước khi thử mod thật.
