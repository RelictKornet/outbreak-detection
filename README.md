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
| Website | `website/` | The method of iteration 2, run on the newest data every week and shown as a public flu wave monitor, where visitors can switch between the three detectors: https://outbreak-detector.live | RKI wastewater (AMELAG) and notified cases |

## Results so far

**Iteration 1.** Every detector gets the smallest threshold with an average run length to a false
alarm (ARL₀) of at least 52 weeks. The CUSUM detects small outbreaks clearly faster (mean delay in
weeks ± standard error, 2,000 simulated outbreaks per size):

| Outbreak size | Fixed threshold | Jump rule | CUSUM |
|---|---|---|---|
| 1.1x | 30.1 ± 0.8 | 45.9 ± 1.2 | 24.7 ± 0.6 |
| 1.2x | 14.8 ± 0.4 | 35.8 ± 1.0 | 11.7 ± 0.3 |
| 1.3x | 8.1 ± 0.2 | 29.0 ± 0.8 | 6.2 ± 0.2 |
| 1.5x | 2.95 ± 0.09 | 18.2 ± 0.6 | 2.24 ± 0.06 |
| 2x | 0.42 ± 0.02 | 6.4 ± 0.3 | 0.35 ± 0.02 |

Thresholds act in steps, so the reached ARL₀ differs slightly (fixed threshold 65.9, jump rule 57.9,
CUSUM 59.9 weeks).

**Iteration 2.** Three detectors on two signals, each with ARL₀ ≥ 52 weeks and the summer before the
season as the normal level. The search for the wave starts in the week after that baseline. One function fills the same matrix twice. Season columns: weeks from the
wave start to the alarm (negative = before it). False alarms: share of following summers with an alarm.

Matrix 1, simulation (median of 2,000 simulated seasons with the noise and wave start of the real one):

| Method | Wastewater 2024/25 | Wastewater 2025/26 | False alarms | Cases 2024/25 | Cases 2025/26 | False alarms |
|---|---|---|---|---|---|---|
| Fixed threshold | +1 | +1 | 0 % | +1 | 0 | 13 % |
| Jump rule | +1 | +1 | 0 % | 0 | +1 | 22 % |
| CUSUM | +1 | +1 | 0 % | +1 | 0 | 13 % |

Matrix 2, real data (one season per column, wave start = RKI's official start):

| Method | Wastewater 2024/25 | Wastewater 2025/26 | False alarms | Cases 2024/25 | Cases 2025/26 | False alarms |
|---|---|---|---|---|---|---|
| Fixed threshold | -2 | 0 | 0 % | -11 | -9 | 100 % |
| Jump rule | 0 | 0 | 0 % | -10 | -7 | 0 % |
| CUSUM | -2 | 0 | 0 % | -11 | -9 | 100 % |

All three detectors look for the same outbreak severity, a doubling of the normal level (`OUTBREAK_SEVERITY` in
`shared/config.py`), so none reacts to a rise below half of it on the log scale (1.41x). The noise of the wastewater is so
small that this border, not the false-alarm budget, sets the threshold. The fixed threshold and the CUSUM then give
the same alarms, and no detector on wastewater gives a false alarm. The choice of the signal matters more than
the choice of the detector. Real alarms come earlier than simulated ones, because real signals
already rise slowly in autumn, before the official wave start; the simulated wave starts exactly there.
Two real seasons are too few for a firm conclusion. Current numbers: `iteration_2_wastewater/results/`.

The website also estimates reported cases per 100,000 people from wastewater, with a straight line on
the log scale (`shared/case_estimate.py`). Unreported cases are not included.

## Repository layout

```
shared/                       code used by all parts
  config.py                   every fixed number and file path, with its source
  detectors.py                fixed threshold, jump rule, Poisson CUSUM, normal CUSUM
  calibration.py              ARL0 estimate and the one shared threshold search (bisection)
  simulation.py               simulated outbreak-free and outbreak series
  rki_data.py                 loading the RKI files, week labels, publication days
  case_estimate.py            reported cases estimated from wastewater (straight line on log scale)
  season_monitor.py           the method of iteration 2: baseline, calibration, one season
iteration_1_simulation/
  fair_comparison_demo.py     prints the delay table above
iteration_2_wastewater/
  wastewater_vs_cases.py      three detectors on two signals: simulation matrix, then real-data matrix
  results/                    the two matrices as CSV files
website/
  build_site.py               writes website/public/: the page, its settings sentence and the weekly data
  monitor.js                  runs the method in the browser with the visitor's settings
  template.html, style.css    page frame and style
  sections/                   one file per page section (chart, comparison, sources)
  tum-logo.svg                logo in the header
  public/                     the built website (generated, not edited by hand)
data/
  download_data.py            downloads the newest RKI files
  SOURCES.md                  where the data come from
  raw/                        the RKI files and versions.csv (commit of each file)
tests/                        known-answer tests; website and Python give the same results
.github/workflows/update.yml  weekly update: download, test, rerun iteration 2, rebuild the website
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
python3 website/build_site.py                       # then open website/public/index.html
```

## Website

https://outbreak-detector.live shows four key figures (reported cases now, estimated from wastewater;
days since the newest RKI data; outbreak status: normal situation, upcoming outbreak or current outbreak; level now) and one chart of the chosen year: virus in wastewater on the
left axis, reported cases on the right axis, the alarm threshold, the alarm, the outbreak and
a prediction to 31 December. One sentence at the top holds the settings: the viruses (flu, RSV,
SARS-CoV-2, alone or combined), the year, the signal of the alarm (wastewater or reported cases), the detector,
the outbreak severity (the multiple of the normal level that counts as an outbreak), the false-alarm budget and the weeks of the trend. The alarm knows only the past; the
actual outbreak is found afterwards in the reported cases with all available data. Both depend on the severity. The page opens with the settings
evaluated in iteration 2.

The method runs in the browser (`website/monitor.js`), as a line-by-line mirror of
`shared/season_monitor.py`; `tests/test_website_monitor.py` checks that both give the same alarms and
predictions. The prediction to 31 December averages, on the log scale, the trend of the last weeks and
the change earlier years showed over the same calendar weeks. It is a rough guide, not a forecast.

Defaults and choices of the settings, and which sections are shown or folded, are set in
`shared/config.py`, part 5. To look at the website locally: `python3 website/build_site.py`, then open
`website/public/index.html`.

## Weekly update

RKI publishes the wastewater data every Wednesday around noon and the notified cases on Thursday. The workflow
in `.github/workflows/update.yml` checks ten times on Wednesdays, ten times on Thursdays and
once every morning. When RKI has published new data of either kind, it downloads them, runs the tests, reruns iteration 2, rebuilds the website and
commits the result, so this repository always holds the newest data, results and website.

## Data and licence

Data: Robert Koch-Institut and Umweltbundesamt (wastewater surveillance AMELAG) and Robert
Koch-Institut (notified cases under the Infection Protection Act), licence
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Details in `data/SOURCES.md`.

The website is an independent research project, not an official warning of any authority, and not
medical advice.
