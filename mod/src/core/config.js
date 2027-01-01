import { MOD_ID, SCHEMA_VERSION } from './version.js';

export const DEFAULT_INSPECT_LIMIT = 500;

export function normalizeConfig(overrides = {}) {
  const source = overrides && typeof overrides === 'object' ? overrides : {};
  const inspectLimit = Number.isInteger(source.inspectLimit) && source.inspectLimit > 0
    ? source.inspectLimit
    : DEFAULT_INSPECT_LIMIT;
  return Object.freeze({
    namespace: MOD_ID,
    schemaVersion: SCHEMA_VERSION,
    readOnly: true,
    inspectLimit,
  });
}
