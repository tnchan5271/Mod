import { normalizeConfig } from './config.js';
import { readIdentity } from './game.js';

export function collectionEntries(collection) {
  if (Array.isArray(collection)) {
    return { type: 'array', entries: collection.map((npc) => [null, npc]) };
  }
  if (collection && typeof collection === 'object') {
    return { type: 'object', entries: Object.entries(collection) };
  }
  return { type: typeof collection, entries: [] };
}

export function createEntityRegistry(run, overrides = {}) {
  const config = normalizeConfig(overrides);
  const collection = run && typeof run === 'object' ? run.npc : null;
  const { type, entries } = collectionEntries(collection);
  const selected = entries.slice(0, config.inspectLimit);
  const identities = new Map();
  let missingId = 0;

  for (const [key, npc] of selected) {
    const identity = readIdentity(npc, type === 'object' ? key : null);
    if (identity.id === null) {
      missingId += 1;
      continue;
    }
    if (!identities.has(identity.id)) {
      identities.set(identity.id, Object.freeze({
        id: identity.id,
        name: identity.name,
        id_source: identity.id_source,
      }));
    }
  }

  return {
    get(id) {
      if (id === undefined || id === null) return null;
      return identities.get(String(id)) ?? null;
    },
    list() {
      return Array.from(identities.values());
    },
    stats() {
      return {
        collection: 'npc',
        type,
        total: entries.length,
        scanned: selected.length,
        count: identities.size,
        missing_id: missingId,
        truncated: entries.length > selected.length,
      };
    },
  };
}
