// ==============================================================================
// CSE-AI-04: Multi-User, Multi-Page, Multi-Theme 2-Wheeler Intelligence App
// Manual WASD Riding -> 200ms Welford Elespa v2 Frames -> PyTorch Bi-LSTM API
// ==============================================================================

const el = (id) => document.getElementById(id);

function getApiBase() {
    if (window.location.port === "8000" || window.location.port === "3000" || window.location.port === "") {
        return "";
    }
    return "http://127.0.0.1:8000";
}

function getWsUrl(tripId) {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    if (window.location.port === "8000" || window.location.port === "3000" || window.location.port === "") {
        return `${proto}//${window.location.host}/ws/live/${tripId}`;
    }
    return `ws://127.0.0.1:8000/ws/live/${tripId}`;
}

// ==============================================================================
// 1. AUTHENTICATION, STATE & MULTI-PAGE ROUTER
// ==============================================================================
let authToken = localStorage.getItem("elespa_token") || null;
let currentUser = JSON.parse(localStorage.getItem("elespa_user") || "null");
let currentTheme = localStorage.getItem("elespa_theme") || "cyber";
let currentPage = "auth";

let activeRideId = null;
let isManualMode = true; // User drives manually by default
let camMode = 0; // 0: Chase, 1: Side Lean, 2: Handlebar POV, 3: Top-Down

let notificationsCache = [];
let activeAlertFilter = "ALL";
let analyticsCharts = { score: null, speed: null, donut: null };

async function apiFetch(path, options = {}) {
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (authToken) headers["Authorization"] = `Bearer ${authToken}`;
    const res = await fetch(`${getApiBase()}${path}`, { ...options, headers });
    if (res.status === 401 && authToken) {
        signOut(false);
    }
    return res;
}

function showToast(title, message, severity = "INFO") {
    const container = el("toast-container");
    const styles = {
        DANGER: "border-rose-500 bg-rose-950/90 text-rose-100",
        WARNING: "border-amber-500 bg-amber-950/90 text-amber-100",
        SUCCESS: "border-emerald-500 bg-emerald-950/90 text-emerald-100",
        INFO: "border-cyan-500 bg-slate-900/95 text-cyan-100",
    };
    const icons = { DANGER: "🚨", WARNING: "⚠️", SUCCESS: "✅", INFO: "🛡️" };

    const card = document.createElement("div");
    card.className = `toast-enter pointer-events-auto border-l-4 rounded-xl p-3.5 shadow-2xl backdrop-blur-md text-xs ${styles[severity] || styles.INFO}`;
    card.innerHTML = `
        <div class="flex items-start gap-2.5">
            <span class="text-base leading-none">${icons[severity] || "🔔"}</span>
            <div class="flex-1">
                <div class="font-bold">${title}</div>
                <div class="opacity-90 mt-0.5">${message}</div>
            </div>
        </div>`;
    container.prepend(card);
    while (container.children.length > 4) container.lastChild.remove();
    setTimeout(() => { card.remove(); }, 4800);
}

function navigateTo(page) {
    currentPage = page;
    const pages = ["auth", "ride", "analytics", "alerts", "profile"];
    pages.forEach((p) => {
        const sec = el(`page-${p}`);
        if (sec) sec.classList.toggle("hidden", p !== page);
    });

    document.querySelectorAll(".nav-tab").forEach((btn) => {
        const isAct = btn.dataset.page === page;
        btn.classList.toggle("theme-nav-active", isAct);
    });

    if (page === "ride") {
        setTimeout(() => handleResize(), 50);
    } else if (page === "analytics") {
        loadMyTrips();
    } else if (page === "alerts") {
        loadNotifications();
    } else if (page === "profile") {
        loadProfileAndLab();
    }
}

function updateAuthUI() {
    const loggedIn = Boolean(authToken && currentUser);
    el("main-nav").classList.toggle("hidden", !loggedIn);
    el("user-pill").classList.toggle("hidden", !loggedIn);

    if (loggedIn) {
        el("nav-user-name").innerText = currentUser.name;
        el("nav-user-veh").innerText = currentUser.vehicle_id;
        el("nav-user-avatar").innerText = (currentUser.name || "R")[0].toUpperCase();
        applyTheme(currentUser.preferred_theme || currentTheme, false);
        navigateTo("ride");
        refreshUnreadCount();
        loadModelInfo();
    } else {
        navigateTo("auth");
        loadDemoUsers();
    }
}

async function signOut(callApi = true) {
    if (activeRideId) {
        await endManualRide(false);
    }
    if (callApi && authToken) {
        try { await apiFetch("/api/v1/auth/logout", { method: "POST" }); } catch (_) {}
    }
    authToken = null;
    currentUser = null;
    localStorage.removeItem("elespa_token");
    localStorage.removeItem("elespa_user");
    updateAuthUI();
}

// ==============================================================================
// 2. THEME SWITCHER (UI CSS + THREE.JS 3D WORLD)
// ==============================================================================
function applyTheme(themeId, persist = true) {
    const t = window.ELESPA_THEMES[themeId] || window.ELESPA_THEMES.cyber;
    currentTheme = themeId;
    document.documentElement.setAttribute("data-theme", themeId);
    localStorage.setItem("elespa_theme", themeId);
    el("theme-selector").value = themeId;

    // Update Three.js world colors if initialized
    if (typeof scene !== "undefined") {
        scene.background.setHex(t.skyHex);
        scene.fog.color.setHex(t.fogHex);
        roadMat.color.setHex(t.roadHex);
        dashMat.color.setHex(t.dashHex);
        railMat.color.setHex(t.railHex);
        pylonBulbMat.color.setHex(t.pylonBulbHex);
        ambientLight.color.setHex(t.ambientHex);
        hemiLight.color.setHex(t.hemiSkyHex);
        hemiLight.groundColor.setHex(t.hemiGroundHex);
        bodyMat.color.setHex(t.bikeBodyHex);
        accentMat.color.setHex(t.bikeAccentHex);
        accentMat.emissive.setHex(t.bikeEmissiveHex);
        rimMat.color.setHex(t.rimHex);
        helmetMat.color.setHex(t.helmetHex);
    }
    if (typeof imuChart !== "undefined" && imuChart) {
        imuChart.options.scales.y.grid.color = t.chartGrid;
        imuChart.options.scales.y.ticks.color = t.chartTick;
        imuChart.update();
    }

    if (persist && authToken && currentUser) {
        currentUser.preferred_theme = themeId;
        localStorage.setItem("elespa_user", JSON.stringify(currentUser));
        apiFetch("/api/v1/auth/preferences", {
            method: "PATCH",
            body: JSON.stringify({ preferred_theme: themeId }),
        }).catch(() => {});
    }
}

el("theme-selector").addEventListener("change", (e) => applyTheme(e.target.value, true));

// Auth Tabs & Forms
el("tab-login").addEventListener("click", () => {
    el("tab-login").classList.add("theme-nav-active");
    el("tab-register").classList.remove("theme-nav-active");
    el("form-login").classList.remove("hidden");
    el("form-register").classList.add("hidden");
    el("auth-error").classList.add("hidden");
});

el("tab-register").addEventListener("click", () => {
    el("tab-register").classList.add("theme-nav-active");
    el("tab-login").classList.remove("theme-nav-active");
    el("form-register").classList.remove("hidden");
    el("form-login").classList.add("hidden");
    el("auth-error").classList.add("hidden");
});

function showAuthError(msg) {
    const box = el("auth-error");
    box.innerText = msg;
    box.classList.remove("hidden");
}

async function completeAuth(data) {
    authToken = data.access_token;
    currentUser = data.user;
    localStorage.setItem("elespa_token", authToken);
    localStorage.setItem("elespa_user", JSON.stringify(currentUser));
    showToast("Signed In", `Welcome back, ${currentUser.name}! Ready to ride ${currentUser.vehicle_id}.`, "SUCCESS");
    updateAuthUI();
}

el("form-login").addEventListener("submit", async (e) => {
    e.preventDefault();
    el("auth-error").classList.add("hidden");
    const res = await apiFetch("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({
            email: el("login-email").value,
            password: el("login-password").value,
        }),
    });
    const data = await res.json();
    if (!res.ok) return showAuthError(data.detail || "Sign in failed.");
    await completeAuth(data);
});

el("form-register").addEventListener("submit", async (e) => {
    e.preventDefault();
    el("auth-error").classList.add("hidden");
    const res = await apiFetch("/api/v1/auth/register", {
        method: "POST",
        body: JSON.stringify({
            name: el("reg-name").value,
            email: el("reg-email").value,
            password: el("reg-password").value,
            vehicle_id: el("reg-vehicle").value,
            scooter_model: el("reg-model").value,
            preferred_theme: el("reg-theme").value,
        }),
    });
    const data = await res.json();
    if (!res.ok) return showAuthError(data.detail || "Registration failed.");
    await completeAuth(data);
});

async function loadDemoUsers() {
    try {
        const res = await apiFetch("/api/v1/auth/demo-users");
        const users = await res.json();
        const grid = el("demo-users-grid");
        grid.innerHTML = "";
        users.forEach((u) => {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "theme-card-elevated hover:opacity-90 p-3 rounded-xl text-left transition border border-t-subtle";
            btn.innerHTML = `
                <div class="flex items-center justify-between">
                    <span class="text-xs font-bold text-t-primary">${u.name}</span>
                    <span class="text-[10px] font-mono px-1.5 py-0.5 rounded bg-cyan-500/15 text-t-accent">${u.preferred_theme}</span>
                </div>
                <div class="text-[11px] font-mono text-t-muted mt-0.5">${u.vehicle_id}</div>
                <div class="text-[10px] text-t-accent mt-1 font-semibold">Click for Instant Sign-In →</div>`;
            btn.addEventListener("click", async () => {
                const r = await apiFetch("/api/v1/auth/login", {
                    method: "POST",
                    body: JSON.stringify({ email: u.email, password: u.password }),
                });
                const d = await r.json();
                if (r.ok) await completeAuth(d);
            });
            grid.appendChild(btn);
        });
    } catch (_) {}
}

el("btn-logout").addEventListener("click", () => signOut(true));
document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => navigateTo(btn.dataset.page));
});

// ==============================================================================
// 3. THREE.JS 3D HYBRID-ELECTRIC 2-WHEELER SCENE
// ==============================================================================
const canvasContainer = el("canvas-container");
const threeCanvas = el("three-canvas");

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x020617);
scene.fog = new THREE.FogExp2(0x030b1c, 0.013);

const camera = new THREE.PerspectiveCamera(56, 16 / 9, 0.1, 500);
const renderer = new THREE.WebGLRenderer({ canvas: threeCanvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;

function handleResize() {
    if (!canvasContainer || canvasContainer.clientWidth === 0) return;
    camera.aspect = canvasContainer.clientWidth / canvasContainer.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(canvasContainer.clientWidth, canvasContainer.clientHeight);
}
window.addEventListener("resize", handleResize);

const ambientLight = new THREE.AmbientLight(0x38bdf8, 0.6);
scene.add(ambientLight);
const hemiLight = new THREE.HemisphereLight(0x7dd3fc, 0x0f172a, 0.75);
scene.add(hemiLight);
const dirLight = new THREE.DirectionalLight(0xffffff, 1.15);
dirLight.position.set(10, 20, -8);
dirLight.castShadow = true;
scene.add(dirLight);

// Road & Speed Pylons
const roadGroup = new THREE.Group();
scene.add(roadGroup);

const roadMat = new THREE.MeshStandardMaterial({ color: 0x0b1224, roughness: 0.85, metalness: 0.1 });
const roadMesh = new THREE.Mesh(new THREE.PlaneGeometry(14, 600), roadMat);
roadMesh.rotation.x = -Math.PI / 2;
roadMesh.receiveShadow = true;
roadGroup.add(roadMesh);

const dashGroup = new THREE.Group();
const dashMat = new THREE.MeshBasicMaterial({ color: 0x22d3ee });
const dashGeo = new THREE.PlaneGeometry(0.22, 3.2);
for (let z = -280; z < 280; z += 9) {
    const dash = new THREE.Mesh(dashGeo, dashMat);
    dash.rotation.x = -Math.PI / 2;
    dash.position.set(0, 0.015, z);
    dashGroup.add(dash);
}
roadGroup.add(dashGroup);

const railMat = new THREE.MeshBasicMaterial({ color: 0xec4899 });
const railGeo = new THREE.BoxGeometry(0.22, 0.45, 600);
const leftRail = new THREE.Mesh(railGeo, railMat);
leftRail.position.set(-7.1, 0.22, 0);
const rightRail = new THREE.Mesh(railGeo, railMat);
rightRail.position.set(7.1, 0.22, 0);
roadGroup.add(leftRail, rightRail);

const pylonGroup = new THREE.Group();
const pylonPostGeo = new THREE.BoxGeometry(0.14, 2.3, 0.14);
const pylonPostMat = new THREE.MeshStandardMaterial({ color: 0x1e293b });
const pylonBulbGeo = new THREE.BoxGeometry(0.26, 0.2, 0.26);
const pylonBulbMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
for (let z = -260; z < 260; z += 26) {
    for (const side of [-6.6, 6.6]) {
        const post = new THREE.Mesh(pylonPostGeo, pylonPostMat);
        post.position.set(side, 1.15, z);
        const bulb = new THREE.Mesh(pylonBulbGeo, pylonBulbMat);
        bulb.position.set(side, 2.35, z);
        pylonGroup.add(post, bulb);
    }
}
roadGroup.add(pylonGroup);

// 2-Wheeler Scooter Mesh
const bikeRoot = new THREE.Group();
scene.add(bikeRoot);
const bikeLeanGroup = new THREE.Group();
bikeRoot.add(bikeLeanGroup);

const bodyMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.75, roughness: 0.25 });
const accentMat = new THREE.MeshStandardMaterial({ color: 0x06b6d4, metalness: 0.5, roughness: 0.2, emissive: 0x083344, emissiveIntensity: 0.65 });
const darkMetalMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, metalness: 0.85, roughness: 0.3 });
const tireMat = new THREE.MeshStandardMaterial({ color: 0x090d16, roughness: 0.75 });
const rimMat = new THREE.MeshStandardMaterial({ color: 0x22d3ee, metalness: 0.8, roughness: 0.2 });
const helmetMat = new THREE.MeshStandardMaterial({ color: 0xec4899, metalness: 0.6, roughness: 0.2 });

function createWheel(zPos) {
    const wg = new THREE.Group();
    wg.position.set(0, 0.28, zPos);
    const tire = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.075, 16, 28), tireMat);
    tire.rotation.y = Math.PI / 2;
    wg.add(tire);
    const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.14, 0.11, 16), rimMat);
    hub.rotation.z = Math.PI / 2;
    wg.add(hub);
    wg.add(new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.30, 0.03), darkMetalMat));
    return wg;
}

const frontWheel = createWheel(0.76);
const rearWheel = createWheel(-0.74);
bikeLeanGroup.add(frontWheel, rearWheel);

const floorboard = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.12, 1.05), darkMetalMat);
floorboard.position.set(0, 0.30, 0.02);
bikeLeanGroup.add(floorboard);

const rearBody = new THREE.Mesh(new THREE.BoxGeometry(0.50, 0.42, 0.85), bodyMat);
rearBody.position.set(0, 0.56, -0.52);
bikeLeanGroup.add(rearBody);

const sideTrim = new THREE.Mesh(new THREE.BoxGeometry(0.52, 0.06, 0.88), accentMat);
sideTrim.position.set(0, 0.58, -0.52);
bikeLeanGroup.add(sideTrim);

const seat = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.14, 0.72), new THREE.MeshStandardMaterial({ color: 0x111827, roughness: 0.9 }));
seat.position.set(0, 0.82, -0.45);
bikeLeanGroup.add(seat);

const steerGroup = new THREE.Group();
steerGroup.position.set(0, 0.60, 0.56);
bikeLeanGroup.add(steerGroup);

const frontApron = new THREE.Mesh(new THREE.BoxGeometry(0.40, 0.62, 0.28), bodyMat);
frontApron.position.set(0, 0.06, 0.04);
frontApron.rotation.x = -0.24;
steerGroup.add(frontApron);

const forkLeft = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.55, 10), darkMetalMat);
forkLeft.position.set(-0.09, -0.15, 0.16);
forkLeft.rotation.x = -0.25;
const forkRight = forkLeft.clone();
forkRight.position.x = 0.09;
steerGroup.add(forkLeft, forkRight);

const handlebar = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.72, 12), darkMetalMat);
handlebar.rotation.z = Math.PI / 2;
handlebar.position.set(0, 0.44, -0.05);
steerGroup.add(handlebar);

const headLamp = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.10, 0.08), new THREE.MeshBasicMaterial({ color: 0xe0f2fe }));
headLamp.position.set(0, 0.36, 0.10);
steerGroup.add(headLamp);

const spotLight = new THREE.SpotLight(0xbae6fd, 2.5, 45, Math.PI / 6, 0.45);
spotLight.position.set(0, 0.96, 0.70);
spotLight.target.position.set(0, 0, 14);
bikeLeanGroup.add(spotLight, spotLight.target);

const tailMat = new THREE.MeshBasicMaterial({ color: 0x991b1b });
const tailLight = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.08, 0.06), tailMat);
tailLight.position.set(0, 0.68, -0.96);
bikeLeanGroup.add(tailLight);

// Rider
const riderGroup = new THREE.Group();
riderGroup.position.set(0, 0.92, -0.34);
const riderTorso = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.50, 0.22), new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.7 }));
riderTorso.position.set(0, 0.24, 0.05);
riderTorso.rotation.x = 0.22;
const riderHelmet = new THREE.Mesh(new THREE.SphereGeometry(0.145, 20, 16), helmetMat);
riderHelmet.position.set(0, 0.62, 0.14);
riderGroup.add(riderTorso, riderHelmet);
bikeLeanGroup.add(riderGroup);

// Proximity Radar Cone & Traffic Ghost Cube when Obstacle Active
const proxBeamMat = new THREE.MeshBasicMaterial({ color: 0x10b981, transparent: true, opacity: 0.10, side: THREE.DoubleSide });
const proxBeam = new THREE.Mesh(new THREE.ConeGeometry(0.75, 2.8, 16, 1, true), proxBeamMat);
proxBeam.rotation.x = -Math.PI / 2;
proxBeam.position.set(0, 0.45, 2.25);
bikeRoot.add(proxBeam);

const obstacleMesh = new THREE.Mesh(
    new THREE.BoxGeometry(1.1, 0.9, 1.4),
    new THREE.MeshStandardMaterial({ color: 0xf43f5e, emissive: 0x881337, emissiveIntensity: 0.5 })
);
obstacleMesh.position.set(0, 0.45, 4.5);
obstacleMesh.visible = false;
bikeRoot.add(obstacleMesh);

// ==============================================================================
// 4. KINEMATICS, WELFORD 200ms ELESPA PACKET BUILDER & BACKEND STREAMING
// ==============================================================================
let speed = 34.0;
let gpsSpeed = 34.0;
let ecuSpeed = 34.0;
let throttle = 24.0;
let motorState = 3;
let rollDeg = 0.0;
let pitchDeg = 0.0;
let inclinePct = 0.0;
let proximityMm = 2000;
let presenceDetected = false;
let rollRisk = false;
let potholeBounce = 0.0;
let potholeActiveUntil = 0;
let bikePosX = 0.0;
let odometerM = 0.0;
let headingDeg = 45.0;

let axG = 0.0, ayG = 0.0, azG = 1.0, jerkMsss = 0.0, longAccelMss = 0.0;
let engineRpm = 3400, motorAmps = 14.0, batSoc = 84, batVolts = 53.4, batSpreadMv = 15;
let score = 100.0, penaltyTotal = 0.0, maxLeanDeg = 0.0, rollRiskEvents = 0, potholeRejectedCount = 0;
let currentManeuver = "NORMAL", currentConf = 0.98;
let currentProbs = { NORMAL: 0.96, HARSH_BRAKE: 0.01, AGGRESSIVE_ACCEL: 0.01, SHARP_TURN: 0.01, OVERSPEED: 0.01 };
let counts = { NORMAL: 0, HARSH_BRAKE: 0, AGGRESSIVE_ACCEL: 0, SHARP_TURN: 0, OVERSPEED: 0 };

const keys = { w: false, s: false, a: false, d: false, space: false };
let obstacleActive = false;
const HILL_LEVELS = [0.0, 8.5, -7.5];
let hillIdx = 0;

window.addEventListener("keydown", (e) => {
    if (currentPage !== "ride" || ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
    const k = e.key.toLowerCase();
    if (k === "w" || e.key === "ArrowUp") keys.w = true;
    if (k === "s" || e.key === "ArrowDown") keys.s = true;
    if (k === "a" || e.key === "ArrowLeft") keys.a = true;
    if (k === "d" || e.key === "ArrowRight") keys.d = true;
    if (k === " " || e.key === "Spacebar") { e.preventDefault(); keys.space = true; }
    if (k === "p") triggerPothole();
    if (k === "f") toggleObstacle();
    if (k === "h") cycleHill();
});
window.addEventListener("keyup", (e) => {
    const k = e.key.toLowerCase();
    if (k === "w" || e.key === "ArrowUp") keys.w = false;
    if (k === "s" || e.key === "ArrowDown") keys.s = false;
    if (k === "a" || e.key === "ArrowLeft") keys.a = false;
    if (k === "d" || e.key === "ArrowRight") keys.d = false;
    if (k === " " || e.key === "Spacebar") keys.space = false;
});

function triggerPothole() {
    potholeBounce = 0.18;
    azG = 2.55;
    potholeActiveUntil = performance.now() + 250;
    el("hud-pothole-pill").classList.remove("hidden");
    setTimeout(() => { potholeBounce = -0.08; }, 80);
    setTimeout(() => { potholeBounce = 0.0; }, 210);
    setTimeout(() => { el("hud-pothole-pill").classList.add("hidden"); }, 1800);
}

function toggleObstacle() {
    obstacleActive = !obstacleActive;
    obstacleMesh.visible = obstacleActive;
    proximityMm = obstacleActive ? 780 : 2000;
    presenceDetected = obstacleActive;
}

function cycleHill() {
    hillIdx = (hillIdx + 1) % HILL_LEVELS.length;
    inclinePct = HILL_LEVELS[hillIdx];
    showToast("Road Grade Changed", `BMP280 Road Gradient set to ${inclinePct.toFixed(1)}%`, "INFO");
}

// Online Welford StatBlock Collector for 200 ms Manual Windows
function makeAcc() { return { n: 0, mean: 0, m2: 0, min: Infinity, max: -Infinity, first: null, last: 0 }; }
function pushAcc(a, v) {
    a.n++;
    if (a.first === null) a.first = v;
    a.last = v;
    if (v < a.min) a.min = v;
    if (v > a.max) a.max = v;
    const d = v - a.mean;
    a.mean += d / a.n;
    a.m2 += d * (v - a.mean);
}
function finAcc(a, winMs = 200) {
    if (a.n === 0) return { min: 0, max: 0, mean: 0, stddev: 0, last: 0, slopePerSec: 0, windowMs: winMs, samples: 0, reserved: 0 };
    const std = a.n < 2 ? 0 : Math.sqrt(Math.max(0, a.m2 / (a.n - 1)));
    const slope = (a.last - a.first) / (winMs / 1000.0);
    return { min: a.min, max: a.max, mean: a.mean, stddev: std, last: a.last, slopePerSec: slope, windowMs: winMs, samples: a.n, reserved: 0 };
}

let welfordWindow = null;
function resetWelfordWindow() {
    welfordWindow = {
        ax: makeAcc(), ay: makeAcc(), az: makeAcc(),
        pitch: makeAcc(), roll: makeAcc(), tilt: makeAcc(),
        wspd: makeAcc(), lacc: makeAcc(), jerk: makeAcc(),
        rpm: makeAcc(), thr: makeAcc(), cur: makeAcc(),
    };
}
resetWelfordWindow();

let rideUptimeMs = 0;
let lastFrameSendMs = 0;
let sendInFlight = false;

async function sendManualElespaFrame() {
    if (!activeRideId || sendInFlight) return;
    sendInFlight = true;
    try {
        const w = welfordWindow;
        if (w.ax.n === 0) return;
        const rollSb = finAcc(w.roll, 200);
        const rRisk = Math.max(Math.abs(rollSb.min), Math.abs(rollSb.max)) > 26.0 ? 1 : 0;
        const speedSb = finAcc(w.wspd, 200);
        const thrSb = finAcc(w.thr, 1000);
        const rpmSb = finAcc(w.rpm, 1000);
        const curSb = finAcc(w.cur, 1000);
        const nowIso = new Date().toISOString();
        const vehId = currentUser?.vehicle_id || "HEV-ACTIVA-0401";

        const payload = {
            timestamp: nowIso,
            vehicle_id: vehId,
            trip_id: activeRideId,
            uptime_ms: rideUptimeMs,
            flags: 4,
            dynamics: {
                accelX: finAcc(w.ax, 200),
                accelY: finAcc(w.ay, 200),
                accelZ: finAcc(w.az, 200),
                pitchDeg: finAcc(w.pitch, 200),
                rollDeg: rollSb,
                tiltDeg: finAcc(w.tilt, 200),
                wheelSpeedKph: speedSb,
                longAccelMss: finAcc(w.lacc, 200),
                jerkMsss: finAcc(w.jerk, 200),
                wheelRpm: (speed / 3.6 / 1.256) * 60.0,
                odometerM: odometerM,
                wheelCircumM: 1.256,
                windowMs: 200,
                fields: 0x3F,
                rollRisk: rRisk,
            },
            engine: {
                rpm: rpmSb,
                throttlePercent: thrSb,
                mapKpa: { min: 52, max: 78, mean: 64, stddev: 2, last: 64, slopePerSec: 0, windowMs: 1000, samples: rpmSb.samples, reserved: 0 },
                timingAdvanceDeg: { min: 9, max: 14, mean: 11, stddev: 0.5, last: 11, slopePerSec: 0, windowMs: 1000, samples: rpmSb.samples, reserved: 0 },
                loadPercent: { min: 35, max: 85, mean: 48, stddev: 4, last: 48, slopePerSec: 0, windowMs: 1000, samples: rpmSb.samples, reserved: 0 },
                windowMs: 1000,
                fields: 0x01FF,
            },
            motor: {
                shaftRpm: { min: 0, max: 4000, mean: (speed / 84) * 3400, stddev: 20, last: (speed / 84) * 3400, slopePerSec: 0, windowMs: 1000, samples: curSb.samples, reserved: 0 },
                currentAmps: curSb,
                torqueNm: { min: -15, max: 45, mean: motorAmps * 0.5, stddev: 2, last: motorAmps * 0.5, slopePerSec: 0, windowMs: 1000, samples: curSb.samples, reserved: 0 },
                throttlePercent: thrSb,
                busVolts: batVolts,
                windowMs: 1000,
                fields: 0x7F,
                state: motorState,
                linkKind: 2,
            },
            navigation: {
                gpsSpeedKph: speedSb,
                ecuSpeedKph: speedSb,
                headingDeg: headingDeg,
                verticalInclinePct: inclinePct,
                gpsTotalDistanceKm: odometerM / 1000.0,
                fields: 0x03FF,
            },
            battery: {
                currentAmps: curSb,
                packVolts: batVolts,
                cellSpreadMv: batSpreadMv,
                socPercent: batSoc,
                fields: 0xFF,
            },
            status_event: {
                proximityMm: proximityMm,
                motorState: motorState,
                presenceDetected: presenceDetected ? 1 : 0,
                rollRisk: rRisk,
                fields: 0x7F,
            },
        };
        resetWelfordWindow();

        const res = await apiFetch("/api/v1/elespa/frame", {
            method: "POST",
            body: JSON.stringify(payload),
        });
        if (res.ok) {
            const d = await res.json();
            if (d.status === "WINDOW_EVALUATED") {
                const sv = d.state_vector;
                score = sv.current_safety_score;
                penaltyTotal = d.total_penalties;
                maxLeanDeg = d.max_lean_angle_deg;
                rollRiskEvents = d.roll_risk_events;
                potholeRejectedCount = d.pothole_shocks_rejected;
                currentManeuver = sv.classified_maneuver;
                currentConf = sv.maneuver_confidence;
                if (d.probabilities) currentProbs = d.probabilities;
                if (d.maneuver_counts) counts = d.maneuver_counts;
                el("hud-pothole-pill").classList.toggle("hidden", !sv.pothole_rejected);
                el("hud-classifier-source").innerText = "PYTORCH BI-LSTM (LIVE)";

                if (d.alerts && d.alerts.length > 0) {
                    d.alerts.forEach((al) => showToast(al.title, al.message, al.severity));
                    refreshUnreadCount();
                }
            }
        }
    } catch (_) {
    } finally {
        sendInFlight = false;
    }
}

// ==============================================================================
// 5. START / END MANUAL RIDE & WEBSOCKET AUTOMATED MODE
// ==============================================================================
el("btn-start-ride").addEventListener("click", async () => {
    if (!authToken) return;
    isManualMode = true;
    el("mode-icon").innerText = "🎮";
    el("mode-text").innerText = "Mode: Manual Rider (WASD)";
    const res = await apiFetch("/api/v1/rides/start", { method: "POST" });
    if (!res.ok) return showToast("Error", "Could not start ride session.", "DANGER");
    const data = await res.json();
    activeRideId = data.trip_id;
    resetWelfordWindow();
    score = 100.0; penaltyTotal = 0.0; maxLeanDeg = 0.0; rollRiskEvents = 0; potholeRejectedCount = 0;
    counts = { NORMAL: 0, HARSH_BRAKE: 0, AGGRESSIVE_ACCEL: 0, SHARP_TURN: 0, OVERSPEED: 0 };

    el("ride-status-dot").className = "w-3 h-3 rounded-full bg-rose-500 animate-ping";
    el("ride-session-label").innerText = "LIVE RECORDING TO PYTORCH AI";
    el("active-trip-pill").innerText = activeRideId;
    el("active-trip-pill").classList.remove("hidden");
    el("btn-start-ride").classList.add("hidden");
    el("btn-end-ride").classList.remove("hidden");

    showToast("Ride Started", `Recording ${activeRideId}. Drive with W / A / S / D / P!`, "SUCCESS");
    refreshUnreadCount();
});

async function endManualRide(openAnalytics = true) {
    if (!activeRideId) return;
    const endedId = activeRideId;
    activeRideId = null;

    el("ride-status-dot").className = "w-3 h-3 rounded-full bg-slate-500";
    el("ride-session-label").innerText = "Free-Ride Practice (Not Recording)";
    el("active-trip-pill").classList.add("hidden");
    el("btn-start-ride").classList.remove("hidden");
    el("btn-end-ride").classList.add("hidden");

    try {
        const res = await apiFetch(`/api/v1/rides/${endedId}/end`, { method: "POST" });
        if (res.ok) {
            const d = await res.json();
            showToast(
                `Ride Saved — Grade ${d.summary.safety_grade}`,
                `Final Score: ${d.summary.final_safety_score}/100. Analytics & PDF report ready.`,
                "SUCCESS"
            );
            refreshUnreadCount();
            if (openAnalytics) {
                navigateTo("analytics");
                setTimeout(() => inspectTripAnalytics(endedId), 200);
            }
        }
    } catch (_) {}
}

el("btn-end-ride").addEventListener("click", () => endManualRide(true));

el("btn-toggle-mode").addEventListener("click", () => {
    isManualMode = !isManualMode;
    el("mode-icon").innerText = isManualMode ? "🎮" : "🤖";
    el("mode-text").innerText = isManualMode ? "Mode: Manual Rider (WASD)" : "Mode: Automated Stream";
    if (!isManualMode) connectAutoWebSocket();
});

el("btn-toggle-cam").addEventListener("click", () => {
    camMode = (camMode + 1) % 4;
    const labels = ["🎥 Cam: Chase View", "🎥 Cam: Side Lean Cam", "🎥 Cam: Rider POV", "🎥 Cam: Top-Down"];
    el("btn-toggle-cam").innerText = labels[camMode];
});

let autoWs = null;
let lastWsMs = 0;
function connectAutoWebSocket() {
    if (autoWs && autoWs.readyState <= 1) return;
    try {
        autoWs = new WebSocket(getWsUrl("TRIP-2W-LIVE"));
        autoWs.onmessage = (event) => {
            if (isManualMode) return;
            const msg = JSON.parse(event.data);
            if (msg.type !== "TELEMETRY_UPDATE") return;
            lastWsMs = performance.now();
            const f = msg.frame;
            if (f) {
                speed = f.speed_kmh; gpsSpeed = f.gps_speed_kmh; ecuSpeed = f.ecu_speed_kmh;
                throttle = f.throttle_pct; motorState = f.motor_state;
                rollDeg = f.roll_deg; pitchDeg = f.pitch_deg; inclinePct = f.incline_pct;
                proximityMm = f.proximity_mm; presenceDetected = f.presence_detected; rollRisk = f.roll_risk;
                axG = f.accel_x_g; ayG = f.accel_y_g; azG = f.accel_z_g; jerkMsss = f.jerk_msss;
                engineRpm = f.engine_rpm; motorAmps = f.motor_amps;
                batSoc = f.battery_soc; batVolts = f.battery_volts; batSpreadMv = f.battery_spread_mv;
            }
            if (msg.evaluation) {
                const sv = msg.evaluation.state_vector;
                score = sv.current_safety_score;
                penaltyTotal = msg.evaluation.total_penalties;
                maxLeanDeg = msg.evaluation.max_lean_angle_deg;
                rollRiskEvents = msg.evaluation.roll_risk_events;
                potholeRejectedCount = msg.evaluation.pothole_shocks_rejected;
                currentManeuver = sv.classified_maneuver;
                currentConf = sv.maneuver_confidence;
                if (msg.evaluation.probabilities) currentProbs = msg.evaluation.probabilities;
                if (msg.evaluation.maneuver_counts) counts = msg.evaluation.maneuver_counts;
            }
            updateCockpitUI();
        };
        autoWs.onclose = () => { autoWs = null; };
    } catch (_) {}
}

// ==============================================================================
// 6. MANUAL & AUTOPILOT PHYSICS LOOP (60 FPS -> 5 Hz WELFORD API STREAM)
// ==============================================================================
let targetSpeed = 34.0;
let leanTarget = 0.0;
let localAutoTimer = 0.0;

function stepScooterPhysics(dt) {
    const prevAccel = longAccelMss;

    const vMps = speed / 3.6;
    let desiredAcc = 0.0;

    if (isManualMode) {
        if (keys.w) {
            throttle = Math.min(100, throttle + 65 * dt);
            const maxLaunch = Math.max(2.2, 3.7 - 0.095 * vMps);
            const topHeadroom = Math.max(0, Math.min(1, (84.0 - speed) / 4.0));
            desiredAcc = maxLaunch * topHeadroom;
            motorState = 3;
        } else if (keys.s || keys.space) {
            throttle = 10.2;
            desiredAcc = speed > 0.2 ? -5.2 : 0.0;
            motorState = speed > 0.2 ? 5 : 0;
        } else {
            // Natural aerodynamic & rolling resistance coasting (no brake applied)
            throttle += (10.2 - throttle) * Math.min(1, dt * 6);
            motorState = speed > 1.0 ? 3 : 0;
            desiredAcc = speed > 0.2 ? -(0.28 + 0.0014 * vMps * vMps) : 0.0;
        }
        targetSpeed = speed;

        if (keys.a) leanTarget = Math.max(-31, leanTarget - 68 * dt);
        else if (keys.d) leanTarget = Math.min(31, leanTarget + 68 * dt);
        else leanTarget *= 0.85;
    } else {
        localAutoTimer = (localAutoTimer + dt) % 28.0;
        if (localAutoTimer < 6) { targetSpeed = 36; throttle = 24; leanTarget = 0; motorState = 3; }
        else if (localAutoTimer < 10) { targetSpeed = 72; throttle = 90; leanTarget = 0; motorState = 3; }
        else if (localAutoTimer < 14) { targetSpeed = 48; throttle = 36; leanTarget = 27; motorState = 3; }
        else if (localAutoTimer < 18) { targetSpeed = 12; throttle = 10.2; leanTarget = 0; motorState = 5; }
        else { targetSpeed = 38; throttle = 22; leanTarget = -6; motorState = 3; }

        const tMps = targetSpeed / 3.6;
        const rawAcc = (tMps - vMps) / Math.max(dt, 0.016);
        desiredAcc = Math.max(-6.0, Math.min(3.6, rawAcc));
    }

    desiredAcc = Math.max(-6.0, Math.min(3.6, desiredAcc));
    longAccelMss = 0.72 * longAccelMss + 0.28 * desiredAcc;
    speed = Math.max(0, Math.min(84, (vMps + longAccelMss * dt) * 3.6));
    gpsSpeed = Math.max(0, speed + (Math.random() - 0.5) * 0.45);
    ecuSpeed = speed;
    odometerM += (speed / 3.6) * dt;
    rideUptimeMs += Math.round(dt * 1000);

    rollDeg += (leanTarget - rollDeg) * Math.min(1, dt * 8);
    const slopeDeg = Math.atan(inclinePct / 100.0) * (180 / Math.PI);
    pitchDeg += ((slopeDeg + Math.max(-9.5, Math.min(7.5, longAccelMss * 1.35))) - pitchDeg) * Math.min(1, dt * 8);

    const rollRad = (rollDeg * Math.PI) / 180;
    const pitchRad = (pitchDeg * Math.PI) / 180;
    headingDeg = (headingDeg + ((9.81 * Math.tan(rollRad)) / Math.max(speed / 3.6, 3.0)) * (180 / Math.PI) * dt) % 360;

    axG = (longAccelMss / 9.80665) - Math.sin(pitchRad) * 0.5;
    ayG = 0.35 * Math.sin(rollRad);
    potholeBounce *= 0.85;
    azG = Math.cos(rollRad) * Math.cos(pitchRad) + (performance.now() < potholeActiveUntil ? 1.35 : 0.0);
    const aMag = Math.max(1e-4, Math.hypot(axG, ayG, azG));
    const tiltDeg = Math.acos(Math.max(-1, Math.min(1, azG / aMag))) * (180 / Math.PI);
    jerkMsss = (longAccelMss - prevAccel) / Math.max(dt, 0.016);

    rollRisk = Math.abs(rollDeg) > 26.0;
    engineRpm = speed < 1.0 ? 1480 : Math.min(7200, 3000 + speed * 36 + (throttle - 10.2) * 20);
    motorAmps = motorState === 5 ? Math.min(26, Math.abs(longAccelMss) * 4.2) : (throttle / 100) * 62;

    if (welfordWindow) {
        pushAcc(welfordWindow.ax, axG);
        pushAcc(welfordWindow.ay, ayG);
        pushAcc(welfordWindow.az, azG);
        pushAcc(welfordWindow.pitch, pitchDeg);
        pushAcc(welfordWindow.roll, rollDeg);
        pushAcc(welfordWindow.tilt, tiltDeg);
        pushAcc(welfordWindow.wspd, speed);
        pushAcc(welfordWindow.lacc, longAccelMss);
        pushAcc(welfordWindow.jerk, jerkMsss);
        pushAcc(welfordWindow.rpm, engineRpm);
        pushAcc(welfordWindow.thr, throttle);
        pushAcc(welfordWindow.cur, motorAmps);
    }

    // If not recording to backend, show local responsive feedback
    if (!activeRideId) {
        el("hud-classifier-source").innerText = "PRACTICE PREVIEW";
        maxLeanDeg = Math.max(maxLeanDeg, Math.abs(rollDeg));
        if (longAccelMss < -3.8 && motorState === 5) { currentManeuver = "HARSH_BRAKE"; currentConf = 0.94; }
        else if (longAccelMss > 2.4 && throttle > 75) { currentManeuver = "AGGRESSIVE_ACCEL"; currentConf = 0.92; }
        else if (Math.abs(rollDeg) > 19) { currentManeuver = "SHARP_TURN"; currentConf = 0.91; }
        else if (speed > 60) { currentManeuver = "OVERSPEED"; currentConf = 0.93; }
        else { currentManeuver = "NORMAL"; currentConf = 0.97; }
    } else if (performance.now() - lastFrameSendMs >= 200) {
        lastFrameSendMs = performance.now();
        sendManualElespaFrame();
    }

    updateCockpitUI();
}

function updateCockpitUI() {
    const isBraking = motorState === 5;
    el("hud-speed").innerText = speed.toFixed(1);
    el("hud-gps-speed").innerText = gpsSpeed.toFixed(1);
    el("hud-ecu-speed").innerText = ecuSpeed.toFixed(1);
    el("hud-throttle").innerText = `${Math.round(throttle)}%`;
    el("hud-brake").innerText = isBraking ? "REGEN ON" : "OFF";
    el("hud-brake").className = isBraking ? "font-mono font-bold text-rose-400" : "font-mono font-bold text-slate-500";
    el("hud-roll").innerText = `${rollDeg.toFixed(1)}°`;
    el("hud-incline").innerText = `${inclinePct.toFixed(1)}%`;

    el("hud-prox").innerText = `${proximityMm} mm`;
    el("hud-prox").className = presenceDetected ? "text-rose-400 font-bold" : "text-emerald-400";
    el("hud-roll-risk-pill").classList.toggle("hidden", !rollRisk);

    tailMat.color.setHex(isBraking ? 0xff1e1e : 0x991b1b);
    tailLight.scale.set(isBraking ? 1.2 : 1.0, isBraking ? 1.5 : 1.0, 1.0);
    proxBeamMat.color.setHex(presenceDetected ? 0xf43f5e : 0x10b981);
    proxBeamMat.opacity = presenceDetected ? 0.30 : 0.08;

    const labelMap = {
        NORMAL: ["🛵", "NORMAL CRUISE", "text-emerald-400", "border-emerald-500/40"],
        HARSH_BRAKE: ["⚠️", "HARSH BRAKING", "text-rose-400", "border-rose-500 flash-danger"],
        AGGRESSIVE_ACCEL: ["🚀", "AGGRESSIVE ACCEL", "text-amber-400", "border-amber-500 flash-warning"],
        SHARP_TURN: ["🔄", "SHARP LEAN / SWERVE", "text-purple-400", "border-purple-500 flash-warning"],
        OVERSPEED: ["💨", "OVERSPEEDING", "text-cyan-400", "border-cyan-500 flash-warning"],
    };
    const [icon, title, colorCls, borderCls] = labelMap[currentManeuver] || labelMap.NORMAL;
    el("hud-maneuver-icon").innerText = icon;
    el("hud-maneuver-title").innerText = title;
    el("hud-maneuver-title").className = `text-sm font-extrabold ${colorCls}`;
    el("hud-maneuver-badge").className = `bg-slate-950/85 backdrop-blur-md border rounded-xl px-4 py-2.5 shadow-xl transition-all duration-300 flex items-center gap-3 text-white ${borderCls}`;

    el("maneuver-icon").innerText = icon;
    el("maneuver-title").innerText = title;
    el("confidence-display").innerText = `${(currentConf * 100).toFixed(1)}%`;
    el("jerk-display").innerText = `${jerkMsss.toFixed(2)} m/s³`;

    for (const cls of ["NORMAL", "HARSH_BRAKE", "AGGRESSIVE_ACCEL", "SHARP_TURN", "OVERSPEED"]) {
        const p = Math.round((currentProbs[cls] || 0) * 100);
        const bar = el(`prob-${cls}`), txt = el(`prob-txt-${cls}`);
        if (bar) bar.style.width = `${p}%`;
        if (txt) txt.innerText = `${p}%`;
    }

    el("score-display").innerText = score.toFixed(1);
    el("penalty-display").innerText = `${penaltyTotal.toFixed(1)} pts`;
    el("max-lean-display").innerText = `${maxLeanDeg.toFixed(1)}°`;
    el("score-ring").style.strokeDashoffset = 264 - (score / 100) * 264;

    if (score >= 90) {
        el("score-ring").setAttribute("class", "text-emerald-500 fill-transparent");
        el("risk-level-badge").innerText = "CALM";
        el("safety-grade-badge").innerText = "Grade A+";
    } else if (score >= 75) {
        el("score-ring").setAttribute("class", "text-amber-500 fill-transparent");
        el("risk-level-badge").innerText = "CAUTION";
        el("safety-grade-badge").innerText = "Grade B";
    } else if (score >= 50) {
        el("score-ring").setAttribute("class", "text-orange-500 fill-transparent");
        el("risk-level-badge").innerText = "AGGRESSIVE";
        el("safety-grade-badge").innerText = "Grade C";
    } else {
        el("score-ring").setAttribute("class", "text-rose-500 fill-transparent");
        el("risk-level-badge").innerText = "CRITICAL";
        el("safety-grade-badge").innerText = "Grade F";
    }

    const stressVal = Math.min(10.0, 1.0 + ((counts.HARSH_BRAKE * 1.5 + counts.AGGRESSIVE_ACCEL * 1.2 + counts.SHARP_TURN * 1.0 + rollRiskEvents * 0.8) * 0.4));
    el("stress-index-text").innerText = `${stressVal.toFixed(1)} / 10.0`;
    el("stress-bar").style.width = `${stressVal * 10}%`;
    el("bat-pack-display").innerText = `${batVolts.toFixed(1)} V (${batSoc}%)`;
    el("bat-spread-display").innerText = `${batSpreadMv} mV`;
    el("eng-rpm-display").innerText = `${Math.round(engineRpm)} RPM`;
    el("mot-amps-display").innerText = `${motorAmps.toFixed(1)} A`;
    el("pothole-cnt-display").innerText = String(potholeRejectedCount);
    el("roll-cnt-display").innerText = String(rollRiskEvents);

    el("speed-value").innerText = speed.toFixed(1);
    el("lean-value").innerText = `${rollDeg.toFixed(1)}°`;
    el("pitch-value").innerText = `${pitchDeg.toFixed(1)}°`;
    el("throttle-value").innerText = `${Math.round(throttle)}%`;
    el("throttle-bar").style.width = `${Math.min(100, Math.round(throttle))}%`;
    el("brake-led").innerText = { 0: "kIdle", 3: "kRun", 5: "kBrake" }[motorState] || "kRun";

    el("cnt-normal").innerText = counts.NORMAL;
    el("cnt-brake").innerText = counts.HARSH_BRAKE;
    el("cnt-accel").innerText = counts.AGGRESSIVE_ACCEL;
    el("cnt-turn").innerText = counts.SHARP_TURN;
    el("cnt-speed").innerText = counts.OVERSPEED;
}

const imuChart = new Chart(el("imuChart").getContext("2d"), {
    type: "line",
    data: {
        labels: Array(45).fill(""),
        datasets: [
            { label: "ax", data: Array(45).fill(0), borderColor: "#3b82f6", borderWidth: 2, pointRadius: 0, tension: 0.3 },
            { label: "ay", data: Array(45).fill(0), borderColor: "#a855f7", borderWidth: 2, pointRadius: 0, tension: 0.3 },
            { label: "az", data: Array(45).fill(1), borderColor: "#10b981", borderWidth: 1.8, pointRadius: 0, tension: 0.3 },
            { label: "roll/10", data: Array(45).fill(0), borderColor: "#fbbf24", borderWidth: 1.5, borderDash: [4, 3], pointRadius: 0, tension: 0.3 },
        ],
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 0 },
        scales: { x: { display: false }, y: { min: -2.0, max: 3.2, grid: { color: "rgba(56,189,248,0.18)" }, ticks: { color: "#94a3b8", font: { size: 10 } } } },
        plugins: { legend: { display: false } },
    },
});

let chartTick = 0;
let lastAnimTime = performance.now();
function animate(now) {
    requestAnimationFrame(animate);
    const dt = Math.min((now - lastAnimTime) / 1000, 0.1);
    lastAnimTime = now;

    if (currentPage === "ride") {
        if (isManualMode || (now - lastWsMs > 2000)) {
            stepScooterPhysics(dt);
        }
        chartTick++;
        if (chartTick % 3 === 0) {
            imuChart.data.datasets[0].data.shift(); imuChart.data.datasets[0].data.push(axG);
            imuChart.data.datasets[1].data.shift(); imuChart.data.datasets[1].data.push(ayG);
            imuChart.data.datasets[2].data.shift(); imuChart.data.datasets[2].data.push(azG);
            imuChart.data.datasets[3].data.shift(); imuChart.data.datasets[3].data.push(rollDeg / 10.0);
            imuChart.update();
        }

        const roadAdvance = (speed / 3.6) * dt * 1.6;
        dashGroup.children.forEach((d) => { d.position.z -= roadAdvance; if (d.position.z < -280) d.position.z += 560; });
        pylonGroup.children.forEach((p) => { p.position.z -= roadAdvance; if (p.position.z < -260) p.position.z += 520; });

        const rollRad = (rollDeg * Math.PI) / 180;
        const pitchRad = (pitchDeg * Math.PI) / 180;
        bikePosX = Math.max(-4.8, Math.min(4.8, bikePosX + Math.sin(rollRad) * (speed / 3.6) * 0.25 * dt));

        bikeRoot.position.set(bikePosX, Math.max(-0.08, potholeBounce), 0);
        bikeLeanGroup.rotation.z = -rollRad;
        bikeLeanGroup.rotation.x = -pitchRad;
        bikeRoot.rotation.y = rollRad * 0.22;
        steerGroup.rotation.y = rollRad * 0.35;

        const wheelSpin = ((speed / 3.6) / 0.22) * dt;
        frontWheel.rotation.x += wheelSpin;
        rearWheel.rotation.x += wheelSpin;

        if (camMode === 0) {
            camera.position.x += (bikePosX * 0.65 - camera.position.x) * 0.1;
            camera.position.y = 2.3; camera.position.z = -4.9;
            camera.lookAt(bikePosX * 0.4, 0.9, 5.0);
        } else if (camMode === 1) {
            camera.position.set(bikePosX + 3.4, 1.5, -0.6);
            camera.lookAt(bikePosX, 0.75, 0.4);
        } else if (camMode === 2) {
            camera.position.set(bikePosX, 1.45, 0.25);
            camera.lookAt(bikePosX + Math.sin(rollRad) * 1.5, 1.1, 10.0);
        } else {
            camera.position.set(bikePosX, 11.5, -1.5);
            camera.lookAt(bikePosX, 0, 3.0);
        }
        renderer.render(scene, camera);
    }
}
requestAnimationFrame(animate);

// Quick Trigger Buttons
el("btn-trigger-normal").addEventListener("click", () => { isManualMode = true; keys.w = keys.s = keys.a = keys.d = keys.space = false; speed = 34.0; gpsSpeed = 34.0; ecuSpeed = 34.0; longAccelMss = 0.0; targetSpeed = 34.0; leanTarget = 0.0; motorState = 3; throttle = 22.0; });
el("btn-trigger-brake").addEventListener("click", () => { isManualMode = true; keys.s = true; setTimeout(() => { keys.s = false; }, 2000); });
el("btn-trigger-accel").addEventListener("click", () => { isManualMode = true; keys.w = true; setTimeout(() => { keys.w = false; }, 2200); });
el("btn-trigger-turn").addEventListener("click", () => { isManualMode = true; keys.a = true; setTimeout(() => { keys.a = false; }, 1800); });
el("btn-trigger-pothole").addEventListener("click", triggerPothole);
el("btn-trigger-prox").addEventListener("click", toggleObstacle);
el("btn-trigger-hill").addEventListener("click", cycleHill);
el("btn-reset").addEventListener("click", () => { bikePosX = 0; rollDeg = 0; pitchDeg = 0; speed = 34.0; gpsSpeed = 34.0; ecuSpeed = 34.0; longAccelMss = 0.0; targetSpeed = 34.0; leanTarget = 0.0; motorState = 3; throttle = 22.0; });

// ==============================================================================
// 7. MY RIDES, ANALYTICS, ALERTS & PROFILE PAGES
// ==============================================================================
async function loadMyTrips() {
    if (!authToken) return;
    const res = await apiFetch("/api/v1/rides/my-trips");
    if (!res.ok) return;
    const trips = await res.json();
    const tbody = el("trips-table-body");
    tbody.innerHTML = "";

    if (trips.length === 0) {
        tbody.innerHTML = `<tr><td colspan="8" class="py-8 text-center text-t-muted">No recorded rides yet. Go to <b>Ride Studio</b> and click <b>Start Recorded Ride</b>!</td></tr>`;
        return;
    }

    trips.forEach((t) => {
        const tr = document.createElement("tr");
        tr.className = "hover:bg-white/5 transition";
        tr.innerHTML = `
            <td class="py-3 pr-4 font-mono font-bold text-t-accent">${t.trip_id}</td>
            <td class="py-3 pr-4 font-mono text-t-secondary">${t.vehicle_id}</td>
            <td class="py-3 pr-4"><span class="px-2 py-0.5 rounded text-[10px] font-bold ${t.status === "ACTIVE" ? "bg-emerald-500/20 text-emerald-400" : "bg-cyan-500/15 text-cyan-300"}">${t.status}</span></td>
            <td class="py-3 pr-4 text-t-secondary">${t.duration_minutes.toFixed(1)} min</td>
            <td class="py-3 pr-4 text-t-secondary">${t.total_distance_km.toFixed(2)} km</td>
            <td class="py-3 pr-4 font-bold text-t-primary">${t.final_score.toFixed(1)} (${t.safety_grade})</td>
            <td class="py-3 pr-4 font-mono text-purple-400">${t.max_lean_angle_deg.toFixed(1)}°</td>
            <td class="py-3 text-right space-x-1.5">
                <button data-inspect="${t.trip_id}" class="px-2.5 py-1 rounded-lg theme-card-elevated text-t-primary font-semibold hover:opacity-80">Analyze</button>
                <a href="${getApiBase()}/api/v1/trips/${t.trip_id}/report.pdf" target="_blank" class="inline-block px-2.5 py-1 rounded-lg theme-btn-primary font-semibold">PDF</a>
            </td>`;
        tbody.appendChild(tr);
    });

    tbody.querySelectorAll("[data-inspect]").forEach((b) => {
        b.addEventListener("click", () => inspectTripAnalytics(b.dataset.inspect));
    });
}

el("btn-refresh-trips").addEventListener("click", loadMyTrips);

async function inspectTripAnalytics(tripId) {
    const res = await apiFetch(`/api/v1/rides/${tripId}/analytics`);
    if (!res.ok) return showToast("Info", "No saved analytics available for this ride yet.", "INFO");
    const data = await res.json();
    el("trip-detail-panel").classList.remove("hidden");
    el("detail-trip-title").innerText = `${tripId} — Score ${data.summary.final_safety_score}/100 (Grade ${data.summary.safety_grade})`;

    el("btn-detail-pdf").onclick = () => window.open(`${getApiBase()}/api/v1/trips/${tripId}/report.pdf`, "_blank");
    el("btn-detail-json").onclick = () => {
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a"); a.href = url; a.download = `${tripId}_analytics.json`; a.click();
    };

    const advList = el("detail-advisories");
    advList.innerHTML = data.summary.coaching_advisories.map((a) => `<li>• ${a}</li>`).join("");

    // Render 3 Chart.js graphs
    if (analyticsCharts.score) analyticsCharts.score.destroy();
    if (analyticsCharts.speed) analyticsCharts.speed.destroy();
    if (analyticsCharts.donut) analyticsCharts.donut.destroy();

    const labels = data.score_timeline.map((_, i) => `W${i + 1}`);
    analyticsCharts.score = new Chart(el("chart-score-timeline"), {
        type: "line",
        data: { labels, datasets: [{ label: "Safety Score", data: data.score_timeline.map((s) => s.score), borderColor: "#10b981", backgroundColor: "rgba(16,185,129,0.15)", fill: true, tension: 0.3 }] },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 100 } } },
    });

    const kLabels = data.kinematic_series.map((_, i) => `W${i + 1}`);
    analyticsCharts.speed = new Chart(el("chart-speed-lean"), {
        type: "line",
        data: {
            labels: kLabels,
            datasets: [
                { label: "Speed (km/h)", data: data.kinematic_series.map((k) => k.speed_kmh), borderColor: "#06b6d4", tension: 0.3 },
                { label: "Peak Lean (°)", data: data.kinematic_series.map((k) => k.peak_roll_deg), borderColor: "#a855f7", tension: 0.3 },
            ],
        },
        options: { responsive: true, maintainAspectRatio: false },
    });

    const mCounts = data.summary.total_maneuvers || {};
    analyticsCharts.donut = new Chart(el("chart-maneuver-donut"), {
        type: "doughnut",
        data: {
            labels: Object.keys(mCounts),
            datasets: [{ data: Object.values(mCounts), backgroundColor: ["#10b981", "#f43f5e", "#f59e0b", "#a855f7", "#06b6d4"] }],
        },
        options: { responsive: true, maintainAspectRatio: false },
    });

    const evBody = el("detail-events-body");
    evBody.innerHTML = data.events.length === 0
        ? `<tr><td colspan="6" class="py-4 text-center text-t-muted">Zero unsafe maneuver events detected!</td></tr>`
        : data.events.map((ev) => `
            <tr>
                <td class="py-2 pr-4 font-mono text-t-muted">${new Date(ev.timestamp).toLocaleTimeString()}</td>
                <td class="py-2 pr-4 font-bold text-t-primary">${ev.maneuver_type}</td>
                <td class="py-2 pr-4 font-mono text-t-accent">${(ev.confidence * 100).toFixed(1)}%</td>
                <td class="py-2 pr-4">${ev.speed_kmh} km/h</td>
                <td class="py-2 pr-4">${ev.peak_accel} m/s²</td>
                <td class="py-2 pr-4 text-rose-400 font-bold">-${ev.penalty_points} pts</td>
            </tr>`).join("");
}

// Notifications Center
async function refreshUnreadCount() {
    if (!authToken) return;
    try {
        const res = await apiFetch("/api/v1/notifications");
        if (!res.ok) return;
        const d = await res.json();
        notificationsCache = d.notifications || [];
        const badge = el("nav-unread-badge");
        badge.innerText = String(d.unread_count || 0);
        badge.classList.toggle("hidden", !d.unread_count);
    } catch (_) {}
}

async function loadNotifications() {
    await refreshUnreadCount();
    renderNotifications();
}

function renderNotifications() {
    const list = el("notifications-list");
    const items = activeAlertFilter === "ALL"
        ? notificationsCache
        : notificationsCache.filter((n) => n.severity === activeAlertFilter);

    if (items.length === 0) {
        list.innerHTML = `<div class="theme-card rounded-2xl p-8 text-center text-xs text-t-muted">No notifications in this category yet.</div>`;
        return;
    }

    const sevColors = {
        DANGER: "border-l-4 border-rose-500 text-rose-400",
        WARNING: "border-l-4 border-amber-500 text-amber-400",
        SUCCESS: "border-l-4 border-emerald-500 text-emerald-400",
        INFO: "border-l-4 border-cyan-500 text-cyan-400",
    };

    list.innerHTML = "";
    items.forEach((n) => {
        const div = document.createElement("div");
        div.className = `theme-card rounded-xl p-4 flex flex-wrap items-center justify-between gap-3 ${sevColors[n.severity] || sevColors.INFO}`;
        div.innerHTML = `
            <div>
                <div class="flex items-center gap-2">
                    <span class="text-xs font-extrabold">${n.title}</span>
                    ${!n.is_read ? `<span class="px-1.5 py-0.2 rounded bg-rose-500 text-white text-[9px] font-bold">NEW</span>` : ""}
                </div>
                <p class="text-xs text-t-secondary mt-1">${n.message}</p>
                <span class="text-[10px] font-mono text-t-muted">${n.created_at ? new Date(n.created_at).toLocaleString() : ""}</span>
            </div>
            ${n.trip_id ? `<button data-go-trip="${n.trip_id}" class="px-3 py-1.5 rounded-lg theme-card-elevated text-t-primary text-xs font-semibold">Inspect Ride →</button>` : ""}`;
        list.appendChild(div);
    });

    list.querySelectorAll("[data-go-trip]").forEach((btn) => {
        btn.addEventListener("click", () => {
            navigateTo("analytics");
            setTimeout(() => inspectTripAnalytics(btn.dataset.goTrip), 200);
        });
    });
}

document.querySelectorAll(".alert-filter").forEach((btn) => {
    btn.addEventListener("click", () => {
        activeAlertFilter = btn.dataset.sev;
        document.querySelectorAll(".alert-filter").forEach((b) => b.classList.remove("theme-nav-active"));
        btn.classList.add("theme-nav-active");
        renderNotifications();
    });
});

el("btn-mark-read").addEventListener("click", async () => {
    await apiFetch("/api/v1/notifications/read-all", { method: "POST" });
    await loadNotifications();
});

// Profile & AI Lab
async function loadModelInfo() {
    try {
        const res = await apiFetch("/api/v1/elespa/model-info");
        if (!res.ok) return;
        const info = await res.json();
        const m = info.evaluation_metrics;
        if (m && m.pytorch_bilstm) {
            el("lab-f1").innerText = `${(m.pytorch_bilstm.test_macro_f1 * 100).toFixed(2)}%`;
            el("lab-rf-f1").innerText = `${(m.random_forest_baseline.test_macro_f1 * 100).toFixed(2)}%`;
            el("lab-pothole-fa").innerText = `${(m.pytorch_bilstm.pothole_false_alarm_rate * 100).toFixed(2)}%`;
            el("lab-latency").innerText = `${m.pytorch_bilstm.mean_inference_ms} ms`;
        }
    } catch (_) {}
}

async function loadProfileAndLab() {
    await loadModelInfo();
    if (!authToken) return;
    const res = await apiFetch("/api/v1/auth/me");
    if (!res.ok) return;
    const d = await res.json();
    currentUser = d.user;
    localStorage.setItem("elespa_user", JSON.stringify(currentUser));
    el("prof-vehicle").value = currentUser.vehicle_id;
    el("prof-model").value = currentUser.scooter_model;
    el("prof-stat-trips").innerText = d.career_stats.total_trips;
    el("prof-stat-score").innerText = d.career_stats.avg_safety_score;
    el("prof-stat-dist").innerText = `${d.career_stats.total_distance_km} km`;
    el("prof-stat-lean").innerText = `${d.career_stats.max_lean_deg}°`;
}

document.querySelectorAll("[data-pick-theme]").forEach((btn) => {
    btn.addEventListener("click", () => applyTheme(btn.dataset.pickTheme, true));
});

el("form-profile").addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await apiFetch("/api/v1/auth/preferences", {
        method: "PATCH",
        body: JSON.stringify({
            vehicle_id: el("prof-vehicle").value,
            scooter_model: el("prof-model").value,
            preferred_theme: currentTheme,
        }),
    });
    if (res.ok) {
        const d = await res.json();
        currentUser = d.user;
        localStorage.setItem("elespa_user", JSON.stringify(currentUser));
        el("nav-user-veh").innerText = currentUser.vehicle_id;
        showToast("Profile Updated", "Scooter identity & theme saved.", "SUCCESS");
    }
});

// Boot Application
applyTheme(currentTheme, false);
updateAuthUI();
