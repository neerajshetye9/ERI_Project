# THE STORY OF CSE-AI-04: DECODING THE RIDER
### The Industrial Saga, Architectural Awakening, and Engineering Journey of the Connected Hybrid EV Platform
**Institutional & Enterprise Initiative:** Connected Hybrid Electric Vehicle (HEV) Telematics Ecosystem  
**Faculty Guide:** Prof. Rupali Bathe  
**Team Members:** Neeraj Shetye (Lead), Vignesh Shetty, Kalpesh Vetal, Atharva Shirke  

---

## Act I: The Genesis of the 12-Team Fleet

In the rapidly evolving landscape of smart mobility and sustainable transportation, electric and hybrid electric vehicles are no longer mere mechanical assemblies of chassis, motors, and batteries. They are complex cyber-physical systems—distributed computing nodes on wheels continuously generating millions of data points every second.

Recognizing this seismic industry shift, our institution launched an ambitious, multi-disciplinary industrial initiative: to conceptualize, engineer, and deploy a comprehensive, enterprise-grade telematics and artificial intelligence ecosystem for **Connected Hybrid Electric Vehicles (HEVs)**.

The scale of the initiative demanded unprecedented coordination. No single team could master embedded microcontrollers, automotive bus protocols, Linux edge kernels, cellular cloud brokers, high-throughput databases, signal processing, deep sequence learning, large language model diagnostics, and digital twins simultaneously.

The problem was decomposed into a synchronized **12-team pipeline**, structured into two specialized six-team tracks:
* **The IoT & Hardware Track (CSE-IOT-01 to CSE-IOT-06):** Tasked with sensing physical reality—from the firmware running on an ESP32 microcontroller reading an MPU6050 IMU, through CAN Bus arbitration, edge processing on a Radxa Cubie A7S, secure MQTT cloud transmission, to central PostgreSQL databases and web fleet portals.
* **The AI Analytics Track (CSE-AI-01 to CSE-AI-06):** Tasked with transforming this deluge of telemetry into actionable operational intelligence—covering telemetry feature engineering, subsystem health estimation, predictive maintenance, technician generative AI, and real-time digital twin synthesis.

Within this grand ecosystem, our team was assigned **CSE-AI-04: Development of an AI-Based Rider Behaviour Analysis System**, under the guidance of **Prof. Rupali Bathe**. 

Our team—**Neeraj Shetye**, **Vignesh Shetty**, **Kalpesh Vetal**, and **Atharva Shirke**—took ownership of the single most unpredictable, volatile variable in the entire vehicle lifecycle: **the human being in the driver's seat**.

---

## Act II: The Human and Powertrain Stakes

From our very first whiteboard session, we realized our project carried profound human and financial significance.

In emerging mobility markets, particularly across urban centers, light electric vehicles and two-wheelers constitute the lifeblood of daily transit and logistics fleets. Yet, they also suffer from alarming accident statistics. Reckless riding—marked by abrupt swerving, tailgating, aggressive acceleration, and panic braking—claims thousands of lives annually. Conventional road safety systems react only after the metal has crumpled. We asked ourselves: *Can artificial intelligence detect dangerous behavioral patterns dynamically, before a tragedy occurs?*

Simultaneously, there was an urgent industrial dimension. In a connected hybrid or pure EV, the battery pack and power electronics represent upwards of 40% of the vehicle’s replacement cost. 
* When a rider repeatedly snaps the throttle wide open from a dead stop, the inverter pulls massive high C-rate discharge current spikes from the battery cells, generating extreme localized resistive heat.
* When that same rider stomps on the brakes moments later, violent regenerative braking current surges back into the pack, destabilizing cell chemistry, accelerating Solid Electrolyte Interphase (SEI) layer growth, and precipitating lithium plating.
* Continuously abusive throttle modulation subjects motor stator coils and MOSFET switches to thermal fatigue.

A reckless rider can destroy an EV battery pack in under two years that was engineered to last eight. 
**Our system was not just an academic classification exercise; it was the financial shield protecting the vehicle's powertrain and the moral shield protecting the rider's life.**

---

## Act III: The Fog of War & The Identity Crisis

Every ambitious engineering undertaking experiences a phase of friction. In our early iterations, our team fell into a classic architectural trap: **the urge to build the entire universe in a silo.**

Without fully analyzing the contractual boundaries established in the enterprise problem statements, early project slides carried sweeping claims:
> *"Technical foundation established with IMU schema, database, API, and LSTM models."*

When evaluation committees and faculty panels reviewed the presentation, challenging questions emerged:
* *"Show us your database tables. Where is the backend deployed?"*
* *"If your backend is ready, why haven't you trained on real vehicle telemetry yet?"*
* *"Are you blocked waiting for hardware?"*

We found ourselves caught in a defensive posture. If we answered that the backend was our responsibility, we were held accountable for database hosting and REST API infrastructure that was still being configured. If we said we were waiting for physical vehicle sensor logs, we appeared blocked and passive.

We needed absolute clarity. We needed to step back, examine the source contracts, and understand our true place in the machine.

---

## Act IV: The Architectural Epiphany (The Spreadsheet Revelation)

The breakthrough came when we sat down and conducted an exhaustive, line-by-line audit of both institutional master spreadsheets: `prob_iot_st.xlsx` and `probstAI (2).xlsx`.

What we discovered transformed our entire strategy:

1. **IOT-05 Formally Owns the Backend:**
   Team **CSE-IOT-05** (led by Swayam Sonawane under Dr. Santosh Waghmode) was explicitly titled: *"Development of a Cloud Backend and REST API Platform for Connected Hybrid Electric Vehicles."* Their official deliverables included the cloud backend, REST APIs, user management, and telemetry database to serve external applications. 
   *We were never supposed to build a competing central database!*
2. **AI-01 Formally Owns the Feature Pipeline:**
   Team **CSE-AI-01** (led by Shivam Almalkar under Dr. Nakul Sharma) was explicitly tasked with developing the universal data preprocessing, cleaning, normalization, and feature extraction pipeline forming the foundation for all AI teams.
   *We were never supposed to duplicate general data cleaning!*
3. **AI-04 Is a Parallel Peer to AI-02 and AI-03:**
   While **CSE-AI-03 (Predictive Maintenance)** directly extended **CSE-AI-02 (Vehicle Health)**, **CSE-AI-04** branched directly and independently from **CSE-AI-01**. We did not need to wait for motor health scores or battery RUL models to finish.
4. **Our True Deliverables Were Crystal Clear:**
   The spreadsheet explicitly defined CSE-AI-04:
   * **Scope:** Classify riding behaviour using IMU, speed, braking, and acceleration data; detect harsh braking, aggressive acceleration, overspeeding, and unsafe riding patterns.
   * **Deliverables:** Rider behaviour classifier $\rightarrow$ Behaviour scoring engine $\rightarrow$ Safety reports.
   * **Downstream Integration:** Feeding the **Intelligent Digital Twin (CSE-AI-06)** and **Fleet Portal (CSE-IOT-06)**.

The fog lifted. Our previous wording—*"database and API completed by us"*—was inaccurate because it claimed territory belonging to IOT-05. 

With this insight, our presentation narrative flipped from defensive ambiguity to authoritative architectural command:
> *"The central cloud database and REST APIs are the explicit deliverables of team CSE-IOT-05. Our AI-04 team is an analytical intelligence consumer. We define the AI input contract, time-series windowing mechanics, sequence classification architectures, continuous risk scoring engine, and safety report generation."*

---

## Act V: The Decoupled Engineering Strategy (Kinematic Simulation)

Having established our boundaries, we addressed the second critical challenge:
*How do we develop, benchmark, and validate a deep learning sequence pipeline when upstream physical hardware (ESP32 microcontrollers, CAN transceivers, and Radxa single-board computers) is still undergoing bench calibration?*

We refused to make excuses or sit idle. 

Under the guidance of **Prof. Rupali Bathe**, we adopted an industrial decoupling strategy: **we engineered a high-fidelity Kinematic Telemetry Simulator.**

Drawing upon vehicle dynamics, classical physics, and 6-DOF inertial mechanics:
* We modeled forward velocity, steering yaw rates, lateral roll lean, and planar accelerations.
* We generated realistic longitudinal acceleration curves for smooth cruising, abrupt throttle smashes (aggressive acceleration), and severe decelerations (harsh braking).
* We simulated realistic road infrastructure noise—injecting high-frequency vertical shocks ($a_z$) to model potholes and speed bumps, ensuring our signal processing filters would never trigger false alarms on rough pavement.
* We locked the synthetic generator to the exact JSON/Parquet schema contracted with **CSE-IOT-05** and **CSE-AI-01**.

This decoupled simulator became our secret weapon. With it, we could build our sliding-window segmentation engine (3.0-second temporal windows with 50% overlap), evaluate baseline classifiers (Random Forest, SVM), design deep Bidirectional LSTM networks, formulate our speed-weighted 0–100 Rider Safety Index, and draft automated PDF/JSON safety reports.

When real-world telemetry arrives from the vehicle fleet, our pipeline will ingest it seamlessly without requiring a single structural rewrite.

---

## Act VI: The Ecosystem Staged & The Road Ahead

Today, **CSE-AI-04** stands on unshakeable ground. 

Every team member has taken definitive ownership:
* **Neeraj Shetye** leads the architectural integrity, contract harmonization, and strategic defense.
* **Vignesh Shetty** commands the deep sequence modeling, loss functions, and temporal neural architectures.
* **Kalpesh Vetal** governs the digital signal processing, IMU coordinate frames, and road noise filtering.
* **Atharva Shirke** spearheads the mathematical scoring engine, safety reporting modules, and Digital Twin handoffs.

Our repository is not a chaotic sprawl of disconnected scripts. It is a carefully architected industrial ecosystem—equipped with strict data contracts, operational heartbeat monitors, comprehensive academic foundations, and rock-solid defense playbooks.

We have established the soul, the tools, the flow, the research, and the boundaries of this system. 

The stage is set. The contracts are signed. The architecture is locked.

We stand ready, awaiting the single command that transforms this ecosystem into living code:
**"Let's do it."**
