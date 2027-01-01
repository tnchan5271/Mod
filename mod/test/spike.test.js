import test from 'node:test';
import assert from 'node:assert/strict';
import { runTechnicalSpike, bootSpike, readySpike } from '../src/core/spike.js';
import { inspectRun } from '../src/core/inspect.js';
import { findNpc, getInventory } from '../src/core/game.js';

function makeGame() {
  const character = { id: 'npc1', ten: 'NPC 1', tuiDo: { linhThach: 100 } };
  const run = { nhanVat: character };
  const tuTien = {
    gameVersion: '0.3.6',
    state() {
      return { run };
    },
  };
  const mod = {
    logs: [],
    toasts: [],
    actions: {},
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
  };
  return { tuTien, mod, character, run };
}

test('spike reads inventory and keeps live state unchanged', () => {
  const { tuTien, mod, character } = makeGame();
  const before = JSON.stringify(character.tuiDo);
  const report = runTechnicalSpike(tuTien, mod);
  assert.equal(report.ok, true);
  assert.equal(report.read_only, true);
  assert.equal(report.npc_id, 'npc1');
  assert.equal(report.draft_transaction, true);
  assert.equal(report.original_unchanged, true);
  assert.equal(report.npc_count, 0);
  assert.equal(JSON.stringify(character.tuiDo), before);
  assert.equal(getInventory(character).linhThach, 100);
});

test('inventory read does not create missing inventory', () => {
  const character = { id: 'npc1' };
  assert.deepEqual(getInventory(character), {});
  assert.equal(Object.hasOwn(character, 'tuiDo'), false);
});

test('inspection reports identities, collections and candidate time fields without mutation', () => {
  const { tuTien, run } = makeGame();
  run.npcList = [
    { id: 'npc2', ten: 'NPC 2' },
    { ten: 'NPC không id' },
  ];
  run.nhanVatKhac = { npc3: { nhanVatId: 'npc3', ten: 'NPC 3' } };
  run.gameTime = 12;
  run.name = 'NPC 1';
  const before = JSON.stringify(run);
  const report = inspectRun(tuTien);
  assert.equal(report.ok, true);
  assert.equal(report.read_only, true);
  assert.equal(report.player.id, 'npc1');
  assert.equal(report.npc_count, 3);
  assert.equal(report.npc_missing_id, 1);
  assert.deepEqual(report.candidate_time_fields, ['gameTime']);
  assert.equal(JSON.stringify(run), before);
});

test('findNpc uses stable ids and never falls back to a display name', () => {
  const { tuTien, run } = makeGame();
  const namedOnly = { ten: 'npc2' };
  const identified = { id: 'npc2', ten: 'Identified NPC' };
  run.npcList = [namedOnly, identified];
  assert.equal(findNpc(tuTien, 'npc2'), identified);
  assert.equal(findNpc(tuTien, 'NPC 2'), null);
  run.nhanVatKhac = { alias: { ten: 'Alias name' } };
  assert.equal(findNpc(tuTien, 'alias'), run.nhanVatKhac.alias);
  assert.equal(findNpc(tuTien, 'Alias name'), null);
});

test('inspection deduplicates NPC identities across collections', () => {
  const { tuTien, run } = makeGame();
  run.npc = [{ id: 'shared', ten: 'First copy' }];
  run.npcList = [
    { nhanVatId: 'shared', ten: 'Second copy' },
    { ten: 'Unknown identity' },
  ];
  const report = inspectRun(tuTien);
  assert.equal(report.npc_count, 2);
  assert.equal(report.npc_missing_id, 1);
  assert.equal(report.npc_collections[0].count, 1);
  assert.equal(report.npc_collections[1].count, 2);
});

test('spike reports missing run', () => {
  const { mod } = makeGame();
  const tuTien = {
    state() {
      return {};
    },
  };
  const report = runTechnicalSpike(tuTien, mod);
  assert.equal(report.ok, false);
  assert.match(report.error, /Chưa vào kiếp chơi/);
});

test('boot and ready register spike action and logs', () => {
  const { tuTien, mod } = makeGame();
  bootSpike(tuTien, mod);
  readySpike(tuTien, mod);
  assert.equal(typeof mod.actions['thien_dao:spike'], 'function');
  const result = mod.actions['thien_dao:spike']();
  assert.match(result, /Spike OK/);
  assert.ok(mod.logs.length >= 2);
  assert.equal(mod.toasts.length, 1);
});
