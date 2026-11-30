export function formatPick(pick) {
  const value = pick.hillValue == null ? 'value unavailable' : `${Math.round(pick.hillValue)} pts`;
  return `${pick.year} Round ${pick.round} (proj. #${pick.projectedPick}) · ${value}`;
}

export function sumPickValue(picks) {
  return Math.round(picks.reduce((total, pick) => total + (pick.hillValue ?? 0), 0));
}

export function hasTradeAssets({ teamAPlayers, teamBPlayers, teamAPicks, teamBPicks }) {
  return teamAPlayers.length + teamBPlayers.length + teamAPicks.length + teamBPicks.length > 0;
}
