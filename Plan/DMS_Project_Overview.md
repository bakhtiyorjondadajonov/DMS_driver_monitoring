# 🚗 AI Driver Monitoring System (DMS)

## Project Overview & Feature Specification

> **An open-source edge-AI system that keeps drivers safe and gives car owners control over who drives their vehicle.**

| Field | Value |
| --- | --- |
| **Project name** | AI Driver Monitoring System (DMS) |
| **Document** | Overview & Features |
| **Version** | 1.0 |
| **License** | MIT (proposed) |
| **Status** | Pre-MVP, software-first development |

---

## 1. What is this project?

The AI Driver Monitoring System is an open-source computer vision platform that runs on a small computer inside a car (Raspberry Pi or Jetson Nano) with a single camera pointed at the driver. It does two fundamentally different things at the same time:

**Safety monitoring** — it watches the driver in real time and detects dangerous states like drowsiness, microsleep, fatigue, and distraction. When something dangerous is detected, it plays an audio alert to wake the driver up.

**Driver authorization** — it recognizes who is driving. If the person behind the wheel isn't the owner or an authorized driver, the system quietly notifies the owner's phone with a photo and a short video clip. The owner can then decide: allow this person to drive (for 1 hour, 24 hours, a week, or permanently), or treat them as unauthorized.

Everything that matters for safety runs **offline, on the device itself**. No internet connection is needed to detect drowsiness, sound an alarm, or log a session. The only time the system uses the internet is to send a push notification to the owner's phone when an unknown person starts driving — and even then, no personal data leaves the device beyond a thumbnail image.

All of this is viewable through a clean web dashboard that connects over Wi-Fi, showing live driver state, session history, attention trends over time, and actionable safety suggestions.

---

## 2. Why does this project need to exist?

### 2.1 The road safety problem

Driver fatigue and distraction are among the largest causes of serious traffic accidents worldwide. Research from major road safety authorities consistently links drowsy driving to a significant share of single-vehicle highway crashes, and the effects of microsleep — where a driver's eyes close for 2-5 seconds without them realizing — can be catastrophic at highway speeds. In that time, a car travels a distance comparable to a football field with no one in control.

Despite this, reliable driver monitoring technology is currently:

- **Expensive** — factory-installed DMS systems are only available in new, high-trim vehicles (often $40K+)
- **Closed** — proprietary systems that can't be inspected, modified, or extended
- **Not retrofittable** — you can't add it to an existing car without buying a new one
- **Opaque** — the driver and owner have no visibility into what the system is actually doing or why

There is a real gap for an **open, affordable, retrofittable, transparent** driver safety system that anyone can install on a used car, inspect the source code of, and adapt to their needs.

### 2.2 The unauthorized driving problem

Separately, many car owners face a different problem: **they don't always know who is driving their car**. Common real-world situations:

- A family member lets a friend borrow the car without asking
- A teenage child takes the car without permission
- A valet, mechanic, or car-wash worker drives the car longer or farther than agreed
- A rental vehicle is driven by someone other than the registered renter
- A car is stolen, and by the time the owner notices, critical minutes have passed

Existing solutions are either heavy-handed (immobilizers that prevent driving entirely) or passive (GPS trackers that only show location after the fact). Neither answers the more useful question: **who is actually behind the wheel right now, and am I okay with them driving?**

The DMS solves this with a simple, friendly permission model. The owner enrolls people they trust through the dashboard. Friends and family can be granted time-limited permits (drive for 1 hour, 24 hours, a week). Anyone unknown triggers a silent notification to the owner with photo evidence — the driver never knows they've been flagged, which is safer for the owner and avoids awkward confrontations with legitimate friends who just aren't enrolled yet.

### 2.3 Why open-source

Because driver monitoring involves a camera watching a person inside their car, **trust is the most important feature**. A closed, proprietary system asks the user to take its word that it isn't recording everything, uploading data to strange servers, or being used for surveillance purposes it wasn't sold for.

An open-source system removes that ambiguity. Anyone can read the code, verify that face embeddings never leave the device, audit the Firebase payload, or fork the project to remove features they don't want. This is especially important for a system handling biometric data, where regulations like GDPR and Korean PIPA place real obligations on data controllers.

Open-source also means the system can be adapted to contexts the original authors didn't think about: fleet managers who want to monitor commercial drivers, researchers studying fatigue, small mobility startups who can't afford proprietary SDKs, and hobbyists who want to learn how computer vision systems work end-to-end.

---

## 3. Who is this for?

The project serves several distinct users, each with different needs:

**Individual car owners** who want to drive more safely and keep an eye on who borrows their vehicle. They install the device once, enroll themselves and their family through the dashboard, and from then on the system runs quietly in the background.

**Parents of young drivers** who want to monitor how their children drive without being in the car — attention trends over time, fatigue patterns, and who is actually driving at any given moment.

**Small fleet operators** (delivery, ride-share, company cars) who need visibility into driver safety across a small number of vehicles without buying an enterprise telematics platform.

**Developers and researchers** interested in computer vision, edge AI, or human-factor research, who benefit from an open, well-documented codebase they can learn from or build on.

**Privacy-conscious users** who want driver-monitoring capabilities but don't trust commercial systems that send data to third-party clouds.

---

## 4. Core features

The system is organized around four feature areas. Each solves a specific user problem.

### 4.1 Driver state monitoring

The foundation of the system. A single camera watches the driver's face and, using a combination of MediaPipe face landmarks and classical computer vision, computes four signals every frame:

**Eye Aspect Ratio (EAR)** — detects whether the eyes are open or closed, and for how long. Handles blinks gracefully through a 5-frame median filter so a normal blink doesn't trigger a false alarm.

**Gaze direction** — using iris landmarks, the system classifies where the driver is looking: forward (center), left, right, up, or down. Looking away from the road for more than a couple of seconds is a distraction signal.

**Head pose** — yaw, pitch, and roll angles of the head. A driver whose head is consistently tilted forward or to the side is showing fatigue or distraction.

**Attention score** — a single number between 0 and 1 that combines all of the above into a simple, glance-at-it-and-understand metric. An alert driver scores around 0.9+. A driver whose eyes are half-closed and who keeps looking at their lap scores around 0.4.

This data is computed 15-30 times per second and streamed live to the dashboard.

### 4.2 Drowsiness and fatigue detection

On top of the raw state, the system runs a small state machine that detects four specific safety events:

**Drowsy** — eyes closed for more than 1.5 seconds. Triggers a short audible beep.

**Microsleep** — eyes closed for more than 3 seconds. This is the most dangerous event; at highway speeds, the driver has just traveled roughly 90 meters without looking at the road. Triggers a louder, more urgent audio alert.

**Fatigue** — blink rate sustained above 25 per minute for a full minute. This is a subtler signal that doesn't warrant an immediate alarm but gets logged and shown in the dashboard so the driver can see the pattern.

**Distraction** — gaze off-center or head yaw beyond 30° for more than 2 seconds. Logged and shown in the dashboard.

All thresholds are adjustable in a configuration file, so users can tune the system to their own tolerance for false positives vs. false negatives.

### 4.3 Behavior analytics over time

This is what turns the system from a safety alarm into a useful long-term tool. Every minute of driving produces one row of aggregated data: average attention, blink rate, event counts, how much time was spent looking forward. Over a single drive, you get a curve. Over many drives, you get a pattern.

The dashboard visualizes this in several ways:

**Attention over session** — a line chart showing how focused the driver was throughout the drive. Most people see a clear decline after 1.5-2 hours.

**Session timeline** — when events happened, so you can see at a glance whether fatigue hit at hour 1 or hour 4.

**Cross-session comparison** — how your attention pattern looks on a typical Monday morning vs. a Friday evening.

**Rule-based suggestions** — the system watches the live data and surfaces simple, explainable suggestions:
- "You've been driving 2 hours. Consider a 15-minute break."
- "Your attention is dropping. Rest recommended."
- "Multiple drowsy moments detected. Please pull over soon."

These suggestions are simple rules, not machine learning. They are explainable, tunable, and don't require training data. For MVP, this is the right level of complexity — ML-based personal baselines are a planned v2 feature once the system has collected enough data to learn from.

### 4.4 Driver recognition and authorization

The newest and most distinctive feature. It addresses the question: *is the person driving allowed to drive this car right now?*

**Enrollment** is a one-time setup. The owner opens the dashboard, takes 3-5 photos of each trusted person (themselves, family members, close friends), assigns a role, and the system stores a face embedding for each person. The embeddings are mathematical representations of the face, not the photos themselves — they can be compared to live camera input but cannot be reversed back into images.

**Live recognition** runs in the background. Two to three seconds after someone sits behind the wheel, the system has identified them (or confirmed they are unknown). Recognition uses InsightFace's ArcFace model, which achieves 99.4% accuracy on the LFW benchmark and is currently considered state of the art for open-source face recognition.

**Liveness / anti-spoofing** is the critical security layer. Without it, someone could hold up a printed photo of the owner to bypass recognition. The system defends against this in three stages:

1. **Blink detection** — a photo doesn't blink; a real person does every few seconds
2. **Head micro-movement** — a held photo is too still; a real person has small natural movements
3. **CNN-based liveness check** — a lightweight neural network (Silent-Face-Anti-Spoofing / MiniFASNet) analyzes the image for spoof signatures like screen reflections, printing artifacts, and lack of depth cues

This is honest protection against casual attacks (printed photos, phone screen held up). It is **not** protection against state-level adversaries using high-resolution video replays or professional 3D masks — those would require hardware the project doesn't include (infrared or depth cameras). This limit is documented clearly in the user-facing README.

**Authorization states** are five simple categories:

- `owner` — always allowed, normal operation
- `authorized` — has a currently-valid permit from the owner
- `permit_expired` — had a permit, but the time window has ended
- `unknown` — face doesn't match any enrolled user
- `pending_review` — match confidence is borderline, owner decision needed

**Permits** are the flexible part. When the owner sees an unknown-driver alert on their phone, they can respond with a few taps:
- "That's my friend Ali — allow him for 24 hours"
- "That's my brother — allow him permanently"
- "I don't know this person — flag as stranger"

Permits support several durations: 1 hour, 8 hours, 24 hours, 7 days, custom, or permanent. When a permit expires and the same person is still driving, the owner gets notified again (at most once every 2 hours, so no spam).

**In-car behavior when an unauthorized driver is detected: completely silent.** No sound, no dashboard warning, no visible indicator. The system doesn't tip off a potential thief that they've been detected, and it doesn't put the owner in an awkward position with a family member who simply hasn't been enrolled yet. The evidence is captured discreetly, the owner is informed on their phone, and the owner decides the response.

---

## 5. How users experience the system

**First-time setup** takes about 10 minutes. The user plugs in the device, connects to it via a web browser on the same Wi-Fi network, creates an owner account by enrolling their face (3-5 photos from different angles in good light), registers their phone for push notifications, and optionally enrolls family members the same way.

**Daily driving** requires zero interaction. The system starts automatically when the device powers on. Safety monitoring runs silently unless a drowsiness event occurs, in which case an audible alert fires immediately. Identity recognition happens in the background within the first few seconds of driving.

**Checking history** happens through the web dashboard. Users can open it on their phone or laptop anytime they're near the car, see the list of past sessions, tap into a specific drive to see the attention curve, review any alerts, and manage enrolled users and permits.

**When an unknown driver is detected**, the owner gets a push notification within a few seconds — even if they are far from the car. The notification includes the event type, a thumbnail of the driver's face, and a link that opens the dashboard directly to a screen where they can grant a permit, mark the person as a stranger, or view the full 5-second evidence clip.

**When something goes wrong** (false positive, someone flagged incorrectly), the dashboard always provides a one-tap correction: "This was actually my daughter" immediately enrolls her and dismisses the alert. The system learns from these corrections without requiring any technical knowledge from the user.

---

## 6. What sets this project apart

Most driver-monitoring projects on the internet are either (a) academic proofs of concept that detect drowsiness in a demo video and stop there, or (b) commercial products you can't inspect or modify. This project aims to fill the space between those — a **real, usable, privacy-respecting system** that a non-specialist could plausibly install on their own car, and that a developer could plausibly extend.

Specifically, the project distinguishes itself through five design choices:

**Desktop-first, hardware-deferred development.** The entire codebase is built and tested on a regular laptop with a webcam, using a Hardware Abstraction Layer. Real hardware is a deployment target, not a development requirement. This means anyone can contribute without buying a Raspberry Pi, and the project can make progress before any hardware is on hand.

**Safety path is fully local.** Everything required to keep the driver safe runs on the device with no internet dependency. Only owner notifications touch the cloud, and even those carry minimal data (event type, timestamp, thumbnail). Face embeddings, session telemetry, and evidence clips never leave the device.

**Three separate AI systems, each using the best open-source tool for its job.** MediaPipe for face landmarks (fast, free, already built-in). InsightFace for identity (state of the art, Apache 2.0). Silent-Face-Anti-Spoofing for liveness (tiny, effective, MIT). No proprietary SDKs, no cloud APIs.

**Transparent behavior analytics.** Rule-based suggestions are explainable — the user can read the rule and understand why it fired. This is a deliberate MVP choice over a black-box ML model. When personal-baseline ML is added later, it will be as an additional layer, not a replacement.

**Privacy as a first-class feature, not a footnote.** A dedicated `PRIVACY.md`, a one-tap "delete all face data" button, explicit consent checkboxes on enrollment, 30-day default retention for evidence clips, and clear documentation of what data exists and where.

---

## 7. Scope: what this MVP is and is not

### 7.1 What the MVP delivers

- Real-time driver state monitoring (face, eyes, iris, head pose, attention score)
- Drowsy, microsleep, fatigue, and distraction detection with audio alerts for drowsy/microsleep only
- Per-minute behavior analytics with rule-based suggestions and dashboard visualizations
- Face recognition with multi-layer liveness protection against photo/screen spoofing
- Enrollment, role management, and time-limited permits via the dashboard
- Firebase push notifications to the owner's phone for authorization events
- Session logging with searchable history and evidence clips
- Web dashboard (Vite + React) covering live view, history, analytics, user management
- Full offline operation for safety features; internet only for push notifications
- Desktop-first development with a Hardware Abstraction Layer for later edge deployment
- MIT-licensed, fully documented, with CI tests and a contribution guide

### 7.2 What the MVP explicitly does not include

- **Native mobile app** — web dashboard only. A React Native version is a planned post-MVP addition.
- **Custom hardware** — the project targets off-the-shelf boards (Raspberry Pi 4, Jetson Nano) with standard USB webcams. No PCB design, no custom enclosure.
- **Infrared or depth cameras** — would enable stronger liveness protection but change the hardware story significantly.
- **CAN-bus / vehicle integration** — the system cannot disable the car, read speed from the vehicle, or interact with any car systems. It only observes the driver and notifies the owner.
- **Cloud sync of session data** — only push notifications use the internet. Session history and analytics stay on the device.
- **Multi-device fleet management** — each device is independent. An enterprise fleet dashboard is a possible future project.
- **Advanced spoofing protection** — 3D masks, high-resolution video replays, and deepfakes are not reliably caught without IR/depth hardware. This is documented clearly in the user-facing materials.
- **ML-based personal baselines** for behavior analytics — rules only in the MVP. Personalization is a v2 feature.
- **Regulatory certification** — ISO 26262, Euro NCAP DMS, iBeta liveness certification. This is an open-source project, not a safety-certified commercial product.

---

## 8. Long-term vision

The MVP is intentionally narrow — it proves the concept, delivers real value to a single user and their trusted drivers, and provides a solid foundation to build on.

Beyond the MVP, several directions are natural extensions:

**Personalization through light ML.** Once the system has collected enough session data, a small model can learn each driver's personal baseline: what "normal" attention looks like for this specific person, what time of day they tend to fatigue, how their blink rate differs from population averages. Suggestions then become personal: "You usually start to lose focus after 2h15m — heads up, you're at 2h10m now."

**Native mobile applications.** Full iOS and Android apps with background push handling, offline access to recent session data, and richer notification interactions (swipe-to-grant-permit from the lock screen).

**Multi-vehicle household support.** A single owner account that manages multiple DMS devices across multiple family cars, with consolidated history and cross-vehicle driver permissions.

**Voice alerts and customization.** Pre-recorded voice messages ("You've been driving for 2 hours, please take a break") in multiple languages, or user-recorded custom alerts from trusted people.

**Integration hooks.** Webhooks, a public API, and a plugin system so users can connect the DMS to smart home systems, fleet tools, or custom automations.

**Advanced liveness** with optional infrared camera add-ons for users who want stronger spoofing protection and are willing to buy the additional hardware.

None of these are MVP scope. The MVP is about shipping a working, useful, trustworthy first version — and that is more than enough work for the initial release.

---

## 9. Success looks like...

The project will be considered successful when:

1. A user who has never heard of the project can install it on a Raspberry Pi, set it up through the dashboard, and start getting useful safety feedback on their own driving within an hour.
2. A developer who has never contributed to the project can clone the repo, run the desktop development environment, and submit a useful pull request within a day — without owning any hardware.
3. The system correctly detects drowsiness at least 90% of the time in real driving conditions, with false-positive rates below 5%.
4. Identity recognition works reliably for enrolled users (>95% correct recognition) and rejects strangers (>99%), with liveness catching virtually all printed-photo attacks.
5. A user receives a push notification on their phone within 5 seconds of an unknown person starting to drive their car.
6. The codebase, documentation, and contribution process are clean enough that the project can be maintained by one person and grown by a small community of contributors.

The project is **not** trying to replace commercial factory-installed DMS systems, compete with certified safety equipment, or provide military-grade vehicle security. It is trying to be the best open-source option available for people who want meaningful driver monitoring without giving up their privacy, their budget, or their ability to understand what the system is doing.

---

## 10. In closing

Driver monitoring technology exists, but it is locked behind expensive vehicles and proprietary platforms. Car theft and unauthorized use happen every day, but current solutions are either too passive or too aggressive. Privacy concerns are real and growing, but most systems in this space treat privacy as an afterthought.

This project is a genuine attempt to build something better on all three fronts — open where existing systems are closed, preventive where existing solutions are reactive, and private by design where others treat user data as a resource to extract. It is built for real use, with the honest constraints of a small open-source team, and it tries to be maximally useful within those constraints rather than promising things it can't deliver.

The code will be open. The limits will be documented. The trade-offs will be explained. And if it helps even a handful of drivers avoid a fatigue-related accident, or a handful of owners catch an unauthorized drive they would otherwise have missed, the project will have been worth building.
