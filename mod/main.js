import { bootRuntime, readyRuntime } from './src/core/runtime.js';
import { API_VERSION, MOD_ID, VERSION } from './src/core/version.js';

function boot(tuTien, mod) {
  return bootRuntime(tuTien, mod);
}

function ready(tuTien, mod) {
  return readyRuntime(tuTien, mod);
}

(window.tuTienMods ??= []).push({
  id: MOD_ID,
  name: 'Thiên Đạo',
  version: VERSION,
  apiVersion: API_VERSION,
  boot,
  ready,
});
