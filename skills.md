# SKILLS & COMPETENCY MATRIX
## CSE-AI-04: AI-Based Rider Behaviour Analysis System
**Academic Institution & Industrial Partner Initiative**  
**Faculty Guide:** Prof. Rupali Bathe  
**Team Members:** Neeraj Shetye (Lead), Vignesh Shetty, Kalpesh Vetal, Atharva Shirke  

---

## 1. Team Role & Capability Distribution

```
                                 ┌───────────────────────────────────┐
                                 │    Prof. Rupali Bathe (Guide)     │
                                 │   Academic & System Oversight     │
                                 └─────────────────┬─────────────────┘
                                                   │
                                 ┌─────────────────┴─────────────────┐
                                 │     Neeraj Shetye (Lead)          │
                                 │   System Architecture & Lead AI   │
                                 └─────────────────┬─────────────────┘
                    ┌──────────────────────────────┼──────────────────────────────┐
                    ▼                              ▼                              ▼
          [Vignesh Shetty]                 [Kalpesh Vetal]                [Atharva Shirke]
       Deep Learning & Sequence       Signal Processing & Kinematic    Scoring Engine, Safety
         Model Engineering                Feature Engineering            Reports & AI-06 Egress
```

### Individual Specialization & Ownership

| Team Member | Primary Role | Core Ownership Area | Key Technical Specializations |
| :--- | :--- | :--- | :--- |
| **Neeraj Shetye** | **Team Lead & AI Architect** | End-to-end system design, 12-team contract alignment, model selection, synthetic validation strategy, final defense. | Architectural trade-offs, TensorFlow/PyTorch high-level APIs, cross-team interface definition, presentation & pitch delivery. |
| **Vignesh Shetty** | **Deep Learning Engineer** | Time-series sequence modeling, recurrent & convolutional neural networks, model training, loss function optimization. | Bi-LSTM, 1D-CNN, Temporal Convolutional Networks (TCN), Focal Loss, regularization, hyperparameter tuning, ONNX export. |
| **Kalpesh Vetal** | **Signal Processing Specialist** | Inertial Measurement Unit (IMU) kinematics, coordinate transformation, noise filtering, feature extraction. | Butterworth filters, Complementary/Kalman filtering, Jerk ($da/dt$) derivation, spectral energy analysis, rolling window statistics. |
| **Atharva Shirke** | **Scoring & Integration Lead** | Mathematical risk quantification, safety index formulation, safety report generation, AI-06 payload delivery. | Multi-factor penalty formulation, percentile ranking, automated PDF/JSON report generation, REST/WebSocket integration with Digital Twin. |

---

## 2. Core Domain Competencies Required

### A. Digital Signal Processing (DSP) & Kinematics
* **Coordinate Systems & Sensor Fusion:** Handling 6-DOF IMU data ($a_x, a_y, a_z, \omega_x, \omega_y, \omega_z$) from the MPU6050 sensor mounted on the chassis. Converting raw sensor frame coordinates to vehicle-fixed reference frame (longitudinal, lateral, vertical).
* **Gravity Vector Removal:** Decomposing total raw acceleration into dynamic vehicle acceleration and gravitational acceleration using low-pass roll/pitch orientation estimates.
* **Jerk Derivation:** Computing the first derivative of acceleration with respect to time ($\vec{j} = \frac{d\vec{a}}{dt}$). High longitudinal jerk indicates sudden throttle smash or abrupt brake stomping; high lateral jerk indicates sudden swerving or erratic lane cutting.
* **Road Noise Filtering:** Applying 4th-order Butterworth low-pass filters (cutoff ~ $5\text{ Hz} - 10\text{ Hz}$) to eliminate high-frequency engine vibration and pothole impacts from driving maneuver signals.

### B. Time-Series Deep Learning & Machine Learning
* **Sliding Window Formulation:** Transforming raw streaming time-series into fixed-duration overlapping sequence windows (e.g., $T = 3.0\text{ seconds}$ at $20\text{ Hz} \rightarrow 60$ time steps per window, with $50\%$ overlap).
* **Recurrent Architectures (LSTM / Bi-LSTM):** Capturing long-term temporal dependencies in maneuver execution (e.g., distinguishing a gradual lane change from a sudden aggressive swerve).
* **1D Convolutional Neural Networks (1D-CNN):** Extracting localized translation-invariant kinematic patterns and sudden shock signatures with minimal computational footprint.
* **Hybrid Conv-LSTM / TCN Models:** Combining the spatial feature extraction of 1D convolutions with the temporal sequence modeling of recurrent layers.
* **Handling Extreme Class Imbalance:** Aggressive maneuvers represent $< 5\%$ of total driving time. Techniques include class-weighted cross-entropy, Focal Loss, and SMOTE/jittering for synthetic temporal augmentation.

### C. Behavioural Risk Scoring & Statistical Mathematics
* **Continuous Safety Index:** Mathematical formulation mapping discrete classified events (harsh brake, aggressive acceleration, overspeeding, swerving) to a continuous scale $[0, 100]$.
* **Temporal Decay & Recovery Dynamics:** Implementing exponential moving decay so a single defensive brake does not permanently ruin a rider's daily score, while persistent erratic behavior drives the score down non-linearly.
* **Speed-Weighted Severity Scoring:** Modulating maneuver penalty as a quadratic function of vehicle velocity ($Penalty \propto v^2 \cdot |a_x|$), acknowledging that a harsh maneuver at $80\text{ km/h}$ carries exponentially higher kinetic energy than one at $15\text{ km/h}$.

### D. Automotive Telematics & Systems Integration
* **Ecosystem Protocol Literacy:** Deep comprehension of CAN Bus (ISO 11898), OBD-II / UDS vehicle parameters, and MQTT publish/subscribe messaging architectures.
* **Contract-Driven Engineering:** Rigorous interface development adhering strictly to schemas defined between IOT-05, AI-01, AI-04, and AI-06.
* **Edge & Cloud Deployment Preparedness:** Model quantization (INT8, FP16) and conversion to ONNX format to support future execution on embedded edge hardware (Radxa Cubie A7S).

---

## 3. Autonomous AI Agent Operating Skills

For autonomous agents interacting with this repository, the following operational competencies are enforced:
1. **Architectural Guardrails:** Never introduce code or schemas that attempt to build an independent IoT telemetry receiver, persistent cloud vehicle database, or generic data cleaning pipeline.
2. **Deterministic Reproducibility:** Ensure all random seeds, time-series splits (grouped by `trip_id` or `vehicle_id` to prevent data leakage), and preprocessing parameters are frozen and documented.
3. **Property-Based Verification:** Implement test assertions verifying physical invariants (e.g., speed $\ge 0$, probability sums $= 1.0$, safety score $\in [0, 100]$).
