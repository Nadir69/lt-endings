export function normalize(s) {
  return s.normalize("NFC").trim().toLocaleLowerCase("lt");
}

export function asList(v) {
  return Array.isArray(v) ? v : [v];
}

export function isAccepted(input, accepted) {
  const n = normalize(input);
  return accepted.some((a) => normalize(a) === n);
}

export function splitEnding(form, prefix) {
  if (!form.startsWith(prefix)) return { stem: "", ending: form };
  return { stem: prefix, ending: form.slice(prefix.length) };
}

export function insertAt(value, start, end, ch) {
  const clamp = (n) => Math.min(Math.max(n, 0), value.length);
  const s = clamp(start);
  const e = Math.max(s, clamp(end));
  return { value: value.slice(0, s) + ch + value.slice(e), caret: s + ch.length };
}
