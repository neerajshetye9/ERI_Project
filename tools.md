# INDUSTRIAL TOOLING & TECHNOLOGY ECOSYSTEM
## CSE-AI-04: AI-Based Rider Behaviour Analysis System
**Institutional & Industrial Telematics Platform**  
**Faculty Guide:** Prof. Rupali Bathe  
**Team:** Neeraj Shetye (Lead), Vignesh Shetty, Kalpesh Vetal, Atharva Shirke  

---

## 1. Primary Technology Stack Overview

In alignment with the official project specifications for **CSE-AI-04**, the core software stack is anchored on Python-based deep learning and time-series analytics:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            CSE-AI-04 TECH STACK                             │
├───────────────────────┬─────────────────────────────┬───────────────────────┤
│ Core Runtime          │ Deep Learning & Modeling    │ Signal Processing     │
│  • Python 3.10+       │  • TensorFlow 2.15+ / Keras │  • SciPy (signal)     │
│  • Virtualenv / Conda │  • PyTorch (Benchmarking)   │  • NumPy / Pandas     │
│  • Poetry / Pip-tools │  • Scikit-learn             │  • Polars (Fast I/O)  │
├───────────────────────┼─────────────────────────────┼───────────────────────┤
│ MLOps & Tracking      │ Model Export & Runtime      │ Safety Reporting      │
│  • MLflow             │  • ONNX & ONNX Runtime      │  • ReportLab / Jinja2 │
│  • DVC (Data Version) │  • TensorFlow Lite (Edge)   │  • Matplotlib/Seaborn │
│  • TensorBoard        │  • FastAPI (Client / Egress)│  • WeasyPrint / HTML  │
└───────────────────────┴─────────────────────────────┴───────────────────────┘
```

---

## 2. Tool Classification by Subsystem

### A. Data Ingestion & Synthetic Kinematic Simulation
* **Kinematic Simulation Engine:** Custom Python simulation module utilizing a modified 2-DOF/3-DOF vehicle bicycle model coupled with a 6-DOF IMU inertial equations generator. Produces realistic $a_x, a_y, a_z, \omega_x, \omega_y, \omega_z$, speed, and brake pressure sequences.
* **Polars & Pandas:** High-performance vectorized DataFrame libraries for fast sliding-window slicing, rolling standard deviation, and temporal feature extraction.
* **HDF5 / Parquet:** High-efficiency columnar storage formats for persisting raw and windowed training datasets with strict schema preservation.

### B. Digital Signal Processing (DSP) & Feature Engineering
* **`scipy.signal`:**
  * Butterworth low-pass and band-pass filtering (`scipy.signal.butter`, `scipy.signal.filtfilt`) for zero-phase distortion gravity and noise separation.
  * Welch’s method (`scipy.signal.welch`) for Power Spectral Density (PSD) analysis to differentiate vibration from deliberate steering maneuvers.
* **NumPy:** Vectorized differential calculus for jerk calculation ($\frac{\Delta a}{\Delta t}$) and angular acceleration ($\frac{\Delta \omega}{\Delta t}$).
* **PyWavelets (`pywt`):** Continuous Wavelet Transform (CWT) for localized frequency-time analysis of transient impact events (e.g. curb strikes vs potholes).

### C. Machine Learning & Sequence Modeling
* **TensorFlow 2.x & Keras:**
  * Primary deep learning engine for building, training, and validating sequence models:
    * Bidirectional Long Short-Term Memory networks (Bi-LSTM).
    * 1D Convolutional Neural Networks (1D-CNN) for localized pattern recognition.
    * Conv-LSTM / Temporal Convolutional Networks (TCN) with causal dilated convolutions.
* **Scikit-learn:**
  * Baseline classifiers (Random Forest, Gradient Boosting / XGBoost, Support Vector Machines) trained on statistical window features (mean, std, min, max, jerk variance, spectral energy).
  * Preprocessing utilities (`StandardScaler`, `RobustScaler`, `LabelEncoder`).
  * Comprehensive evaluation metrics (`classification_report`, `confusion_matrix`, `roc_auc_score`, `precision_recall_curve`).
* **Imbalanced-learn (`imblearn`):**
  * Synthetic Minority Over-sampling Technique (SMOTE) and time-series jittering/warping for addressing the severe scarcity of harsh driving events in normal telemetry.

### D. MLOps, Tracking & Lifecycle
* **MLflow:** Tracking experiment hyperparameters, training curves (loss, accuracy, macro-F1), artifact logging, and model registry management.
* **DVC (Data Version Control):** Managing versioning for large time-series telemetry datasets without bloating the Git repository.
* **ONNX Runtime:** Exporting trained TensorFlow/PyTorch models into universal ONNX format (`.onnx`) for optimized cross-platform inference and future deployment to edge nodes.

### E. Scoring Engine & Reporting Engine
* **Mathematical Risk Engine:** Python module implementing continuous scoring with exponential penalty decay, rolling window integration, and percentile normalization.
* **ReportLab / WeasyPrint:** Headless programmatic document generation creating professional PDF Safety Reports complete with score dials, event timelines, geographic/temporal risk heatmaps, and coaching recommendations.
* **Plotly & Matplotlib:** Generating high-resolution vector visualizations for trip profiles, acceleration G-G diagrams (friction circle), and maneuver confidence distributions.

### F. Quality Engineering & CI/CD
* **Pytest & Pytest-Cov:** Automated test runner for unit tests, data contract validation, and minimum test coverage enforcement.
* **Hypothesis:** Property-based testing library used to assert physical invariants across synthetic and real telemetry streams (e.g., verifying that $a_x^2 + a_y^2 + a_z^2 \ge 0$, safety score $\in [0, 100]$).
* **Ruff & Black:** Blazing fast linter and formatter enforcing PEP 8 standards and strict industrial code hygiene.
* **MyPy:** Static type checker ensuring explicit type annotations across all pipeline interfaces and data contracts.

---

## 3. Upstream & Downstream Integration Tooling

| Interface | Partner Team | Protocol / Format | Tool Used by AI-04 |
| :--- | :--- | :--- | :--- |
| **Telemetry Ingestion** | **CSE-IOT-05** | REST API / WebSocket (JSON) | `httpx`, `requests`, `aiohttp` |
| **Processed Features** | **CSE-AI-01** | Parquet / Feather files | `pyarrow`, `fastparquet` |
| **Digital Twin Egress** | **CSE-AI-06** | REST Payload (JSON) | `pydantic` v2, `httpx` async client |
| **Fleet Portal Feed** | **CSE-IOT-06** | WebSocket / REST (JSON) | Mock WebSocket emitter for testing |
