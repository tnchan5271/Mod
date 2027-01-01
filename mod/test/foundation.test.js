import test from 'node:test';
import assert from 'node:assert/strict';
import { normalizeConfig } from '../src/core/config.js';
import { createModLifecycle } from '../src/core/lifecycle.js';
import { inspectNativeRun } from '../src/core/inspect.js';
import { createEntityRegistry } from '../src/core/registry.js';
import { createModDataDraft, migrateModData, readModData } from '../src/core/persistence.js';
import { bootRuntime, destroyRuntime, readyRuntime } from '../src/core/runtime.js';

function makeGame() {
  const character = { id: 'player1', ten: 'Player', tuiDo: { linhThach: 100 } };
  const run = {
    nhanVat: character,
    npc: {
      npc1: { ten: 'NPC 1' },
      npc2: { id: 'npc2', ten: 'NPC 2' },
    },
    npcList: [{ id: 'legacy' }],
    nam: 12,
    modData: { thien_dao: { note: 'keep' } },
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
  return { tuTien, mod, run, character };
}

test('config keeps foundation read-only and bounds inspection', () => {
  const config = normalizeConfig({ inspectLimit: 25, readOnly: false, namespace: 'other' });
  assert.equal(config.readOnly, true);
  assert.equal(config.namespace, 'thien_dao');
  assert.equal(config.inspectLimit, 25);
  assert.equal(normalizeConfig({ inspectLimit: -1 }).inspectLimit, 500);
});

test('entity registry uses canonical npc ids and bounds scanned entries', () => {
  const run = {
    npc: [
      { id: 'a', ten: 'A' },
      { nhanVatId: 'a', ten: 'Duplicate' },
      { id: 'b', ten: 'B' },
      { ten: 'Missing id' },
    ],
  };
  const before = JSON.stringify(run);
  const registry = createEntityRegistry(run, { inspectLimit: 2 });
  assert.equal(registry.get('a').name, 'A');
  assert.equal(registry.get('b'), null);
  assert.equal(registry.get('Missing id'), null);
  assert.deepEqual(registry.stats(), {
    collection: 'npc',
    type: 'array',
    total: 4,
    scanned: 2,
    count: 1,
    missing_id: 0,
    truncated: true,
  });
  assert.equal(JSON.stringify(run), before);
});

test('native inspection separates legacy collections from canonical registry', () => {
  const { tuTien, run } = makeGame();
  const before = JSON.stringify(run);
  const report = inspectNativeRun(tuTien);
  assert.equal(report.ok, true);
  assert.equal(report.read_only, true);
  assert.equal(report.version_match, true);
  assert.equal(report.target_game_version, '0.3.7a');
  assert.equal(report.npc_registry.count, 2);
  assert.deepEqual(report.legacy_collections_present, ['npcList']);
  assert.equal(JSON.stringify(run), before);
});

test('mod data migration is cloned and rejects unsupported schemas', () => {
  const original = { note: 'keep', nested: { count: 1 } };
  const migrated = migrateModData(original);
  assert.equal(migrated.schemaVersion, 1);
  assert.equal(original.schemaVersion, undefined);
  migrated.nested.count = 2;
  assert.equal(original.nested.count, 1);
  assert.throws(() => migrateModData({ schemaVersion: 99 }), /Unsupported mod data schema/);
});

test('draft mod data never creates or mutates live modData', () => {
  const { tuTien, run } = makeGame();
  const before = JSON.stringify(run);
  const report = createModDataDraft(tuTien);
  assert.equal(report.ok, true);
  assert.equal(report.read_only, true);
  assert.equal(report.schema_version, 1);
  assert.equal(report.has_existing_data, true);
  assert.equal(report.changed, true);
  assert.equal(report.live_unchanged, true);
  assert.equal(JSON.stringify(run), before);
  assert.equal(readModData(run).schemaVersion, undefined);
  const readCopy = readModData(run);
  readCopy.note = 'changed';
  assert.equal(run.modData.thien_dao.note, 'keep');

  delete run.modData;
  const emptyReport = createModDataDraft(tuTien);
  assert.equal(emptyReport.ok, true);
  assert.equal(emptyReport.has_existing_data, false);
  assert.equal(emptyReport.live_unchanged, true);
  assert.equal(Object.hasOwn(run, 'modData'), false);
});

test('lifecycle is idempotent and runs cleanup in reverse order', () => {
  const events = [];
  const lifecycle = createModLifecycle({
    boot: () => events.push('boot'),
    ready: () => events.push('ready'),
  });
  lifecycle.onCleanup(() => events.push('cleanup-1'));
  lifecycle.onCleanup(() => events.push('cleanup-2'));
  assert.equal(lifecycle.boot().ok, true);
  assert.equal(lifecycle.boot().already, true);
  assert.equal(lifecycle.ready().ok, true);
  assert.equal(lifecycle.ready().already, true);
  assert.equal(lifecycle.destroy().ok, true);
  assert.equal(lifecycle.destroy().already, true);
  assert.deepEqual(events, ['boot', 'ready', 'cleanup-2', 'cleanup-1']);
});

test('runtime registers inspect and draft actions without live writes', () => {
  const { tuTien, mod, run } = makeGame();
  const before = JSON.stringify(run);
  assert.equal(bootRuntime(tuTien, mod).ok, true);
  assert.equal(readyRuntime(tuTien, mod).ok, true);
  assert.equal(typeof mod.actions['thien_dao:spike'], 'function');
  assert.equal(typeof mod.actions['thien_dao:inspect'], 'function');
  assert.equal(typeof mod.actions['thien_dao:draft'], 'function');
  assert.equal(mod.actions['thien_dao:inspect']().npc_registry.count, 2);
  assert.equal(mod.actions['thien_dao:draft']().live_unchanged, true);
  assert.equal(JSON.stringify(run), before);
  assert.equal(destroyRuntime(mod).ok, true);
  assert.equal(mod.destroyHandlers.length, 1);
  assert.equal(mod.destroyHandlers[0]().already, true);
});
