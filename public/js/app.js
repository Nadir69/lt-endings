// DOM wiring: settings -> task -> summary. All logic lives in the pure modules; this file only calls them.
import { insertAt, splitEnding } from "./answer.js";
import { CASES, CASE_NAMES, index, makeBatch } from "./fill.js";
import { paradigmTables } from "./paradigm.js";
import { mulberry32 } from "./rng.js";
import { answerCurrent, createSession, mistakeSpecs, next, restoreSession, resumeIndex, summary } from "./session.js";
import { DEFAULT_SETTINGS, clearSession, loadSession, loadSettings, saveSession, saveSettings } from "./storage.js";
import { formOptions, placeholderWords, resolve } from "./tasks.js";

const NUMBER_RU = { sg: "ед. ч.", pl: "мн. ч." };
const SUPERSCRIPT = ["¹", "²", "³"];
const LT_LETTERS = ["ą", "č", "ę", "ė", "į", "š", "ų", "ū", "ž"];
const PERSIST_KEY = "lt-endings:persist-requested";

export function hintText(hint, showCase) {
  const bits = [hint.base];
  if (showCase) bits.push(hint.caseName);
  if (hint.number) bits.push(NUMBER_RU[hint.number] ?? hint.number);
  return bits.join(" · ");
}

const GENDER_RU = { m: "м. р.", f: "ж. р." };

// "parduotuvė — ж. р." for the feedback list under a wrong answer.
export function genderText({ lemma, gender }) {
  return `${lemma} — ${GENDER_RU[gender] ?? gender}`;
}

// Lines under the verdict: rule and noun gender of every place on a right answer, of places with a mistake on a
// wrong one; then the numeral rule. Places are marked ¹ ² when there are two.
export function feedbackLines(task, partsCorrect) {
  const slots = [...new Set(task.parts.map((p) => p.slot))];
  const allRight = partsCorrect.every(Boolean);
  const lines = [];
  slots.forEach((slot, bi) => {
    const wrong = task.parts.some((p, i) => p.slot === slot && !partsCorrect[i]);
    if (!allRight && !wrong) return;
    const mark = slots.length > 1 ? `${SUPERSCRIPT[bi]} ` : "";
    if (task.rules[bi]) lines.push(mark + task.rules[bi]);
    lines.push(mark + genderText(task.nounGenders[bi]));
  });
  if (task.numeralRule) lines.push(task.numeralRule);
  return lines;
}

export function capitalizeFirst(s) {
  return /^\p{L}/u.test(s) ? s[0].toUpperCase() + s.slice(1) : s;
}

function init() {
  const $ = (id) => document.getElementById(id);
  const screens = { settings: $("screen-settings"), task: $("screen-task"), summary: $("screen-summary") };
  const state = { data: null, settings: loadSettings(), session: null, task: null, lastInput: null };

  function show(name) {
    for (const [k, el] of Object.entries(screens)) el.hidden = k !== name;
    window.scrollTo(0, 0);
  }

  // ---- settings ----
  const form = $("settings-form");
  const caseBoxes = [];
  for (const c of CASES) {
    const label = document.createElement("label");
    label.className = "opt";
    const box = document.createElement("input");
    box.type = "checkbox";
    box.value = c;
    box.addEventListener("change", syncAllBox);
    label.append(box, ` ${CASE_NAMES[c]}`);
    $("cases-list").append(label);
    caseBoxes.push(box);
  }
  function syncAllBox() { $("cases-all").checked = caseBoxes.every((b) => b.checked); }
  $("cases-all").addEventListener("change", (e) => caseBoxes.forEach((b) => { b.checked = e.target.checked; }));

  function fillForm(s) {
    for (const b of form.elements.kinds) b.checked = s.kinds.includes(b.value);
    caseBoxes.forEach((b) => { b.checked = s.cases.includes(b.value); });
    syncAllBox();
    form.elements.number.value = s.number;
    form.elements.answerMode.value = s.answerMode;
    form.elements.size.value = String(s.size);
    form.elements.irregular.checked = s.irregular;
    form.elements.showCase.checked = s.showCase;
    form.elements.showTranslation.checked = s.showTranslation;
  }

  function readForm() {
    return {
      kinds: [...form.elements.kinds].filter((b) => b.checked).map((b) => b.value),
      cases: caseBoxes.filter((b) => b.checked).map((b) => b.value),
      number: form.elements.number.value || DEFAULT_SETTINGS.number,
      answerMode: form.elements.answerMode.value || DEFAULT_SETTINGS.answerMode,
      size: Number(form.elements.size.value) || DEFAULT_SETTINGS.size,
      irregular: form.elements.irregular.checked,
      showCase: form.elements.showCase.checked,
      showTranslation: form.elements.showTranslation.checked,
    };
  }

  function requestPersistOnce() {
    try {
      if (globalThis.localStorage.getItem(PERSIST_KEY)) return;
      if (navigator.storage?.persist) {
        navigator.storage.persist().catch(() => {});
        globalThis.localStorage.setItem(PERSIST_KEY, "1");
      }
    } catch (e) {
      // storage unavailable: skip
    }
  }

  const newRng = () => mulberry32(Date.now() >>> 0);

  const resumeBtn = $("resume-btn");

  function startSession(tasks) {
    state.session = createSession(tasks);
    resumeBtn.hidden = true;
    saveSession(state.session);
    showTask();
  }

  // Offer the saved unfinished batch (if any) next to "Начать".
  function offerResume() {
    const saved = loadSession(state.data);
    state.saved = saved;
    resumeBtn.hidden = !saved;
    if (!saved) return;
    const m = saved.specs.length;
    resumeBtn.textContent = `Продолжить порцию (${Math.min(resumeIndex(saved.answers) + 1, m)} / ${m})`;
  }

  resumeBtn.addEventListener("click", () => {
    const saved = state.saved;
    if (!saved || !state.data) return;
    const { answerMode, showCase, showTranslation } = readForm();
    state.settings = { ...state.settings, answerMode, showCase, showTranslation };
    saveSettings(state.settings);
    state.session = restoreSession(saved.specs.map((s) => resolve(s, state.data)), saved.answers);
    resumeBtn.hidden = true;
    if (resumeIndex(saved.answers) >= saved.specs.length) showSummary();
    else showTask();
  });

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const settings = readForm();
    const err = $("settings-error");
    if (!state.data) return;
    err.hidden = true;
    const specs = settings.kinds.length && settings.cases.length && state.data
      ? makeBatch(state.data, settings, settings.size, newRng()) : [];
    if (!specs.length) {
      err.textContent = "Под эти настройки нет заданий — расширьте падежи, число или части речи.";
      err.hidden = false;
      return;
    }
    state.settings = settings;
    saveSettings(settings);
    requestPersistOnce();
    startSession(specs.map((s) => resolve(s, state.data)));
  });

  // ---- task ----
  const slotsOf = (task) => [...new Set(task.parts.map((p) => p.slot))];

  const isDropdown = () => state.settings.answerMode === "choice";

  // Dropdown mode: each blank word is a bare <select> of whole word forms. Until a choice is made it shows the
  // word's Vardininkas (or "—") in muted colour; that placeholder is not offered in the list.
  function formSelect(task, i, list, twoBlanks) {
    const p = task.parts[i];
    const select = document.createElement("select");
    select.id = `ending-${i}`;
    select.setAttribute("lang", "lt");
    const bi = slotsOf(task).indexOf(p.slot);
    const hint = task.hints[bi];
    const sameSlot = task.parts.filter((q) => q.slot === p.slot);
    const hintWords = hint.base.split(hint.number === null ? " + " : " ");
    const wordLabel = sameSlot.length > 1 ? hintWords[sameSlot.indexOf(p)] : hint.base;
    select.setAttribute("aria-label", `Слово${twoBlanks ? ` ${SUPERSCRIPT[bi]}` : ""}: ${wordLabel}`);
    const placeholder = new Option(placeholderWords(task)[i], "", true, true);
    placeholder.disabled = true;
    placeholder.hidden = true;
    select.append(placeholder);
    for (const e of list) select.append(new Option(e, e));
    select.classList.add("unset");
    select.addEventListener("change", () => {
      select.classList.toggle("unset", select.selectedIndex <= 0);
      $("check-btn").disabled = [...$("sentence").querySelectorAll("select")].some((x) => x.selectedIndex <= 0);
    });
    const wrap = document.createElement("span");
    wrap.className = "blank";
    wrap.append(select);
    return wrap;
  }

  function buildSentence(task, options) {
    const el = $("sentence");
    el.textContent = "";
    const twoBlanks = task.hints.length > 1;
    const slots = slotsOf(task);
    for (const t of task.tokens) {
      if (typeof t === "string") { el.append(t); continue; }
      const idx = task.parts.map((p, i) => (p.slot === slots[t.blank] ? i : -1)).filter((i) => i >= 0);
      if (options) {
        idx.forEach((i, k) => {
          if (k > 0) el.append(" ");
          el.append(formSelect(task, i, options[i], twoBlanks));
        });
        if (twoBlanks) el.append(SUPERSCRIPT[t.blank]);
      } else {
        const words = idx.map(() => "___").join(" ");
        el.append(twoBlanks ? `${words}${SUPERSCRIPT[t.blank]}` : words);
      }
    }
  }

  function showTask() {
    const { session } = state;
    const task = session.tasks[session.index];
    state.task = task;
    state.lastInput = null;
    $("progress").textContent = `${session.index + 1} / ${session.tasks.length}`;
    const options = isDropdown() ? formOptions(task, state.data, newRng()) : null;
    buildSentence(task, options);

    const hints = $("hints");
    hints.textContent = "";
    task.hints.forEach((h, i) => {
      const li = document.createElement("li");
      li.textContent = (task.hints.length > 1 ? `${SUPERSCRIPT[i]} ` : "") + hintText(h, state.settings.showCase);
      hints.append(li);
    });

    $("translation").textContent = task.ru;
    $("translation").hidden = !state.settings.showTranslation;
    $("translate-btn").hidden = state.settings.showTranslation;
    $("feedback").hidden = true;

    const endingForm = $("ending-form");
    endingForm.hidden = false;
    $("ending-rows").hidden = options !== null;
    $("lt-keys").hidden = options !== null;
    $("ending-rows").textContent = "";
    if (options) {
      $("check-btn").disabled = true;
    } else {
      buildEndingRows(task);
      $("check-btn").disabled = false;
    }
    show("task");
    if (options) $("sentence").querySelector("select")?.focus();
    else state.lastInput?.focus();
  }

  function buildEndingRows(task) {
    const rows = $("ending-rows");
    rows.textContent = "";
    const twoBlanks = task.hints.length > 1;
    const slots = [...new Set(task.parts.map((p) => p.slot))];
    task.parts.forEach((p, i) => {
      const row = document.createElement("div");
      row.className = "row";
      const num = document.createElement("span");
      num.className = "num";
      const bi = slots.indexOf(p.slot);
      const sameSlot = task.parts.filter((q) => q.slot === p.slot);
      const base = task.hints[bi].base.split(task.hints[bi].number === null ? " + " : " ");
      num.textContent = twoBlanks ? SUPERSCRIPT[bi] : "";
      const prefix = document.createElement("span");
      prefix.textContent = p.prefix;
      const input = document.createElement("input");
      input.type = "text";
      input.id = `ending-${i}`;
      input.setAttribute("autocapitalize", "off");
      input.setAttribute("autocomplete", "off");
      input.setAttribute("autocorrect", "off");
      input.setAttribute("spellcheck", "false");
      input.setAttribute("lang", "lt");
      input.setAttribute("aria-label", `Окончание${twoBlanks ? ` ${SUPERSCRIPT[slots.indexOf(p.slot)]}` : ""}: ${p.prefix}`);
      input.addEventListener("focus", () => { state.lastInput = input; });
      row.append(num, prefix, input);
      if (sameSlot.length > 1) {
        const word = document.createElement("small");
        word.className = "word";
        word.textContent = base[sameSlot.indexOf(p)];
        row.append(word);
      }
      rows.append(row);
    });
    state.lastInput = rows.querySelector("input");
  }

  $("lt-keys").append(...LT_LETTERS.map((ch) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = ch;
    b.setAttribute("aria-label", `Вставить ${ch}`);
    const insert = () => {
      const input = state.lastInput;
      if (!input || input.disabled) return;
      const { value, caret } = insertAt(input.value, input.selectionStart ?? input.value.length,
        input.selectionEnd ?? input.value.length, ch);
      input.value = value;
      input.focus();
      input.setSelectionRange(caret, caret);
    };
    b.addEventListener("pointerdown", (e) => {
      e.preventDefault(); // keep focus (and the keyboard) in the input
      insert();
    });
    b.addEventListener("click", (e) => { if (e.detail === 0) insert(); }); // keyboard activation
    return b;
  }));

  $("translate-btn").addEventListener("click", () => { $("translation").hidden = !$("translation").hidden; });

  $("ending-form").addEventListener("submit", (e) => {
    e.preventDefault();
    if ($("check-btn").disabled) return;
    const values = state.task.parts.map((_, i) => $(`ending-${i}`).value);
    submit({ mode: isDropdown() ? "word" : "ending", values });
  });

  function submit(response) {
    const task = state.task;
    const result = answerCurrent(state.session, response);
    if (!result) return;
    saveSession(state.session);
    task.parts.forEach((_, i) => {
      const select = $(`ending-${i}`);
      if (!select || select.tagName !== "SELECT") return; // input mode: no selects in the sentence
      select.disabled = true;
      const part = task.parts[i];
      const ok = result.partsCorrect[i];
      select.classList.add(ok ? "right" : "wrong");
      if (!ok) {
        select.setAttribute("aria-invalid", "true");
        const fix = document.createElement("small");
        fix.className = "fix";
        const hidden = document.createElement("span");
        hidden.className = "sr-only";
        hidden.textContent = "правильно: ";
        fix.append(hidden, part.primary);
        select.closest(".blank").append(fix);
      }
    });
    for (const i of $("ending-rows").querySelectorAll("input")) i.disabled = true;
    $("check-btn").disabled = true;
    showFeedback(task, result);
  }

  function paradigmTable(tb, numbered) {
    const table = document.createElement("table");
    table.createCaption().textContent = numbered ? `${SUPERSCRIPT[tb.blank]} ${tb.title}` : tb.title;
    const head = table.createTHead().insertRow();
    head.append(document.createElement("th"));
    for (const n of tb.columns) {
      const th = document.createElement("th");
      th.textContent = tb.labels[n];
      head.append(th);
    }
    const body = table.createTBody();
    for (const row of tb.rows) {
      const tr = body.insertRow();
      if (row.isTaskCase) tr.className = "task-case";
      const th = document.createElement("th");
      th.scope = "row";
      th.textContent = `${row.caseId} ${row.caseName}`;
      tr.append(th);
      for (const n of tb.columns) {
        const td = tr.insertCell();
        row.cells[n].forEach((word, wi) => {
          if (wi > 0) td.append(" ");
          word.forms.forEach((f, fi) => {
            if (fi > 0) td.append(" / ");
            const mark = document.createElement("mark");
            mark.textContent = f.ending;
            td.append(f.stem, mark);
          });
        });
      }
    }
    return table;
  }

  function showFeedback(task, result) {
    const verdict = $("verdict");
    verdict.textContent = result.correct ? "Верно" : "Неверно";
    verdict.className = `verdict ${result.correct ? "ok" : "bad"}`;
    const sentence = $("correct-sentence");
    const rules = $("rules");
    sentence.textContent = "";
    rules.textContent = "";
    $("paradigms").textContent = "";
    const slots = [...new Set(task.parts.map((p) => p.slot))];
    const nodes = [];
    for (const t of task.tokens) {
      if (typeof t === "string") { nodes.push(t); continue; }
      const own = task.parts.filter((p) => p.slot === slots[t.blank]);
      own.forEach((p, k) => {
        if (k > 0) nodes.push(" ");
        const { stem, ending } = splitEnding(p.primary, p.prefix);
        const mark = document.createElement("mark");
        mark.textContent = ending;
        nodes.push(stem, mark);
      });
    }
    if (typeof task.tokens[0] !== "string") {
      // sentence starts with a blank: capitalize the first filled-in letter
      const i = nodes.findIndex((n) => typeof n === "string" ? n : n.textContent);
      const n = nodes[i];
      if (typeof n === "string") nodes[i] = capitalizeFirst(n);
      else n.textContent = capitalizeFirst(n.textContent);
    }
    sentence.append(...nodes.filter((n) => n !== ""));
    if (!result.correct) {
      const tables = paradigmTables(task, result.partsCorrect, state.data);
      $("paradigms").append(...tables.map((tb) => paradigmTable(tb, slots.length > 1)));
    }
    for (const line of feedbackLines(task, result.partsCorrect)) {
      const li = document.createElement("li");
      li.textContent = line;
      rules.append(li);
    }
    $("feedback").hidden = false;
    $("translation").hidden = false;
    $("translate-btn").hidden = true;
    $("next-btn").focus({ preventScroll: true });
    $("verdict").scrollIntoView({ block: "nearest" });
  }

  $("next-btn").addEventListener("click", () => {
    if (next(state.session)) {
      saveSession(state.session);
      showTask();
    } else showSummary();
  });

  // ---- summary ----
  function showSummary() {
    clearSession();
    resumeBtn.hidden = true;
    const s = summary(state.session);
    $("score").textContent = `${s.score} / ${s.total}`;
    const list = $("mistakes");
    list.textContent = "";
    for (const m of s.mistakes) {
      const li = document.createElement("li");
      li.textContent = `${m.sentence} — ${m.given} → ${m.expected}`;
      list.append(li);
    }
    $("retry-btn").hidden = s.mistakes.length === 0;
    show("summary");
  }

  $("retry-btn").addEventListener("click", () => {
    const specs = mistakeSpecs(state.session);
    if (specs.length) startSession(specs.map((s) => resolve(s, state.data)));
  });
  $("again-btn").addEventListener("click", () => {
    const specs = makeBatch(state.data, state.settings, state.settings.size, newRng());
    if (specs.length) startSession(specs.map((s) => resolve(s, state.data)));
  });
  $("to-settings-btn").addEventListener("click", () => { fillForm(state.settings); show("settings"); });

  // ---- boot ----
  const startBtn = form.querySelector('button[type="submit"]');
  startBtn.disabled = true;
  fillForm(state.settings);
  const load = (name) => fetch(`data/${name}.json`).then((r) => {
    if (!r.ok) throw new Error(`${name}.json: ${r.status}`);
    return r.json();
  });
  Promise.all([load("nouns"), load("adjectives"), load("numerals"), load("templates")])
    .then(([nouns, adjectives, numerals, templates]) => {
      state.data = index({ nouns: nouns.items, adjectives: adjectives.items, numerals: numerals.items,
                           templates: templates.items });
      startBtn.disabled = false;
      offerResume();
    })
    .catch((e) => {
      const err = $("settings-error");
      err.textContent = `Не удалось загрузить данные: ${e.message}`;
      err.hidden = false;
    });
  show("settings");
}

if (typeof document !== "undefined") init();
