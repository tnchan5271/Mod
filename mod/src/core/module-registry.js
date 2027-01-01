function errorMessage(error) {
  return error instanceof Error ? error.message : String(error);
}

function validateModule(module) {
  if (!module || typeof module.id !== 'string' || module.id.length === 0) {
    throw new Error('Module id is required');
  }
  if (module.dependencies !== undefined && !Array.isArray(module.dependencies)) {
    throw new Error(`Module dependencies must be an array: ${module.id}`);
  }
}

export function createModuleRegistry() {
  const modules = new Map();
  let started = false;

  function resolve() {
    const visiting = new Set();
    const visited = new Set();
    const order = [];
    function visit(id) {
      if (visited.has(id)) return;
      if (visiting.has(id)) throw new Error(`Module dependency cycle: ${id}`);
      const module = modules.get(id);
      if (!module) throw new Error(`Missing module dependency: ${id}`);
      visiting.add(id);
      for (const dependency of module.dependencies) visit(dependency);
      visiting.delete(id);
      visited.add(id);
      order.push(id);
    }
    for (const id of modules.keys()) visit(id);
    return order;
  }

  function startModule(module) {
    if (module.status === 'active') return;
    if (typeof module.boot === 'function') module.boot();
    module.status = 'active';
  }

  return {
    register(module) {
      validateModule(module);
      if (modules.has(module.id)) throw new Error(`Duplicate module: ${module.id}`);
      const record = {
        id: module.id,
        dependencies: [...(module.dependencies ?? [])],
        boot: module.boot,
        destroy: module.destroy,
        status: 'registered',
      };
      modules.set(record.id, record);
      if (started) {
        try {
          resolve();
          startModule(record);
        } catch (error) {
          record.status = 'failed';
          throw error;
        }
      }
      return { ok: true, id: record.id };
    },
    list() {
      return Array.from(modules.values()).map((module) => ({
        id: module.id,
        dependencies: [...module.dependencies],
        status: module.status,
      }));
    },
    start() {
      if (started && Array.from(modules.values()).every((module) => module.status === 'active')) {
        return { ok: true, already: true, results: [] };
      }
      const order = resolve();
      started = true;
      const results = [];
      for (const id of order) {
        const module = modules.get(id);
        try {
          startModule(module);
          results.push({ id, ok: true });
        } catch (error) {
          module.status = 'failed';
          results.push({ id, ok: false, error: errorMessage(error) });
          return { ok: false, results };
        }
      }
      return { ok: true, results };
    },
    stop() {
      started = false;
      const results = [];
      let order;
      try {
        order = resolve().reverse();
      } catch {
        order = Array.from(modules.keys()).reverse();
      }
      for (const id of order) {
        const module = modules.get(id);
        if (module.status !== 'active') continue;
        try {
          if (typeof module.destroy === 'function') module.destroy();
          module.status = 'stopped';
          results.push({ id: module.id, ok: true });
        } catch (error) {
          results.push({ id: module.id, ok: false, error: errorMessage(error) });
        }
      }
      return { ok: results.every((result) => result.ok), results };
    },
  };
}
