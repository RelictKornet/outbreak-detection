# Early detection of flu waves through sequential monitoring

Seminar project in *Business Analytics and its Application in Healthcare* (WIHN0034, Technical
University of Munich, winter term 2026/27). The question: if every alarm rule is allowed the same
number of false alarms, which one detects an outbreak first, and does wastewater give an earlier,
more reliable signal than reported cases?

The project has three parts, each in its own folder:

| Part | Folder | Question | Data |
|---|---|---|---|
| Iteration 1 | `iteration_1_simulation/` | With the same false-alarm budget, how fast do a fixed threshold, a jump rule and a CUSUM detect outbreaks of different sizes? | Simulated weekly case counts |
| Iteration 2 | `iteration_2_wastewater/` | Which detector on which signal (wastewater or reported cases) finds a flu wave best, first in a simulation, then on real data? | RKI wastewater (AMELAG) and notified cases |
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

**Iteration 2.** The same steps as in iteration 1 for two real signals, influenza virus in wastewater and
reported influenza cases. The normal level comes from 14 quiet weeks (2024-W22 to W35), and monitoring
starts in the week after. All values are "rises": how far a week lies above the normal level on the log10
scale. A simulated outbreak grows 1.4x per week until it reaches its size. Mean delay in weeks, 2,000
simulated outbreaks per size (52 = never found within a year):

| Outbreak size | Wastewater: fixed | jump | CUSUM | Cases: fixed | jump | CUSUM |
|---|---|---|---|---|---|---|
| 1.1x | 52.0 | 52.0 | 52.0 | 33.4 | 31.0 | 33.4 |
| 1.2x | 52.0 | 52.0 | 52.0 | 10.7 | 28.2 | 10.7 |
| 1.3x | 50.1 | 51.2 | 50.1 | 3.0 | 23.4 | 3.0 |
| 1.5x | 0.7 | 31.5 | 0.7 | 0.8 | 16.2 | 0.8 |
| 2x | 0.6 | 15.2 | 0.6 | 0.6 | 6.5 | 0.6 |
| 3x | 0.6 | 6.9 | 0.6 | 0.5 | 2.5 | 0.5 |
| 10x (flu wave) | 0.6 | 1.3 | 0.6 | 0.5 | 0.8 | 0.5 |

Runs with a false alarm before the outbreak are left out, as in iteration 1: none on wastewater, 2 to 3 %
on cases with the fixed threshold and the CUSUM, 21 to 25 % on cases with the jump rule.

Real data (one outbreak, official start by RKI: 2024-W51; negative = alarm before it):

| Method | Wastewater delay | Cases delay |
|---|---|---|
| Fixed threshold | -2 | -11 |
| Jump rule | 0 | -10 |
| CUSUM | -2 | -11 |

All detectors look for the same outbreak severity, a doubling of the normal level (`OUTBREAK_SEVERITY`), so
none reacts to a rise below half of it on the log scale (1.41x). The noise of both signals is so small that
this border, not the false-alarm budget, sets the threshold of the fixed threshold and the CUSUM. Two
consequences: both give the same alarms, and outbreaks smaller than 1.41x are ignored on purpose; the
noisier cases cross the border by chance now and then, which is why they still "find" some of them.
The choice of the signal matters more than the choice of the detector. Real alarms come earlier than
simulated ones, because real signals already rise slowly in autumn, before the official start. One real
outbreak is too little for a firm conclusion. Detecting when an outbreak is over is future work.

## Repository layout

```
iteration_1_simulation/
  fair_comparison_demo.py     three detectors on simulated case counts, everything in one file
iteration_2_wastewater/
  wastewater_vs_cases.py      the same steps on wastewater and reported cases, everything in one file
  results/                    the results as CSV files (simulation and real data)
website/
  site_data.py                runs the functions of iteration 2 for every setting a visitor can choose
  prediction.py               prediction of the next weeks with its uncertainty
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
.github/workflows/update.yml  weekly update: download, rerun iteration 2, test, rebuild the website
DECISIONS.md                  the decisions behind the method, with dates
```

## How to run

Python 3.12 with numpy, pandas, scipy and pytest. Run everything from this folder:

```
python3 -m pip install numpy pandas scipy pytest
python3 data/download_data.py                       # newest RKI data
python3 -m pytest                                   # tests
python3 iteration_1_simulation/fair_comparison_demo.py
python3 iteration_2_wastewater/wastewater_vs_cases.py
python3 website/build_site.py                       # about 20 seconds, then open website/public/index.html
```

## Website

The website is built from the code of iteration 2. `website/site_data.py` imports its settings, detectors,
calibration and data loading, and runs them for every setting a visitor can choose. `website/monitor.js`
only displays the results. To change the website, change `iteration_2_wastewater/wastewater_vs_cases.py`,
run `python3 website/build_site.py` and open `website/public/index.html`; a push publishes it.

https://outbreak-detector.live shows:

- **Four key figures** for the newest data: reported cases (estimated from wastewater, or the last reported
  number when the alarm uses the cases), age of the data, outbreak status, and the newest value as a multiple
  of the alarm threshold.
- **Settings** in one sentence: virus (flu, RSV, COVID-19), date range, outbreak severity (1.5x, 2x, 3x), signal,
  detector and false-alarm budget (6 months, 1 year, 2 years). The page opens with the settings of iteration 2.
  The date range only selects what is shown; it never changes an alarm.
- **Chart** with wastewater, reported cases, alarm threshold, alarms, outbreaks, baseline and prediction.
- **Comparison** of all detectors on both signals: average delay and false alarms in the date range.
- **Prediction** of the coming weeks as a table, and the data sources.

Four things exist only on the website, because iteration 2 looks at one outbreak of one virus:

- RSV and COVID-19 have their own 14 baseline weeks (2025-W27 and 2025-W15).
- After an alarm the detector starts again once the signal was back to normal for four weeks.
- The actual outbreaks are found in the reported cases after the baseline: they reach the severity times their
  normal level (the mean of all weeks with at most the average number of cases).
- The estimate of reported cases (a straight line on the log scale; unreported cases are not included) and the
  prediction (`website/prediction.py`). The prediction starts with the trend of the last weeks and moves to the
  usual level of the calendar week. Its width is how wrong it was in the past: about 80 % of the past values lay
  inside. It is a rough guide, not a forecast.

## Weekly update

RKI publishes the wastewater data every Wednesday around noon and the notified cases on Thursday. The workflow
in `.github/workflows/update.yml` checks ten times on Wednesdays, ten times on Thursdays and
once every morning. When RKI has published new data of either kind, it downloads them, reruns iteration 2, runs the tests, rebuilds the website and
commits the result, so this repository always holds the newest data, results and website.

## Data and licence

Data: Robert Koch-Institut and Umweltbundesamt (wastewater surveillance AMELAG) and Robert
Koch-Institut (notified cases under the Infection Protection Act), licence
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Details in `data/SOURCES.md`.

The website is an independent research project, not an official warning of any authority, and not
medical advice.
