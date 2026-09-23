# END-TO-END DATA FLOW, SEQUENCE DIAGRAMS & PIPELINE ARCHITECTURE
## CSE-AI-04: AI-Based Rider Behaviour Analysis System
**Institutional & Industrial Telematics Platform**  
**Faculty Guide:** Prof. Rupali Bathe  
**Team:** Neeraj Shetye (Lead), Vignesh Shetty, Kalpesh Vetal, Atharva Shirke  

---

## 1. Macro Ecosystem Data Flow

The global flow of telematics data across the 12-team industrial pipeline is depicted below, emphasizing the exact path leading to and departing from **CSE-AI-04**:

```mermaid
flowchart TD
    subgraph SENSORS_AND_VEHICLE["Vehicle Physical Layer"]
        S1[MPU6050 6-DOF IMU]
        S2[Wheel Speed / Hall Sensor]
        S3[Brake & Throttle Transducers]
        S4[Vehicle CAN Bus]
    end

    subgraph IOT_LAYER["IoT & Embedded Pipeline"]
        IOT01["CSE-IOT-01\nESP32 Telemetry Firmware"]
        IOT02["CSE-IOT-02\nCAN Bus Integration (MCP2515)"]
        IOT03["CSE-IOT-03\nRadxa Cubie A7S Edge Node"]
        IOT04["CSE-IOT-04\nMQTT Gateway (Mosquitto/TLS)"]
        IOT05["CSE-IOT-05\nCloud Backend & Telemetry DB"]
        IOT06["CSE-IOT-06\nFleet Management Portal"]
    end

    subgraph AI_LAYER["AI Analytics Pipeline"]
        AI01["CSE-AI-01\nProcessing & Feature Pipeline"]
        AI02["CSE-AI-02\nVehicle Health (Battery/Motor)"]
        AI03["CSE-AI-03\nPredictive Maintenance (RUL)"]
        AI04["CSE-AI-04\nRider Behaviour Analysis\n(Classifier + Scoring + Reports)"]
        AI05["CSE-AI-05\nTechnician Assistant (RAG/LLM)"]
        AI06["CSE-AI-06\nIntelligent Digital Twin"]
    end

    S1 & S2 & S3 --> IOT01
    S4 --> IOT02
    IOT01 --> IOT02
    IOT02 -->|UART Frame| IOT03
    IOT03 -->|MQTT / JSON| IOT04
    IOT04 -->|Secure Stream| IOT05
    IOT05 -->|REST API / Live WebSockets| IOT06
    IOT05 -->|Raw Telemetry Stream| AI01

    AI01 -->|Clean Features & Normalized Splits| AI02
    AI01 -->|Clean Features & Normalized Splits| AI04
    AI02 -->|Health Scores| AI03
    AI02 -->|Health Vectors| AI06
    AI03 -->|RUL & Failure Predictions| AI05
    AI03 -->|Maintenance Vectors| AI06
    AI04 -->|Rider Safety Index & Maneuver Stream| AI06
    AI04 -->|Trip Safety Reports (PDF/JSON)| IOT06
    AI05 -->|Diagnostic Advisories| AI06
```

---

## 2. Micro Pipeline Inside CSE-AI-04

Within **CSE-AI-04**, raw telemetry and engineered feature streams pass through six discrete, highly optimized processing stages:

```mermaid
flowchart LR
    subgraph INGESTION["1. Ingestion & Validation"]
        A1[Receive Telemetry Stream] --> A2[Validate Schema Invariants]
        A2 --> A3[Handle Missing Timestamps]
    end

    subgraph WINDOWING["2. Temporal Windowing"]
        A3 --> B1[Ring Buffer 20-50 Hz]
        B1 --> B2["Sliding Window Slicer\n(3.0s window, 50% stride)"]
    end

    subgraph CONDITIONING["3. Kinematic Conditioning"]
        B2 --> C1[Gravity De-biasing]
        C1 --> C2["Compute Jerk (da/dt)\nCompute Resultant Accel"]
        C2 --> C3[Robust Normalization]
    end

    subgraph CLASSIFIER["4. Deep Sequence Classifier"]
        C3 --> D1["Bi-LSTM / 1D-CNN Model"]
        D1 --> D2[Softmax Probabilities]
        D2 --> D3["Confidence Gate (tau >= 0.65)\n& Maneuver Arbitrator"]
    end

    subgraph SCORING["5. Risk Scoring Engine"]
        D3 --> E1[Event Severity Calculation]
        E1 --> E2[Speed-Weighted Penalty]
        E2 --> E3["Dynamic Safety Score S(t)\n(0 to 100)"]
    end

    subgraph REPORTING["6. Dispatch & Reporting"]
        E3 --> F1["Export Payload to AI-06 Digital Twin"]
        E3 --> F2["Generate PDF/JSON Safety Report"]
        E3 --> F3["Push Alert to IOT-06 Fleet UI"]
    end
```

---

## 3. End-to-End Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    participant IOT05 as CSE-IOT-05 (Cloud API/DB)
    participant AI01 as CSE-AI-01 (Feature Pipeline)
    participant AI04_Ingest as AI-04 Ingestion & Window Slicer
    participant AI04_Model as AI-04 Bi-LSTM Classifier
    participant AI04_Score as AI-04 Scoring & Reporting Engine
    participant AI06 as CSE-AI-06 (Digital Twin)
    participant IOT06 as CSE-IOT-06 (Fleet Portal)

    Note over IOT05,AI01: Telemetry Arrives in Cloud
    IOT05->>AI01: Stream Raw Telemetry (IMU, Speed, Braking, Throttle)
    AI01->>AI01: Noise Filtering, Calibration & Feature Extraction
    AI01->>AI04_Ingest: Stream Cleaned Multi-Channel Time-Series (20-50 Hz)
    
    loop Every 1.5 Seconds (50% Overlap of 3.0s Window)
        AI04_Ingest->>AI04_Ingest: Generate Tensor X_window [60 timesteps x 10 channels]
        AI04_Ingest->>AI04_Model: Forward Tensor X_window
        AI04_Model->>AI04_Model: Bi-LSTM Forward Pass + Softmax
        AI04_Model-->>AI04_Score: Classified Maneuver + Probabilities + Peak Jerk
        AI04_Score->>AI04_Score: Compute Delta Penalty / Recovery -> Update Score S(t)
        
        alt Event is High-Risk (Harsh Brake, Aggressive Accel, Swerve)
            AI04_Score->>AI06: POST /digital-twin/state/driver (Real-Time Risk Vector)
            AI04_Score->>IOT06: WebSocket Emit: Critical Event Alert
        else Normal Cruising
            AI04_Score->>AI06: POST /digital-twin/state/driver (Periodic State Vector)
        end
    end

    Note over AI04_Score: Trip Completion Event
    AI04_Score->>AI04_Score: Compile Trip Safety Summary (Grade, Event Log, Heatmap)
    AI04_Score->>IOT06: Dispatch Completed Safety Report (PDF & JSON)
    AI04_Score->>AI06: Archive Trip Historical Profile
```

---

## 4. Rider Behaviour State Machine

The scoring engine governs a four-tier finite state machine representing the rider's instantaneous and cumulative safety profile:

```mermaid
stateDiagram-v2
    [*] --> CALM_DISCIPLINED : Trip Started (Initial Score = 100.0)

    CALM_DISCIPLINED --> CAUTIONARY : Single Moderate Event OR Repeated Minor Throttle Spikes (Score 80-89)
    CALM_DISCIPLINED --> AGGRESSIVE : High-Speed Harsh Brake OR Severe Swerve (Score 60-79)
    CALM_DISCIPLINED --> CRITICAL_HAZARD : Extreme Reckless Maneuver (Score < 60)

    CAUTIONARY --> CALM_DISCIPLINED : Continuous Smooth Riding (>120 seconds calm recovery)
    CAUTIONARY --> AGGRESSIVE : Consecutive Harsh Maneuvers

    AGGRESSIVE --> CAUTIONARY : Steady Driving (>180 seconds calm recovery)
    AGGRESSIVE --> CRITICAL_HAZARD : Compounded Overspeeding + Harsh Maneuver

    CRITICAL_HAZARD --> AGGRESSIVE : Extended Calm Driving (>300 seconds calm recovery)
    CRITICAL_HAZARD --> [*] : Trip Terminated (Safety Grade F)
```

---

## 5. Latency Budget & Real-Time Performance Benchmarks

To ensure the system functions smoothly within an industrial telematics pipeline, each component operates under a rigorous latency budget:

| Processing Subsystem | Max Allowed Latency (SLA) | Target Execution Time | Methodology / Optimization |
| :--- | :---: | :---: | :--- |
| **Packet Validation & Ingestion** | $15.0\text{ ms}$ | $2.5\text{ ms}$ | Vectorized NumPy schema check |
| **Ring Buffer Slicing (3.0s window)** | $10.0\text{ ms}$ | $1.2\text{ ms}$ | Pre-allocated circular NumPy buffer |
| **Jerk & Kinematic Feature Derivation** | $20.0\text{ ms}$ | $4.8\text{ ms}$ | Vectorized differentiation (`np.diff`) |
| **Bi-LSTM Neural Inference** | $50.0\text{ ms}$ | $18.5\text{ ms}$ | ONNX Runtime CPU execution / INT8 quantization |
| **Scoring Formula & State Transition** | $10.0\text{ ms}$ | $1.1\text{ ms}$ | Direct scalar arithmetic |
| **Digital Twin JSON Dispatch (AI-06)** | $50.0\text{ ms}$ | $12.0\text{ ms}$ | Asynchronous HTTP client (`aiohttp`/`httpx`) |
| **Total Cumulative Latency per Step** | **$\le 155.0\text{ ms}$** | **$\approx 40.1\text{ ms}$** | **Well within the 1500 ms window step deadline** |
