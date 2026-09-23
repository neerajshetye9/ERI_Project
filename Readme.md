# CSE-AI-04: AI-Based Rider Behaviour Analysis System
### Connected Hybrid Electric Vehicle (HEV) Industrial Telematics Platform

[![Python Version](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Deep Learning](https://img.shields.io/badge/Deep%20Learning-TensorFlow%20%7C%20PyTorch-orange.svg)](https://www.tensorflow.org/)
[![Time-Series](https://img.shields.io/badge/Time--Series-Bi--LSTM%20%7C%201D--CNN-green.svg)](https://keras.io/)
[![Architecture](https://img.shields.io/badge/12--Team%20Ecosystem-Industrial%20HEV-purple.svg)](#the-12-team-ecosystem-architecture)
[![Project Status](https://img.shields.io/badge/Status-Ecosystem%20Ready%20%28Phase%200%29-yellow.svg)](#project-status--roadmap)

---

## 1. Project Overview & Mission

**CSE-AI-04** is the behavioral intelligence engine within a synchronized 12-team industrial telematics ecosystem for Connected Hybrid Electric Vehicles. 

The system consumes 6-DOF Inertial Measurement Unit (IMU) telemetry, vehicle speed, brake activation, and acceleration profiles to:
1. **Classify Complex Riding Maneuvers:** Accurately identify harsh braking, aggressive acceleration, high-speed swerving/sharp cornering, and overspeeding in continuous time-series streams.
2. **Quantify Dynamic Driving Risk:** Compute a real-time, explainable **Rider Safety Index ($0 - 100$)** incorporating kinetic severity weighting and calm-riding recovery dynamics.
3. **Generate Comprehensive Trip Safety Reports:** Produce automated PDF/JSON audit reports for fleet managers, insurance underwriters, and rider coaching applications.
4. **Feed the Vehicle Digital Twin:** Transmit continuous risk vectors and classified event streams directly to **CSE-AI-06 (Intelligent Digital Twin)**.

---

## 2. Institutional & Team Governance

* **Academic & Project Guide:** Prof. Rupali Bathe  
* **Student Engineering Team (CSE-AI-04):**
  * **Neeraj Shetye (Lead & AI Architect)** — PRN: 12410088 | Phone: 7276755784
  * **Vignesh Shetty (Deep Learning Engineer)** — PRN: 12411725 | Phone: 9356749112
  * **Kalpesh Vetal (Signal Processing Specialist)** — PRN: 12414433 | Phone: 9322678723
  * **Atharva Shirke (Scoring & Integration Lead)** — PRN: 12410165 | Phone: 9373498832

---

## 3. The 12-Team Ecosystem Architecture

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
   CSE-AI-02                CSE-AI-03                          CSE-AI-04  ◄── [OUR REPOSITORY]
Vehicle Health          Predictive Maintenance             Rider Behaviour Analysis
(Battery/Motor)         (RUL / Component Failure)          (Classifier + Scoring + Reports)
        │                        │                                  │
        └────────────────────────┼──────────────────────────────────┤
                                 ▼                                  ▼
                              CSE-AI-05                          CSE-AI-06
                         AI Technician Assistant             Intelligent Digital Twin
                         (LLM / RAG Diagnostics)             (Unified Real-Time State)
```

### Clarified Boundaries & Ownership
* **Backend & Telemetry DB:** Strictly owned by **CSE-IOT-05**. AI-04 does not build generic vehicle databases or cloud ingestion servers.
* **General Data Preprocessing:** Strictly owned by **CSE-AI-01**. AI-04 consumes AI-01's cleaned datasets and performs task-specific sliding-window sequence formatting.
* **Parallel Independence:** AI-04 is a parallel peer to **CSE-AI-02 (Health)** and **CSE-AI-03 (Maintenance)**, enabling independent progress without architectural blocking.
* **Downstream Delivery:** AI-04 directly feeds **CSE-AI-06 (Digital Twin)** and **CSE-IOT-06 (Fleet Portal)**.

---

## 4. Repository Structure

```text
First Draft/
├── prob_iot_st.xlsx          # Official IoT Domain Problem Statements
├── probstAI (2).xlsx         # Official AI Domain Problem Statements
├── Readme.md                 # Primary system landing page & documentation
├── Context.md                # 12-team ecosystem map, rosters & contracts
├── Flow.md                   # Data flows, sequence diagrams & latency budgets
├── Research.md               # Kinematics, IMU feature analysis & deep learning benchmarks
├── Development.md            # Engineering setup, directory tree & roadmap
├── Presentation.md           # Slide deck, spoken pitch scripts & Q&A defense
├── Story.md                  # Comprehensive industrial journey & narrative
├── soul.md                   # Engineering manifesto & safety-first philosophy
├── heartbeat.md              # System pulse, SLOs & model drift heartbeat
├── skills.md                 # Team competency matrix & role distributions
├── tools.md                  # Tooling ecosystem, MLOps & software stack
├── Major_Prompt.md           # Master autonomous engineering directives
├── Discussion_Prompt.md      # Cross-team sync & faculty review prompts
├── Future_Scope.md           # TinyML, edge deployment, vision fusion & UBI
├── requirements.txt          # Python ecosystem dependencies
├── .gitignore                # Industrial Python & ML gitignore
└── contracts/
    └── data_contract.md      # Data schemas between IOT-05, AI-01, AI-04, and AI-06
```

---

## 5. Quickstart & Environment Setup

### Prerequisites
* Linux / macOS / Windows WSL2
* Python 3.10 or higher
* Git

### Local Environment Setup
```bash
# Clone the repository
cd "First Draft"

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install required dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 6. Project Status & Roadmap

| Phase | Milestone | Deliverables | Status |
| :---: | :--- | :--- | :---: |
| **0** | **Ecosystem & Contract Definition** | Architecture mapping, 12-team boundaries, data contracts, and documentation | **COMPLETE** |
| **1** | **Kinematic Simulation & Baseline** | 6-DOF IMU synthetic data generator, window slicer, Random Forest benchmark | *Staged* |
| **2** | **Deep Learning Sequence Classifier** | Bi-LSTM / 1D-CNN implementation, Focal Loss, temporal sequence tuning | *Planned* |
| **3** | **Dynamic Scoring & Safety Reports** | 0-100 risk index engine, automated PDF/JSON reporting generator | *Planned* |
| **4** | **Ecosystem Integration & Defense** | AI-01 ingestion, AI-06 Digital Twin egress, live final project demonstration | *Planned* |

> **Development Gate:** The development environment, data contracts, and documentation are fully established. Core implementation and model training scripts will begin when authorized with the command: **"Let's do it"**.
