# ACADEMIC, INDUSTRIAL & STANDARDS REFERENCES
## CSE-AI-04: AI-Based Rider Behaviour Analysis System
**Institutional & Industrial Telematics Platform**  
**Faculty Guide:** Prof. Rupali Bathe  
**Team:** Neeraj Shetye (Lead), Vignesh Shetty, Kalpesh Vetal, Atharva Shirke  

---

## 1. Landmark Academic Literature on Driving & Riding Behaviour

### A. Deep Learning & Time-Series Sequence Modeling for Telematics
1. **Romera, E., Bergasa, L. M., & Arroyo, R. (2016).**  
   *"Need for Speed: Real-time driving style analysis on smartphones."*  
   *IEEE Transactions on Intelligent Transportation Systems*, 17(7), 2009–2021.  
   *Key Takeaway:* Established baseline sliding window segmentation (3–5 seconds) for longitudinal and lateral acceleration to distinguish calm, normal, and aggressive driving states.
2. **Saleh, K., Hossny, M., & Nahavandi, S. (2018).**  
   *"Driving Behavior Classification Based on Sensor Data Fusion Using LSTM Recurrent Neural Networks."*  
   *2018 IEEE 21st International Conference on Intelligent Transportation Systems (ITSC)*, pp. 1653–1658.  
   *Key Takeaway:* Proved that Long Short-Term Memory (LSTM) networks outperform classical static feature classifiers (SVM, RF) by modeling continuous temporal dependencies in acceleration and gyro signals.
3. **Bai, S., Kolter, J. Z., & Koltun, V. (2018).**  
   *"An Empirical Evaluation of Generic Convolutional and Recurrent Networks for Sequence Modeling."*  
   *arXiv preprint arXiv:1803.01271*.  
   *Key Takeaway:* Demonstrated that Temporal Convolutional Networks (TCN) with causal dilated convolutions match or exceed LSTMs in capturing long-range sequences while offering parallelized training and constant inference latency.
4. **Lin, T. Y., Goyal, P., Girshick, R., He, K., & Dollár, P. (2017).**  
   *"Focal Loss for Dense Object Detection."*  
   *IEEE International Conference on Computer Vision (ICCV)*, pp. 2980–2988.  
   *Application to AI-04:* Leveraged to solve extreme class imbalance where normal driving constitutes $>90\%$ of telemetry and aggressive maneuvers represent $<5\%$.

---

### B. IMU Kinematics, Sensor Fusion & Road Anomaly Separation
5. **Eren, H., Celikoglu, H. B., & Cigizoglu, H. K. (2017).**  
   *"A Smartphone-Based System for Detecting Driving Style and Dangerous Driving Events."*  
   *Transportation Research Part C: Emerging Technologies*, 80, 16–35.  
   *Key Takeaway:* Detailed kinematic thresholds for lateral acceleration ($a_y > 0.4g$ for aggressive turning) and longitudinal deceleration ($a_x < -0.45g$ for harsh braking).
6. **Harikrishnan, P. M., & Gopi, V. P. (2019).**  
   *"Vehicle Vibration Signal Processing for Road Surface Roughness and Pothole Detection Using Accelerometer."*  
   *IEEE Sensors Journal*, 19(21), 10058–10067.  
   *Application to AI-04:* Provides the scientific basis for filtering high-frequency vertical shocks ($a_z$) from chassis dynamics to prevent road bumps from triggering false aggressive driving scores.
7. **Madgwick, S. O., Harrison, A. J., & Vaidyanathan, R. (2011).**  
   *"Estimation of IMU and MARG Orientation Using a Novel Gradient Descent Analytical Representation."*  
   *IEEE International Conference on Rehabilitation Robotics (ICORR)*, pp. 1–7.  
   *Key Takeaway:* Sensor orientation tracking algorithm used for gravity vector compensation in variable-mount IMUs.

---

## 2. Public Benchmark Telematics Datasets

1. **UAH-DriveSet (University of Alcalá):**  
   *Source:* University of Alcalá Intelligent Systems Lab.  
   *Content:* Comprehensive naturalistic driving dataset capturing smartphone IMU, GPS, OBD-II data across calm, normal, and aggressive driving styles on motorways and secondary roads. Serves as our reference baseline for signal amplitude validation.
2. **Honda Research Institute Driving Dataset (HDD):**  
   *Source:* Honda Research Institute USA.  
   *Content:* 104 hours of real-world driving data annotated with driving maneuvers, turn behaviors, intersection events, and braking patterns.
3. **Smartphone-Based Driver Behavior Dataset (Kaggle / Canadian Institute for Cybersecurity):**  
   *Content:* Multichannel accelerometer, gyroscope, and magnetometer time-series capturing aggressive acceleration, sudden braking, and sharp turns.

---

## 3. Automotive & Industrial Engineering Standards

1. **SAE J1939 Standards Collection:**  
   *Title:* Recommended Practice for a Serial Control and Communications Heavy Duty Vehicle Network.  
   *Relevance:* Defines standardized Parameter Group Numbers (PGNs) and Suspect Parameter Numbers (SPNs) for vehicle speed, throttle position, brake switch status, and engine/motor torque transmitted over CAN Bus.
2. **ISO 26262: Road Vehicles — Functional Safety:**  
   *Relevance:* Automotive Safety Integrity Level (ASIL) principles. Ensures that while AI-04 operates as an advanced driver monitoring and decision-support system, its output interfaces adhere to deterministic fault-tolerant error boundaries.
3. **ISO 11898-1: Road Vehicles — Controller Area Network (CAN):**  
   *Relevance:* Governs the physical and data link layers implemented upstream by **CSE-IOT-02** (MCP2515/TJA1050) providing CAN telemetry to the cloud platform.
4. **Euro NCAP Driver Monitoring Assessment Protocol (2023+):**  
   *Relevance:* Sets standardized test criteria for evaluating driver attention, erratic driving trajectory detection, and proactive intervention systems.

---

## 4. Hardware Datasheets & Architecture Specifications

1. **InvenSense MPU-6050 MotionTracking Device:**  
   *Document:* PS-MPU-6000A-00, Rev 3.4.  
   *Specifications:* 3-axis MEMS accelerometer ($\pm 2g, \pm 4g, \pm 8g, \pm 16g$), 3-axis MEMS gyroscope ($\pm 250, \pm 500, \pm 1000, \pm 2000^\circ/s$), integrated Digital Motion Processor (DMP), I²C interface at up to 400 kHz. Used upstream in **CSE-IOT-01**.
2. **Radxa Cubie A7S Single-Board Computer:**  
   *Specifications:* Quad-core ARM Cortex-A53 processor, Linux Ubuntu Core, onboard UART/GPIO, embedded SQLite engine. Used upstream in **CSE-IOT-03**.
3. **Microchip MCP2515 Stand-Alone CAN Controller with SPI:**  
   *Document:* DS21801G. High-speed CAN controller implementing CAN 2.0B up to 1 Mb/s. Used upstream in **CSE-IOT-02**.
4. **NXP TJA1050 High-Speed CAN Transceiver:**  
   *Document:* Rev 06. Interface between CAN protocol controller and physical bus lines. Used upstream in **CSE-IOT-02**.

---

## 5. Institutional Project Documents

1. **`prob_iot_st.xlsx`:**  
   *Sheet:* `CSE-IOT PS`  
   *Official Institutional Problem Statement Document* defining scope, technologies, faculty guides, and team rosters for CSE-IOT-01 through CSE-IOT-06.
2. **`probstAI (2).xlsx`:**  
   *Sheet:* `Sheet 1`  
   *Official Institutional Problem Statement Document* defining scope, technologies, faculty guides, and team rosters for CSE-AI-01 through CSE-AI-06.
