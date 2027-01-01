# Thiên Đạo — Immortal Dynasties

Prototype cho một lớp mod chiến lược tu tiên trên Vạn Kiếp Tu Tiên: mô phỏng quyền lực, quan hệ, khế ước, kinh tế và truyền thừa thay vì chỉ quản lý tông môn.

## Trạng thái hiện tại

- GDD định hướng v0.1, checklist technical spike và scaffold Mod API v1 đã có trong `docs/` và `mod/`.
- Lõi vertical slice là mô phỏng Python độc lập với game, chưa kết nối API hoặc sửa save của Vạn Kiếp Tu Tiên.
- `mod/` chứa Mod API v1 L1 core `0.3.0`: lifecycle/module registry, cấu hình read-only, canonical `run.npc` entity registry, entity/player lifecycle sync, clock và duplicate guard, consistency checks, bounded error log/performance metrics, native inspection và draft `modData` không mutate live state. Các action gồm `thien_dao:inspect`, `thien_dao:draft`, `thien_dao:core-sync`, `thien_dao:core-report` và spike cũ `thien_dao:spike`. Manifest nhắm game `0.3.7a`; chưa ghi save thật.
- Prototype có bounded history/world events và quiet time-skip; active economy, war, contract và seclusion vẫn được mô phỏng theo từng năm.
- `docs/P0_EVIDENCE.md` ghi nguồn công khai, commit pin và các hạng mục P0 còn cần runtime/save thật; chưa có bằng chứng game live.
- Đã có policy engine, council vote, tribute cap và production reserve; chính sách tác động tới kinh tế và bất mãn.
- Đã có đàm phán khế ước: NPC chấp nhận hoặc từ chối dựa trên lợi ích và quan hệ.
- Đã có phân quyền thừa kế, tính chính danh và hội đồng công nhận kế vị.
- Đã có mục tiêu cá nhân và ký ức NPC; hoàn thành mục tiêu tạo thay đổi thực tế về năng lực và quan hệ.
- Đã có giải quyết xung đột tông môn–gia tộc: theo tông môn, theo gia tộc, hòa giải hoặc phản tông.
- Đã có tán tu: affiliation độc lập, nhóm liên kết lỏng, ảnh hưởng thế giới và save/load; không chịu lệnh hoặc chính trị tông môn.
- Đã có Foundation of Society: social role đa vai trò, personal contract, favor, world feed và personal legacy; vẫn là prototype Python.
- Đã có R2.2 Reputation and Favors: danh vọng theo chiều/phạm vi, lan truyền qua nhân chứng có delay, danh hiệu và social attitude tác động quyết định NPC.
- Đã có R2.3 Companions and Patrons: party có consent/rời đội, party task do thành viên chấp nhận và patron influence từ personal contract.
- Đã có R2.5 Lords and Elders: ElderSeat theo domain/nhiệm kỳ, council theo lĩnh vực, delegation theo ghế và tự thu hồi khi hết hạn.
- Đã có R3.0 Immortal Industry: recipe, production batch, kho cá nhân/branch, tiêu hao input, output khi hoàn thành và hoàn trả khi hủy/thất bại.
- Đã có R3.5 Mountains and Rivers / logistics: trade route giữa sect/clan/branch/cá nhân, shipment do owner hoặc leader có thẩm quyền thực hiện, có tiến độ và hoàn trả khi hủy/thất bại; save ghi tạm rồi atomic replace và có backup recovery.
- Đã có R4.0 Age of Conquest: war objective, supply logistics và mercenary contract có consent/thanh toán qua treasury.
- Đã có R5.0 Immortal Dynasties trong prototype: clan assets/ledger, hôn nhân liên clan cần cả hai bên chấp nhận, gia phả nhiều thế hệ, bloodline kế thừa, gia pháp, kế vị và chia di sản có bảo toàn tài sản; chuyển tán tu sang clan làm sạch group identity và leadership.
- Đã có army–vassal prototype: army có owner/commander/troops/equipment/supplies/morale, tuyển quân qua treasury, tiếp tế và giải tán hoàn trả; vassal contract có consent, tribute, military obligation, consent riêng cho từng war call và deterrence report.
- Đã có ủy quyền và thu hồi quyền; quyền lãnh đạo được ủy quyền sẽ điều khiển nhiếp chính khi người chơi bế quan.
- Đã có Order System: NPC nhận hoặc từ chối lệnh, tiến triển theo năng lực và hoàn thành tạo hiệu ứng thật.
- Đã có lãnh địa với công trình, chuyên môn, sản xuất linh thảo và suy kiệt tài nguyên.
- Đã có chiến tranh với faction ngoài, hỗ trợ đan dược, loot và tổn thất military.
- Đã có tình báo: secrets bị che cho tới khi lệnh gather_intelligence hoàn thành.
- Đã có ngoại giao: quà tặng cải thiện attitude, ký hòa bình và kết liên minh; liên minh chặn khai chiến.
- Đã có Đạo Mạch: đăng ký sư đồ, ảnh hưởng theo nhánh, kích hoạt phe phái và cộng chính danh khi kế thừa cùng đạo mạch.
- Đã có vòng đời thế lực với vitality, stability, suy tàn, diệt vong, phục hưng và hưng thịnh.
- Chưa có cơ chế nào được khẳng định là tương thích với game cho tới khi technical spike hoàn tất.

## Chạy kiểm tra

Yêu cầu Python 3.10 trở lên, không cần cài dependency.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 examples/vertical_slice.py
PYTHONPATH=src python3 examples/succession.py
PYTHONPATH=src python3 examples/goals.py
PYTHONPATH=src python3 examples/conflict.py
PYTHONPATH=src python3 examples/delegation.py
PYTHONPATH=src python3 examples/orders.py
PYTHONPATH=src python3 examples/territory.py
PYTHONPATH=src python3 examples/war.py
PYTHONPATH=src python3 examples/intelligence.py
PYTHONPATH=src python3 examples/diplomacy.py
PYTHONPATH=src python3 examples/lineage.py
PYTHONPATH=src python3 examples/lifecycle.py
PYTHONPATH=src python3 examples/tan_tu.py
PYTHONPATH=src python3 examples/living_cultivation_world.py
PYTHONPATH=src python3 examples/reputation.py
PYTHONPATH=src python3 examples/companions.py
PYTHONPATH=src python3 examples/elders.py
PYTHONPATH=src python3 examples/industry.py
PYTHONPATH=src python3 examples/logistics.py
PYTHONPATH=src python3 examples/war_logistics.py
PYTHONPATH=src python3 examples/dynasties.py
PYTHONPATH=src python3 examples/family_tree.py
PYTHONPATH=src python3 examples/army_vassal.py
```

## Kiểm tra Mod API v1 spike

Yêu cầu Node.js 22 trở lên:

```bash
cd mod
npm test
npm run check
```

Test dùng mock game; chưa thay thế kiểm chứng trên game/save thật.

## Cấu trúc

```text
mod/mod.yaml                Khai báo Mod API v1
mod/main.js                 Entry đăng ký mod
mod/src/core/               Mod foundation, native adapter và technical spike
mod/test/                   Test Node với mock game
docs/GDD.md                 Thiết kế gameplay và dữ liệu đề xuất
docs/TECHNICAL_SPIKE.md     Các giả định cần kiểm chứng với game
src/thien_dao/kernel/       Constants dùng chung và atomic JSON persistence
src/thien_dao/l1_social/    Social models và mixin: identity, party, power, intelligence, quan hệ, khế ước, authority, ownership, reputation, memory
src/thien_dao/l2_simulation/ Simulation models và mixin: economy, army, orders, diplomacy, political simulation, dynasty, scheduler và chronicle
src/thien_dao/l3_views/     Read-only personal, organization và world projections
src/thien_dao/l4_content/   Data-only content packs cho ba playstyle
src/thien_dao/models.py     Façade tương thích cho các import cũ
src/thien_dao/simulation.py Vòng lặp mô phỏng, quyền lực, chính trị và kế nhiệm
docs/ARCHITECTURE.md        Ranh giới L0–L4, dependency và lộ trình refactor
tests/                      Kiểm tra vertical slice và architecture
examples/vertical_slice.py  Kịch bản bế quan 50 năm
examples/succession.py      Kịch bản phân quyền thừa kế và kế vị
examples/goals.py           Kịch bản mục tiêu cá nhân và ký ức NPC
examples/conflict.py        Kịch bản xung đột tông môn–gia tộc
examples/delegation.py      Kịch bản ủy quyền và nhiếp chính
examples/orders.py          Kịch bản giao lệnh cho NPC
examples/territory.py       Kịch bản lãnh địa, công trình và suy kiệt
examples/war.py             Kịch bản khai chiến và hỗ trợ đan dược
examples/intelligence.py    Kịch bản thu thập và mở khóa tình báo
examples/diplomacy.py       Kịch bản quà tặng, hòa bình và liên minh
examples/lineage.py         Kịch bản Đạo Mạch và ảnh hưởng sư đồ
examples/lifecycle.py       Kịch bản vòng đời và phục hưng thế lực
examples/tan_tu.py          Kịch bản tán tu độc lập và nhóm liên kết lỏng
examples/living_cultivation_world.py  Một đời tán tu với xã hội, khế ước và di sản
examples/reputation.py              Danh vọng theo phạm vi, danh hiệu và quyết định NPC
examples/companions.py              Party có consent, task tập thể và patron influence
examples/elders.py                  ElderSeat theo domain, council và hết nhiệm kỳ
examples/industry.py                Recipe, kho cá nhân và production batch
examples/logistics.py               Trade route và shipment giữa cá nhân/branch
examples/war_logistics.py           War objective, supply và mercenary contract
examples/dynasties.py               Clan assets, marriage, heir và clan succession
examples/family_tree.py             Gia phả, bloodline nhiều thế hệ và gia pháp
examples/army_vassal.py             Army, vassal contract, war và deterrence
```

## Nguyên tắc thiết kế

- Game gốc quản lý thực thể; Thiên Đạo quản lý quan hệ, quyền hạn và hoạt động phối hợp.
- Chức vụ không đồng nghĩa với quyền lực thực tế.
- Tông môn, gia tộc, tán tu và đạo mạch là các hệ thống giao thoa nhưng độc lập.
- Không tạo vật phẩm từ hư không; mọi thay đổi tài sản đi qua nhật ký giao dịch.
- Người chơi ra chính sách và ủy quyền, không phải thao tác từng NPC.
