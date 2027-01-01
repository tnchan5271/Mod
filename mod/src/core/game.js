export function getRun(tuTien) {
  try {
    return tuTien.state().run || null;
  } catch {
    return null;
  }
}

export function getCharacter(tuTien) {
  const run = getRun(tuTien);
  return run && run.nhanVat ? run.nhanVat : null;
}

export function getInventory(character) {
  if (!character || !character.tuiDo || typeof character.tuiDo !== 'object') return {};
  return character.tuiDo;
}

export function readIdentity(npc, fallbackId = null) {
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

export function findNpc(tuTien, npcId) {
  const run = getRun(tuTien);
  if (!run) return null;
  const soughtId = String(npcId);
  const candidates = [run.npc, run.npcList, run.nhanVatKhac].filter(Boolean);
  for (const candidate of candidates) {
    if (Array.isArray(candidate)) {
      const found = candidate.find((npc) => {
        const identity = readIdentity(npc);
        return identity.id !== null && identity.id === soughtId;
      });
      if (found) return found;
    } else if (typeof candidate === 'object') {
      for (const [key, npc] of Object.entries(candidate)) {
        const identity = readIdentity(npc, key);
        if (identity.id === soughtId) return npc;
      }
    }
  }
  return null;
}

export function log(mod, message) {
  try {
    if (mod && typeof mod.log === 'function') {
      mod.log(`[Thiên Đạo] ${message}`);
    }
  } catch {
    return;
  }
}

export function toast(mod, text) {
  try {
    if (mod && mod.ui && typeof mod.ui.toast === 'function') {
      mod.ui.toast(text);
    }
  } catch {
    return;
  }
}
