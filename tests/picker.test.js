import test from "node:test";
import assert from "node:assert/strict";
import { accessibleName, closesOnResize, menuShift, moveIndex } from "../public/js/picker.js";

test("moveIndex: arrows clamp, Home/End jump, other keys keep", () => {
  assert.equal(moveIndex(-1, "ArrowDown", 5), 0);
  assert.equal(moveIndex(4, "ArrowDown", 5), 4);
  assert.equal(moveIndex(0, "ArrowUp", 5), 0);
  assert.equal(moveIndex(2, "Home", 5), 0);
  assert.equal(moveIndex(2, "End", 5), 4);
  assert.equal(moveIndex(2, "a", 5), 2);
});

test("menuShift: stays when it fits, moves left at the right edge, never past the left margin", () => {
  assert.equal(menuShift(20, 150, 400), 0);
  assert.equal(menuShift(300, 150, 400), -58);
  assert.equal(menuShift(100, 500, 400), -92);
});

test("accessibleName: the label with the picked word, or 'не выбрано' before a pick", () => {
  assert.equal(accessibleName("Слово ¹: knyga", ""), "Слово ¹: knyga — не выбрано");
  assert.equal(accessibleName("Слово ¹: knyga", "knygą"), "Слово ¹: knyga — knygą");
});

test("closesOnResize: only a change of width closes the list (not the toolbar changing the height)", () => {
  assert.equal(closesOnResize(380, 380), false);
  assert.equal(closesOnResize(380, 640), true);
});
