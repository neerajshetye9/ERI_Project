# DEVELOPMENT BLUEPRINT & ENGINEERING ECOSYSTEM
## CSE-AI-04: AI-Based Rider Behaviour Analysis System
**Institutional & Industrial Connected HEV Initiative**  
**Faculty Guide:** Prof. Rupali Bathe  
**Team:** Neeraj Shetye (Lead), Vignesh Shetty, Kalpesh Vetal, Atharva Shirke  
**Gate Status:** ECOSYSTEM STAGED & READY — CORE CODE COMMENCEMENT PENDING AUTHORIZATION ("Let's do it")

---

## 1. Development Principles & Code Hygiene

To ensure industrial-grade software engineering suitable for integration into enterprise vehicle platforms, all development within **CSE-AI-04** adheres to four strict engineering rules:

1. **Strict Separation of Concerns:**
   * Ingestion, Windowing, Modeling, Scoring, and Reporting must exist in decoupled, independently testable modules.
   * Never couple data preprocessing to model inference.
2. **Type Safety & Documentation:**
   * Every function and class must include strict Python type hints (`mypy` compatible) and Google/NumPy-style docstrings.
3. **Reproducibility & Determinism:**
   * All random seeds (NumPy, TensorFlow, PyTorch, Scikit-learn) must be centrally seeded from a unified configuration.
   * Dataset partitioning must be partitioned strictly by `trip_id` or `vehicle_id`.
4. **Boundary Guardrails:**
   * No code shall attempt to instantiate persistent vehicle database tables or generic cloud API backends (strictly reserved for **CSE-IOT-05**).

---

## 2. Standardized Directory Architecture

The repository is structured to support clean separation between data artifacts, trained weights, source modules, and verification tests:

```text
First Draft/
├── data/
│   ├── raw/                  # Read-only raw telemetry dumps (when provided by IOT-05)
│   ├── processed/            # Cleaned, normalized features (delivered by AI-01)
│   └── synthetic/            # Kinematic synthetic time-series for offline prototyping
├── models/
│   ├── baseline/             # Trained baseline models (Random Forest, SVM)
│   ├── deep_learning/        # Saved weights for Bi-LSTM / 1D-CNN (.keras, .pt, .onnx)
│   └── scaler/               # Fitted normalization scalers (RobustScaler.pkl)
├── notebooks/
│   ├── 01_eda_and_kinematics.ipynb
│   ├── 02_sliding_window_prototyping.ipynb
│   └── 03_model_evaluation_and_loss_tuning.ipynb
├── src/
│   ├── __init__.py
│   ├── config.py             # Global hyperparameters, window lengths & seed configs
│   ├── contracts/            # Data contract schema definitions (Pydantic models)
│   │   ├── __init__.py
│   │   ├── telemetry_schema.py
│   │   └── digital_twin_schema.py
│   ├── simulation/           # Kinematic 6-DOF synthetic telemetry generator
│   │   ├── __init__.py
│   │   └── generator.py
│   ├── data/                 # Ingestion & temporal window slicing
│   │   ├── __init__.py
│   │   ├── preprocessor.py
│   │   └── window_slicer.py
│   ├── models/               # Neural network architectures
│   │   ├── __init__.py
│   │   ├── baseline_classifier.py
│   │   ├── bilstm_classifier.py
│   │   └── losses.py         # Focal Loss implementation
│   ├── scoring/              # Risk quantification & safety index engine
│   │   ├── __init__.py
│   │   └── scoring_engine.py
│   └── reporting/            # Automated trip report generator
│       ├── __init__.py
│       ├── pdf_generator.py
│       └── json_exporter.py
├── tests/
│   ├── __init__.py
│   ├── test_contracts.py     # Schema assertion tests
│   ├── test_simulation.py    # Physics simulator invariant tests
│   ├── test_windowing.py     # Window slicing shape & temporal order tests
│   ├── test_models.py        # Model forward pass & output probability tests
│   └── test_scoring.py       # Safety score bounds & recovery tests
├── configs/
│   └── default_config.yaml   # YAML parameter specifications
├── reports/
│   └── sample_reports/       # Generated PDF and JSON sample deliverables
├── requirements.txt          # Python dependency specifications
└── .gitignore                # Industrial Python & ML gitignore
```

---

## 3. Development Environment Setup Guide

### Step 1: Python Virtual Environment Configuration
Ensure Python 3.10+ is installed on the system:

```bash
# Verify Python version
python3 --version  # Output should be Python 3.10.x or higher

# Create virtual environment in workspace
python3 -m venv venv

# Activate the virtual environment
source venv/bin/activate
```

### Step 2: Install Core Dependencies
Install the verified library suite:

```bash
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
```

### Step 3: Verify Tooling & Linters
Check code hygiene tools:

```bash
ruff --version
black --version
pytest --version
```

---

## 4. Phased Development Roadmap

```mermaid
flowchart TD
    P0[Phase 0: Architecture & Ecosystem Setup] -->|Current Gate| P1[Phase 1: Kinematic Simulator & Data Contracts]
    P1 --> P2[Phase 2: Sliding Windowing & Baseline Benchmark]
    P2 --> P3[Phase 3: Bi-LSTM Deep Sequence Modeling]
    P3 --> P4[Phase 4: Behavioural Risk Scoring Engine]
    P4 --> P5[Phase 5: Safety Reporting & Digital Twin Handoff]
```

### Phase 0: Ecosystem Staging (COMPLETED)
* [x] Exhaustive system documentation across all 15 core ecosystem files.
* [x] Alignment of 12-team boundaries and project dependencies.
* [x] Pydantic data schemas established for input and egress.
* [x] Environment and dependency configurations locked.

---

### Phase 1: Kinematic Telemetry Simulator & Contract Testing (Staged)
* **Goal:** Create a high-fidelity synthetic telemetry generator producing 6-DOF IMU time-series, CAN speed, brake pressure, and throttle percentages with realistic physics.
* **Deliverable:** `src/simulation/generator.py` capable of simulating calm cruising, aggressive acceleration, harsh braking, high-speed swerving, and road pothole shocks.
* **Testing:** Assert physical invariants via `tests/test_simulation.py`.

---

### Phase 2: Sliding Windowing & Baseline Benchmarking (Staged)
* **Goal:** Build the time-series window segmentation engine and train a baseline Random Forest / XGBoost classifier on statistical features (mean, std, jerk variance, Welch PSD).
* **Deliverable:** `src/data/window_slicer.py` and `src/models/baseline_classifier.py`.
* **Testing:** Validate tensor dimensions ($\mathbb{R}^{B \times 60 \times 10}$) and verify zero temporal leakage across train/validation splits.

---

### Phase 3: Deep Learning Sequence Modeling (Bi-LSTM / 1D-CNN) (Staged)
* **Goal:** Build and train the primary Bidirectional LSTM network with Focal Loss to handle severe class imbalance.
* **Deliverable:** `src/models/bilstm_classifier.py` and `src/models/losses.py`.
* **Metrics:** Target Macro F1 $\ge 0.90$, False Alarm Rate on normal driving $< 1.5\%$.
* **Testing:** Unit test forward passes and confirm probabilities sum to $1.0$.

---

### Phase 4: Dynamic Behavioural Risk Scoring Engine (Staged)
* **Goal:** Implement the continuous Rider Safety Index ($0 - 100$) with kinetic speed-weighting and exponential calm recovery.
* **Deliverable:** `src/scoring/scoring_engine.py`.
* **Testing:** Verify score remains strictly bounded in $[0, 100]$ and asymptotic recovery behaves correctly over extended simulated calm driving.

---

### Phase 5: Automated Safety Reporting & Digital Twin Integration (Staged)
* **Goal:** Build headless PDF and JSON report generation and asynchronous HTTP client for **CSE-AI-06 (Digital Twin)** egress.
* **Deliverables:** `src/reporting/pdf_generator.py` and `src/reporting/json_exporter.py`.
* **Integration:** Validate mock payload reception with CSE-AI-06 schema.

---

## 5. Coding Commencement Gate

> [!IMPORTANT]
> **GOVERNANCE GATE: AWAITING USER COMMAND**  
> All architectural documentation, interface contracts, directory scaffolding, and engineering blueprints are staged.  
> **Core model training scripts and software implementation will commence only upon explicit user command: "Let's do it".**
