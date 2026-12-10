// Seeded randomness: everything random in the app goes through an rng from mulberry32.

export function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Returns a shuffled copy; the input array is not changed.
export function shuffle(arr, rng) {
  const out = [...arr];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

// undefined for an empty array.
export function pick(arr, rng) {
  return arr.length ? arr[Math.floor(rng() * arr.length)] : undefined;
}

export function sample(arr, n, rng) {
  return shuffle(arr, rng).slice(0, n);
}
