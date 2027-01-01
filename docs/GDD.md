# Thiên Đạo — Immortal Dynasties

## Game Design Document v0.1

**Trạng thái:** định hướng cho vertical slice; chưa khóa khi chưa hoàn tất technical spike.

> Tu vi quyết định ngươi có thể sống bao lâu.
>
> Quyền lực quyết định ngươi có thể thống trị bao xa.
>
> Nhân mạch quyết định ngươi có thể ảnh hưởng đến bao nhiêu người.
>
> Tự do quyết định ngươi có thể sống theo ý mình đến mức nào.
>
> Truyền thừa quyết định những gì còn tồn tại sau khi ngươi rời đi.

## 1. Tầm nhìn

Thiên Đạo là một lớp mô phỏng chiến lược trên Vạn Kiếp Tu Tiên. Người chơi không chỉ phát triển một nhân vật mà xây dựng một thực thể có lịch sử, lợi ích, mâu thuẫn và khả năng tồn tại độc lập với người sáng lập.

Mục tiêu không phải bê nguyên phong kiến phương Tây vào tu tiên. Một Hóa Thần sống hàng nghìn năm phải có cách hành xử khác một quốc vương phàm nhân.

### Independent Playstyle Viability

Mỗi hệ thống lớn phải trả lời bốn câu hỏi trước khi được coi là hoàn thiện:

1. Người sở hữu thế lực sử dụng hệ thống này như thế nào?
2. Thành viên bình thường của thế lực trải nghiệm nó ra sao?
3. Tán tu tương tác với nó như thế nào?
4. Nếu người chơi không tham gia, hệ thống có còn tạo ảnh hưởng đến thế giới không?

Không có phong cách chơi nào bắt buộc kết thúc bằng chức chưởng môn.

## 2. Tám trụ cột

| Trụ cột | Hệ thống | Câu hỏi thiết kế |
|---|---|---|
| 01 | Nhân vật và quan hệ | NPC là một cá thể có lịch sử không? |
| 02 | Quyền lực và chính trị | Ai thực sự kiểm soát thế lực? |
| 03 | Gia tộc và truyền thừa | Cơ nghiệp có vượt qua nhiều thế hệ không? |
| 04 | Lãnh thổ và tài nguyên | Nền tảng vật chất đến từ đâu? |
| 05 | Kinh tế và sản xuất | Ai sở hữu và phân phối thứ được tạo ra? |
| 06 | Quân sự và hậu cần | Thế lực bảo vệ và mở rộng bằng cách nào? |
| 07 | Ngoại giao và trật tự | Quan hệ giữa các thế lực được duy trì ra sao? |
| 08 | Thiên vận và lịch sử | Thế giới có tự vận hành không? |

## 3. Quyền lực thực tế

Chức vụ chỉ là một nguồn quyền lực. Mỗi NPC có thể sở hữu sáu nguồn:

| Nguồn | Ý nghĩa |
|---|---|
| `cultivation` | Cảnh giới và chiến lực cá nhân |
| `office` | Chức vụ và quyền hạn hợp pháp |
| `wealth` | Tài sản, linh mạch và cơ sở sản xuất |
| `military` | Quân đoàn, hộ vệ và chiến tu |
| `relationships` | Đệ tử, thân tộc, bằng hữu và đồng minh |
| `doctrine` | Công pháp, truyền thừa và uy vọng chính danh |

Ảnh hưởng được tính theo từng vấn đề, không dùng một chỉ số trung thành duy nhất.

```text
score(c, issue) = Σ power[c][source] × issue_weight[issue][source]
influence(c, issue) = score(c, issue) / Σ score(active characters, issue) × 100
```

Ví dụ trọng số đề xuất:

| Vấn đề | Trọng số nổi bật |
|---|---|
| Lãnh đạo tông môn | Cảnh giới, chức quyền, đạo thống |
| Phân phối tài nguyên | Chức quyền, tài quyền, đạo thống |
| Chiến tranh | Binh quyền, cảnh giới |
| Sản xuất | Tài quyền, chức quyền |

## 4. Tông môn, gia tộc, tán tu và đạo mạch

Các hệ thống tồn tại song song và có thể giao thoa.

- **Tông môn:** sư đồ, môn quy, công pháp, chức vụ, cống hiến và phân phối tài nguyên.
- **Gia tộc:** huyết thống, hôn nhân, huyết mạch, tổ sản, gia pháp và thừa kế.
- **Tán tu:** tu sĩ không có master, branch hoặc clan đang hoạt động; có thể độc hành hoặc liên kết lỏng qua `TanTu`, không chịu council, order, authority hay regent của tông môn. Họ có thể đồng thời mang nhiều `SocialRole` như danh sư, khách khanh, cung phụng hoặc đối tác mà không trở thành thuộc hạ.
- **Đạo mạch:** huyết thống đạo pháp hình thành qua sư thừa và chân truyền.

Một NPC có thể thuộc nhiều tổ chức. Khi tông môn khai chiến với gia tộc của NPC, quyết định phải xuất phát từ quan hệ, tính cách và lợi ích chứ không có một nút trung thành duy nhất.

Lát cắt R5.0 đầu tiên bổ sung `Clan.treasury`, `Clan.inventory`, `Clan.ledger`, `vitality`, `stability`, `stage` và `heir_id`; `Marriage` ghi nhận thông gia giữa hai clan. `marry_clans` tạo offer `offered`; `respond_marriage` chỉ chuyển sang `active` khi cả hai partner chấp nhận, còn từ chối không tạo hiệu ứng clan. `register_clan_member` làm sạch `tan_tu_id`, faction identity và leadership khi một tán tu gia nhập clan. `transact_clan`, `designate_clan_heir`, `succeed_clan` và `update_clans` cho phép gia tộc có tài sản, quan hệ hôn nhân, người thừa kế và vòng đời riêng. Kế vị clan yêu cầu người thừa kế còn hoạt động, chính danh huyết thống hoặc chính danh tổng hợp từ 50 trở lên, stability ít nhất 30 và clan support ít nhất 50; thất bại sẽ ghi nhận `clan_succession_contested`. Gia phả prototype đã có `FamilyLink` cho quan hệ blood/adopted, ngăn cycle, truy vết `family_ancestors`, `family_descendants`, `family_generation` và `family_tree`. Bloodline kế thừa theo liên kết blood: mỗi thế hệ kế thừa một nửa giá trị của tổ tiên, adopted link không truyền bloodline; vì vậy huyết mạch được tính qua nhiều thế hệ thay vì một cờ boolean. `Clan.family_laws` hỗ trợ succession (`designated`, `primogeniture`, `strongest`, `council`), marriage (`free`, `clan_only`, `no_close_relative`), inheritance (`primogeniture`, `equal`, `leader`) và discipline (`family`, `sect`, `pardon`). `set_family_law`, `judge_clan_member` và `distribute_clan_estate` enforcement các luật này; chia tài sản trừ kho clan trước khi cộng kho người nhận, phần dư khi chia đều vẫn thuộc clan.

## 5. Nhân vật và ký ức

Mỗi NPC có năm tầng:

1. Bản chất: tính cách, thiên phú, đạo tâm.
2. Năng lực: tu vi, quản trị, nghề nghiệp, mưu lược.
3. Quan hệ: gia đình, sư đồ, bằng hữu, kẻ thù.
4. Lợi ích: tài sản, quyền lực và tài nguyên tu luyện.
5. Mục tiêu: tham vọng ngắn hạn và dài hạn.

Trung thành được tách thành ít nhất `sect`, `master` và `clan`. Ký ức quan trọng lưu năm, loại sự kiện, nội dung và trọng số. Các tương tác nhỏ được tổng hợp để tránh save phình quá lớn.

## 6. Khế ước và quyền sở hữu

Phân đà, phân tộc, chư hầu và thế lực phụ thuộc dùng một mô hình khế ước chung.

Khế ước có thể quy định cống nạp, nghĩa vụ quân sự, nghĩa vụ sản xuất, quyền bổ nhiệm, tuyển đệ tử, ngoại giao, khai thác, lập phân đà con và bảo hộ.

Quyền sở hữu, quyền sử dụng và quyền quản lý là ba khái niệm riêng. Một trưởng lão có thể quản lý kho linh thạch mà không sở hữu số linh thạch đó.

Ngoài khế ước phân đà, `PersonalContract` cho phép một cá nhân nhận vai trò khách khanh/cung phụng/đối tác với thời hạn và điều khoản riêng; patron có thể đề nghị sửa điều khoản, bên nhận có quyền chấp nhận hoặc từ chối. `Favor` ghi nhận ân nghĩa giữa hai cá nhân, không quy đổi thành tiền tệ và có thể bị từ chối khi vượt quá năng lực. `WorldEvent` ghi lại sự kiện công khai hoặc riêng tư; `world_feed` chỉ trả tin mà nhân vật có quyền tiếp cận. `PersonalLegacy` cho phép để lại công pháp, tài sản hoặc di nguyện và chỉ được tiếp nhận sau khi chủ sở hữu qua đời.

### Danh vọng và lan truyền thông tin

`Character.reputation` lưu bảy chiều: `uy_danh`, `uy_tin`, `hung_danh`, `nghia_danh`, `dao_danh`, `nghe_danh` và `thuong_tin`, theo scope như `world`, tông môn, gia tộc hoặc tổ chức xã hội. `record_reputation` cập nhật scope nguồn ngay nhưng tạo `ReputationChange` có delay; `update_reputation` chỉ lan một bước qua scope của nhân chứng còn hoạt động, không phát tán toàn thiên hạ tức thời.

`record_achievement` tích lũy hành vi để hình thành danh hiệu như Thanh Y Kiếm Khách, Đan Đạo Tông Sư, Nhất Nặc Thiên Kim hoặc Huyết Thủ Lão Ma. `social_attitude` kết hợp uy tín, hung danh, nghĩa danh và danh hiệu theo phạm vi của người quan sát; kết quả này được dùng trong quyết định nhận `Favor`, nên danh vọng phải thay đổi hành vi NPC chứ không chỉ là chỉ số trang trí.

### Đồng hành và bảo trợ

`Party` là liên kết mềm giữa các cá nhân, không phải tông môn hay thuộc hạ. `PartyInvitation` yêu cầu người được mời chấp nhận hoặc từ chối; thành viên có thể rời đội, leader rời sẽ chuyển quyền hoặc giải tán khi không còn ai. `PartyTask` chỉ tiến triển với `accepted_by`; thành viên có quyền từ chối và không có loot nào được tạo từ hư không trong prototype này.

Patron được tái sử dụng `PersonalContract`: `patron_contracts` liệt kê khế ước đang hoạt động của một cá nhân, còn `patron_influence` tính ảnh hưởng của các patron theo vấn đề. Khi khế ước hết hạn, vai trò và influence liên quan cũng hết hiệu lực.

## 7. Môn quy và thể chế

Thể chế được tổ hợp từ luật kế nhiệm, tài sản, phân phối, quân sự và truyền thừa. Thay đổi luật là hành động chính trị: nhóm đang hưởng lợi có thể phản đối hoặc liên kết chống lại người chơi.

### Hội đồng trưởng lão theo domain

`ElderSeat` gắn một NPC với một authority domain và nhiệm kỳ. Khi có seat, `council_members(domain)` chỉ gồm chưởng môn và trưởng lão còn hiệu lực của domain đó; delegation chỉ được giao cho người đang giữ seat tương ứng. Hết nhiệm kỳ, seat chuyển `expired` và delegation do người đó nắm sẽ bị thu hồi. Khi registry seat rỗng, hệ thống giữ fallback role-based cũ để tương thích save và prototype trước R2.5.

## 8. Bế quan và nhiếp chính

Trước khi bế quan, người chơi có thể chỉ định:

- quyền chưởng môn tạm thời;
- quyền điều động quân đoàn;
- ngân sách được phép sử dụng;
- quyền bổ nhiệm trưởng lão;
- điều kiện đánh thức lão tổ;
- người quản lý tài sản cá nhân.

Trong thời gian bế quan, thế lực vẫn sản xuất, tuyển đệ tử, thay đổi phe phái và phát sinh xung đột. Người nhiếp chính có thể tích lũy quyền lực. Khi xuất quan, người chơi có thể thu hồi quyền, truyền vị, lui về thái thượng trưởng lão hoặc chia cắt một phần cơ nghiệp.

## 9. Kế nhiệm và chính danh

Kế nhiệm tách thành chính quyền, đạo thống, tài sản, quân quyền, huyết mạch, quan hệ phụ thuộc và sư môn.

Chính danh có thể đến từ di chiếu, huyết thống, sư thừa, cảnh giới, công lao, trưởng lão, tín vật hoặc thế lực phụ thuộc. Người mạnh nhất chưa chắc có chính danh cao nhất.

`succeed` vẫn mô phỏng kế nhiệm chưởng môn tông môn với legitimacy và council support. `succeed_clan` là hệ thống riêng cho gia tộc: người thừa kế phải được chỉ định, thuộc clan và có chính danh huyết thống; kết quả còn phụ thuộc stability và loyalty của các thành viên clan. Không dùng kế nhiệm tông môn để ghi đè kế nhiệm gia tộc.

## 10. Kinh tế và sản xuất

Một lệnh sản xuất đi qua nhu cầu, tồn kho, bí phương, nguyên liệu, ngân sách, vận chuyển, sản xuất, hao hụt và nhập kho. Nếu một mắt xích gián đoạn, chuỗi cung ứng cũng gián đoạn.

Các khủng hoảng mục tiêu: thiếu linh dược, đứt vận chuyển, độc quyền sản xuất, tích trữ, dùng công quỹ cho gia tộc, linh mạch suy kiệt và chi phí quân sự vượt ngân sách.

### Recipe và production batch

`CraftRecipe` định nghĩa input, output, kỹ năng yêu cầu và thời gian sản xuất; `ProductionBatch` ghi owner, operator, số lượng, tiến độ và nhật ký `consumed`/`produced`. `Character.inventory` là kho cá nhân, tách khỏi `Branch.inventory`; branch chỉ do branch leader vận hành, còn sản xuất cá nhân yêu cầu chính owner vận hành. Bắt đầu batch trừ toàn bộ input ngay, chỉ nhận output khi đủ năm và operator còn hoạt động. Hủy batch đang active hoàn trả input để tránh mất hoặc nhân bản tài sản; prototype không tạo vật phẩm từ hư không.

### Trade routes và shipment

`TradeRoute` nối hai endpoint thuộc loại `sect`, `clan`, `branch` hoặc `character` với thời gian vận chuyển tính theo năm. `dispatch_shipment` chỉ do sect master, clan leader, branch leader hoặc chính owner cá nhân thực hiện tùy source; kiểm tra đủ hàng rồi trừ kho nguồn. `update_shipments` chỉ cộng hàng vào kho đích khi shipment đến nơi; hủy hoặc giao thất bại hoàn trả hàng về nguồn một lần, và nếu source tạm unavailable thì shipment chờ retry thay vì mất hàng. Prototype không tạo hàng hóa từ hư không và không trùng lặp cơ chế Territory/current inventory.

Snapshot có `schema_version`; các trường mới được nạp với default tương thích save cũ và từ chối version không hỗ trợ. `save` ghi file tạm, fsync rồi `os.replace`, giữ backup `.bak`; `load` có thể khôi phục từ backup khi file chính hỏng. Production/shipment thất bại hoàn trả input một lần và không tạo tài sản khi owner không khả dụng. `sect.history` và `world_events` chỉ giữ 500 mục mới nhất; world event ID vẫn tăng monotonically qua cap và save migration. `run_years` chỉ fast-forward khi không còn annual activity và sect đã ổn định ở trạng thái collapsed; các hệ thống đang hoạt động vẫn được xử lý theo từng năm, còn world pulse được giữ theo đúng năm và giới hạn lưu trữ.

## 11. Chiến tranh, tình báo và AI

Sức mạnh quân sự chia thành chiến lược, chiến dịch, chiến thuật và hậu cần. Đại năng có thể từ chối xuất chiến vì bế quan, thọ nguyên, thương thế hoặc bất đồng chính trị.

Thông tin công khai và bí mật phải tách biệt. NPC không mặc nhiên bị người chơi nhìn thấy toàn bộ chỉ số.

AI quản trị theo bốn cấp: người chơi đặt chiến lược, hội đồng trưởng lão làm chính sách chuyên ngành, đường chủ và đà chủ điều hành đơn vị, NPC lo công việc và đời sống cá nhân.

### War objectives, supply và mercenaries

`War.objective` phân biệt `territory`, `tribute`, `rescue`, `hunt` và `defend` thay vì mọi cuộc chiến mặc định là chiếm lãnh thổ. `send_war_supplies` trừ vật tư khỏi kho cá nhân hoặc kho branch của leader; `update_war_logistics` tiêu hao supply mỗi năm và tăng `supply_shortage` khi thiếu, khiến sức tấn công trong `fight_war` bị giảm. `MercenaryContract` chỉ dành cho tán tu, yêu cầu mercenary chấp nhận trước khi sect thanh toán phí qua ledger; mercenary từ chối không phát sinh chi phí và không bị đưa vào war party.

### Army, vassal và deterrence

`Army` có owner (`sect`, `branch`, `clan`, `character`), commander, troop_count, equipment, supplies, morale, veterans và supply_shortage. `create_army` chuyển troops/equipment/supplies từ kho owner; `recruit_troops` phải trả treasury; `send_army_supplies` trừ kho owner; `update_armies` tiêu hao food và giảm morale khi thiếu tiếp tế; `disband_army` hoàn trả phần còn lại. Army có thể được gán vào war của sect và đóng góp `army_power` vào `fight_war` cùng tổn thất khi giao tranh.

`VassalContract` dùng sect làm patron và cho phép vassal là branch/clan/faction/character. Offer phải có leader active; vassal leader chấp nhận hoặc từ chối dựa trên tribute, autonomy, military obligation và satisfaction. Contract active mới tạo tribute, military support và `vassal_military`; `update_vassals` xử lý hết hạn, đình chỉ, tribute và nghĩa vụ quân sự. `call_vassal_to_war` chỉ do sect master thực hiện và tạo một war request `offered`; `respond_vassal_war_call` do chính vassal leader chấp nhận hoặc từ chối riêng cho war đó, kể cả khi military obligation bằng zero. `terminate_vassal_contract` tôn trọng quyền patron hoặc `allow_exit`/autonomy của vassal và rút contract khỏi war participation. `deterrence_score` và `deterrence_report` tổng hợp army, military characters và vassal power để đại năng có ảnh hưởng thực tế, không chỉ là chỉ số trang trí.

## 12. Vertical slice — The First Hundred Years

| Hạng mục | Phạm vi |
|---|---:|
| Tông môn | 1 |
| Gia tộc nội bộ | 3 |
| Phân đà | 3 |
| Trưởng lão | 5 |
| NPC | 100–300 |
| Chuỗi sản xuất prototype | 1 |
| Hội đồng/phe phái | 2–3 |
| Thời gian | 50–100 năm |

Kịch bản: người chơi bổ nhiệm nhân sự, thiết lập chính sách rồi bế quan 50 năm. Khi xuất quan, kết quả phụ thuộc vào nhân sự, chính sách và biến cố thực sự xảy ra.

Prototype hiện tại mô phỏng quyền lực theo vấn đề, kho và giao dịch, sản xuất đan dược, cống nạp, chính sách, biểu quyết hội đồng, đàm phán khế ước, phân quyền thừa kế, chính danh và kế nhiệm, mục tiêu cá nhân và ký ức NPC, xung đột tông môn–gia tộc, tán tu độc lập, social role đa vai trò, personal contract, favor, world event, personal legacy, scoped reputation, titles, social attitude, parties, party tasks, patron influence, elder seats, craft recipes, production batches, trade routes, shipments, war objectives, supply logistics và mercenary contracts, clan assets/ledger, inter-clan marriage, clan heir designation, clan succession and clan lifecycle, full prototype family links/multigenerational bloodlines/family laws/estate distribution, armies, vassal contracts, war assignment and deterrence, ủy quyền và nhiếp chính, hệ thống lệnh, lãnh địa và công trình, chiến tranh, tình báo, ngoại giao, Đạo Mạch và vòng đời thế lực, bất mãn, thay đổi nhiếp chính, sử ký và save/load JSON. Đây là mô hình độc lập, chưa phải mod đã gắn vào game.

### Vertical slice đề xuất — Một đời tán tu

Người chơi là một tán tu, không khai tông và không quản trị thế lực. Trong 30–100 năm, họ có thể nhận nhiều `SocialRole`, chấp nhận hoặc từ chối `PersonalContract`, tích lũy `Favor`, theo dõi `WorldEvent` và để lại `PersonalLegacy`. Thế giới vẫn tạo world pulse và thay đổi lifecycle ngay cả khi người chơi không sở hữu tông môn.

## 13. Lộ trình đề xuất

Đây là đề xuất thiết kế, chưa khóa và vẫn phụ thuộc kết quả P0:

```text
P0 Technical spike
P1 The First Hundred Years / Một đời tán tu
R2.0 Foundation of Society
R2.1 Wandering Cultivators
R2.2 Reputation and Favors
R2.3 Companions and Patrons
R2.5 Lords and Elders
R3.0 Immortal Industry
R3.5 Mountains and Rivers
R4.0 Age of Conquest
R5.0 Immortal Dynasties
R6.0 Living World
R7.0 Mandate of Heaven
```

## 14. Rủi ro lớn

| Rủi ro | Hướng xử lý |
|---|---|
| API game không đủ | Kiểm chứng đọc/ghi trước khi khóa thiết kế |
| Hỏng save hoặc nhân bản tài sản | Giao dịch có kiểm tra, đối soát và migration |
| Quá tải NPC | Phân cấp mô phỏng và lập lịch theo sự kiện |
| Người chơi phải quản lý quá nhiều | Ủy quyền, chính sách và tự động hóa |
| Nhiều hệ thống không liên kết | Phát triển theo vertical slice hoàn chỉnh |
