import { getRun } from './game.js';
import { MOD_ID, SCHEMA_VERSION } from './version.js';

function clone(value) {
  if (typeof structuredClone === 'function') return structuredClone(value);
  return JSON.parse(JSON.stringify(value));
}

export function readModData(run, namespace = MOD_ID) {
  if (!run || !run.modData || typeof run.modData !== 'object' || Array.isArray(run.modData)) {
    return null;
  }
  const value = run.modData[namespace];
  return value && typeof value === 'object' && !Array.isArray(value) ? clone(value) : null;
}

export function migrateModData(data, targetVersion = SCHEMA_VERSION) {
  if (data === null || data === undefined) return { schemaVersion: targetVersion };
  if (typeof data !== 'object' || Array.isArray(data)) {
    throw new Error('Mod data must be an object');
  }
  const version = data.schemaVersion ?? 0;
  if (version === targetVersion) return clone(data);
  if (version === 0 && targetVersion === 1) {
    return { ...clone(data), schemaVersion: 1 };
  }
  throw new Error(`Unsupported mod data schema: ${version}`);
}

export function createModDataDraft(tuTien, namespace = MOD_ID) {
  const run = getRun(tuTien);
  if (!run) return { ok: false, read_only: true, error: 'Chưa vào kiếp chơi' };
  const beforeState = JSON.stringify(run.modData ?? null);
  const before = readModData(run, namespace);
  let draft;
  try {
    draft = migrateModData(before);
  } catch (error) {
    return { ok: false, read_only: true, error: error.message };
  }
  const afterState = JSON.stringify(run.modData ?? null);
  return {
    ok: true,
    read_only: true,
    namespace,
    schema_version: draft.schemaVersion,
    has_existing_data: before !== null,
    changed: JSON.stringify(before ?? null) !== JSON.stringify(draft),
    live_unchanged: beforeState === afterState,
  };
}
