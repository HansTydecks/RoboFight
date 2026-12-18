import { stage, closeStage } from "./stage.js";
import { Editor } from "./editor.js";
import { sfx, setSoundEnabled } from "./sound.js";
import { icon as i } from "./icons.js";
import { $, $$, esc as e } from "./ui.js";

const app = $("#app"),
  dlg = $("#dialog");
const logo = `<div class="logo"><span>${i("bolt")}</span>ROBO<b>FIGHT</b></div>`;
const nav = {
  shop: ["nut", "Shop"],
  garage: ["wrench", "Garage"],
  home: ["arena", "Arena"],
  story: ["map", "Abenteuer"],
  team: ["user", "Team"],
};
let token = sessionStorage.getItem("rf") || "",
  sound = true,
  G,
  P,
  C,
  page = "story",
  model = "bolt",
  mode = "duel",
  arena = 0,
  coach = "pixel",
  scope = "world",
  league = "code",
  week,
  board,
  teacherClass;
let ed,
  viewer,
  project,
  files,
  current,
  shared,
  helped,
  dirty = false,
  busy = false,
  timer,
  toastTimer,
  context,
  savePending,
  runData;
const val = (sel) => $(sel)?.value;
const entries = Object.entries;
const btn = (a, t, ic = "", cl = "", extra = "") =>
  `<button type="button" class="${cl}" data-a="${e(a)}" ${extra}>${ic ? i(ic) : ""}${t}</button>`;
const select = (id, options, value) =>
  `<select aria-label="${id}" id="${id}">${entries(options)
    .map(
      ([k, v]) =>
        `<option value="${e(k)}" ${String(value) === k ? "selected" : ""}>${e(Array.isArray(v) ? v[0] : v)}</option>`,
    )
    .join("")}</select>`;
const bar = (n, max) =>
  `<progress max="${max}" value="${Math.min(n, max)}"></progress>`;
function say(text) {
  clearTimeout(toastTimer);
  const toast = $("#toast");
  (dlg.open ? dlg : document.body).append(toast);
  toast.textContent = text;
  toast.classList.add("show");
  toastTimer = setTimeout(() => toast.classList.remove("show"), 4600);
}
function modal(title, body) {
  document.body.append($("#toast"));
  dlg.innerHTML = `<div class="row"><h2>${e(title)}</h2>${btn("close", "", "cross", "right", 'aria-label="Schließen"')}</div>${body}`;
  dlg.showModal();
}
async function api(url, data) {
  const r = await fetch("/api/" + url, {
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    ...(data ? { method: "POST", body: JSON.stringify(data) } : {}),
  });
  if (r.status === 401 && token) {
    clear();
    login();
  }
  const j = await r.json();
  if (!r.ok)
    throw Error(
      typeof j.detail === "string" ? j.detail : "Prüfe deine Eingaben.",
    );
  return j;
}
function sync(data) {
  const { player, ...rest } = data;
  P = player;
  for (const k of [
    "alias",
    "username",
    "role",
    "classroom",
    "assignment",
    "mapStart",
    "cells",
    "chips",
    "today",
    "weeks",
  ])
    G[k] = rest[k];
  if ($("#coins")) {
    $("#coins").textContent = P.bolts;
    $("#level").textContent = 1 + Math.floor(P.xp / 100);
  }
}
async function load() {
  G = await api("game");
  P = G.player;
  C = G.catalog;
  if (week == null) week = G.weeks[0].week;
  if (P.passedIntro && P.activeBot && P.owned[P.activeBot]) model = P.activeBot;
}
function clear() {
  focusGoal = "";
  friends = null;
  token = "";
  sessionStorage.removeItem("rf");
  closeStage();
  clearTimeout(toastTimer);
  $("#toast").classList.remove("show");
  $("#toast").textContent = "";
  trace = [];
  document.body.append($("#toast"));
  dlg.innerHTML = "";
  clearTimeout(timer);
  dlg.close();
  G =
    P =
    C =
    ed =
    viewer =
    files =
    runData =
    context =
    board =
    teacherClass =
    week =
      null;
  dirty = false;
  model = "bolt";
  mode = "duel";
  scope = "world";
  league = "code";
  arena = 0;
}
function login(register = false) {
  app.innerHTML = `<main class="landing"><div class="poster">${logo}<div class="pitch"><h1>Dein Code. <b>Dein Bot.</b></h1><p>Programmiere deinen Roboter mit Python.</p></div>
 <form id="auth" class="panel stack" data-type="${register ? "register" : "login"}"><h2>${register ? "Konto erstellen" : "Willkommen zurück!"}</h2>
 <label>Spielername<input required name="username" minlength="3" maxlength="20" placeholder="z. B. Orbit42" autocomplete="username"></label>
 ${register ? "<small>Wähle einen Fantasienamen. Behalte deinen echten Namen für dich.</small>" : ""}
 <label>Passwort<input required name="password" type="password" placeholder="Dein Passwort" minlength="${register ? 8 : 4}" autocomplete="${register ? "new" : "current"}"></label>
 ${register ? `<details><summary>Klasse oder Lehrkraft · optional</summary><label>Klassen-Code<input name="class_code"></label><label>Lehrkraft-Schlüssel<input type="password" name="teacher_key"></label></details>` : ""}
 <button class="primary">${i("play")} ${register ? "Loslegen" : "Anmelden"}</button>
 ${btn(register ? "login" : "register", register ? "Schon dabei? Anmelden" : "Neu hier? Konto erstellen", "", "link")}
 ${register ? "" : btn("recover", "Passwort vergessen?", "", "link")}
 ${btn("privacy", "Daten & Kontakt", "", "link")}</form></div></main>`;
}
const level = () => 1 + Math.floor(P.xp / 100);
const unlocked = (n) => P.legacy || level() >= n;
const arenas = () =>
  C.arenas.slice(0, P.legacy ? 3 : P.best >= 100 ? 3 : P.best >= 40 ? 2 : 1);
function display(host, d) {
  stage(
    host,
    {
      mode: "garage",
      arena,
      designs: [d],
      frames: [{ bots: [[0, 0, 0, 1]], events: [] }],
    },
    C,
  );
}
function lobby() {
  const n = P.days % 7 || 7;
  shell(`<section class="hub">
 <div class="paths">${btn("path:xp", "Level " + level(), "star")}${btn("path:rank", P.trophies + " Pokale", "trophy")}${btn("path:python", "Python", "code")}</div>
 <div class="hangar"><div id="hero"></div>
 <div class="place"><div class="eyebrow">ARENA 0${arena + 1}</div><h1>${C.arenas[arena]}</h1></div>
 <div class="rail">${btn("calendar", "Tag " + n, "nut")}${unlocked(2) ? btn("missions", "Ziele", "flag") : ""}</div>
 <div class="rail east">${btn("nav:league", "Liga", "trophy")}${btn("nav:train", "Code", "code")}</div>
 <div class="nameplate">${C.robots[model][0]} · ${C.modes[mode][0]}</div></div>
 <div class="launch">${btn("options", "Auswahl", "steer")}${btn("quick", "Kämpfen", "arena", "primary fight")}</div>
 <div class="next">${G.defenseCount ? btn("nav:team", "Verteidigung ansehen", "shield") : ""} ${G.bonus ? "+" + G.bonus + " Schrauben · " : ""}${C.quests[focusGoal] ? C.quests[focusGoal][0] + " · " + (P.daily.progress?.[focusGoal] || 0) + " / " + C.quests[focusGoal][1] : level() < 4 && !P.legacy ? "Noch " + (100 - (P.xp % 100)) + " XP bis " + ["", "zu den Tageszielen", "zum Shop", "zum Team"][level()] : "Training · " + (mode === "boss" ? "Titan" : C.coaches[coach][0])}</div>
 </section>`);
  G.bonus = 0;
  G.defenseCount = 0;
  display($("#hero"), bot(model));
}
function options() {
  dlg.onclose = () => {
    dlg.onclose = null;
    if (page === "home") lobby();
  };
  modal(
    "Dein Training",
    `<div class="stack"><label>Roboter${select("Bot", owned(), model)}</label><label>Spielmodus${select("Modus", C.modes, mode)}</label><label>Ort${select("Arena", arenas(), arena)}</label><label>Gegner${select("Gegner", C.coaches, coach)}</label>${btn("close", "Fertig", "check", "primary")}</div>`,
  );
}
function path(k) {
  const cells = (list, n) =>
    list
      .map(
        ([goal, label]) =>
          `<div class="row step">${i(n >= goal ? "check" : "lock")} ${label}<strong class="right">${goal}</strong></div>`,
      )
      .join("");
  if (k === "xp")
    modal(
      "Spielerlevel · " + level(),
      bar(P.xp % 100, 100) +
        cells(
          [
            [1, "Garage & Abenteuer"],
            [2, "Tagesziele"],
            [3, "Shop"],
            [4, "Team"],
          ],
          P.legacy ? 4 : level(),
        ) +
        btn("nav:progress", "Meine Erfolge", "medal"),
    );
  if (k === "rank")
    modal(
      "Pokale · " + P.trophies,
      `<p>Dein Rekord · ${P.best} Pokale. Freigeschaltete Arenen bleiben offen.</p>` +
        cells(
          C.arenas.map((x, j) => [[0, 40, 100][j], x]),
          P.legacy ? Math.max(P.best, 100) : P.best,
        ) +
        btn("nav:league", "Zur Liga", "arena", "primary"),
    );
  if (k === "python")
    modal(
      "Python-Meisterschaft",
      "<p>Zwei eigene Lösungen zu einem Thema aktivieren Impulsdüsen für deine eigenen Roboter.</p>" +
        [...new Set([...C.story.map((x) => x[3]), ...Object.keys(P.concepts)])]
          .map(
            (x) =>
              `<label class="step">${e(x)} ${bar(P.concepts[x] || 0, 4)}</label>`,
          )
          .join("") +
        btn("nav:story", "Weiterlernen", "map"),
    );
}
let focusGoal = "";
function missions() {
  const q = P.daily.progress || {};
  modal(
    "Deine Tagesziele",
    `<p>Spiele einfach los. Alle Ziele zählen automatisch bis Mitternacht UTC.</p>` +
      entries(C.quests)
        .map(
          ([k, [title, n, amount]]) =>
            `<div class="step"><div class="row">${btn("pin:" + k, title, focusGoal === k ? "check" : "flag", focusGoal === k ? "active" : "")}<b class="right">${(q[k] || 0) >= n ? i("check") : "+" + amount + i("nut")}</b></div>${bar(q[k] || 0, n)} <small>${q[k] || 0} / ${n}</small></div>`,
        )
        .join(""),
  );
}
function shop() {
  shell(
    `<div class="headline"><h1>Lacke & Extras</h1>${select("Bot", owned(), model)}</div><section class="cards">${entries(
      {
        ...C.skins,
        ...C.hats,
        ...Object.fromEntries(
          entries(C.parts)
            .filter(([, p]) => ["eyes", "trail", "gesture"].includes(p[0]))
            .map(([k, p]) => [k, p.slice(1, 3)]),
        ),
      },
    )
      .map(
        ([k, v]) =>
          `<article class="panel pad stack"><h2><span class="dot" style="background:${v.length === 3 ? v[1] : "var(--gold)"}"></span> ${v[0]}</h2>${btn("preview:" + k, P.items.includes(k) ? "Anprobieren" : k === "sun" ? "Saison" : k === "aurora" ? "Solardach" : "Vorschau · " + v.at(-1), "eye")}</article>`,
      )
      .join("")}</section>`,
  );
}
function parts() {
  const slots = P.parts[model] || {},
    stats = (kit) => {
      const [mass, power, hp, cap] = [3, 4, 5, 6].map((n) =>
        Object.values(kit).reduce((a, k) => a + C.parts[k][n], 0),
      );
      return [
        40 + mass + " kg",
        ((40 + power) / (40 + mass)).toFixed(2) + "× Schub",
        C.robots[model][2] +
          hp +
          15 * Number(P.owned[model].includes("armor")) +
          " HP",
        100 + cap + " Energie",
      ].join(" · ");
    };
  return (
    `<h2>Modulbau</h2><strong>${stats(slots)}</strong>` +
    entries(C.parts)
      .map(([k, [slot, title, cost]]) => {
        const next = { ...slots },
          on = slots[slot] === k;
        if (on) delete next[slot];
        else next[slot] = k;
        return btn(
          "preview:" + k,
          `<strong>${title} · ${on ? "Abbauen" : P.items.includes(k) ? "Einbauen" : cost + " Schrauben"}</strong><small>${stats(next)}</small>`,
          "",
          on ? "active" : "",
        );
      })
      .join("")
  );
}
function previewItem(k) {
  const d = bot(model),
    part = C.parts[k],
    v = C.skins[k] || C.hats[k] || part;
  const slot = part ? part[0] : C.skins[k] ? "skin" : "hat",
    kit = part ? d.parts : d,
    on = kit[slot] === k;
  if (on) delete kit[slot];
  else kit[slot] = k;
  const price = P.items.includes(k) ? 0 : part ? part[2] : v.at(-1);
  modal(
    part ? v[1] : v[0],
    `<div id="sample"></div><p>${{ scout: "Radar · robot.radar", cannon: "Ersetzt Laser durch robot.plasma()", jet: "Mehr Schub, höherer Verbrauch", tracks: "Mehr Schutz und Gewicht", shell: "Verstärkter Rumpf", sport: "Leichter Rumpf", battery: "Mehr Energie" }[k] || "Verändert das Aussehen."}</p>${btn("buy:" + k, on ? "Ablegen" : price ? "Kaufen · " + price + " Schrauben" : "Anlegen", "check", "primary", price > P.bolts || (!P.items.includes(k) && ["aurora", "sun"].includes(k)) ? "disabled" : "")}`,
  );
  display($("#sample"), d);
  dlg.onclose = () => {
    dlg.onclose = null;
    if (page === "garage") garage();
    else closeStage();
  };
}
const emojis = [
  "",
  "👋",
  "👏",
  "🤖",
  "🏆",
  "Gut gespielt!",
  "Noch ein Duell?",
  "Starkes Team!",
];
let friends;
async function team(action = "view", target = 0, emoji = 0) {
  friends = await api("social", {
    action,
    target,
    emoji,
    code: val("#inviteCode") || "",
  });
  const f = friends;
  const contact = ({ id, name, kind, msg, bot }) => {
    const act = (op, label) => btn("social:" + op + ":" + id, label);
    return `<div class="step"><h3>${name} ${emojis[msg]}</h3><div class="row">${
      kind === "request"
        ? act("accept", "Annehmen") + act("decline", "Ablehnen")
        : kind === "invite"
          ? act("join", "Team beitreten") + act("reject", "Ablehnen")
          : (bot.model
              ? btn("inspect:" + id, "Bot", "eye") +
                btn("friendly:" + id, "Duell", "arena")
              : "") +
            (f.leader ? act("invite", "Ins Team") : "") +
            emojis
              .slice(1)
              .map((x, n) => btn("social:emoji:" + id + ":" + (n + 1), x))
              .join("") +
            act("remove", "Entfernen")
    }${act("block", "Blockieren")}${act("report", "Melden & blockieren")}</div></div>`;
  };
  shell(`<div class="headline"><h1>Dein Team</h1>${!P.passedIntro ? btn("nav:story", "Zurück", "back") : ""}${btn("nav:account", "Meine Klasse", "school")}</div><section class="grid"><article class="panel pad stack"><div class="eyebrow">DEIN FREUNDESCODE</div><div class="row"><h2>${f.code}</h2>${btn("social:renew", "Erneuern", "loop")}</div><small>Nur persönlich weitergeben. Anfragen gelten drei Tage.</small><div class="row"><input id="inviteCode" placeholder="Freundescode" maxlength="10">${btn("social:request", "Einladen", "user")}</div>
 ${f.contacts.map(contact).join("")}
 <h2>Mein Duellroboter</h2>${select("Bot", owned(), model)}
 <p>Freunde dürfen gegen diese gespeicherte Version antreten. Dein Code bleibt privat.</p>
 ${btn("share", f.shared ? "Version aktualisieren" : "Für Freunde freigeben", "upload")}${f.shared ? btn("social:unshare", "Freigabe beenden") : ""}</article>
 <article class="panel pad stack"><h2>Teamturnier · heute</h2>${f.leader ? f.pupils.map((x) => btn("social:teacherInvite:" + x.id, x.name + " einladen", "school")).join("") : ""}${
   f.team.length
     ? `<p>Besiegt gemeinsam drei verschiedene Gegner pro Person als Tagesziel. Jedes Duell gegen denselben Gegner zählt pro Spieler einmal.</p>${bar(
         f.team.reduce((n, x) => n + x.wins, 0),
         3 * f.team.length,
       )}${f.team.map((x) => `<div class="row">${x.name}<strong class="right">${x.wins} Siege</strong></div>`).join("")}${btn("social:leave", f.leader ? "Team auflösen" : "Team verlassen")}`
     : btn("social:create", "Team gründen", "flag")
 }
 <h2>Verteidigung</h2><p>+ ${(P.daily.defenses?.length || 0) * 5} Schrauben heute · maximal 15</p>${f.recent.map((x) => btn("watch:" + x.id, x.day + " · " + x.name + " · " + (x.lost ? "durchgebrochen" : "abgewehrt"), "play")).join("") || "Noch keine Begegnung."}</article></section>`);
}
async function fast(action, target) {
  const id = action === "train" ? mode : "duel",
    project = model + "." + id;
  const data = await api("play", {
    rev: P.rev,
    action,
    model,
    mode: id,
    project,
    files: { ...(P.drafts[project] || { "main.py": C.start }), ...P.libs },
    shared: Object.keys(P.libs),
    arena,
    coach,
    target,
  });
  sync(data);
  if (action === "share") {
    say("Duellversion gespeichert");
    return team();
  }
  showMatch(data);
}
function showMatch(data) {
  shell(
    `<div class="headline"><h1>${C.modes[data.match.rounds[0].mode][0]}</h1>${btn("nav:home", "Arena", "back")}</div><article class="panel screen"><div class="scene"><div id="game"></div><div class="hud" id="hud"></div></div><div id="console"></div><div class="row" id="transport"></div><div class="pad" id="feedback"></div></article>`,
  );
  replay(data);
}

function shell(content) {
  app.innerHTML = `<header>${logo}<nav>${entries(nav)
    .filter(
      ([k]) =>
        P.passedIntro &&
        (k !== "shop" || unlocked(3)) &&
        (k !== "team" || unlocked(4)),
    )
    .map(([k, [ic, t]]) => btn("nav:" + k, t, ic, page === k ? "active" : ""))
    .join("")}</nav>
 <div class="wallet">${btn("nav:account", "", "user", "", "aria-label=Konto")}<span>${i("star")} Lv. <b id="level">${1 + Math.floor(P.xp / 100)}</b></span><span>${i("nut")}<b id="coins">${P.bolts}</b></span>${btn("sound", "", sound ? "sound" : "mute", "", 'aria-label="Ton umschalten"')}</div></header>
 <main>${content}</main>`;
}
async function go(where = page) {
  await flush();
  closeStage();
  dlg.close();
  viewer = ed = context = runData = null;
  dirty = false;
  page = where;
  if (page !== "garage" && !P.owned[model]) model = "bolt";
  window.scrollTo(0, 0);
  if (page === "home") return lobby();
  if (page === "team") return team();
  if (page === "shop") return shop();
  if (page === "tutorial" || page === "tutorialFight") return workshop("story");
  if (page === "garage") return garage();
  if (page === "progress") return progress();
  if (page === "account") return account();
  if (page === "league") return leagues();
  workshop(page);
}
function owned() {
  return Object.fromEntries(
    Object.keys(P.owned).map((k) => [k, C.robots[k][0]]),
  );
}
function bot(id) {
  return { model: id, ...P.equipped[id], parts: { ...P.parts[id] } };
}
function garage() {
  const [name, color, hp, speed, rarity, cost] = C.robots[model],
    owns = P.owned[model],
    points = P.mastery[model] || 0;
  const items = (catalog) =>
    entries(catalog)
      .map(([k, [label, ...props]]) => {
        const wearing = Object.values(P.equipped[model] || {}).includes(k);
        const bought = P.items.includes(k);
        return btn(
          "buy:" + k,
          `${props.length === 2 ? `<span class="dot" style="background:${props[0]}"></span>` : ""}${label} ${bought ? (wearing ? "· ablegen" : "") : k === "sun" ? "· Saison" : i("nut") + props.at(-1)}`,
          "",
          wearing ? "active" : "",
        );
      })
      .join("");
  shell(`<div class="headline"><div><div class="eyebrow">DEINE SAMMLUNG</div><h1>Garage</h1></div><div class="row">${entries(
    C.robots,
  )
    .map(([id, [label]]) =>
      btn(
        "model:" + id,
        label,
        P.owned[id] ? "cube" : "lock",
        id === model ? "active" : "",
      ),
    )
    .join("")}</div></div>
 <section class="grid"><div class="panel display"><div id="showcase"></div><div class="pad stack"><div class="row"><h2 style="color:${color}">${name}</h2><strong>${rarity}</strong><span class="right">${i("heart")} ${hp} · ${i("turbo")} ${speed}</span></div>
 <label>Meisterschaft ${Math.floor(points / 150) + 1} · ${points % 150} / 150 XP ${bar(points % 150, 150)}</label>
 ${owns ? btn("nav:train", "Programmieren", "code", "primary") : btn("buy:" + model, `Freischalten · ${cost}`, "nut", "primary")}</div></div>
 <div class="panel pad stack">${owns ? parts() : ""}<h2>Technikbaum</h2><p>Die Teile gelten für ${name} im Training und in der offenen Liga.</p>
 ${["motor", "armor", "cell"]
   .map(
     (k) =>
       `<div class="branch">${[
         k,
         Object.keys(C.tree).find((f) => C.tree[f][2] === k),
       ]
         .map((part) => {
           const [title, price, req, desc] = C.tree[part],
             has = owns?.includes(part);
           return btn(
             "buy:" + part,
             `<strong>${title} ${has ? i("check") : i("nut") + price}</strong><small>${desc}</small>`,
             "",
             has ? "active" : "",
             !owns || has || (req && !owns.includes(req)) ? "disabled" : "",
           );
         })
         .join("<span>›</span>")}</div>`,
   )
   .join("")}
 <details><summary>Lacke & Extras</summary><div class="row">${items(C.skins)}${items(C.hats)}</div></details></div></section>`);
  stage(
    $("#showcase"),
    {
      mode: "garage",
      designs: [bot(model)],
      frames: [{ bots: [[0, 0, 0, 1]], events: [] }],
    },
    C,
  );
}
function progress() {
  const hints = [
    "Erreiche Stationen in der Welt.",
    "Verursache mindestens 50 Schaden mit höchstens 72 Energie pro 100 Schaden. Jede Variante zählt einmal.",
    "Teste verschiedene Programme hintereinander fehlerfrei.",
    "Gewinne in verschiedenen Spielmodi.",
  ];
  shell(`<div class="headline"><h1>Deine Erfolge</h1><strong>${G.alias} · ${P.xp} XP</strong></div><div class="cards">
 ${entries(C.goals)
   .map(([k, v], n) => {
     let count = P.skills[k],
       next = v.find((a) => a > count) || v.at(-1);
     return `<article class="panel pad stack"><div class="row">${i(["map", "battery", "shield", "arena"][n])}<h2>${k}</h2></div><p>${hints[n]}</p><strong>${count} / ${next} ${count >= next ? "· Geschafft!" : ""}</strong>${bar(count, next)}<div class="row">${v.map((m) => `<span class="tag ${count >= m ? "lit" : ""}">${i("medal")} ${m}</span>`).join("")}</div></article>`;
   })
   .join("")}
 <article class="panel pad stack"><h2>Tagesziel</h2><p>Probiere drei neue Varianten aus. Auch ein Fehler zählt.</p>${bar(P.daily.unique, 3)}<strong>${P.daily.unique} Varianten · ${P.daily.runs} Tests</strong></article>
 <article class="panel pad stack"><h2>Saison ${1 + P.season.id}</h2><p>200 XP bringen 60 Schrauben und beim ersten Mal den Sonnensturm-Lack.</p>${bar(P.season.xp, 200)}<strong>${P.season.xp} XP · Woche ${(G.weeks[0].week % 4) + 1} von 4</strong></article>
 </div><div class="panel pad stack"><h2>Persönliche Bestwerte</h2>
 ${
   entries(P.personal || {})
     .map(([id, stats]) => {
       const [m, k] = id.split(".");
       return `<strong>${C.robots[m][0]} · ${C.modes[k][0]}</strong><div class="row">${entries(
         stats,
       )
         .map(([key, v]) => `<span class="tag">${key} · ${v}</span>`)
         .join("")}</div>`;
     })
     .join("") || "<p>Nach dem ersten Kampf siehst du hier deine Bestwerte.</p>"
 }</div><br><div class="panel pad stack"><h2>Python-Wissen</h2><p>Mit eigenen Lösungen brauchst du nach und nach weniger Hilfe. Tipps kannst du jederzeit wieder einblenden.</p><div class="row">${C.story.map((s) => `<label>${s[3]}${bar(P.concepts[s[3]] || 0, 4)}</label>`).join("")}</div></div>`);
}

async function account() {
  let teaching = "";
  if (G.role === "teacher") {
    const classes = (await api("classes")).classes;
    const cls = classes.find((c) => c.id === teacherClass) || classes[0];
    teacherClass = cls?.id;
    const roster = cls ? await api("classroom/" + cls.id) : null;
    teaching = `<section class="panel pad stack"><h2>Klassen verwalten</h2><form class="row" id="create"><input placeholder="Klassenname" name="name" required maxlength="40"><button>Klasse anlegen</button></form>
 ${
   cls
     ? `<div class="row">${select("Klasse", Object.fromEntries(classes.map((c) => [c.id, c.name])), teacherClass)}<strong>Klassen-Code · ${e(cls.code)}</strong></div>
 <form id="student" class="row"><input name="username" placeholder="Spielername" required><input type="password" name="password" placeholder="Startpasswort" minlength="8" required><button>Konto anlegen</button></form>
 <div class="scroll"><table><tr><th>Name</th><th>Alias</th><th>Station</th><th>XP</th><th>Prüfung</th></tr>${roster.students.map((s) => `<tr><td>${e(s.name)}</td><td>${s.alias}</td><td>${s.stage + 1}</td><td>${s.xp}</td><td>${s.qualified ? "✓" : "–"}</td></tr>`).join("")}</table></div>
 <h2>Klassenliga</h2><form id="assign" class="stack"><div class="row"><label>Von<input type="date" name="start" value="${G.today}" required></label><label>Bis einschließlich<input name="end" type="date" required value="${G.today}"></label>
 ${select("Aufgabe", Object.fromEntries(entries(C.modes).filter(([k]) => k !== "boss")), "duel")}${select("Roboter", C.robots, "bolt")}</div>
 <div class="row">${entries(C.tree)
   .map(
     ([k, [v]]) =>
       `<label><input type="checkbox" name="upgrades" value="${k}"> ${v}</label>`,
   )
   .join(
     "",
   )}</div><small>Bei Überschneidungen gilt die zuletzt angelegte Aufgabe. Tageswechsel um 00 Uhr UTC.</small><button class="primary">Aufgabe festlegen</button></form>
 ${roster.schedule.map((r) => `<p>${r.start} – ${r.end} · ${C.robots[r.model][0]} · ${C.modes[r.mode][0]}</p>`).join("")}`
     : ""
 }</section>`;
  }
  shell(`<div class="headline"><h1>Konto</h1>${btn(P.passedIntro ? "nav:home" : "nav:story", "Zurück", "back")}${G.assignment ? btn("scope:class", "Klassenaufgabe", "school") : ""}${G.classroom || G.role === "teacher" || unlocked(4) ? btn("nav:team", "Einladungen", "user") : ""}${P.passedIntro ? btn("nav:tutorial", "Tutorial wiederholen", "restart") : ""}${btn("logout", "Abmelden", "logout")}</div><div class="grid"><section class="panel pad stack"><h2>${e(G.username)}</h2><p>Auf den Ranglisten bist du <strong>${G.alias}</strong>.</p>
 ${G.classroom ? `<strong>Klasse · ${e(G.classroom.name)}</strong>${btn("leave", "Klasse verlassen", "school")}` : `<form id="join" class="row"><input name="code" placeholder="Klassen-Code" required><button>Klasse beitreten</button></form>`}
 <div class="row">${btn("key", "Rettungscode erstellen", "lock")}${btn("password", "Passwort ändern")}${btn("privacy", "Daten & Kontakt")}${btn("erase", "Konto löschen", "", "bad")}</div>
 <small>Auf geteilten Geräten nach dem Spielen abmelden.</small></section>${teaching}</div>`);
}
function preset(task) {
  return `${C.robots[task.model][0]} · ${task.upgrades.map((k) => C.tree[k][0]).join(" + ") || "Serienausstattung"}`;
}
async function leagues() {
  if (scope === "class" && !G.assignment) scope = "world";
  board = await api(`board?scope=${scope}&league=${league}&week=${week}`);
  const t = board.task,
    archive = scope === "world" && week !== G.weeks[0].week,
    own = board.rows.find((r) => r.mine),
    record = P.records["world-" + week + "-" + league];
  shell(`<div class="headline"><h1>Arenaliga</h1>${!P.passedIntro ? btn("nav:story", "Zurück", "back") : ""}<div class="row">${btn("scope:world", "Weltweit", "trophy", scope === "world" ? "active" : "")}${btn("scope:class", "Klasse", "school", scope === "class" ? "active" : "", G.assignment ? "" : "disabled")}</div></div>
 <div class="grid"><article class="panel pad stack"><div class="row">${btn("league:code", "Programmierliga", "code", league === "code" ? "active" : "")}${btn("league:open", "Offene Liga", "wrench", league === "open" ? "active" : "")}</div>
 ${scope === "world" ? select("Woche", Object.fromEntries(G.weeks.map((w, n) => [w.week, (n ? "Archiv" : "Aktuell") + " · " + w.start + " · " + C.modes[w.mode][0]])), week) : `<strong>${e(G.classroom.name)} · bis ${t.end}</strong>`}
 <h2>${C.modes[t.mode][0]}</h2><p>${C.modes[t.mode][1]}</p>
 <strong>${league === "open" ? "Eigener Bot mit allen gekauften Teilen" : preset(t)}</strong>
 <p>${archive ? "Das Ergebnis der Woche steht fest. Deinen persönlichen Rekord kannst du weiter verbessern." : "Zwei Siege entscheiden die Serie. Der Modus bleibt, die Arena wechselt."}</p>
 ${record && scope === "world" ? `<strong>Dein Rekord · ${record.score}</strong>${btn("record:" + record.version, "Lösung ansehen", "book")}` : ""}
 ${btn("weekly", "Strategie entwickeln", "code", "primary")}
 ${own && !archive ? btn("revoke", "Freigabe zurückziehen", "cross") : ""}${own ? btn("record:" + own.version, "Einreichung #" + own.version, "lock") : ""}
 ${archive ? "" : P.qualified ? btn("ranked", "Gewertete Serie", "arena", "", own ? "" : "disabled") : btn("exam", "Programmierprüfung starten", "lock")}
 <small>${!P.qualified ? "Bestehe drei Aufgaben mit einem eigenen Programm. " : ""}${!G.assignment ? "Für die Klassenliga brauchst du eine aktive Klassenaufgabe." : ""}</small></article>
 <article class="panel pad stack"><div class="eyebrow">${archive ? "ARCHIV" : scope === "class" ? "KLASSE" : "WELTWEIT"}</div><h2>Rangliste</h2><table><tr><th>#</th><th>Spieler</th><th>Siege</th><th>Elo</th></tr>
 ${board.rows.map((r, n) => `<tr class="${r.mine ? "lit" : ""}"><td>${n + 1}</td><td>${r.alias}<small> · ${C.robots[r.model][0]}</small></td><td>${r.wins} / ${r.games}</td><td>${r.rating}</td></tr>`).join("")}</table>
 ${board.rows.length ? "" : "<p>Noch keine Einreichungen für diese Aufgabe.</p>"}</article></div>`);
}
function workshop(kind) {
  const practice = page === "tutorial" || page === "tutorialFight";
  const w = practice
      ? { stage: 0, pos: [0, 0, 0], pending: page === "tutorialFight" }
      : { ...P.world, pos: G.mapStart ?? P.world.checkpoint },
    s = C.story[w.stage],
    pending = kind === "story" && w.pending;
  if (pending) kind = "boss";
  const travel = kind === "story",
    exam = kind === "exam",
    boss = kind === "boss",
    intro = boss && !w.stage,
    weekly = kind === "weekly",
    task = weekly && board.task;
  const fixed = weekly && league === "code",
    id = fixed
      ? task.model
      : travel || exam || intro
        ? "bolt"
        : P.owned[model]
          ? model
          : "bolt";
  const m = weekly
    ? task.mode
    : exam
      ? "duel"
      : boss
        ? w.stage === 10
          ? "boss"
          : "duel"
        : mode;
  context = { kind, model: id, mode: m };
  project = travel
    ? "world." + w.stage
    : exam
      ? "exam"
      : intro
        ? "intro"
        : id + "." + m;
  const topic = travel ? s[3] : intro ? "Bedingungen" : "Strategie",
    skill = practice ? 0 : P.concepts[topic] || 0;
  const starter = travel
    ? s[4]
    : intro
      ? C.intro
      : exam
        ? "def update(robot):\n    pass\n"
        : C.start;
  const minimal = travel ? "" : "def update(robot):\n    pass\n";
  files = {
    ...(P.drafts[project] || {
      "main.py": skill >= 2 && !intro ? minimal : starter,
    }),
    ...P.libs,
  };
  if (practice) files = { "main.py": starter };
  current = "main.py";
  shared = Object.keys(P.libs);
  helped = P.helped.includes(project);
  dirty = false;
  let title = travel
    ? s[0]
    : exam
      ? "Programmierprüfung"
      : boss
        ? C.bosses[w.stage]
        : C.modes[m][0];
  const subtitle = travel
    ? `${s[1]} · ${w.complete ? "Weltmeister! Erkunde die Welt mit Python." : s[2]}`
    : exam
      ? "Schreibe ein Programm für alle drei Tests. Erreiche zwei Tore, sammle drei Kristalle und verursache 50 Schaden im Duell."
      : intro
        ? "Was soll Bolt tun, sobald die Funkmaus in Reichweite ist? Ersetze pass durch einen Befehl."
        : C.modes[m][1];
  const cards =
    travel && !w.stage
      ? ["robot.move()", "robot.turn_left()", "robot.turn_right()"]
      : travel
        ? [
            "robot.move()",
            "robot.turn_left()",
            "robot.turn_right()",
            "if robot.front_is_clear():\n    robot.move()",
            "for i in range(2):\n    robot.move()",
          ]
        : [
            "robot.shoot()",
            "robot.shield()",
            "robot.stop()",
            "robot.move_towards(robot.target())",
            "robot.boost()",
            "robot.repair()",
          ];
  const hint =
    travel && !w.stage
      ? "Ein move() fährt ein Feld. Ergänze den fehlenden Schritt mit der passenden Karte."
      : travel
        ? s[5]
        : intro
          ? "shoot() feuert einen Laser. Die Einrückung sorgt dafür, dass dein Bot nur bei freier Schussbahn feuert."
          : "robot.target() liefert ein Ziel passend zum Spielmodus. update wird achtmal pro Sekunde aufgerufen.";
  const label = travel
    ? "Station " + (w.stage + 1) + " / " + C.story.length
    : exam
      ? "LIGAZUGANG"
      : weekly
        ? "LIGATRAINING"
        : boss
          ? "STATIONSKAMPF"
          : "FREIES TRAINING";
  shell(`<div class="headline"><div><div class="eyebrow">${label} · ${topic}</div><h1>${title}</h1></div>
 <div class="row">${kind === "train" ? select("Modus", C.modes, m) + select("Arena", arenas(), arena) + (m === "boss" ? "" : select("Gegner", C.coaches, coach)) : ""}
 ${!fixed && !travel && !exam && !intro ? select("Bot", owned(), id) : ""}
 ${fixed ? `<strong>${preset(task)}</strong>` : ""}${weekly || exam ? btn("nav:league", "Liga", "back") : ""}</div></div>
 <section class="workspace"><article class="panel screen">
 <div class="scene"><div id="game"></div><div class="hud" id="hud"></div></div><div id="console"></div>
 <div id="transport" class="row"></div>
 <div class="pad stack"><div class="brief"><div class="badge">${i(travel ? "flag" : exam ? "medal" : "arena")}</div><div><h3>${travel ? "Deine Mission" : exam ? "Dein Auftrag" : "Kampfziel"}</h3><p>${e(subtitle)}</p></div></div>
  ${kind === "train" && m !== "boss" ? `<small>${C.coaches[coach].join(" · ")}</small>` : ""}
 ${
   !travel && m === "boss"
     ? `<label><input id="partner" type="checkbox"> Mit einem Online-Partner spielen</label>
 <small>Sonst begleitet dich Pixel. Gib eine feste Version für andere Teams frei. Dein Code bleibt privat.</small><div class="row">${btn("partner", P.partner ? "Aktualisieren" : "Teamversion freigeben", "upload")}${P.partner ? btn("withdraw", "Freigabe beenden", "cross") : ""}</div>`
     : ""
 }
 <div id="feedback" aria-live="polite"></div></div></article>
 <article class="panel codebox"><div class="tools row"><strong>${i("code")} Python</strong><small id="saved"></small>${btn("tools", "Werkzeuge", "wrench", "mobile")}${btn("manual", "Handbuch", "book", "right")}</div>
 <div id="tabs" class="row"></div><div id="editor"></div>
 <div class="row tools extra">${btn("undo", "Zurück", "undo")}${btn("indent", "Einrücken")}${btn("outdent", "Ausrücken")}${btn("history", "Versionen", "loop")}${btn("test", "Tests", "bug")}</div>
 <details id="help" ${!exam && skill < 2 ? "open" : ""}><summary>${i("bulb")} Hilfe · ${topic}</summary><p>${e(hint)}</p>
 <div class="row">${cards
   .slice(0, intro ? 3 : cards.length)
   .map((cmd, n) => btn("insert:" + n, e(cmd.split("\n")[0]), "", "chip"))
   .join("")}
 ${exam ? "" : btn("template", "Vorlage", "restart", "chip")}</div></details>
 <div class="runrow row">${btn("run", travel ? "Code starten" : exam ? "Prüfen" : "Kampf starten", "play", "primary")}
 ${exam ? "" : btn("debug", "Debugger", "bug")}
 ${weekly && P.qualified && (scope === "class" || week === G.weeks[0].week) ? btn("submit", "Einreichen", "upload") : ""}</div>
 <div id="debug"></div></article></section>`);
  if (practice || (!P.passedIntro && page === "story")) {
    $(".workspace").classList.add("firstRun");
    $(".codebox").insertBefore($("#help"), $("#editor"));
  }
  $(".codebox").insertBefore($(".runrow"), $(".extra"));
  context.cards = cards;
  context.starter = starter;
  ed = new Editor($("#editor"), {
    value: files[current],
    onChange: (v) => {
      files[current] = v;
      changed();
    },
  });
  ed.onRun = () => dispatch("run");
  $("#help").ontoggle = () => {
    if ($("#help")?.open && skill >= 2) helped = true;
  };
  tabs();
  if (travel) {
    preview({
      mode: "story",
      stage: w.stage,
      cells: practice
        ? [
            [0, 0],
            [1, 0],
            [2, 0],
            [3, 0],
          ]
        : G.cells,
      goal: s.slice(-2),
      designs: [practice ? { model: "bolt" } : bot("bolt")],
      frames: [
        {
          chips: practice ? [] : G.chips,
          bots: [[...w.pos.slice(0, 2), (w.pos[2] * Math.PI) / 2, 100]],
          events: [],
        },
      ],
    });
  } else {
    preview({
      mode: "garage",
      designs: [practice || fixed || exam ? { model: id } : bot(id)],
      frames: [{ bots: [[0, 0, 0, 1]], events: [] }],
    });
    $("#hud").innerHTML =
      `<span>${C.robots[id][0]} · ${exam ? "Basis" : C.modes[m][0]}</span>`;
  }
}

function tabs() {
  $("#tabs").innerHTML =
    Object.keys(files)
      .map((k) =>
        btn(
          "file:" + k,
          e(k),
          shared.includes(k) ? "link" : "",
          k === current ? "active" : "",
        ),
      )
      .join("") +
    btn("add", "+ Datei") +
    (current !== "main.py"
      ? btn("remove", "", "cross", "right", 'aria-label="Datei entfernen"')
      : "");
}
function switchFile(k) {
  current = k;
  ed.value = files[k];
  ed.cm?.clearHistory();
  tabs();
}
function changed() {
  if (page === "tutorial" || page === "tutorialFight") return;
  dirty = true;
  $("#saved").textContent = "Geändert";
  clearTimeout(timer);
  timer = setTimeout(() => {
    if (busy) {
      changed();
      return;
    }
    flush().catch((x) => say(x.message));
  }, 1250);
}
function payload(action) {
  return {
    rev: P.rev,
    action,
    project,
    files,
    shared,
    helped,
    model: context.model,
    mode: context.mode,
    coach,
    partner: $("#partner")?.checked && action !== "partner",
    arena,
    scope,
    league,
    week,
  };
}
async function flush() {
  clearTimeout(timer);
  if (savePending) await savePending;
  if (!dirty || !ed) return;
  dirty = false;
  $("#saved").textContent = "Speichert …";
  savePending = api("play", payload("save"))
    .then((r) => {
      sync(r);
      if (!dirty) $("#saved").textContent = "Gespeichert";
    })
    .catch((err) => {
      dirty = true;
      $("#saved").textContent = "Nicht gespeichert";
      throw err;
    })
    .finally(() => (savePending = null));
  await savePending;
  if (dirty) await flush();
}
function preview(r) {
  viewer = stage($("#game"), r, C, { onFrame: (f) => hud(r, f) });
}
function hud(r, f) {
  if (!$("#hud") || r.mode === "garage") return;
  const b = f.bots[0];
  if (f.output?.length) $("#console").textContent = f.output.join(" · ");
  $("#hud").innerHTML =
    r.mode === "story"
      ? `<span>Bolt · (${b[0]}, ${b[1]}) · ${"OSWN"[(Math.round((b[2] * 2) / Math.PI) + 4) % 4]}</span><span>${i("flag")} Ziel (${r.goal.join(", ")})</span>`
      : `<span>${i("heart")} ${b[3]} ${i("battery")} ${b[4]}</span><span>${f.radius < 11 ? "Sudden Death" : f.t.toFixed(1) + " s"} · ${f.score.map(Math.floor).join(" : ")}</span><span>${e(r.designs[1].name)} ${i("heart")} ${f.bots[1][3]}</span>`;
}
function replay(data, index = 0) {
  runData = data;
  const r = data.travel || data.match.rounds[index],
    rounds = data.match?.rounds;
  if (data.travel) {
    r.designs = [page === "tutorial" ? { model: "bolt" } : bot("bolt")];
    helped = false;
  }
  $("#feedback").innerHTML = "";
  $("#console").textContent = "";
  $("#transport").innerHTML =
    btn("pause", "", "pause", "", 'aria-label="Wiedergabe"') +
    `<input aria-label="Zeit" type="range" min="0" max="${r.frames.length - 1}" value="0" id="seek">` +
    select("Tempo", { 0.5: "½×", 1: "1×", 2: "2×", 4: "4×" }, 1) +
    (rounds?.length > 1
      ? rounds
          .map((_, n) =>
            btn("round:" + n, "" + (n + 1), "", n === index ? "active" : ""),
          )
          .join("")
      : "");
  if (r.trace.length) debugPanel(r);
  viewer = stage($("#game"), r, C, {
    play: true,
    onFrame: (f, n) => {
      hud(r, f);
      $("#seek").value = n;
      if (ed && f.at?.[0] === current) ed.setActiveLine(f.at[1]);
      if ($("#trace") && f.trace) {
        $("#trace").value = f.trace - 1;
        debugLine(false);
      }
    },
    done() {
      $("#transport button").innerHTML = i("play");
      if (rounds && index + 1 < rounds.length) {
        replay(data, index + 1);
        return;
      }
      const err = r.error,
        win = data.travel ? r.arrived : data.match.winner === 0;
      sfx(err ? "error" : win ? "win" : data.travel ? "click" : "lose");
      ed?.setActiveLine(null);
      if (err && ed && files[err.at?.[0]] !== undefined) {
        if (current !== err.at[0]) switchFile(err.at[0]);
        ed.setErrorLine(err.at[1]);
      }
      const reward = data.reward;
      const text = err
        ? `${e(err.at?.join(" · "))} – ${e(err.message)}`
        : data.travel
          ? win
            ? r.stage === 0
              ? "Ich kann wieder fahren!"
              : "Station erreicht!"
            : "Noch nicht am Ziel. Dein nächster Versuch beginnt wieder am Kartenstart."
          : (win
              ? "Gewonnen!"
              : data.match.winner === null
                ? "Unentschieden"
                : "Nächster Versuch!") +
            " · " +
            data.match.wins.join(" : ");
      $("#feedback").innerHTML =
        `<div class="stack"><h3 class="${err ? "bad" : "lit"}">${text}</h3>
 ${r.stats ? `<small>${r.mode === "boss" ? "Team mit " + e(r.designs[2].name) + " · " : ""}${r.name} · ${r.stats.damage} Schaden · ${r.stats.spent} Energie verbraucht · ${r.stats.travel} m</small>` : ""}
 ${data.rating != null ? `<strong>Elo ${data.rating >= 0 ? "+" : ""}${data.rating}</strong>` : ""}
 ${data.score != null ? `<strong>Training · ${data.score} Punkte</strong>` : ""}
 ${data.trophyChange != null ? `<strong>${i("trophy")} ${data.trophyChange >= 0 ? "+" : ""}${data.trophyChange} · ${P.trophies} Pokale</strong>` : ""}
 ${data.found ? `<strong>Gefunden · ${e(data.found)}</strong>` : ""}
 ${reward ? `<div class="row"><strong>+${reward.xp} XP · +${reward.bolts} ${i("nut")}</strong>${reward.messages.length > 1 ? `<details><summary>${e(reward.messages.at(-1))} · +${reward.messages.length - 1}</summary>${e(reward.messages.slice(0, -1).join(" · "))}</details>` : e(reward.messages.join(""))}</div>` : ""}
 ${page === "tutorial" && win ? btn("nav:tutorialFight", "Zum Übungsduell", "arena", "primary") : page === "tutorialFight" ? btn("nav:home", "Zurück zur Arena", "arena", "primary") : context?.kind === "boss" && project === "intro" && P.passedIntro ? btn("nav:home", "Zur Arena · Minze erhalten!", "arena", "primary") : !context && data.rating == null ? btn("nav:train", "Code verbessern", "code") + btn("nav:home", "Arena", "arena", "primary") : (data.travel && win) || (context?.kind === "boss" && win) ? btn("nav:story", P.world.pending ? "Zum Stationskampf" : "Weiter zur Welt", "flag", "primary") : data.travel ? btn("editRoute", "Code bearbeiten", "code") : ""}
 ${data.rating != null ? btn("nav:league", "Zur Rangliste", "trophy") : ""}</div>`;
      if ((data.travel || context?.kind === "boss") && win && $("#help")) {
        $$(".runrow button").forEach((el) => (el.disabled = true));
      }
    },
  });
}
let trace = [];
function debugPanel(r) {
  trace = r.trace;
  $("#debug").innerHTML =
    `<div class="pad stack"><div class="row"><strong>Schritt</strong>${btn("previous", "", "stepb", "", 'aria-label="Vorherige Zeile"')}<input type="range" min="0" max="${trace.length - 1}" value="0" id="trace" aria-label="Python-Schritt">${btn("next", "", "stepf", "", 'aria-label="Nächste Zeile"')}</div><pre id="values"></pre></div>`;
  debugLine(false);
}
function debugLine(jump = true) {
  const [file, n, locals] = trace[Number(val("#trace"))];
  $("#values").textContent =
    file +
    " · " +
    n +
    "\n" +
    entries(locals)
      .map(([k, v]) => k + " = " + v)
      .join("\n");
  if (jump && files[file] != null) {
    if (file !== current) switchFile(file);
    ed.setActiveLine(n);
    ed.cm?.scrollIntoView({ line: n - 1, ch: 0 }, 40);
  }
}
async function execute(action, debug = false, opts = {}) {
  await flush();
  if (action === "ranked") {
    const data = await api("play", { rev: P.rev, action, week, league, scope });
    sync(data);
    shell(
      `<div class="headline"><h1>Best of Three</h1>${btn("nav:league", "Liga", "back")}</div><article class="panel screen"><div class="scene"><div id="game"></div><div class="hud" id="hud"></div></div><div id="console"></div><div class="row" id="transport"></div><div class="pad" id="feedback"></div></article>`,
    );
    replay(data);
    return;
  }
  if (page === "tutorial" || page === "tutorialFight") {
    const data = await api("play", { rev: P.rev, action: page, files });
    replay(data);
    return;
  }
  const data = await api("play", { ...payload(action), debug, ...opts });
  sync(data);
  if (action === "partner" || action === "withdraw") {
    say(action === "partner" ? "Teamversion freigegeben" : "Freigabe beendet");
    await go();
    return;
  }
  if (action === "snapshot") {
    dlg.close();
    say("Version #" + data.version + " gespeichert.");
    return;
  }
  if (action === "submit") {
    say("Version #" + data.version + " ist für die Liga eingefroren.");
    return go("league");
  }
  $("#debug").innerHTML = "";
  if (data.test) {
    const t = data.test;
    if (t.trace.length) debugPanel(t);
    $("#feedback").textContent = t.error
      ? `${t.error.at?.join(" · ")} – ${t.error.message}`
      : "Tests bestanden. " + t.output.join(" ");
    return;
  }
  if (data.checks) {
    $("#feedback").innerHTML =
      `<div class="stack">${data.checks.map((row) => `<p>${i(row.ok ? "check" : "cross")} ${C.modes[row.mode][0]} · ${row.score} / ${row.goal} ${e(row.error?.message)}</p>`).join("")}${data.checks.every((r) => r.ok) ? btn("nav:league", "Bestanden! Zur Liga", "trophy", "primary") : ""}</div>`;
    return;
  }
  replay(data);
  $("#game").scrollIntoView({ block: "nearest" });
}
function manual() {
  const world = context.kind === "story";
  modal(
    "Python-Handbuch",
    `<div class="stack"><p>${world ? "Jeder Start führt dein ganzes Programm vom Anfang der aktuellen Karte aus. Bolt schaut wieder in die ursprüngliche Richtung. Osten ist rechts, Süden unten." : "Python ruft update(robot) achtmal pro Sekunde auf. Die Bewegung läuft weiter. Pro Schritt zählt der letzte Fähigkeitsbefehl."}</p>
 ${(world
   ? [
       ["robot.move(2)", "Fahre zwei Felder. Ohne Zahl ist es ein Feld."],
       [
         "robot.turn_left() · robot.turn_right()",
         "Drehe dich um eine Vierteldrehung.",
       ],
       [
         "robot.chip_ahead()",
         "Liegt ein Chip vor dir? Beim ersten Einsammeln erhältst du XP und Schrauben.",
       ],
       [
         "robot.front_is_clear() · robot.at_goal()",
         "Ist der Weg frei? Bist du am Ziel?",
       ],
       [
         "robot.x · robot.y · robot.direction",
         "Position und Richtung O, S, W oder N.",
       ],
       [
         "for i in range(3):\n    robot.move()",
         "Dreimal vorwärts. Achte auf vier Leerzeichen.",
       ],
       [
         "while robot.front_is_clear():\n    robot.move()",
         "Fahre bis zum Ende des Weges.",
       ],
     ]
   : [
       [
         "robot.installed('plasma') · robot.ready('plasma')",
         "Eingebaut? Einsatzbereit? Prüfe beides getrennt.",
       ],
       ["robot.plasma()", "Plasmakanone abfeuern. Braucht 16 Energie."],
       [
         "robot.mass · robot.capacity · robot.radar",
         "Masse, Batteriekapazität und vorausberechnete Gegnerpositionen mit Radarkopf.",
       ],
       [
         "def update(robot):",
         "Darunter stehen eingerückt die Entscheidungen deines Bots.",
       ],
       [
         "robot.target()",
         "Ziel für diesen Modus mit .x und .y, manchmal None.",
       ],
       [
         "robot.move_towards(ziel)",
         "Steuert in Richtung Ziel und weicht Hindernissen aus.",
       ],
       [
         "robot.set_velocity(x, y)",
         "Tempo und Richtung als Vektor bis Länge 1. Rechts ist +x, unten +y.",
       ],
       [
         "robot.move_forward() · robot.stop()",
         "Vorwärts fahren oder anhalten.",
       ],
       ["robot.turn_left() · robot.turn_right()", "Drehen um 90 Grad."],
       [
         "robot.enemy_ahead() · robot.shoot()",
         "Freie Schussbahn in 7 m Reichweite in beliebiger Richtung. Laser kostet 7 Energie.",
       ],
       [
         "robot.shoot(ziel)",
         "Wähle ein Ziel aus robot.enemies. Der Laser trifft bei freier Schussbahn und passender Entfernung.",
       ],
       [
         "robot.crystals · robot.gates · robot.speed · robot.team · robot.id",
         "Kristalle und Tore mit .x und .y, Höchsttempo, Team und eigene Nummer.",
       ],
       [
         "robot.shield() · robot.boost() · robot.repair()",
         "Schild 18, Impuls 13, Reparatur 21 Energie. Die letzten beiden erfordern Bauteile.",
       ],
       ['robot.ready("shield")', "Ist die Fähigkeit einsatzbereit?"],
       [
         "robot.nearest_enemy() · robot.allies · robot.enemies",
         "Nächster Gegner oder None, Listen mit Position, id, team und hp.",
       ],
       [
         "robot.walls · robot.storm · robot.charger",
         "Liste mit (x,y) und zwei Orte mit .x und .y.",
       ],
       [
         "robot.x · robot.y · robot.hp · robot.max_hp · robot.energy · robot.direction",
         "Eigene Werte. Richtung in Radiant. Feld 18 × 12.",
       ],
       [
         "robot.mode · robot.score · robot.other_score · robot.time · robot.tick · robot.remaining · robot.sudden_death · robot.radius",
         "Modus, Punktestand, Sekunden, Schritt, Restzeit und Ring.",
       ],
       [
         entries(C.modes)
           .map(([k, [v]]) => k + " = " + v)
           .join("\n"),
         "Werte für robot.mode",
       ],
     ]
 )
   .concat([
     [
       "import wege\nwege.fahre(robot)",
       "Datei wege.py im Projekt oder als geteiltes Modul anlegen. math und random sind verfügbar.",
     ],
     [
       "assert 2 + 2 == 4",
       "Schreibe Tests in tests.py. Importiere eigene Funktionen aus Modulen. Der Debugger zeigt bis zu 500 Schritte.",
     ],
   ])
   .map(([code, desc]) => `<div><pre>${e(code)}</pre><p>${desc}</p></div>`)
   .join("")}</div>`,
  );
}

async function dispatch(a) {
  if (busy) return;
  busy = true;
  document.body.classList.add("busy");
  try {
    const [op, k] = a.split(":");
    if (op === "quick") return await fast("train");
    if (op === "options") return options();
    if (op === "path") return path(k);
    if (op === "preview") return previewItem(k);
    if (op === "pin") {
      focusGoal = focusGoal === k ? "" : k;
      dlg.close();
      lobby();
      return;
    }
    if (op === "missions") return missions();
    if (op === "calendar")
      return modal(
        "Dein Kalender",
        "<p>Deine Schrauben sind schon gutgeschrieben. Pausen kosten dich nichts.</p>" +
          C.calendar
            .map(
              (n, j) =>
                `<div class="row step">Tag ${j + 1} ${j === (P.days - 1) % 7 ? "· Heute" : ""}<strong class="right">+${n} ${i("nut")}</strong></div>`,
            )
            .join(""),
      );
    if (op === "social") {
      const [, action, id, em] = a.split(":");
      await team(action, +id || 0, +em || 0);
      if (action === "request") say("Anfrage verschickt");
      return;
    }
    if (op === "inspect") {
      const c = friends.contacts.find(
        (x) => x.id === +k && x.kind === "friend",
      );
      modal(c.name, '<div id="sample"></div>');
      display($("#sample"), c.bot);
      dlg.onclose = () => {
        dlg.onclose = null;
        closeStage();
      };
      return;
    }
    if (op === "share" || op === "friendly") {
      if (op === "friendly") mode = "duel";
      return await fast(op, +k || 0);
    }
    if (op === "watch") return showMatch({ match: await api("defense/" + k) });
    if (op === "revoke") {
      sync(await api("play", { rev: P.rev, action: op, scope, league, week }));
      return await go("league");
    }
    if (op === "tools") $(".extra").classList.toggle("expand");
    sfx("click");
    if (op === "close") dlg.close();
    if (op === "login" || op === "register") login(op === "register");
    if (op === "privacy") {
      const { contact } = await api("contact");
      modal(
        "Daten & Kontakt",
        `<div class="stack"><p>Nutze einen Fantasienamen. Der Spielserver speichert deinen Namen, einen Passwort-Prüfwert, Anmeldungen, Programme, Versionen, Klasse, Fortschritt und Spielergebnisse. In der Rangliste erscheint dein Spielalias.</p>
      <p>Deine Lehrkraft sieht in ihrer Klasse deinen Spielernamen und Lernfortschritt. Schreibe keine privaten Angaben in den Code. Dein Konto kannst du unter Konto löschen. Sicherungen können ältere Daten enthalten.</p>
      <p>Kontakt · ${e(contact || "Lokaler Spielserver")}</p></div>`,
      );
    }
    if (["recover", "key", "password", "erase"].includes(op)) {
      const titles = {
        recover: "Zugang wiederherstellen",
        key: "Rettungscode erstellen",
        password: "Passwort ändern",
        erase: "Konto dauerhaft löschen",
      };
      modal(
        titles[op],
        `<form class="stack" id="credentials" data-method="${op}">
      ${op === "erase" ? "<p>Alle Programme und Fortschritte werden gelöscht. Eigene Klassen werden aufgelöst. Dies lässt sich nicht rückgängig machen.</p>" : ""}
      ${op === "key" ? "<p>Dieser Code ersetzt den alten. Bewahre ihn wie dein Passwort auf.</p>" : ""}
      ${op === "recover" ? '<label>Spielername<input required name="username"></label><label>Rettungscode aus deinem Konto<input required name="code"></label>' : '<label>Aktuelles Passwort<input type="password" name="password" required autocomplete="current-password"></label>'}
      ${["password", "recover"].includes(op) ? '<label>Neues Passwort<input name="new_password" type="password" required minlength="8" maxlength="256" autocomplete="new-password"></label>' : ""}
      <button>${titles[op]}</button></form>`,
      );
    }
    if (op === "logout") {
      await flush();
      await api("auth/logout", {});
      clear();
      login();
    }
    if (op === "sound") {
      sound = !sound;
      setSoundEnabled(sound);
      $('[data-a="sound"]').innerHTML = i(sound ? "sound" : "mute");
    }
    if (op === "nav") {
      if (!P.owned[model] && k !== "garage") model = "bolt";
      await go(k);
    }
    if (op === "leave") {
      await api("leave", {});
      await load();
      await go();
    }
    if (op === "model") {
      model = k;
      garage();
    }
    if (op === "buy") {
      const data = await api("play", {
        rev: P.rev,
        action: "equip",
        model: P.owned[model] ? model : "bolt",
        item: k,
      });
      sync(data);
      sfx("unlock");
      if (dlg.open) dlg.close();
      else garage();
    }
    if (op === "scope" || op === "league") {
      if (op === "scope") scope = k;
      else league = k;
      await go("league");
    }
    if (op === "weekly" || op === "exam") {
      await flush();
      workshop(op);
    }
    if ((op === "run" || op === "debug") && !$("[data-a=run]")?.disabled)
      await execute(
        context.kind === "story" ? "travel" : context.kind,
        op === "debug",
      );
    if (
      op === "ranked" ||
      op === "test" ||
      op === "submit" ||
      op === "partner" ||
      op === "withdraw"
    )
      await execute(op);
    if (op === "undo") ed.undo();
    if (op === "indent" || op === "outdent")
      ed.indent(op === "indent" ? 1 : -1);
    if (op === "manual") manual();
    if (op === "file") switchFile(k);
    if (op === "editRoute") {
      $("#feedback").replaceChildren();
      if (current !== "main.py") switchFile("main.py");
      ed.focus();
      $("#editor").scrollIntoView({ block: "center" });
    }
    if (op === "template") {
      helped = true;
      switchFile("main.py");
      ed.value = context.starter;
    }
    if (op === "insert") {
      helped = true;
      const cmd = context.cards[k],
        src = files[current];
      if (/\bpass\b/.test(src)) ed.value = src.replace(/\bpass\b/, cmd);
      else if (context.kind === "story")
        ed.value = src.trimEnd() + (src.trim() ? "\n" : "") + cmd + "\n";
      else if (current === "main.py")
        ed.value = src.trimEnd() + "\n    " + cmd + "\n";
      else ed.insert(cmd);
      ed.cm?.execCommand("goDocEnd");
    }
    if (op === "add")
      modal(
        "Neue Python-Datei",
        `<form class="stack" id="file"><input name="name" required placeholder="wege.py" pattern="[a-zA-Z][a-zA-Z0-9_]{0,30}\.py"><label><input type="checkbox" name="shared"> In allen Entwürfen verwenden</label><button class="primary">Anlegen</button></form>`,
      );
    if (op === "remove")
      modal(
        "Datei entfernen?",
        `<p>${e(current)} ${shared.includes(current) ? "verschwindet aus allen Entwürfen." : "wird aus diesem Entwurf entfernt."}</p>${btn("delete", "Entfernen", "cross")}`,
      );
    if (op === "delete") {
      delete files[current];
      shared = shared.filter((k) => k !== current);
      switchFile("main.py");
      changed();
      dlg.close();
    }
    if (op === "history") {
      await flush();
      const history = await api(
        "history?project=" + encodeURIComponent(project),
      );
      modal(
        "Versionen",
        `<form class="row" id="snapshot"><input name="label" placeholder="Versionsname" maxlength="48"><button>Speichern</button></form><div class="stack">${history.map((r) => btn("record:" + r.id, "#" + r.id + " · " + e(r.label) + " · " + new Date(r.created * 1000).toLocaleDateString(), "book")).join("")}</div>`,
      );
    }
    if (op === "record") {
      const old = await api("history/" + k);
      modal(
        "Version #" + k,
        `${ed ? btn("restore:" + k, "Entwurf mit aktuellen Bibliotheken öffnen", "restart") : page === "league" ? btn("copy:" + k, "Als Entwurf mit aktuellen Bibliotheken öffnen", "code") : ""}${entries(
          old,
        )
          .map(([k, v]) => `<h3>${e(k)}</h3><pre>${e(v)}</pre>`)
          .join("")}`,
      );
    }
    if (op === "restore" || op === "copy") {
      if (op === "copy") workshop("weekly");
      const old = await api("history/" + k);
      await execute("snapshot", false, { label: "Vor Wiederherstellung" });
      files = { ...old, ...P.libs };
      shared = Object.keys(P.libs);
      switchFile("main.py");
      changed();
      dlg.close();
    }
    if (op === "pause" && viewer)
      $("#transport button").innerHTML = i(viewer.toggle() ? "pause" : "play");
    if (op === "round") replay(runData, +k);
    if (op === "previous" || op === "next") {
      $("#trace").value = Number(val("#trace")) + (op === "next" ? 1 : -1);
      debugLine();
    }
  } catch (err) {
    say(err.message);
  } finally {
    busy = false;
    document.body.classList.remove("busy");
  }
}
dlg.addEventListener("close", () => document.body.append($("#toast")));
document.addEventListener("click", (ev) => {
  const b = ev.target.closest("[data-a]");
  if (b) dispatch(b.dataset.a);
});
document.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  if (busy) return;
  const f = ev.target,
    form = new FormData(f),
    body = Object.fromEntries(form);
  busy = true;
  try {
    if (f.id === "credentials") {
      const method = f.dataset.method;
      const result = await api(
        "auth/" + (method === "erase" ? "delete" : method),
        body,
      );
      if (result.code) {
        modal(
          "Dein Rettungscode",
          `<p>Schreibe den Code auf. Er wird nur jetzt angezeigt und gilt einmal.</p><pre>${e(result.code)}</pre>`,
        );
      } else {
        clear();
        login();
        say(
          method === "erase"
            ? "Konto gelöscht."
            : "Passwort geändert. Bitte neu anmelden.",
        );
      }
    } else if (f.id === "auth") {
      if (body.teacher_key) body.role = "teacher";
      const r = await api("auth/" + f.dataset.type, body);
      token = r.token;
      sessionStorage.setItem("rf", token);
      await load();
      await go(P.passedIntro ? "home" : "story");
    } else if (f.id === "file") {
      const name = body.name;
      if (
        files[name] != null ||
        ["math", "random", "builtins", "sys", "os"].includes(
          name.slice(0, -3),
        ) ||
        Object.keys(files).length >= 16
      )
        throw Error("Anderen Namen wählen oder Platz schaffen.");
      if (body.shared && Object.values(P.drafts).some((d) => name in d))
        throw Error("Dieser Dateiname wird schon verwendet.");
      if (body.shared) shared.push(name);
      files[name] = name === "tests.py" ? "assert 2 + 2 == 4\n" : "";
      switchFile(name);
      changed();
      dlg.close();
    } else if (f.id === "snapshot") await execute("snapshot", false, body);
    else {
      if (f.id === "join") await api("classes/join", body);
      if (f.id === "create") teacherClass = (await api("classes", body)).id;
      if (f.id === "student")
        await api("classroom/" + teacherClass + "/students", body);
      if (f.id === "assign")
        await api("classroom/" + teacherClass, {
          ...body,
          mode: val("#Aufgabe"),
          model: val("#Roboter"),
          upgrades: form.getAll("upgrades"),
        });
      await load();
      await go("account");
      say("Gespeichert");
    }
  } catch (err) {
    say(err.message);
  } finally {
    busy = false;
  }
});
document.addEventListener("change", async (ev) => {
  const { id, value } = ev.target;
  if (id === "Tempo") {
    viewer.speed(+value);
    return;
  }
  if (!["Bot", "Modus", "Arena", "Woche", "Klasse", "Gegner"].includes(id))
    return;
  try {
    await flush();
    if (id === "Gegner") coach = value;
    if (id === "Bot") model = value;
    if (id === "Modus") mode = value;
    if (id === "Arena") arena = +value;
    if (id === "Woche") week = +value;
    if (id === "Klasse") teacherClass = +value;
    if (page === "home" && dlg.open) {
      return;
    }
    if (id === "Bot" && context?.kind === "weekly") workshop("weekly");
    else await go();
  } catch (err) {
    say(err.message);
  }
});
document.addEventListener("input", (ev) => {
  if (ev.target.id === "seek") {
    viewer.seek(+ev.target.value);
    $("#transport button").innerHTML = i("play");
  }
  if (ev.target.id === "trace") {
    viewer?.seek(Number(val("#seek") || 0));
    debugLine();
  }
});
window.addEventListener("beforeunload", (ev) => {
  if (dirty || savePending) {
    ev.preventDefault();
    ev.returnValue = "";
  }
});
if (token)
  load()
    .then(() => go(P.passedIntro ? "home" : "story"))
    .catch((err) => {
      login();
      say(err.message);
    });
else login();
