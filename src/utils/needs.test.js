import assert from 'node:assert/strict';
import test from 'node:test';
import { formatGap } from './needs.js';

test('formatGap signs positive gaps and keeps one decimal', () => {
  assert.equal(formatGap(1), '+1.0');
  assert.equal(formatGap(0.25), '+0.3');
});

test('formatGap shows zero without a sign', () => {
  assert.equal(formatGap(0), '0.0');
  assert.equal(formatGap(-0.04), '0.0');
});

test('formatGap keeps the minus sign on negative gaps', () => {
  assert.equal(formatGap(-0.5), '-0.5');
  assert.equal(formatGap(-2), '-2.0');
});
