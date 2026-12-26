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
  standard normal noise. The CUSUM is tuned for a doubling.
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
  as week 1/2025), 2025/26 week 48/2025.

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
  bar. It reports an alarm and a level relative to summer,
  never a probability.
- **2026-12-24: Hosting on GitHub Pages, built by a GitHub Actions workflow:** HTML and CSS written by
  Python, one plain JavaScript file for the settings, no server and no outside requests. The workflow
  checks for new RKI data ten times on Wednesdays (wastewater), ten times on Thursdays (reported cases)
  and every morning, and commits the new data, results and website.
- **2026-12-24: The repository is public and the website is published** at
  https://outbreak-detector.live (repository variable `PUBLISH_WEBSITE=true`). A privacy statement is
  still missing.
- **2026-12-26: Settings on the website:** a one-line settings bar lets visitors change the virus
  (flu, RSV, SARS-CoV-2), the method (the detectors in `SEASON_DETECTORS`, the list iteration 2 uses), ARL0, the tuned rise, the summer baseline weeks and the trend weeks; defaults
  are the values of iteration 2. This needs one JavaScript file (`website/monitor.js`), which mirrors
  `shared/season_monitor.py`; a test checks for every method that both give the same alarms and predictions.
- **2026-12-24: Page layout:** LIVE mark and title, settings bar, four key figures in one line
  (cases now, website updated, wave alarm, virus level now; no separate status line), wastewater
  chart, track record; data sources and the explanation sit in dropdowns. The
  imprint, in English and without links, is shown in the footer and includes the credits.
- **2026-12-24: Viruses can be combined:** the visitor ticks one or more viruses; several are combined
  as the average of their log10 values (geometric mean), so each counts equally whatever its absolute
  amount, and the detector and prediction run on that curve.
- **2026-12-24: Reported cases are estimated from wastewater** (website only): per
  virus, a straight line between log10(wastewater) and log10(notified cases per 100,000), fitted on all
  weeks from 2023-W40 (after COVID-19 testing rules ended; R² 0.83 flu, 0.86 RSV, 0.88 SARS-CoV-2),
  gives the reported cases of the newest week. Unreported cases are ignored, so the figure is the
  expected number of notified cases, not of infections. Shown per 100,000 people, the RKI's unit.
- **2026-12-24: Charts and predictions:** two tabs, virus in wastewater and reported cases, both January
  to December with one line per calendar year and the same switches. The wastewater prediction to
  31 December is the equal-weight average on the log scale of the continued trend of the last 4 weeks
  and of the change earlier years showed over the same calendar weeks. The case prediction translates
  the wastewater prediction of each virus into reported cases with its fitted line; it does not use
  the history of the cases.
- **2026-12-24: Style and script are written into index.html**, because GitHub Pages lets browsers keep
  files for 10 minutes, and a page and a script from different builds showed nothing.
- **2026-12-24: The website rebuilds on every push** that changes the settings, the website files or
  the iteration 2 code, as well as on new data.
