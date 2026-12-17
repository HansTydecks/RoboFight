import { Engine } from "./engine-client.js";
import { Editor } from "./editor.js";
import { ReplayView, load3D, setReplayParts } from "./replay-view.js";
import { ARENA_COMMANDS } from "./catalog.js";
import { esc } from "./ui.js";
const $ = (s) => document.querySelector(s);
const buttons = [...document.querySelectorAll("[data-run]")];
function busy(value) {
  for (const b of buttons) b.disabled = value;
}
function report(text, error = false) {
  $("#notice").textContent = text;
  $("#notice").className = error ? "error" : "";
}
busy(true);
const engine = new Engine({
  onStatus: (s) =>
    ($("#status").textContent = {
      ready: "● Python bereit",
      loading: "Python lädt …",
      error: "Python-Fehler",
    }[s]),
});
async function init() {
  const [parts, maps, bolt, nova] = await Promise.all([
    fetch("parts.json").then((r) => r.json()),
    fetch("arenas.json").then((r) => r.json()),
    fetch("bots/bolt.py").then((r) => r.text()),
    fetch("bots/nova.py").then((r) => r.text()),
  ]);
  setReplayParts(parts);
  const samples = [bolt, nova],
    key = "robofight.lab.v1.";
  let side = 0,
    viewer,
    match,
    snapshot = [],
    mode = "2d",
    best = 0;
  const sources = samples.map((v, i) => {
    try {
      return localStorage.getItem(key + i) ?? v;
    } catch {
      return v;
    }
  });
  try {
    best = Number(localStorage.getItem(key + "best")) || 0;
  } catch {}
  const editor = new Editor($("#editor"), {
    value: sources[0],
    onChange: (v) => {
      sources[side] = v;
      try {
        localStorage.setItem(key + side, v);
        $("#save").textContent = "Lokal gespeichert";
      } catch {
        $("#save").textContent =
          "Speichern nicht möglich · Bitte .py herunterladen";
      }
      if (match) trace(match.frames[viewer.player.index]);
    },
  });
  function select(i) {
    side = i;
    editor.value = sources[i];
    editor.cm?.clearHistory();
    $("#a").classList.toggle("selected", !i);
    $("#b").classList.toggle("selected", !!i);
    if (i) $("#opp").value = "custom";
    if (match) trace(match.frames[viewer.player.index]);
  }
  $("#a").onclick = () => select(0);
  $("#b").onclick = () => select(1);
  $("#reset").onclick = () => {
    if (
      editor.value === samples[side] ||
      confirm("Aktuellen Code durch die Vorlage ersetzen?")
    )
      editor.value = samples[side];
  };
  $("#export").onclick = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([editor.value], { type: "text/plain" }),
    );
    a.download = side ? "nova.py" : "bolt.py";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  $("#parts").innerHTML =
    "<p>Ändere das Dictionary <code>BUILD</code> direkt im Code. Maximal zwei Waffen und zwei Module. Das Chassis bestimmt das Gewichtslimit. Im Labor stehen alle Teile zum Test bereit.</p>" +
    ["chassis", "weapons", "modules"]
      .map(
        (k) =>
          "<p><b>" +
          k +
          "</b><br>" +
          parts[k]
            .map(
              (p) =>
                "<code>" +
                p.id +
                "</code> " +
                (p.capacity
                  ? "Limit " + p.capacity + " · " + p.hp + " HP"
                  : "Gewicht " + p.weight) +
                " · " +
                esc(p.desc),
            )
            .join("<br>") +
          "</p>",
      )
      .join("");
  $("#api").innerHTML = ARENA_COMMANDS.map(
    (g) =>
      "<p>" +
      g.group +
      "</p>" +
      g.items
        .map(
          ([api, d]) => "<p><code>" + esc(api) + "</code> " + esc(d) + "</p>",
        )
        .join(""),
  ).join("");
  $("#map").innerHTML = maps
    .map((m) => '<option value="' + m.id + '">' + esc(m.name) + "</option>")
    .join("");
  await engine.ready;
  $("#opp").innerHTML =
    '<option value="custom">Nova · eigener Code</option>' +
    engine.aiBots
      .map(
        (b) =>
          '<option value="' +
          b.id +
          '">' +
          b.tier +
          " · " +
          esc(b.name) +
          "</option>",
      )
      .join("");
  $("#opp").value = "kreisel";
  report("Pokalrekord auf diesem Gerät · " + best + " / 30 Punkte");
  try {
    if ((await load3D()).webglAvailable()) mode = "3d";
  } catch {}
  function trace(f) {
    if (!f) return;
    $("#hud").innerHTML = f.bots
      .map(
        (b, i) =>
          "<span>" +
          esc(match.bots[i].name) +
          "　♥ " +
          b.hp +
          "/" +
          b.max_hp +
          "　⚡ " +
          b.energy +
          (b.shield ? "　Schild" : "") +
          "</span>",
      )
      .join("");
    const line = f.lines[String(side)];
    const same = snapshot[side] === sources[side];
    editor.setActiveLine(same ? line : null);
    if (same && line && !editor.cm?.hasFocus())
      editor.cm?.scrollIntoView({ line: line - 1, ch: 0 }, 40);
    let msg =
      "Zug " +
      f.tick +
      " / " +
      match.ticks +
      "　" +
      f.actions
        .map((a, i) => match.bots[i].name + ": " + (a || "–"))
        .join(" · ");
    if (line && snapshot[side] != null)
      msg +=
        "\n" +
        (same ? "" : "Vorige Version · ") +
        "Z. " +
        line +
        "  " +
        snapshot[side].split("\n")[line - 1]?.trim();
    for (const e of f.events) {
      const label = {
        damage: "−" + e.amount + " HP",
        shield_block: "Schild blockt",
        noenergy: "Energie fehlt",
        cooldown: "Noch nicht bereit",
        say: e.text,
        print: e.text,
        repair: "Reparatur",
      }[e.type];
      if (label) msg += "\n" + match.bots[e.bot]?.name + " · " + label;
    }
    $("#trace").textContent = msg;
  }
  async function replay(r, button) {
    match = r;
    for (const b of $("#rounds").children)
      b.classList.toggle("selected", b === button);
    $("#title").textContent =
      maps.find((m) => m.id === r.arena).name +
      " · " +
      (r.reverse ? "Rückspiel" : "Hinspiel") +
      " gegen " +
      r.bots[1].name;
    $("#replay").hidden = false;
    if (!viewer) {
      viewer = new ReplayView($("#stage"), {
        mode,
        onFrame: (_, f) => trace(f),
      });
      try {
        await viewer.ready;
      } catch {
        viewer.destroy();
        mode = "2d";
        viewer = new ReplayView($("#stage"), {
          mode,
          onFrame: (_, f) => trace(f),
        });
      }
      $("#view").textContent = mode === "3d" ? "2D" : "3D";
    }
    await viewer.load(r.map, r.frames, { bots: r.bots });
    const score = r.bots[0].score;
    $("#result").textContent =
      r.reason +
      " · " +
      r.ticks +
      " Züge · Bolt hat " +
      score.damage_dealt +
      " Schaden verursacht und " +
      score.damage_taken +
      " erlitten.";
    viewer.play();
  }
  $("#view").onclick = async () => {
    $("#view").disabled = true;
    try {
      if (mode === "2d" && !(await load3D()).webglAvailable()) throw Error();
      mode = mode === "3d" ? "2d" : "3d";
      await viewer.setMode(mode);
    } catch {
      mode = "2d";
      await viewer.setMode(mode);
      report("3D ist nicht verfügbar. Die Wiederholung läuft in 2D.");
    } finally {
      $("#view").disabled = false;
      $("#view").textContent = mode === "3d" ? "2D" : "3D";
    }
  };
  async function run(kind) {
    busy(true);
    editor.clearMarks();
    viewer?.player.pause();
    match = null;
    $("#replay").hidden = $("#empty").hidden = true;
    $("#scores").textContent = $("#rounds").textContent = "";
    report("Python simuliert die Züge …");
    const custom = kind !== "cup" && $("#opp").value === "custom";
    snapshot = [sources[0], custom ? sources[1] : null];
    try {
      const r = await engine.lab({
        code: snapshot[0],
        rival: snapshot[1],
        mode: kind,
        opponent: $("#opp").value,
        arena: $("#map").value,
      });
      if (r.error) {
        if (snapshot[r.side] != null && sources[r.side] === snapshot[r.side]) {
          if (side !== r.side) select(r.side);
          editor.setErrorLine(r.line);
        }
        report(
          (r.name || "Python") +
            (r.line ? " · Zeile " + r.line : "") +
            " · " +
            r.error,
          true,
        );
        return;
      }
      if (kind === "cup") {
        best = Math.max(r.points, best);
        try {
          localStorage.setItem(key + "best", best);
        } catch {}
      }
      report(
        {
          cup: "Pokal · Rekord " + best + "/30",
          duel: "Duell",
          series: "Serie",
        }[kind] +
          "　/　" +
          r.points +
          " von " +
          r.maximum +
          " Punkten",
      );
      $("#scores").textContent =
        r.wins +
        " gewonnen　·　" +
        r.draws +
        " remis　·　" +
        r.losses +
        " verloren";
      r.rounds.forEach((m, i) => {
        const b = document.createElement("button");
        b.textContent = i + 1 + " · " + m.outcome;
        b.title = m.bots[1].name + " · " + m.arena;
        b.onclick = () => replay(m, b);
        $("#rounds").append(b);
      });
      await replay(r.rounds[0], $("#rounds").firstChild);
      if (
        innerWidth < 981 ||
        $("#trace").getBoundingClientRect().bottom > innerHeight
      )
        $("#analysis").scrollIntoView();
    } catch (e) {
      report(
        e.timeout ? "Zeitlimit erreicht. Prüfe deine Schleifen." : e.message,
        true,
      );
    } finally {
      busy(false);
    }
  }
  buttons.forEach((b) => (b.onclick = () => run(b.dataset.run)));
  editor.onRun = () => {
    if (!buttons[0].disabled) run("duel");
  };
  busy(false);
}
init().catch((e) => report("Start fehlgeschlagen: " + e.message, true));
