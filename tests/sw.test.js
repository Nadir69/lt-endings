import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const PUBLIC = fileURLToPath(new URL("../public/", import.meta.url));

function walk(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? walk(join(dir, e.name)) : [join(dir, e.name)]);
}

function precacheList() {
  const src = readFileSync(join(PUBLIC, "sw.js"), "utf8");
  const m = src.match(/const PRECACHE = (\[[\s\S]*?\]);/);
  assert.ok(m, "sw.js must contain `const PRECACHE = [...];`");
  return JSON.parse(m[1]);
}

test("sw.js precache list matches the files in public/ (except sw.js itself)", () => {
  const actual = walk(PUBLIC).map((f) => relative(PUBLIC, f)).filter((f) => f !== "sw.js" && !f.startsWith("."));
  const listed = precacheList();
  assert.ok(listed.includes("./"), "list must include ./");
  assert.deepEqual(listed.filter((p) => p !== "./").sort(), actual.sort());
  assert.equal(new Set(listed).size, listed.length, "no duplicates");
  for (const p of listed) assert.ok(!p.startsWith("/"), `relative path expected: ${p}`);
});

test("cache name is versioned and old caches are deleted on activate", () => {
  const src = readFileSync(join(PUBLIC, "sw.js"), "utf8");
  assert.match(src, /const CACHE = "lt-endings-v\d+";/);
  assert.match(src, /keys\.filter\(\(k\) => k !== CACHE\)/);
});
