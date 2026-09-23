# SYSTEM CONTEXT & 12-TEAM ECOSYSTEM ARCHITECTURE
## CSE-AI-04: AI-Based Rider Behaviour Analysis System
**Parent Initiative:** Connected Hybrid Electric Vehicle (HEV) Industrial Telematics Platform  
**Academic & Industry Guide:** Prof. Rupali Bathe  
**Core Team (CSE-AI-04):** Neeraj Shetye (Lead), Vignesh Shetty, Kalpesh Vetal, Atharva Shirke  

---

## 1. Executive Summary & Ecosystem Overview

This project is an integral component of a comprehensive 12-team industrial and academic initiative designed to develop an end-to-end, enterprise-grade telematics and artificial intelligence ecosystem for **Connected Hybrid Electric Vehicles (HEVs)**.

The initiative bridges embedded hardware engineering, edge computation, cellular cloud connectivity, centralized data platforms, machine learning, and digital twin simulation across **six IoT engineering teams** and **six AI engineering teams**.

Within this coordinated pipeline, **CSE-AI-04** is specifically tasked with developing the **AI-Based Rider Behaviour Analysis System**.

```
                    ┌─────────────── HARDWARE / IoT PLATFORM ───────────────┐

CSE-IOT-01
ESP32 Vehicle Telemetry Firmware
        │
        ▼
CSE-IOT-02
CAN Bus + Vehicle Telemetry Integration
        │
        ▼
CSE-IOT-03
On-board Edge Computing (Radxa Cubie A7S)
        │
        ▼
CSE-IOT-04
MQTT Vehicle Connectivity (TLS / Mosquitto)
        │
        ▼
CSE-IOT-05
Cloud Backend + REST APIs + Telemetry DB
        │
        ├────────────────────────────────────────────────┐
        ▼                                                ▼
   CSE-AI-01                                         CSE-IOT-06
Telemetry Processing & Feature Pipeline              Fleet Management Portal
        │                                            (Web Dashboards)
        ├────────────────────────┬──────────────────────────────────┐
        ▼                        ▼                                  ▼
   CSE-AI-02                CSE-AI-03                          CSE-AI-04  ◄── [OUR SUBSYSTEM]
Vehicle Health          Predictive Maintenance             Rider Behaviour Analysis
(Battery/Motor)         (RUL / Component Failure)          (Classifier + Scoring + Reports)
        │                        │                                  │
        └────────────────────────┼──────────────────────────────────┤
                                 ▼                                  ▼
                              CSE-AI-05                          CSE-AI-06
                         AI Technician Assistant             Intelligent Digital Twin
                         (LLM / RAG Diagnostics)             (Unified Real-Time State)
```

---

## 2. Complete 12-Team Directory & Ownership Matrix

### A. The IoT Engineering Track (CSE-IOT-01 to CSE-IOT-06)

| Project Code | Project Title | Key Technologies | Major Deliverables | Dependencies | Faculty Guide | Student Team |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **CSE-IOT-01** | Development of an ESP32-Based Vehicle Telemetry Firmware for Connected Hybrid Electric Vehicles | ESP32, PlatformIO, Arduino Framework, C++, GPIO, UART, SPI, I²C, MPU6050, Hall Sensor | Modular firmware architecture, HAL, Sensor drivers, Telemetry manager, UART communication module, Diagnostics module | Embedded foundation for all subsequent IoT projects | Dr. Nakul Sharma | Harsh Walke (12415278), Dhruvil Shah (12414405), Shambhavi Govindpurkar (12415285) |
| **CSE-IOT-02** | Development of a Vehicle Telemetry and CAN Bus Integration System for Connected Hybrid Electric Vehicles | ESP32, MCP2515, TJA1050, CAN 2.0B, PlatformIO, C++ | CAN driver, CAN decoder, Vehicle telemetry engine, Unified telemetry packets, Vehicle communication layer | Reuses firmware from CSE-IOT-01 | Dr. Pawan Wavage | Aryan Gaikwad (12410253), Yash Gaikwad (12413861), Rutuja Ghar (12411374) |
| **CSE-IOT-03** | Development of an Edge Computing Platform for Connected Hybrid Electric Vehicles | Radxa Cubie A7S, Linux, Python, SQLite, UART, Systemd | Telemetry receiver, Local database, Edge services, Configuration manager, Vehicle interface software | Consumes telemetry from CSE-IOT-02; prepares for cloud | Prof. Prasad Chaudhari | Vanshika Pandey (12415272), Dnyanesh Bharambe (12415401), Divyanka Dhamale (12415264), Adwait Dhadave (12415402) |
| **CSE-IOT-04** | Development of an MQTT-Based Vehicle Connectivity System for Connected Hybrid Electric Vehicles | MQTT, Mosquitto Broker, Python, Linux, TLS, JSON | MQTT client, Cloud communication service, Device authentication, Secure telemetry transmission | Extends edge platform in CSE-IOT-03 with Internet connectivity | Mr. Amol Suryawanshi | Atharva Sarode (12410167), Aniket Satav (12411175), Harsh Savalsure (12410534), Karan Thombare (12410609) |
| **CSE-IOT-05** | Development of a Cloud Backend and REST API Platform for Connected Hybrid Electric Vehicles | FastAPI (or Node.js), PostgreSQL, REST API, JWT Authentication, Docker | Cloud backend, REST APIs, User management, Vehicle management, Telemetry database | Uses MQTT data from CSE-IOT-04; serves Web, Mobile, AI | Dr. Santosh Waghmode | Swayam Sonawane (12415395), Saad Pathan (12415369), Pratham Kode (12415419), Nayan Goje (12415396) |
| **CSE-IOT-06** | Development of a Fleet Management and Vehicle Diagnostics Portal | React.js, HTML, CSS, JavaScript, FastAPI, PostgreSQL, WebSocket | Fleet management portal, Vehicle dashboard, Diagnostics interface, Maintenance management, Administrative portal | Consumes APIs from CSE-IOT-05; primary monitoring UI | Prof. Pallavi Rege | Saanvi Gawade (12415200), Ayush Ingale (12411273), Huda Sayed (12413827), Nishchay Chowgule (12411156) |

---

### B. The AI Engineering Track (CSE-AI-01 to CSE-AI-06)

| Project Code | Project Title | Key Technologies | Major Deliverables | Dependencies | Faculty Guide | Student Team |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **CSE-AI-01** | Development of a Vehicle Telemetry Data Processing and Feature Engineering Pipeline | Python, Pandas, NumPy, Scikit-learn, SQL | Data preprocessing pipeline, Feature engineering module, Training datasets, Data validation framework | Uses telemetry from CSE-IOT-05; forms foundation for all AI | Dr. Nakul Sharma | Shivam Bhimashankar Almalkar (12415247), Mahi Umesh Ghule (12415249), Samar Ingle (12411424) |
| **CSE-AI-02** | Development of a Vehicle Health Assessment System using Machine Learning | Python, Scikit-learn, XGBoost, TensorFlow | Health score model, Model evaluation reports, Inference pipeline, Vehicle health API | Uses processed datasets from CSE-AI-01 (Battery/Motor/Braking) | Dr. Priya Shelke | Divija Shah (12413512), Rajiv Patil (12410038), Prisha Rathi (12414021), Kabir Raval (12413522) |
| **CSE-AI-03** | Development of an AI-Based Predictive Maintenance System for Hybrid Electric Vehicles | TensorFlow, PyTorch, LSTM, Random Forest, XGBoost | Predictive maintenance engine, Failure prediction model, Maintenance recommendation module | Extends vehicle health assessment from CSE-AI-02 | Prof. Yogesh Pawar | Archita Tiwari (12412862), Apurva Gangrade (12414435), Vaibhav Chandwalker (12414416), Akshata Deshpande (12415254) |
| **CSE-AI-04** | **Development of an AI-Based Rider Behaviour Analysis System** | **Python, TensorFlow, Scikit-learn, Time-Series Analysis** | **Rider behaviour classifier, Behaviour scoring engine, Safety reports** | **Uses telemetry from CSE-IOT-05 and processed datasets from CSE-AI-01** | **Prof. Rupali Bathe** | **Neeraj Shetye (12410088), Vignesh Shetty (12411725), Kalpesh Vetal (12414433), Atharva Shirke (12410165)** |
| **CSE-AI-05** | Development of an AI Technician Assistant for Vehicle Diagnostics | Python, LLMs, LangChain, Vector Database, RAG | AI diagnostic assistant, Knowledge base, Fault explanation engine, Repair recommendation system | Integrates outputs from CSE-AI-03, IoT backend, and manuals | Dr. Santosh Waghmode | Asad Fayaj Sayyed (12415277), Harshali Vikram Shirsath (12412587), Prisha Sus (12413795), Advit Nilesh Sonawane (12412925) |
| **CSE-AI-06** | Development of an Intelligent Digital Twin for Connected Hybrid Electric Vehicles | Python, TensorFlow, FastAPI, Digital Twin Frameworks, Docker | AI-powered digital twin, Real-time monitoring engine, Simulation platform, Decision support system | Integrates outputs from ALL previous AI and IoT projects | Dr. Manisha Mali | Ruchita Chintaman Ugalmugle (1252050153), Monika Khalate (12520076), Ojas Hirolikar (12414418), Shriram Londhe Patil (12411426) |

---

## 3. Strict Boundary Analysis for CSE-AI-04

To avoid architectural duplication and defend our deliverables with rigor:

### What CSE-AI-04 DOES NOT Own:
1. **Cloud Backend & Central Database (Owned by CSE-IOT-05):**
   * *IOT-05 Problem Statement:* "Develop the backend infrastructure for receiving telemetry, storing vehicle data, managing users and vehicles, and exposing REST APIs... uses MQTT data from CSE-IOT-04 and provides services to web, mobile, AI, and analytics applications."
   * *Conclusion:* We do not build PostgreSQL databases, user authentication tables, or primary fleet APIs. We are an analytical consumer and specialized inference service.
2. **General Telemetry Preprocessing & Cleaning (Owned by CSE-AI-01):**
   * *AI-01 Problem Statement:* "Develop a data preprocessing pipeline to clean, normalize, validate, and transform telemetry... implement feature extraction, missing value handling, outlier detection, and dataset versioning... forms the foundation for all AI projects."
   * *Conclusion:* We do not duplicate general telemetry cleaning. We consume AI-01's cleaned time-series and perform our specific windowing, temporal segmentation, and sequence tensor formatting.
3. **Vehicle Subsystem Diagnostics & RUL (Owned by CSE-AI-02 & CSE-AI-03):**
   * *Conclusion:* AI-04 focuses strictly on human riding dynamics, not on battery electrochemical health or motor mechanical fatigue. Our output informs the Digital Twin (AI-06), which correlates driving aggression with subsystem wear.

### What CSE-AI-04 DEFINITIVELY Owns:
1. **Rider Behaviour Sequence Classifier:** Deep learning and machine learning models classifying temporal windows of IMU (accelerometer, gyroscope), vehicle speed, braking, and throttle signals into maneuver classes (`NORMAL`, `HARSH_BRAKING`, `AGGRESSIVE_ACCELERATION`, `SHARP_TURN_OR_SWERVE`, `OVERSPEEDING`).
2. **Behavioural Risk Scoring Engine:** Mathematical algorithms mapping continuous maneuvers to trip-level and rider-level safety scores ($0 - 100$) with speed-weighted severity penalties and calm-recovery curves.
3. **Trip Safety Reports & Digital Twin Integration:** Automated synthesis of structured safety reports (PDF/JSON) and payload egress contracts feeding **CSE-AI-06 (Digital Twin)** and **CSE-IOT-06 (Fleet Portal)**.

---

## 4. Architectural Relationship: AI-04 as a Parallel Peer

A critical architectural distinction verified in the official project statements:
* **CSE-AI-03 extends CSE-AI-02:**
  $$\text{AI-01} \longrightarrow \text{AI-02} \longrightarrow \text{AI-03}$$
* **CSE-AI-04 is PARALLEL to AI-02 and AI-03:**
  $$\text{AI-01} \longrightarrow \text{AI-04}$$

This implies **CSE-AI-04 does not need to wait for AI-02 (Health) or AI-03 (Predictive Maintenance)**. Our dependencies are strictly upstream: raw telemetry from **IOT-05** and processed datasets from **AI-01**. 

Furthermore, our outputs feed directly into **CSE-AI-06 (Digital Twin)** alongside AI-02 and AI-03 outputs, completing the vehicle's real-time digital representation.

---

## 5. Strategic Dependency Decoupling via Synthetic Telemetry

During project evaluation, review panels frequently ask:
> *"If CSE-IOT-05 and CSE-AI-01 have not deployed their physical data pipelines, why hasn't AI-04 completed model training?"*

Our technical defense is rooted in our architecture:
1. Our production data dependency is formal and upstream (IOT-05 -> AI-01 -> AI-04). We will not build an ad-hoc uncalibrated data collection pipeline that bypasses institutional standards.
2. In parallel, **we decouple development by building a high-fidelity kinematic synthetic data simulator**. This simulator generates 6-DOF IMU time-series, speed curves, and brake signals adhering strictly to the contracted schema.
3. This synthetic platform allows full end-to-end implementation, validation, and benchmarking of our sliding window slicer, Bi-LSTM neural networks, scoring engine, and safety reporter.
4. When AI-01 delivers real vehicle datasets, the exact same pipeline is retrained without changing a single line of interface code.
