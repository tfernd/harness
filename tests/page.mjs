import fs from "node:fs"; import vm from "node:vm";
const src = fs.readFileSync(new URL("../bin/page-parts/page.js", import.meta.url),"utf8");
const T=(ms)=>new Promise(r=>setTimeout(r,ms));
class El{constructor(t){this.tag=t;this.kids=[];this.dataset={};this.L={};this.style={setProperty(){}};this.textContent="";this.classList={toggle(){},add(){}}}
 append(...k){this.kids.push(...k)} replaceChildren(...k){this.kids=k} setAttribute(){} addEventListener(n,f){this.L[n]=f} focus(){} select(){}
 querySelectorAll(){return []} all(){return [this,...this.kids.flatMap(k=>k instanceof El?k.all():[])]} text(){return this.textContent+this.kids.map(k=>k instanceof El?k.text():k).join(" ")}}
function device({page,local={},cloud,now=()=>Date.now(),comments}){
 const S={}; const get=k=>S[k]??=new El(k); get("[data-page]").textContent=JSON.stringify(page);
 const ls={...local};
 const D=class extends Date{static now(){return now()}};
 const doc={querySelector:get,createElement:t=>new El(t),activeElement:null};
 const window={matchMedia:()=>({matches:false,addEventListener(){}}),scrollTo(){},addEventListener(){},claude:{use:async n=>n==="db"?cloud:n==="comments"?comments:null}};
 const ctx={document:doc,window,localStorage:{getItem:k=>ls[k]??null,setItem:(k,v)=>{ls[k]=v}},HTMLTextAreaElement:El,TextEncoder,TextDecoder,setTimeout,clearTimeout,Date:D,console:{warn(){}},navigator:{}};
 vm.runInNewContext(src+"\n;globalThis.api={store,toggleChoice,typeNote,show,makeTranscript,page,isAnswered,cutToBytes}",ctx);
 return {...ctx.api,ls,S,stage:get("[data-stage]"),saved:get("[data-saved]"),click:async w=>{const b=get("[data-stage]").all().find(e=>e.tag==="button"&&e.text().includes(w));await b.L.click()}};
}
function db(){const docs=new Map();const subs=[];const o={down:false,docs,emit(){const s={docs:[...docs].map(([id,d])=>({id,data:()=>d}))};subs.forEach(f=>f(s))},
 collection:()=>({onSnapshot(f){subs.push(f);queueMicrotask(()=>o.emit())}}),doc:p=>({set:async d=>{if(o.down)throw{code:"unavailable"};docs.set(p.split("/")[1],JSON.parse(JSON.stringify(d)));o.emit()}})};return o}
let failures = 0;
const check = (name, isMet) => { console.log(`${isMet ? "ok  " : "FAIL"} ${name}`); if (!isMet) failures += 1; };
const card = (id, labels = ["Keep it", "Undo it"], isMany = false) => ({ id, kind: "liberty", text: `text ${id}`, options: labels.map((label) => ({ label })), skip: "", isMany });
const page = { id: "p", kind: "signoff", round: "r1", title: "t", settled: [], sections: [], verdict: "done", answer: "a", compared: "c", asks: [], fixed: [], unproven: [], cards: [card("c1"), card("c2")] };
{
  const cloud = db(), d = device({ page, cloud });
  await T(20);
  cloud.down = true;
  d.toggleChoice(d.page.cards[0], "Undo it");
  await T(10);
  check("a failed online save is not called saved", d.saved.textContent === "Saved on this device only");
  cloud.down = false;
  d.toggleChoice(d.page.cards[1], "Keep it");
  await T(10);
  check("the next save also writes the answer that failed", cloud.docs.get("c1")?.choices[0] === "Undo it" && d.saved.textContent === "Saved");
}
{
  const cloud = db(), ahead = device({ page, cloud, now: () => 1000000 });
  await T(20);
  ahead.toggleChoice(ahead.page.cards[0], "Keep it");
  await T(10);
  const behind = device({ page, cloud, now: () => 700000 });
  await T(20);
  behind.toggleChoice(behind.page.cards[0], "Undo it");
  await T(10);
  device({ page, cloud, local: ahead.ls, now: () => 1100000 });
  await T(20);
  check("the later answer wins over a device whose clock is ahead", cloud.docs.get("c1").choices[0] === "Undo it");
}
{
  const cloud = db(), d = device({ page, cloud });
  await T(20);
  d.typeNote(d.page.cards[0], "mine");
  check("a note is kept on the device as it is typed", JSON.stringify(d.ls).includes("mine"));
  cloud.docs.set("c1", { choices: [], note: "theirs", t: Date.now() + 5000 });
  cloud.emit();
  await T(600);
  check("a note being typed survives a newer copy from elsewhere", cloud.docs.get("c1").note === "mine");
}
{
  const cloud = db(), first = device({ page: { ...page, cards: [card("q", ["A", "B"], true)] }, cloud });
  await T(20);
  first.toggleChoice(first.page.cards[0], "A");
  first.typeNote({ id: "finished-r1", kind: "finished", text: "t" }, "round one note");
  await T(600);
  const second = device({ page: { ...page, round: "r2", cards: [card("q", ["C", "D"], true)] }, cloud });
  await T(20);
  second.toggleChoice(second.page.cards[0], "C");
  const transcript = second.makeTranscript();
  check("a new round sends no choice or note of the last one", transcript.includes("=> C") && !transcript.includes("round one note"));
}
{
  const d = device({ page, cloud: db() });
  d.show("finish", 1);
  await T(30);
  check("the done button appears when storage connects late", d.stage.text().includes("I am done"));
}
{
  const sections = [{ heading: "Reading takes most", bars: [{ label: "Read", value: 8, main: true }, { label: "Draw", value: 2 }], unit: "s" }, { heading: "Files", table: { head: ["File"], rows: [["a"]] } }, { heading: "Order", steps: ["open"] }];
  const d = device({ page: { ...page, kind: "explain", verdict: "", compared: "", cards: [], sections }, cloud: db() });
  await T(20);
  const text = d.S["[data-overview]"].text();
  check("an explainer shows its sections and no verdict", ["Reading takes most", "8 s", "File", "open"].every((part) => text.includes(part)) && !/undefined|Nothing needs you/.test(text));
}
{
  const d = device({ page: { ...page, settled: [{ item: "The tab name", answer: "Undo it", did: "It is Files again." }] }, cloud: db() });
  await T(20);
  const text = d.S["[data-overview]"].text();
  check("a decided item shows the owner's answer and what was done", text.includes("You: Undo it") && text.includes("It is Files again."));
}
process.exitCode = failures > 0 ? 1 : 0;
