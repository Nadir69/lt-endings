import { checkAnswer } from "./tasks.js";

const SLOT_SEP = " … ";

// Parts grouped per blank, in blank order: [[part, part], [part], ...].
function groupParts(task) {
  const groups = [];
  task.parts.forEach((p, i) => {
    if (i > 0 && task.parts[i - 1].slot === p.slot) groups[groups.length - 1].push(i);
    else groups.push([i]);
  });
  return groups;
}

function joinWords(task, words) {
  return groupParts(task).map((g) => g.map((i) => words[i]).join(" ")).join(SLOT_SEP);
}

function givenOf(task, response) {
  return joinWords(task, task.parts.map((p, i) => p.prefix + String(response.values[i] ?? "").trim()));
}

function sentenceOf(task) {
  const groups = groupParts(task);
  const s = task.tokens
    .map((t) => (typeof t === "string" ? t : groups[t.blank].map(() => "___").join(" ")))
    .join("");
  return /^\p{L}/u.test(s) ? s[0].toUpperCase() + s.slice(1) : s;
}

export function createSession(tasks) {
  return { tasks, index: 0, answers: tasks.map(() => null) };
}

export function answerCurrent(session, response) {
  const task = session.tasks[session.index];
  if (!task || session.answers[session.index]) return null;
  const { correct, partsCorrect } = checkAnswer(task, response);
  const result = { correct, partsCorrect, given: givenOf(task, response) };
  session.answers[session.index] = result;
  return result;
}

export function next(session) {
  if (session.index + 1 >= session.tasks.length) return false;
  session.index += 1;
  return true;
}

export function summary(session) {
  const mistakes = [];
  let score = 0;
  session.tasks.forEach((task, i) => {
    const a = session.answers[i];
    if (!a) return;
    if (a.correct) score += 1;
    else mistakes.push({ sentence: sentenceOf(task), given: a.given, expected: task.primaryFull });
  });
  return { score, total: session.tasks.length, mistakes };
}

export function mistakeSpecs(session) {
  return session.tasks.filter((_, i) => session.answers[i] && !session.answers[i].correct).map((t) => t.spec);
}

// Index of the first unanswered task; answers.length when every task is answered (the summary is next).
export function resumeIndex(answers) {
  const i = answers.findIndex((a) => !a);
  return i === -1 ? answers.length : i;
}

export function restoreSession(tasks, answers) {
  return { tasks, index: Math.min(resumeIndex(answers), tasks.length - 1), answers };
}
