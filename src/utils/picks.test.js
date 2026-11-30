import assert from 'node:assert/strict';
import test from 'node:test';
import { formatPick, hasTradeAssets, sumPickValue } from './picks.js';

test('formatPick shows round, projected slot and points', () => {
  assert.equal(
    formatPick({ year: 2027, round: 1, projectedPick: 16, hillValue: 305.41 }),
    '2027 Round 1 (proj. #16) · 305 pts',
  );
});

test('formatPick marks a missing value as unavailable', () => {
  assert.equal(
    formatPick({ year: 2027, round: 7, projectedPick: 208, hillValue: null }),
    '2027 Round 7 (proj. #208) · value unavailable',
  );
});

test('sumPickValue rounds the total and counts null as zero', () => {
  assert.equal(sumPickValue([{ hillValue: 305.41 }, { hillValue: 3.26 }, { hillValue: null }]), 309);
  assert.equal(sumPickValue([]), 0);
});

test('hasTradeAssets is true when only picks are present', () => {
  assert.equal(
    hasTradeAssets({ teamAPlayers: [], teamBPlayers: [], teamAPicks: [], teamBPicks: [{ id: 'DET-2027-R1' }] }),
    true,
  );
});

test('hasTradeAssets is false when everything is empty', () => {
  assert.equal(
    hasTradeAssets({ teamAPlayers: [], teamBPlayers: [], teamAPicks: [], teamBPicks: [] }),
    false,
  );
});
