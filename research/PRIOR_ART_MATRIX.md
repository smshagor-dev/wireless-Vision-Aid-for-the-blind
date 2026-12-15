# Focused related-work evidence map (2020–2026)

Search date: 2026-12-15. This is a targeted narrative search, not a systematic
review or exhaustive novelty determination. Public publisher, PubMed/PMC,
PMLR, MIT repository and RFC Editor records were examined. Search concepts:
wearable navigation AND visual impairment AND obstacle detection;
edge vision AND secure IoT; age of information; authenticated time;
datagram replay protection; selective classification and risk–coverage.
Inclusion was based on direct relevance to assistive perception, human
evaluation, timestamp freshness, communication security or selective release.
No database-wide hit count, PRISMA flow or independent dual screening is
claimed. Metadata/abstract-only records are not treated as full-text audits.

## Comparative evidence and contribution boundaries

| ID | Work and year | Published focus / evidence | Relation to WVAB and limit of novelty |
|---|---|---|---|
| A1 | Integrating Wearable Haptics and Obstacle Avoidance for the Visually Impaired in Indoor Navigation (2020), [PubMed 32746372](https://pubmed.ncbi.nlm.nih.gov/32746372/) | RGB-D obstacle perception, wearable force feedback, participant experiments | Human-centered sensing and feedback are established; WVAB lacks equivalent participant outcomes. |
| A2 | A Wearable Navigation Device for Visually Impaired People Based on the Real-Time Semantic Visual SLAM System (2021), [PMC7926395](https://pmc.ncbi.nlm.nih.gov/articles/PMC7926395/) | Semantic SLAM and mobile computing for wearable navigation | Visual localization and mapping are not new contributions. |
| A3 | Slade et al., Multimodal sensing and intuitive steering assistance improve navigation and mobility for people with impaired vision (2021), [PubMed 34644159](https://pubmed.ncbi.nlm.nih.gov/34644159/) | Augmented Cane, comparison with white cane in navigation tasks | Stronger real-world mobility evaluation than the present software study. |
| A4 | Hersh, Wearable Travel Aids for Blind and Partially Sighted People: A Review with a Focus on Design Issues (2022), [PMC9324285](https://pmc.ncbi.nlm.nih.gov/articles/PMC9324285/) | Design, form factor, feedback and end-user testing review | Wearability and user testing must be evaluated separately from transport correctness. |
| A5 | Li et al., An AIoT-Based Assistance System for Visually Impaired People (2023), [DOI](https://doi.org/10.3390/electronics12183760) | Low-cost smart glasses and intelligent walking stick with multiple sensing functions | Combining wearable vision and IoT sensors is established. |
| A6 | A comprehensive review of navigation systems for visually impaired individuals (2024), [PMC11152936](https://pmc.ncbi.nlm.nih.gov/articles/PMC11152936/) | Review of visual, nonvisual, map and sound-based navigation | The ecosystem is broader than any single wearable architecture. |
| A7 | Gao et al., A wearable obstacle avoidance device for visually impaired individuals with cross-modal learning (2025), [DOI](https://doi.org/10.1038/s41467-025-58085-x) | Cross-modal perception, wearable experiments and reported end-to-end delay below 320 ms | Actual feedback latency is not comparable to WVAB's transport-only timing. |
| A8 | NavWear: design and evaluation of a wearable device for obstacle detection for blind and visually impaired people (2025 online), [DOI](https://doi.org/10.1080/17483107.2025.2477681) | Wearable outdoor obstacle-detection evaluation | Obstacle-warning design is not itself novel. |
| A9 | Bappy et al., SENSEYE: a resource-aware visionary framework for assisting individuals with visual disabilities (2026), [DOI](https://doi.org/10.1038/s41598-026-51257-9) | Edge-first integrated perception, audio and connected assistance with resource/latency analysis | Closest system-design comparator; edge processing and integrated functionality are established. |
| A10 | Improving outdoor navigation for people with blindness using an AI-driven smartphone application and personalized audio guidance (2026), [PubMed 42637836](https://pubmed.ncbi.nlm.nih.gov/42637836/) | Smartphone navigation and personalized audio guidance | Smartphone audio integration alone is not a novelty claim. |
| A11 | Efficacy of electronic travel aids for the blind and visually impaired during wayfinding (2026), [PMC12909938](https://pmc.ncbi.nlm.nih.gov/articles/PMC12909938/) | Comparative obstacle-avoidance and object-finding tasks using commercial electronic aids | Real participant task outcomes are not replaceable with software fault tests. |
| S1 | RFC 8915, Network Time Security for the Network Time Protocol (2020), [RFC](https://www.rfc-editor.org/rfc/rfc8915.html) | Cryptographically protected client-server time synchronization | Authenticated clock exchanges are established; WVAB does not implement NTS or claim equivalent security. |
| S2 | Yates et al., Age of Information: An Introduction and Survey (2021), [DOI](https://doi.org/10.1109/JSAC.2021.3065072) | Freshness of status updates as distinct from communication delay | Freshness-aware decision making is established; receiver latency is not observation age. |
| S3 | RFC 9147, Datagram Transport Layer Security Version 1.3 (2022), [RFC](https://www.rfc-editor.org/rfc/rfc9147.html) | Datagram security, optional record replay detection | AEAD and replay controls are established. DTLS is a relevant unbenchmarked alternative, not a tested baseline. |
| S4 | Gangrade, Kag and Saligrama, Selective Classification via One-Sided Prediction (2021), [PMLR](https://proceedings.mlr.press/v130/gangrade21a.html) | Abstention trades prediction coverage against error | Confidence thresholding and abstention alone are not new. |
| S5 | Zhou et al., A Novel Characterization of the Population Area Under the Risk Coverage Curve and Rates of Finite Sample Estimators (2025), [PMLR](https://proceedings.mlr.press/v267/zhou25y.html) | Formal risk–coverage estimation | A risk/availability trade-off is not equivalent to calibrated statistical risk control. |

The cited scopes are supported by the linked records, not proof that other
features are absent. No unreported property is encoded as a negative result.
Do not score these works as inferior on unreported security or latency metrics.
The closest comparisons use different devices, workloads, denominators,
timing boundaries and participant protocols; no cross-paper performance ranking
is valid. Earlier screened uncertainty-aware papers remain leads for subsequent
full-text review.

## Defensible research contribution

An implemented and reproducibly evaluated software contract that connects
authenticated frame/session provenance, source observation-age bounds and
selective descriptive-warning release, while separately evaluating durable
frame admission and receiver resource costs. The contribution is in the
specific integration and empirical trade-offs under stated conditions, not
in new cryptography, a novel detector, a new synchronization primitive, or
a certified navigation controller.

Hypothesis: on matched observations, source-age gating reduces unsupported
descriptive warnings under upstream buffering, with a measurable valid-warning
recall cost. The existing synthetic study supports this only within its
generative assumptions. Compare tuned receiver-age, confidence-only and
capture-age baselines on independent physical traces before claiming real-world
superiority. A broader systematic search of IEEE Xplore, ACM DL, Scopus and
Web of Science and full-text coding are still outstanding.
