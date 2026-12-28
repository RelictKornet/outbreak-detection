# Decisions

Decisions that are valid now, each with its date. When a decision changes, its entry is replaced.

## Scope and method

- **2026-12-24: Wastewater becomes the main extension; no further detection methods.** Following
  supervisor feedback (meeting 1, 4 Dec 2026): CUSUM already performs well, so the project moves
  detection upstream (wastewater as a leading signal) instead of adding Shiryaev–Roberts, EWMA, GLR or
  Farrington. The choice of proxy is justified with the literature; a lead-lag check found the
  strongest link between flu wastewater and flu cases at 0 weeks (script in commit 27d77b7).
- **2026-12-28: The code searches the baseline: the 14 weeks in a row with the lowest wastewater average in all data.** They give the noise and the start of the monitoring. The same weeks are used for both signals, and monitoring starts
  in the week after, so every virus is treated in the same way without a date set by hand. At least 14 weeks are left after the baseline, so there is always something to monitor.
  Consequence: when a later summer is lower, the baseline and the evaluated outbreak move (influenza: summer 2026, so only the outbreak of 2026/27 is evaluated).
  Rejected: searching only the first year of data, which would keep three influenza outbreaks but fails for COVID-19, whose level has fallen by a factor of about 100 since 2022.
- **2026-12-28: Alarm and outbreak use the same normal level**: the average of the quiet weeks (at most the yearly average) of the last year before the monitoring. The outbreak starts when the reported cases reach
  the outbreak size times this level. Before, the alarm used the 14 lowest weeks (80 influenza cases) and the outbreak the average quiet week (828), so alarms rang up to 14 weeks before the outbreak; the outbreak limit
  also used weeks after the alarm. RKI publishes an official start for influenza only (2026/27: W50; this rule: W46). Monitoring ends with the first alarm.
- **2026-12-28: The wastewater is translated into expected cases before the detection.** Correlation and regression line on the log10 scale are learned in the last year before the monitoring only, so no later week is used.
  Reason: the cases of influenza change far more than the wastewater (slope 2.3), so "twice normal" meant something different in both signals. All earlier weeks instead of one year gave a lower correlation for COVID-19 (0.84 instead of 0.93).
  The timing of the alarms changes little (at most one week compared with untranslated wastewater); the gain is one common unit. Limit: expected cases are typically wrong by a factor of 1.6 to 2.5.
- **2026-12-28: Iteration 2 evaluates every virus with both signals**: influenza, RSV and COVID-19. RKI has no case numbers for the subtypes in the wastewater file (influenza A and B, RSV A and B).
- **2026-12-28: Results are only printed.** Every cell of iteration 2 prints in one or a few lines what just happened; the loop over all viruses and signals prints the same blocks as iteration 1
  (calibration, then detection delay) plus the real outbreak and the prediction. No result files are saved.
- **2026-12-28: The best detection method is found with three indicators on the real outbreaks**, averaged over the viruses, for every combination of method and signal:
  1. **Accuracy:** share of right alarms. An alarm is false when 4 quiet weeks in a row lie between it and the outbreak; an outbreak without alarm is missed and counts as not right.
  2. **Outbreak detection delay:** weeks between alarm and outbreak start, before or after it; the closer to 0 the better.
  3. **Date of the alarm:** the earlier the better, counted from the outbreak start so that the viruses can be averaged.

  They are compared in this order, and the next one only decides when the one before is equal. An order is needed because the second and the third can contradict each other: an alarm 7 weeks early
  is earlier, but further away from 0. Accuracy comes first, because an early or close alarm is worth nothing when it is false. Delay and date use the right alarms only.
  When all three are equal, the lowest simulated delay decides. Alarms no outbreak has followed yet are not judged.
  Iteration 2 prints the matrix and the winner at the end; the website uses the same indicators and order for the chosen virus. Limit: one outbreak per virus.
- **2026-12-28: Smaller outbreaks (1.1x, 1.2x, 1.3x) are tested in iteration 2** (supervisor feedback). Iteration 1 stays as
  presented in meeting 1, with 1.5x, 2x and 3x.
- **2026-12-28: Calibration by trying thresholds from low to high**, in all iterations. Each detector gets the
  smallest threshold with ARL0 >= 52 weeks, and its reached ARL0 is reported (iteration 1: fixed 65.9, jump 57.9,
  CUSUM 59.9). Thresholds act in steps, so no method reaches exactly the same ARL0. Iteration 2 tries the same thresholds for every detector, in steps of 0.002 on the
  log10 scale. Open: compare at exactly equal ARL0 through delay-versus-ARL0 curves (AMOC).
- **2026-12-28: Iteration 2 repeats the steps of iteration 1** on wastewater and on reported cases, first with simulated outbreaks,
  then with the real one, with the same thresholds. Detectors work with rises: log10 of the
  value minus the normal level, so 0.3 is a doubling. Noise = standard deviation of the week-to-week changes divided by sqrt(2);
  calibration on simulated independent normal noise of this size.
- **2026-12-28: All three methods are tuned for the same outbreak size** (`OUTBREAK_FACTOR`, default 2x). The CUSUM subtracts half of it on the log scale (1.41x for 2x), its usual reference value, as in iteration 1.
  The thresholds to try for the other two start there, because otherwise only the CUSUM would ignore small rises.
  In iteration 1 this point lies below the calibrated thresholds (14.4 against 17 cases; a rise of 4.4 against 9), so its code has no extra step.
- **2026-12-28: Simulated outbreaks in iteration 2 are those of iteration 1**: 20 normal weeks, then 300 weeks at the outbreak level. Only the noise is new: normal noise on the log10 scale, as measured in
  the real signal, instead of Poisson counts, because wastewater is not a count. The sizes go from 1.1x to 10x. The slow autumn rise before a real outbreak is not simulated.
- **2026-12-28: Delay in the simulation = mean of the runs without an early alarm**, as in iteration 1. On real data an alarm before
  the outbreak start counts as a negative delay and is not called false.
- **2026-12-28: The prediction is SARIMA(1,0,0)(0,1,0) with 52 weeks**: same week of last year plus today's difference from last year, multiplied by 0.9 per week ahead (measured for influenza: 0.91 wastewater, 0.93 cases).
  It replaces a self-made mix of trend and usual level, which had similar past errors for influenza and RSV and larger ones for COVID-19 from two months ahead on. Estimating the fading new for every
  prediction gave larger errors for influenza. It learns from all weeks with both signals and starts after the newest data. It is tested on the past against the guess that nothing changes.
  The range is the middle 80 % of the past errors (empirical prediction interval, Lee and Scholtes 2014). A missing week is filled with the middle of its neighbours.
- **2026-12-24: Detectors use the measured `viruslast`, never the smoothed `vorhersage`**, because RKI
  refits the smoothed curve on all data at every update.

## Structure

- **2026-12-28: There are two iterations, each one file with all its steps**, including settings, detectors and calibration. There is no folder with shared code.
  Iteration 1 is the version presented in meeting 1 and stays unchanged. Iteration 2 covers the real data and the prediction.
- **2026-12-28: Iteration 2 is a notebook**, so every step can be run on its own and shows its output. It keeps the function names, the steps and the printed blocks of iteration 1 and adds the real data,
  the relationship of the signals, the judgement of the alarms and the prediction. There is no second version as a script, because two copies could differ.
- **2026-12-28: The website runs the code of iteration 2.** `website/load_notebook.py` reads the imports, functions, settings (names in capital letters) and detectors from the notebook,
  `website/site_data.py` computes the results of every setting with them, and `monitor.js` only displays them.
- **2026-12-24: Python 3.12** from python.org with numpy, pandas, scipy, matplotlib and pytest; 3.13 is
  not installed on this Mac.

## Data and website

- **2026-12-24: Data come straight from RKI's GitHub repositories.** `data/download_data.py` fetches the
  newest version of each file and records its commit in `data/raw/versions.csv`; any earlier version
  can be fetched again from that commit.
- **2026-12-26: The website opens with one signal and one method:** the national influenza wastewater
  curve (AMELAG, the most established German source) with the normal CUSUM of iteration 2, the standard
  method of sequential monitoring. RSV and SARS-CoV-2 from the
  same source, and the fixed threshold and the jump rule of iteration 2, can be chosen in the settings
  sentence. It reports an alarm and a level relative to the baseline,
  never a probability.
- **2026-12-24: Hosting on GitHub Pages, built by a GitHub Actions workflow:** HTML and CSS written by
  Python, one plain JavaScript file for the settings, no server and no outside requests. The workflow
  checks for new RKI data ten times on Wednesdays (wastewater), ten times on Thursdays (reported cases)
  and every morning, and commits the new data and website.
- **2026-12-24: The repository is public and the website is published** at
  https://outbreak-detector.live (repository variable `PUBLISH_WEBSITE=true`). A privacy statement is
  still missing.
- **2026-12-28: The website uses the baseline of iteration 2**, searched for every virus, and monitoring starts in the week after it.
  After an alarm the detector starts again once the signal was below the border (half the severity on the log scale) for 4 weeks in a row. This only serves to show
  several alarms in one chart; it is not an evaluated detection of the end of an outbreak.
- **2026-12-26: One severity number for the alarm and for the actual outbreak on the website.** The actual outbreak is found with all reported cases after the baseline:
  it starts when they reach the severity times their normal level and ends when they stay below it for 4 weeks in a row.
  Normal level = the one of iteration 2 (average quiet week of the last year before the monitoring; over one year, a quiet week is a week below the CDC limit of 2 % of a season's
  cases, because an average week holds 1/52). The level of the 14 lowest weeks alone is too low as a reference: for influenza 2x is then passed in early September.
  Rejected: the full CDC rule (mean plus 2 standard deviations), because its outbreak does not depend on the severity; the Moving
  Epidemic Method (depends on the variant, needs more seasons); RKI's rule (needs the share of positive sentinel samples).
- **2026-12-28: The website offers every outbreak size of iteration 2 as severity** (1.1x to 10x) and three false-alarm budgets (6 months, 1 year, 2 years) as lists, because the results are
  computed in advance. The severity applies to all three methods and to the actual outbreak.
- **2026-12-26: The alarm on the website can use the wastewater or the reported cases**, the two signals of
  iteration 2, treated in the same way (log10 of cases plus one, same baseline weeks, own noise). Both alarms are measured
  against the same outbreak week. The page opens with the wastewater.
- **2026-12-26: Outbreak status instead of the alarm week:** current outbreak = the newest reported cases are
  at or above the severity; upcoming outbreak = an alarm is going on, but the cases have not reached it since; normal situation = neither.
- **2026-12-26: The four boxes show the situation now.** They follow every setting of the sentence.
  The cases are always the last reported number; the day of the update and the level come from the chosen signal. The level is the newest value divided by the alarm threshold (above 1x = above the threshold), because
  the threshold depends on every setting; the level relative to the baseline did not react to severity, method and budget. The status depends on them too, but stays the same while the cases are far above the severity.
- **2026-12-26: The website compares the methods for the chosen virus**, below the chart: three methods on wastewater and on reported cases, each with
  the delay of the outbreaks (averaged when there are several, with the number of missed ones) and the number of false alarms. An alarm belongs to an outbreak when both share
  a week; an alarm that is over and belongs to none is false. The delay is measured from the actual outbreak, not from RKI's wave start, with several outbreaks where iteration 2 only looks at the first.
- **2026-12-28: Settings on the website:** one sentence lets visitors change the virus (flu, RSV, COVID-19; one at a time),
  the severity, the signal, the method and the false-alarm budget. Defaults are the values of iteration 2.
- **2026-12-24: Page layout:** LIVE mark and title, four key figures in one line
  (cases now, days since the newest RKI data, outbreak status, level now; no separate status line), settings sentence, wastewater
  chart (only the alarm week is always written; all other numbers appear for the week under the pointer), comparison matrix, prediction table, one box per data source with its link. The boxes and the matrix have no explanatory
  sentences (below the matrix, one line names the best combination), and the page does not explain the method; the README does. The
  imprint, in English and without links, is shown in the footer and includes the credits.
- **2026-12-28: The website holds no model of its own.** Before, it estimated the cases of the newest week with a separate straight line, which differed from the translation of iteration 2.
  Now it shows the last number published by RKI, per 100,000 people.
- **2026-12-28: One chart of all available weeks and the prediction, without a choice of dates:** wastewater (gene copies per litre, left axis) and
  reported cases per 100,000 (right axis), both on log scales with their own range, so the timing of the
  lines can be compared, not their height. The chart marks the alarm, the outbreak, the
  baseline weeks and the threshold of the chosen method in the unit of the wastewater: a level for the
  fixed threshold and the CUSUM, a multiple of the week before for the jump rule. Baseline and
  threshold are one line through the whole range.
- **2026-12-26: Predictions are shown as areas, not as lines** (step 12 of iteration 2). Wastewater and reported cases are each predicted from their own history; going through the wastewater gave larger errors for the cases.
  The page shows 26 predicted weeks, the longest prediction iteration 2 prints.
- **2026-12-24: Style and script are written into index.html**, because GitHub Pages lets browsers keep
  files for 10 minutes, and a page and a script from different builds showed nothing.
- **2026-12-24: The website rebuilds on every push** that changes the website files or
  the code of iteration 2, as well as on new data.
