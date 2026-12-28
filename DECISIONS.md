# Decisions

Decisions that are valid now, each with its date. When a decision changes, its entry is replaced.

## Scope and method

- **2026-12-24: Wastewater becomes the main extension; no further detection methods.** Following
  supervisor feedback (meeting 1, 4 Dec 2026): CUSUM already performs well, so the project moves
  detection upstream (wastewater as a leading signal) instead of adding Shiryaev–Roberts, EWMA, GLR or
  Farrington. The choice of proxy is justified with the literature; a lead-lag check found the
  strongest link between flu wastewater and flu cases at 0 weeks (script in commit 27d77b7).
- **2026-12-26: Iteration 2 has no seasons: one baseline, one outbreak, monitoring ends with the first alarm**, as in iteration 1.
  Several seasons in a row would need a rule for when an outbreak is over. Detecting that end is a second detection task and is postponed until after
  meeting 2 (supervisor feedback, 4 Dec 2026).
  Baseline = 2024-W22 to W35, the first quiet stretch in the flu wastewater data, which start in the middle of a wave in November 2023. It is the same for both signals
  and lies before every monitored week, so the detectors know only the past. The outbreak is the one that follows; its reference start is RKI's, 2024-W51. New data do not change the result.
- **2026-12-28: Smaller outbreaks (1.1x, 1.2x, 1.3x) are tested in iteration 2** (supervisor feedback). Iteration 1 stays as
  presented in meeting 1, with 1.5x, 2x and 3x.
- **2026-12-28: Calibration by trying thresholds from low to high**, in both iterations. Each detector gets the
  smallest threshold with ARL0 >= 52 weeks, and its reached ARL0 is reported (iteration 1: fixed 65.9, jump 57.9,
  CUSUM 59.9). Thresholds act in steps, so no method reaches exactly the same ARL0. Iteration 2 uses steps of 0.002 on the
  log10 scale. Open: compare at exactly equal ARL0 through delay-versus-ARL0 curves (AMOC).
- **2026-12-28: Iteration 2 repeats the steps of iteration 1** on wastewater and on reported cases, first with simulated outbreaks,
  then with the real one, with the same thresholds. Wastewater is never converted into cases. Detectors work with rises: log10 of the
  value minus the normal level, so 0.3 is a doubling. Noise = standard deviation of the week-to-week changes divided by sqrt(2);
  calibration on simulated independent normal noise of this size.
- **2026-12-26: One outbreak severity for all three methods** (`OUTBREAK_SEVERITY`, default 2x). Before, only the CUSUM knew
  it, which gave it an unfair advantage: it ignored small rises, while the other two reacted to them. Now every
  method requires at least half the severity on the log scale (1.41x for 2x), the border at which a value fits an outbreak as
  well as the normal level: above the baseline for the fixed threshold and the CUSUM, above the week before for the jump rule.
  The threshold is the larger of this border and the one from the false-alarm budget. Result: on wastewater the fixed
  threshold and the CUSUM give the same alarms. In iteration 1 the border lies below the calibrated thresholds
  (14.4 against 17 cases; a rise of 4.4 against 9), so its code has no extra step.
- **2026-12-28: Simulated outbreaks in iteration 2** have as many normal weeks before the start (15) and the same noise as the real data.
  They grow 1.4x per week in both signals until they reach their size (1.1x to 3x, and 10x for a flu wave), so the signals differ
  only in their noise. The slow autumn rise before the official start is not simulated.
- **2026-12-28: Delay in the simulation = mean of the runs without an early alarm**, as in iteration 1; the share of early alarms is
  reported next to it. On real data RKI's official start is a reference and not the true start, so an earlier alarm
  counts as a negative delay and is not called false.
- **2026-12-24: Detectors use the measured `viruslast`, never the smoothed `vorhersage`**, because RKI
  refits the smoothed curve on all data at every update.

## Structure

- **2026-12-28: Each iteration is one file with all its steps**, including settings, detectors and calibration. There is no folder with shared code.
  Iteration 1 is the version presented in meeting 1 and stays unchanged. Iteration 2 is self-contained and has the same structure.
- **2026-12-28: The website runs the code of iteration 2.** `website/site_data.py` imports its settings and functions and computes the
  results of every setting; `monitor.js` only displays them. Before, the browser had its own copy of the method, which could differ.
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
  sentence. It reports an alarm and a level relative to the baseline,
  never a probability.
- **2026-12-24: Hosting on GitHub Pages, built by a GitHub Actions workflow:** HTML and CSS written by
  Python, one plain JavaScript file for the settings, no server and no outside requests. The workflow
  checks for new RKI data ten times on Wednesdays (wastewater), ten times on Thursdays (reported cases)
  and every morning, and commits the new data, results and website.
- **2026-12-24: The repository is public and the website is published** at
  https://outbreak-detector.live (repository variable `PUBLISH_WEBSITE=true`). A privacy statement is
  still missing.
- **2026-12-28: The website uses one fixed baseline per virus**, and monitoring starts in the week after it, as in iteration 2. Flu: 2024-W22 (iteration 2).
  RSV: 2025-W27, the first quiet weeks in the data. COVID-19: 2025-W15, the first stretch with a stable level in both signals; it has no quiet season and its level
  keeps changing, so its alarms are less reliable. The date range only selects what is shown. Before, the quietest weeks of the date range were
  used, so alarms changed with the range and used knowledge the past did not have.
  After an alarm the detector starts again once the signal was below the border (half the severity on the log scale) for 4 weeks in a row. This only serves to show
  several alarms in one chart; it is not an evaluated detection of the end of an outbreak.
- **2026-12-26: One severity number for the alarm and for the actual outbreak on the website.** The actual outbreak is found with all reported cases after the baseline:
  it starts when they reach the severity times their normal level and ends when they stay below it for 4 weeks in a row.
  Normal level = mean of the quiet weeks, which are the weeks with at most the mean number of cases (over one year this is the CDC rule of 2 % of a season's
  cases, because an average week holds 1/52). Flu at 2x: 2024-W50, 2025-W48, 2026-W47 with all data (RKI wave starts: W51, W48, W50).
  The baseline level alone is too low as a reference: 2x is then passed in August.
  Rejected: the full CDC rule (mean plus 2 standard deviations), because its outbreak does not depend on the severity; the Moving
  Epidemic Method (depends on the variant, needs more seasons); RKI's rule (needs the share of positive sentinel samples).
  Iteration 2 keeps RKI's official wave start as the reference.
- **2026-12-28: Outbreak severity (1.5x, 2x, 3x) and false-alarm budget (6 months, 1 year, 2 years) are lists**, because the results are
  computed in advance. The severity applies to all three methods and to the actual outbreak. The value of iteration 2 is always in the list.
- **2026-12-26: The alarm on the website can use the wastewater or the reported cases**, the two signals of
  iteration 2, treated in the same way (log10 of cases plus one, same baseline weeks, own noise). Both alarms are measured
  against the same outbreak week. The page opens with the wastewater.
- **2026-12-26: Outbreak status instead of the alarm week:** current outbreak = the newest reported cases are
  at or above the severity; upcoming outbreak = an alarm is going on, but the cases have not reached it since; normal situation = neither.
- **2026-12-26: The four boxes show the situation now.** They follow every setting of the sentence except the date range.
  Cases, day of the update and level come from the chosen signal: with wastewater the cases are estimated from it, with reported cases it is the last reported number. The level is the newest value divided by the alarm threshold (above 1x = above the threshold), because
  the threshold depends on every setting; the level relative to the baseline did not react to severity, method and budget. The status depends on them too, but stays the same while the cases are far above the severity.
- **2026-12-26: The website compares the methods for the chosen date range**, below the chart: three methods on wastewater and on reported cases, each with
  the delay of the outbreaks that start inside the range (averaged when there are several, with the number of missed ones) and the number of false alarms. An alarm belongs to an outbreak when both share
  a week; an alarm that is over and belongs to none is false. The delay is measured from the actual outbreak, not from RKI's wave start, so it can differ from iteration 2.
- **2026-12-28: Settings on the website:** one sentence lets visitors change the virus (flu, RSV, COVID-19; one at a time), the date range
  (up to 10 years ahead), the severity, the signal, the method and the false-alarm budget. Defaults are the values of iteration 2.
- **2026-12-24: Page layout:** LIVE mark and title, four key figures in one line
  (cases now, days since the newest RKI data, outbreak status, level now; no separate status line), settings sentence, wastewater
  chart (only the alarm week is always written; all other numbers appear for the week under the pointer), comparison matrix, prediction table, one box per data source with its link. The boxes and the matrix have no explanatory
  sentences, and the page does not explain the method; the README does. The
  imprint, in English and without links, is shown in the footer and includes the credits.
- **2026-12-24: Reported cases are estimated from wastewater** (website only): per
  virus, a straight line between log10(wastewater) and log10(notified cases per 100,000), fitted on all
  weeks from 2023-W40 (after COVID-19 testing rules ended; R² 0.83 flu, 0.86 RSV, 0.88 SARS-CoV-2),
  gives the reported cases of the newest week. Unreported cases are ignored, so the figure is the
  expected number of notified cases, not of infections. Shown per 100,000 people, the RKI's unit.
- **2026-12-26: One chart of a free date range** (at first the last 12 months and the prediction)**:** wastewater (gene copies per litre, left axis) and
  reported cases per 100,000 (right axis), both on log scales with their own range, so the timing of the
  lines can be compared, not their height. The chart marks the alarm, the outbreak, the
  baseline weeks and the threshold of the chosen method in the unit of the wastewater: a level for the
  fixed threshold and the CUSUM, a multiple of the week before for the jump rule. Baseline and
  threshold are one line through the whole range.
- **2026-12-26: Predictions are shown as funnels, not as lines** (`website/prediction.py`; iteration 2 itself predicts nothing). The middle combines, on the log scale, the trend of the last 4 weeks
  (fading by 20 % per week, half the weight in the first week, fading too) and the usual level of the calendar week in earlier years plus today's distance from it (fading by 10 % per week).
  Wastewater and reported cases are each predicted from their own history; going through the wastewater gave larger errors for the cases (flu after half a year: factor 7.7 instead of 3.0).
  The width comes from the past: the same prediction is made for every past week with the data known then, and for every week ahead the funnel spans the middle 80 % of the errors. It never gets narrower
  and reaches its maximum within a year, because the prediction then only holds the usual level; a prediction that kept half of the trend was wrong by a factor of 5 after half a year, this one by 1.7 (flu wastewater).
  There is no limit into the future: after two years the last year repeats. The page opens with 26 predicted weeks. The widths rest on one to four years of data, so they are rough, most of all for RSV wastewater.
- **2026-12-24: Style and script are written into index.html**, because GitHub Pages lets browsers keep
  files for 10 minutes, and a page and a script from different builds showed nothing.
- **2026-12-24: The website rebuilds on every push** that changes the website files or
  the iteration 2 code, as well as on new data.
