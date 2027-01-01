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

## Cấu trúc mod

```text
mod.yaml          Khai báo id, api_version, game_version và script
main.js           Đăng ký mod vào window.tuTienMods với boot/ready
src/core/game.js  Adapter đọc run, nhân vật, kho, NPC, log và toast
src/core/spike.js Spike read-only/draft và action thien_dao:spike
test/             Test Node dùng mock game, không cần dependency
```

## Phạm vi spike hiện tại

- Đọc `run.nhanVat` và `tuiDo` nếu có.
- Tạo bản draft của kho, kiểm tra draft thay đổi nhưng state thật không đổi.
- Đăng ký action `thien_dao:spike` và log report.
- Chưa ghi save thật, chưa xác nhận danh sách NPC ngoài phạm vi người chơi, chưa kiểm tra migration và tua 50 năm trên game thật.

## Chạy kiểm tra

Yêu cầu Node.js 22 trở lên:

```bash
cd mod
npm test
npm run check
```

## Đóng gói

Chỉ đóng gói `mod.yaml`, `main.js`, `src/` vào ZIP để cài qua **Cấu hình → Mods** của game. Không đóng gói `test/`, `node_modules/` hoặc `dist/`. Cần sao lưu save trước khi thử mod thật.
