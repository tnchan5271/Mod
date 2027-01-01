import { registerFoundationActions } from './actions.js';
import { log } from './game.js';
import { createModLifecycle } from './lifecycle.js';
import { bootSpike, readySpike } from './spike.js';

const runtimes = new WeakMap();

export function bootRuntime(tuTien, mod) {
  const existing = runtimes.get(mod);
  if (existing) return existing.boot();
  const lifecycle = createModLifecycle({
    boot: () => {
      bootSpike(tuTien, mod);
      registerFoundationActions(tuTien, mod);
    },
    ready: () => readySpike(tuTien, mod),
  });
  runtimes.set(mod, lifecycle);
  lifecycle.onCleanup(() => runtimes.delete(mod));
  if (typeof mod.onDestroy === 'function') {
    mod.onDestroy(() => lifecycle.destroy());
  }
  const result = lifecycle.boot();
  if (!result.ok) log(mod, `Boot failed: ${result.error}`);
  return result;
}

export function readyRuntime(tuTien, mod) {
  const lifecycle = runtimes.get(mod);
  if (!lifecycle) return { ok: false, state: 'idle', error: 'Mod chưa boot' };
  const result = lifecycle.ready();
  if (!result.ok) log(mod, `Ready failed: ${result.error}`);
  return result;
}

export function destroyRuntime(mod) {
  const lifecycle = runtimes.get(mod);
  if (!lifecycle) return { ok: true, state: 'destroyed', already: true };
  return lifecycle.destroy();
}
