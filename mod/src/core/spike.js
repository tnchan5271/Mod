import { getCharacter, getInventory, log, toast } from './game.js';
import { inspectRun } from './inspect.js';
import { MOD_ID, VERSION } from './version.js';

export function runTechnicalSpike(tuTien, mod) {
  const inspection = inspectRun(tuTien);
  if (!inspection.ok) return inspection;
  const character = getCharacter(tuTien);
  const inventory = getInventory(character);
  const before = JSON.stringify(inventory);
  const draft = typeof structuredClone === 'function'
    ? structuredClone(inventory)
    : JSON.parse(JSON.stringify(inventory));
  draft.__thien_dao_spike = (draft.__thien_dao_spike || 0) + 1;
  const draftChanged = JSON.stringify(draft) !== before;
  const originalUnchanged = JSON.stringify(inventory) === before;
  const report = {
    ok: draftChanged && originalUnchanged,
    read_only: true,
    npc_id: inspection.player.id,
    npc_name: inspection.player.name,
    identity_source: inspection.player.id_source,
    inventory_keys: Object.keys(inventory).length,
    npc_count: inspection.npc_count,
    npc_missing_id: inspection.npc_missing_id,
    npc_collections: inspection.npc_collections,
    candidate_time_fields: inspection.candidate_time_fields,
    draft_transaction: draftChanged,
    original_unchanged: originalUnchanged,
    game_version: tuTien.gameVersion || null,
    api_version: 1,
  };
  log(mod, JSON.stringify(report));
  return report;
}

export function bootSpike(tuTien, mod) {
  mod.addAction('thien_dao:spike', () => {
    const report = runTechnicalSpike(tuTien, mod);
    return report.ok
      ? `Spike OK: ${JSON.stringify(report)}`
      : `Spike failed: ${JSON.stringify(report)}`;
  });
  log(mod, `Boot ${MOD_ID} ${VERSION}`);
}

export function readySpike(tuTien, mod) {
  log(mod, `Ready ${MOD_ID} ${VERSION}; game ${tuTien.gameVersion || 'unknown'}`);
  toast(mod, 'Thiên Đạo technical spike ready');
}
