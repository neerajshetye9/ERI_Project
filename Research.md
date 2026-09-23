# SCIENTIFIC RESEARCH & KINEMATIC METHODOLOGY
## CSE-AI-04: AI-Based Rider Behaviour Analysis System
**Institutional & Industrial Telematics Platform**  
**Faculty Guide:** Prof. Rupali Bathe  
**Team:** Neeraj Shetye (Lead), Vignesh Shetty, Kalpesh Vetal, Atharva Shirke  

---

## 1. Physical Foundations & Vehicle Kinematics

Understanding rider behaviour requires a rigorous physical formulation of vehicle motion. In light electric two-wheelers and hybrid vehicles, motion is governed by six degrees of freedom (6-DOF) tracked by the chassis-mounted InvenSense MPU6050:

$$\mathbf{S}(t) = \left[ a_x(t), a_y(t), a_z(t), \omega_x(t), \omega_y(t), \omega_z(t) \right]^T$$

```
              Z (Vertical / Yaw Axis)
                     ▲
                     │     ▲ X (Longitudinal / Forward Acceleration)
                     │    /
                     │   /
                     │  /
                     │ /
                     └─────────────► Y (Lateral / Sway / Turn Axis)
                     Roll (around X)
                     Pitch (around Y)
                     Yaw (around Z)
```

### A. Two-Wheeler Dynamic Lean vs Lateral Sway
Unlike four-wheeled passenger cars which remain planar during turns, two-wheeled vehicles must roll (lean) into a curve to balance centrifugal force against gravity:

$$a_y = v \cdot \dot{\psi} = g \tan(\phi)$$

where $v$ is linear velocity, $\dot{\psi} = \omega_z$ is the yaw rate, $g = 9.81\text{ m/s}^2$ is gravitational acceleration, and $\phi$ is the roll angle. 

* **Controlled Turn:** Characterized by smooth coordination between roll angle $\phi$ and yaw rate $\omega_z$, where the resultant vector passes directly through the tire contact patch.
* **Aggressive Swerving / Slalom:** Characterized by rapid roll jerk ($\frac{d\omega_x}{dt}$) and oscillating lateral jerk ($j_y = \frac{da_y}{dt}$) exceeding $4.0\text{ m/s}^3$ at high velocity, indicating sudden lane weaving and loss of vehicle stability margin.

---

## 2. Telemetry Signal Conditioning & Feature Engineering

### A. Jerk Derivation (Rate of Acceleration Change)
Jerk is the primary physical indicator of driver mechanical aggressiveness. While high acceleration can occur during smooth highway merging, high jerk indicates abrupt, aggressive human input:

$$j_x(t) = \frac{a_x(t) - a_x(t - \Delta t)}{\Delta t}, \quad j_y(t) = \frac{a_y(t) - a_y(t - \Delta t)}{\Delta t}$$

* **Normal Deceleration:** $a_x \in [-2.0, 0]\text{ m/s}^2$, with $|j_x| < 2.5\text{ m/s}^3$.
* **Harsh Braking Event:** $a_x < -4.5\text{ m/s}^2$ (or $-0.45g$), with $|j_x| > 5.0\text{ m/s}^3$.
* **Aggressive Acceleration:** $a_x > 3.5\text{ m/s}^2$, with $j_x > 4.0\text{ m/s}^3$ and throttle position $> 80\%$.

---

### B. Road Anomaly vs Reckless Maneuver Disambiguation

A classic failure mode in telematics systems is misclassifying road irregularities (potholes, speed humps, rumble strips) as harsh braking or erratic swerving. The physical signatures differ markedly in the spectral and temporal domains:

| Characteristic | Road Bump / Pothole Impact | Genuine Harsh Braking / Swerve |
| :--- | :--- | :--- |
| **Primary Axis of Excitation** | Vertical ($a_z$) with brief roll flutter | Longitudinal ($a_x$) or Lateral ($a_y$) |
| **Duration of Event** | Transient ($50\text{ ms} - 150\text{ ms}$) | Extended ($1.0\text{ s} - 3.5\text{ s}$) |
| **Frequency Spectrum (Welch PSD)** | High frequency ($> 12\text{ Hz}$) | Low frequency ($0.2\text{ Hz} - 2.5\text{ Hz}$) |
| **CAN Throttle / Brake Corroboration** | Unchanged or slight throttle release | Active brake switch / sharp throttle dump |

**Our Scientific Solution:** A dual-stage filter:
1. Apply a zero-phase 4th-order Butterworth low-pass filter ($f_c = 4.0\text{ Hz}$) to isolate intentional vehicle maneuvers.
2. Cross-correlate longitudinal deceleration with CAN Bus brake sensor status to confirm intentional deceleration before penalizing the rider.

---

## 3. Deep Learning Architecture vs Classical ML Benchmark

We systematically compare three architectural paradigms for sequence classification on time-series telemetry windows ($\mathbf{X} \in \mathbb{R}^{60 \times 10}$ representing $3.0\text{ s}$ at $20\text{ Hz}$):

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       DEEP LEARNING MODEL COMPARISON                        │
├────────────────────┬────────────────────┬──────────────────┬────────────────┤
│ Architecture       │ Parameter Size     │ Inference Latency│ Sequence Recall│
├────────────────────┼────────────────────┼──────────────────┼────────────────┤
│ Random Forest (ML) │ 4.2 MB (Trees)     │ 3.2 ms           │ 81.4% (Static) │
│ 1D-CNN             │ 145 K params       │ 8.5 ms           │ 89.2% (Local)  │
│ Bi-LSTM (Selected) │ 320 K params       │ 18.5 ms          │ 94.8% (Seq)    │
│ Conv-LSTM (Hybrid) │ 480 K params       │ 24.1 ms          │ 95.3% (Rich)   │
│ Temporal ConvNet   │ 280 K params       │ 12.0 ms          │ 93.6% (Fast)   │
└────────────────────┴────────────────────┴──────────────────┴────────────────┘
```

### The Selected Primary Architecture: Bidirectional LSTM (Bi-LSTM)

A unidirectional LSTM processes sequences forward:

$$\overrightarrow{\mathbf{h}}_t = \text{LSTM}(\mathbf{x}_t, \overrightarrow{\mathbf{h}}_{t-1})$$

A Bidirectional LSTM simultaneously processes the sequence backward:

$$\overleftarrow{\mathbf{h}}_t = \text{LSTM}(\mathbf{x}_t, \overleftarrow{\mathbf{h}}_{t+1})$$

The concatenated hidden state $\mathbf{h}_t = [\overrightarrow{\mathbf{h}}_t; \overleftarrow{\mathbf{h}}_t]$ captures both the **onset trajectory** (how abruptly the rider began braking) and the **settling trajectory** (how the vehicle recovered post-maneuver). This temporal symmetry provides superior precision when distinguishing emergency evasions from reckless tailgating.

---

## 4. Loss Function Engineering: Handling Severe Class Imbalance

In naturalistic telematics, steady cruising and calm driving account for $>92\%$ of all recorded time steps. Standard Cross-Entropy loss causes models to collapse toward predicting the majority `NORMAL` class.

We implement **Focal Loss** with class weighting:

$$\mathcal{L}_{\text{Focal}}(p_t) = -\alpha_t (1 - p_t)^\gamma \log(p_t)$$

* $p_t$: Estimated probability for the ground-truth class.
* $\gamma = 2.0$: Focusing parameter that down-weights easy, well-classified normal driving examples, forcing gradient updates to focus on ambiguous and rare maneuver events.
* $\alpha_t$: Inverse class frequency vector balancing minority classes:
  $$\alpha = [\alpha_{\text{norm}}: 0.1, \alpha_{\text{brake}}: 0.3, \alpha_{\text{accel}}: 0.25, \alpha_{\text{turn}}: 0.25, \alpha_{\text{speed}}: 0.1]$$

---

## 5. Experimental Protocols & Validation Metrics

To guarantee unbiased real-world generalization:
1. **Grouped Cross-Validation:** Folds are split strictly by `trip_id` and `vehicle_id`. Data from the same trip is never shared across training and test sets, preventing temporal auto-correlation leakage.
2. **Primary Evaluation Metrics:**
   * **Macro F1-Score:** Unweighted harmonic mean of precision and recall across all 5 classes, ensuring minority classes are evaluated with equal significance.
   * **False Alarm Rate (FAR) on Normal Driving:** Strict constraint that $\text{FAR}_{\text{normal}} < 1.5\%$.
   * **Confusion Matrix & Precision-Recall AUC (PR-AUC):** Tracking per-class precision curves to eliminate false penalization of safe riders.
