# SYSTEM HEARTBEAT & OPERATIONAL STATUS
## CSE-AI-04: AI-Based Rider Behaviour Analysis System
**Parent Initiative:** Connected Hybrid Electric Vehicle (HEV) Industrial Telematics Platform  
**Academic & Industry Guide:** Prof. Rupali Bathe  
**Core Team:** Neeraj Shetye (Lead), Vignesh Shetty, Kalpesh Vetal, Atharva Shirke  
**Current Date:** September 2026  
**System Status:** PHASE 0 — ECOSYSTEM ARCHITECTURE & CONTRACT SPECIFICATION COMPLETE (AWAITING CODE COMMENCEMENT GATE)

---

## 1. System Pulse & Operational Health

| Component / Subsystem | Status | Health Metric | Target SLA | Current Value | Notes |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Ingestion Pipeline** | `STAGED` | Packet Validation Rate | > 99.9% | Synthetic Ready | Consumes AI-01 feature sets & IOT-05 telemetry |
| **Sliding Window Slicer** | `STAGED` | Window Generation Latency | < 10 ms | Designed (3s/50% overlap) | 20 Hz to 50 Hz temporal alignment |
| **Inference Engine** | `ARCHITECTED`| Window Classification Time | < 50 ms / window | Benchmark Staged | Bi-LSTM / Temporal ConvNet selected |
| **Scoring Engine** | `ARCHITECTED`| Score Generation Latency | < 20 ms / event | Formula Finalized | 0–100 Safety Index with exponential penalty |
| **Safety Reporter** | `ARCHITECTED`| PDF/JSON Synthesis Time | < 2.0 s / trip | Schema Staged | Trip summary, event log, risk breakdown |
| **Digital Twin Dispatch** | `CONTRACTED` | Payload Egress Latency | < 100 ms | Contract Finalized | Direct JSON schema handoff to CSE-AI-06 |

---

## 2. 12-Team Dependency Synchronization Rhythm

```
  [IOT-01 Firmware] ──► [IOT-02 CAN] ──► [IOT-03 Edge] ──► [IOT-04 MQTT] ──► [IOT-05 Cloud API/DB]
                                                                                        │
                                                                                        ▼
                                                                             [CSE-AI-01 Preproc & Feat]
                                                                                        │
                                     ┌──────────────────────────────────────────────────┴───────────────────────┐
                                     ▼                                                  ▼                       ▼
                           [CSE-AI-02 Health]                                 [CSE-AI-03 Maint]       [CSE-AI-04 Rider AI] ◄── [YOU]
                                     │                                                  │                       │
                                     └──────────────────────────────────────────────────┼───────────────────────┘
                                                                                        │
                                                                                        ▼
                                                                             [CSE-AI-06 Digital Twin]
                                                                                        ▲
                                                                                        │
                                                                             [CSE-AI-05 Tech RAG]
```

### Upstream Dependency Status
* **CSE-IOT-05 (Cloud Backend & REST API Platform):**
  * *Lead / Guide:* Dr. Santosh Waghmode | *Team:* Swayam Sonawane, Saad Pathan, Pratham Kode, Nayan Goje.
  * *Sync Frequency:* Bi-weekly interface sync.
  * *Current Status:* Developing telemetry schema and REST endpoints.
  * *Mitigation Strategy:* AI-04 utilizes a deterministic kinematic synthetic generator matching the agreed telemetry schema for zero-blocker progress.
* **CSE-AI-01 (Data Processing & Feature Engineering Pipeline):**
  * *Lead / Guide:* Dr. Nakul Sharma | *Team:* Shivam Bhimashankar Almalkar, Mahi Umesh Ghule, Samar Ingle.
  * *Sync Frequency:* Weekly schema & feature harmonization.
  * *Deliverable Dependency:* Cleaned, normalized, outlier-filtered IMU and vehicle time-series datasets.
  * *Contract Status:* Shared schema defined in `contracts/data_contract.md`.

### Peer Dependency Status
* **CSE-AI-02 (Vehicle Health Assessment System):**
  * *Lead / Guide:* Dr. Priya Shelke | *Team:* Divija Shah, Rajiv Patil, Prisha Rathi, Kabir Raval.
  * *Relationship:* **Parallel Peer.** AI-04 does *not* wait on AI-02.
* **CSE-AI-03 (Predictive Maintenance System):**
  * *Lead / Guide:* Prof. Yogesh Pawar | *Team:* Archita Tiwari, Apurva Gangrade, Vaibhav Chandwalker, Akshata Deshpande.
  * *Relationship:* **Parallel Peer.** Extends AI-02; operates concurrently with AI-04.

### Downstream Dependency Status
* **CSE-AI-06 (Intelligent Digital Twin):**
  * *Lead / Guide:* Dr. Manisha Mali | *Team:* Ruchita Chintaman Ugalmugle, Monika Khalate, Ojas Hirolikar, Shriram Londhe Patil.
  * *Sync Frequency:* Contract lock for real-time state injection.
  * *AI-04 Output Deliverable:* Real-time rider risk index, detected maneuver event stream (harsh brake, aggressive accel, sharp turn, overspeeding), and safety report payloads.
* **CSE-IOT-06 (Fleet Management & Diagnostics Portal):**
  * *Lead / Guide:* Prof. Pallavi Rege | *Team:* Saanvi Gawade, Ayush Ingale, Huda Sayed, Nishchay Chowgule.
  * *Role:* Web-based visual consumer of vehicle safety scores and trip history.

---

## 3. Milestones & Delivery Heartbeat

```mermaid
gantt
    title CSE-AI-04 Project Roadmap & Heartbeat
    dateFormat  YYYY-MM-DD
    section Phase 0: Ecosystem & Contracts
    Ecosystem Design & Documentation       :done,    des1, 2026-09-15, 2026-09-24
    Data Contracts Lock (AI-01, AI-06)     :done,    des2, 2026-09-20, 2026-09-24
    section Phase 1: Prototyping & Baseline
    Synthetic Telemetry Kinematic Sim      :active,  proto1, 2026-09-25, 2026-10-05
    Windowing & Feature Pipeline           :         proto2, 2026-10-01, 2026-10-10
    Baseline Classifier (Random Forest/SVM):         proto3, 2026-10-06, 2026-10-15
    section Phase 2: Deep Learning Models
    Bi-LSTM / 1D-CNN Architecture Dev      :         dl1, 2026-10-16, 2026-11-05
    Hyperparameter Tuning & Regularization :         dl2, 2026-11-01, 2026-11-15
    section Phase 3: Scoring & Reporting
    Dynamic Risk Scoring Engine (0-100)    :         sc1, 2026-11-10, 2026-11-25
    Safety Report PDF/JSON Engine          :         sc2, 2026-11-20, 2026-12-05
    section Phase 4: Integration
    AI-01 Clean Dataset Ingestion          :         int1, 2026-12-01, 2026-12-15
    AI-06 Digital Twin Egress Integration  :         int2, 2026-12-10, 2026-12-25
    Final Demonstration & Defense          :         int3, 2026-12-26, 2027-01-10
```

---

## 4. Verification & Model Drift Heartbeat

When operational in production or testing, the system runs continuous health validation against data drift and degradation:

1. **Input Signal Drift (Population Stability Index - PSI):**
   * Monitored signals: $a_x$ (Longitudinal), $a_y$ (Lateral), $a_z$ (Vertical), $\omega_z$ (Yaw Rate), Vehicle Speed ($v$).
   * Threshold: PSI $> 0.2$ triggers a feature drift warning; PSI $> 0.25$ triggers recalibration request to AI-01.
2. **Event Distribution Integrity:**
   * Expected distribution in normal operation:
     * Normal / Steady Riding: $92\% - 96\%$ of windows
     * Aggressive Acceleration: $1.5\% - 3\%$ of windows
     * Harsh Braking: $1.0\% - 2.5\%$ of windows
     * Aggressive Turn / Swerve: $0.5\% - 1.5\%$ of windows
     * Overspeeding: Dependent on geo-fenced speed limit rules
   * Anomaly trigger: If harsh events exceed $15\%$ in a benign test cycle, flag sensor mounting calibration fault (e.g. loose MPU6050 bracket).
3. **Inference Health & Latency SLA:**
   * 99th percentile inference latency must stay strictly below 50 ms.
   * Zero memory leak policy across sustained 24-hour streaming simulation.

---

## 5. Escalation Matrix & Governance

* **Technical Escalations:** Neeraj Shetye (AI-04 Lead)
* **Academic Review & Institutional Governance:** Prof. Rupali Bathe (Project Faculty Guide)
* **Cross-Team Protocol Harmonization:**
  * Telemetry Ingestion -> Swayam Sonawane (CSE-IOT-05)
  * Feature Engineering -> Shivam Almalkar (CSE-AI-01)
  * Digital Twin Egress -> Ruchita Ugalmugle (CSE-AI-06)
