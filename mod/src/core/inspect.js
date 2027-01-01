import { getRun, getCharacter, getInventory, readIdentity } from './game.js';
import { createEntityRegistry } from './registry.js';
import { TARGET_GAME_VERSION } from './version.js';

const NPC_COLLECTIONS = ['npc', 'npcList', 'nhanVatKhac'];
const TIME_FIELD_PATTERN = /time|tick|year|month|day|thang|ngày|ngay|seal|seclusion|bế|(?:^|_)nam(?:$|_)/i;

function collectionEntries(collection) {
  if (Array.isArray(collection)) {
    return { type: 'array', entries: collection.map((npc) => [null, npc]) };
  }
  if (collection && typeof collection === 'object') {
    return { type: 'object', entries: Object.entries(collection) };
  }
  return { type: typeof collection, entries: [] };
}

function summarizeCollection(collection) {
  const { type, entries } = collectionEntries(collection);
  if (entries.length === 0 && type !== 'array' && type !== 'object') {
    return { type, count: 0, with_id: 0, missing_id: 0 };
  }
  const identities = entries.map(([key, npc]) => readIdentity(npc, key));
  const withId = identities.filter((identity) => identity.id !== null).length;
  return {
    type,
    count: identities.length,
    with_id: withId,
    missing_id: identities.length - withId,
  };
}

function uniqueNpcCount(run) {
  const identities = new Set();
  for (const collectionKey of NPC_COLLECTIONS) {
    const collection = run[collectionKey];
    const { type, entries } = collectionEntries(collection);
    entries.forEach(([key, npc], index) => {
      const identity = readIdentity(npc, type === 'array' ? null : key);
      const identityKey = identity.id === null
        ? `missing:${collectionKey}:${type === 'array' ? index : key}`
        : `id:${identity.id}`;
      identities.add(identityKey);
    });
  }
  return identities.size;
}

export function inspectRun(tuTien) {
  const run = getRun(tuTien);
  const character = getCharacter(tuTien);
  if (!run || !character) {
    return { ok: false, error: 'Chưa vào kiếp chơi', read_only: true };
  }
  const player = readIdentity(character);
  const collections = NPC_COLLECTIONS
    .filter((key) => run[key] !== undefined && run[key] !== null)
    .map((key) => ({ collection: key, ...summarizeCollection(run[key]) }));
  return {
    ok: true,
    read_only: true,
    player: {
      ...player,
      has_inventory: Boolean(character.tuiDo && typeof character.tuiDo === 'object'),
    },
    inventory_keys: Object.keys(getInventory(character)).length,
    npc_collections: collections,
    npc_count: uniqueNpcCount(run),
    npc_missing_id: collections.reduce((total, item) => total + item.missing_id, 0),
    candidate_time_fields: Object.keys(run).filter((key) => TIME_FIELD_PATTERN.test(key)),
  };
}

export function inspectNativeRun(tuTien) {
  const run = getRun(tuTien);
  const character = getCharacter(tuTien);
  if (!run || !character) {
    return { ok: false, error: 'Chưa vào kiếp chơi', read_only: true };
  }
  const gameVersion = tuTien?.gameVersion ?? null;
  const player = readIdentity(character);
  const registry = createEntityRegistry(run);
  return {
    ok: true,
    read_only: true,
    game_version: gameVersion,
    target_game_version: TARGET_GAME_VERSION,
    version_match: gameVersion === TARGET_GAME_VERSION,
    player: {
      ...player,
      has_inventory: Boolean(character.tuiDo && typeof character.tuiDo === 'object'),
    },
    inventory_keys: Object.keys(getInventory(character)).length,
    npc_registry: registry.stats(),
    legacy_collections_present: ['npcList', 'nhanVatKhac']
      .filter((key) => run[key] !== undefined && run[key] !== null),
    mod_data_present: Boolean(run.modData && typeof run.modData === 'object'),
    candidate_time_fields: Object.keys(run).filter((key) => TIME_FIELD_PATTERN.test(key)),
  };
}
