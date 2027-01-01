import test from 'node:test';
import assert from 'node:assert/strict';
import { runTechnicalSpike, bootSpike, readySpike } from '../src/core/spike.js';
import { getInventory } from '../src/core/game.js';

function makeGame() {
  const character = { id: 'npc1', ten: 'NPC 1', tuiDo: { linhThach: 100 } };
  const tuTien = {
    gameVersion: '0.3.6',
    state() {
      return { run: { nhanVat: character } };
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
  return { tuTien, mod, character };
}

test('spike reads inventory and keeps live state unchanged', () => {
  const { tuTien, mod, character } = makeGame();
  const before = JSON.stringify(character.tuiDo);
  const report = runTechnicalSpike(tuTien, mod);
  assert.equal(report.ok, true);
  assert.equal(report.npc_id, 'npc1');
  assert.equal(report.draft_transaction, true);
  assert.equal(report.original_unchanged, true);
  assert.equal(JSON.stringify(character.tuiDo), before);
  assert.equal(getInventory(character).linhThach, 100);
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
