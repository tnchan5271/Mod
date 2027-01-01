# Thiên Đạo — Mod API v1 Technical Spike

## Phát hiện từ nguồn công khai

- Game **Vạn Kiếp Tu Tiên / Myriad Fates: Path to Immortality** có **Mod API v1**.
- Mod mẫu `thaiho110/vktt-trainer-mod` dùng `mod.yaml`, `main.js` ES module, `mod.addAction`, `mod.log`, `mod.ui.toast`, `tuTien.state().run.nhanVat` và `env.run.nhanVat` trong action.
- Mod `manhvile/Nghich-Thien-Cai-Menh` đối chiếu API bản `0.3.6e`; trainer mẫu khai `game_version: 0.3.6`.
- Trang game chỉ trả khung JavaScript khi mở trực tiếp, nên chưa đủ để xác nhận toàn bộ API NPC, kho, save và thời gian.

Nguồn tham khảo:
- [vktt-trainer-mod](https://github.com/thaiho110/vktt-trainer-mod)
- [Nghich-Thien-Cai-Menh](https://github.com/manhvile/Nghich-Thien-Cai-Menh)
- [Trang game](https://van-kiep-tu-tien.vuhaiquan2k1.workers.dev/)

Đã đối chiếu thêm source ở commit pin trong [P0 evidence](../docs/P0_EVIDENCE.md): có candidate `run.npc`, `run.family.members`, `run.modData`, NPC `parents/generation` và character snapshot. Đây chỉ là bằng chứng source; full save thật, quyền ghi, migration, time skip và runtime compatibility vẫn chưa được xác minh.

## Cấu trúc mod

```text
mod.yaml          Khai báo id, api_version, game_version và script
main.js           Đăng ký mod vào window.tuTienMods với boot/ready
src/core/game.js  Adapter đọc run, nhân vật, kho, NPC, log và toast
src/core/inspect.js Read-only identity, NPC collection và time-field report
src/core/spike.js Spike read-only/draft và action thien_dao:spike
test/             Test Node dùng mock game, không cần dependency
```

## Phạm vi spike hiện tại

- Đọc `run.nhanVat` và `tuiDo` nếu có; không tự tạo `tuiDo` khi đọc.
- Ghi nhận candidate identity (`id`, `nhanVatId`, `npcId`), đếm các collection `npc`, `npcList`, `nhanVatKhac` và phát hiện candidate time fields.
- Tạo bản draft của kho, kiểm tra draft thay đổi nhưng state thật không đổi.
- Đăng ký action `thien_dao:spike` và log report.
- Kết quả inspection hiện chỉ là bằng chứng mock; chưa xác nhận ID ổn định qua reload, NPC ngoài phạm vi người chơi, migration hoặc tua 50 năm trên game thật.
- Chưa ghi save thật.

## Chạy kiểm tra

Yêu cầu Node.js 22 trở lên:

```bash
cd mod
npm test
npm run check
```

## Đóng gói

Chỉ đóng gói `mod.yaml`, `main.js`, `src/` vào ZIP để cài qua **Cấu hình → Mods** của game. Không đóng gói `test/`, `node_modules/` hoặc `dist/`. Cần sao lưu save trước khi thử mod thật.
