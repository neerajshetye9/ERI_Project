# PRESENTATION MASTER KIT: SCRIPTS, SLIDES, PITCH & DEFENSE
## CSE-AI-04: AI-Based Rider Behaviour Analysis System
**Institutional & Industrial Connected HEV Initiative**  
**Faculty Guide:** Prof. Rupali Bathe  
**Presenting Team:** Neeraj Shetye (Lead), Vignesh Shetty, Kalpesh Vetal, Atharva Shirke  

---

# SECTION 1: THE EXECUTIVE PITCHES

## A. The 90-Second Elevator Pitch

> *"Respected evaluators, consider this: in an electric vehicle, the battery pack and powertrain represent over 40% of the total vehicle cost. Yet, the single highest-variance factor governing whether that battery lasts eight years or three years—and whether that vehicle travels safely or becomes involved in a fatal crash—is not the chemistry. It is the human being operating the throttle, brake, and handlebars.*
>
> *Our project, **CSE-AI-04**, is the behavioral intelligence engine of a 12-team connected vehicle ecosystem. Operating on high-frequency IMU and vehicle CAN telemetry, our system does three things:*
> *First, it uses deep time-series sequence models (Bidirectional LSTMs) to detect harsh braking, aggressive acceleration, high-risk swerving, and overspeeding with temporal precision.*
> *Second, it translates these maneuvers into a real-time, dynamic **Rider Safety Index (0 to 100)** that balances speed-weighted risk penalties against disciplined recovery.*
> *Third, it generates automated, comprehensive trip safety reports and streams real-time risk vectors directly into the vehicle's **Digital Twin (CSE-AI-06)**.*
>
> *We have cleanly defined our ecosystem boundaries: we consume raw telemetry from IOT-05 and processed features from AI-01, allowing us to progress in parallel with vehicle health and maintenance systems. By turning raw sensor fluctuations into actionable safety intelligence, we safeguard human life, protect vehicle assets, and enable modern usage-based telematics."*

---

## B. The 10-Minute Technical Defense Pitch Overview

* **Minute 0:00 - 1:30:** The Industrial Context & 12-Team Architecture (Slide 1–2).
* **Minute 1:30 - 3:00:** Problem Scope & Strict Architectural Boundaries (Slide 3–4).
* **Minute 3:00 - 4:45:** Telemetry Input Domain & Kinematic Feature Space (Slide 5–6).
* **Minute 4:45 - 6:30:** Deep Learning Sequence Classifier: Bi-LSTM Architecture (Slide 7–8).
* **Minute 6:30 - 8:00:** The Continuous Risk Scoring Engine & Safety Reports (Slide 9–10).
* **Minute 8:00 - 9:00:** Milestones Completed & The Synthetic Validation Strategy (Slide 11–12).
* **Minute 9:00 - 10:00:** Conclusion, Digital Twin Integration & Q&A Opening (Slide 13).

---

# SECTION 2: SLIDE-BY-SLIDE CONTENT & WORD-FOR-WORD SCRIPTS

---

### SLIDE 1: Title & Executive Introduction
* **Slide Title:** AI-Based Rider Behaviour Analysis System for Connected Hybrid Electric Vehicles
* **Visual Elements:** Industrial Connected HEV banner, 12-team ecosystem badge, team details.
* **On-Slide Bullets:**
  * **Project Code:** CSE-AI-04
  * **Institutional Context:** 12-Team Connected Hybrid Electric Vehicle Platform
  * **Faculty Guide:** Prof. Rupali Bathe
  * **Engineering Team:** Neeraj Shetye (Lead), Vignesh Shetty, Kalpesh Vetal, Atharva Shirke
  * **Core Deliverables:** Rider Behaviour Classifier | Dynamic Risk Scoring Engine | Automated Safety Reports
* **Word-for-Word Spoken Script:**
  > *"Good morning, respected members of the evaluation panel and faculty. I am Neeraj Shetye, presenting on behalf of team CSE-AI-04 alongside Vignesh Shetty, Kalpesh Vetal, and Atharva Shirke, under the guidance of Prof. Rupali Bathe. Today, we are presenting our project: Development of an AI-Based Rider Behaviour Analysis System, which serves as the behavioral intelligence component of our institution's connected hybrid electric vehicle platform."*

---

### SLIDE 2: The Industrial Ecosystem Context (The 12-Team Pipeline)
* **Visual Elements:** Full 12-team architecture diagram highlighting the split between Hardware/IoT (IOT-01 to IOT-06) and AI Analytics (AI-01 to AI-06), with AI-04 prominently highlighted.
* **On-Slide Bullets:**
  * Coordinated 12-team industrial engineering pipeline for connected hybrid electric vehicles.
  * IoT stream: Embedded firmware (ESP32) $\rightarrow$ CAN bus $\rightarrow$ Radxa edge $\rightarrow$ MQTT $\rightarrow$ Cloud Backend (IOT-05).
  * AI stream: Feature engineering (AI-01) branches into parallel intelligence modules:
    * Vehicle Health Assessment (AI-02)
    * Predictive Maintenance (AI-03)
    * **Rider Behaviour Analysis (AI-04 — Our Focus)**
  * Unified aggregation in the Intelligent Digital Twin (AI-06) and Fleet Portal (IOT-06).
* **Word-for-Word Spoken Script:**
  > *"To truly understand our project, one must understand the ecosystem it inhabits. Our initiative comprises 12 synchronized teams. On the IoT side, teams IOT-01 through IOT-04 handle embedded sensor acquisition, CAN decoding, edge aggregation on the Radxa Cubie, and MQTT transmission to IOT-05, which hosts the cloud backend and database.
  > On the AI side, team AI-01 processes and feature-engineers this telemetry. From there, the pipeline branches into three parallel specialized domains: AI-02 monitors vehicle subsystem health, AI-03 handles predictive maintenance, and our team, AI-04, analyzes rider behaviour. All these streams ultimately feed AI-06, the Digital Twin. Recognizing this architecture is critical, because it defines our exact ownership and handoff points."*

---

### SLIDE 3: Project Boundaries & Deliverables
* **Visual Elements:** A two-column contrast table clearly distinguishing "What AI-04 Owns" vs "What Upstream Teams Own".
* **On-Slide Bullets:**
  * **Upstream Ownership:**
    * Central Database & REST API $\rightarrow$ CSE-IOT-05
    * General Telemetry Preprocessing & Cleaning $\rightarrow$ CSE-AI-01
  * **CSE-AI-04 Official Deliverables (As Defined in Problem Statement):**
    1. **Rider Behaviour Classifier:** Deep sequence model detecting harsh braking, aggressive acceleration, swerving, and overspeeding.
    2. **Behaviour Scoring Engine:** Dynamic, continuous safety score ($0 - 100$) reflecting driving risk.
    3. **Safety Reports & Digital Twin Payload:** Structured trip reporting for fleet managers and state vectors for AI-06.
* **Word-for-Word Spoken Script:**
  > *"A critical engineering principle in large industrial systems is clear boundary demarcation. Our problem statement explicitly tasks us with rider behaviour classification, scoring, and safety reporting. 
  > Therefore, we do not claim ownership of the central PostgreSQL database or cloud REST APIs—those are the formal deliverables of team IOT-05. Similarly, common data cleaning and outlier removal belong to AI-01. Our core responsibility begins with ingesting those features, segmenting them into temporal windows, extracting kinematic signatures, classifying maneuvers, and computing driving risk."*

---

### SLIDE 4: Architectural Independence (Parallel Peer to AI-02 & AI-03)
* **Visual Elements:** Flow diagram showing AI-01 splitting into AI-02 and AI-04, and AI-02 feeding AI-03, while AI-04 runs completely parallel.
* **On-Slide Bullets:**
  * **Sequential Chain:** AI-01 $\rightarrow$ AI-02 (Health) $\rightarrow$ AI-03 (Maintenance).
  * **Parallel Stream:** AI-01 $\rightarrow$ AI-04 (Rider Behaviour).
  * **Key Advantage:** AI-04 operates independently of vehicle health or component wear calculations.
  * **Symbiosis:** Our behavioral risk scores provide AI-06 (Digital Twin) with the causal explanation for component degradation detected by AI-02/03.
* **Word-for-Word Spoken Script:**
  > *"One vital architectural nuance from the official project statements is that AI-04 does not depend on AI-02 or AI-03. While AI-03 extends AI-02 to estimate remaining useful life, AI-04 branches directly from AI-01 in parallel. 
  > This means our rider analysis development is never blocked by component health modeling. Instead, we progress concurrently, and downstream in AI-06, our behavioral scores are correlated with vehicle health to explain how aggressive driving accelerates component wear."*

---

### SLIDE 5: Telemetry Input Domain & Physical Sensors
* **Visual Elements:** 3D diagram of the vehicle coordinate axes ($X, Y, Z$) and MPU6050 sensor placement, paired with sample CAN Bus signals.
* **On-Slide Bullets:**
  * **Inertial Measurement Unit (MPU6050 via IOT-01):**
    * Tri-axial Accelerometer ($a_x, a_y, a_z$) — Longitudinal, Lateral, Vertical
    * Tri-axial Gyroscope ($\omega_x, \omega_y, \omega_z$) — Roll rate, Pitch rate, Yaw rate
  * **Vehicle Telemetry (CAN Bus via IOT-02 / IOT-05):**
    * Wheel Speed ($v$ in km/h)
    * Brake Pedal Switch / Pressure Status
    * Throttle Position Percentage ($\theta_{thr}$)
  * **Sampling Target:** Equidistant $20\text{ Hz} - 50\text{ Hz}$ time-series.
* **Word-for-Word Spoken Script:**
  > *"Let us examine our input domain. Our models operate on multi-channel time-series data captured from two primary vehicle sources: first, the 6-DOF MPU6050 IMU capturing longitudinal, lateral, and vertical accelerations, alongside roll, pitch, and yaw angular velocities. Second, the CAN bus, which provides ground-truth vehicle speed, brake transducer status, and throttle percentages. Synchronized at 20 to 50 Hz, these channels allow us to reconstruct the complete physical motion of the vehicle."*

---

### SLIDE 6: Kinematic Signal Conditioning & Road Anomaly Filtering
* **Visual Elements:** Waveform comparison showing a road pothole shock vs a genuine harsh braking deceleration, highlighting Welch PSD frequency curves.
* **On-Slide Bullets:**
  * **Longitudinal & Lateral Jerk:**
    $$j_x = \frac{\Delta a_x}{\Delta t}, \quad j_y = \frac{\Delta a_y}{\Delta t}$$
  * **Eliminating False Alarms (Potholes vs Maneuvers):**
    * *Potholes / Speed Breakers:* High vertical shock ($a_z > 2g$), brief duration ($<150\text{ ms}$), high-frequency ($>12\text{ Hz}$).
    * *Harsh Braking:* Sustained longitudinal drop ($a_x < -4.5\text{ m/s}^2$), duration ($>1.5\text{ s}$), low-frequency ($<3\text{ Hz}$), confirmed by CAN brake signal.
  * **Butterworth Low-Pass Filtering:** Isolates intentional human maneuvers from mechanical vibrations.
* **Word-for-Word Spoken Script:**
  > *"Raw telemetry contains noise. A pothole or speed breaker can produce sharp acceleration spikes that a naive rule-based system would misclassify as erratic driving. 
  > As shown on this slide, our signal conditioning pipeline calculates derivative jerk and applies a zero-phase 4th-order Butterworth low-pass filter. Because road impacts occur above 12 Hz in the vertical axis over milliseconds, whereas genuine driver maneuvers occur below 3 Hz over multiple seconds, our pipeline cleanly filters out infrastructure anomalies, ensuring safe drivers are never unfairly penalized."*

---

### SLIDE 7: Deep Learning Model Architecture (Bi-LSTM / 1D-CNN)
* **Visual Elements:** Neural network architecture diagram showing sliding window input $\mathbf{X} \in \mathbb{R}^{60 \times 10}$, Bidirectional LSTM forward/backward passes, Dense layers, and Softmax output.
* **On-Slide Bullets:**
  * **Sliding Window:** $3.0\text{ second}$ duration at $20\text{ Hz}$ ($60$ time steps), $50\%$ overlap ($1.5\text{ s}$ stride).
  * **Model Choice: Bidirectional LSTM (Bi-LSTM):**
    * Forward pass captures maneuver onset.
    * Backward pass captures maneuver recovery.
    * Temporal symmetry differentiates panic evasions from sustained aggressive tailgating.
  * **Focal Loss:** Solves extreme class imbalance where normal driving accounts for $>92\%$ of data.
* **Word-for-Word Spoken Script:**
  > *"For classification, we convert the multi-channel stream into 3-second sliding windows with a 50% overlap. We evaluated classical machine learning against deep sequence models. While Random Forest on statistical features performs adequately for simple thresholding, it struggles with complex temporal transitions.
  > We selected a Bidirectional LSTM network. By analyzing the sequence both forward and backward, the network captures not only how abruptly a maneuver begins, but how the vehicle settles afterwards. Combined with Focal Loss to handle the heavy class imbalance of real-world driving, our model achieves superior sensitivity on rare, high-risk maneuvers."*

---

### SLIDE 8: Maneuver Detection Portfolio
* **Visual Elements:** Four quadrant graphic illustrating the 4 primary unsafe maneuvers detected by AI-04 with characteristic sensor thresholds.
* **On-Slide Bullets:**
  * **1. Harsh Braking:** $a_x < -4.5\text{ m/s}^2$, $|j_x| > 5.0\text{ m/s}^3$, active brake switch.
  * **2. Aggressive Acceleration:** $a_x > 3.5\text{ m/s}^2$, $j_x > 4.0\text{ m/s}^3$, throttle position $>80\%$.
  * **3. High-Speed Swerve / Sharp Turn:** $|a_y| > 4.0\text{ m/s}^2$, high yaw rate $\omega_z$, rapid roll oscillation.
  * **4. Overspeeding:** Speed exceeding roadway limits or vehicle operational thresholds.
* **Word-for-Word Spoken Script:**
  > *"Our classifier targets four distinct unsafe riding behaviors defined in our institutional mandate: harsh braking, aggressive acceleration, high-risk cornering or swerving, and overspeeding. Each maneuver is identified by its specific kinematic fingerprint across longitudinal acceleration, lateral lean, angular velocity, and vehicle actuator states."*

---

### SLIDE 9: Behavioural Risk Scoring Engine
* **Visual Elements:** Graphical curve showing the Rider Safety Index $S(t)$ decaying during an aggressive burst and gradually recovering during calm driving.
* **On-Slide Bullets:**
  * **Dynamic Safety Score:** $S(t) \in [0, 100]$ initialized at $100$.
  * **Speed-Weighted Penalty Formulation:**
    $$\Delta S_{\text{penalty}} = w_e \cdot \left(1 + \alpha \frac{v}{v_{\text{ref}}}\right) \cdot \text{Confidence}$$
    *Recognizes that a harsh brake at $80\text{ km/h}$ carries $4\times$ the kinetic risk of one at $20\text{ km/h}$.*
  * **Calm Recovery Dynamics:** Asymptotic exponential recovery rewarding sustained safe driving.
* **Word-for-Word Spoken Script:**
  > *"Classification alone is not enough; fleet managers and insurers need a unified risk metric. Atharva Shirke has spearheaded our scoring engine, which computes a continuous Rider Safety Index from 0 to 100. 
  > Crucially, our penalty formula is speed-weighted: a harsh maneuver at 80 km/h carries exponentially higher kinetic danger than one at 20 km/h and incurs a correspondingly higher penalty. Furthermore, our engine implements an asymptotic calm-recovery curve, ensuring that a single defensive maneuver does not permanently ruin a rider's daily score if followed by sustained disciplined driving."*

---

### SLIDE 10: Deliverables: Safety Reports & Digital Twin Handoff
* **Visual Elements:** Mockup of the automated PDF Safety Report alongside a sample JSON payload emitted to CSE-AI-06.
* **On-Slide Bullets:**
  * **Automated Safety Reports (PDF & JSON):**
    * Trip summary (Duration, Distance, Average Score, Safety Grade A–F).
    * Maneuver event log with physical metrics and timestamps.
    * Personalized constructive coaching recommendations.
  * **Digital Twin Egress Contract (CSE-AI-06):**
    * Real-time driver risk vector (`score`, `event_type`, `confidence`, `severity`).
* **Word-for-Word Spoken Script:**
  > *"Our outputs manifest in two distinct forms. For fleet managers and riders, our system automatically compiles detailed Trip Safety Reports in PDF and JSON formats, complete with safety grades, event logs, and constructive coaching recommendations. 
  > Concurrently, for system integration, our engine streams standardized JSON risk vectors directly to CSE-AI-06, enabling the vehicle's Digital Twin to reflect driver aggressiveness in real time."*

---

### SLIDE 11: Milestones Completed & Decoupled Prototyping
* **Visual Elements:** Progress tracker showing Phase 0 and Phase 1 completion, highlighting the Kinematic Synthetic Generator.
* **On-Slide Bullets:**
  * **Completed Milestones:**
    * Formal scope and boundary alignment with 12-team architecture.
    * Input telemetry contracts locked with CSE-IOT-05 and CSE-AI-01.
    * Output contracts locked with CSE-AI-06 (Digital Twin).
    * Kinematic feature space & Bi-LSTM sequence architecture designed.
  * **The Synthetic Data Strategy:**
    * Engineered a 6-DOF physics-based kinematic simulator matching the vehicle schema.
    * Enables end-to-end pipeline validation and baseline model benchmarking without being blocked by physical hardware deployment.
* **Word-for-Word Spoken Script:**
  > *"We have completed our system architecture, formal boundary definitions, and data contract specifications with AI-01, IOT-05, and AI-06. 
  > When asked about data readiness: while upstream hardware and cloud databases undergo physical vehicle integration, we refused to sit idle. We engineered a kinematic vehicle simulator based on classical physics and 6-DOF IMU dynamics that generates synthetic telemetry adhering strictly to the contracted schema. This has allowed us to implement and benchmark our sliding window pipeline, model architectures, and scoring algorithms in parallel. When production datasets arrive, the identical pipeline will ingest and train on them immediately."*

---

### SLIDE 12: Team Roles & Ownership Matrix
* **Visual Elements:** Photos/Icons and responsibilities of the 4 team members under Prof. Rupali Bathe.
* **On-Slide Bullets:**
  * **Prof. Rupali Bathe:** Project Guide & Academic Oversight
  * **Neeraj Shetye (Lead):** System Architecture, Contracts, Model Selection & Defense
  * **Vignesh Shetty:** Time-Series Sequence Modeling (Bi-LSTM/1D-CNN) & Loss Tuning
  * **Kalpesh Vetal:** Signal Processing, IMU Kinematics & Road Anomaly Filtering
  * **Atharva Shirke:** Behaviour Scoring Engine, Safety Reporting & Digital Twin Handoff
* **Word-for-Word Spoken Script:**
  > *"Every member of our team owns a concrete, specialized domain. Vignesh Shetty focuses on neural network sequence modeling and loss functions; Kalpesh Vetal focuses on IMU kinematics and signal filtering; Atharva Shirke leads the risk scoring and reporting engine; and I oversee end-to-end architecture, contract synchronization, and pipeline integration under Prof. Rupali Bathe's guidance."*

---

### SLIDE 13: Conclusion & Technical Defense
* **Visual Elements:** Summary infographic emphasizing Safety, Asset Protection, and Architecture Clarity.
* **On-Slide Bullets:**
  * Transformative safety intelligence for Connected Hybrid Electric Vehicles.
  * Rigorous sequence classification and speed-weighted risk scoring.
  * Fully aligned with the 12-team industrial architecture.
  * **Thank you! We are now open for technical questions.**
* **Word-for-Word Spoken Script:**
  > *"In conclusion, CSE-AI-04 transforms raw vehicle physics into actionable behavioral intelligence, protecting both human lives and high-value electric powertrains. We have established a robust, modular, and defensible architecture that fits seamlessly into the broader 12-team ecosystem. Thank you, and we welcome your questions."*

---

# SECTION 3: THE MASTER DEFENSE PLAYBOOK (PANEL Q&A)

### Question 1: "Where is your backend and database? Why haven't you shown database tables or REST endpoints in your demo?"
* **Definitive Answer:**
  > *"Sir/Ma'am, that is an intentional and strictly governed architectural decision. In our official 12-team project division, **CSE-IOT-05** is specifically titled and funded to develop the 'Cloud Backend and REST API Platform for Connected Hybrid Electric Vehicles', including the PostgreSQL database, user management, and vehicle telemetry tables. 
  > Our project is **CSE-AI-04: AI-Based Rider Behaviour Analysis System**. Our deliverables are the rider behaviour classifier, the behaviour scoring engine, and safety reports. If our team were to build a separate backend database, we would be duplicating IOT-05's core deliverables and creating redundant data silos. Our responsibility is to consume telemetry from IOT-05 via agreed API contracts and deliver analytical results to the Digital Twin and Fleet Portal."*

---

### Question 2: "If real vehicle data from IOT-05 is not yet fully available, why hasn't your project been blocked?"
* **Definitive Answer:**
  > *"In an industrial engineering program with 12 interconnected teams, waiting passively for upstream hardware integration would be irresponsible engineering. Our formal production data dependency is IOT-05 for telemetry and AI-01 for processed datasets. We do not replace that dependency with uncalibrated random data.
  > However, to ensure parallel development, we engineered a deterministic, physics-based kinematic telemetry generator that models vehicle acceleration, braking profiles, steering kinematics, and MPU6050 noise matching the exact contracted schema. This synthetic pipeline has allowed us to build, verify, and benchmark our windowing slicer, Bi-LSTM neural networks, scoring engine, and PDF reporting pipeline. Once AI-01 provides real-world vehicle logs, the exact same pipeline will ingest and train on that data without modifying a single line of interface code."*

---

### Question 3: "Why not use simple threshold-based if-else rules? Why do you need Deep Learning (Bi-LSTM)?"
* **Definitive Answer:**
  > *"Simple thresholding—such as flagging whenever acceleration exceeds $0.4g$—fails in real-world driving for two major reasons:
  > First, it cannot distinguish between road infrastructure shocks (like hitting a pothole) and genuine braking maneuvers. Both create acceleration spikes, but road shocks are transient vertical impulses, whereas braking is a sustained longitudinal curve.
  > Second, simple thresholds cannot capture maneuver dynamics. A driver who eases into a hard stop over three seconds presents a completely different safety profile from a driver who stomps on the brakes with extreme jerk after tailgating. Our Bidirectional LSTM processes the full temporal sequence both forward and backward, allowing the model to capture the onset, execution, and settling phases of the maneuver, which yields dramatically higher precision and far fewer false alarms."*

---

### Question 4: "Does your team depend on AI-02 (Vehicle Health) or AI-03 (Predictive Maintenance)?"
* **Definitive Answer:**
  > *"No, our team does not depend on AI-02 or AI-03. As defined in the official project statements, AI-03 extends AI-02 in a sequential chain to predict remaining useful life of components. 
  > In contrast, AI-04 branches directly from AI-01 in parallel. We evaluate human rider behavior, whereas AI-02 and AI-03 evaluate vehicle component degradation. Later in the pipeline, **CSE-AI-06 (Digital Twin)** integrates both streams: it correlates our behavioral aggressiveness scores with AI-02's subsystem wear to explain why specific components degrade faster."*

---

### Question 5: "How does your scoring engine prevent punishing a driver who makes an emergency maneuver to avoid an accident?"
* **Definitive Answer:**
  > *"That goes to the core philosophy of our system. An evasive maneuver that avoids a crash is life-saving, not reckless. 
  > Our scoring engine handles this in two ways:
  > First, our deep sequence classifier looks at contextual signals: an isolated emergency brake without preceding tailgating or high-speed swerving is categorized as an isolated event. 
  > Second, our scoring formula incorporates an asymptotic calm-recovery curve. A single defensive event introduces a transient deduction, but if the rider continues driving calmly and steadily for the next two to three minutes, their score recovers asymptotically. Chronic reckless driving—characterized by repeated high-jerk events—drives the score down non-linearly."*
