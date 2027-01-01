import { getRun, getCharacter, getInventory } from './game.js';

const NPC_COLLECTIONS = ['npc', 'npcList', 'nhanVatKhac'];
const TIME_FIELD_PATTERN = /time|tick|year|month|day|thang|ngày|ngay|seal|seclusion|bế|(?:^|_)nam(?:$|_)/i;

function readIdentity(npc, fallbackId = null) {
  if (!npc || typeof npc !== 'object') {
    return {
      id: fallbackId == null ? null : String(fallbackId),
      name: null,
      id_source: fallbackId == null ? null : 'collection_key',
    };
  }
  const candidates = [
    ['id', npc.id],
    ['nhanVatId', npc.nhanVatId],
    ['npcId', npc.npcId],
  ];
  for (const [source, value] of candidates) {
    if (value !== undefined && value !== null && value !== '') {
      return {
        id: String(value),
        name: npc.ten ?? npc.name ?? null,
        id_source: source,
      };
    }
  }
  return {
    id: fallbackId == null ? null : String(fallbackId),
    name: npc.ten ?? npc.name ?? null,
    id_source: fallbackId == null ? null : 'collection_key',
  };
}

function summarizeCollection(collection) {
  let entries;
  let type;
  if (Array.isArray(collection)) {
    type = 'array';
    entries = collection.map((npc) => [null, npc]);
  } else if (collection && typeof collection === 'object') {
    type = 'object';
    entries = Object.entries(collection);
  } else {
    return { type: typeof collection, count: 0, with_id: 0, missing_id: 0 };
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
    npc_count: collections.reduce((total, item) => total + item.count, 0),
    npc_missing_id: collections.reduce((total, item) => total + item.missing_id, 0),
    candidate_time_fields: Object.keys(run).filter((key) => TIME_FIELD_PATTERN.test(key)),
  };
}
