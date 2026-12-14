# Replay-Resistant Edge Assistive Vision: Software Validation of Authenticated Frame Admission and Freshness-Gated Warnings

Working article, not submission-ready. Author: Md Shahanur Islam Shagor.
Evidence revisions and links appear below; do not describe the draft as a
completed physical-device or participant study.

## Abstract

Wearable vision assistants can deliver misleading warnings when authenticated imagery is stale, incomplete or replayed. This study investigates software-level frame admission and observation-freshness constraints in Wireless Vision-Aid for the Blind (WVAB), separating transport correctness from mobility outcomes. An encrypted datagram receiver, optional durable frame watermark and capture-age warning gate were evaluated using generated inputs, controlled fault injection, a bounded state model and a motion-derived simulation oracle. Across 7,000 receiver fault cases, 4,000 completed-frame replay packets and 1,000 tampered packets were rejected; valid frames recovered after the specified tampering condition. In a separate loopback experiment with 15,000 frame records, mean authenticated-encryption overhead at zero injected omission was 0.520–6.052 ms for payloads of 8–96 KiB. Durable admission added 1.126 ms mean commit latency in the analyzed host experiment. Twelve one-minute software workloads processed all 32,400 scheduled synthetic frames on one hosted runner, whereas a shorter workload on another runner exhibited missed slots. In the mixed-buffering simulation, capture-bound gating reduced unsupported issued warnings from 29.06% to 14.17%, while valid-warning recall declined from 94.63% to 77.60%. These results characterize a conditional security–availability trade-off, rather than establishing real-world navigation safety. Device-specific latency, acoustic delivery, energy consumption and participant outcomes require separate validation.

**Keywords:** assistive vision; authenticated datagrams; replay protection;
observation freshness; selective warnings; software validation.

## 1. Introduction and related work

Camera-based assistive devices transform sensed surroundings into user feedback.
A correctly authenticated image may nevertheless be obsolete at decision time.
This work separates three properties: admissibility of encrypted datagrams,
bounded observation age, and correctness of a user-facing warning. None implies
the other. The target is software behavior under a specified threat and
workload model, not clinical or navigation efficacy.

Prior assistive systems integrate visual or depth perception with mobility
feedback, including the Augmented Cane (A3), semantic SLAM (A2), AIoT smart
glasses (A5), cross-modal wearable perception (A7), SENSEYE (A9), and smartphone
audio navigation (A10). Reviews and human-centered evaluations (A1, A4, A6,
A8, A11) establish why device comfort, usability and participant outcomes are
distinct from software correctness. Secure time transfer (S1), freshness
metrics (S2), datagram security (S3) and selective prediction (S4–S5) are
established concepts. The article does not claim their invention.
See [PRIOR_ART_MATRIX.md](PRIOR_ART_MATRIX.md) for traceable references,
comparison justification and limits; replace these stable reference IDs with
journal-format bibliography during typesetting.

Research questions: RQ1, does the receiver preserve the intended rejection
and recovery outcomes under controlled packet faults? RQ2, what are the
transport and persistent-admission costs under defined host workloads?
RQ3, under modeled upstream buffering, how does source-age gating affect
unsupported warnings and valid-warning recall?

## 2. System model and methods

The canonical Python v2 receiver uses AES-GCM authenticated headers,
session and frame identifiers, bounded chunk assembly and a persistent
authentication-counter store. In the optional durable mode, SQLite
transactions commit a monotonic frame watermark before decoding. It does
not evict sessions; exhaustion denies new sessions and serial wrap is
disallowed. Fresh credential epochs, intact non-rolled-back storage and
correct key provisioning are assumptions. Previously unseen valid packets,
malicious authenticated senders and database rollback remain outside the
replay guarantee. The optional v3 capture envelope and authenticated
four-timestamp exchange are implemented, but physical sensor-exposure
provenance and hardware clock assumptions are unvalidated. Remote
descriptive warnings and local directional navigation are distinct paths.

Let s be a sender session identifier, f a non-wrapping frame serial in
durable mode, and w_s the stored next eligible serial for s. Let a denote
the incoming authentication counter and h_s the highest retained counter.
The durable acceptance rule for completed data is f >= w_s after successful
authentication and assembly. A committed acceptance sets w_s := f+1.
A failed transaction does not release the frame. A fresh authentication
counter requires a > h_s and a non-regressive sender baseline. A stale
baseline can consume the fresh counter but does not reduce w_s. These are
implementation predicates, not a cryptographic proof.

For freshness, let S be sender monotonic observation tick in seconds, R the
receiver decision tick in seconds, and d the true receiver-minus-sender
clock offset. Under the assumed validated interval [d_l,d_u], actual age
A = R-(S+d) and upper age A_u = R-(S+d_l). A <= A_u follows from d >= d_l.
Let tau be the maximum age in seconds and theta the minimum detector score.
The experimental warning gate checks authenticated frame/session binding,
valid clock evidence, non-future observation and bounded age, plus score
eligibility. A score is not a calibrated probability of safety. Local
navigation additionally uses metric-map, pose freshness and path conditions;
a descriptive warning does not certify movement. See CEVG_METHOD.md and
SECURE_UDP_PROTOCOL.md for actual contracts.

## 3. Reproducible experiments and evidence units

| Experiment | Units and controls | Source / artifact |
|---|---|---|
| Loopback chunk timing | 2 modes, 3 payloads, 5 omission rates, 5 paired runs, 100 measured frames/run; 15,000 rows | 47b02d1, run 49404877256 |
| Receiver fault injection | 7 scenarios, 5 runs, 200 generated frames/run; 7,000 rows | 0ebcaa8, run 49298640107 (reported fault counts) |
| Durable commit cost | 2 modes, 5 paired runs, 300 serials/run; 3,000 rows | 47b02d1, run 49404877256 |
| Paced resource profile | 2 modes, 2 rates, 3 runs, 60 s/run; 720 interval rows | 47b02d1, run 49404877256 |
| Bounded replay model | 31 reachable states, 558 transitions, one abstract session | 5dbb910, run 49353879881 |
| Snapshot policy | 256 valuations, 65,536 ordered pairs | 0ebcaa8, run 49298640107 |
| Dynamic-scene simulation | 3 scenarios, 30 seeded runs, 2,000 generated scenes/run | Separate simulator; see EXECUTED_SIMULATION_RESULTS.md |

The transport harness uses serial IPv4 loopback, real AES-GCM and generated
payloads, not JPEG frames from a camera. The receiver fault harness calls
production admission/assembly methods in-process, not the complete receive,
decode, inference and feedback pipeline. The CPU/RSS profile includes both
software endpoints in one process. CPU percent is relative to one core;
sampled RSS is not device or GPU memory. Simulated scene labels depend on
modeled geometry and motion rather than gate predicates. There is no human
sample, camera recording or real Wi-Fi link in these experiments.

## 4. Results

### 4.1 Paired host overhead at zero injected omission

| Payload | Plain mean (ms) | AES-GCM mean (ms) | Paired delta (ms) | Exploratory 95% interval (ms) |
|---|---:|---:|---:|---:|
| 8 KiB | 0.0600 | 0.5800 | 0.5199 | [0.5165, 0.5248] |
| 32 KiB | 0.2341 | 2.2941 | 2.0600 | [2.0547, 2.0654] |
| 96 KiB | 0.6797 | 6.7319 | 6.0521 | [6.0242, 6.0884] |

Durable minus legacy commit cost: 1.1255 ms [0.8175, 1.4335], five
paired runs. These are mean run-level differences from analysis workflow
49412582622, not camera-to-audio delay. The 69-comparison CSV contains
completion, useful throughput and run p95/p99 results where estimable.
Missing completed-frame latencies are not imputed. With only 3–5 run pairs,
percentile bootstrap intervals are exploratory; zero observed miss
differences do not imply zero population risk.

### 4.2 Fault outcomes

Of the 7,000 scenario frame records, all expected completion outcomes
were met in the specified harness. The 1,000 tampered-then-valid cases
rejected their corrupted packet and accepted the subsequently valid frame.
4,000 completed-frame replay datagrams and 4,000 unauthorized-source
datagrams were rejected. Missing-chunk cases never completed and the
observed post-frame in-flight count stayed within eight. Retained
authentication replay was rejected in 35 restart checks. These counts
are not independent real-world attacks or a claim of exhaustive security.

### 4.3 Paced resources and formal checks

The twelve 60-second processes on one Intel Xeon hosted runner completed
all 32,400 scheduled frame slots. At 30/60 FPS the durable mode used
8.58/16.16% of one core versus 7.34/14.53% for legacy; mean paired
sampled-maximum RSS increases were 0.599/0.547 MiB. On a separate
AMD-hosted five-second workload, durable mode missed 29/450 and 53/900
slots. Host/storage variation prevents a device-independent rate claim.
The abstract replay model found zero violations across 558 transitions;
this is exhaustive only for its tiny specified domain. The navigation
snapshot check does not verify asynchronous timing or physical safety.

### 4.4 Simulated warning trade-off

In the mixed buffering scenario, unsupported warnings per issued warning
were 29.061% for receiver-age gating and 14.173% for capture-bound gating.
Valid-warning recall fell from 94.632% to 77.600%. In the burst scenario,
unsupported/frame decreased by 24.120 percentage points while recall
decreased by 33.505 points. Nominal conditions offered little benefit in
unsupported/issued warnings and still incurred recall loss. See the
simulation report for scenario priors, sensitivity, denominators and
paired run-level intervals; confidence-only and receiver-age policies
coincide under the specified simulated receiver-delay distribution.

## 5. Discussion and limitations

The integrated design helps expose conditions under which provenance,
freshness and durable admission disagree. This does not establish that
a more conservative policy is universally beneficial: withheld valid cues
matter to users. Compare actual standards-based transport and stronger
tuned selective baselines in future work. The closest prior systems
report different endpoints; no claim of faster or safer mobility is made.
Historical 78.6 +/- 14.1 ms processing-to-queue timing predates secure
v2 and is not included in the new primary results. Existing Android
telemetry and engine-return events do not prove acoustic onset. The
current APK and firmware build checks are not device runtime experiments.
Power, real-device memory, hardware timing, long-duration continuous
endurance, human factors and independently labeled physical observations
remain unmeasured.

## 6. Conclusion

Within controlled software and synthetic experiments, the receiver
enforced tested packet-admission outcomes and quantified the cost of
durable admission. Capture-age gating changed the simulated warning
risk–availability trade-off, including reduced valid-warning recall.
The findings justify further device and accessibility evaluation, not a
claim that WVAB is a safe standalone mobility aid.

## Data/code and declarations

Source and artifact identifiers are in VERIFIED_EVIDENCE_INDEX.md. Raw
CSV, manifests, analysis scripts and PNG/SVG plots are available as GitHub
Actions artifacts with limited retention; permanent archival is required
before final submission. No human data or private images are included in
these software experiments. Funding, conflicts, author contributions,
ethics wording and journal-specific declarations require author
confirmation; no invented statement or DOI. A separate appropriate ethics
review is needed before participant research.
