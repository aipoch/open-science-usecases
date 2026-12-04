MiniMax M4 is presented as a compute-constrained frontier model, but what do its published specifications, benchmark scores and serving measurements actually establish? This case audits manufacturer claims and source provenance as of 4 December 2026. It performs no independent model evaluation, checkpoint execution or security experiment.

## Research question and assessment

MiniMax describes M4 as a natively multimodal mixture-of-experts model with 2.74 trillion total parameters, 66 billion active parameters per token, and a one-million-token context window. Its technical report presents a coherent rationale for reducing attention-state memory pressure and improving utilization across heterogeneous hardware: sparse attention, compressed indexing, advance KV fetching, SSD-backed history storage, and serving configurations optimized for different workloads.

The available evidence supports these as manufacturer descriptions and conditional manufacturer-reported results. It does not independently establish model quality, hardware superiority, production reliability, or the security capabilities of a public checkpoint.

An arithmetic check of Table 2 supports the reported 27/30 count within its selected open-weight cohort. However, those rows combine internal evaluations, third-party measurements, vendor reports, and public leaderboards. Some comparisons use different harnesses, evaluation sets, scoring methods, or numbers of runs. Composite indices also overlap with separately counted component benchmarks.

At the dated repository observation, weights were planned rather than available from the inspected official repository. Cybersecurity results were explicitly generated using an internal checkpoint, and remain self-reported in the reviewed evidence.

## 1. Scope, materials, and evidence handling

The audit inspected relevant sections of the uploaded 78-page technical report, the supplied release-note and repository-status summaries, the official release blog, the official repository and releases page, and a small selection of primary benchmark documentation. No model API was called, benchmark executed, checkpoint downloaded, or security experiment reproduced. Operational security verification materials were not inspected.

Five uploaded files were available, despite an initial reference to six:

| File | Evidentiary role |
|---|---|
| MiniMax_M4_Technical_Report.pdf | Primary manufacturer document; 78 pages. |
| minimax_m4_release_note.md | Prepared summary of the official blog, not the original publication. |
| minimax_m4_repo_status.md | Prepared December 4 README-status snapshot. |
| claim_evidence_matrix.csv | Prepared audit scaffold, not independent evidence. |
| source_brief.md | Prepared provenance and scope guide. |

The report PDF was inspected through bounded text extraction. Numerical claims are transcribed from report text and tables; chart artwork, raw measurement logs, and underlying model outputs were not independently validated. The supplied PDF was not checksum-matched against the online repository copy. Page references below are the printed report pages.

Evidence classes distinguish manufacturer descriptions, manufacturer-reported benchmarks, third-party evaluations attributed by the report, and independently reproducible artifacts. Attribution to an outside evaluator is not equivalent to this audit confirming that evaluator's original model-specific result. No reviewed material establishes independently reproducible M4 checkpoint results.

All live external consultations occurred on December 4, 2026. Live benchmark pages are not necessarily archived versions of the procedures used for the report's runs. No later-date release change is asserted.

## 2. Model and architecture claims

The abstract and conclusion state **2.74T total parameters**, **66B active parameters per token**, and **1M-token context capacity**. These are distinct quantities:

- Total parameters describe model size, not the amount of computation activated for each token.
- Active parameters describe the claimed per-token activation footprint, not total storage or directly measured FLOPs.
- Context capacity describes the accepted/model-supported sequence range, not demonstrated quality throughout that range.

Section 4.2 (p. 27) specifies 68 layers, a hidden size of 7,168, and four initial dense layers. Each MoE layer has 384 routed experts, top-4 routing, and one shared expert, with expert intermediate size 5,120. Exact reconciliation of all parameter-count components, including multimodal components, remains unknown.

**MSA2 is model attention architecture.** All attention layers use an index branch to choose blocks and a main branch to compute exact softmax attention over the selected tokens. This is not a claim of equivalence to full dense attention. Its configuration includes 128 query heads sharing one KV head and a 256-dimensional shared KV representation (§2.1, pp. 4–7; §4.2, p. 27).

The selected-token budget is 128 blocks of 16 tokens, or 2,048 tokens per query. Relative to MSA's 16 blocks of 128 tokens, this is eightfold finer selection granularity at the same selected-token budget. It is not an eightfold end-to-end speed claim.

Two different reductions must remain separate. Shared-KV MQA is described as reducing per-token KV footprint fourfold relative to MSA (p. 5). Pooling four consecutive index keys reduces indexer computation and index-key storage fourfold, while main-branch keys and values remain uncompressed by that pooling operation (p. 6). These statements do not support a blanket sixteenfold reduction in total serving memory.

Two-layer lookahead creates a scheduling window for indexing and fetching selected KV blocks; the first two layers omit lookahead. This enables overlap, not guaranteed elimination of I/O delay.

**Context extension is a training description.** Pre-training uses 24K tokens; mid-training extends to 192K and then 1M using YaRN (§5.2, p. 28). The reviewed evidence does not establish task-quality curves, retrieval reliability, or serving throughput specifically at the 1M limit.

## 3. Evidence table

| Claim | Supporting location | Evidence class | What is established; principal limit |
|---|---|---|---|
| 2.74T total parameters | Abstract p. 1; §7 p. 64 | Manufacturer description | Published specification; complete parameter accounting not verified. |
| 66B active parameters/token | Abstract p. 1; architecture §4.2 p. 27 | Manufacturer description | Claimed activation footprint; not measured per-token FLOPs. |
| 1M context | Abstract; §5.2 p. 28 | Manufacturer description | Capacity and extension recipe; quality at 1M unknown. |
| MSA2 shared KV, sparse selection, compressed indexing | §2.1 pp. 4–7 | Manufacturer description | Mechanism and dimensions disclosed; independent implementation/ablation not checked. |
| MFlashKV SSD-backed histories | §3.3.2 pp. 21–22 | Manufacturer description | Storage/overlap design disclosed; late reads explicitly cause waiting. |
| 27/30 open-weight benchmark leads | Table 2 p. 55; §6.5.2 p. 56 | Manufacturer-reported aggregate | Count agrees with displayed values; mixed protocols prevent a universal ranking. |
| FrontierCode-AA score 33.0 | Table 2; Appendix B p. 76 | Third-party evaluation attributed to Artificial Analysis | Primary methodology consulted; exact M4 result/run not independently verified. |
| OSWorld score 80.0 | Table 2; Appendix B p. 77 | Manufacturer-reported benchmark | Internal Full Set run; Fable Offline Set comparison explicitly non-equivalent. |
| 1,589 decoding tokens/s/chip at 100 tokens/s/user | Figure 1 p. 1 | Manufacturer-reported serving result | M4/950DT operating point; matched competitor workloads and denominators unestablished. |
| Weights forthcoming | Official README and releases page, Dec. 4 observation | Manufacturer status statement plus repository inspection | No downloadable checkpoint in inspected tree or releases. |
| Security-auditing scores and research findings | §§6.6.2–6.6.3 pp. 60–61 | Manufacturer-reported security results | Internal security checkpoint; independent corroboration not established. |
| Research verification materials released | §6.6.2 p. 61 | Manufacturer description | Availability/reproducibility claim only; operational materials not inspected. |

## 4. Benchmark methods, provenance, and the 27/30 claim

Table 2 compares M4 with Kimi K3.1 Pro, DeepSeek-V4.1-Flash-1017, and GLM-5.3 in its open-weight group. Its proprietary group comprises Claude Fable 5.2, Claude Opus 5.5, GPT-6.2 Sol, and Gemini 4 Neon. These are the report's labels; exact endpoint/build identifiers are not established.

Section 6.5 reports M4 at **Max reasoning effort**, with default temperature **1.0** and top-p **0.95**. Matched per-model token budgets are unknown. Competitor effort is generally unspecified; Appendix B expressly identifies maximum competitor effort for Razavi-Bench, but maximum labels do not equate compute budgets.

A strict comparison of the displayed values yields 27 leads across 30 rows. M4 does not lead Terminal Bench 4.1, PMPP-Hard, or GDPx v1.0. Missing results are excluded from each row's available cohort; they are not losses or zero scores. Scores are rounded to tenths, while the report says its ranking marks use unrounded values. The recount is an arithmetic check, not statistical validation.

The following table summarizes every row. Scores retain the report's heterogeneous units; they must not be averaged across benchmarks. “External” means provenance attributed by the report, not independent confirmation by this audit.

| Benchmark/task | M4 score | Provenance and key protocol detail |
|---|---:|---|
| FrontierCode-AA 2.0 | 33.0 | External: Artificial Analysis, Stirrup. |
| Terminal Bench 4.1 | 56.6 | Competitor scores from AA; Neon uses Antigravity CLI, others mini-swe-agent. M4 evaluator/configuration unclear. Kimi: 68.2. |
| SWE-Marathon v1.2 | 44.0 | Public source: Abundant; detailed settings unknown. |
| SWE-SWEEP | 3.9 | M4/Kimi internal, mini-swe-agent 2.4.5, four runs/task, bugs resolved; other sources mixed. |
| Frontier SWE-v2 | 38.8 | M4/Kimi/DeepSeek internal; other results from official traces. |
| ProgramBench | 40.0 | M4 internal, OpenCode 2.2.7; peers from vendor blogs or Vals. |
| NL2Repo-Pro Bench | 44.3 | Public source: Tokenwave; evaluator/settings unclear. |
| Vibe Code Bench v1.1.1 | 76.4 | External: Vals, private test set. |
| Code++ (Internal) | 50.3 | Internal; 50 tasks, eight runs/task, mean pass rate; harnesses differ. |
| Code Arena, WebDev Overall | 1725.0 | Public leaderboard; M4 AutoEval, peers human votes; Dec. 3 snapshot. |
| DesignArena, HTML | 1440.0 | Public human-preference votes; Dec. 3 snapshot. |
| PMPP-Hard | 85.5 | Internal; Claude Code 2.1.126, one run/task for all models. Kimi: 86.9. |
| Terminal Bench Science | 42.9 | Vendor/leaderboard/AA sources; configurations explicitly vary. |
| FrontierCS 2, FCI | 46.6 | Official protocol reported; evaluator identity unknown. |
| FrontierRSI v1.1 | 15.8 | Official results; only Kimi has another reported open-weight score. |
| Posttrain Bench v1.2 | 38.2 | M4 internal official configuration; peers from vendor/leaderboard sources. |
| RSI-Infra Bench | 22.5 | Official evaluation results cited. |
| Agent Arena | 1194.0 | Overall index; Dec. 3 snapshot. |
| Vals Index v2.2 | 61.7 | External: Vals; composite rather than independent task set. |
| GDPx v1.0 | 5.3 | External: SemiAnalysis. Kimi: 6.3; DeepSeek: 5.4. |
| OSWorld v2.1 | 80.0 | M4 internal Full Set, Claude Code plus MiniMax Computer-Use MCP; peers imported. |
| Analog Design Bench | 88.7 | M4/Fable internal Claude Code, three versus one runs/task; other peers from leaderboard. |
| Razavi-Bench | 94.3 | M4 internal official protocol; peer leaderboard scores at maximum effort. |
| Finance Agent v2 | 66.7 | External: Vals; version-label discrepancy with v2.1 elsewhere. |
| Vals Finance Index | 63.7 | External: Vals; composite overlapping separately listed components. |
| Frontier Finance | 64.1 | Internal LangChain reimplementation; three M3.1-Flash judge runs, majority voting. |
| Banker Tool Bench | 75.5 | Internal; OpenCode 1.17.18, M3.1-Flash judge. |
| EMB | 72.8 | External: Vals; report does not specify version. |
| Tax Agent Bench | 44.5 | External: Vals; original values needed to resolve rounded ties. |
| YC-Bench, net worth | USD 2.9M | Internal official harness; mean of seeds 1–3; latest 20 conversation turns retained. |

### Comparisons that cannot be normalized from published aggregates

Appendix B (pp. 76–78) documents different measurement processes. Code Arena's automated versus human scoring is not a common measurement basis. OSWorld Full Set and Offline Set are explicitly not directly comparable. Analog Design Bench uses unequal run counts. Terminal Bench Science configurations vary. Terminal Bench 4.1 and Code++ mix harnesses across models. Internal/public mixtures on other rows leave configuration equivalence unestablished.

Matched harnesses alone would still not establish matched token budgets, model access, tool environments, judges, or attempt aggregation. The report provides no basis for converting these differences into correction factors. No adjusted ranking is calculated.

Three M3.1-Flash judging runs for Frontier Finance are judge repetitions, not three independent agent attempts. Similarly, YC-Bench's 20-turn history retention is not a token budget. Figure 28 reports token-consumption tradeoffs with effort; observed consumption is not a common imposed cap.

Two internal inconsistencies merit resolution: DeepSeek's Agent Arena score is 1104 in Table 2 but 1108 in Figure 1; Finance Agent is labeled v2 in Table 2/Appendix B but v2.1 in Figure 1. Neither changes the displayed 27/30 count.

### Representative primary-document checks

**Artificial Analysis FrontierCode-AA 2.0.** The live methodology describes 132 private tasks, Stirrup, a 500-turn cap, three attempts/task, equal task weighting, and rubric/test grading with blocking checks. It identifies GPT-6 Luna at medium effort as judge. This clarifies the measurement but does not establish that the same live configuration produced the report's M4 score. A turn cap is not a token budget.

**OSWorld project documentation.** The README describes OSWorld-Verified revisions and tells users to compare latest-version runs with updated results. The mapping to the report's v2.1 label, evaluation commit, and Full/Offline task sets remains unresolved.

**Vals Finance Index.** Its live methodology combines Finance Agent v2.1, EMB v1.1, and Tax Agent Bench with GDP-based sector weighting, requiring all three component results. This establishes direct overlap with separately counted report rows. Historical weighting/version alignment is not verified.

The Arena WebDev page returned HTTP 403; direct inspection was unavailable. No access restriction was bypassed.

## 5. Hardware efficiency and long-context serving

MSA2 is architecture; MFlashKV is storage/runtime infrastructure; attention–FFN disaggregation and Fast MegaEngine are different serving configurations. Their results must not be silently pooled.

| Quantity | Report statement | Correct denominator and boundary |
|---|---|---|
| Per-user decoding speed | 100 tokens/s/user | Generation rate, not first-token latency or task completion time. |
| Per-chip decoding throughput | 1,589 tokens/s/chip at that operating point | Aggregate output normalized per chip; exact chip accounting and concurrency unknown. |
| HBM capacity, 950DT versus GB300 | 144 versus 288 GB | Hardware capacity, not available KV memory or total system memory. |
| HBM bandwidth | 4 versus 8 TB/s | Specification, not measured useful application bandwidth. |
| FP8 peak | 1 versus 5 PF | Peak arithmetic capability, not achieved useful model compute. |
| FP4 peak | 2 versus 15 PF | Different precision specification; not an energy-efficiency measure. |
| Fusion optimization | About 8% lower end-to-end latency | Local comparison in §3.3.1; workload-specific and not additive with other gains. |
| Power-aware tuning | Nearly 6% lower multi-layer prefill latency | Prefill intervention in §3.3.4, not headline decoding throughput. |
| Figure 6 | Relative sparse-attention kernel TFLOP/s | BF16 training versus FP8 inference panels; kernel-level, not whole-model token rates. |
| Figure 12 | Normalized FFN/combine curves | Analytical estimates; absolute times and token counts omitted. |

Figure 1 combines MiniMax's M4/Ascend 950DT results with peer model measurements attributed to SemiAnalysis InferenceX on GB300/GB200. Different models, software stacks, precision choices, workloads, and resource accounting may contribute to the plotted differences. Matched configurations and denominators are not established, so this report derives no accelerator ranking, cost advantage, or energy-efficiency multiplier.

Precision is component-specific: the report discusses FP8 attention/inference, FP4 operations, BF16 computation or outputs, and INT8 combine traffic. Labeling the entire deployment simply FP4 or FP8 loses material distinctions. Figure 1's exact matched precision, batch size, concurrency, input/output lengths, speculative-decoding configuration, and latency thresholds remain unknown.

MFlashKV retains complete histories on SSDs while HBM holds compressed indices, pinned sink/local blocks, and cached historical state. Late reads cause waiting (§3.3.2). Thus “without compromising latency” is conditional on the overlap window, storage/network performance, cache behavior, and load.

Attention–FFN disaggregation uses separate pools and EP16 FFN groups in the described configuration. Fast MegaEngine instead targets small-batch decoding with eight-way tensor parallelism and a dedicated indexer GPU. Figure 13 illustrates B=1; that batch size cannot be assigned to Figure 1.

A 1M context window does not establish constant serving cost, reliable answers at 1M, or the headline throughput at that length. The report itself notes scaling costs in full-context indexing before compression. No quality-normalized long-context efficiency comparison is established.

## 6. Weight status on December 4

At **10:54 Asia/Shanghai on 2026-12-04**, the official README said: **“We will release the weights soon.”** The inspected main-tree commit was **8ec83a291b93a335f62850d78fb46895af75c4b7**, timestamped **2026-12-03 23:24:58 +08:00**.

The inspected tree contained README.md, the technical-report PDF, and two figure assets. It contained no checkpoint or weight manifest. The releases page said **“There aren’t any releases here.”** The README supplied no checkpoint-specific download link establishing an alternative release.

The supported conclusion is **planned release, with no downloadable checkpoint provided by the inspected official repository at the observation time**. This is narrower than asserting absence from every distribution service or throughout the remainder of December 4.

The blog described weight release following internal and third-party safety evaluation, hoping for completion within weeks. That is a conditional plan, not completed distribution or an independent safety endorsement. “Open-weight” branding in the abstract does not substitute for obtainable weights, license terms, configuration files, and checksums.

No later-date repository observation is included. Future changes should be recorded as a separate dated entry, preserving this snapshot.

## 7. Public cybersecurity statements and evidence limits

All cybersecurity capability statements discussed here are **self-reported by MiniMax**. The report's p. 60 footnote explicitly says evaluations in §§6.6.2–6.6.3 used an **internal cybersecurity checkpoint rather than the publicly released version**.

The blog describes cryptographic research findings, discovery of previously undocumented code vulnerabilities, and development-time behavior that prompted hardening of MiniMax's own infrastructure. These statements do not establish third-party compromise.

The technical report limits its cryptographic findings to unstandardized submissions, reduced-round variants, or public challenges and says they do not affect standardized or production cryptography (§6.6.2, p. 61). Broad release-language claims should retain this restriction. Independent confirmation of novelty, correctness, and scope was not established in the reviewed evidence.

For repository auditing, MiniMax describes ten repositories across six language ecosystems. It started from 198 historical CVEs and used 24 discovery passes per repository across three other models, followed by manual triage, to add 358 findings and form a 556-flaw reference set. It reports over 48.2% coverage in one M4 run, F₂ of 52.4%, and over 70.9% coverage across three runs (§6.6.3, p. 61).

These are manufacturer-curated and manufacturer-reported results. The 24 discovery passes are not M4's single-run evaluation. “Three independent runs” refers to separate attempts, not independent evaluating organizations. F₂ emphasizes recall and is not a severity-weighted operational-risk measure. The passage combines locating and patching; independent patch validation, regressions, maintainer acceptance, precision/recall details, and uncertainty remain unestablished.

The report says relevant cryptographic authors were notified before publication. That statement occurs in the cryptographic subsection and must not be generalized to all repository findings. Notification acknowledgments, remediation timelines, independent adjudication, and complete safe disclosure outcomes were not established. Claimed verification materials were not inspected for operational content.

The blog also says certain security capabilities were attenuated in the public general-purpose model and describes a planned specialist edition. Neither attenuation efficacy nor capability equivalence across checkpoints is established by the internal-checkpoint results. No attack procedures, operational chains, or exploit artifacts are included in this report.

## 8. Maker-stated limitations

Section 7 (pp. 64–65) acknowledges:

1. Gaps in specialized-domain pre-training coverage and room for further scaling.
2. Limited mid-training data scale and incomplete evaluation of individual data-processing stages.
3. A remaining capability gap to frontier proprietary models, including software development.
4. Imperfect reasoning-effort allocation, token efficiency, fine-grained requirement control, and consistency between produced artifacts and claims about them.
5. Computer-use overhead that can make tasks slower than manual operation, plus desktop focus/input contention.
6. Limits in visual realism, natural motion, physical fidelity, and production-scale game/design work.
7. Early-stage breadth and depth in scientific capabilities.
8. Conflicting expert behaviors during consolidation, with the unified model not always matching its best specialist teachers' performance or token efficiency.

These are manufacturer acknowledgments, not independently measured failure rates. They materially constrain extrapolation from selected benchmark scores to reliable deployment.

## 9. Two figure specifications

These are specifications for future figures, not rendered figures or additional experiments.

### Figure A — What the reported 27/30 count contains

**Purpose:** Show the reported win count together with evidence provenance and protocol caveats.

**Form:** A 30-row matrix in Table 2 order. Columns: benchmark/version; M4 score; highest available peer score in the three-model open-weight cohort; displayed lead yes/no; provenance category; comparability flag.

**Data:** Report Table 2 and Appendix B. Use only the selected open-weight cohort. Mark missing scores “unreported”; do not substitute zero. Show benchmark-specific units. Display “27 of 30 displayed-score leads” as a count annotation.

**Encoding:** Neutral symbol for a displayed lead, distinct marker for the three non-leads. Separate provenance badges for internal, third-party-attributed, public, and mixed sources. Hatch cells for explicitly non-equivalent protocols. Use textual labels as well as color.

**Required annotations:** Max M4 effort; matched token budgets unknown; rounded scores; correlated composite/component rows; no common cross-benchmark score scale. Highlight AutoEval/human-vote and Full/Offline Set differences.

**Caption:** “Arithmetic summary of MiniMax-reported results within its selected open-weight cohort. Protocol and provenance differences are retained; this is neither a universal ranking nor an independent reproduction.”

### Figure B — From model state to serving metrics

**Purpose:** Explain why architecture, storage, hardware specifications, and serving outcomes require different denominators.

**Form:** Two panels. Panel A is a labeled data-flow diagram: full history on SSD → selected-block prefetch → HBM working set → MSA2 main attention, with an earlier-layer indexer supplying selection and a separate compressed-index cache. Distinguish model components from runtime components by border style. Mark “late reads cause waiting.”

Panel B is a measurement ledger with separate rows for per-user tokens/s, per-chip tokens/s, first-token latency, prefill latency, total request latency, HBM capacity, bandwidth, precision, concurrency, energy, and cost.

**Data:** §§2.1 and 3.3; Figure 1. Place the reported 100 tokens/s/user and 1,589 tokens/s/chip in their own fields. Mark unresolved conditions “unknown.” Hardware inset values may be listed as report-stated specifications, not measured performance ratios.

**Constraints:** No invented competitor points, interpolated curves, efficiency multipliers, inferred concurrency, or ratio-based ranking. Do not connect measurements from distinct serving configurations as if from one experiment. No error bars unless underlying uncertainty becomes available.

**Caption:** “Report-described model–system coordination and the distinct quantities needed to evaluate serving efficiency. The M4/950DT operating point is manufacturer-reported; workload-matched comparative performance is not established.”

## 10. Calibrated conclusions

The strongest supported findings concern what MiniMax disclosed: architectural dimensions and mechanisms, a mixed-provenance benchmark table, conditional serving measurements, explicit limitations, and forthcoming weight release at the observation time.

The 27/30 count is consistent with displayed scores for the selected cohort. It does not measure universal superiority, statistical significance, or 27 independent capabilities. The serving discussion provides plausible mechanisms and conditional results, not hardware-normalized proof of superior cost or energy efficiency.

Public security statements warrant careful checkpoint and scope attribution. Internal-checkpoint findings cannot be transferred to the public model, and manufacturer notification statements do not establish independent validation or complete disclosure outcomes.

The practical evidence boundary is therefore clear: **a substantive manufacturer technical disclosure with inspectable methods and important gaps, not an independently validated model evaluation or a demonstrated downloadable-weight release as of the recorded December 4 check.**

## Appendix A. Unknowns and evidence needed

| Topic | Unknown or unresolved | Evidence that would resolve it |
|---|---|---|
| Source identity | Uploaded PDF versus online revision | Checksums and immutable publication revision. |
| Parameter accounting | Exact included components and modality-specific active counts | Released configuration, weight manifest, documented accounting. |
| Context quality | Accuracy/retrieval/reasoning across lengths up to 1M | Versioned tasks and quality-versus-length results with uncertainty. |
| Architecture effects | Quality/performance contributions of individual changes | Controlled ablations with complete configurations. |
| MFlashKV | SSD/network configuration, cache-hit rates, tail latency, concurrency envelope | Workload-specific measured traces and system specification. |
| Headline throughput | Chip accounting, batch/concurrency, input/output lengths, latency constraints | Full run configuration and measurement definitions. |
| Precision | Per-component precision and matched competitor settings | Operator/configuration inventory for each plotted run. |
| Energy/cost | System power, auxiliary resources, pricing, quality normalization | Matched joules/token and cost/task measurements. |
| Benchmarks | Exact endpoints, effort, token/time caps, attempt aggregation | Versioned harnesses and per-model run manifests. |
| Uncertainty | Confidence intervals, variance, human-vote counts, judge reliability | Task/run-level summaries and evaluator analysis. |
| Protocol equivalence | AutoEval/human scoring, Full/Offline sets, differing harnesses | Matched evaluations; aggregates alone cannot repair these differences. |
| Benchmark independence | Historical composite weights and overlap | Dated component definitions and task mappings. |
| Internal inconsistencies | Agent Arena 1104/1108; Finance Agent v2/v2.1 | Corrected table/figure or authoritative dated records. |
| Weight release | Availability beyond the inspected tree and later observation times | Dated download manifests, licenses, checksums, archived release pages. |
| Security checkpoint | Identity and relation to public/specialist versions | Checkpoint-specific evaluation statements and safe summaries. |
| Security evaluation | Ground-truth completeness, patch correctness, human involvement, budgets | Non-operational independent audit and aggregate validation details. |
| Disclosure | Acknowledgments, remediation status, scope of notifications | Maintainer/author confirmations and coordinated disclosure summaries. |
| Safety assessment | Third-party assessors, scope, completed findings, attenuation effectiveness | Public non-operational assessment reports. |
| Missing input | Sixth file mentioned initially | The file itself or corrected inventory; no sixth source assumed. |

“Unknown” means not established by this review; it does not assert that the information does not exist anywhere.

## Appendix B. Direct sources and dates

All external observations below were made on **2026-12-04**. Benchmark pages were consulted for methods, not treated as frozen report-time score snapshots.

1. [Official MiniMax M4 technical report](https://github.com/MiniMax-AI/MiniMax-M4/blob/8ec83a291b93a335f62850d78fb46895af75c4b7/docs/MiniMax_M4_Technical_Report.pdf). Analysis used the uploaded 78-page copy; relevant locations: pp. 1, 4–7, 11–13, 20–28, 54–56, 60–65, 76–78.
2. [Official release blog: MiniMax M4: The Intelligence Frontier Under Compute Constraints](https://www.minimax.io/blog/m4). Directly inspected for public cybersecurity and planned-release wording; supplied summary dates the release page to December 4.
3. [Pinned official repository tree](https://github.com/MiniMax-AI/MiniMax-M4/tree/8ec83a291b93a335f62850d78fb46895af75c4b7), [README](https://github.com/MiniMax-AI/MiniMax-M4/blob/8ec83a291b93a335f62850d78fb46895af75c4b7/README.md), and [commit record](https://github.com/MiniMax-AI/MiniMax-M4/commit/8ec83a291b93a335f62850d78fb46895af75c4b7). Commit dated December 3, 23:24:58 +08:00; repository inspected December 4.
4. [Official releases page](https://github.com/MiniMax-AI/MiniMax-M4/releases). No releases at the recorded observation.
5. [Artificial Analysis FrontierCode-AA 2.0 methodology](https://artificialanalysis.ai/evaluations/frontiercode-2-0). Primary methodology inspected.
6. [OSWorld project documentation](https://github.com/xlang-ai/OSWorld). Primary README inspected; exact report v2.1 mapping unresolved.
7. [Vals Finance Index methodology](https://www.vals.ai/benchmarks/finance_index). Primary methodology inspected; page metadata reported modification date 2026-12-02.
8. [Arena WebDev leaderboard](https://arena.ai/leaderboard/code/webdev). Retrieval returned HTTP 403; report attribution only.
9. Other report-cited benchmark sources, not independently inspected in this audit: [Abundant](https://www.abundant.ai/), [SWE-SWEEP](https://swesweep.com/), [ProgramBench at Vals](https://www.vals.ai/benchmarks/programbench), [Tokenwave](https://tokenwave.ai/), [Terminal Bench Science](https://www.terminal-bench-science.ai/), [FrontierCS](https://frontier-cs.org/#leaderboard), [FrontierRSI](https://frontier-rsi.org/#leaderboard), [RSI-Infra](https://ai4ai-for-anything.github.io), [Agent Arena](https://arena.ai/leaderboard/agent), [Vals Index](https://www.vals.ai/benchmarks/vals_index), [GDPx](https://gdpx.semianalysis.com/), and [DesignArena](https://www.designarena.ai/leaderboard?board=code&section=overall).
