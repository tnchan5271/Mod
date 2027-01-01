export function createErrorLog({ limit = 100 } = {}) {
  const maxEntries = Number.isInteger(limit) && limit > 0 ? limit : 100;
  const entries = [];
  let sequence = 0;

  function add(level, message, context) {
    sequence += 1;
    const entry = {
      id: sequence,
      level,
      message: String(message),
      context: { ...(context && typeof context === 'object' ? context : {}) },
    };
    entries.push(entry);
    if (entries.length > maxEntries) entries.splice(0, entries.length - maxEntries);
    return { ...entry, context: { ...entry.context } };
  }

  return {
    capture(error, context = {}) {
      const message = error instanceof Error ? error.message : String(error);
      return add('error', message, context);
    },
    log(message, context = {}) {
      return add('info', message, context);
    },
    list() {
      return entries.map((entry) => ({ ...entry, context: { ...entry.context } }));
    },
    clear() {
      entries.length = 0;
      sequence = 0;
    },
    stats() {
      return { count: entries.length, limit: maxEntries, sequence };
    },
  };
}
