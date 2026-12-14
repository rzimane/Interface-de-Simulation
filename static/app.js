"use strict";

const IP = {
  Pencil:'<path d="M17 3a2.83 2.83 0 0 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/><path d="m15 5 4 4"/>',
  X:'<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
  Check:'<polyline points="20 6 9 17 4 12"/>',
  Activity:'<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
  AlertTriangle:'<path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
  Boxes:'<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><polyline points="3.29 7 12 12 20.71 7"/><line x1="12" y1="22" x2="12" y2="12"/>',
  CalendarDays:'<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
  CheckCircle2:'<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
  ChevronDown:'<polyline points="6 9 12 15 18 9"/>',
  ChevronRight:'<polyline points="9 18 15 12 9 6"/>',
  Clock:'<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
  Copy:'<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  Cpu:'<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/>',
  Filter:'<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/>',
  Gauge:'<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
  Layers:'<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
  ListChecks:'<path d="m3 17 2 2 4-4"/><path d="m3 7 2 2 4-4"/><line x1="13" y1="6" x2="21" y2="6"/><line x1="13" y1="12" x2="21" y2="12"/><line x1="13" y1="18" x2="21" y2="18"/>',
  Play:'<polygon points="6 3 20 12 6 21 6 3"/>',
  Plus:'<line x1="5" y1="12" x2="19" y2="12"/><line x1="12" y1="5" x2="12" y2="19"/>',
  Radio:'<circle cx="12" cy="12" r="2"/><path d="M4.93 19.07a10 10 0 0 1 0-14.14"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/><path d="M7.76 16.24a6 6 0 0 1 0-8.49"/><path d="M16.24 7.76a6 6 0 0 1 0 8.49"/>',
  Settings2:'<path d="M20 7h-9"/><path d="M14 17H5"/><circle cx="17" cy="17" r="3"/><circle cx="7" cy="7" r="3"/>',
  Sigma:'<path d="M18 7V5a1 1 0 0 0-1-1H6.5a.5.5 0 0 0-.4.8l4.5 6-4.5 6a.5.5 0 0 0 .4.8H17a1 1 0 0 0 1-1v-2"/>',
  Star:'<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
  Download:'<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>',
  Trash2:'<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/>',
  TrendingUp:'<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>',
  Zap:'<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
  Info:'<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>',
  ArrowLeft:'<line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/>',
  ArrowRight:'<line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>',
  ClipboardList:'<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M12 11h4"/><path d="M12 16h4"/><path d="M8 11h.01"/><path d="M8 16h.01"/>',
  PackageCheck:'<path d="m16 16 2 2 4-4"/><path d="M21 10V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l2-1.14"/><polyline points="3.29 7 12 12 20.71 7"/><line x1="12" y1="22" x2="12" y2="12"/>',
  CircleSlash:'<circle cx="12" cy="12" r="10"/><line x1="4.93" y1="4.93" x2="19.07" y2="19.07"/>',
  CircleDot:'<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none"/>',
  MinusCircle:'<circle cx="12" cy="12" r="10"/><line x1="8" y1="12" x2="16" y2="12"/>',
  Sliders:'<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/>',
  Building2:'<path d="M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18Z"/><path d="M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2"/><path d="M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2"/><path d="M10 6h4"/><path d="M10 10h4"/><path d="M10 14h4"/><path d="M10 18h4"/>',
};
IP.TriangleAlert = IP.AlertTriangle;
function icon(name,size,cls){ size=size||16; return '<svg viewBox="0 0 24 24" width="'+size+'" height="'+size+'" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '+(cls?('class="'+cls+'"'):'')+'>'+(IP[name]||'')+'</svg>'; }

const DIVISION_CODES = ["DIVA","DIVB","DIVC","DIVE","DIVF","DIVG","DIVH","DIVN","DIVZ"];

/* Tous les appels au serveur passent par ici. 401 = personne n'est connecté à Microsoft (ou la connexion
   a expiré) : l'onglet part se connecter, puis Microsoft le ramène sur l'accueil. La promesse ne se résout
   jamais, pour que rien ne s'affiche en erreur pendant que la page s'en va. */
const SIGN_IN_URL = "/auth/login";
async function api(url, options){
  const resp = await fetch(url, options);
  if (resp.status === 401) {
    window.location.href = SIGN_IN_URL;
    return new Promise(() => {});
  }
  return resp;
}

let SIMS = [];   // cache local : la source de vérité est la table Simulation de Fabric
let SIMS_LOADING = false;
let EXCEL_IDS = null;          // ensemble des ID_SIM ayant un fichier Excel ; null = inconnu
const EXCEL_DOWNLOADING = {};  // id -> true pendant le téléchargement

function simFromFabric(r, prev){
  const divs = (r.divisions||[]);
  return {
    id: String(r.id),
    name: r.name,
    cycle: (r.created||"").slice(0,7) || new Date().toISOString().slice(0,7),
    allDivs: divs.includes("ALL"),
    divisions: divs.includes("ALL") ? DIVISION_CODES.slice() : divs,
    capacityMode: r.capacityMode,
    positioning: r.positioning,
    status: r.status,
    retained: prev ? !!prev.retained : false    // « retenu » n'existe pas encore côté Fabric
  };
}
async function loadSims(){
  SIMS_LOADING = true; render();
  try{
    const resp = await api("/api/simulations");
    const data = await resp.json();
    if(!resp.ok || !data.success) throw new Error(data.message || "Impossible de charger les scénarios depuis Fabric.");
    const prev = {}; SIMS.forEach(s=>{ prev[s.id]=s; });
    SIMS = data.simulations.map(r=>simFromFabric(r, prev[String(r.id)]));
    try{
      const er = await api("/api/simulations/excel-files");
      const ed = await er.json();
      EXCEL_IDS = (er.ok && ed.success) ? new Set(ed.ids) : null;
    }catch(e){ EXCEL_IDS = null; }
  }catch(err){
    showToast(err.message,"AlertTriangle","red");
  }finally{
    SIMS_LOADING = false; render();
  }
}

const STATUS_SIM = {
  brouillon:{label:"Brouillon",letter:"B",cls:"sstat-b"},
  encours:  {label:"En cours",letter:"E",cls:"sstat-c"},
  valide:   {label:"Validé", letter:"V",cls:"sstat-v"},
  archive:  {label:"Archivé",letter:"A",cls:"sstat-a"},
};
const STATUS_TRANSITIONS = {
  brouillon:[{to:"encours",label:"Démarrer",icon:"Play"}],
  encours:  [{to:"valide",label:"Valider",icon:"CheckCircle2"},
             {to:"brouillon",label:"Remettre en brouillon",icon:"ArrowLeft",confirm:"Remettre ce scénario en brouillon annulera sa progression « En cours ». Continuer ?"}],
  valide:   [{to:"archive",label:"Archiver",icon:"PackageCheck"},
             {to:"encours",label:"Rouvrir",icon:"ArrowLeft",confirm:"Rouvrir ce scénario défait sa validation et le repasse en « En cours ». Continuer ?"}],
  archive:  [{to:"valide",label:"Désarchiver",icon:"ArrowLeft",confirm:"Sortir ce scénario des archives et le repasser en « Validé » ?"}],
};
function capMeta(mode){
  if(mode==="infinie") return {label:"Capacité infinie", short:"Infinie", tone:"sky", ic:"Zap"};
  if(mode==="matiere") return {label:"Matière", short:"Matière", tone:"emerald", ic:"Boxes"};
  return {label:"Capacité finie", short:"Finie", tone:"red", ic:"Cpu"};
}
function sameDivSet(a,b){ return (a||[]).slice().sort().join(',')===(b||[]).slice().sort().join(','); }

const S = {
  view:"list", cycleDiv:{}, filter:"all",
  openCycles:{}, menu:null, statusMenu:null, pendingStatus:null, pendingDelete:null, running:false,
  rename:null,                 // renommage en cours : {id, value, busy, focus}
  /* cSections sans 'logs' */
  cSections:{ident:true,cap:true,ident2:true,arrets:true,horizon:true,pos:true,verif:true},
  cName:"Nouveau scénario",
  cUser:"", cLaunchDate:"",
  cDivisions:[DIVISION_CODES[0]],
  cArrets:[{deb:"",fin:""}],
  cHorizonRegroup:4,
  cPos:"auplustot", cCap:"finie",
  cHorMat:30, cAdvRet:21, cMaxGap:336, cHorDeb:"", cHorFin:"",
  cVerifStock:"ACTIVE", cVerifEcart:"ACTIVE",
  cErrors:[], cBadArrets:[], cBadHorizon:false,
  _lastRenderedView:null,
};

/* « Utilisateur » : le compte Microsoft connecté, fourni par le serveur (champ en lecture seule). */
async function prefillUser(){
  try{
    const r=await api("/api/me"); const d=await r.json();
    if(r.ok && d.success && d.user){
      if(S.view==="create") syncCreateForm();      // ne pas écraser ce que l'utilisateur vient de saisir
      S.cUser=d.user;
      if(S.view==="create") render();
    }
  }catch(e){}
}

/* Date de lancement préremplie avec la date du jour DU SERVEUR (/api/today), jamais l'horloge du navigateur.
   Si le serveur ne répond pas, le champ reste vide : le notebook prend alors la date du jour. */
async function prefillLaunchDate(){
  let today="";
  try{
    const r=await api("/api/today"); const d=await r.json();
    if(r.ok && d.success && /^\d{4}-\d{2}-\d{2}$/.test(d.today)) today=d.today;
  }catch(e){}
  if(!today) return;
  if(S.view==="create") syncCreateForm();          // ne pas écraser ce que l'utilisateur vient de saisir
  if(!S.cLaunchDate || S.cLaunchDate<today){        // vide, ou date restée d'un jour passé
    S.cLaunchDate=today;
    if(S.view==="create") render();
  }
}
const esc = s => String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function badge(txt,tone,ic){ return '<span class="badge'+(tone?(' b-'+tone):'')+'">'+(ic?icon(ic,12):'')+esc(txt)+'</span>'; }
function statusCell(sim){
  const st = STATUS_SIM[sim.status] || STATUS_SIM.brouillon;
  const trans = STATUS_TRANSITIONS[sim.status] || STATUS_TRANSITIONS.brouillon;
  let h='<div class="rel"><button class="simstatus sstat-btn" data-act="status-toggle" data-id="'+esc(sim.id)+'" title="Changer le statut">';
  h+='<span class="sstat '+st.cls+'">'+st.letter+'</span>';
  h+='<span class="k">'+st.label+icon("ChevronDown",11)+'</span></button>';
  if(S.statusMenu===sim.id){
    h+='<div class="overlay" data-act="status-close"></div><div class="menu status-menu">';
    h+='<div class="mhd">Changer le statut</div>';
    trans.forEach(function(t){ h+='<button data-act="status-set" data-id="'+esc(sim.id)+'" data-to="'+t.to+'">'+icon(t.icon,14)+esc(t.label)+'</button>'; });
    h+='</div>';
  }
  return h+'</div>';
}
function divBadges(divs,tone,ic){
  const list = divs||[];
  const isAll = list.length>0 && DIVISION_CODES.every(c=>list.includes(c));
  return isAll ? badge("ALL",tone,ic) : list.map(d=>badge(d,tone,ic)).join('');
}

/* Progression de la simulation suivie (affichée sur la liste et sur le formulaire). */
function runNote(){
  if(!(S.running && S.runMsg)) return '';
  const who = S.runName ? '« '+esc(S.runName)+' » : ' : '';
  return '<div class="note">'+icon("Activity",12,"spin")+who+esc(S.runMsg)+'</div>';
}

/* Nom d'un scénario dans la liste : texte + crayon, ou champ de saisie pendant le renommage. */
function nameCell(s){
  const star = s.retained?icon("Star",14,"txt-emerald"):"";
  const r = S.rename;
  if(!r || r.id!==s.id){
    return '<div class="name">'+star+'<span>'+esc(s.name)+'</span><button type="button" class="iconbtn rename-btn" data-act="rename-start" data-id="'+esc(s.id)+'" title="Renommer" aria-label="Renommer le scénario">'+icon("Pencil",13)+'</button></div>';
  }
  const off = r.busy?' disabled':'';
  return '<div class="name">'+star
    +'<input type="text" id="rename-input" class="rename-input" value="'+esc(r.value)+'" maxlength="200" aria-label="Nom du scénario"'+off+'/>'
    +'<button type="button" class="iconbtn" data-act="rename-save" title="Enregistrer (Entrée)" aria-label="Enregistrer"'+off+'>'+(r.busy?icon("Activity",15,"spin"):icon("Check",15))+'</button>'
    +'<button type="button" class="iconbtn" data-act="rename-cancel" title="Annuler (Échap)" aria-label="Annuler"'+off+'>'+icon("X",15)+'</button></div>';
}

function viewList(){
  const groups={};
  SIMS.forEach(s=>{ if(S.filter==="retained" && !s.retained) return; (groups[s.cycle]=groups[s.cycle]||[]).push(s); });
  const cks=Object.keys(groups);
  let h='<div class="stack">';
  h+='<div class="row between">';
    h+='<div class="row" style="gap:8px">';
      h+='<div class="seg"><button data-act="set-filter" data-v="all" class="'+(S.filter==="all"?"on":"")+'">'+icon("Filter",13)+'Tous les scénarios</button><button data-act="set-filter" data-v="retained" class="'+(S.filter==="retained"?"on":"")+'">'+icon("Filter",13)+'Scénarios retenus</button></div>';
    h+='</div>';
    h+='<div class="row" style="gap:8px">';
      h+='<button class="btn btn-amber" data-act="new-sim">'+icon("Plus",15)+'Nouvelle simulation</button>';
    h+='</div>';
  h+='</div>';
  h+=runNote();
  cks.forEach(cycle=>{
    const grpAll=groups[cycle];
    // Options : divisions explicitement citées par les scénarios du cycle ;
    // si tous sont « ALL », on propose la liste complète.
    let divsInCycle = grpAll.reduce((a,s)=>{ if(!s.allDivs) (s.divisions||[]).forEach(d=>{if(a.indexOf(d)<0)a.push(d);}); return a; },[]);
    if(!divsInCycle.length) divsInCycle = DIVISION_CODES.slice();
    divsInCycle.sort();
    // Valeur mémorisée obsolète (division disparue après rechargement) -> retour à « Toutes »
    const storedDiv = S.cycleDiv[cycle];
    const cycleDiv = (storedDiv && divsInCycle.includes(storedDiv)) ? storedDiv : "all";
    if(cycleDiv!==storedDiv) delete S.cycleDiv[cycle];
    // Un scénario « ALL » couvre toutes les divisions : il reste visible quel que soit le filtre
    const grp = grpAll.filter(s=> cycleDiv==="all" || s.allDivs || (s.divisions||[]).includes(cycleDiv));
    const open = S.openCycles[cycle]===false ? false : true;
    const ret=grp.filter(s=>s.retained);
    let divOpts='<option value="all"'+(cycleDiv==="all"?" selected":"")+'>Toutes les divisions</option>'+divsInCycle.map(d=>'<option value="'+esc(d)+'"'+(cycleDiv===d?" selected":"")+'>'+esc(d)+'</option>').join("");
    h+='<div class="card">';
    h+='<div class="grp-h">';
      h+='<button class="grp-h-btn" data-act="toggle-cycle" data-cycle="'+esc(cycle)+'">'+icon(open?"ChevronDown":"ChevronRight",16,"chev")+icon("CalendarDays",16,"txt-amber")+'<span class="cyctitle" style="font-weight:600;color:var(--title)">'+esc(cycle)+'</span>'+badge(grp.length+" scénario"+(grp.length>1?"s":""))+'</button>';
      h+='<div class="grp-h-right">';
        h+='<div class="divsel"'+(cycleDiv!=="all"?' style="border-color:rgba(167,139,250,.7)"':'')+'>'+icon("Building2",14,"txt-sky")+'<select data-act="cycle-division" data-cycle="'+esc(cycle)+'">'+divOpts+'</select></div>';
        h+=(ret.length?badge(ret.length+" retenu"+(ret.length>1?"s":""),"emerald","Star"):badge("Aucun scénario retenu","amber","AlertTriangle"));
      h+='</div>';
    h+='</div>';
    if(open){
      h+='<div>';
      if(grp.length===0) h+='<div style="padding:14px 16px;border-top:1px solid var(--line);color:var(--muted);font-size:13px">Aucun scénario pour cette division dans ce cycle.</div>';
      grp.forEach(s=>{
        const cm=capMeta(s.capacityMode);
        h+='<div class="rowline'+(s.retained?" ret":"")+(s.status==="archive"?" archived":"")+'">';
        h+='<div class="linkbtn">';
          h+=nameCell(s);
          h+='<div class="badges">'+divBadges(s.divisions,"violet","Building2")+badge(cm.label,cm.tone,cm.ic)+badge(s.positioning==="auplustot"?"Au plus tôt":"Au plus tard",null,"Clock")+'</div>';
        h+='</div>';
        const hasXl = EXCEL_IDS===null ? true : EXCEL_IDS.has(s.id);
        const dlBusy = !!EXCEL_DOWNLOADING[s.id];
        h+='<button class="iconbtn" data-act="download-excel" data-id="'+esc(s.id)+'" '+((hasXl&&!dlBusy)?'':'disabled ')
          +'title="'+(hasXl?"Télécharger le fichier Excel":"Aucun fichier Excel pour cette simulation")+'"'
          +(hasXl?'':' style="opacity:.35;cursor:not-allowed"')+'>'
          +(dlBusy?icon("Activity",16,"spin"):icon("Download",16))+'</button>';
        h+=statusCell(s);
        h+='<div class="rel"><button class="iconbtn" data-act="menu-toggle" data-id="'+esc(s.id)+'">'+icon("Settings2",16)+'</button>';
        if(S.menu===s.id){
          h+='<div class="overlay" data-act="menu-close"></div><div class="menu">';
          h+='<button data-act="retain" data-id="'+esc(s.id)+'" '+(s.retained?"disabled":"")+'>'+icon("Star",14)+(s.retained?"Déjà retenu":"Retenir ce scénario")+'</button>';
          h+='<button class="red" data-act="delete" data-id="'+esc(s.id)+'">'+icon("Trash2",14)+'Supprimer</button>';
          h+='</div>';
        }
        h+='</div></div>';
      });
      h+='</div>';
    }
    h+='</div>';
  });
  if(cks.length===0) h+='<div class="empty">Aucun scénario pour ce filtre.</div>';
  h+='</div>';
  return h;
}

function section(key,title,ic,body,hint){
  const open=S.cSections[key]!==false;
  return '<div class="card"><button class="card-h" data-act="c-section" data-sec="'+key+'"><div class="head">'+icon(ic,16)+esc(title)+'</div>'+icon(open?"ChevronDown":"ChevronRight",16,"chev")+'</button>'+(open?('<div class="card-b">'+(hint?'<p class="hint">'+icon("Info",12)+esc(hint)+'</p>':'')+body+'</div>'):'')+'</div>';
}
function arretsRows(){
  const rows = (S.cArrets && S.cArrets.length) ? S.cArrets : [{deb:"",fin:""}];
  return rows.map((a,i)=>'<div class="arret-row'+((S.cBadArrets||[]).indexOf(i)>-1?' bad':'')+'" data-idx="'+i+'">'
    +'<div class="datewrap"><span class="dl">Début</span><input type="date" class="arret-deb" value="'+esc(a.deb||'')+'" aria-label="Date de début"/></div>'
    +'<span class="arrow">'+icon("ArrowRight",16)+'</span>'
    +'<div class="datewrap"><span class="dl">Fin</span><input type="date" class="arret-fin" value="'+esc(a.fin||'')+'" aria-label="Date de fin"/></div>'
    +'<button type="button" class="iconbtn" data-act="arret-remove" data-idx="'+i+'" title="Supprimer cette période">'+icon("Trash2",14)+'</button>'
    +'</div>').join("");
}

function viewCreate(){
  let h='<div class="stack">';
  h+='<button class="link" data-act="back">'+icon("ArrowLeft",15)+'Retour à la liste</button>';

  /* 1. Identification */
  let ident='<div class="grid2form">';
  ident+='<label class="fld"><span class="lbl">Nom du scénario</span><input type="text" id="c-name" value="'+esc(S.cName)+'" maxlength="200" style="width:100%"/></label>';
  ident+='<label class="fld"><span class="lbl">Utilisateur</span><input type="text" id="c-user" value="'+esc(S.cUser)+'" readonly title="Compte Microsoft connecté : enregistré comme auteur de la simulation" style="width:100%"/></label>';
  ident+='<label class="fld"><span class="lbl">Date de lancement</span><input type="date" id="c-launch-date" value="'+esc(S.cLaunchDate)+'" style="width:100%" aria-label="Date de lancement"/></label>';
  ident+='</div>';
  h+=section("ident","Identification","ClipboardList",ident);

  /* 2. Mode de capacité */
  const capHint={
    finie:"Capacité finie : la charge est plafonnée par la capacité disponible ; les surcharges génèrent des ruptures et des reports.",
    infinie:"Capacité infinie : aucune limite de capacité ; référence pour mesurer le besoin brut.",
    matiere:"Mode matière : la capacité est contrainte par la disponibilité des matières premières et composants. Les manques matière induisent des ruptures et des reports."
  }[S.cCap] || "";
  let cap='<div class="seg big">';
  cap+='<button data-act="c-cap" data-v="finie" class="'+(S.cCap==="finie"?"on":"")+'">'+icon("Cpu",14)+'Finie</button>';
  cap+='<button data-act="c-cap" data-v="infinie" class="'+(S.cCap==="infinie"?"on":"")+'">'+icon("Zap",14)+'Infinie</button>';
  cap+='<button data-act="c-cap" data-v="matiere" class="'+(S.cCap==="matiere"?"on":"")+'">'+icon("Boxes",14)+'Matière</button>';
  cap+='</div>';
  h+=section("cap","Mode de capacité","Gauge",cap,capHint);

  /* 3. Divisions */
  let divisions='<div class="lbl">Divisions</div><div class="divchips">';
  DIVISION_CODES.forEach(code=>{
    const on = S.cDivisions.indexOf(code)>-1;
    divisions+='<button type="button" class="divchip'+(on?" on":"")+'" data-act="c-div-toggle" data-code="'+code+'">'+esc(code)+'</button>';
  });
  divisions+='</div>';
  divisions+='<div class="divchips-tools"><button type="button" class="linkbtn-sm" data-act="c-div-all">'+icon("CheckCircle2",12)+' Tout sélectionner</button><button type="button" class="linkbtn-sm" data-act="c-div-none">'+icon("CircleSlash",12)+' Tout désélectionner</button><span style="margin-left:auto;font-size:12px;color:var(--muted)">'+S.cDivisions.length+' / '+DIVISION_CODES.length+' sélectionnée'+(S.cDivisions.length>1?'s':'')+'</span></div>';
  if(!S.cDivisions.length) divisions+='<div class="note" style="margin-top:8px;color:var(--redT)">'+icon("AlertTriangle",12)+' Au moins une division est requise.</div>';
  h+=section("ident2","Divisions","Building2",divisions,"Sélectionnez une ou plusieurs divisions.");

  /* 4. Arrêts (uniquement si capacité = Infinie) */
  if(S.cCap === "infinie"){
    let arrets='<div id="c-arrets-list">'+arretsRows()+'</div>';
    arrets+='<button type="button" class="btn btn-ghost" data-act="arret-add">'+icon("Plus",14)+'Ajouter une période</button>';
    h+=section("arrets","Arrêts de production","CircleSlash",arrets,"Chaque ligne définit une période d'arrêt (début → fin). Cliquez sur le champ ou sur l'icône calendrier pour choisir une date.");
  }

  /* 5. Horizon — Horizon matière uniquement si capacité = Matière */
  let horizon='<div class="grid3form">';
  horizon+='<label class="fld"><span class="lbl">Horizon de regroupement (semaines)</span><input type="number" id="c-horizon-regroup" value="'+S.cHorizonRegroup+'" min="1" class="mono" style="width:100%"/></label>';
  if(S.cCap === "matiere"){
    horizon+='<label class="fld"><span class="lbl">Horizon matière critique (jours)</span><input type="number" id="c-hormat" value="'+S.cHorMat+'" min="0" class="mono" style="width:100%"/></label>';
  }
  horizon+='<label class="fld"><span class="lbl">Avance / Retard (jours)</span><input type="number" id="c-advret" value="'+S.cAdvRet+'" min="0" class="mono" style="width:100%"/></label>';
  horizon+='<label class="fld"><span class="lbl">Écart maximal entre opérations (heures)</span><input type="number" id="c-maxgap" value="'+S.cMaxGap+'" min="0" class="mono" style="width:100%"/></label>';
  horizon+='<label class="fld"><span class="lbl">Début de l\'horizon</span><input type="date" id="c-hordeb"'+(S.cBadHorizon?' class="bad"':'')+' value="'+esc(S.cHorDeb)+'" style="width:100%" aria-label="Début de l\'horizon"/></label>';
  horizon+='<label class="fld"><span class="lbl">Fin de l\'horizon</span><input type="date" id="c-horfin"'+(S.cBadHorizon?' class="bad"':'')+' value="'+esc(S.cHorFin)+'" style="width:100%" aria-label="Fin de l\'horizon"/></label>';
  horizon+='</div>';
  h+=section("horizon","Horizon & Paramètres de planification","CalendarDays",horizon,"Fenêtre de consolidation des besoins et bornes temporelles du moteur de planification.");

  /* 6. Positionnement */
  const posLocked=S.cCap==="matiere";
  const effPos=posLocked?"auplustot":S.cPos;
  const posHint=posLocked?"Mode matière : le positionnement est imposé « Au plus tôt » par le moteur et ne peut pas être modifié.":S.cPos==="auplustot"?"Au plus tôt : les ordres sont jalonnés dès que possible à partir de la date de début, maximisant l'avance.":"Au plus tard : les ordres sont jalonnés au plus près de la date de besoin, minimisant les en-cours et le stock.";
  let pos='<div class="seg big"><button data-act="c-pos" data-v="auplustot" '+(posLocked?'disabled ':'')+'class="'+(effPos==="auplustot"?"on":"")+'">'+icon("TrendingUp",14)+'Au plus tôt</button><button data-act="c-pos" data-v="auplustard" '+(posLocked?'disabled ':'')+'class="'+(effPos==="auplustard"?"on":"")+'">'+icon("Clock",14)+'Au plus tard</button></div>';
  h+=section("pos","Règle de positionnement de la charge","Sliders",pos,posHint);

  /* 7. Vérifications (stock + écarts opérations) */
  const verifOpts = v => ['AUTO','ACTIVE','INACTIVE'].map(o=>'<option'+(v===o?" selected":"")+'>'+o+'</option>').join("");
  let verif='<div class="grid2form">';
  verif+='<label class="fld"><span class="lbl">Vérification du stock</span><select id="c-verif-stock" style="width:100%">'+verifOpts(S.cVerifStock)+'</select></label>';
  verif+='<label class="fld"><span class="lbl">Vérification des écarts opérations</span><select id="c-verif-ecart" style="width:100%">'+verifOpts(S.cVerifEcart)+'</select></label>';
  verif+='</div>';
  h+=section("verif","Vérifications","ListChecks",verif,"AUTO : comportement par défaut du moteur. ACTIVE / INACTIVE force l'activation ou la désactivation de chaque contrôle.");

  /* 8. Logs — SECTION SUPPRIMÉE */

  if(S.cErrors && S.cErrors.length) h+='<div class="note note-err" role="alert">'+icon("AlertTriangle",12)+'<div>'+S.cErrors.map(esc).join('<br>')+'</div></div>';
  h+=runNote();
  h+='<div class="foot"><button class="btn btn-ghost" data-act="back">Annuler</button><button class="btn btn-amber" data-act="launch" '+(S.running?"disabled":"")+'>'+(S.running?(icon("Activity",16,"spin")+"Calcul en cours…"):(icon("Play",16)+"Lancer la simulation"))+'</button></div>';
  h+='</div>';
  return h;
}

function fmtDateFr(s){ return String(s).split("-").reverse().join("/"); }
/* Cohérence des dates. Les <input type="date"> donnent AAAA-MM-JJ : la comparaison de chaînes suffit.
   Les arrêts ne sont contrôlés (et envoyés) qu'en capacité Infinie : c'est le seul cas où la section est visible. */
function validateDates(){
  const errors=[]; let badArrets=[]; let badHorizon=false;
  if(!!S.cHorDeb !== !!S.cHorFin){                 // le notebook ignore le filtre si une seule borne est donnée
    errors.push("Horizon : renseignez la date de début ET la date de fin, ou laissez les deux vides (avec une seule date, le filtre est ignoré).");
    badHorizon=true;
  } else if(S.cHorDeb && S.cHorFin && S.cHorFin<S.cHorDeb){   // bornes incluses côté notebook : un horizon d'un jour est valide
    errors.push("Horizon : la date de fin ("+fmtDateFr(S.cHorFin)+") ne peut pas être antérieure à la date de début ("+fmtDateFr(S.cHorDeb)+").");
    badHorizon=true;
  }
  if(S.cCap==="infinie"){
    const rows=[];
    (S.cArrets||[]).forEach(function(a,i){
      const deb=a.deb||"", fin=a.fin||"";
      if(!deb && !fin) return;                       // ligne vide : ignorée
      if(!deb || !fin){
        errors.push("Arrêt de production incomplet : "+(deb?("début le "+fmtDateFr(deb)+", date de fin manquante"):("fin le "+fmtDateFr(fin)+", date de début manquante"))+".");
        badArrets.push(i); return;
      }
      if(fin<deb){
        errors.push("Arrêt du "+fmtDateFr(deb)+" au "+fmtDateFr(fin)+" : la date de fin précède la date de début.");
        badArrets.push(i); return;
      }
      rows.push({i:i,deb:deb,fin:fin});
    });
    rows.sort(function(a,b){ return a.deb<b.deb?-1:(a.deb>b.deb?1:0); });
    let cur=null;
    rows.forEach(function(r){
      if(cur && r.deb<=cur.fin){                     // bornes incluses : finir le 12 et commencer le 12 = chevauchement
        errors.push("Les arrêts du "+fmtDateFr(cur.deb)+" au "+fmtDateFr(cur.fin)+" et du "+fmtDateFr(r.deb)+" au "+fmtDateFr(r.fin)+" se chevauchent.");
        badArrets.push(cur.i, r.i);
        if(r.fin>cur.fin) cur=r;
      } else cur=r;
    });
    badArrets=badArrets.filter(function(v,k,a){ return a.indexOf(v)===k; });
  }
  return {errors:errors, badArrets:badArrets, badHorizon:badHorizon};
}
function applyDateValidation(){
  const r=validateDates();
  S.cErrors=r.errors; S.cBadArrets=r.badArrets; S.cBadHorizon=r.badHorizon;
  return r.errors.length===0;
}
function syncCreateForm(){
  if(S.view!=="create") return;
  const gv = id => { const el=document.getElementById(id); return el?el.value:null; };
  const v = gv("c-name"); if(v!==null) S.cName=v;
  const ld = gv("c-launch-date"); if(ld!==null) S.cLaunchDate=ld;
  const hr = gv("c-horizon-regroup"); if(hr!==null) S.cHorizonRegroup=+hr||1;
  const hm = gv("c-hormat"); if(hm!==null) S.cHorMat=+hm||0;
  const ar = gv("c-advret"); if(ar!==null) S.cAdvRet=+ar||0;
  const mg = gv("c-maxgap"); if(mg!==null) S.cMaxGap=+mg||0;
  const hd = gv("c-hordeb"); if(hd!==null) S.cHorDeb=hd;
  const hf = gv("c-horfin"); if(hf!==null) S.cHorFin=hf;
  const vs = gv("c-verif-stock"); if(vs!==null) S.cVerifStock=vs;
  const ve = gv("c-verif-ecart"); if(ve!==null) S.cVerifEcart=ve;
  const arretRows = document.querySelectorAll("#c-arrets-list .arret-row");
  if(arretRows.length){
    const arrets=[];
    arretRows.forEach(row=>{
      const deb=row.querySelector(".arret-deb").value;
      const fin=row.querySelector(".arret-fin").value;
      arrets.push({deb:deb, fin:fin});
    });
    S.cArrets=arrets;
  }
}

function showToast(msg,ic,tone,ms){
  const t=document.getElementById("toast");
  t.innerHTML=icon(ic||"CheckCircle2",15,"txt-"+(tone||"emerald"))+"<span>"+esc(msg)+"</span>";
  t.classList.add("show");
  clearTimeout(window.__toastT);
  window.__toastT=setTimeout(function(){t.classList.remove("show");},ms||2200);
}
async function downloadExcel(id){
  if(EXCEL_DOWNLOADING[id]) return;
  EXCEL_DOWNLOADING[id]=true; render();
  try{
    const resp = await api("/api/simulations/"+encodeURIComponent(id)+"/excel");
    if(!resp.ok){
      let msg="Téléchargement impossible.";
      try{ const d=await resp.json(); msg=d.message||msg; }catch(e){}
      if(resp.status===404 && EXCEL_IDS) EXCEL_IDS.delete(id);
      throw new Error(msg);
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "simulation_"+id+".xlsx";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
    showToast("Excel téléchargé : simulation_"+id+".xlsx","Check");
  }catch(err){
    showToast(err.message,"AlertTriangle","red");
  }finally{
    delete EXCEL_DOWNLOADING[id]; render();
  }
}
async function setStatus(id,to){
  const before = (SIMS.find(s=>s.id===id)||{}).status;
  SIMS=SIMS.map(s=>s.id===id?Object.assign({},s,{status:to}):s);   // mise à jour optimiste
  render();
  try{
    const resp = await api("/api/simulations/"+encodeURIComponent(id)+"/status",{
      method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({status:to})
    });
    const data = await resp.json();
    if(!resp.ok || !data.success) throw new Error(data.message || "Échec de l'enregistrement du statut.");
    showToast("Statut mis à jour : "+((STATUS_SIM[to]||{}).label||to),"CheckCircle2");
  }catch(err){
    SIMS=SIMS.map(s=>s.id===id?Object.assign({},s,{status:before}):s);   // retour arrière
    showToast(err.message,"AlertTriangle","red");
    render();
  }
}
async function deleteSimulation(){
  const p=S.pendingDelete; if(!p || p.busy) return;
  const id=p.id;
  p.busy=true; render();
  try{
    const resp = await api("/api/simulations/"+encodeURIComponent(id),{method:"DELETE"});
    const data = await resp.json();
    if(!resp.ok || !data.success) throw new Error(data.message || "Échec de la suppression.");
    SIMS=SIMS.filter(s=>s.id!==id);
    if(EXCEL_IDS) EXCEL_IDS.delete(id);
    S.pendingDelete=null; render();
    if(data.warnings && data.warnings.length){
      console.warn("Suppression "+id, data.report);
      showToast("Simulation supprimée : "+id+" — à vérifier : "+data.warnings.join(" ; "),"AlertTriangle","red",7000);
    } else {
      showToast("Simulation supprimée : "+id,"Trash2");
    }
  }catch(err){
    S.pendingDelete=null; render();
    showToast(err.message,"AlertTriangle","red");
  }
}
function modalHtml(){
  const d=S.pendingDelete;
  if(d){
    const sim=SIMS.find(s=>s.id===d.id)||{};
    const extra=(sim.status==="valide"||sim.retained)
      ? '<p style="color:var(--redT);margin-top:-8px">'+icon("AlertTriangle",13)+' Ce scénario est '+(sim.retained?'retenu':'validé')+'.</p>' : '';
    return '<div class="modal-overlay" data-act="delete-cancel"><div class="modal" data-act="noop">'
      +'<h3>'+icon("AlertTriangle",17,"txt-red")+'Supprimer la simulation ?</h3>'
      +'<p>Êtes-vous sûr de vouloir supprimer <b>'+esc(sim.name||d.id)+'</b> ('+esc(d.id)+') ?<br>'
      +'Cette action est <b>définitive</b> : la simulation sera supprimée de toutes les tables (Simulation, résultats S_*, échecs) ainsi que son fichier Excel.</p>'
      +extra
      +'<div class="actions"><button class="btn btn-ghost" data-act="delete-cancel"'+(d.busy?' disabled':'')+'>Annuler</button>'
      +'<button class="btn btn-red" data-act="delete-ok"'+(d.busy?' disabled':'')+'>'
      +(d.busy?icon("Activity",14,"spin")+'Suppression…':icon("Trash2",14)+'Oui, supprimer')+'</button></div></div></div>';
  }
  const p=S.pendingStatus; if(!p) return "";
  return '<div class="modal-overlay" data-act="confirm-cancel"><div class="modal" data-act="noop">'
    +'<h3>'+icon("AlertTriangle",17,"txt-amber")+'Confirmer le changement</h3>'
    +'<p>'+esc(p.msg)+'</p>'
    +'<div class="actions"><button class="btn btn-ghost" data-act="confirm-cancel">Annuler</button>'
    +'<button class="btn btn-amber" data-act="confirm-ok">Confirmer</button></div></div></div>';
}

async function saveName(){
  const r=S.rename; if(!r || r.busy) return;
  const sim=SIMS.find(s=>s.id===r.id);
  const name=r.value.trim();
  if(!sim || name===sim.name){ S.rename=null; render(); return; }   // rien à enregistrer
  if(!name){ showToast("Le nom du scénario est obligatoire.","AlertTriangle","red"); return; }
  r.busy=true; render();
  try{
    const resp = await api("/api/simulations/"+encodeURIComponent(r.id)+"/name",{
      method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({name:name})
    });
    const data = await resp.json();
    if(!resp.ok || !data.success) throw new Error(data.message || "Échec du renommage.");
    SIMS=SIMS.map(s=>s.id===r.id?Object.assign({},s,{name:data.name}):s);
    S.rename=null; render();
    showToast("Scénario renommé","CheckCircle2");
  }catch(err){
    r.busy=false; r.focus=true; render();      // la saisie est conservée pour réessayer
    showToast(err.message,"AlertTriangle","red");
  }
}

function render(){
  syncCreateForm();
  // La page est reconstruite à chaque rendu (ex. suivi d'un calcul) : on garde le curseur dans le champ de renommage
  const old=document.getElementById("rename-input");
  const caret=(old && document.activeElement===old) ? [old.selectionStart,old.selectionEnd] : null;
  document.getElementById("scount").innerHTML=icon("ListChecks",13)+" "+(SIMS_LOADING?"Chargement depuis Fabric…":SIMS.length+" scénarios");
  const app=document.getElementById("app");
  if(S.view==="list") app.innerHTML=viewList();
  else if(S.view==="create") app.innerHTML=viewCreate();
  document.getElementById("modal-root").innerHTML=modalHtml();
  const input=S.rename && document.getElementById("rename-input");
  if(input && !input.disabled && (S.rename.focus || caret)){
    input.focus({preventScroll:true});
    if(S.rename.focus) input.select(); else input.setSelectionRange(caret[0],caret[1]);
    S.rename.focus=false;
  }
  if(S._lastRenderedView !== S.view){
    window.scrollTo(0,0);
    S._lastRenderedView = S.view;
  }
}

function retain(id){
  const t=SIMS.find(s=>s.id===id);
  SIMS=SIMS.map(s=>(s.cycle===t.cycle && sameDivSet(s.divisions,t.divisions))?Object.assign({},s,{retained:s.id===id}):s);
}
/* Paramètres envoyés au notebook Fabric, construits à partir du formulaire (état S). */
function buildLaunchParameters(){
  // Le notebook applique SIM_ARRETS dans tous les modes : on n'envoie donc que les arrêts visibles à l'écran
  // (capacité Infinie), pour qu'une ancienne saisie masquée n'influence pas une simulation Finie/Matière.
  const arrets = S.cCap === "infinie"
    ? (S.cArrets || []).filter(a => a.deb && a.fin).map(a => [a.deb, a.fin])
    : [];

  return {
    CAPACITE_MODE: {
      finie: "Finie",
      infinie: "Infinie",
      matiere: "Matiere"
    }[S.cCap],

    MODE_PLANIF: S.cCap === "matiere"
      ? "Plutot"
      : (S.cPos === "auplustot" ? "Plutot" : "Plutard"),

    SIM_DESC: (S.cName || "").trim() || "Nouveau scénario",
    SIM_USER: S.cUser,                 /* indicatif : le serveur enregistre toujours le compte connecté */
    SIM_DIVISIONS: S.cDivisions.length === DIVISION_CODES.length
      ? "ALL"
      : S.cDivisions.join(","),
    SIM_LAUNCH_DATE: S.cLaunchDate || "",
    SIM_ARRETS_JSON: JSON.stringify(arrets),

    VERIF_STOCK: S.cVerifStock || "AUTO",
    VERIF_ECART_OPS: S.cVerifEcart || "AUTO",
    VERIF_FENETRE: "AUTO",

    HORIZON_MP_CRITIQUE_JOURS: Number(S.cHorMat || 30),
    HORIZON_H_DAYS: (Number(S.cHorizonRegroup) || 4) * 7,   // fenêtre de regroupement du notebook (jours)
    ADVANCE_RETREAT_DAYS: Number(S.cAdvRet || 21),
    MAX_GAP_BETWEEN_OPS_HOURS: Number(S.cMaxGap || 336),

    HORIZON_DEB: S.cHorDeb || "",
    HORIZON_FIN: S.cHorFin || "",

    LOG_LEVEL: "detailed",
    LOG_FILTER: "all"
  };
}

async function launch(){
  syncCreateForm();

  if(!S.cDivisions.length){
    showToast("Sélectionnez au moins une division","AlertTriangle","red");
    return;
  }

  if(!applyDateValidation()){
    render();
    showToast(S.cErrors.length>1 ? (S.cErrors.length+" erreurs de dates : voir le formulaire.") : S.cErrors[0], "AlertTriangle", "red", 5000);
    return;
  }

  const parameters = buildLaunchParameters();

  S.running = true;
  render();

  try {
    const response = await api("/api/run-simulation", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify(parameters)
    });

    const result = await response.json();

    if (!response.ok || !result.success) {
      throw new Error(result.message || "Erreur lors du lancement");
    }

    showToast("Simulation envoyée à Fabric !", "Play");

    const run = { jobId: result.job_id, startedAt: Date.now(), name: parameters.SIM_DESC };
    saveRun(run);
    await trackJob(run);

  } catch (error) {
    showToast(error.message, "AlertTriangle", "red");
  } finally {
    S.running = false;
    S.runMsg = null;
    S.runName = null;
    render();
  }
}

/* Le job en cours est mémorisé dans sessionStorage (propre à l'onglet) : si la page est rechargée,
   le suivi reprend au lieu d'être perdu. Le calcul, lui, continue dans Fabric dans tous les cas. */
const RUN_KEY = "capasim-run";
function saveRun(run){ try{ sessionStorage.setItem(RUN_KEY, JSON.stringify(run)); }catch(e){} }
function clearRun(){ try{ sessionStorage.removeItem(RUN_KEY); }catch(e){} }
function storedRun(){
  try{
    const run = JSON.parse(sessionStorage.getItem(RUN_KEY) || "null");
    return (run && typeof run.jobId === "string" && typeof run.startedAt === "number") ? run : null;
  }catch(e){ return null; }
}

async function resumeRun(){
  const run = storedRun();
  if (!run) return;
  S.running = true;
  S.runName = run.name || null;
  S.runMsg = "Reprise du suivi de la simulation…";
  render();
  try {
    await trackJob(run);
  } catch (error) {
    showToast(error.message, "AlertTriangle", "red");
  } finally {
    S.running = false;
    S.runMsg = null;
    S.runName = null;
    render();
  }
}

/* Interroge Fabric toutes les 10 s jusqu'à la fin du job. Lève une erreur si le job échoue. */
async function trackJob(run){
  const jobId = run.jobId;
  const startedAt = run.startedAt;
  const TERMINAL = ["Completed", "Failed", "Cancelled", "Deduped"];
  const MAX_WAIT_MS = 45 * 60 * 1000;
  const fmt = ms => { const t = Math.floor(ms / 1000); return Math.floor(t / 60) + ":" + String(t % 60).padStart(2, "0"); };
  const asText = m => (m && typeof m === "object") ? JSON.stringify(m) : m;

  let status = "NotStarted";
  let statusResult = {};
  let errors = 0;
  let timedOut = false;

  S.runName = run.name || null;
  if (!S.runMsg) S.runMsg = "Envoi à Fabric, en attente du démarrage…";
  render();

  try {
    while (!TERMINAL.includes(status)) {
      await new Promise(resolve => setTimeout(resolve, 10000));
      const elapsed = Date.now() - startedAt;

      if (elapsed > MAX_WAIT_MS) { timedOut = true; break; }

      try {
        const statusResponse = await api(`/api/job-status/${jobId}`);
        statusResult = await statusResponse.json();
        if (!statusResponse.ok || !statusResult.success) {
          throw new Error(asText(statusResult.message) || "Impossible de vérifier le statut.");
        }
        errors = 0;
      } catch (e) {
        // tolère 2 erreurs passagères (réseau, limite de requêtes) avant d'abandonner
        if (++errors >= 3) throw e;
        S.runMsg = "Connexion à Fabric instable, nouvelle tentative… (" + fmt(elapsed) + ")";
        render();
        continue;
      }

      status = statusResult.status;

      if (status === "NotStarted") {
        S.runMsg = elapsed < 120000
          ? "En attente de Fabric… (" + fmt(elapsed) + ")"
          : "Toujours en file d'attente chez Fabric (" + fmt(elapsed) + ") : la session Spark ou la capacité est peut-être saturée (limite de sessions atteinte). Vérifie le Monitor hub dans Fabric.";
      } else if (!TERMINAL.includes(status)) {
        S.runMsg = "Calcul en cours dans Fabric… (" + fmt(elapsed) + ")";
      }
      render();
    }

    if (timedOut) {
      showToast("Le suivi s'arrête après 45 min. Le calcul peut continuer dans Fabric : recharge la liste plus tard.", "AlertTriangle", "red");
      await loadSims();
    } else if (status === "Completed") {
      await loadSims();
      showToast("Simulation terminée et scénario ajouté !", "Check");
    } else if (status === "Failed") {
      const reason = asText((statusResult.result && statusResult.result.failureReason && statusResult.result.failureReason.message) || "");
      throw new Error("La simulation a échoué dans Fabric." + (reason ? " " + reason : ""));
    } else if (status === "Cancelled") {
      throw new Error("La simulation a été annulée dans Fabric.");
    } else if (status === "Deduped") {
      throw new Error("Fabric a ignoré ce lancement : une exécution identique est déjà en cours.");
    }

    S.view = "list";
  } finally {
    clearRun();          // terminé, échoué ou abandonné : rien à reprendre au prochain chargement
  }
}



document.addEventListener("click",function(e){
  const el=e.target.closest("[data-act]"); if(!el) return;
  const act=el.getAttribute("data-act"), id=el.getAttribute("data-id");
  switch(act){
    case "set-filter": S.filter=el.getAttribute("data-v"); render(); break;
    case "new-sim": S.rename=null; S.view="create"; S.cErrors=[]; S.cBadArrets=[]; S.cBadHorizon=false; render(); prefillLaunchDate(); break;
    case "toggle-cycle": {const c=el.getAttribute("data-cycle"); S.openCycles[c]=(S.openCycles[c]===false)?true:false; render(); break;}
    case "menu-toggle": S.menu=(S.menu===id?null:id); S.statusMenu=null; render(); break;
    case "menu-close": S.menu=null; render(); break;
    case "status-toggle": S.statusMenu=(S.statusMenu===id?null:id); S.menu=null; render(); break;
    case "status-close": S.statusMenu=null; render(); break;
    case "status-set": {
      const to=el.getAttribute("data-to");
      const cur=SIMS.find(s=>s.id===id);
      const t=(STATUS_TRANSITIONS[cur&&cur.status]||[]).find(x=>x.to===to);
      S.statusMenu=null;
      if(t&&t.confirm){ S.pendingStatus={id:id,to:to,msg:t.confirm}; }
      else { setStatus(id,to); }
      render(); break;
    }
    case "confirm-ok": { if(S.pendingStatus){ setStatus(S.pendingStatus.id,S.pendingStatus.to); S.pendingStatus=null; } render(); break; }
    case "confirm-cancel": S.pendingStatus=null; render(); break;
    case "noop": break;
    case "rename-start": {
      const sim=SIMS.find(s=>s.id===id);
      if(!sim || (S.rename && S.rename.busy)) break;
      S.rename={id:id,value:sim.name,busy:false,focus:true}; S.menu=null; S.statusMenu=null; render(); break;
    }
    case "rename-save": saveName(); break;
    case "rename-cancel": S.rename=null; render(); break;
    case "download-excel": downloadExcel(id); break;
    case "retain": retain(id); S.menu=null; render(); break;
    case "delete": S.menu=null; S.pendingDelete={id:id,busy:false}; render(); break;
    case "delete-ok": deleteSimulation(); break;
    case "delete-cancel": if(S.pendingDelete && !S.pendingDelete.busy) S.pendingDelete=null; render(); break;
    case "back": S.view="list"; render(); break;
    case "c-section": {const k=el.getAttribute("data-sec"); S.cSections[k]=(S.cSections[k]===false)?true:false; render(); break;}
    case "c-pos": if(S.cCap==="matiere") break; S.cPos=el.getAttribute("data-v"); render(); break;
    case "c-cap": {
      syncCreateForm();
      S.cCap=el.getAttribute("data-v");
      render(); break;
    }
    case "c-div-toggle": {
      const code=el.getAttribute("data-code");
      const i=S.cDivisions.indexOf(code);
      if(i>-1) S.cDivisions.splice(i,1); else S.cDivisions.push(code);
      render(); break;
    }
    case "c-div-all": S.cDivisions=DIVISION_CODES.slice(); render(); break;
    case "c-div-none": S.cDivisions=[]; render(); break;
    case "arret-add": syncCreateForm(); S.cArrets=(S.cArrets||[]).concat([{deb:"",fin:""}]); render(); break;
    case "arret-remove": {
      syncCreateForm();
      const idx=+el.getAttribute("data-idx");
      if(S.cArrets && S.cArrets.length>idx) S.cArrets.splice(idx,1);
      if(!S.cArrets||!S.cArrets.length) S.cArrets=[{deb:"",fin:""}];
      render(); break;
    }
    case "launch": launch(); break;
  }
});
document.addEventListener("input",function(e){
  if(S.rename && e.target.id==="rename-input") S.rename.value=e.target.value;
});
document.addEventListener("keydown",function(e){
  if(!S.rename || S.rename.busy || e.target.id!=="rename-input" || e.isComposing) return;
  if(e.key==="Enter"){ e.preventDefault(); saveName(); }
  else if(e.key==="Escape"){ S.rename=null; render(); }
});
document.addEventListener("change",function(e){
  if(S.view==="create" && S.cErrors && S.cErrors.length && e.target.matches && e.target.matches('input[type="date"]')){
    syncCreateForm(); applyDateValidation(); render(); return;      // les erreurs disparaissent dès qu'elles sont corrigées
  }
  const el=e.target.closest("[data-act]"); if(!el) return;
  const act=el.getAttribute("data-act");
  if(act==="cycle-division"){
    const c=el.getAttribute("data-cycle"), v=el.value;
    S.cycleDiv[c]=v;
    render();
  }
});

render();
loadSims();
prefillLaunchDate();
prefillUser();
resumeRun();

/* Bascule clair / sombre (le thème initial est posé dans <head>, avant l'affichage) */
(function(){
  var b=document.getElementById("theme-toggle"); if(!b) return;
  b.addEventListener("click",function(){
    var next=document.documentElement.getAttribute("data-theme")==="dark"?"light":"dark";
    document.documentElement.setAttribute("data-theme",next);
    try{localStorage.setItem("capasim-theme",next);}catch(e){}
  });
})();