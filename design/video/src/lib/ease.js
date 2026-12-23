export const clamp = (x, low = 0, high = 1) => Math.min(high, Math.max(low, x));
export const lerp = (a, b, k) => a + (b - a) * k;
/** 0 before `start`, 1 after `end`, linear between. */
export const ramp = (t, start, end) => clamp((t - start) / (end - start));
export const inOut = (k) => (k < 0.5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2);
export const out = (k) => 1 - (1 - k) ** 4;
export const outBack = (k) => 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2;
/** A repeatable stand-in for Math.random: the same seed always gives the same number in 0..1. */
export const noise = (seed) => {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};
