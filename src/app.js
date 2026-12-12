"use strict";

const modules = JSON.parse(document.getElementById("course-data").textContent);
const VERSION = "5.1";
const PROFILE_VERSION = 6;
const PROFILE_VERSIONS = [1,2,3,4,5,PROFILE_VERSION];
const PRACTICE = 94;
const EXAM = 6;
const PER_LESSON = PRACTICE + EXAM;
const levels = [
    {end:8, name:"Fundamentos", detail:"Lee expresiones y reconoce el comportamiento básico."},
    {end:23, name:"Aplicación", detail:"Sigue el código de la lección con distintas entradas y casos límite."},
    {end:38, name:"Análisis", detail:"Rastrea estados y verifica el efecto de cambios en el código."},
    {end:54, name:"Casos límite", detail:"Diagnostica resultados y excepciones en programas encadenados."},
    {end:64, name:"Laboratorio experto", detail:"Revisa y repara un caso nuevo con varias dependencias."},
    {end:94, name:"Auditoría de código", detail:"Compara implementaciones, verifica reparaciones y diseña pruebas de la operación estudiada."},
    {end:100, name:"Dios extremo", detail:"Audita un caso nuevo en seis retos de código."},
];
const levelOf = rank => levels.find(level => rank <= level.end);
const lessons = modules.flatMap((module, m) => module.lessons.map((lesson, n) =>
    Object.assign(lesson, {id: (m + 1) + "." + (n + 1), module, m, n})));
const lessonById = new Map(lessons.map(lesson => [lesson.id, lesson]));
const questions = new Map(lessons.flatMap(lesson => lesson.questions.map(q =>
    [q.id, Object.assign(q, {lesson, phase:q.rank <= PRACTICE ? "practice" : "exam"})])));
const app = document.getElementById("app");
const KEY = "biopylab.progress.v1";
const DEFAULT_GOAL = 5;
const validGoal = value => Number.isInteger(value) && value >= 1 && value <= 100;
const modes = {practice:"Práctica guiada", exam:"Dios extremo", review:"Repaso de errores"};
const types = {
    output:["Predice la salida", "terminal"], write:["Escribe la salida", "terminal"],
    fill:["Completa el código", "code"], order:["Ordena el código", "layers"],
    debug:["Depura el código", "scan"], patch:["Repara el código", "scan"], choice:["Elige la respuesta", "target"],
};
const navItems = [
    ["ruta","route","Ruta de aprendizaje","Ruta"],
    ["repaso","history","Repasar errores","Repaso"],
    ["progreso","chart","Mi progreso","Progreso"],
    ["referencia","book","Referencia del curso","Referencia"],
];
const paths = {
    dna:'<path d="M5 6c5-1 7 9 14 8M5 10c6 0 7 9 14 8M5 6v4m14 4v4M8 7l-2 5m5-2-2 5m5-2-2 5m5-3-1 3"/>',
    route:'<path d="M4 16h6a3 3 0 0 0 0-6H8a3 3 0 0 1 0-6h8"/><circle cx="18" cy="4" r="2"/><circle cx="4" cy="18" r="2"/><path d="m18 10 2 3-2 3-2-3z"/>',
    history:'<path d="M3 11a9 9 0 1 1 2.4 6.1M3 5v6h6m3-4v5l3 2"/>',
    chart:'<path d="M4 19V5m0 14h16m-12-4v-3m4 3V8m4 7v-5m4 5V6"/>',
    book:'<path d="M4 4h6a3 3 0 0 1 2 1 3 3 0 0 1 2-1h6v15h-6a3 3 0 0 0-2 1 3 3 0 0 0-2-1H4zM12 5v15M7 8h2m6 0h2m-10 4h2m6 0h2"/>',
    code:'<path d="m8 6-6 6 6 6m8-12 6 6-6 6m-2-15-4 18"/>',
    terminal:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m7 9 3 3-3 3m6 0h4"/>',
    box:'<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8 4v5h8V4m-8 9h8m-8 3h4"/>',
    layers:'<path d="m12 4 9 5-9 5-9-5zm-9 9 9 5 9-5M3 17l9 5 9-5"/>',
    branching:'<circle cx="6" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18" cy="7" r="2"/><path d="M6 7v10m0-2c0-6 12 0 12-6"/>',
    cube:'<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9zm-8 4.5 8 4.5 8-4.5M12 12v9"/>',
    scan:'<path d="M3 8V5a2 2 0 0 1 2-2h3m8 0h3a2 2 0 0 1 2 2v3m0 8v3a2 2 0 0 1-2 2h-3m-8 0H5a2 2 0 0 1-2-2v-3M7 12h10"/>',
    file:'<path d="M6 3h8l4 4v14H6zm8 0v5h4M9 12h6m-6 4h6"/>',
    globe:'<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
    database:'<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14a8 3 0 0 0 16 0V5M4 12a8 3 0 0 0 16 0"/>',
    flame:'<path d="M13 3c1 5 5 6 5 11a6 6 0 0 1-12 0c0-3 2-5 4-7 0 3 1 4 2 4 2-2 2-5 1-8z"/><path d="M10 19c-2-3 0-5 2-6 0 2 2 2 2 4 0 2-2 3-4 2z"/>',
    bolt:'<path d="m13 2-8 12h6l-1 8 9-12h-6z"/>',
    target:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    edit:'<path d="m4 20 1-5L16 4l4 4L9 19zm10-14 4 4"/>',
    lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 1 1 8 0v3m-4 4v3"/>',
    check:'<path d="m5 12 5 5L20 7"/>',
    cross:'<path d="m6 6 12 12M18 6 6 18"/>',
    play:'<path d="m8 5 11 7-11 7z" fill="currentColor" stroke="none"/>',
    right:'<path d="M4 12h15m-6-6 6 6-6 6"/>',
    left:'<path d="M20 12H5m6-6-6 6 6 6"/>',
    chevron:'<path d="m9 6 6 6-6 6"/>',
    down:'<path d="m6 9 6 6 6-6"/>',
    medal:'<circle cx="12" cy="9" r="5"/><path d="m8 13-2 8 6-3 6 3-2-8"/>',
    dot:'<circle cx="12" cy="12" r="4" fill="currentColor" stroke="none"/>',
    download:'<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
    upload:'<path d="M12 15V3m-5 5 5-5 5 5M4 16v4h16v-4"/>',
    plus:'<path d="M12 5v14M5 12h14"/>',
    minus:'<path d="M5 12h14"/>',
    moon:'<path d="M20 15a8.6 8.6 0 0 1-11-11 8.7 8.7 0 1 0 11 11z"/>',
    sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4m0-14.2-1.4 1.4M6.3 17.7l-1.4 1.4"/>',
};

function icon(name, cls = "") {
    return `<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[name] || paths.dot}</svg>`;
}

function escapeHtml(value = "") {
    const entities = {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"};
    return String(value).replace(/[&<>"']/g, char => entities[char]);
}

const count = n => Number.isSafeInteger(n) && n > 0 ? Math.min(n, 1000000) : 0;
const practiceQuestions = lesson => lesson.questions.slice(0, PRACTICE);
const examQuestions = lesson => lesson.questions.slice(PRACTICE);
const lessonUrl = lesson => "#leccion/" + lesson.id;
const either = (n, single, multiple) => n === 1 ? single : multiple;

function restoreResults(results, accepts, keepVariants = true) {
    if (!Array.isArray(results)) return [];
    return results.slice(0, 12).filter(r => accepts(r?.id) && (keepVariants || !r.variant)).map(r => ({
        id:r.id, answer:typeof r.answer === "string" ? r.answer.slice(0, 3000) : "",
        correct:r.correct === true, variant:count(r.variant) % 3
    }));
}

function hydrate(source) {
    const state = {version:PROFILE_VERSION, goal:DEFAULT_GOAL, attempts:{}, tests:{}, days:{}, sessions:{}, report:null};
    if (!PROFILE_VERSIONS.includes(source?.version)) return state;
    if (validGoal(source.goal)) state.goal=source.goal;
    for (const id of questions.keys()) {
        const row = source.attempts?.[id];
        if (row && (count(row.right) || count(row.wrong))) {
            state.attempts[id] = {right:count(row.right), wrong:count(row.wrong), pending:row.pending === true && count(row.wrong) > 0};
        }
    }
    for (const lesson of source.version >= 2 ? lessons : []) {
        const test = source.tests?.[lesson.id];
        if (test && count(test.tries)) state.tests[lesson.id] = {tries:count(test.tries), best:Math.min(count(test.best), EXAM)};
    }
    if (source.days && typeof source.days === "object") {
        for (const [day, value] of Object.entries(source.days)) {
            if (/^\d{4}-\d{2}-\d{2}$/.test(day) && count(value)) state.days[day] = count(value);
        }
    }
    const report = source.report;
    if (source.version === PROFILE_VERSION && report &&
        Object.hasOwn(modes,report.mode) && (report.mode === "review" || lessonById.has(report.lessonId))) {
        const total = Math.min(PER_LESSON,count(report.total));
        if (total) state.report = {mode:report.mode, lessonId:report.lessonId, total, score:Math.min(count(report.score),total),
            results:restoreResults(report.results,id => questions.has(id))};
    }
    if (!source.sessions || typeof source.sessions !== "object") return state;
    for (const [key, s] of Object.entries(source.sessions)) {
        const validLesson = lessonById.has(s?.lessonId);
        const validKey = key === "review" && s?.mode === "review" ||
            validLesson && ["practice", "exam"].includes(s.mode) && key === s.mode + "/" + s.lessonId;
        if (!validKey || !Array.isArray(s.queue) || !s.queue.length || s.queue.length > PER_LESSON) continue;
        if (source.version < PROFILE_VERSION && s.mode !== "practice") continue;
        if (source.version < PROFILE_VERSION && s.mode === "practice") {
            const lesson = lessonById.get(s.lessonId);
            const missing = practiceQuestions(lesson).filter(q => !state.attempts[q.id]?.right);
            if (!missing.length) continue;
            const queue = missing.map(q => q.id);
            state.sessions[key] = {
                mode:"practice", lessonId:lesson.id, queue, total:queue.length, results:[],
                answer:"", ordered:[], checked:null, seed:count(s.seed), retries:0, variantStart:0,
            };
            continue;
        }
        const validQuestion = id => questions.has(id) && (key === "review" ||
            questions.get(id).lesson.id === s.lessonId && questions.get(id).phase === s.mode);
        if (!s.queue.every(validQuestion)) continue;
        state.sessions[key] = {
            mode:s.mode, lessonId:validLesson ? s.lessonId : null, queue:[...s.queue],
            results:restoreResults(s.results,validQuestion),
            total:Math.min(PER_LESSON, Math.max(count(s.total), s.queue.length)),
            answer:typeof s.answer === "string" ? s.answer.slice(0, 3000) : "",
            ordered:Array.isArray(s.ordered) ? [...new Set(s.ordered.filter(n =>
                Number.isInteger(n) && n >= 0 && n < (questions.get(s.queue[0]).lines?.length || 0)))] : [],
            checked:typeof s.checked === "boolean" ? s.checked : null,
            seed:count(s.seed),
            retries:count(s.retries),
            variantStart:count(s.variantStart) % 3,
        };
    }
    return state;
}

let storageOk = true;
let profile;
try {
    const stored = localStorage.getItem(KEY);
    profile = hydrate(stored ? JSON.parse(stored) : null);
} catch {
    profile = hydrate(null);
    storageOk = false;
}
let openModules = new Map();
let noticeTimer;
let page = null;

function persist() {
    try {
        localStorage.setItem(KEY, JSON.stringify(profile));
        storageOk = true;
    } catch {
        if (storageOk) notice("El navegador bloqueó el guardado. Puedes descargar una copia desde Mi progreso.");
        storageOk = false;
    }
}

function notice(message) {
    clearTimeout(noticeTimer);
    document.getElementById("notice").textContent = message;
    noticeTimer = setTimeout(() => {document.getElementById("notice").textContent = "";}, 5000);
}

function dateKey(before = 0) {
    const d = new Date();
    d.setDate(d.getDate() - before);
    return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map(x => String(x).padStart(2, "0")).join("-");
}

function streak() {
    let offset = profile.days[dateKey()] ? 0 : 1;
    const start = offset;
    while (profile.days[dateKey(offset)]) offset++;
    return offset - start;
}

function practicesDone(lesson) {
    return practiceQuestions(lesson).filter(q => profile.attempts[q.id]?.right > 0).length;
}

function masteredCount() {
    const index = lessons.findIndex(lesson => practicesDone(lesson) !== PRACTICE || profile.tests[lesson.id]?.best !== EXAM);
    return index === -1 ? lessons.length : index;
}

function canAccess(lesson) {
    return lesson && lessons.indexOf(lesson) <= masteredCount();
}

function currentLesson() {
    return lessons[Math.min(masteredCount(), lessons.length - 1)];
}

function errors() {
    return [...questions.values()].filter(q => canAccess(q.lesson) && profile.attempts[q.id]?.pending);
}

function totals() {
    const rows = Object.values(profile.attempts);
    const good = rows.reduce((a, r) => a + r.right, 0);
    const all = rows.reduce((a, r) => a + r.wrong + r.right, 0);
    const unique = rows.filter(r => r.right).length;
    const done = masteredCount();
    return {good, all, unique, done, xp:unique * 10 + done * 40, percent:Math.round(100 * done / lessons.length)};
}

function randomize(values, seed) {
    const result = values.slice();
    let number = seed || 1;
    for (let i = result.length - 1; i > 0; i--) {
        number = (Math.imul(number, 1664525) + 1013904223) >>> 0;
        const j = number % (i + 1);
        [result[i], result[j]] = [result[j], result[i]];
    }
    return result;
}

function bar(value, total, name) {
    const percent = Math.max(0, Math.min(100, 100 * value / total));
    return `<div class="bar" role="progressbar" aria-label="${escapeHtml(name)}" aria-valuenow="${value}" aria-valuemax="${total}"><span style="width:${percent}%"></span></div>`;
}

function go(href) {
    if (location.hash === href) renderRoute();
    else location.hash = href;
}

function button(text, iconName = "", href = "", cls = "primary") {
    const inner = `${iconName ? icon(iconName) : ""}<span>${escapeHtml(text)}</span>`;
    if (href) return `<a class="btn ${cls}" href="${href}">${inner}</a>`;
    return `<button type="button" class="btn ${cls}">${inner}</button>`;
}

function navigateButton(action, text, iconName = "", cls = "primary", extra = "") {
    return `<button type="button" data-action="${action}" class="btn ${cls}" ${extra}>${iconName ? icon(iconName) : ""}<span>${escapeHtml(text)}</span></button>`;
}

function playControl(label, {href, action, lessonId, disabled = false}) {
    const name = escapeHtml(label);
    const attrs = `class="btn primary play-control" aria-label="${name}" title="${name}"`;
    if (href) return `<a ${attrs} href="${href}">${icon("play")}</a>`;
    return `<button ${attrs} type="button" data-action="${action}" ${lessonId ? `data-id="${lessonId}"` : ""} ${disabled ? "disabled" : ""}>${icon(disabled ? "lock" : "play")}</button>`;
}

function brand(extra = "") {
    return `<a href="#ruta" class="brand ${extra}" aria-label="BioPy Lab, inicio"><span class="brand-mark">${icon("dna")}</span><span class="brand-name">BioPy<span> Lab</span></span></a>`;
}

function versionLabel() {
    return `<span class="version-tag" aria-label="Versión ${VERSION}">v${VERSION}</span>`;
}

function darkModeControl() {
    const dark = colorTheme.current() === "dark";
    return `<button type="button" class="theme-toggle icon-button" data-action="theme" aria-label="Modo oscuro" aria-pressed="${dark}" title="${dark ? "Activar modo claro" : "Activar modo oscuro"}">${icon(dark ? "sun" : "moon")}</button>`;
}

function textSizeControl() {
    return `<button type="button" class="text-size-toggle icon-button" data-action="text-size" aria-label="Tamaño de letra" aria-haspopup="dialog" aria-controls="text-size-dialog" title="Tamaño de letra">Aa</button>`;
}

window.addEventListener("biopy-theme", () => {
    const control = app.querySelector('[data-action="theme"]');
    if (!control) return;
    const dark = colorTheme.current() === "dark";
    control.setAttribute("aria-pressed", String(dark));
    control.title = dark ? "Activar modo claro" : "Activar modo oscuro";
    control.innerHTML = icon(dark ? "sun" : "moon");
});

function navigateList(active, mobile = false) {
    return navItems.map(([id, name, long, short]) => {
        const pending = id === "repaso" ? errors().length : 0;
        return `<a class="nav-link" href="#${id}" ${active === id ? 'aria-current="page"' : ""}>${icon(name)}<span>${mobile ? short : long}</span>${pending ? `<span class="nav-count">${pending}</span>` : ""}</a>`;
    });
}

function shell(content, active) {
    const t = totals();
    const days = streak();
    const links = navigateList(active);
    const section = navItems.find(item => item[0] === active)[2];
    return `<div class="shell">
        <aside class="sidebar">${brand()}
          <nav class="nav" aria-label="Navegación principal"><div class="nav-label">APRENDER</div>${links.slice(0, 3).join("")}</nav>
          <div class="side-bottom"><nav class="nav" aria-label="Material de consulta">${links[3]}</nav>
          <div class="edition">${icon("dot")}Python 3 · Práctica local</div></div>
        </aside>
        <div><header class="topbar"><div class="crumb"><span>Laboratorio</span>${icon("chevron")}<strong>${section}</strong></div>
          ${brand("mobile-brand")}<div class="top-metrics">${versionLabel()}
          <span class="metric streak" title="Racha de días consecutivos">${icon("flame")}${days} ${either(days, "día", "días")}</span>
          <span class="metric" title="Experiencia">${icon("bolt")}${t.xp} XP</span>${textSizeControl()}${darkModeControl()}</div>
        </header><main id="contenido" tabindex="-1" class="content">${content}</main></div>
        <nav class="mobile-nav" aria-label="Navegación principal">${navigateList(active, true).join("")}</nav></div>`;
}

function moduleCard(module, m, done) {
    const start = m * 3;
    const active = currentLesson().m === m;
    const open = openModules.get(m) ?? active;
    const finished = done >= start + 3;
    const available = done >= start;
    const label = finished ? icon("check") + "Dominado" : available ? `${Math.max(0, done - start)}/3` : icon("lock");
    const rows = module.lessons.map(lesson => {
        const index = lessons.indexOf(lesson);
        const ready = index === done;
        const passed = index < done;
        const marker = `<span class="lesson-marker ${passed ? "done" : ready ? "ready" : ""}">${passed ? icon("check") : ready ? String(lesson.n + 1) : icon("lock")}</span>`;
        const title = `<span class="lesson-text">${escapeHtml(lesson.title)}</span>`;
        if (!canAccess(lesson)) return `<div class="lesson-locked">${marker}${title}<span class="lesson-meta">Bloqueada</span></div>`;
        return `<a class="lesson-link" href="${lessonUrl(lesson)}" ${ready ? 'aria-current="step"' : ""}>${marker}${title}
          <span class="lesson-meta">${passed ? "Dominada" : "Disponible"}</span>${icon("chevron")}</a>`;
    });
    const locked = `<p class="lock-note">Domina las 3 lecciones del módulo anterior para empezar este módulo.</p>`;
    return `<section class="module ${open ? "open" : ""} ${finished ? "completed" : ""} ${available ? "" : "closed"}">
      <button class="module-head" aria-expanded="${open}" aria-controls="mod-${m}" type="button" data-action="module" data-id="${m}">
        <span class="module-icon">${icon(module.icon)}</span><span class="module-label"><small>MÓDULO ${String(m + 1).padStart(2, "0")}</small>
        <strong>${escapeHtml(module.title)}</strong><span class="desc">${escapeHtml(module.description)}</span></span>
        <span class="module-state">${label}${icon("down", "expand")}</span>
      </button><div class="module-body" id="mod-${m}" ${open ? "" : "hidden"}>${available ? rows.join("") : locked}</div></section>`;
}

function dashboard() {
    const t = totals();
    const today = profile.days[dateKey()] || 0;
    const goal = profile.goal;
    const pending = errors().length;
    const here = currentLesson();
    const tribute = document.getElementById("hero-template").innerHTML;
    const startLabel = t.all ? "Continuar mi ruta" : "Empezar primera lección";
    return shell(`
        <section class="hero" aria-labelledby="course-title"><div class="hero-copy">
         <div class="eyebrow">${modules.length} módulos · ${questions.size} retos</div>
         <h1 id="course-title">Domina Python para <span>bioinformática.</span></h1>
         <p>Practica con secuencias, archivos y datos de laboratorio. Supera cada prueba de dominio para avanzar.</p>
         ${t.done === lessons.length ? button("Ver mi progreso", "chart", "#progreso") : playControl(startLabel, {href:lessonUrl(here)})}
        </div><div class="hero-art" aria-hidden="true">${tribute}<span class="base">A&nbsp; T</span><span class="base">C&nbsp; G</span><span class="base">G</span></div></section>
        <div class="dashboard">
          <section aria-labelledby="route-title"><div class="section-heading"><div><h2 id="route-title">Ruta de aprendizaje</h2><p>${PER_LESSON} retos por lección. Acierta 6 de 6 en Dios extremo para avanzar.</p></div><span class="route-count">${lessons.length} lecciones</span></div>
            <div class="route-list">${modules.map((m, i) => moduleCard(m, i, t.done)).join("")}</div>
          </section>
          <aside class="right-rail" aria-label="Resumen de aprendizaje">
            <section class="panel"><div class="panel-header">${icon("chart")}<h2>Tu progreso</h2></div>
            <div class="progress-body"><div class="ring" style="--fill:${t.percent}%"><strong>${t.percent}%</strong></div>
            <div><div class="big-number">${t.done}<span> / ${lessons.length}</span></div><p>lecciones dominadas</p></div></div></section>
            <section class="panel goal"><div class="panel-header">${icon("target")}<h2>Meta diaria</h2>
                <button class="goal-edit icon-button" data-action="goal" type="button" aria-label="Configurar meta diaria" title="Configurar meta diaria">${icon("edit")}</button></div>
              <div class="goal-row"><p>Retos resueltos hoy</p><span class="goal-count">${today}/${goal}</span></div>
              ${bar(Math.min(today, goal), goal, "Meta diaria")}<p>${today >= goal ? "¡Meta cumplida!" : `Te quedan ${goal - today} ${either(goal - today, "reto", "retos")}.`}</p></section>
            <section class="panel review-panel"><div class="panel-header">${icon("history")}<h2>Cuaderno de errores</h2></div>
            <p>${pending ? `${pending} ${either(pending, "reto pendiente", "retos pendientes")} de repasar.` : "Aquí aparecerán tus respuestas fallidas."}</p>
            <a class="panel-link" href="#repaso">Abrir cuaderno ${icon("right")}</a></section>
          </aside>
        </div>`, "ruta");
}

const codeTokens = /("""[\s\S]*?"""|'''[\s\S]*?'''|(?:[rRbBuUfF]{1,2})?"(?:\\.|[^"\\])*"|(?:[rRbBuUfF]{1,2})?'(?:\\.|[^'\\])*')|(#.*$)|(\b\d+(?:\.\d+)?\b)|(\b(?:and|as|assert|break|class|continue|def|del|elif|else|except|False|finally|for|from|if|import|in|is|lambda|None|not|or|pass|raise|return|True|try|while|with|yield)\b)|(\b[A-Za-z_]\w*(?=\s*\())|(___)/g;

function highlight(line) {
    const groups = ["string","comment","number","key","call","blank"];
    let output = "";
    let last = 0;
    for (const match of line.matchAll(codeTokens)) {
        output += escapeHtml(line.slice(last, match.index));
        const token = match[0] === "___" ? "blank" : groups[match.slice(1).findIndex(Boolean)];
        output += `<span class="tk-${token}">${escapeHtml(match[0])}</span>`;
        last = match.index + match[0].length;
    }
    return output + escapeHtml(line.slice(last));
}

function codeDisplay(code, label = "Python", emphasis = 0) {
    if (!code || code === "-") return "";
    return `<div class="codebox"><div class="code-head"><span>${escapeHtml(label)}</span><span class="traffic" aria-hidden="true"><i></i><i></i><i></i></span></div>
      <pre class="code-body" tabindex="0" aria-label="Fragmento de ${escapeHtml(label)}"><code>${code.split("\n").map((line, i) =>
        `<span class="code-line${i+1===emphasis ? " code-focus" : ""}"><span class="linenum" aria-hidden="true">${i + 1}</span>${highlight(line)}</span>`).join("")}</code></pre></div>`;
}

function pageHead(title, summary, category = "") {
    return `<header class="page-head">${category ? `<div class="eyebrow">${escapeHtml(category)}</div>` : ""}
      <h1>${escapeHtml(title)}</h1><p>${escapeHtml(summary)}</p></header>`;
}

function back(href, label) {
    return `<a href="${href}" class="back">${icon("left")}${escapeHtml(label)}</a>`;
}

function lessonPage(lesson) {
    const p = practicesDone(lesson);
    const test = profile.tests[lesson.id];
    const done = !!test && test.best === EXAM && p === PRACTICE;
    const next = lessons[lessons.indexOf(lesson) + 1];
    const examLabel = profile.sessions["exam/" + lesson.id] ? "Reanudar prueba" : done ? "Repetir prueba" : "Iniciar prueba";
    const practiceLabel = profile.sessions["practice/" + lesson.id] ? "Reanudar práctica" : p === PRACTICE ? "Volver a practicar" : "Empezar práctica";
    let start = 1;
    const ladder = levels.map((tier, i) => {
        const range = start + "–" + tier.end;
        start = tier.end + 1;
        return `<li class="level-row ${i === levels.length - 1 ? "level-extreme" : ""}"><span class="level-range">${range}</span><div><strong>${tier.name}</strong><p>${tier.detail}</p></div></li>`;
    }).join("");
    return shell(`<div class="lesson-page">${back("#ruta","Ruta de aprendizaje")}
      ${pageHead(lesson.title, lesson.overview, `Módulo ${lesson.m + 1} · Lección ${lesson.n + 1} de 3`)}
      <div class="lesson-layout">
        <section class="panel stage" aria-labelledby="practice-stage">
          <div class="stage-copy"><h2 id="practice-stage">Práctica guiada</h2>
            <p>${p}/${PRACTICE} resueltos. ${practiceLabel === "Reanudar práctica" ? "Continúa donde lo dejaste." : "Si fallas, practica con datos nuevos antes de avanzar."}</p>
          </div>
          ${playControl(practiceLabel, {action:"practice", lessonId:lesson.id})}
        </section>
        <section class="panel"><h2>Antes de practicar</h2><p>${escapeHtml(lesson.tip)}</p>${codeDisplay(lesson.example)}
          <div class="caption">Lectura del libro · pp. ${escapeHtml(lesson.pages)}</div>
          <h2 class="ladder-title">${PER_LESSON} retos progresivos</h2><ol class="level-ladder">${ladder}</ol>
        </section>
        ${done && next ? `<div class="action-row">${button("Siguiente lección", "right", lessonUrl(next), "secondary")}</div>` : ""}
        <section class="panel stage" aria-labelledby="exam-stage">
          <div class="stage-copy">
            <h2 id="exam-stage">Prueba · Dios extremo</h2>
            <p>${done ? "Lección dominada." : "Acierta 6 de 6 a la primera en el mismo intento."} ${p < PRACTICE ? "Se abre al resolver toda la práctica." : ""}</p>
            ${test ? `<p class="caption">Mejor resultado: ${test.best}/${EXAM} · ${test.tries} ${either(test.tries, "intento", "intentos")}</p>` : ""}
          </div>
          ${playControl(examLabel, {action:"exam", lessonId:lesson.id, disabled:p < PRACTICE})}
        </section>
      </div></div>`, "ruta");
}

function practiceOrder(s, q) {
    let order = randomize(q.lines.map((_, i) => i), s.seed + q.id.split(".").reduce((n, k) => Math.imul(n, 19) + Number(k), 0));
    if (order.every((n, i) => n === i)) order = [...order.slice(1), order[0]];
    return order;
}

function canSubmit(s, q) {
    if (s.checked !== null) return true;
    return q.type === "order" ? s.ordered.length === q.lines.length : s.answer.trim().length > 0;
}

function getAnswer(s, q) {
    if (q.type === "order") return s.ordered.map(i => q.lines[i]).join("\n");
    return s.answer;
}

function variantOf(base, index) {
    if (!index) return {...base, variant:0};
    return {...base, trace:[], referenceTrace:[], traceCode:"", editedLine:0, ...base.variants[index - 1], variant:index};
}

function activeQuestion(session) {
    const base = questions.get(session.queue[0]);
    return variantOf(base, (session.variantStart + session.retries) % (base.variants.length + 1));
}

function grade(q, answer) {
    if (q.type === "fill") {
        const tokens = value => JSON.stringify(value.match(/"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[A-Za-z_]\w*|\d+(?:\.\d+)?|(?:==|>=|<=|!=|\*\*|\/\/)|[^\s]/g) || []);
        return q.accepted.some(expected => tokens(expected) === tokens(answer));
    }
    if (q.type === "write") {
        const normalize = value => value.replace(/\r\n/g, "\n").trim().split("\n").map(line => line.trimEnd()).join("\n");
        const expected = normalize(q.answer);
        const given = normalize(answer);
        if (expected === given) return true;
        if (q.executionError) return expected.replace(/^Error: /,"") === given;
        if (q.traced && /^[[(\{]/.test(expected)) {
            const canonical = value => JSON.stringify((value.match(/"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[\w.]+|[^\s]/g) || []).map(token =>
                /^['"]/.test(token) ? ["string",token.slice(1,-1)] : token));
            return expected.split("\n").map(canonical).join("\n") === given.split("\n").map(canonical).join("\n");
        }
        return false;
    }
    return q.answer === answer;
}

function orderField(s, q, disabled) {
    const seq = s.ordered.map(i => `<button type="button" class="line-button" data-action="unorder" data-index="${i}" aria-label="Quitar línea ${escapeHtml(q.lines[i].trim())}" ${disabled}>
      ${icon("minus")}<code>${escapeHtml(q.lines[i])}</code></button>`).join("");
    const pool = practiceOrder(s, q).filter(i => !s.ordered.includes(i)).map(i =>
        `<button type="button" class="line-button" data-action="order" data-index="${i}" ${disabled}>${icon("plus")}<code>${escapeHtml(q.lines[i])}</code></button>`).join("");
    return `<p class="helper">Toca un bloque para añadirlo. Toca un bloque añadido para retirarlo.</p>
        <div class="answer-label">Tu código</div><div class="ordered-list" aria-label="Tu código">${seq || '<p class="helper">Añade la primera línea.</p>'}</div>
        ${pool ? `<div class="answer-label">Bloques disponibles</div><div class="order-bank" aria-label="Bloques disponibles">${pool}</div>` : ""}`;
}

function answerField(s, q) {
    const disabled = s.checked === null ? "" : "disabled";
    if (q.type === "order") return orderField(s, q, disabled);
    if (q.type === "fill" || q.type === "write") {
        const hint = q.type === "fill" ? "Escribe solo lo que va en el hueco." :
            q.referenceCode ? "Usa una línea para A y otra para B. Si un bloque falla, indica Error: y el nombre de la excepción." :
            q.expectedOutput ? "Escribe la salida de Python o el nombre de la excepción, si la hay." :
            "Usa el formato de Python y respeta mayúsculas y saltos de línea.";
        const field = q.type === "write" ?
            `<textarea class="answer-input" id="answer" rows="${Math.max(q.answer.length > 58 ? 3 : 1, q.answer.split("\n").length)}" spellcheck="false" autocapitalize="off" autocomplete="off" maxlength="3000" aria-describedby="answer-hint" placeholder="Escribe la salida" ${disabled}>${escapeHtml(s.answer)}</textarea>` :
            `<input class="answer-input" id="answer" type="text" spellcheck="false" autocapitalize="off" autocomplete="off" maxlength="3000" aria-describedby="answer-hint" placeholder="Completa el hueco" value="${escapeHtml(s.answer)}" ${disabled}>`;
        return `<label class="answer-label" for="answer">Tu respuesta</label>${field}<p class="helper" id="answer-hint">${hint}</p>`;
    }
    const options = randomize(q.options, s.seed + q.id.split(".").reduce((n, k) => n * 11 + Number(k), 0));
    return `<div class="question-options" role="group" aria-label="Opciones de respuesta">${options.map((option, i) => {
        const selected = option === s.answer;
        const grading = s.checked === false || s.mode !== "exam" && s.checked !== null;
        const style = grading && option === q.answer ? "right" : grading && selected ? "wrong" : "";
        return `<button type="button" class="option ${["output","debug","patch"].includes(q.type) ? "code-option" : ""} ${style}"
            data-action="option" data-index="${i}" data-value="${escapeHtml(option)}" aria-pressed="${selected}" ${disabled}>
          <span class="option-key" aria-hidden="true">${i + 1}</span><span class="option-text">${escapeHtml(option)}</span></button>`;
    }).join("")}</div>`;
}

const outputTokens = /"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?|[\p{L}_][\p{L}\d_]*|[^\s]/gu;

function firstDifference(expected, actual) {
    const wanted = [...expected.matchAll(outputTokens)];
    const entered = [...actual.matchAll(outputTokens)];
    const plain = token => /^['"]/.test(token) ? token.slice(1,-1) : token;
    for (let i=0; i<Math.max(wanted.length,entered.length); i++) {
        const a=wanted[i];
        const b=entered[i];
        if (a && b && a[0]===b[0]) continue;
        if (a && b && /^['"]/.test(a[0]) && /^['"]/.test(b[0]) && plain(a[0])===plain(b[0])) continue;
        const position=a ? expected.slice(0,a.index).split("\n") : expected.split("\n");
        const where=`Línea ${position.length}, columna ${position.at(-1).length+1} de la salida esperada`;
        if (!a) return `${where}. Ahí termina la salida; tu respuesta añade «${b[0]}».`;
        if (!b) return `${where}. Falta «${a[0]}» en tu respuesta.`;
        return `${where}. Tu respuesta tiene «${b[0]}» donde el código produce «${a[0]}».`;
    }
    return "Separa la salida en líneas y revisa sus espacios. El valor mostrado debe conservar los saltos de línea y los espacios de la salida.";
}

function mismatchFor(q, given) {
    if (Object.hasOwn(q.choiceNotes || {}, given)) return q.choiceNotes[given];
    if (q.type==="patch") {
        const state=q.optionNotes?.[given];
        if (!state) return `Revisa el fragmento de la línea ${q.editedLine}. Tu elección cambia la operación que produce la salida requerida.`;
        if (state[0]==="pruebas") {
            const targets=q.goal.split("\n");
            const observed=state[1].split("\n");
            const first=targets.findIndex((line,i) => line!==observed[i]);
            return first<0 ? "Compara tu fragmento con las salidas requeridas." :
                `Con tu fragmento se obtiene «${observed[first]}». En esa prueba se pedía «${targets[first]}».`;
        }
        if (state[0]==="error") return `Tu elección provoca ${state[1]} al ejecutar el programa. El fragmento esperado completa la línea ${q.editedLine} y permite obtener la salida pedida.`;
        return `Con tu fragmento el programa imprime ${state[1] || "una salida vacía"}. ${firstDifference(q.goal,state[1])}`;
    }
    if (q.type==="order") {
        let line=0;
        const entered=given.split("\n");
        const expected=q.answer.split("\n");
        while (line<expected.length && entered[line]===expected[line]) line++;
        return `El primer cambio de orden aparece en la línea ${line+1}. Ahí debe ir «${expected[line]?.trim() || "fin del bloque"}» para que los pasos posteriores dispongan de los datos que necesitan.`;
    }
    if (q.type==="fill") {
        const line=(q.code || "").slice(0,q.code?.indexOf("___")).split("\n").length;
        return `Revisa el hueco de la línea ${line}. Ese punto requiere «${q.answer}» para que el resto del código reciba el valor o aplique la operación prevista.`;
    }
    if (q.type==="write" || q.type==="output") {
        if (q.executionError) return `La ejecución se interrumpe con ${q.answer.replace(/^Error: /,"")}. La traza señala la instrucción que no puede completarse.`;
        return firstDifference(q.answer,given);
    }
    return "Revisa la regla que se aplica en este ejercicio y compárala con la opción que elegiste.";
}

function executionWalk(q) {
    if (!q.trace?.length && !q.referenceTrace?.length) return "";
    const captions={entrada:"Argumentos al entrar",estado:"Estado después de la línea",retorno:"Valor devuelto",excepción:"Excepción observada"};
    const list = (trace,label="") => `${label ? `<h3>${escapeHtml(label)}</h3>` : ""}<ol>
      ${trace.map(([line,scope,kind,value]) => `<li><div><span class="trace-line">L${line}</span><strong>${captions[kind]}</strong>
        ${scope!=="<module>" ? `<code class="trace-scope">${escapeHtml(scope)}</code>` : ""}</div>
        <pre>${escapeHtml(value)}</pre></li>`).join("")}</ol>`;
    return `<details class="execution-walk" open><summary>Traza paso a paso</summary>
       ${q.traceCode ? codeDisplay(q.traceCode,"Caso de prueba corregido") : ""}
       ${q.referenceTrace?.length ? list(q.referenceTrace,q.referenceLabel || "Versión A") : ""}
       ${q.trace?.length ? list(q.trace,q.codeLabel || "") : ""}</details>`;
}

function errorBreakdown(q, given, main = false) {
    return `<section class="error-breakdown" aria-label="Explicación del error" ${main ? 'id="error-detail"' : ""}>
      <h2 tabindex="-1">${icon("scan")}Explicación del error</h2>
      <div class="answer-comparison">
        <div><h3>Tu respuesta</h3><pre>${escapeHtml(given)}</pre></div>
        <div><h3>${q.type==="patch" ? "Fragmento correcto" : "Respuesta esperada"}</h3><pre>${escapeHtml(q.answer)}</pre></div>
      </div>
      <h3>Dónde se desvía</h3><p>${escapeHtml(mismatchFor(q,given))}</p>
      <h3>Por qué ocurre</h3><p>${escapeHtml(q.explanation)}</p>
      ${executionWalk(q)}
    </section>`;
}

function feedback(s, q) {
    if (s.checked === null) return "";
    if (s.mode === "exam" && s.checked && !s.retries) {
        return `<div class="feedback" role="status">${icon("check")}<div><strong>Respuesta registrada</strong><p>Verás la corrección al finalizar la prueba.</p></div></div>`;
    }
    if (!s.checked) return errorBreakdown(q,getAnswer(s,q),true);
    return `<div class="feedback" role="status">${icon("check")}<div><strong>¡Correcto!</strong><p>${escapeHtml(q.explanation)}</p></div></div>`;
}

function exercise(key, s) {
    const q = activeQuestion(s);
    const [label, name] = types[q.type];
    const scored = s.checked !== null;
    const done = s.total - s.queue.length + (s.checked === true ? 1 : 0);
    const lesson = lessonById.get(s.lessonId);
    const last = s.queue.length === 1 && s.checked;
    const doneLabel = s.mode === "exam" ? "respondidos" : s.mode === "practice" ? "resueltos" : "repasados";
    const tier = levelOf(q.rank);
    const foot = s.checked === false ? (s.mode === "exam" ? "Este fallo cuenta en la prueba. La variante sirve de práctica." : "Revisa la explicación y aplica lo aprendido en otro caso.") :
        s.mode === "exam" ? "Evaluación · 6 aciertos a la primera" :
        q.type === "order" ? "Ordena todos los bloques" : s.mode === "review" ? "Repasar un error te ayuda a fijar el concepto" : "Recibirás una explicación al comprobar";
    return `<div class="practice-shell"><header class="practice-nav"><div class="practice-nav-inner">
        <a class="icon-button" href="${lesson ? lessonUrl(lesson) : "#repaso"}" title="Salir y guardar" aria-label="Salir y guardar">${icon("cross")}</a>
        <div class="practice-nav-info"><div class="practice-label"><span>${modes[s.mode]}${lesson ? " · " + escapeHtml(lesson.title) : ""}</span><span>${done}/${s.total} ${doneLabel}</span></div>
        ${bar(done,s.total,modes[s.mode])}</div>${versionLabel()}<span class="metric" title="Experiencia">${icon("bolt")}${totals().xp} XP</span>${textSizeControl()}${darkModeControl()}
      </div></header>
      <main class="question-content" id="contenido" tabindex="-1">
        <section class="question-card" aria-labelledby="question-title"><div class="question-top">${icon(name)}<div class="eyebrow">${escapeHtml(q.activity || label)}</div><span class="challenge-rank ${q.rank > PRACTICE ? "extreme" : ""}">${q.rank}/${PER_LESSON} · ${tier.name}</span></div>
          <h1 id="question-title" tabindex="-1">${escapeHtml(q.prompt)}</h1>
          ${q.case || s.retries ? `<p class="case-title">${s.retries ? '<strong>Variante de recuperación</strong>' : ""}${q.case ? `<span>${escapeHtml(q.case)}</span>` : ""}</p>` : ""}
          ${q.context ? `<p class="question-context">${escapeHtml(q.context)}</p>` : ""}
          ${q.referenceCode ? codeDisplay(q.referenceCode,q.referenceLabel || "Versión A") : ""}
          ${codeDisplay(q.code, q.codeLabel || (q.code?.startsWith("SELECT ") ? "SQL" : "Python"), q.editedLine)}
          ${q.goal ? `<div class="question-goal"><strong>${escapeHtml(q.goalLabel || "Salida requerida")}</strong><pre>${escapeHtml(q.goal)}</pre></div>` : ""}
          ${answerField(s,q)}${feedback(s,q)}
        </section></main>
      <footer class="question-footer"><div class="footer-inner">
        <span class="helper">${foot}</span>
        ${navigateButton(scored ? "advance" : "submit", scored ? !s.checked ? "Resolver variante" : last ? "Ver resultado" : "Continuar" : s.mode === "exam" ? "Guardar respuesta" : "Comprobar",
            "right","primary",'id="check-answer"' + (canSubmit(s,q) ? "" : " disabled"))}
      </div></footer></div>`;
}

function record(q, correct) {
    const stat = profile.attempts[q.id] || {right:0, wrong:0, pending:false};
    stat[correct ? "right" : "wrong"]++;
    stat.pending = !correct;
    profile.attempts[q.id] = stat;
    if (correct) {
        const day = dateKey();
        profile.days[day] = (profile.days[day] || 0) + 1;
    }
}

function newSession(mode, lesson) {
    if (mode !== "review" && !canAccess(lesson)) return;
    if (mode === "exam" && practicesDone(lesson) !== PRACTICE) return;
    const key = mode === "review" ? "review" : mode + "/" + lesson.id;
    if (!profile.sessions[key]) {
        let pool = mode === "review" ? errors().slice(0, 10) : mode === "exam" ? examQuestions(lesson) : practiceQuestions(lesson);
        if (mode === "practice") {
            const missing = pool.filter(q => !profile.attempts[q.id]?.right);
            if (missing.length) pool = missing;
        }
        if (!pool.length) return;
        const seed = Math.floor(Math.random() * 900000) + 1000;
        const variantStart = mode === "exam" ? (profile.tests[lesson.id]?.tries || 0) % 3 : mode === "review" ? 1 : 0;
        profile.sessions[key] = {mode, lessonId:lesson?.id || null, queue:pool.map(q => q.id), total:pool.length,
            results:[], answer:"", ordered:[], checked:null, seed, variantStart, retries:0};
        persist();
    }
    go("#reto/" + key);
}

function checkResponse(s, q) {
    if (!canSubmit(s, q) || s.checked !== null) return;
    const answer = getAnswer(s, q);
    const correct = grade(q, answer);
    s.checked = correct;
    if ((s.mode === "exam" || s.mode === "review") && !s.retries) s.results.push({id:q.id, answer, correct, variant:q.variant});
    record(q, correct);
    persist();
    app.innerHTML = exercise(page.key, s);
    const feedbackBox = app.querySelector("#error-detail") || app.querySelector(".feedback");
    const next = document.getElementById("check-answer");
    requestAnimationFrame(() => {
        if (!feedbackBox?.isConnected) return;
        if (correct) {
            feedbackBox.scrollIntoView({block:"nearest"});
            next?.focus({preventScroll:true});
        } else {
            const heading = feedbackBox.querySelector("h2");
            heading.scrollIntoView({block:"start"});
            heading.focus({preventScroll:true});
        }
    });
}

function advance(s) {
    if (s.checked === null) return;
    if (s.checked) {
        s.queue.shift();
        s.retries = 0;
    } else {
        s.retries++;
    }
    s.checked = null;
    s.answer = "";
    s.ordered = [];
    if (s.queue.length) {
        persist();
        renderRoute();
        return;
    }
    const score = s.mode === "practice" ? s.total : s.results.filter(r => r.correct).length;
    if (s.mode === "exam") {
        const old = profile.tests[s.lessonId] || {tries:0,best:0};
        profile.tests[s.lessonId] = {tries:old.tries + 1, best:Math.max(score,old.best)};
    }
    profile.report = {mode:s.mode, lessonId:s.lessonId, score, total:s.total, results:s.results};
    delete profile.sessions[page.key];
    persist();
    go("#resultado");
}

function reportPage(report) {
    const {mode, score, total, results, lessonId} = report;
    const lesson = lessonById.get(lessonId);
    const next = lesson && lessons[lessons.indexOf(lesson) + 1];
    let title, summary, actions;
    if (mode === "practice") {
        title = "¡Práctica completada!";
        summary = "Ya puedes abrir Dios extremo. El caso nuevo tiene seis retos acumulativos.";
        actions = playControl("Ir a la prueba de dominio", {action:"exam", lessonId}) +
            button("Volver a la lección","left",lessonUrl(lesson),"secondary");
    } else if (mode === "exam") {
        title = score === EXAM ? "¡Lección dominada!" : "Prueba por superar";
        summary = score === EXAM ? next ? "Has acertado los seis retos. La siguiente lección está desbloqueada." : "Has acertado los seis retos de la última lección. Has completado la ruta." :
            `Has acertado ${score} de ${EXAM} a la primera. Revisa los retos y vuelve a intentarlo con datos distintos.`;
        actions = score === EXAM ?
            button(next ? "Siguiente lección" : "Ver mi progreso","right",next ? lessonUrl(next) : "#progreso") :
            playControl("Reintentar la prueba", {action:"exam", lessonId}) + button("Abrir repaso","history","#repaso","secondary");
    } else {
        title = "Repaso completado";
        summary = `Has acertado ${score} de ${total} a la primera y completado las variantes de recuperación.${errors().length ? " Los retos pendientes siguen en tu cuaderno." : " Tu cuaderno está al día."}`;
        actions = button("Volver a la ruta","route","#ruta") + button("Ver cuaderno","history","#repaso","secondary");
    }
    const reportItems = results.map((r, i) => {
        const q = variantOf(questions.get(r.id),r.variant || 0);
        return `<details class="report-detail ${r.correct ? "" : "miss"}" ${r.correct ? "" : "open"}><summary>${i + 1}. ${escapeHtml(q.prompt)} · ${r.correct ? "Correcto" : "Error"}</summary>
          ${codeDisplay(q.code,"Python",q.editedLine)}
          ${r.correct ? `<p>Tu respuesta</p><pre class="answer-display">${escapeHtml(r.answer)}</pre><p>${escapeHtml(q.explanation)}</p>` :
            errorBreakdown(q,r.answer)}</details>`;
    });
    return shell(`<div class="report">${back(lesson ? lessonUrl(lesson) : "#repaso", lesson ? lesson.title : "Repasar errores")}
        <section class="report-hero"><div class="eyebrow">${modes[mode]} · ${score}/${total}</div><h1>${title}</h1><p>${summary}</p>
          <div class="action-row">${actions}</div></section>
        ${reportItems.length ? `<h2>Corrección</h2><div class="report-list">${reportItems.join("")}</div>` : ""}</div>`,
        mode === "review" ? "repaso" : "ruta");
}

function reviewPage() {
    const pending = errors();
    const resume = !!profile.sessions.review;
    return shell(`${pageHead("Cuaderno de errores", "Vuelve a resolver los retos que fallaste. Cada acierto los retira del cuaderno.")}
        ${pending.length || resume ? `<section class="panel"><div class="panel-header">${icon("history")}<h2>${pending.length} ${either(pending.length,"reto pendiente","retos pendientes")}</h2></div>
        <div class="action-row">${playControl(resume ? "Reanudar repaso" : "Empezar repaso", {action:"review"})}</div>
        <div class="review-list">${pending.map(q => `<div class="review-row">${escapeHtml(q.prompt)}<small>${escapeHtml(q.lesson.title)} · ${types[q.type][0]}</small></div>`).join("")}</div></section>` :
        `<section class="empty"><span class="tile-icon">${icon("check")}</span><h2>Cuaderno al día</h2><p>Las respuestas fallidas que registres en la práctica o la evaluación aparecerán aquí.</p>
          ${button("Continuar la ruta","right",lessonUrl(currentLesson()))}</section>`}`, "repaso");
}

function statsCell(title, value, iconName) {
    return `<section class="panel stat">${icon(iconName)}<h2>${title}</h2><div class="big-number">${value}</div></section>`;
}

function statsPage() {
    const t = totals();
    const days = streak();
    return shell(`${pageHead("Mi progreso","Consulta tu dominio por módulo y guarda una copia para continuar en otro dispositivo.")}
        <div class="stats">
          ${statsCell("Lecciones", t.done + "<span> / " + lessons.length + "</span>", "medal")}
          ${statsCell("Experiencia", t.xp + "<span> XP</span>", "bolt")}
          ${statsCell("Racha", days + "<span> " + either(days,"día","días") + "</span>", "flame")}
        </div><section class="panel table-panel"><h2>Dominio por módulo</h2>
        ${modules.map((m, i) => {
            const n = Math.min(3, Math.max(0, t.done - i * 3));
            return `<div class="progress-row"><span>${i + 1}. ${escapeHtml(m.title)}</span>${bar(n,3,m.title)}<b>${n}/3</b></div>`;
        }).join("")}</section>
        <section class="panel table-panel"><h2>Copiar progreso</h2>
          <p>${t.unique} de ${questions.size} retos resueltos al menos una vez. ${t.all ? `Acierto acumulado: ${Math.round(100 * t.good / t.all)} %.` : ""}</p>
          <p class="storage-info" ${storageOk ? "" : 'role="alert"'}>${storageOk ? "El progreso se guarda en este navegador. Exporta una copia para llevarlo a otro navegador, móvil u ordenador." : "Este navegador ha bloqueado el guardado local. Descarga una copia antes de cerrar."}</p>
          <div class="action-row">${navigateButton("export","Exportar progreso","download","secondary")}${navigateButton("import","Importar progreso","upload","secondary")}</div>
        </section>`, "progreso");
}

function referencePage() {
    return shell(`${pageHead("Referencia del curso", "Vuelve al libro en paralelo a la práctica. Las páginas corresponden a la numeración impresa.")}
        <section class="panel table-panel"><h2>Bioinformatics Programming Using Python</h2><p>Mitchell L Model · O’Reilly · Primera edición, diciembre de 2009.</p>
        <p class="note-info">Los retos se han adaptado a Python 3 con ejemplos y datos didácticos. La app corrige respuestas, salidas y bloques de código de forma interactiva en el navegador.</p>
        ${modules.map((m, i) => `<div class="reference-chapter"><small>${String(i + 1).padStart(2,"0")}</small><strong>${escapeHtml(m.title)}</strong><small>pp. ${escapeHtml(m.pages)}</small></div>`).join("")}
        <div class="reference-chapter"><small>A–B</small><strong>Resumen del lenguaje y colecciones</strong><small>pp. 449–472</small></div>
        </section>
        <section class="panel table-panel"><h2>Cómo funciona el dominio</h2><p>Resuelve los ${PRACTICE} retos de práctica en orden y acierta los seis retos de Dios extremo a la primera en un mismo intento. Después de un fallo, revisa la explicación y la traza antes de aplicar el mismo concepto a datos nuevos.</p>
        <div class="note-info">En ordenador, usa 1–4 para elegir y después comprueba la respuesta. En móvil, todos los controles funcionan con un toque.</div></section>`, "referencia");
}

function renderRoute({focus = true, scroll = true} = {}) {
    const [screen, id, third] = location.hash.slice(1).split("/");
    const lesson = lessonById.get(id);
    let markup;
    if (screen === "leccion") {
        if (!canAccess(lesson)) {go("#ruta"); notice("Completa la lección anterior para desbloquear esta."); return;}
        markup = lessonPage(lesson);
    } else if (screen === "reto") {
        const key = id === "review" ? id : id + "/" + third;
        const s = profile.sessions[key];
        const current = s && lessonById.get(s.lessonId);
        if (!s || s.mode !== "review" && (!canAccess(current) || s.mode === "exam" && practicesDone(current) !== PRACTICE)) {
            go(canAccess(lessonById.get(third)) ? lessonUrl(lessonById.get(third)) : "#ruta"); return;
        }
        markup = exercise(key, s);
        page = {screen, key};
    } else if (screen === "resultado") {
        markup = profile.report ? reportPage(profile.report) : statsPage();
    } else if (screen === "repaso") markup = reviewPage();
    else if (screen === "progreso") markup = statsPage();
    else if (screen === "referencia") markup = referencePage();
    else markup = dashboard();
    if (screen !== "reto") page = {screen};
    app.innerHTML = markup;
    if (scroll) window.scrollTo(0,0);
    if (focus) (document.getElementById("question-title") || document.getElementById("contenido"))?.focus({preventScroll:true});
}

function exportProfile() {
    const json = JSON.stringify(profile, null, 2);
    const url = URL.createObjectURL(new Blob([json], {type:"application/json"}));
    const a = document.createElement("a");
    a.href = url;
    a.download = "BioPy-Lab-progreso-" + dateKey() + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
    notice("Copia de progreso preparada.");
}

function mergeProfile(incoming) {
    for (const [id, r] of Object.entries(incoming.attempts)) {
        const existing = profile.attempts[id];
        if (!existing) profile.attempts[id] = r;
        else profile.attempts[id] = {right:Math.max(existing.right,r.right),wrong:Math.max(existing.wrong,r.wrong),
            pending:existing.pending && r.pending || r.wrong > existing.wrong && r.pending || existing.wrong > r.wrong && existing.pending};
    }
    for (const [id, r] of Object.entries(incoming.tests)) {
        const existing = profile.tests[id] || {tries:0,best:0};
        profile.tests[id] = {tries:Math.max(existing.tries,r.tries),best:Math.max(existing.best,r.best)};
    }
    for (const [day,n] of Object.entries(incoming.days)) profile.days[day] = Math.max(profile.days[day] || 0,n);
    profile.sessions = {...incoming.sessions,...profile.sessions};
    profile.report ??= incoming.report;
    persist();
}

const goalDialog = document.getElementById("goal-dialog");
const goalInput = document.getElementById("goal-input");
document.getElementById("goal-cancel").addEventListener("click", () => goalDialog.close());
document.getElementById("goal-form").addEventListener("submit", event => {
    event.preventDefault();
    const value = goalInput.valueAsNumber;
    if (!validGoal(value)) return;
    profile.goal = value;
    persist();
    goalDialog.close();
    renderRoute({focus:false,scroll:false});
    app.querySelector('[data-action="goal"]')?.focus({preventScroll:true});
    notice(`Meta diaria guardada · ${value} ${either(value,"reto","retos")} al día.`);
});

const textSizeDialog = document.getElementById("text-size-dialog");
const textSizeOptions = document.getElementById("text-size-options");
textSizeOptions.innerHTML = textSize.options.map(([value, name]) =>
    `<label class="text-size-option"><input type="radio" name="font-scale" value="${value}"><span>${name}</span><span class="size-percent">${value} %</span></label>`
).join("");
textSizeOptions.addEventListener("change", event => textSize.set(Number(event.target.value)));

app.addEventListener("click", event => {
    const button = event.target.closest("button[data-action]");
    if (!button || button.disabled) return;
    const {action, id, index, value} = button.dataset;
    if (action === "theme") {colorTheme.toggle(); return;}
    if (action === "text-size") {
        const selected = textSizeOptions.querySelector(`[value="${textSize.current()}"]`);
        selected.checked = true;
        textSizeDialog.showModal();
        selected.focus();
        return;
    }
    if (action === "goal") {goalInput.value = profile.goal; goalDialog.showModal(); goalInput.focus(); return;}
    if (action === "module") {
        const m = Number(id);
        const expanded = button.getAttribute("aria-expanded") === "true";
        openModules.set(m, !expanded);
        button.setAttribute("aria-expanded", String(!expanded));
        document.getElementById("mod-" + m).hidden = expanded;
        button.closest(".module").classList.toggle("open", !expanded);
        return;
    }
    if (action === "practice" || action === "exam" || action === "review") {newSession(action, lessonById.get(id)); return;}
    if (action === "export") {exportProfile(); return;}
    if (action === "import") {document.getElementById("import-file").click(); return;}
    const s = profile.sessions[page?.key];
    if (!s) return;
    const q = activeQuestion(s);
    if (action === "submit") checkResponse(s,q);
    else if (action === "advance") advance(s);
    else if (s.checked === null) {
        if (action === "option") {
            s.answer = value;
            for (const option of app.querySelectorAll(".option")) option.setAttribute("aria-pressed", String(option === button));
            document.getElementById("check-answer").disabled = false;
        } else {
            if (action === "order") s.ordered.push(Number(index));
            if (action === "unorder") s.ordered = s.ordered.filter(n => n !== Number(index));
            app.innerHTML = exercise(page.key, s);
            const target = action === "unorder" ? app.querySelector(`[data-action="order"][data-index="${index}"]`) : app.querySelector('[data-action="order"]');
            (target || document.getElementById("check-answer")).focus({preventScroll:true});
        }
        persist();
    }
});

app.addEventListener("input", event => {
    if (event.target.id !== "answer") return;
    const s = profile.sessions[page?.key];
    if (!s || s.checked !== null) return;
    s.answer = event.target.value;
    document.getElementById("check-answer").disabled = !s.answer.trim();
    persist();
});

document.addEventListener("keydown", event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.isComposing || page?.screen !== "reto") return;
    const target = event.target;
    if (target.closest("dialog")) return;
    if (target.matches("#answer")) {
        if (event.key === "Enter" && target.tagName === "INPUT") {
            event.preventDefault();
            document.getElementById("check-answer").click();
        }
        return;
    }
    if (/^[1-4]$/.test(event.key)) app.querySelector(`.option[data-index="${Number(event.key) - 1}"]`)?.click();
    else if (event.key === "Enter" && !target.closest("a,button,summary,#error-detail")) {
        event.preventDefault();
        document.getElementById("check-answer").click();
    }
});

document.getElementById("import-file").addEventListener("change", async event => {
    const [file] = event.target.files;
    if (!file) return;
    try {
        if (file.size > 2000000) throw new Error("archivo grande");
        const incoming = JSON.parse(await file.text());
        if (!PROFILE_VERSIONS.includes(incoming?.version) || !incoming.attempts || !incoming.tests) throw new Error("formato");
        if (validGoal(incoming.goal)) profile.goal = incoming.goal;
        mergeProfile(hydrate(incoming));
        renderRoute({focus:false,scroll:false});
        notice("Progreso importado.");
    } catch {
        notice("El archivo no es una copia válida de BioPy Lab.");
    } finally {event.target.value = "";}
});

document.querySelector(".skip").addEventListener("click", event => {
    event.preventDefault();
    document.getElementById("contenido")?.focus();
});
window.addEventListener("hashchange", () => renderRoute());
renderRoute({focus:false});
