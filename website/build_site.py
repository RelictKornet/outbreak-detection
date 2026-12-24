# =============================================================================
# Website: building the flu wave monitor
# -----------------------------------------------------------------------------
# What this script does:
#   Runs the method of iteration 2 (normal CUSUM on the national influenza
#   wastewater curve) on the newest data, draws the chart, fills the numbers into
#   website/template.html and writes the finished website to website/public/.
#
# Agenda:
#   1. Settings and shared code
#   2. Running the monitor on every season
#   3. Drawing the chart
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

# Import shutil to copy the style sheet.
import shutil
# Import sys to tell Python where the shared code files are.
import sys
# Import timedelta to compute the expected day of the next release.
from datetime import timedelta
# Import Path to find the Code folder and to create folders.
from pathlib import Path

# Import matplotlib to draw the chart.
import matplotlib
# Draw into files only, without opening a window.
matplotlib.use("Agg")
# Import the plotting functions.
import matplotlib.pyplot as plt
# Import numpy for logarithms, square roots and the random number generator.
import numpy as np

# Add the Code folder (one level above website/) to the places Python looks for code files.
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Import the settings file with every fixed number.
from shared import config
# Import the function that loads the wastewater curve.
from shared.rki_data import load_wastewater_weekly
# Import the season method of iteration 2.
from shared.season_monitor import make_calibration_series, run_season, season_of_week

# Create the random number generator with the same seed as iteration 2, so the thresholds are identical.
rng = np.random.default_rng(config.RANDOM_SEED)

# Set the colour of the current season (blue, first colour of the chart palette).
CURRENT_COLOUR = "#257de0"
# Set the colour of earlier seasons (light grey, so they stay in the background).
EARLIER_COLOUR = "#bdbdbd"
# Set the colour of secondary text and the dashed line.
SECONDARY_TEXT = "#666666"
# Set the colour of main text.
PRIMARY_TEXT = "#191919"
# Set how many weeks of each season the chart shows (from week 40 to about week 18).
WEEKS_SHOWN = 30


# -----------------------------------------------------------------------------
# 2. Running the monitor on every season
# -----------------------------------------------------------------------------

# Define a function that turns a week label such as "2026-W46" into readable text.
def readable_week(week_label):
    """Take an ISO week label; return text such as "week 46/2026"."""
    # Put the week number first and the year second, as in RKI reports.
    return f"week {int(week_label[6:])}/{week_label[:4]}"


# Define a function that turns a date into readable text.
def readable_date(day):
    """Take a date; return text such as "23 Dec 2026"."""
    # Write the day without a leading zero, then the short month and the year.
    return f"{day.day} {day.strftime('%b %Y')}"


# Define a function that runs the monitor on every season from the first evaluable one to the newest.
def run_all_seasons(wastewater):
    """Take the wastewater table with log_value; return the list of seasons and a dict with the monitor of each season."""
    # Find the season of the newest week.
    last_season = season_of_week(wastewater["week_label"].max())
    # List every season from the first evaluable one to the newest.
    seasons = list(range(config.FIRST_CASE_STUDY_SEASON, last_season + 1))
    # Simulate the outbreak-free series for calibration once.
    normal_series_list = make_calibration_series(rng)
    # Store the monitor of each season.
    monitors = {}
    # Go through the seasons.
    for season_year in seasons:
        # Run the CUSUM through this season.
        monitors[season_year] = run_season(wastewater, season_year, normal_series_list)
    # Return the seasons and their monitors.
    return seasons, monitors


# -----------------------------------------------------------------------------
# 3. Drawing the chart
# -----------------------------------------------------------------------------

# Define a function that draws all seasons, the alarm level and the current alarm into one SVG file.
def draw_chart(seasons, monitors, file_path):
    """Take the seasons, their monitors and a file path; save the chart as SVG."""
    # Use a fixed seed for the element names inside the SVG, so an unchanged chart gives an unchanged file.
    plt.rcParams["svg.hashsalt"] = "flu-wave-monitor"
    # Create the figure.
    figure, axis = plt.subplots(figsize=(8, 4.2))
    # Go through the seasons from the oldest to the newest.
    for season_year in seasons:
        # Take the first weeks of this season.
        season = monitors[season_year]["season"].head(WEEKS_SHOWN + 1)
        # Draw the current season in blue and earlier seasons in grey.
        if season_year == seasons[-1]:
            # Use the blue colour and a thicker line for the current season.
            colour, width, text_colour = CURRENT_COLOUR, 2.0, PRIMARY_TEXT
        # Use grey for earlier seasons.
        else:
            # Use the grey colour and a thinner line.
            colour, width, text_colour = EARLIER_COLOUR, 1.5, SECONDARY_TEXT
        # Draw the season as "times the summer level" against the week of the season.
        axis.plot(range(len(season)), season["times_summer_level"], color=colour, linewidth=width)
        # Write the season name for the label, so no legend is needed.
        season_name = f"{season_year}/{str(season_year + 1)[2:]}"
        # Label the current season at the end of its line, where it is growing.
        if season_year == seasons[-1]:
            # Write the name just right of the newest week.
            axis.text(len(season) - 1 + 0.4, season["times_summer_level"].iloc[-1], season_name, color=text_colour, fontsize=9, va="center")
        # Label earlier seasons above their peak, where their lines do not overlap.
        else:
            # Find the week with the highest level.
            peak_week = season["times_summer_level"].idxmax()
            # Write the name just above the peak.
            axis.text(peak_week, season["times_summer_level"].max() * 1.1, season_name, color=text_colour, fontsize=9, ha="center", va="bottom")
    # Compute the level above which the CUSUM collects evidence: half a doubling, the square root of 2.
    evidence_level = np.sqrt(config.CUSUM_OUTBREAK_FACTOR)
    # Draw this level as a dashed line.
    axis.axhline(evidence_level, color=SECONDARY_TEXT, linestyle="--", linewidth=1)
    # Label the dashed line in the middle of the season, where the curves are far above it.
    axis.text(14, evidence_level * 1.07, f"alarm level: {evidence_level:.2f}x the summer level", color=SECONDARY_TEXT, fontsize=8)
    # Take the monitor of the current season.
    current = monitors[seasons[-1]]
    # Mark the alarm of the current season when there is one.
    if current["alarm_index"] is not None:
        # Read the level in the alarm week.
        alarm_level = current["season"].loc[current["alarm_index"], "times_summer_level"]
        # Draw the alarm as a blue dot with a white ring.
        axis.plot(current["alarm_index"], alarm_level, "o", color=CURRENT_COLOUR, markersize=9, markeredgecolor="white", markeredgewidth=2)
        # Name the alarm week on two lines up and to the left of the dot, where no line runs.
        axis.annotate(f"alarm\n{readable_week(current['season'].loc[current['alarm_index'], 'week_label'])}", (current["alarm_index"], alarm_level), xytext=(-8, 8), textcoords="offset points", ha="right", va="bottom", fontsize=9, color=PRIMARY_TEXT)
    # Use a log scale, so a doubling is the same height everywhere.
    axis.set_yscale("log")
    # Put the y ticks at round multiples of the summer level.
    axis.set_yticks([1, 2, 5, 10, 20, 50])
    # Write the ticks as "1x", "2x", ...
    axis.set_yticklabels(["1x", "2x", "5x", "10x", "20x", "50x"])
    # Remove the small unlabelled ticks of the log scale.
    axis.minorticks_off()
    # Show the weeks from the start of the season.
    axis.set_xlim(0, WEEKS_SHOWN + 0.5)
    # Label the x axis with its unit.
    axis.set_xlabel("Weeks since the start of the season (calendar week 40)", color=SECONDARY_TEXT)
    # Label the y axis with its unit.
    axis.set_ylabel("Flu virus in wastewater\n(times the summer level)", color=SECONDARY_TEXT)
    # Draw light horizontal grid lines only.
    axis.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    # Put the grid behind the lines.
    axis.set_axisbelow(True)
    # Remove the top frame line.
    axis.spines["top"].set_visible(False)
    # Remove the right frame line.
    axis.spines["right"].set_visible(False)
    # Colour the tick labels in the secondary text colour.
    axis.tick_params(colors=SECONDARY_TEXT)
    # Remove empty space around the chart.
    figure.tight_layout()
    # Save the chart as SVG without a date, so an unchanged chart gives an unchanged file.
    figure.savefig(file_path, format="svg", metadata={"Date": None})
    # Close the figure to free memory.
    plt.close(figure)


# -----------------------------------------------------------------------------
# 4. Writing the page
# -----------------------------------------------------------------------------

# Define a function that builds the table rows with the alarm of every season.
def track_record_rows(seasons, monitors):
    """Take the seasons and their monitors; return the HTML rows of the track-record table."""
    # Start an empty list for the rows.
    rows = []
    # Go through the seasons from the newest to the oldest.
    for season_year in reversed(seasons):
        # Take the monitor of this season.
        monitor = monitors[season_year]
        # Write the season name.
        season_name = f"{season_year}/{str(season_year + 1)[2:]}"
        # Start with the text for a season without an alarm.
        alarm_text = "no alarm yet"
        # Use the alarm week when there is one.
        if monitor["alarm_index"] is not None:
            # Write the alarm week.
            alarm_text = readable_week(monitor["season"].loc[monitor["alarm_index"], "week_label"])
        # Read RKI's official start of the wave (None if not announced yet).
        rki_start = config.RKI_FLU_WAVE_START.get(season_year)
        # Start with the text for a season without an official start.
        rki_text = "not announced yet"
        # Use the official start when there is one.
        if rki_start is not None:
            # Write the official start week.
            rki_text = readable_week(rki_start)
        # Add the HTML row.
        rows.append(f"<tr><td>{season_name}</td><td>{alarm_text}</td><td>{rki_text}</td></tr>")
    # Join the rows into one block of HTML.
    return "\n".join(rows)


# Define a function that fills the numbers into the page template.
def write_page(wastewater, seasons, monitors):
    """Take the wastewater table, the seasons and their monitors; write website/public/index.html."""
    # Take the newest week.
    newest = wastewater.iloc[-1]
    # Take the monitor of the current season.
    current = monitors[seasons[-1]]
    # Write the current season name.
    season_name = f"{seasons[-1]}/{str(seasons[-1] + 1)[2:]}"
    # Read the newest level as "times the summer level".
    newest_level = current["season"]["times_summer_level"].iloc[-1]
    # Describe an alarm when the CUSUM raised one in the current season.
    if current["alarm_index"] is not None:
        # Read the alarm week.
        alarm_row = current["season"].loc[current["alarm_index"]]
        # Use the alarm style.
        status_class = "status-alarm"
        # Use a warning triangle as the icon.
        status_icon = "&#9650;"
        # Write the headline.
        status_title = f"Alarm: a flu wave is building (season {season_name})"
        # Write the detail line.
        status_detail = f"The wastewater alarm went off in {readable_week(alarm_row['week_label'])}; these data were published on {readable_date(alarm_row['published'])}."
    # Describe a quiet season otherwise.
    else:
        # Use the quiet style.
        status_class = "status-quiet"
        # Use a circle as the icon.
        status_icon = "&#9679;"
        # Write the headline.
        status_title = f"No alarm in season {season_name} so far"
        # Write the detail line.
        status_detail = "Flu virus in wastewater has not risen clearly above its summer level."
    # Read the page template.
    page = Path("website/template.html").read_text(encoding="utf-8")
    # Fill in the style of the status box.
    page = page.replace("{{STATUS_CLASS}}", status_class)
    # Fill in the status icon.
    page = page.replace("{{STATUS_ICON}}", status_icon)
    # Fill in the status headline.
    page = page.replace("{{STATUS_TITLE}}", status_title)
    # Fill in the status detail.
    page = page.replace("{{STATUS_DETAIL}}", status_detail)
    # Fill in the newest week.
    page = page.replace("{{NEWEST_WEEK}}", readable_date(newest["week_end"]))
    # Fill in the day the newest week was published.
    page = page.replace("{{NEWEST_PUBLISHED}}", readable_date(newest["published"]))
    # Fill in the newest level, rounded to one decimal.
    page = page.replace("{{NEWEST_LEVEL}}", f"{newest_level:.1f}")
    # Fill in the expected day of the next release.
    page = page.replace("{{NEXT_RELEASE}}", readable_date(newest["published"] + timedelta(days=config.DAYS_BETWEEN_RELEASES)))
    # Fill in the track-record table.
    page = page.replace("{{TRACK_RECORD_ROWS}}", track_record_rows(seasons, monitors))
    # Write the finished page.
    Path(config.WEBSITE_FOLDER, "index.html").write_text(page, encoding="utf-8")


# -----------------------------------------------------------------------------
# 5. Running the build
# -----------------------------------------------------------------------------

# Run the build only when this file is started directly.
if __name__ == "__main__":
    # 5.1 Load the wastewater curve and put it on a log10 scale.
    # Load the national influenza wastewater curve.
    wastewater = load_wastewater_weekly(config.CASE_STUDY_VIRUS)
    # Take log10 of the values, as in iteration 2.
    wastewater["log_value"] = np.log10(wastewater["value"])

    # 5.2 Run the monitor on every season.
    # Get the seasons and their monitors.
    seasons, monitors = run_all_seasons(wastewater)

    # 5.3 Write the website.
    # Create the output folder if it does not exist yet.
    Path(config.WEBSITE_FOLDER).mkdir(parents=True, exist_ok=True)
    # Draw the chart.
    draw_chart(seasons, monitors, Path(config.WEBSITE_FOLDER, "chart.svg"))
    # Copy the style sheet unchanged.
    shutil.copyfile("website/style.css", Path(config.WEBSITE_FOLDER, "style.css"))
    # Fill in and write the page.
    write_page(wastewater, seasons, monitors)
    # Print where the website is.
    print(f"Website written to {config.WEBSITE_FOLDER}/index.html (data up to {wastewater['week_label'].max()})")
