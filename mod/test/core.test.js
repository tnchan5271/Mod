import test from 'node:test';
import assert from 'node:assert/strict';
import { createClock } from '../src/core/clock.js';
import { createCore } from '../src/core/core.js';
import { checkConsistency } from '../src/core/consistency.js';
import { createEntityLifecycle } from '../src/core/entity-lifecycle.js';
import { createErrorLog } from '../src/core/diagnostics.js';
import { createModuleRegistry } from '../src/core/module-registry.js';
import { createPerformanceMeter } from '../src/core/performance.js';
import { createProcessingGuard } from '../src/core/processing-guard.js';
import { bootRuntime, destroyRuntime, readyRuntime } from '../src/core/runtime.js';

function makeGame() {
  const run = {
    nhanVat: { id: 'player1', ten: 'Player', tuiDo: { linhThach: 100 } },
    npc: {
      npc1: { ten: 'NPC 1' },
      npc2: { id: 'npc2', ten: 'NPC 2' },
    },
    nam: 10,
    tick: 1,
  };
  const tuTien = {
    gameVersion: '0.3.7a',
    state() {
      return { run };
    },
  };
  const mod = {
    logs: [],
    toasts: [],
    actions: {},
    destroyHandlers: [],
    log(message) {
      this.logs.push(message);
    },
    ui: {
      toast(message) {
        mod.toasts.push(message);
      },
    },
    addAction(name, handler) {
      this.actions[name] = handler;
    },
    onDestroy(handler) {
      this.destroyHandlers.push(handler);
    },
  };
  return { tuTien, mod, run };
}

test('module registry resolves dependencies and stops in reverse order', () => {
  const events = [];
  const registry = createModuleRegistry();
  registry.register({
    id: 'b',
    dependencies: ['a'],
    boot: () => events.push('boot-b'),
    destroy: () => events.push('destroy-b'),
  });
  registry.register({
    id: 'a',
    boot: () => events.push('boot-a'),
    destroy: () => events.push('destroy-a'),
  });
  assert.equal(registry.start().ok, true);
  assert.deepEqual(events, ['boot-a', 'boot-b']);
  assert.equal(registry.stop().ok, true);
  assert.deepEqual(events, ['boot-a', 'boot-b', 'destroy-b', 'destroy-a']);
  assert.throws(() => registry.register({ id: 'a' }), /Duplicate module/);

  const cycle = createModuleRegistry();
  cycle.register({ id: 'a', dependencies: ['b'] });
  cycle.register({ id: 'b', dependencies: ['a'] });
  assert.throws(() => cycle.start(), /dependency cycle/);
  const missing = createModuleRegistry();
  missing.register({ id: 'a', dependencies: ['missing'] });
  assert.throws(() => missing.start(), /Missing module dependency/);
});

test('module registry can retry a failed boot', () => {
  const registry = createModuleRegistry();
  let shouldFail = true;
  registry.register({
    id: 'retry',
    boot: () => {
      if (shouldFail) throw new Error('not ready');
    },
  });
  assert.equal(registry.start().ok, false);
  shouldFail = false;
  assert.equal(registry.start().ok, true);
  assert.equal(registry.stop().ok, true);
});

test('processing guard rejects duplicates and keeps a bounded map', () => {
  const guard = createProcessingGuard({ limit: 2 });
  assert.equal(guard.claim('a').ok, true);
  assert.equal(guard.claim('a').duplicate, true);
  assert.equal(guard.claim('b').ok, true);
  assert.equal(guard.claim('c').ok, true);
  assert.equal(guard.has('a'), false);
  assert.equal(guard.has('c'), true);
  assert.deepEqual(guard.stats(), { tracked: 2, limit: 2, sequence: 3 });
  guard.clear();
  assert.equal(guard.has('c'), false);
  assert.throws(() => guard.claim(''), /Processing key is required/);
});

test('entity lifecycle tracks additions updates removals and player changes', () => {
  const lifecycle = createEntityLifecycle();
  const run = {
    nhanVat: { id: 'player1', ten: 'Player' },
    npc: { a: { ten: 'A' }, b: { id: 'b', ten: 'B' } },
  };
  const before = JSON.stringify(run);
  const first = lifecycle.sync(run);
  assert.equal(first.added, 2);
  assert.equal(first.removal_check, true);
  assert.ok(first.events.some((event) => event.type === 'player_connected'));
  assert.equal(JSON.stringify(run), before);

  run.npc.a.ten = 'A2';
  delete run.npc.b;
  const second = lifecycle.sync(run);
  assert.equal(second.updated, 1);
  assert.equal(second.removed, 1);
  assert.ok(second.events.some((event) => event.type === 'npc_updated'));
  assert.ok(second.events.some((event) => event.type === 'npc_removed'));

  run.nhanVat = { id: 'player2' };
  const third = lifecycle.sync(run);
  assert.equal(third.player_changed, true);
  assert.ok(third.events.some((event) => event.type === 'player_changed'));

  delete run.npc;
  const fourth = lifecycle.sync(run);
  assert.equal(fourth.removal_check, false);
  assert.equal(fourth.removed, 0);
  lifecycle.reset();
  assert.equal(lifecycle.getState().known_npc, 0);
});

test('entity lifecycle does not remove known entities when inspection is truncated', () => {
  const lifecycle = createEntityLifecycle({ inspectLimit: 1 });
  const run = { npc: [{ id: 'a' }, { id: 'b' }] };
  lifecycle.sync(run);
  const report = lifecycle.sync(run);
  assert.equal(report.truncated, true);
  assert.equal(report.removal_check, false);
  assert.equal(report.removed, 0);
});

test('clock blocks duplicate samples and backwards time until reset', () => {
  const guard = createProcessingGuard();
  const clock = createClock({ processingGuard: guard });
  const run = { nam: 10, tick: 1 };
  assert.equal(clock.sync(run).processed, true);
  assert.equal(clock.sync(run).duplicate, true);
  run.nam = 11;
  assert.equal(clock.sync(run).processed, true);
  run.nam = 10;
  const regression = clock.sync(run);
  assert.equal(regression.regression, true);
  assert.equal(regression.processed, false);
  guard.clear();
  clock.reset();
  assert.equal(clock.sync(run).processed, true);
  assert.equal(clock.sync({}).reason, 'no_time_field');
});

test('consistency reports identity and mod data problems without mutation', () => {
  const run = {
    nhanVat: { id: 'player1', tuiDo: {} },
    npc: [{ id: 'a' }, { id: 'a' }, { ten: 'Missing' }],
    modData: { thien_dao: { schemaVersion: 99 } },
  };
  const before = JSON.stringify(run);
  const report = checkConsistency(run);
  assert.equal(report.ok, false);
  assert.equal(report.status, 'error');
  assert.equal(report.checks.find((check) => check.id === 'npc_identity').status, 'warning');
  assert.equal(report.checks.find((check) => check.id === 'mod_data').status, 'error');
  assert.equal(JSON.stringify(run), before);

  const valid = checkConsistency({ nhanVat: { id: 'p' }, npc: { a: { id: 'a' } } });
  assert.equal(valid.ok, true);
  assert.equal(valid.status, 'ok');
});

test('error log and performance meter are bounded and copy their reports', () => {
  const errors = createErrorLog({ limit: 2 });
  errors.capture(new Error('first'), { action: 'one' });
  errors.log('second');
  errors.capture('third');
  assert.equal(errors.list().length, 2);
  assert.deepEqual(errors.list().map((entry) => entry.message), ['second', 'third']);
  const copy = errors.list();
  copy[0].context.injected = true;
  assert.equal(errors.list()[0].context.injected, undefined);

  const times = [0, 5, 10, 20];
  const meter = createPerformanceMeter({ now: () => times.shift() ?? 0, limit: 2 });
  assert.equal(meter.measure('sync', () => 'done'), 'done');
  meter.measure('sync', () => null);
  meter.record('sync', 7);
  const stats = meter.stats('sync');
  assert.equal(stats.count, 3);
  assert.equal(stats.sample_count, 2);
  assert.equal(stats.max_ms, 10);
  assert.equal(stats.last_ms, 7);
});

test('core sync is read-only, duplicate-safe and resettable', () => {
  const { tuTien, run } = makeGame();
  const core = createCore(tuTien);
  const before = JSON.stringify(run);
  const first = core.sync();
  assert.equal(first.ok, true);
  assert.equal(first.entities.added, 2);
  assert.equal(first.clock.processed, true);
  const second = core.sync();
  assert.equal(second.clock.duplicate, true);
  assert.equal(second.clock.processed, false);
  assert.equal(JSON.stringify(run), before);
  const report = core.report();
  assert.equal(report.modules.length, 3);
  assert.equal(report.performance['core.sync'].count, 2);
  assert.equal(report.processing_guard.tracked, 1);
  core.reset();
  assert.equal(core.sync().clock.processed, true);
  assert.equal(core.destroy().ok, true);
  assert.ok(core.report().modules.every((module) => module.status === 'stopped'));
});

test('runtime exposes core actions without changing live state', () => {
  const { tuTien, mod, run } = makeGame();
  const before = JSON.stringify(run);
  assert.equal(bootRuntime(tuTien, mod).ok, true);
  assert.equal(readyRuntime(tuTien, mod).ok, true);
  assert.equal(typeof mod.actions['thien_dao:core-sync'], 'function');
  assert.equal(typeof mod.actions['thien_dao:core-report'], 'function');
  assert.equal(mod.actions['thien_dao:core-sync']().clock.processed, true);
  assert.equal(mod.actions['thien_dao:core-sync']().clock.duplicate, true);
  assert.equal(mod.actions['thien_dao:core-report']().read_only, true);
  assert.equal(JSON.stringify(run), before);
  assert.equal(destroyRuntime(mod).ok, true);
});
