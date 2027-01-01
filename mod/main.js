import { bootSpike, readySpike } from './src/core/spike.js';
import { MOD_ID, VERSION } from './src/core/version.js';

function boot(tuTien, mod) {
  bootSpike(tuTien, mod);
}

function ready(tuTien, mod) {
  readySpike(tuTien, mod);
}

(window.tuTienMods ??= []).push({
  id: MOD_ID,
  name: 'Thiên Đạo',
  version: VERSION,
  apiVersion: 1,
  boot,
  ready,
});
