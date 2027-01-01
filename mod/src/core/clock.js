const TIME_FIELDS = ['nam', 'gameTime', 'time', 'tick', 'thang', 'ngay'];

function numericValue(value) {
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  if (typeof value === 'string' && value.trim() !== '') {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

function signatureOf(candidates) {
  const entries = Object.entries(candidates).sort(([left], [right]) => left.localeCompare(right));
  return entries.length === 0 ? null : JSON.stringify(entries);
}

export function createClock({ processingGuard = null } = {}) {
  let initialized = false;
  let lastSignature = null;
  let lastYear = null;
  let lastTick = null;

  function sample(run) {
    const candidates = {};
    if (!run || typeof run !== 'object') return candidates;
    for (const field of TIME_FIELDS) {
      const value = numericValue(run[field]);
      if (value !== null) candidates[field] = value;
    }
    return candidates;
  }

  function reset() {
    initialized = false;
    lastSignature = null;
    lastYear = null;
    lastTick = null;
  }

  function sync(run) {
    const candidates = sample(run);
    const signature = signatureOf(candidates);
    const year = candidates.nam ?? null;
    const tick = candidates.tick ?? candidates.gameTime ?? candidates.time ?? null;
    const base = { ok: true, read_only: true, candidates };
    if (signature === null) {
      return { ...base, changed: false, duplicate: false, processed: false, regression: false, reason: 'no_time_field' };
    }
    if (initialized && lastYear !== null && year !== null && year < lastYear) {
      return { ...base, changed: true, duplicate: false, processed: false, regression: true, year, tick };
    }
    if (signature === lastSignature) {
      return { ...base, changed: false, duplicate: true, processed: false, regression: false, year, tick };
    }
    if (processingGuard && !processingGuard.claim(`time:${signature}`).ok) {
      return { ...base, changed: false, duplicate: true, processed: false, regression: false, year, tick };
    }
    const changed = !initialized || signature !== lastSignature;
    initialized = true;
    lastSignature = signature;
    lastYear = year;
    lastTick = tick;
    return { ...base, changed, duplicate: false, processed: true, regression: false, year, tick };
  }

  function getState() {
    return { initialized, last_signature: lastSignature, year: lastYear, tick: lastTick };
  }

  return { sample, sync, reset, getState };
}
