import { readIdentity } from './game.js';
import { createEntityRegistry } from './registry.js';

export function createEntityLifecycle({ eventLimit = 100, inspectLimit = 500 } = {}) {
  const maxEvents = Number.isInteger(eventLimit) && eventLimit > 0 ? eventLimit : 100;
  const known = new Map();
  const history = [];
  const pending = [];
  let playerId = null;
  let sequence = 0;

  function record(type, details = {}) {
    sequence += 1;
    const event = { id: sequence, type, ...details };
    pending.push(event);
    history.push(event);
    if (pending.length > maxEvents) pending.splice(0, pending.length - maxEvents);
    if (history.length > maxEvents) history.splice(0, history.length - maxEvents);
  }

  function reset() {
    known.clear();
    history.length = 0;
    pending.length = 0;
    playerId = null;
    sequence = 0;
  }

  function sync(run) {
    if (!run || typeof run !== 'object') {
      return { ok: false, read_only: true, error: 'Chưa vào kiếp chơi', events: [] };
    }
    const registry = createEntityRegistry(run, { inspectLimit });
    const stats = registry.stats();
    const current = registry.list();
    const currentIds = new Set(current.map((identity) => identity.id));
    const hasNpcCollection = run.npc !== undefined && run.npc !== null;
    const added = [];
    const updated = [];
    const removed = [];

    for (const identity of current) {
      const previous = known.get(identity.id);
      if (!previous) {
        added.push(identity.id);
        record('npc_added', { entity_id: identity.id });
      } else if (previous.name !== identity.name) {
        updated.push(identity.id);
        record('npc_updated', { entity_id: identity.id });
      }
    }

    if (hasNpcCollection && !stats.truncated) {
      for (const id of known.keys()) {
        if (!currentIds.has(id)) {
          removed.push(id);
          record('npc_removed', { entity_id: id });
        }
      }
    }

    const nextPlayer = run.nhanVat ? readIdentity(run.nhanVat).id : null;
    const previousPlayer = playerId;
    if (nextPlayer !== previousPlayer) {
      if (previousPlayer === null && nextPlayer !== null) {
        record('player_connected', { entity_id: nextPlayer });
      } else if (nextPlayer === null) {
        record('player_missing', { entity_id: previousPlayer });
      } else {
        record('player_changed', { from: previousPlayer, to: nextPlayer });
      }
    }

    for (const identity of current) known.set(identity.id, { name: identity.name });
    if (hasNpcCollection && !stats.truncated) {
      for (const id of removed) known.delete(id);
    }
    playerId = nextPlayer;

    return {
      ok: true,
      read_only: true,
      player_id: playerId,
      player_changed: previousPlayer !== nextPlayer,
      added: added.length,
      updated: updated.length,
      removed: removed.length,
      npc_count: stats.count,
      missing_id: stats.missing_id,
      truncated: stats.truncated,
      removal_check: hasNpcCollection && !stats.truncated,
      events: pending.splice(0, pending.length),
    };
  }

  function getState() {
    return {
      player_id: playerId,
      known_npc: known.size,
      event_sequence: sequence,
      history: history.map((event) => ({ ...event })),
    };
  }

  return { sync, reset, getState };
}
