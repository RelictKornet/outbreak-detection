# Early detection of flu waves through sequential monitoring

Seminar project in *Business Analytics and its Application in Healthcare* (WIHN0034, Technical
University of Munich, winter term 2026/27). The question: if every alarm rule is allowed the same
number of false alarms, which one detects an outbreak first, and does wastewater give an earlier,
more reliable signal than reported cases?

The project has three parts, each in its own folder:

| Part | Folder | Question | Data |
|---|---|---|---|
| Iteration 1 | `iteration_1_simulation/` | With the same false-alarm budget, how fast do a fixed threshold, a jump rule and a CUSUM detect outbreaks of different sizes? | Simulated weekly case counts |
| Iteration 2 | `iteration_2_prediction/` | Which detector on which signal (wastewater or reported cases) detects a real outbreak best, and how do both signals go on in the coming weeks? | RKI wastewater (AMELAG) and notified cases |
| Website | `website/` | The code of iteration 2, run on the newest data every week and shown as a public monitor, where visitors can switch between the three detectors: https://outbreak-detector.live | RKI wastewater (AMELAG) and notified cases |

## Results so far

**Iteration 1.** Every detector gets the smallest threshold with an average run length to a false
alarm (ARL₀) of at least 52 weeks. Mean delay in weeks, 2,000 simulated outbreaks per size:

| Outbreak size | Fixed threshold | Jump rule | CUSUM |
|---|---|---|---|
| 1.5x | 2.89 | 19.27 | 2.25 |
| 2x | 0.43 | 6.20 | 0.37 |
| 3x | 0.01 | 0.23 | 0.01 |

Thresholds act in steps, so the reached ARL₀ differs slightly (fixed threshold 65.9, jump rule 57.9,
CUSUM 59.9 weeks).

**Iteration 2.** The same steps for two real signals, virus in wastewater and reported cases, and for every virus that has both
(influenza, RSV, COVID-19). Three steps are new:

1. **Start of the monitoring:** the code searches the 14 weeks in a row with the lowest wastewater average. They give the noise of
   each signal, and monitoring starts in the week after.
2. **Relationship of the signals:** the year before the monitoring gives the correlation of wastewater and reported cases on the log10
   scale (influenza 0.91, RSV 0.94, COVID-19 0.93). The regression line (slope = correlation x spread of the cases / spread of the wastewater)
   translates the wastewater into expected cases, so an outbreak of 2x means the same in both signals.
3. **One normal level for alarm and outbreak:** the average of the quiet weeks of this year (weeks with at most the yearly average).
   Alarms are measured from it, and the real outbreak starts when the reported cases reach twice this level.

All values are "rises": how far a week lies above the normal level on the log10 scale. Everything else
is as in iteration 1, also the simulated outbreaks. Mean delay in weeks, 2,000 simulated outbreaks per size (300 = never found),
data up to 2026-W51:

| Virus | Signal | Method | 1.1x | 1.3x | 1.5x | 2x | 3x | Real outbreak |
|---|---|---|---|---|---|---|---|---|
| Influenza | Wastewater | Fixed threshold | 54.9 | 3.1 | 0.5 | 0.0 | 0.0 | +1 |
|  |  | Jump rule | 52.7 | 39.7 | 23.0 | 0.9 | 0.0 | +0 |
|  |  | CUSUM | 54.9 | 3.1 | 0.5 | 0.0 | 0.0 | +1 |
|  | Reported cases | Fixed threshold | 15.5 | 2.8 | 0.9 | 0.0 | 0.0 | -2 |
|  |  | Jump rule | 52.2 | 46.2 | 39.3 | 13.4 | 0.7 | +3 |
|  |  | CUSUM | 15.4 | 2.8 | 0.9 | 0.0 | 0.0 | -2 |
| RSV | Wastewater | Fixed threshold | 299.9 | 13.6 | 0.2 | 0.0 | 0.0 | -1 |
|  |  | Jump rule | 299.6 | 259.5 | 72.7 | 0.0 | 0.0 | -4 |
|  |  | CUSUM | 299.9 | 13.6 | 0.2 | 0.0 | 0.0 | -1 |
|  | Reported cases | Fixed threshold | 26.3 | 8.9 | 4.0 | 0.9 | 0.1 | +0 |
|  |  | Jump rule | 53.1 | 50.5 | 48.4 | 38.7 | 19.9 | no alarm |
|  |  | CUSUM | 24.0 | 6.8 | 3.1 | 0.7 | 0.1 | +0 |
| COVID-19 | Wastewater | Fixed threshold | 14.5 | 2.2 | 0.6 | 0.0 | 0.0 | -7 |
|  |  | Jump rule | 52.4 | 45.4 | 36.4 | 9.0 | 0.1 | -9 |
|  |  | CUSUM | 14.5 | 2.2 | 0.6 | 0.0 | 0.0 | -7 |
|  | Reported cases | Fixed threshold | 216.5 | 4.8 | 0.4 | 0.0 | 0.0 | -1 |
|  |  | Jump rule | 197.4 | 154.6 | 70.5 | 0.3 | 0.0 | -13 |
|  |  | CUSUM | 216.5 | 4.8 | 0.4 | 0.0 | 0.0 | -1 |

The notebook ends with a summary matrix that compares three indicators on the real outbreaks, in this order (the next one only decides
when the one before is equal):

1. **Accuracy:** share of right alarms. An alarm is false when 4 quiet weeks in a row lie between it and the outbreak.
2. **Delay:** weeks between alarm and outbreak start, before or after it (closer to 0 is better).
3. **Date of the alarm:** weeks from the outbreak start, negative = before it (earlier is better).

| Method | Signal | Right alarms | Weeks from start | Alarm date | Simulated delay |
|---|---|---|---|---|---|
| CUSUM | Reported cases | 100 % | 1.0 | -1.0 | 15.4 |
| Fixed threshold | Reported cases | 100 % | 1.0 | -1.0 | 15.8 |
| CUSUM | Wastewater | 100 % | 3.0 | -2.3 | 30.3 |
| Fixed threshold | Wastewater | 100 % | 3.0 | -2.3 | 30.3 |
| Jump rule | Wastewater | 100 % | 4.3 | -4.3 | 61.1 |
| Jump rule | Reported cases | 33 % | 3.0 | +3.0 | 51.0 |

The best combination is the CUSUM on reported cases. The fixed threshold is equal in all three indicators, so the simulated delay
(average over all sizes and viruses) decides. If the earliest alarm counted more than the closest one, the jump rule on wastewater
would win.

The simulation compares the noise of the signals, not their timing: both get the same outbreak in the same week, so a lead of the
wastewater cannot show there. The last column shows the timing in the real data. With the
CUSUM, the wastewater alarm comes one week before the alarm of the cases for RSV and six weeks before it for COVID-19, but three weeks
after it for influenza. The translation is rough: after the monitoring started, the expected cases were typically wrong by a
factor of 1.9 (influenza), 1.6 (RSV) and 2.5 (COVID-19).

Runs with a false alarm before the outbreak are left out, as in iteration 1. All detectors are tuned for
a doubling (`OUTBREAK_FACTOR`): the CUSUM subtracts half of it on the log scale (1.41x), its usual reference value, and the thresholds
of the other two start there. When the noise is small, this alone keeps the false-alarm budget, so the fixed threshold and the CUSUM
give the same alarms. When the noise is large, as in the RSV cases, the CUSUM finds small outbreaks earlier. One real outbreak per virus
is too little for a firm conclusion, and an alarm many weeks before the start can also be a false alarm. The lowest weeks move when
a later summer is lower, so the evaluated outbreak changes with new data.

The second part of iteration 2 is the **prediction** of both signals after the newest data (the wastewater in
expected cases; the chart on the website shows and predicts the measured wastewater):

> prediction = same week of last year + today's difference from last year x 0.9 for every week ahead (on the log10 scale)

This is the seasonal time series model SARIMA(1,0,0)(0,1,0) with 52 weeks, a seasonal naive forecast whose difference from last
year fades. The low and the high value are the quantiles of the errors the same prediction made in the past (empirical
prediction interval), so about 80 % of the past values lie between them. Typical past error as a factor (1 = perfect, 2 = twice too
high or too low), next to the simple guess that nothing changes:

| Virus | Weeks ahead | Wastewater: prediction | no change | Cases: prediction | no change |
|---|---|---|---|---|---|
| Influenza | 1 | 1.23 | 1.21 | 1.24 | 1.27 |
|  | 4 | 1.41 | 1.43 | 1.58 | 2.46 |
|  | 8 | 1.43 | 2.17 | 1.77 | 6.10 |
|  | 26 | 1.46 | 12.21 | 1.87 | 45.22 |
| RSV | 1 | 1.17 | 1.19 | 1.17 | 1.35 |
|  | 4 | 1.32 | 1.66 | 1.22 | 2.59 |
|  | 8 | 1.23 | 3.09 | 1.23 | 6.88 |
|  | 26 | 1.17 | 9.97 | 1.78 | 30.40 |
| COVID-19 | 1 | 1.22 | 1.15 | 1.22 | 1.18 |
|  | 4 | 1.51 | 1.46 | 1.83 | 1.85 |
|  | 8 | 1.71 | 1.99 | 2.48 | 2.89 |
|  | 26 | 1.93 | 3.78 | 3.09 | 8.07 |

The prediction is clearly better from two months ahead on. For the next four weeks it is hardly better than "no change" on influenza
wastewater, and not better for COVID-19, which has no fixed season.

Literature: Hyndman and Athanasopoulos, *Forecasting: Principles and Practice* (seasonal naive method, seasonal ARIMA models);
Lee and Scholtes (2014), *Empirical prediction intervals revisited*, International Journal of Forecasting 30(2), 217-234; the
"no change" guess is the median of the baseline model of the CDC's FluSight forecasting challenge.

## Repository layout

```
iteration_1_simulation/
  fair_comparison_demo.py     three detectors on simulated case counts, everything in one file
iteration_2_prediction/
  detection_and_prediction.ipynb  notebook with every step on real data and the prediction, everything in one file
website/
  load_notebook.py            reads the settings and functions of iteration 2 from the notebook
  site_data.py                runs the functions of iteration 2 for every setting a visitor can choose
  build_site.py               writes website/public/: the page, its settings sentence and the results
  monitor.js                  displays the result of the chosen settings, computes no alarm itself
  template.html, style.css    page frame and style
  sections/                   one file per page section (chart, comparison, prediction, sources)
  tum-logo.svg                logo in the header
  public/                     the built website (generated, not edited by hand)
data/
  download_data.py            downloads the newest RKI files
  SOURCES.md                  where the data come from
  raw/                        the RKI files and versions.csv (commit of each file)
tests/                        known-answer tests; the website gives the same alarms as iteration 2
.github/workflows/update.yml  weekly update: download, test, rebuild the website
DECISIONS.md                  the decisions behind the method, with dates
```

## How to run

Python 3.12 with numpy, pandas, scipy and pytest, and ipykernel for the notebook. Run everything from this folder:

```
python3 -m pip install numpy pandas scipy pytest ipykernel
python3 data/download_data.py                       # newest RKI data
python3 -m pytest                                   # tests
python3 iteration_1_simulation/fair_comparison_demo.py
python3 website/build_site.py                       # about one minute, then open website/public/index.html
```

Iteration 2 is a notebook: open `iteration_2_prediction/detection_and_prediction.ipynb` in VS Code (with the Jupyter extension) and run one cell after
the other with Shift+Enter. Every cell prints what just happened. The outputs of the last run are saved in the file.

## Website

The website is built from the code of iteration 2. `website/load_notebook.py` reads its settings, detectors,
calibration, data loading and prediction from the notebook, and `website/site_data.py` runs them for every setting a visitor can choose. `website/monitor.js`
only displays the results. To change the website, change and save the notebook,
run `python3 website/build_site.py` and open `website/public/index.html`; a push publishes it.

https://outbreak-detector.live shows:

- **Four key figures** for the newest data: reported cases (last number published by RKI), age of the data, outbreak status, and the newest value as a multiple
  of the alarm threshold.
- **Settings** in one sentence: virus (flu, RSV, COVID-19), outbreak severity (1.1x to 10x), signal,
  detector and false-alarm budget (6 months, 1 year, 2 years). The page opens with the settings of iteration 2.
- **Chart** of all available weeks with wastewater, reported cases, alarm threshold, alarms, outbreaks, baseline and prediction.
- **Comparison** of all detectors on both signals: alarm date, delay and false alarms, and the best combination.
- **Prediction** of the coming weeks as a table, and the data sources.

Two things exist only on the website, because iteration 2 looks at the first alarm only:

- After an alarm the detector starts again once the signal was back to normal for four weeks.
- An outbreak ends when the reported cases stay below its limit for four weeks.

The prediction on the website is the one of iteration 2, shown as a range: about 80 % of the past values lay inside. It is
a rough guide, not an official forecast.

## Weekly update

RKI publishes the wastewater data every Wednesday around noon and the notified cases on Thursday. The workflow
in `.github/workflows/update.yml` checks ten times on Wednesdays, ten times on Thursdays and
once every morning. When RKI has published new data of either kind, it downloads them, runs the tests, rebuilds the website and
commits the result, so this repository always holds the newest data and website.

## Data and licence

Data: Robert Koch-Institut and Umweltbundesamt (wastewater surveillance AMELAG) and Robert
Koch-Institut (notified cases under the Infection Protection Act), licence
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Details in `data/SOURCES.md`.

The website is an independent research project, not an official warning of any authority, and not
medical advice.
