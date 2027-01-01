import { getRun, getCharacter, getInventory, log, toast } from './game.js';
import { MOD_ID, VERSION } from './version.js';

export function runTechnicalSpike(tuTien, mod) {
  const run = getRun(tuTien);
  const character = getCharacter(tuTien);
  if (!run || !character) {
    return { ok: false, error: 'Chưa vào kiếp chơi' };
  }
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
    npc_id: character.id ?? character.nhanVatId ?? character.ten ?? null,
    inventory_keys: Object.keys(inventory).length,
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
