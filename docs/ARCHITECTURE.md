# Thiên Đạo — Layered Architecture

## Trạng thái triển khai

Phase foundation đã tách `kernel.constants`, `kernel.persistence`, các model xã hội vào `l1_social` và các model mô phỏng vào `l2_simulation`. Relationship, family tree, family law, contract/consent, policy, elder council, delegation, order issuance, seclusion/regency, treasury/inventory ownership, clan estate distribution, scoped reputation, titles, social attitude, memory, goals và personal legacy đã được extraction vào `RelationshipMixin`, `ContractMixin`, `AuthorityMixin`, `OwnershipMixin`, `ReputationMixin` và `MemoryMixin`. L2 economy slice đã tách production, territory, trade route, shipment và tribute vào `EconomyMixin`; military slice đã tách army, war, mercenary, vassal military và deterrence vào `MilitaryMixin`; dynasty slice đã tách clan succession, lineage, legitimacy và inheritance vào `DynastyMixin`; scheduler slice đã tách lifecycle, annual tick và quiet time-skip vào `SchedulerMixin`, với save/history/world-event/time-skip constants dùng chung trong `kernel.constants`; diplomacy slice đã tách gift, peace và alliance vào `DiplomacyMixin`; chronicle slice đã tách bounded history, world event và world feed vào `ChronicleMixin`; power slice đã tách power score và influence vào L1 `PowerMixin`; identity slice đã tách active character, disciple, tán tu và patron services vào L1 `IdentityMixin`; party slice đã tách party invitation, membership và task services vào L1 `PartyMixin`; intelligence slice đã tách reveal/observe services vào L1 `IntelligenceMixin`; politics slice đã tách political pressure và conflict resolution vào `PoliticsMixin`; order slice đã tách annual order processing vào `OrderMixin`. L3 đã có `personal_view`, `organization_view` và `world_view` trong `l3_views` dưới dạng read-only projections; L4 đã có ba data-only content pack manifests trong `l4_content` cho Tiêu Dao Thiên Hạ, Immortal Dynasties và Living World; `Simulation` kế thừa các mixin này để giữ nguyên API. `thien_dao.models` vẫn là façade tương thích để không phá import và snapshot hiện có. Các service/engine còn lại sẽ được tách tiếp theo từng vertical slice.

## Ranh giới target

| Tầng | Trách nhiệm | Không được chứa |
|---|---|---|
| Kernel | ID, event/clock ports, constants dùng chung, atomic JSON persistence | Quy tắc gameplay cụ thể |
| L0 Native | Native entity mapping, game API adapter, native save migration | Domain rules |
| L1 Social | Identity, party, power, relationships, authority, ownership, contracts, memory, reputation, intelligence access | Production, war, economy simulation |
| L2 Simulation | Economy, industry, logistics, military, diplomacy, dynasty, events, scheduler | Tự cấp quyền hoặc thay đổi ownership ngoài service L1 |
| L3 Views | Read-only personal, organization và world projections | Mutation hoặc gameplay logic |
| L4 Content | Recipes, goals, events, family laws, scenarios và content packs | Copy core engine |

Dependency một chiều:

```text
L4 Content → L3 Views / L2 Simulation → L1 Social → L0 Native / Kernel
```

Native adapter chỉ được wire ở composition root. Domain core không import API game trực tiếp.

## Invariants bắt buộc

- Stable entity ID và clean affiliation transition.
- Consent cho contract, marriage và war participation.
- Asset conservation và transaction ledger.
- Atomic save, backup recovery và schema migration.
- Bounded history/world events và quiet time-skip an toàn.
- Native-first và save-safe; chưa tuyên bố tương thích game thật khi chưa có P0 runtime evidence.

## Tiếp theo

1. Giữ facade `Simulation` và các L1/L2/L3/L4 layer; chạy toàn bộ regression sau mỗi vertical slice.
2. Chỉ kết nối native save/API sau khi có game version/build, sanitized full save và runtime inspection log.
