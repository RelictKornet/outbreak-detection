# Decisions

Decisions that are valid now, each with its date. When a decision changes, its entry is replaced.

## Scope and method

- **2026-12-24: Wastewater becomes the main extension; no further detection methods.** Following
  supervisor feedback (meeting 1, 4 Dec 2026): CUSUM already performs well, so the project moves
  detection upstream (wastewater as a leading signal) instead of adding Shiryaev–Roberts, EWMA, GLR or
  Farrington. The choice of proxy is justified with the literature; a lead-lag check found the
  strongest link between flu wastewater and flu cases at 0 weeks (script in commit 27d77b7). Detecting the end of an outbreak is
  postponed until after meeting 2.
- **2026-12-24: Smaller outbreaks in the simulation:** sizes 1.1x, 1.2x and 1.3x added to 1.5x, 2x and
  3x (supervisor feedback).
- **2026-12-24: Calibration by bisection:** one function searches whole numbers (count rules) or
  decimals (CUSUM). The Poisson CUSUM's ARL0 also moves in steps at baseline 10 and a doubling (one
  week adds count * log(2) - 10), so no method reaches exactly the same ARL0. Each detector gets the
  smallest threshold with ARL0 >= 52 weeks and its reached ARL0 is reported (fixed 65.9, jump 57.9,
  CUSUM 59.9). Open: compare at exactly equal ARL0 through delay-versus-ARL0 curves (AMOC).
- **2026-12-26: Iteration 2 fills one matrix twice, first with simulated, then with real seasons:** fixed
  threshold, jump rule and CUSUM on wastewater and on reported cases. The same function, the same
  thresholds and the same definitions are used both times. Wastewater is never converted into cases.
  Values are standardised log10 values; baseline = previous summer (weeks 22–35), noise = standard
  deviation of week-to-week changes divided by sqrt(2), ARL0 >= 52 weeks on simulated independent
  standard normal noise. The outbreak severity is a doubling for every detector (next entry).
- **2026-12-26: One outbreak severity for all three methods** (`OUTBREAK_SEVERITY`, default 2x). Before, only the CUSUM knew
  it, which gave it an unfair advantage: it ignored small rises, while the other two reacted to them. Now every
  method requires at least half the severity on the log scale (1.41x for 2x), the border at which a value fits an outbreak as
  well as the normal level: above the baseline for the fixed threshold and the CUSUM, above the week before for the jump rule.
  The threshold is the larger of this border and the one from the false-alarm budget. Result: on wastewater the fixed
  threshold and the CUSUM give the same alarms. In iteration 1 the border lies below the calibrated thresholds
  (14.4 against 17 cases; a rise of 4.4 against 9), so nothing changes there and its code has no extra step.
- **2026-12-26: Simulated seasons** copy the length, wave start and noise of the real season. The wave
  grows 1.4x per week in both signals, so the signals differ only in their noise. The slow autumn rise
  before the official wave start is not simulated.
- **2026-12-26: Delay in iteration 2 = median, including alarms before the wave start**, because RKI's
  official start is a reference and not the true start, so earlier alarms cannot be called false.
  False alarms are counted only in the following summer, when there is no flu wave.
- **2026-12-24: Detectors use the measured `viruslast`, never the smoothed `vorhersage`**, because RKI
  refits the smoothed curve on all data at every update.
- **2026-12-24: Evaluated flu seasons:** every season with an official wave start in
  `config.RKI_FLU_WAVE_START` whose following summer is over. Season 2023/24 has no wastewater summer before it.
- **2026-12-24: RKI wave starts** (end-of-season weekly reports): 2024/25 week 51/2024 (first announced
  as week 1/2025), 2025/26 week 48/2025; 2026/27 week 50/2026 (weekly report KW 51/2026).

## Structure

- **2026-12-24: Three parts plus shared code:** `iteration_1_simulation/` (fair comparison on simulated
  data), `iteration_2_wastewater/` (detectors on wastewater and cases, simulated and real) and `website/` (the method of
  iteration 2 on the newest data). Detectors, calibration, simulation, RKI loading, the season method
  and all fixed numbers live in `shared/`, so all parts use the same code and numbers.
- **2026-12-24: Python 3.12** from python.org with numpy, pandas, scipy, matplotlib and pytest; 3.13 is
  not installed on this Mac.

## Data and website

- **2026-12-24: Data come straight from RKI's GitHub repositories.** `data/download_data.py` fetches the
  newest version of each file and records its commit in `data/raw/versions.csv`; any earlier version
  can be fetched again from that commit.
- **2026-12-26: The website opens with one signal and one method:** the national influenza wastewater
  curve (AMELAG, the most established German source) with the normal CUSUM of iteration 2, the method
  that alarmed before or at the official wave start without false alarms. RSV and SARS-CoV-2 from the
  same source, and the fixed threshold and the jump rule of iteration 2, can be chosen in the settings
  sentence. It reports an alarm and a level relative to summer,
  never a probability.
- **2026-12-24: Hosting on GitHub Pages, built by a GitHub Actions workflow:** HTML and CSS written by
  Python, one plain JavaScript file for the settings, no server and no outside requests. The workflow
  checks for new RKI data ten times on Wednesdays (wastewater), ten times on Thursdays (reported cases)
  and every morning, and commits the new data, results and website.
- **2026-12-24: The repository is public and the website is published** at
  https://outbreak-detector.live (repository variable `PUBLISH_WEBSITE=true`). A privacy statement is
  still missing.
- **2026-12-26: No fixed season start.** The search for an outbreak begins in the week after the baseline
  (week 36) and ends with the next baseline, in iteration 2 and on the website.
  Week 40, RKI's start of the season, hid earlier alarms: signals already above their threshold all got an
  alarm in week 40.
- **2026-12-26: One severity number for the alarm and for the actual outbreak on the website.** The alarm is prospective: it knows
  only the baseline before the season and the weeks so far. The actual outbreak is retrospective: the weeks from the first to the last
  in which the reported cases are at least the severity times their normal level, found with all available data.
  Normal level = mean of the quiet weeks (each under 2 % of its season's cases, as in the CDC flu baseline) of all finished
  seasons since 2023/24, the first after COVID-19 testing rules ended (`normal_case_level` in `shared/season_monitor.py`).
  Flu at 2x: 2024-W50, 2025-W47, 2026-W46 (RKI wave starts: W51, W48, W50). The summer level alone is too low as
  a reference: 2x is then passed in August. The number of cases can shift slightly when a further season is finished.
  Rejected: the full CDC rule (mean plus 2 standard deviations), because its outbreak does not depend on the severity; the Moving
  Epidemic Method (depends on the variant, needs more seasons); RKI's rule (needs the share of positive sentinel samples).
  An outbreak can overlap with the next baseline; the chart then shows both colours as stripes. Iteration 2
  keeps RKI's official wave start as the reference.
- **2026-12-26: Baseline weeks (22-35) are fixed on the website**, as in iteration 2.
- **2026-12-26: Outbreak severity in the settings sentence** (1.1x to 50x, default 2x as in iteration 2) applies to
  all three methods and to the actual outbreak.
- **2026-12-26: The alarm on the website can use the wastewater or the reported cases**, the two signals of
  iteration 2, treated in the same way (log10 of cases plus one, own baseline, own noise). Cases of several
  viruses are added up. Both alarms are measured
  against the same outbreak week. The page opens with the wastewater.
- **2026-12-26: Outbreak status instead of the alarm week:** current outbreak = the newest reported cases are
  at or above the severity; upcoming outbreak = there is an alarm this season, but the cases have not reached it yet; normal situation = neither.
- **2026-12-26: The website compares the methods for the chosen year only**, below the chart, computed as in iteration 2:
  three methods on wastewater and on reported cases, each with the delay of the season that starts in this year and the
  false alarms (0 or 1) in the baseline weeks of this year. The delay is measured from the actual outbreak, not from RKI's
  wave start; for flu at 2x it is one week earlier in both finished seasons, so the delays differ from iteration 2 by one week.
- **2026-12-26: Settings on the website:** one sentence lets visitors change the virus (flu, RSV,
  SARS-CoV-2), the year, the method (the detectors in `SEASON_DETECTORS`, the list iteration 2 uses) and the
  signal with drop-down lists, and type the trend weeks, the outbreak severity and the false-alarm
  budget (in years or months, at most 5 years). Defaults are the values of iteration 2. This needs one JavaScript file (`website/monitor.js`), which mirrors
  `shared/season_monitor.py`; a test checks for every method that both give the same alarms and predictions.
- **2026-12-24: Page layout:** LIVE mark and title, settings sentence, four key figures in one line
  (cases now, days since the newest RKI data, outbreak status, level now; no separate status line), wastewater
  chart, comparison matrix, one box per data source with its link. The boxes and the matrix have no explanatory
  sentences, and the page does not explain the method; the README does. The
  imprint, in English and without links, is shown in the footer and includes the credits.
- **2026-12-24: Viruses can be combined:** the visitor ticks one or more viruses; several are combined
  as the average of their log10 values (geometric mean), so each counts equally whatever its absolute
  amount, and the detector and prediction run on that curve.
- **2026-12-24: Reported cases are estimated from wastewater** (website only): per
  virus, a straight line between log10(wastewater) and log10(notified cases per 100,000), fitted on all
  weeks from 2023-W40 (after COVID-19 testing rules ended; R² 0.83 flu, 0.86 RSV, 0.88 SARS-CoV-2),
  gives the reported cases of the newest week. Unreported cases are ignored, so the figure is the
  expected number of notified cases, not of infections. Shown per 100,000 people, the RKI's unit.
- **2026-12-26: One chart of one calendar year:** wastewater (gene copies per litre, left axis) and
  reported cases per 100,000 (right axis), both on log scales with their own range, so the timing of the
  lines can be compared, not their height. The chart marks the alarm, the outbreak, the
  baseline weeks and the threshold of the chosen method in the unit of the wastewater: a level for the
  fixed threshold and the CUSUM, a multiple of the week before for the jump rule. The threshold is
  one line per season with a break after the baseline weeks, because every season gets a new baseline;
  the old one is still in use until the new baseline is complete. The wastewater prediction to
  31 December is the equal-weight average on the log scale of the continued trend of the last 4 weeks
  and of the change earlier years showed over the same calendar weeks. The case prediction translates
  the wastewater prediction of each virus into reported cases with its fitted line; it does not use
  the history of the cases.
- **2026-12-24: Style and script are written into index.html**, because GitHub Pages lets browsers keep
  files for 10 minutes, and a page and a script from different builds showed nothing.
- **2026-12-24: The website rebuilds on every push** that changes the settings, the website files or
  the iteration 2 code, as well as on new data.
