export function formatGap(gap) {
  const text = Math.abs(gap).toFixed(1);
  if (Number(text) === 0) return '0.0';
  return gap > 0 ? `+${text}` : `-${text}`;
}
