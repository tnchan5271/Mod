import { checkConsistency } from './consistency.js';
import { createClock } from './clock.js';
import { createEntityLifecycle } from './entity-lifecycle.js';
import { createErrorLog } from './diagnostics.js';
import { getRun } from './game.js';
import { createModuleRegistry } from './module-registry.js';
import { createPerformanceMeter } from './performance.js';
import { createProcessingGuard } from './processing-guard.js';

function errorMessage(error) {
  return error instanceof Error ? error.message : String(error);
}

export function createCore(tuTien) {
  const errorLog = createErrorLog();
  const performanceMeter = createPerformanceMeter();
  const processingGuard = createProcessingGuard();
  const entities = createEntityLifecycle();
  const clock = createClock({ processingGuard });
  const modules = createModuleRegistry();

  modules.register({ id: 'entity-lifecycle', destroy: () => entities.reset() });
  modules.register({ id: 'clock', destroy: () => clock.reset() });
  modules.register({ id: 'processing-guard', destroy: () => processingGuard.clear() });
  const moduleStart = modules.start();
  if (!moduleStart.ok) throw new Error(`Core module start failed: ${JSON.stringify(moduleStart.results)}`);

  function sync() {
    return performanceMeter.measure('core.sync', () => {
      try {
        const run = getRun(tuTien);
        if (!run) return { ok: false, read_only: true, error: 'Chưa vào kiếp chơi' };
        const entityReport = entities.sync(run);
        const clockReport = clock.sync(run);
        const consistency = checkConsistency(run);
        return {
          ok: consistency.ok && !clockReport.regression,
          read_only: true,
          blocked: clockReport.regression,
          entities: entityReport,
          clock: clockReport,
          consistency,
        };
      } catch (error) {
        errorLog.capture(error, { action: 'core.sync' });
        return { ok: false, read_only: true, error: errorMessage(error) };
      }
    });
  }

  function report() {
    return {
      ok: true,
      read_only: true,
      modules: modules.list(),
      entities: entities.getState(),
      clock: clock.getState(),
      error_log: errorLog.list(),
      error_stats: errorLog.stats(),
      performance: performanceMeter.list(),
      processing_guard: processingGuard.stats(),
    };
  }

  function reset() {
    entities.reset();
    clock.reset();
    processingGuard.clear();
    errorLog.clear();
    performanceMeter.clear();
    return { ok: true, read_only: true };
  }

  function destroy() {
    const result = modules.stop();
    entities.reset();
    clock.reset();
    processingGuard.clear();
    return result;
  }

  return {
    sync,
    report,
    reset,
    destroy,
    modules,
    registerModule(module) {
      return modules.register(module);
    },
    capture(error, context = {}) {
      return errorLog.capture(error, context);
    },
  };
}
