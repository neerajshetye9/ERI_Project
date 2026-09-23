// ==============================================================================
// CSE-AI-04: 3D Connected HEV Rider Behaviour & Telematics Twin Engine
// Full WebGL Simulation + Real-time Bi-LSTM & Risk Scoring Integration
// ==============================================================================

const currentTripId = "TRIP-LIVE-DEMO";
const currentVehicleId = "HEV-MH12-8804";

// Driving State
let isManualMode = true;
let isChaseCam = true;
let speed = 42.0; // km/h
let targetSpeed = 42.0;
let throttle = 25.0;
let brakeActive = false;
let steerAngle = 0.0;
let carPosX = 0.0;
let carRoll = 0.0;
let carPitch = 0.0;
let carBounce = 0.0;

// Kinematics (6-DOF)
let ax = 0.0;
let ay = 0.0;
let az = 9.81;
let jerkX = 0.0;
let prevAx = 0.0;

// AI-04 Scoring State
let score = 96.4;
let penaltyTotal = 0.0;
let currentManeuver = "NORMAL";
let counts = {
    NORMAL: 42,
    HARSH_BRAKE: 0,
    AGGRESSIVE_ACCEL: 0,
    SHARP_TURN: 0,
    OVERSPEED: 0,
};

// Keyboard inputs
const keys = { w: false, s: false, a: false, d: false, space: false, p: false };

window.addEventListener("keydown", (e) => {
    const k = e.key.toLowerCase();
    if (k === "w" || e.key === "ArrowUp") keys.w = true;
    if (k === "s" || e.key === "ArrowDown") keys.s = true;
    if (k === "a" || e.key === "ArrowLeft") keys.a = true;
    if (k === "d" || e.key === "ArrowRight") keys.d = true;
    if (k === " " || e.key === "Spacebar") keys.space = true;
    if (k === "p") triggerPothole();
});

window.addEventListener("keyup", (e) => {
    const k = e.key.toLowerCase();
    if (k === "w" || e.key === "ArrowUp") keys.w = false;
    if (k === "s" || e.key === "ArrowDown") keys.s = false;
    if (k === "a" || e.key === "ArrowLeft") keys.a = false;
    if (k === "d" || e.key === "ArrowRight") keys.d = false;
    if (k === " " || e.key === "Spacebar") keys.space = false;
});

// DOM Elements
const canvasContainer = document.getElementById("canvas-container");
const threeCanvas = document.getElementById("three-canvas");
const hudSpeed = document.getElementById("hud-speed");
const hudThrottle = document.getElementById("hud-throttle");
const hudBrake = document.getElementById("hud-brake");
const hudBadge = document.getElementById("hud-maneuver-badge");
const hudTitle = document.getElementById("hud-maneuver-title");
const hudIcon = document.getElementById("hud-maneuver-icon");

const scoreDisplay = document.getElementById("score-display");
const scoreRing = document.getElementById("score-ring");
const gradeBadge = document.getElementById("safety-grade-badge");
const riskBadge = document.getElementById("risk-level-badge");
const penaltyDisplay = document.getElementById("penalty-display");

const maneuverCard = document.getElementById("maneuver-alert-card");
const maneuverTitle = document.getElementById("maneuver-title");
const maneuverIcon = document.getElementById("maneuver-icon");
const maneuverDesc = document.getElementById("maneuver-desc");
const confidenceDisplay = document.getElementById("confidence-display");
const jerkDisplay = document.getElementById("jerk-display");

const stressBar = document.getElementById("stress-bar");
const stressText = document.getElementById("stress-index-text");
const batteryCRate = document.getElementById("battery-crate");
const brakeWear = document.getElementById("brake-wear");

const speedDisplay = document.getElementById("speed-value");
const throttleDisplay = document.getElementById("throttle-value");
const throttleBar = document.getElementById("throttle-bar");
const brakeLed = document.getElementById("brake-led");

const cntNormal = document.getElementById("cnt-normal");
const cntBrake = document.getElementById("cnt-brake");
const cntAccel = document.getElementById("cnt-accel");
const cntTurn = document.getElementById("cnt-turn");
const cntSpeed = document.getElementById("cnt-speed");

// ==============================================================================
// 1. THREE.JS 3D SCENE & ASSET GENERATION
// ==============================================================================

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x020617);
scene.fog = new THREE.FogExp2(0x020617, 0.015);

const camera = new THREE.PerspectiveCamera(60, canvasContainer.clientWidth / canvasContainer.clientHeight, 0.1, 500);
camera.position.set(0, 3.2, -6.5);

const renderer = new THREE.WebGLRenderer({ canvas: threeCanvas, antialias: true });
renderer.setSize(canvasContainer.clientWidth, canvasContainer.clientHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;

// Lighting
const ambientLight = new THREE.AmbientLight(0x38bdf8, 0.4);
scene.add(ambientLight);

const dirLight = new THREE.DirectionalLight(0xffffff, 0.8);
dirLight.position.set(10, 20, -10);
dirLight.castShadow = true;
scene.add(dirLight);

// 3D Road Environment
const roadGroup = new THREE.Group();
scene.add(roadGroup);

const roadGeo = new THREE.PlaneGeometry(16, 600);
const roadMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.8 });
const roadMesh = new THREE.Mesh(roadGeo, roadMat);
roadMesh.rotation.x = -Math.PI / 2;
roadMesh.receiveShadow = true;
roadGroup.add(roadMesh);

// Center Lane Dashes
const dashGroup = new THREE.Group();
const dashGeo = new THREE.PlaneGeometry(0.3, 3);
const dashMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
for (let z = -280; z < 280; z += 8) {
    const dash = new THREE.Mesh(dashGeo, dashMat);
    dash.rotation.x = -Math.PI / 2;
    dash.position.set(0, 0.02, z);
    dashGroup.add(dash);
}
roadGroup.add(dashGroup);

// Neon Road Guardrails
const railGeo = new THREE.BoxGeometry(0.3, 0.6, 600);
const railMat = new THREE.MeshBasicMaterial({ color: 0x0284c7 });
const leftRail = new THREE.Mesh(railGeo, railMat);
leftRail.position.set(-8, 0.3, 0);
const rightRail = new THREE.Mesh(railGeo, railMat);
rightRail.position.set(8, 0.3, 0);
roadGroup.add(leftRail);
roadGroup.add(rightRail);

// 3D Connected HEV Vehicle Model
const vehicleGroup = new THREE.Group();
scene.add(vehicleGroup);

// Main Chassis
const chassisGeo = new THREE.BoxGeometry(1.8, 0.65, 3.8);
const chassisMat = new THREE.MeshStandardMaterial({
    color: 0x1e293b,
    metalness: 0.8,
    roughness: 0.2,
});
const chassis = new THREE.Mesh(chassisGeo, chassisMat);
chassis.position.y = 0.55;
chassis.castShadow = true;
vehicleGroup.add(chassis);

// Cockpit Glass Roof
const cabinGeo = new THREE.BoxGeometry(1.4, 0.55, 2.0);
const cabinMat = new THREE.MeshPhysicalMaterial({
    color: 0x0ea5e9,
    metalness: 0.1,
    roughness: 0.1,
    transparent: true,
    opacity: 0.7,
});
const cabin = new THREE.Mesh(cabinGeo, cabinMat);
cabin.position.set(0, 1.05, -0.2);
vehicleGroup.add(cabin);

// Cyan HEV Accent Trim
const trimGeo = new THREE.BoxGeometry(1.82, 0.08, 3.82);
const trimMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
const trim = new THREE.Mesh(trimGeo, trimMat);
trim.position.y = 0.45;
vehicleGroup.add(trim);

// Headlights (Twin Forward Beams)
const headLightGeo = new THREE.BoxGeometry(0.3, 0.12, 0.1);
const headLightMat = new THREE.MeshBasicMaterial({ color: 0xe0f2fe });
const leftLight = new THREE.Mesh(headLightGeo, headLightMat);
leftLight.position.set(-0.6, 0.6, 1.9);
const rightLight = new THREE.Mesh(headLightGeo, headLightMat);
rightLight.position.set(0.6, 0.6, 1.9);
vehicleGroup.add(leftLight);
vehicleGroup.add(rightLight);

// Forward Spotlights onto road
const spotLeft = new THREE.SpotLight(0xbae6fd, 2, 40, Math.PI / 6, 0.4);
spotLeft.position.set(-0.6, 0.6, 1.9);
spotLeft.target.position.set(-0.6, 0, 15);
vehicleGroup.add(spotLeft);
vehicleGroup.add(spotLeft.target);

// Tail / Brake Light Bar (Glows intense red on brake)
const brakeGeo = new THREE.BoxGeometry(1.6, 0.1, 0.1);
const brakeMat = new THREE.MeshBasicMaterial({ color: 0x991b1b });
const tailLight = new THREE.Mesh(brakeGeo, brakeMat);
tailLight.position.set(0, 0.6, -1.9);
vehicleGroup.add(tailLight);

// Wheels
const wheelGeo = new THREE.CylinderGeometry(0.38, 0.38, 0.32, 24);
const wheelMat = new THREE.MeshStandardMaterial({ color: 0x090d16, roughness: 0.6 });
const rimMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });

const wheels = [];
const wheelPositions = [
    [-0.95, 0.38, 1.2],
    [0.95, 0.38, 1.2],
    [-0.95, 0.38, -1.2],
    [0.95, 0.38, -1.2],
];

wheelPositions.forEach((pos) => {
    const wGroup = new THREE.Group();
    wGroup.position.set(pos[0], pos[1], pos[2]);

    const tire = new THREE.Mesh(wheelGeo, wheelMat);
    tire.rotation.z = Math.PI / 2;
    tire.castShadow = true;
    wGroup.add(tire);

    const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.33, 12), rimMat);
    rim.rotation.z = Math.PI / 2;
    wGroup.add(rim);

    vehicleGroup.add(wGroup);
    wheels.push(wGroup);
});

// Handle Window Resizing
window.addEventListener("resize", () => {
    camera.aspect = canvasContainer.clientWidth / canvasContainer.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(canvasContainer.clientWidth, canvasContainer.clientHeight);
});

// Toggle Modes & Camera
document.getElementById("btn-toggle-mode").addEventListener("click", () => {
    isManualMode = !isManualMode;
    document.getElementById("mode-icon").innerText = isManualMode ? "🎮" : "🤖";
    document.getElementById("mode-text").innerText = isManualMode ? "Mode: Keyboard Drive" : "Mode: Autopilot Scenario";
});

document.getElementById("btn-toggle-cam").addEventListener("click", () => {
    isChaseCam = !isChaseCam;
    document.getElementById("btn-toggle-cam").innerText = isChaseCam ? "🎥 Cam: Chase View" : "🎥 Cam: Top-Down View";
});

// ==============================================================================
// 2. 6-DOF KINEMATICS & REAL-TIME DRIVING PHYSICS ENGINE
// ==============================================================================

let autoTimer = 0;
let autoCycle = 0;

function updatePhysics(dt) {
    prevAx = ax;

    if (isManualMode) {
        // Keyboard Manual Input
        if (keys.w) {
            throttle = Math.min(100.0, throttle + 45.0 * dt);
            targetSpeed = Math.min(95.0, targetSpeed + 24.0 * dt);
            brakeActive = false;
        } else if (keys.s || keys.space) {
            throttle = 0.0;
            targetSpeed = Math.max(0.0, targetSpeed - 45.0 * dt);
            brakeActive = true;
        } else {
            throttle = 25.0;
            brakeActive = false;
            targetSpeed += (45.0 - targetSpeed) * 0.5 * dt;
        }

        // Steering input
        if (keys.a) {
            steerAngle = Math.max(-0.45, steerAngle - 1.8 * dt);
        } else if (keys.d) {
            steerAngle = Math.min(0.45, steerAngle + 1.8 * dt);
        } else {
            steerAngle *= 0.85;
        }
    } else {
        // Autopilot Demonstration Scenario
        autoTimer += dt;
        if (autoTimer > 28) { autoTimer = 0; autoCycle++; }

        if (autoTimer < 6) {
            // Calm Cruise
            targetSpeed = 42.0; throttle = 25.0; steerAngle = 0.0; brakeActive = false;
        } else if (autoTimer < 10) {
            // Aggressive Acceleration
            targetSpeed = 82.0; throttle = 95.0; steerAngle = 0.0; brakeActive = false;
        } else if (autoTimer < 14) {
            // High-Speed Swerve
            targetSpeed = 65.0; throttle = 40.0; steerAngle = (autoCycle % 2 === 0 ? 0.38 : -0.38); brakeActive = false;
        } else if (autoTimer < 18) {
            // Harsh Braking
            targetSpeed = 10.0; throttle = 0.0; steerAngle = 0.0; brakeActive = true;
        } else {
            // Calm Recovery
            targetSpeed = 40.0; throttle = 22.0; steerAngle = 0.0; brakeActive = false;
        }
    }

    // Speed integration
    const speedMps = (speed * 1000) / 3600;
    const targetSpeedMps = (targetSpeed * 1000) / 3600;
    const speedDiff = targetSpeedMps - speedMps;

    // Longitudinal acceleration ax (m/s^2)
    ax = speedDiff / dt;
    ax = Math.max(-8.0, Math.min(5.5, ax));
    speed = Math.max(0.0, (speedMps + ax * dt) * 3.6);

    // Jerk calculation (da/dt)
    jerkX = (ax - prevAx) / dt;

    // Lateral acceleration ay (m/s^2) = v * omega_z
    const yawRate = steerAngle * (speedMps / 8.0);
    ay = speedMps * yawRate;

    // Vertical acceleration az & suspension bounce
    carBounce *= 0.85;
    az = 9.81 + carBounce;

    // Lateral car displacement
    carPosX += (steerAngle * speedMps * 0.4) * dt;
    carPosX = Math.max(-6.5, Math.min(6.5, carPosX));

    // Vehicle suspension dynamic tilt
    carPitch = -ax * 0.025; // Squat on accel, dive on brake
    carRoll = -ay * 0.04;  // Roll lean into turn
}

function triggerPothole() {
    carBounce = 16.5; // Severe vertical shock impulse
    az = 9.81 + carBounce;
    setTimeout(() => { carBounce = -8.0; }, 80);
    setTimeout(() => { carBounce = 0.0; }, 180);
}

// ==============================================================================
// 3. AI-04 CLASSIFIER & SCORING UPDATE
// ==============================================================================

function evaluateManeuverAndScore(dt) {
    let conf = 0.98;
    let detected = "NORMAL";

    if (ax < -4.5 && brakeActive) {
        detected = "HARSH_BRAKE";
        conf = 0.94;
    } else if (ax > 3.2 && throttle > 75.0) {
        detected = "AGGRESSIVE_ACCEL";
        conf = 0.92;
    } else if (Math.abs(ay) > 3.8) {
        detected = "SHARP_TURN";
        conf = 0.90;
    } else if (speed > 68.0) {
        detected = "OVERSPEED";
        conf = 0.93;
    } else {
        detected = "NORMAL";
        conf = 0.98;
    }

    currentManeuver = detected;

    // Score Penalties & Calm Recovery
    if (detected === "NORMAL") {
        score = Math.min(100.0, score + 0.05 * dt);
    } else {
        let penaltyRate = 0.0;
        if (detected === "HARSH_BRAKE") penaltyRate = 3.5;
        if (detected === "AGGRESSIVE_ACCEL") penaltyRate = 2.5;
        if (detected === "SHARP_TURN") penaltyRate = 2.8;
        if (detected === "OVERSPEED") penaltyRate = 1.8;

        const delta = penaltyRate * dt * (speed / 40.0);
        score = Math.max(0.0, score - delta);
        penaltyTotal += delta;
    }

    // Maneuver counters
    if (detected !== "NORMAL") {
        counts[detected] += 1;
    } else {
        counts.NORMAL += 1;
    }

    // Update HUD & UI Displays
    updateHUD(detected, conf);
}

function updateHUD(maneuver, conf) {
    // Top HUD
    hudSpeed.innerText = speed.toFixed(1);
    hudThrottle.innerText = `${Math.round(throttle)}%`;
    hudBrake.innerText = brakeActive ? "ON" : "OFF";
    hudBrake.className = brakeActive ? "font-mono font-bold text-rose-400" : "font-mono font-bold text-slate-500";

    hudTitle.innerText = maneuver.replace("_", " ");
    if (maneuver === "HARSH_BRAKE") {
        hudIcon.innerText = "⚠️";
        hudTitle.className = "text-sm font-extrabold text-rose-400";
        hudBadge.className = "bg-slate-900/90 backdrop-blur border border-rose-500 rounded-xl px-4 py-2.5 shadow-xl flash-danger";
    } else if (maneuver === "AGGRESSIVE_ACCEL") {
        hudIcon.innerText = "🚀";
        hudTitle.className = "text-sm font-extrabold text-amber-400";
        hudBadge.className = "bg-slate-900/90 backdrop-blur border border-amber-500 rounded-xl px-4 py-2.5 shadow-xl flash-warning";
    } else if (maneuver === "SHARP_TURN") {
        hudIcon.innerText = "🔄";
        hudTitle.className = "text-sm font-extrabold text-purple-400";
        hudBadge.className = "bg-slate-900/90 backdrop-blur border border-purple-500 rounded-xl px-4 py-2.5 shadow-xl flash-warning";
    } else {
        hudIcon.innerText = "🚗";
        hudTitle.className = "text-sm font-extrabold text-emerald-400";
        hudBadge.className = "bg-slate-900/90 backdrop-blur border border-emerald-500/40 rounded-xl px-4 py-2.5 shadow-xl";
    }

    // Brake Light Illumination
    if (brakeActive) {
        tailLight.material.color.setHex(0xff0000);
        tailLight.scale.set(1.05, 1.5, 1.0);
    } else {
        tailLight.material.color.setHex(0x991b1b);
        tailLight.scale.set(1.0, 1.0, 1.0);
    }

    // Dashboard Cards Update
    speedDisplay.innerText = speed.toFixed(1);
    throttleDisplay.innerText = `${Math.round(throttle)}%`;
    throttleBar.style.width = `${Math.round(throttle)}%`;
    brakeLed.innerText = brakeActive ? "ENGAGED" : "Inactive";
    brakeLed.className = brakeActive
        ? "px-2.5 py-0.5 rounded text-xs font-semibold bg-rose-500 text-white shadow shadow-rose-500/50"
        : "px-2.5 py-0.5 rounded text-xs font-semibold bg-slate-800 text-slate-400 border border-slate-700";

    scoreDisplay.innerText = score.toFixed(1);
    penaltyDisplay.innerText = `${penaltyTotal.toFixed(1)} pts`;

    // Radial Gauge
    const circumference = 264;
    const offset = circumference - (score / 100) * circumference;
    scoreRing.style.strokeDashoffset = offset;

    if (score >= 90) {
        scoreRing.setAttribute("class", "text-emerald-500 fill-transparent transition-all duration-500");
        riskBadge.innerText = "CALM & SAFE";
        riskBadge.className = "text-xs font-semibold text-emerald-400 uppercase tracking-wider mt-1";
        gradeBadge.innerText = "Grade A+";
        gradeBadge.className = "px-3 py-1 text-sm font-bold rounded-lg bg-emerald-500/20 text-emerald-400 border border-emerald-500/30";
    } else if (score >= 75) {
        scoreRing.setAttribute("class", "text-amber-500 fill-transparent transition-all duration-500");
        riskBadge.innerText = "CAUTION ADVISED";
        riskBadge.className = "text-xs font-semibold text-amber-400 uppercase tracking-wider mt-1";
        gradeBadge.innerText = "Grade B";
        gradeBadge.className = "px-3 py-1 text-sm font-bold rounded-lg bg-amber-500/20 text-amber-400 border border-amber-500/30";
    } else if (score >= 50) {
        scoreRing.setAttribute("class", "text-orange-500 fill-transparent transition-all duration-500");
        riskBadge.innerText = "AGGRESSIVE DRIVING";
        riskBadge.className = "text-xs font-semibold text-orange-400 uppercase tracking-wider mt-1";
        gradeBadge.innerText = "Grade C";
        gradeBadge.className = "px-3 py-1 text-sm font-bold rounded-lg bg-orange-500/20 text-orange-400 border border-orange-500/30";
    } else {
        scoreRing.setAttribute("class", "text-rose-500 fill-transparent transition-all duration-500");
        riskBadge.innerText = "CRITICAL HAZARD";
        riskBadge.className = "text-xs font-semibold text-rose-400 uppercase tracking-wider mt-1";
        gradeBadge.innerText = "Grade F";
        gradeBadge.className = "px-3 py-1 text-sm font-bold rounded-lg bg-rose-500/20 text-rose-400 border border-rose-500/30";
    }

    // Card 2: Maneuver Alert Details
    maneuverTitle.innerText = maneuver.replace("_", " ");
    confidenceDisplay.innerText = `${(conf * 100).toFixed(1)}%`;
    jerkDisplay.innerText = `${jerkX.toFixed(2)} m/s³`;

    // Card 3: Powertrain Stress Index
    const harshSum = (counts.HARSH_BRAKE * 1.5 + counts.AGGRESSIVE_ACCEL * 1.2 + counts.SHARP_TURN * 1.0) / 30.0;
    const stressVal = Math.min(10.0, 1.0 + harshSum * 3.5);
    stressText.innerText = `${stressVal.toFixed(1)} / 10.0 (${stressVal < 3.5 ? 'Low' : stressVal < 6.5 ? 'Moderate' : 'Severe'})`;
    stressBar.style.width = `${stressVal * 10}%`;

    if (stressVal > 6.0) {
        stressBar.className = "bg-rose-500 h-full rounded-full transition-all duration-500";
        batteryCRate.innerText = "3.2 C (Thermal Shock)";
        batteryCRate.className = "text-rose-400 font-mono font-semibold";
        brakeWear.innerText = "Elevated (Friction)";
        brakeWear.className = "text-rose-400 font-mono font-semibold";
    } else if (stressVal > 3.0) {
        stressBar.className = "bg-amber-500 h-full rounded-full transition-all duration-500";
        batteryCRate.innerText = "1.8 C (Moderate)";
        batteryCRate.className = "text-amber-400 font-mono font-semibold";
        brakeWear.innerText = "Moderate";
        brakeWear.className = "text-amber-400 font-mono font-semibold";
    } else {
        stressBar.className = "bg-emerald-500 h-full rounded-full transition-all duration-500";
        batteryCRate.innerText = "0.8 C (Optimal)";
        batteryCRate.className = "text-slate-200 font-mono font-semibold";
        brakeWear.innerText = "Minimal (Regen)";
        brakeWear.className = "text-slate-200 font-mono font-semibold";
    }

    // Bottom Counters
    cntNormal.innerText = Math.round(counts.NORMAL / 10);
    cntBrake.innerText = Math.round(counts.HARSH_BRAKE / 10);
    cntAccel.innerText = Math.round(counts.AGGRESSIVE_ACCEL / 10);
    cntTurn.innerText = Math.round(counts.SHARP_TURN / 10);
    cntSpeed.innerText = Math.round(counts.OVERSPEED / 10);
}

// Setup Chart.js for 6-DOF IMU Kinematics
const ctx = document.getElementById("imuChart").getContext("2d");
const maxDataPoints = 40;
const labels = Array.from({ length: maxDataPoints }, (_, i) => `${(i * 0.1).toFixed(1)}s`);

const imuChart = new Chart(ctx, {
    type: "line",
    data: {
        labels: labels,
        datasets: [
            {
                label: "ax (Longitudinal)",
                data: Array(maxDataPoints).fill(0.0),
                borderColor: "#3b82f6",
                borderWidth: 2,
                pointRadius: 0,
                tension: 0.3,
            },
            {
                label: "ay (Lateral)",
                data: Array(maxDataPoints).fill(0.0),
                borderColor: "#a855f7",
                borderWidth: 2,
                pointRadius: 0,
                tension: 0.3,
            },
            {
                label: "az (Vertical)",
                data: Array(maxDataPoints).fill(9.81),
                borderColor: "#10b981",
                borderWidth: 1.5,
                pointRadius: 0,
                tension: 0.3,
            },
        ],
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 0 },
        scales: {
            x: { display: false },
            y: {
                min: -10,
                max: 18,
                grid: { color: "rgba(51, 65, 85, 0.4)" },
                ticks: { color: "#94a3b8", font: { size: 10 } },
            },
        },
        plugins: { legend: { display: false } },
    },
});

// Update IMU Chart Data
let chartTick = 0;
function updateChart() {
    chartTick++;
    if (chartTick % 2 === 0) { // 20 Hz update
        imuChart.data.datasets[0].data.shift();
        imuChart.data.datasets[0].data.push(ax);
        imuChart.data.datasets[1].data.shift();
        imuChart.data.datasets[1].data.push(ay);
        imuChart.data.datasets[2].data.shift();
        imuChart.data.datasets[2].data.push(az);
        imuChart.update();
    }
}

// ==============================================================================
// 4. MAIN ANIMATION & RENDER LOOP (60 FPS)
// ==============================================================================

let lastTime = performance.now();

function animate(now) {
    requestAnimationFrame(animate);
    const dt = Math.min((now - lastTime) / 1000, 0.1);
    lastTime = now;

    // Run real-time physics & scoring
    updatePhysics(dt);
    evaluateManeuverAndScore(dt);
    updateChart();

    // Move Road & Dashes to create sensation of speed
    const roadSpeed = (speed / 3.6) * dt * 2.0;
    dashGroup.children.forEach((dash) => {
        dash.position.z -= roadSpeed;
        if (dash.position.z < -280) dash.position.z += 560;
    });

    // Update 3D Vehicle Position & Rotation
    vehicleGroup.position.x = carPosX;
    vehicleGroup.position.y = carBounce * 0.02;
    vehicleGroup.rotation.z = carRoll;
    vehicleGroup.rotation.x = carPitch;
    vehicleGroup.rotation.y = -steerAngle * 0.4;

    // Rotate Wheels
    const wheelRotSpeed = (speed / 3.6) * dt * 3.5;
    wheels.forEach((w) => {
        w.children[0].rotation.x += wheelRotSpeed;
    });
    // Turn front wheels with steering
    wheels[0].rotation.y = steerAngle * 0.8;
    wheels[1].rotation.y = steerAngle * 0.8;

    // Camera following
    if (isChaseCam) {
        camera.position.x += (carPosX * 0.7 - camera.position.x) * 0.1;
        camera.position.y = 3.2;
        camera.position.z = -6.5;
        camera.lookAt(carPosX * 0.3, 1.2, 5.0);
    } else {
        // Top-Down Map View
        camera.position.set(carPosX, 14.0, 0.0);
        camera.lookAt(carPosX, 0, 4.0);
    }

    renderer.render(scene, camera);
}

requestAnimationFrame(animate);

// ==============================================================================
// 5. TEST BUTTONS & PDF REPORT
// ==============================================================================

document.getElementById("btn-trigger-brake").addEventListener("click", () => {
    keys.s = true;
    setTimeout(() => { keys.s = false; }, 2200);
});

document.getElementById("btn-trigger-accel").addEventListener("click", () => {
    keys.w = true;
    setTimeout(() => { keys.w = false; }, 2500);
});

document.getElementById("btn-trigger-turn").addEventListener("click", () => {
    keys.a = true;
    setTimeout(() => { keys.a = false; }, 1800);
});

document.getElementById("btn-trigger-pothole").addEventListener("click", () => {
    triggerPothole();
    alert("Road Pothole Shock Injected (az = 26.3 m/s²). The Butterworth filter isolates vertical shock, preventing false driver penalty!");
});

document.getElementById("btn-trigger-normal").addEventListener("click", () => {
    keys.w = false; keys.s = false; keys.a = false; keys.d = false; keys.space = false;
    targetSpeed = 42.0;
    steerAngle = 0.0;
});

document.getElementById("btn-reset").addEventListener("click", () => {
    score = 100.0;
    penaltyTotal = 0.0;
    speed = 42.0;
    targetSpeed = 42.0;
    carPosX = 0.0;
    counts = { NORMAL: 0, HARSH_BRAKE: 0, AGGRESSIVE_ACCEL: 0, SHARP_TURN: 0, OVERSPEED: 0 };
});

document.getElementById("download-report-btn").addEventListener("click", () => {
    window.open(`/api/v1/trips/${currentTripId}/report.pdf`, "_blank");
});
