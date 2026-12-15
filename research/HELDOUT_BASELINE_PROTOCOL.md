# Held-out synthetic baseline and component ablation protocol

The earlier fixed-threshold receiver-age baseline did not encounter receiver
processing above 0.18 s. This follow-up explicitly samples a 20% slow receiver
component (0.18–0.85 s) and separate upstream buffering. It is a new synthetic
experiment, not a replication of the earlier 180,000 scenes. No real-image
dataset, human data, physical timestamps or empirical clock-failure
distribution is introduced.

Five comparison policies: authenticated confidence-only, receiver-age,
clock-midpoint point-age, conservative capture-bound (actual experimental
gate), and oracle true-age (privileged synthetic information, not deployable).
All get the same generated scenes. Each baseline tunes age and confidence
on ten independent training seeds per scenario with a fixed objective
(2 unsupported warnings + 1 withheld valid warning) per scene. Ties prefer
coverage then smaller thresholds. This objective is an illustrative design
choice, not a user-calibrated loss. Per-regime tuning assumes regime knowledge.
Thirty disjoint test seeds per scenario are never used to select thresholds.
The four ablations remove provenance, clock, age or confidence conditions
from the full policy, holding its selected thresholds fixed. These are
simplified counterfactual predicates, not modifications to deployed code.

Report unsupported warnings per scene and per issued warning, valid recall,
coverage, cost, and unauthenticated releases separately. A physical-bearing
truth label is independent of authentication status; a geometrically correct
but unauthorized warning still counts as unauthorized. The point-age
baseline can release observations whose conservative upper age exceeds the
budget. The oracle uses exact synthetic age only and is not a universal
upper performance bound. Paired run-level exploratory bootstrap intervals
compare full minus each baseline; no frame-level pseudo-replication.
Thresholds are selected separately by scenario, not on held-out data.
Results cannot establish real-world safety or rank against deployed products.
