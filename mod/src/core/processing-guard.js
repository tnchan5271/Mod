export function createProcessingGuard({ limit = 500 } = {}) {
  const maxEntries = Number.isInteger(limit) && limit > 0 ? limit : 500;
  const seen = new Map();
  let sequence = 0;

  return {
    claim(key) {
      if (key === undefined || key === null || String(key).length === 0) {
        throw new Error('Processing key is required');
      }
      const normalized = String(key);
      if (seen.has(normalized)) return { ok: false, duplicate: true, key: normalized };
      sequence += 1;
      seen.set(normalized, sequence);
      if (seen.size > maxEntries) seen.delete(seen.keys().next().value);
      return { ok: true, duplicate: false, key: normalized, sequence };
    },
    has(key) {
      return seen.has(String(key));
    },
    clear() {
      seen.clear();
      sequence = 0;
    },
    stats() {
      return { tracked: seen.size, limit: maxEntries, sequence };
    },
  };
}
