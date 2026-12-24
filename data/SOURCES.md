# Data sources

All raw files come from the open-data repositories of the Robert Koch-Institut on GitHub
(wastewater: Robert Koch-Institut and Umweltbundesamt), licence CC BY 4.0. Cite the source when
showing the data.

- `download_data.py` downloads the newest version of every file listed in `shared/config.py`
  (`RAW_FILE_SOURCES`). Run it from the Code folder: `python3 data/download_data.py`.
- `raw/versions.csv` records the repository commit and date of every raw file. Any version can be
  fetched again with `https://raw.githubusercontent.com/<repository>/<commit>/<file>`.
- Raw files are never edited by hand.

## Wastewater: AMELAG

Repository: https://github.com/robert-koch-institut/Abwassersurveillance_AMELAG
(Zenodo DOI 10.5281/zenodo.25565235). Updated weekly, on Wednesdays around 13:00 German time; the
newest week ends one week before the release.

`raw/amelag/amelag_aggregierte_kurve.tsv`: national weekly curve per virus; each week ends on a
Wednesday. Columns `datum`, `n` (plants), `anteil_bev` (population share), `viruslast` (measured gene
copies per litre), `viruslast_normalisiert` (flow-normalised), `vorhersage` / `obere_schranke` /
`untere_schranke` (smoothed curve and 95% band), `typ` (virus).

- Coverage: SARS-CoV-2 from March 2022, influenza from November 2023, RSV from August 2024.
- `vorhersage` is refitted on the whole series at every release, so its past values use later data.
  The detectors use `viruslast`, never `vorhersage`.
- In summer most plants are below the quantification limit for influenza; RKI then uses half the limit,
  so the summer curve is nearly flat (noise about 0.01–0.02 on the log10 scale).
- About 60 plants (about 22% of the population) reported influenza and SARS-CoV-2 in late 2026.
- Not used: `amelag_einzelstandorte.tsv` (one row per plant and day, about 60 MB) in the same repository.

## Reported cases: IfSG notifications

Weekly notified cases under the Infection Protection Act, per state and age group. Updated weekly:
data as of Wednesday, published Thursday. Recent weeks can still rise through late reports.
Columns `Meldewoche` (ISO week), `Region`, `Region_Id` (00 = Germany), `Altersgruppe`, `Fallzahl`,
`Inzidenz`. The files start with a byte-order mark: read them with `encoding="utf-8-sig"`.

| File | Repository | First week |
|---|---|---|
| `raw/rki_cases/IfSG_Influenzafaelle.tsv` | https://github.com/robert-koch-institut/Influenzafaelle_in_Deutschland | 2020-W01 |
| `raw/rki_cases/IfSG_RSVfaelle.tsv` | https://github.com/robert-koch-institut/Respiratorische_Synzytialvirusfaelle_in_Deutschland | 2023-W31 |
| `raw/rki_cases/IfSG_COVID-19-Faelle.tsv` | https://github.com/robert-koch-institut/COVID-19-Faelle_in_Deutschland | 2020-W01 |

## People ill: GrippeWeb

Repository: https://github.com/robert-koch-institut/GrippeWeb_Daten_des_Wochenberichts (RKI page:
https://www.rki.de/DE/Themen/Forschung-und-Forschungsdaten/Sentinels-Surveillance-Panel/GrippeWeb/grippeweb-node.html).
Updated weekly on Thursday; the newest week is the previous calendar week. Used by the website only.

`raw/grippeweb/GrippeWeb_Daten_des_Wochenberichts.tsv`: columns `Meldungen` (reports that week),
`Saison`, `Erkrankung` (`ARE` = new acute respiratory illness with fever, cough or sore throat; `ILI` =
flu-like illness, fever with cough or sore throat), `Altersgruppe` (`00+` = all ages), `Region`
(`Bundesweit` = Germany), `Kalenderwoche` (ISO week), `Inzidenz` (new illnesses per 100,000 people,
weighted to the population).

- Coverage: from 2011-W22; the website uses 2020 onwards.
- Self-reported by volunteers, so not lab-confirmed and not split by virus.

## RKI flu wave start weeks (entered by hand in `shared/config.py`)

| Season | Start | Source |
|---|---|---|
| 2024/25 | week 51/2024 (first announced as week 1/2025) | https://influenza.rki.de/Wochenberichte/2024_2025/2025-20.pdf |
| 2025/26 | week 48/2025 | https://influenza.rki.de/Wochenberichte/2025_2026/2026-13.pdf |

Add each new season here and in `config.RKI_FLU_WAVE_START` once RKI has announced its start.
