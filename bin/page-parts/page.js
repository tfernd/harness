const page = JSON.parse(document.querySelector("[data-page]").textContent);
const frame = document.querySelector("[data-frame]");
const overview = document.querySelector("[data-overview]");
const stage = document.querySelector("[data-stage]");
const savedLine = document.querySelector("[data-saved]");
const backButton = document.querySelector('[data-go="back"]');
const nextButton = document.querySelector('[data-go="next"]');
const wideScreen = window.matchMedia("(min-width: 960px)");

const STORAGE_KEY = `harness-page:${page.id}`;
const FINISHED_ID = `finished-${page.round}`;
const CLOUD_WAIT_MS = 10000;
const NOTE_DELAY_MS = 500;
const COMMENT_MAX_BYTES = 3800;
const KINDS = {
  question: { name: "Needs your answer" },
  broken: { name: "Rule I did not follow" },
  slip: { name: "Mistake still there" },
  liberty: { name: "Done without asking you" },
  change: { name: "Changed, please check" },
};
const VERDICTS = { done: ["Done.", "is-good"], partial: ["Partly done.", "is-warn"], blocked: ["Blocked.", "is-bad"] };
const ASK_TONES = { done: "is-good", partly: "is-warn", "not done": "is-bad", dropped: "" };

const store = { view: "overview", index: 0, answers: readLocalAnswers(), cloud: null, comments: null, unsaved: new Set(), writes: new Map(), timers: new Map() };

function report(what, error) {
  console.warn(`harness page: ${what}`, error);
  return false;
}

function readLocalAnswers() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}");
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch (error) {
    report("the answers kept on this device could not be read", error);
    return {};
  }
}

function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined && text !== "") element.textContent = text;
  return element;
}

function makeButton(className, text, onClick) {
  const button = make("button", className, text);
  button.type = "button";
  button.addEventListener("click", onClick);
  return button;
}

function getAnswer(id) {
  const answer = store.answers[id] ?? { choices: [], note: "", t: 0 };
  const card = page.cards.find((known) => known.id === id);
  if (!card) return answer;
  return { ...answer, choices: answer.choices.filter((choice) => card.options.some((option) => option.label === choice)) };
}

function isAnswered(id) {
  const answer = getAnswer(id);
  return answer.choices.length > 0 || answer.note.trim() !== "";
}

function countAnswered() {
  return page.cards.filter((card) => isAnswered(card.id)).length;
}

function say(text) {
  savedLine.textContent = text;
}

function saveLocally() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(store.answers));
    return true;
  } catch (error) {
    return report("this device keeps no answers", error);
  }
}

async function writeToCloud(id) {
  const answer = store.answers[id];
  const write = store.cloud.doc(`answers/${id}`).set({ ...answer }).then(() => true);
  const isWritten = await limitTime(write.catch((error) => report("an answer was not saved online", error)), CLOUD_WAIT_MS);
  if (isWritten && store.answers[id].t === answer.t) store.unsaved.delete(id);
}

function queueWrite(id) {
  const previous = store.writes.get(id) ?? Promise.resolve();
  const write = previous.then(() => (store.unsaved.has(id) ? writeToCloud(id) : undefined));
  store.writes.set(id, write);
  return write;
}

async function flush() {
  const isLocal = saveLocally();
  if (store.cloud) await Promise.all([...store.unsaved].map(queueWrite));
  const isSaved = Boolean(store.cloud) && store.unsaved.size === 0;
  if (isSaved) say("Saved");
  else if (!isLocal) say("Not saved: copy your answers at the end");
  else say(store.cloud ? "Saved on this device only" : "Saved on this device");
  return isSaved;
}

function save(id) {
  store.unsaved.add(id);
  return flush();
}

function setAnswer(card, changes) {
  const known = getAnswer(card.id);
  const t = Math.max(Date.now(), known.t + 1);
  store.answers[card.id] = { kind: card.kind, item: card.text, choices: known.choices, note: known.note, ...changes, t };
}

function toggleChoice(card, label) {
  const { choices } = getAnswer(card.id);
  const isOn = choices.includes(label);
  const others = card.isMany ? choices.filter((choice) => choice !== label) : [];
  setAnswer(card, { choices: isOn ? others : [...others, label] });
  save(card.id);
  render();
}

function typeNote(card, note) {
  setAnswer(card, { note });
  store.unsaved.add(card.id);
  saveLocally();
  clearTimeout(store.timers.get(card.id));
  store.timers.set(card.id, setTimeout(() => {
    store.timers.delete(card.id);
    flush();
    renderOverview();
    renderBar();
  }, NOTE_DELAY_MS));
}

function describeAnswer(card) {
  const { choices, note } = getAnswer(card.id);
  const chosen = choices.join(", ");
  const words = note.trim();
  return [chosen, words && `"${words}"`].filter(Boolean).join(": ");
}

function makeTranscript() {
  const answered = page.cards.filter((card) => isAnswered(card.id));
  const lines = answered.map((card) => `- ${KINDS[card.kind].name}: ${card.text} => ${describeAnswer(card)}`);
  const extra = getAnswer(FINISHED_ID).note.trim();
  const skipped = page.cards.length - answered.length;
  const opening = page.kind === "signoff" ? "Sign-off of" : "Answers to";
  return [`${opening} "${page.title}": ${answered.length} answered, ${skipped} skipped.`, ...lines, ...(extra ? [`Also: ${extra}`] : [])].join("\n");
}

function cutToBytes(text, limit) {
  const bytes = new TextEncoder().encode(text);
  if (bytes.length <= limit) return text;
  const cut = new TextDecoder().decode(bytes.slice(0, limit)).replace(/\uFFFD+$/, "");
  return `${cut}\n(cut here: the rest is in the page's answers collection)`;
}

function makeRow(tag, { text, state = "", tone = "", line = "" }) {
  const row = make(tag, "row");
  row.append(make("span", "row-text", text), make("span", `row-state ${tone}`.trim(), state));
  if (line) row.append(make("span", "row-line", line));
  return row;
}

function makeSettledRow({ item, answer, did }) {
  const row = makeRow("div", { text: item, line: did });
  row.append(make("span", "row-said", `You: ${answer}`));
  return row;
}

function makeGroup(title, rows) {
  const group = make("section", "group");
  const list = make("ul", "rows");
  for (const row of rows) {
    const item = make("li");
    item.append(row);
    list.append(item);
  }
  group.append(make("h2", "group-title", title), list);
  return group;
}

function makeCardRow(card) {
  const index = page.cards.indexOf(card);
  const row = makeRow("button", { text: card.text, state: describeAnswer(card) || "Open" });
  row.type = "button";
  const isShown = store.view === "card" || (store.view === "overview" && wideScreen.matches);
  row.classList.toggle("is-current", isShown && index === store.index);
  row.addEventListener("click", () => show("card", index));
  return row;
}

function makeMeter(value, largest, unit) {
  const meter = make("div", "meter");
  const room = make("div", "meter-room");
  const fill = make("div", "meter-fill");
  fill.style.setProperty("--share", String(largest > 0 ? Math.abs(value) / largest : 0));
  room.append(fill);
  meter.append(room, make("span", "meter-value", `${formatNumber(value)} ${unit}`.trim()));
  return meter;
}

function makeBars(bars, unit) {
  const largest = Math.max(0, ...bars.map(({ value }) => Math.abs(value)));
  const list = make("ul", "bars");
  for (const { label, value, main } of bars) {
    const item = make("li", main ? "bar-item is-main" : "bar-item");
    item.append(make("span", "bar-name", label), makeMeter(value, largest, unit));
    list.append(item);
  }
  return list;
}

function makeTable({ head, rows }, name) {
  const room = make("div", "table-room");
  room.tabIndex = 0;
  room.setAttribute("role", "region");
  room.setAttribute("aria-label", name);
  const table = make("table", "table");
  const headRow = make("tr");
  for (const text of head) {
    const cell = make("th", "", String(text));
    cell.scope = "col";
    headRow.append(cell);
  }
  const top = make("thead");
  top.append(headRow);
  const body = make("tbody");
  for (const row of rows) {
    const line = make("tr");
    line.append(...row.map((value) => make("td", typeof value === "number" ? "is-number" : "", typeof value === "number" ? formatNumber(value) : String(value))));
    body.append(line);
  }
  table.append(top, body);
  room.append(table);
  return room;
}

function makeSteps(steps) {
  const list = make("ol", "steps");
  list.append(...steps.map((text) => make("li", "step", text)));
  return list;
}

function makeSection(section) {
  const block = make("section", "group");
  block.append(make("h2", "group-title", section.heading));
  if (section.picture) block.append(makePicture(section.picture, section.heading));
  if (section.bars) block.append(makeBars(section.bars, section.unit ?? ""));
  if (section.table) block.append(makeTable(section.table, section.heading));
  if (section.steps) block.append(makeSteps(section.steps));
  if (section.text) block.append(make("p", "section-text", section.text));
  return block;
}

function makeCounts() {
  const numQuestions = page.cards.filter((card) => card.kind === "question").length;
  const numChecks = page.cards.length - numQuestions;
  const counts = [numQuestions > 0 && `${numQuestions} to answer`, numChecks > 0 && `${numChecks} to check`].filter(Boolean).join(", ");
  if (counts) return make("p", "todo", `${counts}. Skip what you do not care about.`);
  return page.kind === "signoff" ? make("p", "todo", "Nothing needs you.") : null;
}

function makeListGroup(title, rows) {
  return rows.length > 0 ? makeGroup(title, rows.map((row) => makeRow("div", row))) : null;
}

function renderOverview() {
  const [word, tone] = VERDICTS[page.verdict] ?? ["", ""];
  const answer = make("p", "answer");
  answer.append(...(word ? [make("span", `verdict ${tone}`, word), " "] : []), page.answer);
  const groups = Object.entries(KINDS).map(([kind, { name }]) => {
    const cards = page.cards.filter((card) => card.kind === kind);
    return cards.length > 0 ? makeGroup(name, cards.map(makeCardRow)) : null;
  });
  const asks = makeListGroup("What you asked for", page.asks.map((ask) => ({ text: ask.ask, state: ask.state, tone: ASK_TONES[ask.state], line: ask.note })));
  const settled = page.settled.length > 0 ? makeGroup("What you decided", page.settled.map(makeSettledRow)) : null;
  const fixed = makeListGroup("Mistakes I made and fixed", page.fixed);
  const unproven = makeListGroup("Not proven", page.unproven.map((text) => ({ text })));
  const compared = page.compared ? make("p", "skip", `Checked against: ${page.compared}`) : null;
  const sections = page.sections.map(makeSection);
  const parts = page.kind === "signoff" ? [asks, ...groups, settled, ...sections] : [...sections, ...groups, settled];
  overview.replaceChildren(...[make("h1", "title", page.title), answer, makeCounts(), ...parts, unproven, fixed, compared].filter(Boolean));
}

function makePicture(source, name) {
  const figure = make("figure", "shot");
  const image = make("img", "shot-image");
  image.src = source;
  image.alt = name;
  figure.append(image);
  return figure;
}

function formatNumber(value) {
  return value.toLocaleString("en", { maximumFractionDigits: 3 });
}

function makeSide(card, key, largest) {
  const side = make("div", `side is-${key}`);
  const content = card[key];
  side.append(make("p", "side-name", key === "before" ? "Before" : "After"));
  if (content.picture) side.append(makePicture(content.picture, `${key}: ${card.text}`));
  if (content.text !== undefined) side.append(make("p", "side-text", content.text));
  if (content.number !== undefined) side.append(makeMeter(content.number, largest, card.unit));
  return side;
}

function makeSides(card) {
  const keys = ["before", "after"].filter((key) => card[key]);
  const numbers = keys.map((key) => card[key].number).filter((value) => value !== undefined);
  const largest = Math.max(0, ...numbers.map(Math.abs));
  const sides = make("div", "sides");
  sides.append(...keys.map((key) => makeSide(card, key, largest)));
  if (numbers.length === 2 && numbers[0] !== 0) {
    const percent = Math.round(((numbers[1] - numbers[0]) / Math.abs(numbers[0])) * 100);
    sides.append(make("p", "delta", `${percent > 0 ? "+" : ""}${percent}% against before`));
  }
  return sides;
}

function makeOption(card, option) {
  const button = makeButton("option", "", () => toggleChoice(card, option.label));
  button.dataset.option = option.label;
  button.setAttribute("aria-pressed", String(getAnswer(card.id).choices.includes(option.label)));
  button.append(make("span", "option-label", option.label), make("span", "option-pick", option.isPick ? "my pick" : ""));
  if (option.line) button.append(make("span", "option-line", option.line));
  if (option.picture) {
    const image = make("img", "option-image");
    image.src = option.picture;
    image.alt = option.label;
    button.append(image);
  }
  return button;
}

function makeNote(label, value, onInput) {
  const wrapper = make("label", "note", label);
  const field = make("textarea", "note-field");
  field.value = value;
  field.addEventListener("input", () => onInput(field.value));
  wrapper.append(field);
  return wrapper;
}

function renderCard() {
  const card = page.cards[store.index];
  const place = make("div", "place");
  place.append(make("span", "place-kind", KINDS[card.kind].name), make("span", "place-count", `${store.index + 1} of ${page.cards.length}`));
  const track = make("div", "track");
  const fill = make("div", "track-fill");
  fill.style.setProperty("--share", String((store.index + 1) / page.cards.length));
  track.append(fill);
  const parts = [place, track, make("h2", "ask", card.text)];
  if (card.line) parts.push(make("p", "why", card.line));
  if (card.rule) {
    const rule = make("p", "rule");
    rule.append(make("span", "rule-name", "The rule: "), card.rule);
    parts.push(rule);
  }
  if (card.picture) parts.push(makePicture(card.picture, card.text));
  if (card.before || card.after) parts.push(makeSides(card));
  const options = make("div", "options");
  options.append(...card.options.map((option) => makeOption(card, option)));
  parts.push(options, make("p", "skip", card.skip));
  parts.push(makeNote("A note, if you want", getAnswer(card.id).note, (note) => typeNote(card, note)));
  stage.replaceChildren(...parts);
}

function getErrorCode(error) {
  return error && typeof error === "object" && "code" in error ? String(error.code) : "unknown";
}

function markFinished(choice) {
  setAnswer({ id: FINISHED_ID, kind: FINISHED_ID, text: page.title }, { choices: [choice], open: page.cards.length - countAnswered() });
  return save(FINISHED_ID);
}

async function sendAnswers(button, state) {
  button.disabled = true;
  state.textContent = "Sending";
  const isInCloud = await markFinished("done");
  try {
    const anchor = await store.comments.anchorFor(button);
    await store.comments.sendToClaude({ anchor, text: cutToBytes(makeTranscript(), COMMENT_MAX_BYTES) });
    state.textContent = "Sent. Claude has your answers, you can close this page.";
    await markFinished("sent");
  } catch (error) {
    button.disabled = false;
    state.textContent = isInCloud ? `Your answers are saved, but Claude was not told (${getErrorCode(error)}). Go back to the chat and write: done.` : `Not sent (${getErrorCode(error)}). Copy your answers and paste them in the chat.`;
  }
}

async function finishInCloud(button, state) {
  button.disabled = true;
  const isInCloud = await markFinished("done");
  button.disabled = false;
  state.textContent = isInCloud ? "Saved. Go back to the chat and write: done." : "Not saved online. Copy your answers and paste them in the chat.";
}

async function copyAnswers(state) {
  const transcript = makeTranscript();
  try {
    await navigator.clipboard.writeText(transcript);
    state.textContent = "Copied. Paste it in the chat.";
  } catch {
    const field = make("textarea", "note-field");
    field.value = transcript;
    field.readOnly = true;
    state.replaceChildren("Copying was refused. Select this text:", field);
    field.select();
  }
}

function renderFinish() {
  const answered = countAnswered();
  const skipped = page.cards.length - answered;
  const state = make("p", "send-state", getAnswer(FINISHED_ID).choices.includes("sent") ? "Sent before. Send again if you changed something." : "");
  state.setAttribute("role", "status");
  const send = make("div", "send");
  if (store.comments) {
    const button = makeButton("send-button is-main", "Send to Claude", () => sendAnswers(button, state));
    send.append(button);
  } else if (store.cloud) {
    const button = makeButton("send-button is-main", "I am done", () => finishInCloud(button, state));
    send.append(button);
  }
  send.append(makeButton(store.cloud ? "send-button" : "send-button is-main", "Copy my answers", () => copyAnswers(state)), state);
  const isReply = page.cards.length === 0;
  const heading = isReply ? "Anything to say?" : `${answered} of ${page.cards.length} answered`;
  const summary = make("p", "why", isReply ? "" : skipped > 0 ? `${skipped} skipped: a question goes with my pick, everything else stays as it is.` : "Nothing skipped.");
  const finished = { id: FINISHED_ID, kind: FINISHED_ID, text: page.title };
  const note = makeNote("Did I miss or misread anything?", getAnswer(FINISHED_ID).note, (words) => typeNote(finished, words));
  stage.replaceChildren(make("h2", "ask", heading), summary, note, send);
}

function renderBar() {
  const isOverview = store.view === "overview" && !wideScreen.matches;
  const hasNoWayBack = isOverview || (wideScreen.matches && store.view !== "finish" && store.index === 0);
  backButton.classList.toggle("is-hidden", hasNoWayBack);
  nextButton.classList.toggle("is-hidden", store.view === "finish");
  nextButton.classList.add("is-main");
  if (isOverview) {
    nextButton.textContent = page.cards.length === 0 ? "Reply" : countAnswered() > 0 ? "Go on" : "Start";
    return;
  }
  const card = page.cards[store.index];
  const isLast = store.index === page.cards.length - 1;
  const isSkip = Boolean(card) && !isAnswered(card.id);
  nextButton.classList.toggle("is-main", !isSkip);
  nextButton.textContent = isSkip ? "Skip" : !card || isLast ? "Finish" : "Next";
}

function render() {
  frame.dataset.view = store.view;
  frame.dataset.kind = page.kind;
  renderOverview();
  const focusedOption = document.activeElement?.dataset?.option;
  if (store.view === "finish" || page.cards.length === 0) renderFinish();
  else renderCard();
  if (focusedOption) [...stage.querySelectorAll("[data-option]")].find((button) => button.dataset.option === focusedOption)?.focus();
  renderBar();
}

function show(view, index) {
  store.view = view;
  store.index = index;
  render();
  window.scrollTo(0, 0);
  if (view !== "overview") stage.focus({ preventScroll: true });
}

function goNext() {
  if (store.view === "overview" && !wideScreen.matches) {
    const firstOpen = page.cards.findIndex((card) => !isAnswered(card.id));
    if (page.cards.length === 0) show("finish", 0);
    else show("card", Math.max(0, firstOpen));
    return;
  }
  if (store.index >= page.cards.length - 1) show("finish", store.index);
  else show("card", store.index + 1);
}

function goBack() {
  if (store.view === "finish" && page.cards.length > 0) show("card", store.index);
  else if (store.view === "card" && store.index > 0) show("card", store.index - 1);
  else show("overview", 0);
}

function mergeCloud(documents) {
  const isTyping = document.activeElement instanceof HTMLTextAreaElement;
  let hasNews = false;
  for (const { id, data } of documents) {
    const isKnown = id === FINISHED_ID || page.cards.some((card) => card.id === id);
    const isShaped = data && Array.isArray(data.choices) && typeof data.note === "string";
    if (!isKnown || !isShaped || Number(data.t) <= getAnswer(id).t) continue;
    if (store.timers.has(id)) {
      store.answers[id].t = Number(data.t) + 1;
      continue;
    }
    store.unsaved.delete(id);
    store.answers[id] = { ...data };
    hasNews = true;
  }
  if (!hasNews) return;
  saveLocally();
  if (isTyping) renderOverview();
  else render();
}

function limitTime(promise, milliseconds) {
  return Promise.race([promise, new Promise((resolve) => setTimeout(() => resolve(null), milliseconds))]);
}

async function connectCloud() {
  const cloud = await limitTime(Promise.resolve(window.claude?.use?.("db") ?? null), CLOUD_WAIT_MS);
  if (!cloud) {
    say("Answers stay on this device");
    return;
  }
  store.cloud = cloud;
  if (store.view === "finish") renderFinish();
  const localIds = Object.keys(store.answers);
  let isFirst = true;
  cloud.collection("answers").onSnapshot((snapshot) => {
    const documents = snapshot.docs.map((entry) => ({ id: entry.id, data: entry.data() }));
    mergeCloud(documents);
    if (!isFirst) return;
    isFirst = false;
    const newest = new Map(documents.map(({ id, data }) => [id, Number(data?.t) || 0]));
    for (const id of localIds) if (getAnswer(id).t > (newest.get(id) ?? 0)) store.unsaved.add(id);
    if (store.unsaved.size > 0) flush();
  }, (error) => {
    report("answers from other devices do not arrive", error);
    say("Saved on this device only");
  });
}

async function connectComments() {
  const comments = await limitTime(Promise.resolve(window.claude?.use?.("comments") ?? null), CLOUD_WAIT_MS);
  if (!comments || typeof comments.canSendToClaude !== "function") return;
  const state = await comments.canSendToClaude();
  if (state !== "available") return;
  store.comments = comments;
  if (store.view === "finish") renderFinish();
}

backButton.addEventListener("click", goBack);
nextButton.addEventListener("click", goNext);
wideScreen.addEventListener("change", render);
window.addEventListener("online", flush);
render();
connectCloud().catch((error) => {
  report("no online storage", error);
  say("Saved on this device only");
});
connectComments().catch((error) => report("answers cannot be sent from here", error));
