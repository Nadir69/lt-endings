// Picker for "choice" mode: a button as wide as its word, with a pop-up list of whole word forms under it.
// moveIndex and menuShift are pure; createPicker/closePicker need a DOM (document is touched only when called).

// List keyboard: arrows move and stop at the ends, Home/End jump, other keys keep the index.
export function moveIndex(index, key, count) {
  if (key === "ArrowDown") return Math.min(index + 1, count - 1);
  if (key === "ArrowUp") return Math.max(index - 1, 0);
  if (key === "Home") return 0;
  if (key === "End") return count - 1;
  return index;
}

// Horizontal shift (px) that keeps a list at `left` of `width` inside the viewport with a margin on both sides;
// when it cannot fit, the left margin wins.
export function menuShift(left, width, viewport, margin = 8) {
  let dx = Math.min(0, viewport - margin - (left + width));
  if (left + dx < margin) dx = margin - left;
  return dx;
}

// Screen-reader name of a picker: aria-label replaces a button's text, so the word goes into the name too.
export function accessibleName(label, value) {
  return `${label} — ${value || "не выбрано"}`;
}

// A list closes on resize only when the width changed: on phones the toolbar hiding during a scroll changes
// only the height.
export function closesOnResize(openWidth, width) {
  return openWidth !== width;
}

let open = null;   // { wrap, button, menu, width } of the one open list
let wired = false;

export function closePicker({ focus = false } = {}) {
  if (!open) return;
  const { button, menu } = open;
  open = null;
  menu.remove();
  button.setAttribute("aria-expanded", "false");
  if (focus) button.focus();
}

function wireDocument() {
  if (wired) return;
  wired = true;
  document.addEventListener("pointerdown", (e) => { if (open && !open.wrap.contains(e.target)) closePicker(); });
  window.addEventListener("resize", () => {
    if (open && closesOnResize(open.width, document.documentElement.clientWidth)) closePicker();
  });
}

// <span class="blank"><button class="pick unset">placeholder</button></span>; button.value is "" until a word is
// picked, then the word. onChange runs after each pick.
export function createPicker({ id, label, placeholder, options, onChange }) {
  wireDocument();
  const wrap = document.createElement("span");
  wrap.className = "blank";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "pick unset";
  button.id = id;
  button.value = "";
  button.textContent = placeholder;
  button.setAttribute("lang", "lt");
  button.setAttribute("aria-label", accessibleName(label, ""));
  button.setAttribute("aria-haspopup", "listbox");
  button.setAttribute("aria-expanded", "false");

  function choose(word) {
    button.textContent = word;
    button.value = word;
    button.classList.remove("unset");
    button.setAttribute("aria-label", accessibleName(label, word));
    closePicker({ focus: true });
    onChange?.();
  }

  // focusRow: opened from the keyboard — focus goes to the picked row (or the first); a tap leaves focus on the
  // button so no row looks pre-selected.
  function openMenu(focusRow) {
    if (button.disabled) return;
    closePicker();
    const menu = document.createElement("ul");
    menu.className = "menu";
    menu.setAttribute("role", "listbox");
    menu.setAttribute("aria-label", label);
    for (const word of options) {
      const li = document.createElement("li");
      li.setAttribute("role", "option");
      li.setAttribute("lang", "lt");
      li.setAttribute("aria-selected", String(word === button.value));
      li.tabIndex = -1;
      li.textContent = word;
      li.addEventListener("click", () => choose(word));
      menu.append(li);
    }
    menu.addEventListener("keydown", (e) => {
      const items = [...menu.children];
      const i = items.indexOf(document.activeElement);
      if (e.key === "Escape" || e.key === "Tab") {
        e.preventDefault();
        closePicker({ focus: true });
      } else if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        if (i >= 0) choose(options[i]);
      } else {
        const j = moveIndex(i, e.key, items.length);
        if (j !== i) {
          e.preventDefault();
          items[j].focus();
        }
      }
    });
    wrap.append(menu);
    button.setAttribute("aria-expanded", "true");
    const width = document.documentElement.clientWidth;
    open = { wrap, button, menu, width };
    const r = menu.getBoundingClientRect();
    const dx = menuShift(r.left, r.width, width);
    if (dx) menu.style.left = `${dx}px`;
    menu.scrollIntoView({ block: "nearest" });
    if (focusRow) focusFirstRow();
  }

  function focusFirstRow() {
    const items = [...open.menu.children];
    (items.find((li) => li.getAttribute("aria-selected") === "true") ?? items[0])?.focus({ preventScroll: true });
  }

  button.addEventListener("click", (e) => {
    if (open?.button === button) closePicker();
    else openMenu(e.detail === 0);   // detail 0: Enter/Space, not a pointer
  });
  button.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowDown") return;
    e.preventDefault();
    if (open?.button === button) focusFirstRow();
    else openMenu(true);
  });
  wrap.append(button);
  return wrap;
}
