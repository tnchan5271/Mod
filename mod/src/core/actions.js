import { log } from './game.js';
import { inspectNativeRun } from './inspect.js';
import { createModDataDraft } from './persistence.js';

export function registerFoundationActions(tuTien, mod) {
  mod.addAction('thien_dao:inspect', () => {
    const report = inspectNativeRun(tuTien);
    log(mod, JSON.stringify(report));
    return report;
  });
  mod.addAction('thien_dao:draft', () => {
    const report = createModDataDraft(tuTien);
    log(mod, JSON.stringify(report));
    return report;
  });
}

export function registerCoreActions(mod, core) {
  mod.addAction('thien_dao:core-sync', () => {
    const report = core.sync();
    log(mod, JSON.stringify(report));
    return report;
  });
  mod.addAction('thien_dao:core-report', () => {
    const report = core.report();
    log(mod, JSON.stringify(report));
    return report;
  });
}
