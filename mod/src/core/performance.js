function defaultNow() {
  return globalThis.performance && typeof globalThis.performance.now === 'function'
    ? globalThis.performance.now()
    : 0;
}

export function createPerformanceMeter({ limit = 64, now = defaultNow } = {}) {
  const maxSamples = Number.isInteger(limit) && limit > 0 ? limit : 64;
  const metrics = new Map();
  const readNow = typeof now === 'function' ? now : defaultNow;

  function record(name, duration) {
    const value = Number.isFinite(duration) && duration >= 0 ? duration : 0;
    if (!metrics.has(name)) metrics.set(name, { count: 0, total: 0, max: 0, last: 0, samples: [] });
    const metric = metrics.get(name);
    metric.count += 1;
    metric.total += value;
    metric.max = Math.max(metric.max, value);
    metric.last = value;
    metric.samples.push(value);
    if (metric.samples.length > maxSamples) metric.samples.shift();
    if (metrics.size > 32) metrics.delete(metrics.keys().next().value);
    return { name, duration: value };
  }

  function stats(name) {
    const metric = metrics.get(name);
    if (!metric) return null;
    return {
      count: metric.count,
      total_ms: metric.total,
      avg_ms: metric.count === 0 ? 0 : metric.total / metric.count,
      max_ms: metric.max,
      last_ms: metric.last,
      sample_count: metric.samples.length,
    };
  }

  return {
    measure(name, callback) {
      const start = readNow();
      try {
        return callback();
      } finally {
        record(name, readNow() - start);
      }
    },
    record,
    stats,
    list() {
      return Object.fromEntries(Array.from(metrics.keys()).map((name) => [name, stats(name)]));
    },
    clear() {
      metrics.clear();
    },
  };
}
