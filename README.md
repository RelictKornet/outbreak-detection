# Early detection of flu waves through sequential monitoring

Seminar project in *Business Analytics and its Application in Healthcare* (WIHN0034, Technical
University of Munich, winter term 2026/27). The question: if every alarm rule is allowed the same
number of false alarms, which one detects an outbreak first, and does wastewater give an earlier,
more reliable signal than reported cases?

The project has three parts, each in its own folder:

| Part | Folder | Question | Data |
|---|---|---|---|
| Iteration 1 | `iteration_1_simulation/` | With the same false-alarm budget, how fast do a fixed threshold, a jump rule and a CUSUM detect outbreaks of different sizes? | Simulated weekly case counts |
| Iteration 2 | `iteration_2_wastewater/` | Does flu virus in wastewater lead reported cases, and does the same CUSUM raise the flu alarm earlier and more reliably on wastewater than on cases? | RKI wastewater (AMELAG) and notified cases |
| Website | `website/` | The method of iteration 2, run on the newest data every week and shown as a public flu wave monitor: https://outbreak-detector.live | RKI wastewater (AMELAG) |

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

**Iteration 2.** The same CUSUM (tuned for a doubling, ARL₀ ≥ 52 weeks, baseline = previous summer)
on the national influenza wastewater curve alarmed 2 weeks before the official start of the flu wave
in 2024/25 and in the start week in 2025/26, without false alarms in the following summers. On
reported cases it alarmed in week 40 of every season, 8 to 11 weeks before the wave, because case
counts rise all autumn, and it gave false alarms in the following summers. Current numbers:
`iteration_2_wastewater/results/wastewater_vs_cases.csv` and
`iteration_2_wastewater/figures/flu_season_alarms.pdf`. A straight line on the log scale links the
wastewater value to the reported cases per 100,000 people of the same week (R² 0.83 flu, 0.86 RSV,
0.88 SARS-CoV-2, weeks since 2023-W40); it estimates this week's reported cases before the case
numbers are complete (`iteration_2_wastewater/results/cases_from_wastewater.csv`), and, put on the
wastewater prediction, the reported cases until 31 December (`results/cases_prediction.csv`).
Unreported cases are not included.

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
  proxy_lead_lag.py           lag correlations wastewater vs cases (flu, RSV, SARS-CoV-2)
  wastewater_vs_cases.py      alarms per season on wastewater and on cases
  cases_from_wastewater.py    reported cases per 100,000 estimated from wastewater
  results/                    CSV files written by the three scripts
  figures/                    figure written by wastewater_vs_cases.py
website/
  build_site.py               writes website/public/: the page, its settings bar and the weekly data
  monitor.js                  runs the method in the browser with the visitor's settings
  template.html, style.css    page frame and style
  sections/                   one file per page section (chart, track record, sources, method)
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

Python 3.12 with numpy, pandas, scipy, matplotlib and pytest. Run everything from this folder:

```
python3 -m pip install numpy pandas scipy matplotlib pytest
python3 data/download_data.py                       # newest RKI data
python3 -m pytest                                   # tests
python3 iteration_1_simulation/fair_comparison_demo.py
python3 iteration_2_wastewater/proxy_lead_lag.py
python3 iteration_2_wastewater/wastewater_vs_cases.py
python3 iteration_2_wastewater/cases_from_wastewater.py
python3 website/build_site.py                       # then open website/public/index.html
```

## Website

https://outbreak-detector.live shows four key figures (reported cases now, estimated from wastewater;
website update; wave alarm; virus level now) and two January-to-December charts as tabs, virus in
wastewater and reported cases, with one line per year and a prediction to 31 December each. A settings bar at the
top lets visitors tick the viruses (flu, RSV, SARS-CoV-2, alone or combined), the false-alarm budget, the size of rise the detector is tuned for, the summer baseline
weeks and the weeks of the trend; the page opens with the settings evaluated in iteration 2.

The method runs in the browser (`website/monitor.js`), as a line-by-line mirror of
`shared/season_monitor.py`; `tests/test_website_monitor.py` checks that both give the same alarms and
predictions. The prediction to 31 December averages, on the log scale, the trend of the last weeks and
the change earlier years showed over the same calendar weeks. It is a rough guide, not a forecast.

Defaults and choices of the settings bar, and which sections are shown or folded, are set in
`shared/config.py`, part 5. To look at the website locally: `python3 website/build_site.py`, then open
`website/public/index.html`.

## Weekly update

RKI publishes the wastewater data every Wednesday around noon and the notified cases on Thursday. The workflow
in `.github/workflows/update.yml` checks every hour on Wednesdays, on Thursday mornings and once every
morning. When RKI has
published new data, it downloads them, runs the tests, reruns iteration 2, rebuilds the website and
commits the result, so this repository always holds the newest data, results and website.

## Data and licence

Data: Robert Koch-Institut and Umweltbundesamt (wastewater surveillance AMELAG) and Robert
Koch-Institut (notified cases under the Infection Protection Act), licence
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Details in `data/SOURCES.md`.

The website is an independent research project, not an official warning of any authority, and not
medical advice.
