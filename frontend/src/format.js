export const pct = (value, digits = 2) => `${(value * 100).toFixed(digits)}%`;

export function worstMethod(methods) {
  if (!methods.length) return null;
  return methods.reduce((a, b) => (b.es > a.es ? b : a));
}
