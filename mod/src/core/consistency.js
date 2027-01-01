import { readIdentity } from './game.js';
import { readModData, migrateModData } from './persistence.js';
import { collectionEntries } from './registry.js';
import { MOD_ID } from './version.js';

export function checkConsistency(run, namespace = MOD_ID) {
  if (!run || typeof run !== 'object') {
    return {
      ok: false,
      read_only: true,
      status: 'error',
      checks: [{ id: 'run', status: 'error', error: 'Chưa vào kiếp chơi' }],
    };
  }

  const checks = [];
  const character = run.nhanVat;
  const player = readIdentity(character);
  checks.push({
    id: 'player_identity',
    status: player.id === null ? 'error' : 'ok',
    player_id: player.id,
  });

  const { type, entries } = collectionEntries(run.npc);
  const seen = new Set();
  const duplicateIds = new Set();
  let missingId = 0;
  for (const [key, npc] of entries) {
    const identity = readIdentity(npc, type === 'object' ? key : null);
    if (identity.id === null) {
      missingId += 1;
    } else if (seen.has(identity.id)) {
      duplicateIds.add(identity.id);
    } else {
      seen.add(identity.id);
    }
  }
  checks.push({
    id: 'npc_identity',
    status: duplicateIds.size > 0 || missingId > 0 ? 'warning' : 'ok',
    type,
    total: entries.length,
    missing_id: missingId,
    duplicate_ids: Array.from(duplicateIds).slice(0, 20),
  });
  checks.push({
    id: 'npc_collection',
    status: run.npc === undefined || run.npc === null ? 'warning' : 'ok',
    present: run.npc !== undefined && run.npc !== null,
  });

  const inventory = character?.tuiDo;
  const inventoryValid = inventory === undefined
    || (inventory !== null && typeof inventory === 'object' && !Array.isArray(inventory));
  checks.push({ id: 'inventory', status: inventoryValid ? 'ok' : 'error' });

  let modDataStatus = 'ok';
  let modDataError = null;
  try {
    const data = readModData(run, namespace);
    if (data !== null) migrateModData(data);
  } catch (error) {
    modDataStatus = 'error';
    modDataError = error instanceof Error ? error.message : String(error);
  }
  checks.push({ id: 'mod_data', status: modDataStatus, error: modDataError });

  const hasError = checks.some((check) => check.status === 'error');
  const hasWarning = checks.some((check) => check.status === 'warning');
  return {
    ok: !hasError,
    read_only: true,
    status: hasError ? 'error' : hasWarning ? 'warning' : 'ok',
    checks,
  };
}
