# =============================================================================
# Website: building the outbreak detector
# -----------------------------------------------------------------------------
# What this script does:
#   Writes the website to website/public/: the page with its one-line settings
#   bar, and inside it the weekly wastewater data of every virus and the settings
#   of shared/config.py. In the browser, website/monitor.js runs the method
#   of iteration 2 (shared/season_monitor.py) on these data with the settings the
#   visitor chooses; it opens with the defaults from shared/config.py.
#
# Agenda:
#   1. Settings and shared code
#   2. Collecting the data for the page
#   3. Writing the settings bar
#   4. Writing the page
#   5. Running the build
#
# How to run (from the Code folder):
#   Click the run button in VS Code, or type: python3 website/build_site.py
#   Then open website/public/index.html in a browser.
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings and shared code
# -----------------------------------------------------------------------------

# Import datetime to write the day of the website update.
from datetime import datetime, timezone
# Import json to write the data into the page.
import json
# Import shutil to copy the files that need no changes.
import shutil
# Import sys to tell Python where the shared code files are.
import sys
# Import Path to find the Code folder and to create folders.
from pathlib import Path

# Add the Code folder (one level above website/) to the places Python looks for code files.
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Import the settings file with every fixed number.
from shared import config
# Import the estimate of reported cases from wastewater.
from shared.case_estimate import estimate_cases_per_100k, fit_cases_from_wastewater, join_wastewater_and_cases, predict_cases_rest_of_year
# Import the detectors of iteration 2, which are the methods a visitor can choose.
from shared.detectors import SEASON_DETECTORS
# Import the functions that load the wastewater curve and the reported cases.
from shared.rki_data import load_cases_weekly, load_wastewater_weekly

# List the files copied unchanged into the website folder (style.css and monitor.js are written into the page itself).
FILES_TO_COPY = ["tum-logo.svg"]


# -----------------------------------------------------------------------------
# 2. Collecting the data for the page
# -----------------------------------------------------------------------------

# Define a function that turns the weekly wastewater table of one virus into plain lists.
def weekly_rows(virus):
    """Take an AMELAG virus type; return a list of [week label, week end, published, value], oldest week first."""
    # Load the national weekly curve of this virus.
    table = load_wastewater_weekly(virus)
    # Start an empty list for the rows.
    rows = []
    # Go through the weeks.
    for index in range(len(table)):
        # Take one week.
        row = table.iloc[index]
        # Keep its label, its end day, its publication day and its measured value.
        rows.append([row["week_label"], str(row["week_end"]), str(row["published"]), float(row["value"])])
    # Return the rows.
    return rows


# Define a function that turns the reported cases per 100,000 people of one virus into plain lists.
def case_rows(virus, first_label):
    """Take a wastewater virus type and the first week label; return a list of [week label, Sunday of the week, reported cases per 100,000 people], oldest week first."""
    # Load the reported cases per 100,000 people of this virus.
    table = load_cases_weekly(config.CASE_FILE_OF_VIRUS[virus], "Inzidenz")
    # Keep the weeks from the first week on.
    table = table[table["week_label"] >= first_label]
    # Start an empty list for the rows.
    rows = []
    # Go through the weeks.
    for index in range(len(table)):
        # Take one week.
        row = table.iloc[index]
        # Keep its label, its Sunday and its value.
        rows.append([row["week_label"], str(row["week_end"]), float(row["value"])])
    # Return the rows.
    return rows


# Define a function that collects the data and settings the browser needs.
def website_data():
    """Return a dict with the defaults, the fixed values of the method, and the weekly data and estimated reported cases of every virus."""
    # Start with the default of every setting, taken from iteration 2.
    defaults = {"virus": config.CASE_STUDY_VIRUS, "method": config.WEBSITE_DEFAULT_METHOD, "arl0_weeks": config.ARL0_TARGET_WEEKS, "outbreak_factor": config.CUSUM_OUTBREAK_FACTOR, "baseline_first_week": config.BASELINE_FIRST_WEEK, "baseline_last_week": config.BASELINE_LAST_WEEK, "trend_weeks_used": config.WEBSITE_TREND_WEEKS_USED}
    # Store the fixed values of the method that the visitor does not change.
    fixed = {"season_first_week": config.SEASON_FIRST_WEEK, "min_baseline_weeks": config.WEBSITE_MIN_BASELINE_WEEKS, "random_seed": config.RANDOM_SEED, "n_calibration_series": config.N_CALIBRATION_SERIES, "calibration_series_weeks": config.CALIBRATION_SERIES_WEEKS, "n_bisection_steps": config.N_BISECTION_STEPS, "max_cusum_threshold": config.MAX_CUSUM_THRESHOLD, "days_between_releases": config.DAYS_BETWEEN_RELEASES, "case_fit_first_week": config.CASE_FIT_FIRST_WEEK}
    # Start an empty dict for the viruses.
    viruses = {}
    # Go through the viruses a visitor can choose.
    for virus, short_name in config.WEBSITE_VIRUSES:
        # Fit reported cases to wastewater for this virus.
        fit = fit_cases_from_wastewater(join_wastewater_and_cases(virus))
        # Collect the weekly data.
        weeks = weekly_rows(virus)
        # Estimate the reported cases per 100,000 people of the newest wastewater week.
        cases_per_100k = round(float(estimate_cases_per_100k(fit, weeks[-1][3])), 4)
        # Start an empty dict for the predicted reported cases, one list for each choice of trend weeks.
        cases_prediction = {}
        # Go through the choices of trend weeks in the settings bar.
        for weeks_used in config.WEBSITE_TREND_WEEKS_USED_CHOICES:
            # Predict the reported cases until 31 December from the wastewater prediction.
            predicted = predict_cases_rest_of_year(load_wastewater_weekly(virus), fit, weeks_used)
            # Start an empty list for the rows of this choice.
            cases_prediction[str(weeks_used)] = []
            # Go through the predicted weeks.
            for label, sunday, value in predicted:
                # Keep the week as plain values, rounded to 4 decimals.
                cases_prediction[str(weeks_used)].append([label, str(sunday), round(float(value), 4)])
        # Store the reported cases from the first calendar year of this virus's wastewater data on.
        cases = case_rows(virus, weeks[0][1][:4] + "-W01")
        # Find the day on which the newest reported cases were published.
        cases_published = str(load_cases_weekly(config.CASE_FILE_OF_VIRUS[virus])["published"].iloc[-1])
        # Store the short name, the weekly data, the estimate, the reported cases, their publication day and their prediction.
        viruses[virus] = {"short_name": short_name, "weeks": weeks, "cases_per_100k": cases_per_100k, "cases": cases, "cases_published": cases_published, "cases_prediction": cases_prediction, "official_wave_start": {}}
    # Store RKI's official flu wave starts, which exist for influenza only.
    for season_year, week_label in config.RKI_FLU_WAVE_START.items():
        # Store one season.
        viruses[config.CASE_STUDY_VIRUS]["official_wave_start"][str(season_year)] = week_label
    # Return everything in one dict.
    return {"defaults": defaults, "fixed": fixed, "viruses": viruses}


# -----------------------------------------------------------------------------
# 3. Writing the settings bar
# -----------------------------------------------------------------------------

# Define a function that writes one drop-down list of choices with the default selected.
def choice_list(name, choices, default, labels):
    """Take the setting name, its choices (numbers or texts), its default and the text shown for each choice; return the HTML of a <select>."""
    # Make sure the default is one of the choices, so the page opens with the evaluated method.
    if default not in choices:
        # Stop with a clear message.
        raise ValueError(f"Default {default} of {name} is not among its choices {choices}")
    # Start an empty list for the options.
    options = []
    # Go through the choices.
    for index in range(len(choices)):
        # Write the choice as text, a whole number without ".0" as the browser does.
        value = str(choices[index]).removesuffix(".0")
        # Mark the default as selected.
        if choices[index] == default:
            # Add the selected option.
            options.append(f'<option value="{value}" selected>{labels[index]}</option>')
        # Leave every other choice unmarked.
        else:
            # Add the option.
            options.append(f'<option value="{value}">{labels[index]}</option>')
    # Return the drop-down list.
    return f'<select name="{name}">' + "".join(options) + "</select>"


# Define a function that writes the one-line settings bar.
def settings_bar():
    """Return the HTML of the settings bar, built from the choices and defaults in shared/config.py."""
    # Start an empty list for the factor labels such as "2×" or "1.25×".
    factor_labels = []
    # Go through the factors.
    for factor in config.WEBSITE_OUTBREAK_FACTOR_CHOICES:
        # Add the label without trailing zeros.
        factor_labels.append(f"{factor:g}×")
    # Start an empty list for the parts of the bar.
    parts = []
    # Start the tick boxes of the viruses.
    virus_boxes = []
    # Go through the viruses.
    for virus, short_name in config.WEBSITE_VIRUSES:
        # Tick the default virus.
        if virus == config.CASE_STUDY_VIRUS:
            # Add the ticked box.
            virus_boxes.append(f'<label><input type="checkbox" name="virus" value="{virus}" checked>{short_name}</label>')
        # Leave every other virus unticked.
        else:
            # Add the box.
            virus_boxes.append(f'<label><input type="checkbox" name="virus" value="{virus}">{short_name}</label>')
    # Find the short name of the default virus, shown before monitor.js names the ticked ones.
    default_name = dict(config.WEBSITE_VIRUSES)[config.CASE_STUDY_VIRUS]
    # Add the viruses as a drop-down of tick boxes; the summary shows the ticked ones.
    parts.append(f'<details class="picker" id="virus-picker"><summary title="Viruses measured in wastewater; tick several to combine them" id="virus-summary">{default_name}</summary><div class="picker-menu">' + "".join(virus_boxes) + "</div></details>")
    # List the names of the methods.
    methods = list(SEASON_DETECTORS)
    # Add the method that raises the alarm.
    parts.append(f'<label title="The detector that raises the alarm; every method gets the same false-alarm budget">method {choice_list("method", methods, config.WEBSITE_DEFAULT_METHOD, methods)}</label>')
    # Add the false-alarm budget.
    parts.append(f'<label title="The alarm threshold allows on average at most one false alarm in this many weeks (ARL0)">false alarm per {choice_list("arl0_weeks", config.WEBSITE_ARL0_CHOICES, config.ARL0_TARGET_WEEKS, config.WEBSITE_ARL0_CHOICES)} wks</label>')
    # Add the rise the CUSUM is tuned for; monitor.js hides it for the other methods, which do not use it.
    parts.append(f'<label id="rise-setting" title="The CUSUM is tuned to detect a rise of this size over the summer level">rise {choice_list("outbreak_factor", config.WEBSITE_OUTBREAK_FACTOR_CHOICES, config.CUSUM_OUTBREAK_FACTOR, factor_labels)}</label>')
    # Add the summer baseline weeks.
    parts.append(f'<label title="Calendar weeks of the summer that define the normal level">summer {choice_list("baseline_first_week", config.WEBSITE_BASELINE_FIRST_WEEK_CHOICES, config.BASELINE_FIRST_WEEK, config.WEBSITE_BASELINE_FIRST_WEEK_CHOICES)}–{choice_list("baseline_last_week", config.WEBSITE_BASELINE_LAST_WEEK_CHOICES, config.BASELINE_LAST_WEEK, config.WEBSITE_BASELINE_LAST_WEEK_CHOICES)}</label>')
    # Add the weeks of the trend used by the prediction.
    parts.append(f'<label title="The prediction to 31 December uses the trend of this many recent weeks">trend {choice_list("trend_weeks_used", config.WEBSITE_TREND_WEEKS_USED_CHOICES, config.WEBSITE_TREND_WEEKS_USED, config.WEBSITE_TREND_WEEKS_USED_CHOICES)} wks</label>')
    # Add the button that restores the defaults.
    parts.append('<button type="reset" title="Back to the settings of the evaluated method">reset</button>')
    # Join the parts into one form.
    return '<form class="settings" id="settings">\n' + "\n".join(parts) + "\n</form>"


# -----------------------------------------------------------------------------
# 4. Writing the page
# -----------------------------------------------------------------------------

# Define a function that replaces every {{NAME}} in a text with its value.
def fill_placeholders(text, values):
    """Take a text with {{NAME}} placeholders and the dict of values; return the filled text."""
    # Go through every value.
    for name, value in values.items():
        # Replace its placeholder.
        text = text.replace("{{" + name + "}}", value)
    # Return the filled text.
    return text


# Define a function that builds the sections listed in the settings file, each shown or as a dropdown.
def build_sections():
    """Return the HTML of all sections in the order of config.WEBSITE_SECTIONS."""
    # Start an empty list for the sections.
    sections = []
    # Go through the sections in the order of the settings file.
    for file_name, heading, display in config.WEBSITE_SECTIONS:
        # Read the section's HTML.
        body = Path("website/sections", file_name + ".html").read_text(encoding="utf-8")
        # Fold the section into a dropdown when the settings say so.
        if display == "dropdown":
            # Wrap the section in a dropdown with its heading.
            sections.append(f'<details class="section dropdown">\n<summary>{heading}</summary>\n<div class="section-body">\n{body}</div>\n</details>')
        # Show it with a plain heading otherwise.
        else:
            # Wrap the section in a plain block with its heading.
            sections.append(f'<section class="section">\n<h2>{heading}</h2>\n<div class="section-body">\n{body}</div>\n</section>')
    # Join the sections into one block of HTML.
    return "\n".join(sections)


# Define a function that writes the page and the unchanged files.
def write_website():
    """Write index.html (with the data inside) and the copied files into the website folder."""
    # Create the output folder if it does not exist yet.
    Path(config.WEBSITE_FOLDER).mkdir(parents=True, exist_ok=True)
    # Write the data as compact JSON; "<\/" keeps the text "</" from ending the script block early.
    data_json = json.dumps(website_data(), separators=(",", ":")).replace("</", "<\\/")
    # Take the moment of this update, in UTC like the workflow.
    now = datetime.now(timezone.utc)
    # Collect the texts that go into the page.
    values = {"UPDATED_DAY": now.strftime("%-d %b"), "UPDATED_YEAR": now.strftime("%Y"), "DATA_JSON": data_json, "TITLE": config.WEBSITE_TITLE, "SETTINGS": settings_bar(), "SECTIONS": build_sections(), "STUDENT": config.WEBSITE_STUDENT, "SUPERVISOR": config.WEBSITE_SUPERVISOR, "PROFESSOR": config.WEBSITE_PROFESSOR}
    # Add the style, written into the page so it always matches the page.
    values["STYLE"] = Path("website/style.css").read_text(encoding="utf-8")
    # Add the script, written into the page for the same reason.
    values["SCRIPT"] = Path("website/monitor.js").read_text(encoding="utf-8")
    # Read the page template and fill in every value.
    page = fill_placeholders(Path("website/template.html").read_text(encoding="utf-8"), values)
    # Write the finished page.
    Path(config.WEBSITE_FOLDER, "index.html").write_text(page, encoding="utf-8")
    # Go through the files that need no changes.
    for file_name in FILES_TO_COPY:
        # Copy the file unchanged.
        shutil.copyfile(Path("website", file_name), Path(config.WEBSITE_FOLDER, file_name))


# -----------------------------------------------------------------------------
# 5. Running the build
# -----------------------------------------------------------------------------

# Run the build only when this file is started directly.
if __name__ == "__main__":
    # Write the website.
    write_website()
    # Print where the website is.
    print(f"Website written to {config.WEBSITE_FOLDER}/index.html")
