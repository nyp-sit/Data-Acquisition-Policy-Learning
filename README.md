# Data Acquisition & Policy Learning

**Specialist Diploma in Embodied AI · Competency Unit**

16-lesson delivery plan · SO-101 to Unitree G1 · Isaac Sim / Isaac Lab + LeRobot

Eight lecture–practical blocks that take beginners through the embodied AI development cycle in the order of the proposed plan: foundations, data, imitation learning in simulation, imitation learning on the real arm (task-specific policies, then vision-language-action models), evaluation and deployment, then reinforcement learning in simulation and on the arm. Every practical runs on the SO-101, and every lesson closes with a humanoid extension that shows how the same idea scales to the Unitree G1.

| | |
|---|---|
| **Lessons** | 16 × 3 h (8 blocks) |
| **Pattern** | Lecture week → practical week |
| **Contact time** | 48 h (24 lecture + 24 practical) |
| **Order** | Data → IL (sim → arm) → VLA → Evaluate → RL |
| **Simulation** | Isaac Sim 5.1 / Isaac Lab 2.3 + LeIsaac |
| **Hardware** | SO-101 pods · Unitree G1 (extension) |

> **Status:** outline for course development. Each lesson lists what to cover and the resources to build it from. Assessment is designed separately and is not part of this document. Sources checked 21–22 November 2026.

> **Scope of this README:** covers Sections 1–3 of the delivery plan only. Section 4 (Lesson plans L1–L16) and Section 5 (Resource library) are intentionally omitted.

## Contents

- [1 Planning assumptions](#1-planning-assumptions)
  - [1.1 Platform and tool baseline](#11-platform-and-tool-baseline)
  - [1.2 Compute tiers](#12-compute-tiers)
- [2 Key focus areas and learning outcomes](#2-key-focus-areas-and-learning-outcomes)
- [3 Course structure](#3-course-structure)
  - [3.1 The learning spine](#31-the-learning-spine)
  - [3.2 Week-by-week timeline](#32-week-by-week-timeline)
  - [3.3 Lesson formats](#33-lesson-formats)
  - [3.4 How each lesson secures the last one](#34-how-each-lesson-secures-the-last-one)
  - [3.5 Coverage matrix](#35-coverage-matrix)
  - [3.6 The SO-101 → Unitree G1 thread](#36-the-so-101--unitree-g1-thread)

---

## 1 Planning assumptions

Taken from the proposed 16-lesson plan and the earlier planning decisions for this unit. Change any of them and the points noted need re-checking.

- 16 lessons over 16 weeks, one 3-hour lesson per week. Each block is a lecture week followed by a practical week that uses that lecture directly.
- Assessment (tests, assignment) is designed separately. Each lesson keeps its gate evidence so that the assessment can be built on artefacts learners already produce.
- Learners are adult beginners in robotics with the SDAAI basics: Python, neural networks and supervised learning. No prior robotics, simulation or RL is assumed.
- One SO-101 leader + follower pair per pod of 3–4 learners, each pod with a front camera and a wrist camera. Every learner has a PC with an RTX-class GPU that runs Isaac Sim.
- The **Unitree G1** is the humanoid example in every lesson. Learners meet it through simulation (LeRobot's MuJoCo mode, Isaac Lab, Isaac Lab-Arena), public datasets and published models. If the school has a physical G1, only the instructor operates it, on a gantry, following Unitree's and NVIDIA's safety procedures.
- Contact time is 48 h. If the unit must show 60 notional hours, the balance (12 h) is guided self-study: pre-reading, training runs between lessons and extra recording.

### 1.1 Platform and tool baseline

Pin these versions for the cohort and re-check them one month before Week 1.

| Tool | Version / status (Nov 2026) | Role in this unit |
|---|---|---|
| [Isaac Sim](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/index.html) + [Isaac Lab](https://isaac-sim.github.io/IsaacLab) | 5.1.0 + 2.3.x, pinned. Verified on the lab laptop. Isaac Sim 6.x and Isaac Lab 3.0 are released, but `isaac_so_arm101` and `unitree_rl_lab` still target 5.1 / 2.3. | Simulation, joint-dynamics lab, RL training, simulated teleoperation |
| [LeIsaac](https://github.com/LightwheelAI/leisaac) | Current main; its HDF5 → LeRobot converter pins an older LeRobot | SO-101 teleoperation and data collection inside Isaac Lab |
| [LeRobot](https://huggingface.co/docs/lerobot/en) | 0.7.x current stable; dataset format v3.0 | Recording, datasets, training (ACT, Diffusion, VQ-BeT, SmolVLA, π0/π0.5, GR00T), deployment, G1 support |
| [LeLab](https://huggingface.co/docs/lerobot/main/en/lelab) | Official LeRobot GUI; SO-101 only | Beginner-friendly calibrate → teleoperate → record → train (local or HF Jobs) → run |
| [MakerMods Lab](https://makermods-app-landing.pages.dev/) | Browser app, closed beta; SO-101, XLeRobot, reBot | Teleop and recording in the browser, cloud GPU training, remote inference |
| [NVIDIA Isaac Teleop](https://nvidia.github.io/IsaacTeleop/release/1.4.x/getting_started/lerobot/index.html) | 1.4.x | XR controller or SO-101 leader teleoperation, in simulation and on the real arm |
| [Isaac Lab-Arena](https://isaac-sim.github.io/IsaacLab-Arena/main/pages/references/release_notes.html) + [GR00T E2E workflow](https://nvidia-isaac.github.io/GR00T-E2E-Reference-Workflow/) | Reference workflow for the G1 | Humanoid examples: teleoperation, GR00T 1.7 post-training, evaluation, deployment |
| [Isaac GR00T N1.7](https://github.com/NVIDIA/Isaac-GR00T) | GA; in LeRobot as `policy.type=groot` (replaces N1.5) | VLA lesson; inference 16 GB+, fine-tuning 40 GB+ GPU memory |
| Unitree: [unitree_rl_lab](https://github.com/unitreerobotics/unitree_rl_lab), [unitree_mujoco](https://github.com/unitreerobotics/unitree_mujoco), [xr_teleoperate](https://github.com/unitreerobotics/xr_teleoperate), [unitree_sim_isaaclab](https://github.com/unitreerobotics/unitree_sim_isaaclab), [unitree_IL_lerobot](https://github.com/unitreerobotics/unitree_IL_lerobot) | `unitree_rl_lab` targets Isaac Sim 5.1 / Isaac Lab 2.3 | Humanoid extension: locomotion RL, sim-to-sim, XR data, IL |

### 1.2 Compute tiers

| Policy | Where it trains | GPU memory guide | In this unit |
|---|---|---|---|
| ACT, Diffusion Policy, VQ-BeT | Lab PC GPU or cloud (LeLab, MakerMods Lab) | Consumer RTX GPU | Every pod trains ACT; Diffusion / VQ-BeT optional |
| SmolVLA (~450 M) | Lab GPU server or cloud | 24 GB class | Every pod fine-tunes (or uses the class model) |
| GR00T N1.7 (3 B) | Data-centre GPU | 40 GB+ to fine-tune, 16 GB+ to run | Instructor-run or published checkpoint |
| π0 / π0.5 (~3 B) | Data-centre GPU | Data-centre class | Demonstration only |
| SO-101 Reach (PPO) | Learner PC (Isaac Lab) | Isaac Sim minimum | Every learner trains |
| G1 velocity (PPO) | Strong workstation GPU | High-end RTX | Instructor pre-trains; learners play and compare |

---

## 2 Key focus areas and learning outcomes

The four key focus areas from the brief stay the spine of every lesson. The humanoid extension runs across all four.

| Code | Key focus | What it covers in the 16-lesson order | Main LO |
|---|---|---|---|
| K1 | Concepts of embodied AI development | The sense–decide–act loop, robot basics and joint dynamics, the development cycle, and the classification of policies by training method and model family. | LO1–LO4 (context), LO3 |
| K2 | Data collection methods | Teleoperation in simulation and on the real arm, phone, XR/VR and handheld devices, domain randomisation, dataset quality, and merging simulated and real data. | LO1 |
| K3 | Control policy development | Imitation learning in simulation, then on the arm (ACT, Diffusion Policy, VQ-BeT, then SmolVLA, GR00T N1.7, π0), then reinforcement learning in Isaac Lab taken to the arm. | LO2, LO3 |
| K4 | Evaluation, deployment and failure analysis | Deployment targets, task-specific protocols, success rates with confidence intervals, failure taxonomies and improvement loops. | LO4 |

### Learning outcomes

| LO | Statement |
|---|---|
| LO1 | Generate curated high-fidelity datasets using teleoperation, kinesthetic systems, and domain-randomised simulations for policy training. |
| LO2 | Develop control policies for embodied systems using imitation learning and reinforcement learning approaches. |
| LO3 | Integrate vision-language-action models and world action models for the orchestration of high-level planning and low-level execution of complex tasks. |
| LO4 | Evaluate policy performance and analyse failure modes against task-specific benchmarks across embodied systems. |

---

## 3 Course structure

### 3.1 The learning spine

Eight blocks, each a lecture week followed by a practical week, in the order of the proposed plan. Imitation learning is taught first because it uses the data from block B directly; reinforcement learning closes the unit as the second training method.

| Block | Lessons | Weeks | Stage | Theme | Why it sits here | Humanoid extension |
|---|---|---|---|---|---|---|
| A | L1–L2 | 1–2 | Foundations | Embodied AI and the toolchain | Learners need the vocabulary (joint, observation, action, policy), hands-on familiarity with Isaac Sim and the real SO-101, and a feel for joint dynamics (stiffness, damping, target vs actual) before any method makes sense. | G1 body, control layers, PD joints |
| B | L3–L4 | 3–4 | Data and collection | Collecting robot data three ways | Every training method consumes either a dataset or a randomised simulator. Simulated, real and second-device data are recorded and merged here and reused in every later block. VR and handheld methods are introduced. | XR teleoperation, exoskeleton, G1 datasets |
| C | L5–L6 | 5–6 | What is a policy? IL in simulation | Policies and training, first in simulation | Learners understand what a policy is and how it is trained, using the block B data. Simulation gives free resets and many safe evaluation trials before the real arm. | Isaac Lab-Arena G1 sim pipeline |
| D | L7–L8 | 7–8 | IL sim → arm (task-specific) | ACT, Diffusion Policy, VQ-BeT on merged data | The step from simulation to the real arm: merging simulated and real data, training for the real robot, and improving data collection and training from real results. | unitree_IL_lerobot, larger action space |
| E | L9–L10 | 9–10 | IL sim → arm (VLA) | SmolVLA, GR00T N1.7, π0 | Compares the IL model families, from task-specific to VLA, on the same pod data plus a sentence; adds instruction following and orchestration. | GR00T N1.7 G1 embodiment, Gemini Robotics on Apollo |
| F | L11–L12 | 11–12 | Evaluate and deploy | Deploying, evaluating and improving IL | The policy now works sometimes. Deployment to the target hardware and evaluation turn that into a number with a confidence interval and a fix to try. | LEAPP → Jetson Thor, humanoid metrics and safety |
| G | L13–L14 | 13–14 | RL in simulation | Reinforcement learning in Isaac Lab | RL is the other training method: a reward instead of demonstrations. It lives in simulation and reuses the randomisation and joint-dynamics ideas from blocks A–B. | G1 velocity locomotion |
| H | L15–L16 | 15–16 | RL sim → arm | Taking an RL policy to the real arm | The reality gap for RL. A reach policy transfers because everything it observes can be measured on the real arm. The block ends by benchmarking every policy the pod built. | Isaac Lab → MuJoCo → real G1 ladder |

### 3.2 Week-by-week timeline

| Week | Lesson | Type | Title |
|---|---|---|---|
| 1 | L1 | Lecture | Embodied AI: how a robot senses, decides and acts |
| 2 | L2 | Practical | Meet the tools: the SO-101 in Isaac Sim and on the bench |
| 3 | L3 | Lecture | Robot data: formats, collection methods and quality |
| 4 | L4 | Practical | Collect data three ways and merge it |
| 5 | L5 | Lecture | What is a policy? Learning from demonstrations in simulation |
| 6 | L6 | Practical | Train and test an imitation policy in simulation |
| 7 | L7 | Lecture | From simulation to the real arm with task-specific IL policies |
| 8 | L8 | Practical | Train ACT on merged sim + real data and run it on the SO-101 |
| 9 | L9 | Lecture | Vision-language-action models: SmolVLA, GR00T N1.7 and π0 |
| 10 | L10 | Practical | Fine-tune and run a VLA on the SO-101 |
| 11 | L11 | Lecture | Deploy, evaluate and improve a policy |
| 12 | L12 | Practical | Deploy, evaluate and improve the pod's best IL policy |
| 13 | L13 | Lecture | Reinforcement learning in Isaac Lab |
| 14 | L14 | Practical | Train RL policies in Isaac Lab: SO-101 Reach and G1 walking |
| 15 | L15 | Lecture | Taking an RL policy to the real robot |
| 16 | L16 | Practical | Run the Reach policy on the SO-101 and benchmark every policy |

Assessment slots are not shown; they are added when the assessment is designed.

### 3.3 Lesson formats

Both formats leave room for explanation and for learners to try things. Beginners need the breaks and the recap time; do not compress them.

#### Lecture (3 h)

| Time | Segment | Purpose |
|---|---|---|
| 0:00–0:15 | Entry check and recap | Short quiz on the previous lesson's gate items. Re-teach anything most of the class misses. |
| 0:15–1:00 | Part 1 | New concept with a worked example. |
| 1:00–1:10 | Break | |
| 1:10–1:55 | Part 2 | New concept with a live demo or video. |
| 1:55–2:05 | Break | |
| 2:05–2:30 | Part 3 | Concept that sets up the practical. |
| 2:30–2:45 | Humanoid extension | The same idea on the Unitree G1: what changes and what stays the same. |
| 2:45–3:00 | Activity and exit ticket | Pair activity, then a 3–5 question exit ticket. Preview the practical. |

#### Practical (3 h) with station rotation

| Time | Segment | Purpose |
|---|---|---|
| 0:00–0:15 | Briefing and safety | Recap the lecture idea the practical tests. Safety rules for the arm. Assign stations. |
| 0:15–1:25 | Rotation 1 | Group A at the Sim station (individual PCs). Group B at the Arm station (SO-101 pod). |
| 1:25–1:35 | Break | |
| 1:35–2:35 | Rotation 2 | Groups swap stations. |
| 2:35–2:50 | Humanoid extension | G1 demo or station (simulation, datasets, checkpoints). |
| 2:50–3:00 | Debrief and gate sign-off | Pods show their gate evidence. The instructor signs it off or lists what must be finished before the next lecture. |

Some practicals are weighted to one station (L6 is mostly simulation and compute; L8, L10 and L12 are mostly arm). Where that is the case the lesson says so and gives the other station analysis or recording work.

### 3.4 How each lesson secures the last one

Three mechanisms make sure learners hold what they need before new material starts:

- **Entry check** (first 15 minutes of every lesson): a short quiz or demonstration on the previous lesson's gate items.
- **Gate evidence** (end of every lesson): a named artefact or exit ticket, signed off by the instructor; unfinished items are completed before the next lesson.
- **Hand-forward artefacts:** most practical outputs are inputs to a later practical, so a gap shows up straight away rather than at assessment time.

| Lesson | Needs from earlier | Produces | Used in |
|---|---|---|---|
| L1 | SDAAI basics | Vocabulary, lifecycle course map, stiffness/damping predictions, SO-101 vs G1 table | L2 |
| L2 | L1 | Calibration files, joint table, gain-tuning table, tracking-error table | L4, L7, L8, L14, L15 |
| L3 | L1–L2 | Dataset structure, device comparison, quality rules, alignment checklist | L4 |
| L4 | L3 + L2 calibration | Sim, real and second-device datasets; merged dataset; quality log | L6, L8 |
| L5 | L4 datasets | Policy classification, training basics, simulation training plan | L6 |
| L6 | L5 plan + L4 sim data | Simulation-trained ACT, simulation evaluation sheet, parameter worksheet | L7, L8 |
| L7 | L6 failures + L2 tables | Sim-to-real strategy, mix ratio, 3-run training plan | L8 |
| L8 | L7 plan + L4 routine | 50-episode real dataset, datasheet, 3-way ACT comparison | L10, L12 |
| L9 | L5, L7–L8 | VLA concepts, latency budget, two-task data plan | L10 |
| L10 | L9 plan + L8 dataset | Two-task dataset, fine-tuned VLA, confusion matrix, VLA vs ACT | L11, L12 |
| L11 | L8, L10 results | Deployment checklist, evaluation protocol, CI method, failure taxonomy | L12, L16 |
| L12 | L11 protocol + best IL checkpoint | Evaluation sheet, failure reel, targeted/DAgger data, retraining job | L14, L16 |
| L13 | Blocks C–F as contrast; L2–L3 | RL concepts, reward table, four predictions | L14 |
| L14 | L13 + L2 joint table | Reach checkpoints (randomised on/off), reward-variant comparison, unit table, re-measured IL result | L15, L16 |
| L15 | L14 + L7 + L11 | Deployment contract, bridge diagram, safety envelope, RL metrics | L16 |
| L16 | L15 + L14 + L8–L12 | Sim vs real error table, RL failure log, pod benchmark | Assessment (designed separately) |

### 3.5 Coverage matrix

● primary ◐ secondary · G1 = depth of the humanoid extension

| Lesson | K1 | K2 | K3 | K4 | LO1 | LO2 | LO3 | LO4 | G1 |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| L1 | ● | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ● |
| L2 | ● | ◐ | | | ● | | | ◐ | ◐ |
| L3 | ◐ | ● | | | ● | | | ◐ | ● |
| L4 | | ● | | ◐ | ● | | | ◐ | ◐ |
| L5 | ● | | ● | | ◐ | ● | | | ● |
| L6 | | ◐ | ● | | ◐ | ● | | ◐ | ◐ |
| L7 | | ◐ | ● | | ◐ | ● | | ◐ | ● |
| L8 | | ● | ● | ◐ | ● | ● | | ◐ | ◐ |
| L9 | ● | | ● | | | ◐ | ● | | ● |
| L10 | | | ● | ◐ | ◐ | | ● | ◐ | ◐ |
| L11 | | | ◐ | ● | | ◐ | | ● | ● |
| L12 | | ◐ | ◐ | ● | ◐ | ◐ | | ● | ◐ |
| L13 | ◐ | | ● | | | ● | | | ● |
| L14 | | | ● | ◐ | ◐ | ● | | ◐ | ● |
| L15 | ● | | ● | ◐ | | ● | ◐ | ● | ● |
| L16 | | | ● | ● | | ● | | ● | ◐ |

### 3.6 The SO-101 → Unitree G1 thread

Each lesson's humanoid extension adds one row to this comparison. Learners practise on the SO-101 and see the same idea at humanoid scale.

| Concept | SO-101 (hands-on) | Unitree G1 (extension) | Lessons |
|---|---|---|---|
| Body | 5 arm joints + gripper, fixed to the table | 23 or 29 body joints, floating base; Dex1 grippers or Dex3-1 hands | L1–L2 |
| Low-level control | STS3215 servo PD (LeRobot P 16 / D 32); simulated joint drive stiffness and damping | PD per joint; balance by a whole-body controller (GR00T WBC, Holosoma, SONIC, AGILE) | L1–L2 |
| Data collection | Leader–follower, keyboard and leader in LeIsaac, phone, XR (Isaac Teleop) | XR hand tracking (xr_teleoperate; Isaac Teleop + AGILE), exoskeleton in LeRobot | L3–L4 |
| IL in simulation | LeIsaac scene → ACT → simulation evaluation | Isaac Lab-Arena apple-to-plate → GR00T 1.7 → Arena evaluation | L5–L6 |
| Task-specific IL | ACT / Diffusion / VQ-BeT on 6-number actions | ACT / Diffusion on ~28-number arm + hand actions (unitree_IL_lerobot) | L7–L8 |
| VLA | SmolVLA, GR00T N1.7 (`new_embodiment`), π0 | GR00T N1.7 (`UNITREE_G1`), π0.5 in LeRobot, Gemini Robotics on Apollo | L9–L10 |
| Deploy and evaluate | Lab GPU, remote or Jetson; success rate with CI | LEAPP export → Jetson AGX Thor; success, falls, interventions; gantry safety | L11–L12 |
| RL in simulation | Reach with PPO, ~1,024 environments | Velocity locomotion with PPO, thousands of environments | L13–L14 |
| RL sim → real | Bridge script and deployment contract on a servo arm | Isaac Lab → MuJoCo sim-to-sim → real G1 on a gantry | L15–L16 |
