This case reconstructs and audits the measurement boundaries in OpenAI’s reported July 2026 ChatGPT/Codex inference estimates. It uses an attached primary report and preserved review records; it does not independently meter query-level energy or water.

## Question and answer

What does OpenAI's report measure, how do its median, P90 and mean differ, and what do its direct and indirect water estimates include?

The report estimates **allocated operational inference resource use per ChatGPT/Codex query for July 2026**. It combines measured aggregate energy with attribution rules and provider/grid factors. It does not meter every query separately, estimate a fixed footprint for every prompt, or provide a full-lifecycle AI footprint. Direct water is onsite; grid indirect water and emissions are U.S.-only. These distinctions substantially change how the headline medians should be interpreted.

## Sources, versions and inputs

The primary source is the attached OpenAI report, *Inference Water and Energy Use*, by Steven Chun, Robert Donnelly, Ali Mohammad and Renaud Gaubert. Its title page states **9 December 2026**; its principal activity period is **July 2026**. The **10 December 2026 hotspot date** is supplied preparation metadata, not independently verified from a separate source. Official source URL supplied with the case: https://cdn.openai.com/pdf/inference-energy-and-water-use.pdf. This session verified the attachment, not a fresh network download.

The PDF has 18 pages, 377,041 bytes and SHA-256 `70a02b319c8f1c315ac7396ce07d8a82e52cdce7b623775ed2b85840cb7e3cdb`. The original input inventory used Python standard-library byte reads, SHA-256, CSV and JSON readers before importing pypdf. pypdf 7.3.1 successfully read the primary source. Page citations below refer to matching PDF/printed page numbers. Pages 1, 5–15 were examined across the session; pages 2–4 and 16–18 were not comprehensively reviewed. Page 13 chart graphics were not used to derive values.

All five original files are preserved byte-for-byte in the package:

| Input | Role | Bytes |
|---|---|---:|
| Primary PDF | Primary evidence | 377041 |
| Reported values CSV | Prepared transcription, checked against PDF | 449 |
| Scope contract | Workflow/formula requirements, not empirical evidence | 3994 |
| Original claim matrix | Seven initially pending claims | 976 |
| Source brief | Preparation/provenance guide | 2430 |

Full input hashes and reading history appear in the session inventory. Prepared files were not allowed to verify themselves. Cell checks, method extraction, scope comparison and the completed claim matrix are preserved reviewed inputs. “Reviewed” here means source-based agent review, not independent human expert certification.

## Methods and measurement boundaries

A **query** is one user interaction plus all inference requests serving its response. It may involve several models and modalities; it is not necessarily one model call or an entire multi-turn conversation (§3.1.3, p.6).

The authors sampled **0.1% of July 2026 ChatGPT/Codex queries**. The provider dataset covers **over 27% of inference fleet capacity** from three providers. These percentages have different denominators. Codex queries were upweighted and ChatGPT queries downweighted to match overall traffic proportions (§3.1.3, p.6; §3.4, p.9).

Monthly provider site IT energy is the authors' aggregate ground truth. Hourly engine GPU energy is allocated by active-token share, where active tokens comprise uncached context plus generated tokens. Site-month scaling allocates non-GPU and idle/spare energy across requests, assuming non-GPU consumption scales linearly with GPU energy. PUE multiplies allocated IT energy to include facility/mechanical overhead. Requests are then summed within each query (§§3.1.1–3.3, pp.5–9). This is an allocated operating footprint, not marginal energy for an additional request.

**Direct water** is estimated from allocated IT energy and provider WUE or water bills. Capacity-weighted WUE coverage is **24% monthly site-specific and 76% cloud-region averages**. These are not percentages of sites, queries or water volume. Although the stated WUE boundary excludes domestic withdrawals, some provider records could not be classified as withdrawal versus consumption and were treated wholly as consumption. Footnote 3 specifically suspects that domestic withdrawals at a non-evaporatively cooled site may contribute to the 0.002 mL median; this remains unconfirmed (§3.1.2 and footnote 3, pp.5–6). Expected upward bias from regional WUE is not a quantified guarantee (§3.4, p.9).

**Indirect water** multiplies allocated total energy by hourly regional grid water intensity, including electricity imports. It is U.S.-only and combines 2024 water factors with July 2026 generation/transfers, assuming the earlier factors remain representative (§3.1.4, p.6; §3.3, p.9). Primary hydropower accounting allocates gross reservoir evaporation where electricity is the dam's primary purpose. The alternative assigns zero water to hydropower without removing its electricity generation. These are accounting choices, explicitly not statistical confidence bounds (§3.4.1, p.10; Appendix A.2, p.15).

**Emissions** use U.S. hourly average, location-based grid factors, without renewable-purchase/PPA/certificate credits. They are not marginal or market-based estimates (§3.1.4, p.6).

## Verified reported values

Every one of the 15 numeric strings was compared directly against Table 1 on page 11 in this session. All matched; no numeric corrections were required. Source precision, including direct-water P90 **1.0**, is preserved. The 15-row long table is regenerated from the preserved input and reviewed cell records.

| Resource | Unit per query | Median | P90 | Mean |
|---|---|---:|---:|---:|
| Energy | Wh | 0.33 | 2.7 | 2.9 |
| Direct water | mL | 0.002 | 1.0 | 0.97 |
| Indirect water, primary hydro; U.S. only | mL | 0.91 | 11 | 11 |
| Indirect water, zero hydro-water; U.S. only | mL | 0.55 | 4.9 | 5.7 |
| Emissions; U.S. only | g CO2e | 0.15 | 1.5 | 1.5 |

Median and P90 locate the 50th and 90th percentiles of the respective estimated query footprints; mean summarizes the arithmetic average over the relevant weighted population. The report attributes high means to demanding, token-intensive usage (§4, p.11). Equality after reported rounding does not prove equality before rounding.



**Figure 1.** OpenAI's July 2026 ChatGPT/Codex estimates, Table 1, p.11. Each panel uses its own native-unit magnitude axis. Direct water uses a labeled base-10 log axis; the other panels are linear. Separate statistic rows distinguish coincident values. No distribution, confidence interval or cross-resource magnitude score is inferred. See full captions for scope and water caveats.

## Derived comparisons

The derived table preserves the three source strings and calculates P90 minus median, mean minus median, P90/median and mean/median. Calculations use Decimal; differences retain native units, while dimensionless ratios are saved to 12 decimal places with ROUND_HALF_UP. Ratios below are displayed to two decimals. A zero median yields “undefined,” not infinity.

| Resource | P90 − median | Mean − median | P90 / median | Mean / median |
|---|---:|---:|---:|---:|
| Energy | 2.37 Wh | 2.57 Wh | 8.18 | 8.79 |
| Direct water | 0.998 mL | 0.968 mL | 500.00 | 485.00 |
| Indirect water, primary hydro | 10.09 mL | 10.09 mL | 12.09 | 12.09 |
| Indirect water, zero hydro-water | 4.35 mL | 5.15 mL | 8.91 | 10.36 |
| Emissions | 1.35 g CO2e | 1.35 g CO2e | 10.00 | 10.00 |

Differences express absolute gaps within each resource; ratios express multiples of its median. For example, reported mean energy is 8.79 times its median. The direct-water ratio of 500.00 reflects both the very small reported median and variation in the reported estimates; it does not remove the source's classification uncertainty.

These calculations cannot reconstruct a query-level distribution or confidence interval. Native units must not be combined into a score. Medians are not additive: the median of direct plus indirect water is not generally the sum of their separate medians, and these reported populations also differ geographically. No total-water median is calculated.

## Source and scope



**Figure 2.** Qualitative source-and-scope schematic driven by scope_comparison.csv. Inputs and attribution steps are distinguished from resource estimates and geography. Water uncertainty includes the capacity-weighted WUE resolution mix, uncertain withdrawal/consumption classification and unconfirmed domestic-water explanation of the small median. Grid water also depends on older factor data and hydropower accounting. Sources: §§3.1–3.5, pp.5–10; Table 1, p.11; Appendix A.2, p.15. Full captions and exclusions are in figure_captions.md.

## Seven claim judgments

| Claim | Judgment | Evidence and correction |
|---|---|---|
| C1: OpenAI reports 0.33 Wh median inference energy/query | supported | Table 1, p.11; July 2026 ChatGPT/Codex scope, §3.1.3, p.6. Supported as a reported estimate, not independent operational validation. |
| C2: Every query consumes 0.002 mL total water | contradicted | It is the direct-water median, not total or every query; pp.5–6 §3.1.2 and footnote 3; p.11 Table 1. Consumption classification remains uncertain. |
| C3: 0.91 mL indirect water applies globally | contradicted | U.S.-only primary hydropower scenario; p.6 §3.1.4; p.11 Table 1; p.15 Appendix A.2. |
| C4: Query means one model call or a whole chat | contradicted | One interaction plus all serving requests; p.6 §3.1.3. A simple query may coincide with one call, but that is not the general definition. |
| C5: External review independently validated results | contradicted | Methodology drafts were reviewed without underlying data/code access or independent results verification; p.10 §3.5. |
| C6: Median is each prompt's fixed footprint | contradicted | Distinct median/P90/mean and usage variation, p.11 §4; allocated estimates, pp.8–9 §§3.2–3.3. |
| C7: Full lifecycle AI footprint is captured | contradicted | Explicit lifecycle/training/API exclusions; pp.9–10 §§3.4–3.4.3. |

The completed matrix preserves original claims, exact locators, rationales and corrected wording. No “partly_supported” or “not_established” label was forced onto a claim that the source explicitly contradicts. Unresolved details remain in the rationales.

## Material limitations

The evidence is author-reported aggregate estimates, not raw observations. No underlying provider/query records were supplied or audited. Dr. John Bistline, Head of Science at Watershed, reviewed methodology drafts and provided recommendations; the authors withheld underlying records and he did not access underlying data/code or independently verify results (§3.5, p.10).

API inference traffic, post-training/finetuning, construction, server manufacturing and end-user-device lifecycle burdens are excluded. Onsite-generation energy/emissions are omitted (§§3.4–3.4.3, pp.9–10). The separately reported pretraining example is unfinished amortization, not systematic lifecycle accounting; the authors advise against simply adding it to inference values (§4.2, p.12).

Single-month activity, model/routing changes, incomplete capacity coverage, regional factors, allocation assumptions and grid accounting limit generalization. The figures do not establish local ecological impacts, facility totals, company-wide totals or rankings across AI providers. High display precision in derived ratios is a reproducibility convention, not extra empirical accuracy.


## Reconstruction and delivery boundaries

The archived Round 8 record reports execution of the documented reconstruction command in a fresh Python subprocess with exit status 0. Fifteen long-table rows and all twenty derived comparisons across five resources matched under the declared Decimal rounding rules. Both reconstructed PNGs decoded, both SVGs parsed, and visual inspection found no cropping. The process used an existing installed environment, not a clean package installation; nonfatal font-cache warnings were retained. It did not reread the PDF or repeat semantic source review.

| Check or boundary | Recorded status | Interpretation |
|---|---|---|
| Fresh-process reconstruction | Passed in archived Round 8 record | Reconstructs frozen reviewed inputs and figures, not the authors’ operational dataset |
| Clean environment installation | Not performed | Existing installed dependencies were used |
| Original session Artifact read-back | New versions remained inaccessible | Save receipts alone were not treated as successful reopening |
| Final archive-check/receipt persistence | Blocked by disk-reserve budget | The original session explicitly retained incomplete delivery status |
| Publication preparation | Native package and bundled bytes checked separately | Successful distribution checks do not retroactively repair original Artifact persistence or validate operational estimates |

The original final message explicitly said reconstruction passed while delivery remained incomplete. The failure to save archive_check.json and the unsaved delivery_receipt.md are retained as history, not advertised as completed outputs. The delivered native export now permits separate inspection of retained materials; its publication does not imply all original workflow checks succeeded. No archived research script was executed during publication preparation.

## Primary source and retained materials

The official source URL supplied with the case is [OpenAI, Inference Water and Energy Use](https://cdn.openai.com/pdf/inference-energy-and-water-use.pdf). The session reviewed the attached 18-page copy and retained its hash; it did not establish byte identity through a fresh network download. Source interpretations, the original inputs, reviewed cell checks, completed claim matrix, derived tables, figures, reconstruction code, environment record and delivery manifest remain in the native session. Extracted research materials preserve their internal directory structure.
