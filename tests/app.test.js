import test from "node:test";
import assert from "node:assert/strict";
import { hintText } from "../public/js/app.js";

const hint = { base: "knyga", number: "sg", caseName: "Kilmininkas" };

test("hintText: base and number", () => {
  assert.equal(hintText(hint, false), "knyga · ед. ч.");
});

test("hintText: with case, plural", () => {
  assert.equal(hintText({ ...hint, number: "pl" }, true), "knyga · Kilmininkas · мн. ч.");
});
