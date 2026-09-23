// ==============================================================================
// CSE-AI-04: Rider Behaviour Analytics Engine — Frontend Dashboard Controller
// ==============================================================================

const currentTripId = "TRIP-LIVE-DEMO";
const currentVehicleId = "HEV-MH12-8804";

// State
let score = 96.4;
let penaltyTotal = 0.0;
let speed = 42.0;
let throttle = 28;
let brakeActive = false;
let currentManeuver = "NORMAL";
let activeScenario = "NORMAL";
let counts = {
    NORMAL: 42,
    HARSH_BRAKE: 0,
    AGGRESSIVE_ACCEL: 0,
    SHARP_TURN: 0,
    OVERSPEED: 0,
};

// DOM References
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
                data: Array(maxDataPoints).fill(0.2),
                borderColor: "#3b82f6",
                borderWidth: 2,
                pointRadius: 0,
                tension: 0.3,
            },
            {
                label: "ay (Lateral)",
                data: Array(maxDataPoints).fill(0.1),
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
            x: {
                display: false,
            },
            y: {
                min: -10,
                max: 15,
                grid: { color: "rgba(51, 65, 85, 0.4)" },
                ticks: { color: "#94a3b8", font: { size: 10 } },
            },
        },
        plugins: {
            legend: { display: false },
        },
    },
});

// Update Radial Gauge Visuals
function updateScoreGauge(val) {
    score = Math.max(0.0, Math.min(100.0, val));
    scoreDisplay.innerText = score.toFixed(1);

    // Circumference = 2 * PI * 42 ~= 264
    const circumference = 264;
    const offset = circumference - (score / 100) * circumference;
    scoreRing.style.strokeDashoffset = offset;

    // Dynamic Color & Grade
    if (score >= 90) {
        scoreRing.setAttribute("class", "text-emerald-500 fill-transparent transition-all duration-500");
        riskBadge.innerText = "CALM & DISCIPLINED";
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
}

// Update Powertrain Stress Index
function updatePowertrain() {
    const harshSum = counts.HARSH_BRAKE * 1.5 + counts.AGGRESSIVE_ACCEL * 1.2 + counts.SHARP_TURN * 1.0;
    const stressVal = Math.min(10.0, 1.0 + harshSum * 0.5);
    stressText.innerText = `${stressVal.toFixed(1)} / 10.0 (${stressVal < 3.5 ? 'Low' : stressVal < 6.5 ? 'Moderate' : 'Severe'})`;
    stressBar.style.width = `${stressVal * 10}%`;

    if (stressVal > 6.0) {
        stressBar.className = "bg-rose-500 h-full rounded-full transition-all duration-500";
        batteryCRate.innerText = "3.2 C (High Thermal Shock)";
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
}

// Set Active Classified Maneuver Display
function setManeuverDisplay(type, conf, jerk) {
    currentManeuver = type;
    confidenceDisplay.innerText = `${(conf * 100).toFixed(1)}%`;
    jerkDisplay.innerText = `${jerk.toFixed(2)} m/s³`;

    maneuverCard.classList.remove("flash-danger", "flash-warning");

    if (type === "HARSH_BRAKE") {
        maneuverIcon.innerText = "⚠️";
        maneuverTitle.innerText = "HARSH BRAKING";
        maneuverTitle.className = "text-xl font-bold text-rose-400 tracking-wide";
        maneuverDesc.innerText = "Rapid deceleration spike (ax < -4.5 m/s²)";
        maneuverCard.classList.add("flash-danger");
    } else if (type === "AGGRESSIVE_ACCEL") {
        maneuverIcon.innerText = "🚀";
        maneuverTitle.innerText = "AGGRESSIVE ACCEL";
        maneuverTitle.className = "text-xl font-bold text-amber-400 tracking-wide";
        maneuverDesc.innerText = "Abrupt full throttle smash (jerk > 4.0 m/s³)";
        maneuverCard.classList.add("flash-warning");
    } else if (type === "SHARP_TURN") {
        maneuverIcon.innerText = "🔄";
        maneuverTitle.innerText = "HIGH-G SWERVE";
        maneuverTitle.className = "text-xl font-bold text-purple-400 tracking-wide";
        maneuverDesc.innerText = "Excessive lateral sway (|ay| > 4.0 m/s²)";
        maneuverCard.classList.add("flash-warning");
    } else if (type === "OVERSPEED") {
        maneuverIcon.innerText = "⚡";
        maneuverTitle.innerText = "OVERSPEEDING";
        maneuverTitle.className = "text-xl font-bold text-cyan-400 tracking-wide";
        maneuverDesc.innerText = "Velocity exceeds urban safety limit (> 65 km/h)";
    } else {
        maneuverIcon.innerText = "🚗";
        maneuverTitle.innerText = "NORMAL CRUISE";
        maneuverTitle.className = "text-xl font-bold text-white tracking-wide";
        maneuverDesc.innerText = "Smooth kinematics & disciplined control";
    }
}

// Telemetry Real-time Animation Loop (every 100ms)
setInterval(() => {
    let ax = 0.2 + (Math.random() - 0.5) * 0.3;
    let ay = 0.1 + (Math.random() - 0.5) * 0.2;
    let az = 9.81 + (Math.random() - 0.5) * 0.2;
    let jerk = 0.35;
    let conf = 0.98;

    if (activeScenario === "HARSH_BRAKE") {
        ax = -5.8 + (Math.random() - 0.5) * 0.4;
        jerk = 6.2;
        conf = 0.94;
        speed = Math.max(0.0, speed - 3.5);
        throttle = 0;
        brakeActive = true;
    } else if (activeScenario === "AGGRESSIVE_ACCEL") {
        ax = 4.2 + (Math.random() - 0.5) * 0.5;
        jerk = 4.8;
        conf = 0.91;
        speed = Math.min(85.0, speed + 2.8);
        throttle = 92;
        brakeActive = false;
    } else if (activeScenario === "SHARP_TURN") {
        ay = 4.6 * (Math.random() > 0.5 ? 1 : -1);
        jerk = 3.8;
        conf = 0.89;
        throttle = 35;
        brakeActive = false;
    } else if (activeScenario === "POTHOLE") {
        // High vertical shock, calm planar!
        az = 22.4;
        ax = 0.3;
        ay = 0.1;
        conf = 0.99;
        activeScenario = "NORMAL"; // 1-shot impulse
    } else {
        // Normal steady recovery
        speed += (42.0 - speed) * 0.05 + (Math.random() - 0.5) * 0.5;
        throttle = 25 + Math.round((Math.random() - 0.5) * 6);
        brakeActive = false;
        // Calm recovery of score
        updateScoreGauge(score + 0.05);
    }

    // Update Speed & Actuators
    speedDisplay.innerText = speed.toFixed(1);
    throttleDisplay.innerText = `${throttle}%`;
    throttleBar.style.width = `${throttle}%`;

    if (brakeActive) {
        brakeLed.innerText = "ENGAGED";
        brakeLed.className = "px-2.5 py-0.5 rounded text-xs font-semibold bg-rose-500 text-white shadow shadow-rose-500/50";
    } else {
        brakeLed.innerText = "Inactive";
        brakeLed.className = "px-2.5 py-0.5 rounded text-xs font-semibold bg-slate-800 text-slate-400 border border-slate-700";
    }

    // Update Chart
    imuChart.data.datasets[0].data.shift();
    imuChart.data.datasets[0].data.push(ax);
    imuChart.data.datasets[1].data.shift();
    imuChart.data.datasets[1].data.push(ay);
    imuChart.data.datasets[2].data.shift();
    imuChart.data.datasets[2].data.push(az);
    imuChart.update();

    setManeuverDisplay(activeScenario === "POTHOLE" ? "NORMAL" : activeScenario, conf, jerk);
}, 100);

// Interactive Control Buttons
document.getElementById("btn-trigger-brake").addEventListener("click", () => {
    activeScenario = "HARSH_BRAKE";
    counts.HARSH_BRAKE++;
    cntBrake.innerText = counts.HARSH_BRAKE;
    penaltyTotal += 4.5;
    penaltyDisplay.innerText = `${penaltyTotal.toFixed(1)} pts`;
    updateScoreGauge(score - 4.5);
    updatePowertrain();
    setTimeout(() => { activeScenario = "NORMAL"; }, 2500);
});

document.getElementById("btn-trigger-accel").addEventListener("click", () => {
    activeScenario = "AGGRESSIVE_ACCEL";
    counts.AGGRESSIVE_ACCEL++;
    cntAccel.innerText = counts.AGGRESSIVE_ACCEL;
    penaltyTotal += 3.0;
    penaltyDisplay.innerText = `${penaltyTotal.toFixed(1)} pts`;
    updateScoreGauge(score - 3.0);
    updatePowertrain();
    setTimeout(() => { activeScenario = "NORMAL"; }, 2500);
});

document.getElementById("btn-trigger-turn").addEventListener("click", () => {
    activeScenario = "SHARP_TURN";
    counts.SHARP_TURN++;
    cntTurn.innerText = counts.SHARP_TURN;
    penaltyTotal += 3.5;
    penaltyDisplay.innerText = `${penaltyTotal.toFixed(1)} pts`;
    updateScoreGauge(score - 3.5);
    updatePowertrain();
    setTimeout(() => { activeScenario = "NORMAL"; }, 2500);
});

document.getElementById("btn-trigger-pothole").addEventListener("click", () => {
    activeScenario = "POTHOLE";
    // Butterworth filter prevents deduction!
    alert("Pothole Shock Injected (az = 22.4 m/s²). Notice that the Butterworth low-pass filter cleanly prevents penalizing the rider!");
});

document.getElementById("btn-trigger-normal").addEventListener("click", () => {
    activeScenario = "NORMAL";
});

document.getElementById("btn-reset").addEventListener("click", () => {
    score = 100.0;
    penaltyTotal = 0.0;
    counts = { NORMAL: 0, HARSH_BRAKE: 0, AGGRESSIVE_ACCEL: 0, SHARP_TURN: 0, OVERSPEED: 0 };
    cntNormal.innerText = 0;
    cntBrake.innerText = 0;
    cntAccel.innerText = 0;
    cntTurn.innerText = 0;
    cntSpeed.innerText = 0;
    penaltyDisplay.innerText = "0.0 pts";
    updateScoreGauge(100.0);
    updatePowertrain();
});

// PDF Report Download
document.getElementById("download-report-btn").addEventListener("click", () => {
    window.open(`/api/v1/trips/${currentTripId}/report.pdf`, "_blank");
});

// Initial Render
updateScoreGauge(96.4);
updatePowertrain();
