// Front-end tests (static/app.js). Run with:  node --test tests/js/
import { test, describe } from "node:test";
import assert from "node:assert/strict";
import { loadApp, json } from "./harness.mjs";

const JOB = "11111111-2222-3333-4444-555555555555";

async function started(options) {
  const app = loadApp(options);
  await app.settle();
  return app;
}

// --- start-up ---------------------------------------------------------------------------------
describe("start-up", () => {
  test("loads scenarios and Excel ids, then renders the list", async () => {
    const app = await started({
      routes: {
        "/api/simulations": () => json({ success: true, simulations: [
          { id: "SIM2", name: "Plan <B>", created: "2026-11-05T10:00:00", divisions: ["DIVA"],
            capacityMode: "finie", positioning: "auplustot", status: "valide" },
        ] }),
        "/api/simulations/excel-files": () => json({ success: true, ids: ["SIM2"] }),
      },
    });
    assert.equal(app.get("SIMS.length"), 1);
    assert.equal(app.get("EXCEL_IDS.has('SIM2')"), true);
    assert.match(app.html("scount"), /1 scénarios/);
    assert.match(app.html("app"), /Plan &lt;B&gt;/);           // names are escaped
    assert.match(app.html("app"), /2026-11/);                   // grouped by cycle
  });

  test("shows the server error when the list cannot be loaded", async () => {
    const app = await started({
      routes: { "/api/simulations": () => json({ success: false, message: "Fabric indisponible" }, 500) },
    });
    assert.match(app.toast(), /Fabric indisponible/);
    assert.equal(app.get("SIMS_LOADING"), false);
  });

  test("launch date is prefilled from the server", async () => {
    const app = await started();
    assert.equal(app.get("S.cLaunchDate"), "2026-12-03");
  });

  test("the user field shows the signed-in Microsoft account", async () => {
    const app = await started();
    assert.equal(app.get("S.cUser"), "user@example.com");
  });

  test("simulation ids are escaped in the page", async () => {
    const app = await started({
      routes: {
        "/api/simulations": () => json({ success: true, simulations: [
          { id: 'SIM1"><b>x', name: "Plan", created: "2026-11-05T10:00:00", divisions: ["DIVA"],
            capacityMode: "finie", positioning: "auplustot", status: "valide" },
        ] }),
      },
    });
    assert.doesNotMatch(app.html("app"), /"><b>x/);
    assert.match(app.html("app"), /SIM1&quot;&gt;&lt;b&gt;x/);
  });

  test("Excel list failure leaves downloads enabled (unknown)", async () => {
    const app = await started({
      routes: { "/api/simulations/excel-files": () => json({ success: false }, 500) },
    });
    assert.equal(app.get("EXCEL_IDS"), null);
  });

  test("a 401 (signed out) sends the same tab to the Microsoft sign-in, without an error toast", async () => {
    const app = await started({
      routes: { "/api/simulations": () => json({ success: false, signin: true, message: "Connexion requise" }, 401) },
    });
    assert.equal(app.context.location.href, "/auth/login");
    assert.doesNotMatch(app.toast(), /Connexion requise/);
  });

  test("other responses leave the page where it is", async () => {
    const app = await started();
    assert.equal(app.context.location.href, "/");
  });
});

// --- small helpers ------------------------------------------------------------------------------
describe("helpers", () => {
  test("esc escapes HTML", async () => {
    const app = await started();
    assert.equal(app.get(`esc('<a href="x">&</a>')`), "&lt;a href=&quot;x&quot;&gt;&amp;&lt;/a&gt;");
  });

  test("simFromFabric expands ALL, takes the cycle from the date, keeps 'retenu'", async () => {
    const app = await started();
    const sim = app.val(`simFromFabric({id: 7, name: "x", created: "2026-03-09T00:00:00", divisions: ["ALL"],
                                        capacityMode: "infinie", positioning: "auplustard", status: "encours"},
                                       {retained: true})`);
    assert.equal(sim.id, "7");
    assert.equal(sim.cycle, "2026-03");
    assert.equal(sim.allDivs, true);
    assert.deepEqual(sim.divisions, app.val("DIVISION_CODES"));
    assert.equal(sim.retained, true);
  });

  test("capMeta labels", async () => {
    const app = await started();
    assert.equal(app.get("capMeta('infinie').short"), "Infinie");
    assert.equal(app.get("capMeta('matiere').short"), "Matière");
    assert.equal(app.get("capMeta('anything').short"), "Finie");
  });

  test("retain keeps one scenario per cycle and division set", async () => {
    const app = await started();
    app.set(`SIMS = [
      {id:"A", cycle:"2026-01", divisions:["DIVA"], retained:true},
      {id:"B", cycle:"2026-01", divisions:["DIVA"], retained:false},
      {id:"C", cycle:"2026-01", divisions:["DIVB"], retained:true},
      {id:"D", cycle:"2026-02", divisions:["DIVA"], retained:true}]`);
    app.set(`retain("B")`);
    assert.deepEqual(app.val(`SIMS.map(s => s.id + ":" + s.retained)`),
      ["A:false", "B:true", "C:true", "D:true"]);
  });
});

// --- date checks of the form ---------------------------------------------------------------------
describe("validateDates", () => {
  const check = (app, state) => { app.set(`Object.assign(S, ${JSON.stringify(state)})`); return app.val("validateDates()"); };

  test("empty form is valid", async () => {
    const app = await started();
    assert.deepEqual(check(app, { cHorDeb: "", cHorFin: "", cCap: "finie" }).errors, []);
  });

  test("horizon needs both bounds, and end >= start", async () => {
    const app = await started();
    let r = check(app, { cHorDeb: "2026-01-01", cHorFin: "" });
    assert.equal(r.badHorizon, true);
    assert.match(r.errors[0], /ET la date de fin/);
    r = check(app, { cHorDeb: "2026-03-01", cHorFin: "2026-02-01" });
    assert.match(r.errors[0], /01\/02\/2026.*01\/03\/2026/);
    r = check(app, { cHorDeb: "2026-03-01", cHorFin: "2026-03-01" });
    assert.deepEqual(r.errors, []);
  });

  test("stops are only checked in Infinie mode", async () => {
    const app = await started();
    const bad = [{ deb: "2026-01-10", fin: "2026-01-01" }];
    assert.deepEqual(check(app, { cHorDeb: "", cHorFin: "", cCap: "finie", cArrets: bad }).errors, []);
    assert.equal(check(app, { cCap: "infinie", cArrets: bad }).errors.length, 1);
  });

  test("stops: empty lines ignored, incomplete and reversed flagged by index", async () => {
    const app = await started();
    const r = check(app, { cHorDeb: "", cHorFin: "", cCap: "infinie", cArrets: [
      { deb: "", fin: "" },
      { deb: "2026-01-05", fin: "" },
      { deb: "2026-02-10", fin: "2026-02-01" },
    ] });
    assert.equal(r.errors.length, 2);
    assert.match(r.errors[0], /incomplet/);
    assert.match(r.errors[1], /précède/);
    assert.deepEqual(r.badArrets, [1, 2]);
  });

  test("overlapping stops (bounds included) flag both lines once", async () => {
    const app = await started();
    const r = check(app, { cHorDeb: "", cHorFin: "", cCap: "infinie", cArrets: [
      { deb: "2026-01-10", fin: "2026-01-15" },
      { deb: "2026-01-01", fin: "2026-01-10" },
      { deb: "2026-01-16", fin: "2026-01-20" },
    ] });
    assert.equal(r.errors.length, 1);
    assert.match(r.errors[0], /se chevauchent/);
    assert.deepEqual(r.badArrets.sort(), [0, 1]);
  });
});

// --- parameters sent to Fabric ---------------------------------------------------------------------
describe("buildLaunchParameters", () => {
  const params = (app, state) => { app.set(`Object.assign(S, ${JSON.stringify(state)})`); return app.val("buildLaunchParameters()"); };

  test("matches the backend's expected keys", async () => {
    const app = await started();
    const p = params(app, {});
    assert.deepEqual(Object.keys(p).sort(), [
      "ADVANCE_RETREAT_DAYS", "CAPACITE_MODE", "HORIZON_DEB", "HORIZON_FIN", "HORIZON_H_DAYS",
      "HORIZON_MP_CRITIQUE_JOURS", "LOG_FILTER", "LOG_LEVEL", "MAX_GAP_BETWEEN_OPS_HOURS", "MODE_PLANIF",
      "SIM_ARRETS_JSON", "SIM_DESC", "SIM_DIVISIONS", "SIM_LAUNCH_DATE", "SIM_USER",
      "VERIF_ECART_OPS", "VERIF_FENETRE", "VERIF_STOCK",
    ]);
  });

  test("Finie, au plus tard, some divisions", async () => {
    const app = await started();
    const p = params(app, { cCap: "finie", cPos: "auplustard", cDivisions: ["DIVA", "DIVC"],
                            cName: "  Essai  ", cHorizonRegroup: 3 });
    assert.equal(p.CAPACITE_MODE, "Finie");
    assert.equal(p.MODE_PLANIF, "Plutard");
    assert.equal(p.SIM_DIVISIONS, "DIVA,DIVC");
    assert.equal(p.SIM_DESC, "Essai");
    assert.equal(p.HORIZON_H_DAYS, 21);                         // weeks -> days
  });

  test("Matière always plans au plus tôt", async () => {
    const app = await started();
    const p = params(app, { cCap: "matiere", cPos: "auplustard" });
    assert.equal(p.CAPACITE_MODE, "Matiere");
    assert.equal(p.MODE_PLANIF, "Plutot");
  });

  test("all divisions are sent as ALL; empty name gets a default", async () => {
    const app = await started();
    const p = params(app, { cDivisions: app.val("DIVISION_CODES"), cName: "   " });
    assert.equal(p.SIM_DIVISIONS, "ALL");
    assert.equal(p.SIM_DESC, "Nouveau scénario");
  });

  test("stops are sent only in Infinie mode, complete lines only", async () => {
    const app = await started();
    const arrets = [{ deb: "2026-01-01", fin: "2026-01-02" }, { deb: "2026-02-01", fin: "" }];
    assert.equal(params(app, { cCap: "finie", cArrets: arrets }).SIM_ARRETS_JSON, "[]");
    assert.equal(params(app, { cCap: "infinie", cArrets: arrets }).SIM_ARRETS_JSON, '[["2026-01-01","2026-01-02"]]');
  });
});

// --- run tracking ----------------------------------------------------------------------------------
describe("run tracking", () => {
  const stored = startedAt => ({ "capasim-run": JSON.stringify({ jobId: JOB, startedAt, name: "Essai" }) });

  test("storedRun ignores bad or incomplete data", async () => {
    for (const raw of ["not json", '{"jobId": 5, "startedAt": 1}', '{"jobId": "x"}', "null"]) {
      const app = await started({ session: { "capasim-run": raw } });
      assert.equal(app.get("storedRun()"), null, raw);
    }
  });

  test("a run saved before a reload is resumed until it completes", async () => {
    let polls = 0;
    const app = await started({
      session: stored(Date.now()),
      routes: { "/api/job-status": () => json({ success: true, status: ++polls < 3 ? "InProgress" : "Completed" }) },
    });
    assert.equal(polls, 3);
    assert.match(app.toast(), /Simulation terminée/);
    assert.equal(app.context.sessionStorage.getItem("capasim-run"), null);    // nothing left to resume
    assert.equal(app.get("S.running"), false);
    assert.equal(app.calls.filter(c => c.url === "/api/simulations").length, 2);   // list reloaded
  });

  test("progress is shown on the list with the scenario name", async () => {
    let release;
    const app = loadApp({
      session: stored(Date.now()),
      routes: { "/api/job-status": () => new Promise(r => { release = r; }) },
    });
    await app.settle();
    assert.match(app.html("app"), /« Essai » : Reprise du suivi/);
    release(json({ success: true, status: "Completed" }));
    await app.settle();
    assert.doesNotMatch(app.html("app"), /Reprise du suivi/);
  });

  test("a failed job shows Fabric's reason", async () => {
    const app = await started({
      session: stored(Date.now()),
      routes: { "/api/job-status": () => json({ success: true, status: "Failed",
        result: { failureReason: { message: "OutOfMemory" } } }) },
    });
    assert.match(app.toast(), /a échoué dans Fabric\. OutOfMemory/);
    assert.equal(app.context.sessionStorage.getItem("capasim-run"), null);
  });

  test("two network errors are tolerated, the third stops tracking", async () => {
    let polls = 0;
    const flaky = await started({
      session: stored(Date.now()),
      routes: { "/api/job-status": () => { polls++; if (polls <= 2) throw new Error("offline"); return json({ success: true, status: "Completed" }); } },
    });
    assert.match(flaky.toast(), /Simulation terminée/);

    const dead = await started({
      session: stored(Date.now()),
      routes: { "/api/job-status": () => json({ success: false, message: "Job introuvable." }, 404) },
    });
    assert.match(dead.toast(), /Job introuvable/);
    assert.equal(dead.calls.filter(c => c.url.startsWith("/api/job-status")).length, 3);
  });

  test("tracking stops after 45 minutes", async () => {
    const app = await started({ session: stored(Date.now() - 46 * 60 * 1000) });
    assert.match(app.toast(), /45 min/);
    assert.equal(app.calls.filter(c => c.url.startsWith("/api/job-status")).length, 0);
  });

  test("launch: posts the parameters, saves the run, tracks it", async () => {
    let posted;
    const app = await started({
      routes: {
        "/api/run-simulation": (url, opts) => { posted = JSON.parse(opts.body); return json({ success: true, job_id: JOB }, 202); },
        "/api/job-status": (url) => {
          // while the job runs, the run must be saved for a possible reload
          assert.equal(JSON.parse(app.context.sessionStorage.getItem("capasim-run")).jobId, JOB);
          return json({ success: true, status: "Completed" });
        },
      },
    });
    app.set(`S.view = "create"; S.cName = "Lancement test"`);
    await app.get("launch()");
    assert.equal(posted.SIM_DESC, "Lancement test");
    assert.match(app.toast(), /Simulation terminée/);
    assert.equal(app.get("S.view"), "list");
  });

  test("launch is blocked by bad dates without calling the server", async () => {
    const app = await started();
    app.set(`S.view = "create"; S.cHorDeb = "2026-03-01"; S.cHorFin = "2026-02-01"`);
    await app.get("launch()");
    assert.equal(app.calls.filter(c => c.url === "/api/run-simulation").length, 0);
    assert.equal(app.get("S.cBadHorizon"), true);
  });

  test("launch is blocked without a division", async () => {
    const app = await started();
    app.set(`S.view = "create"; S.cDivisions = []`);
    await app.get("launch()");
    assert.equal(app.calls.filter(c => c.url === "/api/run-simulation").length, 0);
    assert.match(app.toast(), /au moins une division/);
  });

  test("a refused launch shows the server message", async () => {
    const app = await started({
      routes: { "/api/run-simulation": () => json({ success: false, busy: true, message: "Une simulation est déjà en cours." }, 409) },
    });
    app.set(`S.view = "create"`);
    await app.get("launch()");
    assert.match(app.toast(), /déjà en cours/);
    assert.equal(app.get("S.running"), false);
    assert.equal(app.context.sessionStorage.getItem("capasim-run"), null);
  });
});

// --- status changes and deletion ----------------------------------------------------------------
describe("status and delete", () => {
  const withSim = { "/api/simulations": () => json({ success: true, simulations: [
    { id: "SIM1", name: "Un", created: "2026-01-02", divisions: ["DIVA"], capacityMode: "finie",
      positioning: "auplustot", status: "encours" }] }) };

  test("a status change is saved", async () => {
    let sent;
    const app = await started({ routes: { ...withSim,
      "/api/simulations/SIM1/status": (u, o) => { sent = JSON.parse(o.body); return json({ success: true }); } } });
    await app.get(`setStatus("SIM1", "valide")`);
    assert.deepEqual(sent, { status: "valide" });
    assert.equal(app.get(`SIMS[0].status`), "valide");
  });

  test("a failed status change is rolled back", async () => {
    const app = await started({ routes: { ...withSim,
      "/api/simulations/SIM1/status": () => json({ success: false, message: "refusé" }, 500) } });
    await app.get(`setStatus("SIM1", "valide")`);
    assert.equal(app.get(`SIMS[0].status`), "encours");
    assert.match(app.toast(), /refusé/);
  });

  test("transitions that undo work ask for confirmation first", async () => {
    const app = await started({ routes: withSim });
    app.click({ act: "status-set", id: "SIM1", to: "brouillon" });    // encours -> brouillon needs confirm
    assert.equal(app.get("S.pendingStatus.to"), "brouillon");
    assert.equal(app.calls.filter(c => c.url.endsWith("/status")).length, 0);
    assert.match(app.html("modal-root"), /Confirmer le changement/);
  });

  test("delete removes the scenario and reports warnings", async () => {
    const app = await started({ routes: { ...withSim,
      "/api/simulations/SIM1": (u, o) => { assert.equal(o.method, "DELETE");
        return json({ success: true, warnings: ["S_smoothing introuvable dans le lakehouse"], report: {} }); } } });
    app.set(`S.pendingDelete = {id: "SIM1", busy: false}`);
    await app.get("deleteSimulation()");
    assert.equal(app.get("SIMS.length"), 0);
    assert.match(app.toast(), /à vérifier : S_smoothing introuvable/);
    assert.equal(app.get("S.pendingDelete"), null);
  });

  test("a failed delete keeps the scenario", async () => {
    const app = await started({ routes: { ...withSim,
      "/api/simulations/SIM1": () => json({ success: false, message: "Suppression incomplète" }, 500) } });
    app.set(`S.pendingDelete = {id: "SIM1", busy: false}`);
    await app.get("deleteSimulation()");
    assert.equal(app.get("SIMS.length"), 1);
    assert.match(app.toast(), /Suppression incomplète/);
  });
});

// --- rename ------------------------------------------------------------------------------------
describe("rename", () => {
  const sim = { id: "SIM1", name: "Ancien", created: "2026-11-05T10:00:00", divisions: ["DIVA"],
    capacityMode: "finie", positioning: "auplustot", status: "brouillon" };
  const start = async reply => {
    const app = await started({ routes: {
      "/api/simulations": url => url.endsWith("/name") ? reply() : json({ success: true, simulations: [sim] }),
    } });
    app.click({ act: "rename-start", id: "SIM1" });
    app.set("S.rename.value = ' Nouveau '");
    app.click({ act: "rename-save" });
    await app.settle();
    return app;
  };

  test("saves the new name and shows it", async () => {
    const app = await start(() => json({ success: true, name: "Nouveau" }));
    assert.equal(app.get("SIMS[0].name"), "Nouveau");
    assert.equal(app.get("S.rename"), null);
    const call = app.calls.find(c => c.url.endsWith("/name"));
    assert.deepEqual(JSON.parse(call.body), { name: "Nouveau" });
  });

  test("keeps the old name and the input when saving fails", async () => {
    const app = await start(() => json({ success: false, message: "Refusé" }, 500));
    assert.equal(app.get("SIMS[0].name"), "Ancien");
    assert.equal(app.get("S.rename.value"), " Nouveau ");
    assert.match(app.toast(), /Refusé/);
  });
});