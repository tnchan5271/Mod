function errorMessage(error) {
  return error instanceof Error ? error.message : String(error);
}

export function createModLifecycle(handlers = {}) {
  let state = 'idle';
  const cleanups = [];

  return {
    getState() {
      return state;
    },
    onCleanup(callback) {
      if (typeof callback === 'function') cleanups.push(callback);
    },
    boot() {
      if (state === 'booted' || state === 'ready') return { ok: true, state, already: true };
      if (state !== 'idle') return { ok: false, state, error: `Cannot boot from ${state}` };
      state = 'booting';
      try {
        if (typeof handlers.boot === 'function') handlers.boot();
        state = 'booted';
        return { ok: true, state };
      } catch (error) {
        state = 'failed';
        return { ok: false, state, error: errorMessage(error) };
      }
    },
    ready() {
      if (state === 'ready') return { ok: true, state, already: true };
      if (state !== 'booted') return { ok: false, state, error: `Cannot ready from ${state}` };
      try {
        if (typeof handlers.ready === 'function') handlers.ready();
        state = 'ready';
        return { ok: true, state };
      } catch (error) {
        state = 'failed';
        return { ok: false, state, error: errorMessage(error) };
      }
    },
    destroy() {
      if (state === 'destroyed') return { ok: true, state, already: true };
      const errors = [];
      for (const cleanup of cleanups.splice(0).reverse()) {
        try {
          cleanup();
        } catch (error) {
          errors.push(errorMessage(error));
        }
      }
      state = 'destroyed';
      return { ok: errors.length === 0, state, errors };
    },
  };
}
