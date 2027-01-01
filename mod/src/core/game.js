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
  if (!character) return {};
  if (!character.tuiDo || typeof character.tuiDo !== 'object') {
    character.tuiDo = {};
  }
  return character.tuiDo;
}

export function findNpc(tuTien, npcId) {
  const run = getRun(tuTien);
  if (!run) return null;
  const candidates = [run.npc, run.npcList, run.nhanVatKhac].filter(Boolean);
  for (const candidate of candidates) {
    if (Array.isArray(candidate)) {
      const found = candidate.find(
        (npc) => String(npc.id ?? npc.nhanVatId ?? npc.ten) === String(npcId),
      );
      if (found) return found;
    } else if (typeof candidate === 'object' && candidate[npcId]) {
      return candidate[npcId];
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
