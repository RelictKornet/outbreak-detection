# =============================================================================
# Website: building the flu wave monitor
# -----------------------------------------------------------------------------
# What this script does:
#   Runs the method of iteration 2 (normal CUSUM on the national influenza
#   wastewater curve) on the newest data, draws the chart with a trend line for
#   the current season, and writes the website to website/public/. What the page
#   shows first is set in shared/config.py (part 5).
#
# Agenda:
#   1. Settings and shared code
#   2. Running the monitor on every season
#   3. Drawing the chart
#   4. Collecting the values shown on the page
#   5. Writing the page
#   6. Running the build
#
# How to run (from the Code folder):
#   Click the run button in VS Code, or type: python3 website/build_site.py
#   Then open website/public/index.html in a browser.
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings and shared code
# -----------------------------------------------------------------------------

# Import io to keep the drawn chart in memory instead of a file.
import io
# Import shutil to copy the style sheet and the logo.
import shutil
# Import sys to tell Python where the shared code files are.
import sys
# Import timedelta to compute dates in the future.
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
# Import the season method of iteration 2 and the trend line.
from shared.season_monitor import continue_trend, make_calibration_series, run_season, season_of_week

# Create the random number generator with the same seed as iteration 2, so the thresholds are identical.
rng = np.random.default_rng(config.RANDOM_SEED)

# Set the colour of the current season and its trend line (blue, first colour of the chart palette).
CURRENT_COLOUR = "#257de0"
# Set the colours of earlier seasons in a fixed order, oldest season first (next colours of the chart palette).
EARLIER_COLOURS = ["#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
# Set the colour of secondary text and the dashed alarm level.
SECONDARY_TEXT = "#666666"
# Set the colour of main text.
PRIMARY_TEXT = "#191919"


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


# Define a function that writes a season such as 2026 as "2026/27".
def season_name(season_year):
    """Take the start year of a season; return its name such as "2026/27"."""
    # Join the start year and the last two digits of the next year.
    return f"{season_year}/{str(season_year + 1)[2:]}"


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


# Define a function that continues the trend of the current season.
def current_trend(monitors, seasons):
    """Take the monitors and seasons; return the continued levels of the current season (first = newest week), or None."""
    # Take the weekly levels of the current season.
    levels = monitors[seasons[-1]]["season"]["times_summer_level"]
    # Continue the trend of the last weeks.
    return continue_trend(levels, config.WEBSITE_TREND_WEEKS_USED, config.WEBSITE_TREND_WEEKS_AHEAD)


# -----------------------------------------------------------------------------
# 3. Drawing the chart
# -----------------------------------------------------------------------------

# Define a function that returns the colour of a season.
def season_colour(season_year, seasons):
    """Take a season and the list of seasons; return blue for the current season, otherwise its fixed colour."""
    # The current season is always blue.
    if season_year == seasons[-1]:
        # Return blue.
        return CURRENT_COLOUR
    # Earlier seasons take the next colours in order, oldest first, so a season keeps its colour.
    return EARLIER_COLOURS[(season_year - seasons[0]) % len(EARLIER_COLOURS)]


# Define a function that draws all seasons, the trend line, the alarm level and the current alarm.
def draw_chart(seasons, monitors, trend_levels):
    """Take the seasons, their monitors and the trend line; return the chart as SVG text with named groups for the switches."""
    # Use a fixed seed for the element names inside the SVG, so an unchanged chart gives unchanged text.
    plt.rcParams["svg.hashsalt"] = "flu-wave-monitor"
    # Create the figure.
    figure, axis = plt.subplots(figsize=(8, 4.2))
    # Go through the seasons from the oldest to the newest.
    for season_year in seasons:
        # Take the first weeks of this season.
        season = monitors[season_year]["season"].head(config.WEBSITE_CHART_WEEKS + 1)
        # Use a thicker line for the current season.
        if season_year == seasons[-1]:
            # Draw the current season 2 points wide.
            width = 2.0
        # Use a thinner line for earlier seasons.
        else:
            # Draw earlier seasons 1.5 points wide.
            width = 1.5
        # Draw the season as "times the summer level" against the week of the season.
        line = axis.plot(range(len(season)), season["times_summer_level"], color=season_colour(season_year, seasons), linewidth=width)[0]
        # Name the line, so the switch on the page can hide it.
        line.set_gid(f"season-{season_year}-line")
        # Label the current season at the end of its line, where it is growing.
        if season_year == seasons[-1]:
            # Write the name above and left of the newest week, where no other line runs.
            label = axis.text(len(season) - 1 - 0.4, season["times_summer_level"].iloc[-1] * 1.3, season_name(season_year), color=PRIMARY_TEXT, fontsize=9, ha="right", va="center")
        # Label earlier seasons above their peak, where their lines do not overlap.
        else:
            # Find the week with the highest level.
            peak_week = season["times_summer_level"].idxmax()
            # Write the name just above the peak.
            label = axis.text(peak_week, season["times_summer_level"].max() * 1.1, season_name(season_year), color=SECONDARY_TEXT, fontsize=9, ha="center", va="bottom")
        # Name the label, so the switch hides it together with the line.
        label.set_gid(f"season-{season_year}-label")
    # Take the monitor of the current season.
    current = monitors[seasons[-1]]
    # Draw the trend line when there is one.
    if trend_levels is not None:
        # Find the week of the season of the newest data.
        newest_week = len(current["season"]) - 1
        # Draw the trend as a dashed blue line starting at the newest week.
        trend_line = axis.plot(range(newest_week, newest_week + len(trend_levels)), trend_levels, color=CURRENT_COLOUR, linewidth=2.0, linestyle=(0, (2, 2)))[0]
        # Name the trend line for its switch.
        trend_line.set_gid("trend-line")
        # Label the end of the trend line.
        trend_label = axis.text(newest_week + len(trend_levels) - 1 + 0.4, trend_levels[-1], "trend", color=PRIMARY_TEXT, fontsize=9, va="center")
        # Name the label for the same switch.
        trend_label.set_gid("trend-label")
    # Compute the level above which the CUSUM collects evidence: half a doubling, the square root of 2.
    evidence_level = np.sqrt(config.CUSUM_OUTBREAK_FACTOR)
    # Draw this level as a dashed grey line.
    axis.axhline(evidence_level, color=SECONDARY_TEXT, linestyle=(0, (6, 3)), linewidth=1)
    # Label the dashed line in the middle of the season, where the curves are far above it.
    axis.text(14, evidence_level * 1.07, f"alarm level: {evidence_level:.2f}x the summer level", color=SECONDARY_TEXT, fontsize=8)
    # Mark the alarm of the current season when there is one.
    if current["alarm_index"] is not None:
        # Read the level in the alarm week.
        alarm_level = current["season"].loc[current["alarm_index"], "times_summer_level"]
        # Draw the alarm as a blue dot with a white ring.
        alarm_dot = axis.plot(current["alarm_index"], alarm_level, "o", color=CURRENT_COLOUR, markersize=9, markeredgecolor="white", markeredgewidth=2)[0]
        # Name the dot, so it is hidden together with the current season.
        alarm_dot.set_gid(f"season-{seasons[-1]}-alarm")
        # Name the alarm week on two lines up and to the left of the dot, where no line runs.
        alarm_label = axis.annotate(f"alarm\n{readable_week(current['season'].loc[current['alarm_index'], 'week_label'])}", (current["alarm_index"], alarm_level), xytext=(-8, 8), textcoords="offset points", ha="right", va="bottom", fontsize=9, color=PRIMARY_TEXT)
        # Name the alarm label the same way.
        alarm_label.set_gid(f"season-{seasons[-1]}-alarmlabel")
    # Use a log scale, so a doubling is the same height everywhere.
    axis.set_yscale("log")
    # Put the y ticks at round multiples of the summer level.
    axis.set_yticks([1, 2, 5, 10, 20, 50, 100, 200])
    # Write the ticks as "1x", "2x", ...
    axis.set_yticklabels(["1x", "2x", "5x", "10x", "20x", "50x", "100x", "200x"])
    # Remove the small unlabelled ticks of the log scale.
    axis.minorticks_off()
    # Show the weeks from the start of the season.
    axis.set_xlim(0, config.WEBSITE_CHART_WEEKS + 0.5)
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
    # Create an empty text buffer for the SVG.
    buffer = io.StringIO()
    # Save the chart as SVG without a date, so an unchanged chart gives unchanged text.
    figure.savefig(buffer, format="svg", metadata={"Date": None})
    # Close the figure to free memory.
    plt.close(figure)
    # Take the SVG text.
    svg_text = buffer.getvalue()
    # Drop the XML header before the <svg> tag, because the chart goes inside the HTML page.
    return svg_text[svg_text.index("<svg"):]


# Define a function that writes the switches above the chart and the style rules that make them work.
def chart_switches(seasons, trend_levels):
    """Take the seasons and the trend line; return the HTML of the switches and the CSS rules that hide a switched-off line."""
    # Start an empty list for the switches.
    switches = []
    # Start an empty list for the style rules.
    rules = []
    # Go through the seasons, newest first.
    for season_year in reversed(seasons):
        # Add a switch with a colour swatch and the season name, switched on.
        switches.append(f'<label><input type="checkbox" id="show-season-{season_year}" checked><span class="swatch" style="background:{season_colour(season_year, seasons)}"></span>{season_name(season_year)}</label>')
        # Hide every part of this season (line, label, alarm) while its switch is off.
        rules.append(f'.chart-box:has(#show-season-{season_year}:not(:checked)) [id^="season-{season_year}-"] {{ display: none; }}')
    # Add a switch for the trend line when there is one.
    if trend_levels is not None:
        # Add the trend switch with a dashed swatch.
        switches.append('<label><input type="checkbox" id="show-trend" checked><span class="swatch swatch-dashed"></span>Trend continued</label>')
        # Hide the trend line and its label while its switch is off.
        rules.append('.chart-box:has(#show-trend:not(:checked)) [id^="trend-"] { display: none; }')
    # Return the switches and the rules, each as one block of text.
    return "\n".join(switches), "\n".join(rules)


# -----------------------------------------------------------------------------
# 4. Collecting the values shown on the page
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
        rows.append(f"<tr><td>{season_name(season_year)}</td><td>{alarm_text}</td><td>{rki_text}</td></tr>")
    # Join the rows into one block of HTML.
    return "\n".join(rows)


# Define a function that collects every value the page shows, keyed by its placeholder name.
def page_values(wastewater, seasons, monitors):
    """Take the wastewater table, the seasons and their monitors; return a dict from placeholder name to text."""
    # Take the newest week.
    newest = wastewater.iloc[-1]
    # Take the monitor of the current season.
    current = monitors[seasons[-1]]
    # Read the newest level as "times the summer level".
    newest_level = current["season"]["times_summer_level"].iloc[-1]
    # Continue the trend of the current season.
    trend_levels = current_trend(monitors, seasons)
    # Start the dict with the texts from the settings file.
    values = {"TITLE": config.WEBSITE_TITLE, "STUDENT": config.WEBSITE_STUDENT, "SUPERVISOR": config.WEBSITE_SUPERVISOR, "SUPERVISOR_URL": config.WEBSITE_SUPERVISOR_URL, "PROFESSOR": config.WEBSITE_PROFESSOR}
    # Describe an alarm when the CUSUM raised one in the current season.
    if current["alarm_index"] is not None:
        # Read the alarm week.
        alarm_row = current["season"].loc[current["alarm_index"]]
        # Use the alarm style.
        values["STATUS_CLASS"] = "status-alarm"
        # Use a warning triangle as the icon.
        values["STATUS_ICON"] = "&#9650;"
        # Write the start of the status line.
        status_start = f"Flu wave alarm since {readable_week(alarm_row['week_label'])}"
        # Write the alarm for the numbers table.
        values["ALARM_TEXT"] = f"raised in {readable_week(alarm_row['week_label'])} (data published {readable_date(alarm_row['published'])})"
    # Describe a quiet season otherwise.
    else:
        # Use the quiet style.
        values["STATUS_CLASS"] = "status-quiet"
        # Use a circle as the icon.
        values["STATUS_ICON"] = "&#9679;"
        # Write the start of the status line.
        status_start = f"No flu wave alarm in season {season_name(seasons[-1])}"
        # Write the alarm for the numbers table.
        values["ALARM_TEXT"] = "none so far"
    # Write the one-line status.
    values["STATUS_LINE"] = f"{status_start} · wastewater {newest_level:.1f}× its summer level · updated {readable_date(newest['published'])}"
    # Fill in the newest level, rounded to one decimal.
    values["NEWEST_LEVEL"] = f"{newest_level:.1f}"
    # Fill in the newest week.
    values["NEWEST_WEEK"] = readable_date(newest["week_end"])
    # Fill in the day the newest week was published.
    values["NEWEST_PUBLISHED"] = readable_date(newest["published"])
    # Fill in the expected day of the next release.
    values["NEXT_RELEASE"] = readable_date(newest["published"] + timedelta(days=config.DAYS_BETWEEN_RELEASES))
    # Start with the text for a season too young for a trend.
    values["TREND_TEXT"] = "not enough weeks yet"
    # Describe the trend when there is one.
    if trend_levels is not None:
        # Compute the weekly growth factor of the trend.
        weekly_factor = trend_levels[1] / trend_levels[0]
        # Compute the end day of the last continued week.
        trend_end_day = newest["week_end"] + timedelta(days=7 * config.WEBSITE_TREND_WEEKS_AHEAD)
        # Write the trend.
        values["TREND_TEXT"] = f"×{weekly_factor:.2f} per week over the last {config.WEBSITE_TREND_WEEKS_USED} weeks; if it continued, {trend_levels[-1]:.0f}× the summer level in the week ending {readable_date(trend_end_day)}"
    # Fill in how many weeks the trend uses.
    values["TREND_WEEKS_USED"] = str(config.WEBSITE_TREND_WEEKS_USED)
    # Fill in how many weeks the trend continues.
    values["TREND_WEEKS_AHEAD"] = str(config.WEBSITE_TREND_WEEKS_AHEAD)
    # Draw the chart.
    values["CHART_SVG"] = draw_chart(seasons, monitors, trend_levels)
    # Write the switches and their style rules.
    values["CHART_SWITCHES"], values["SWITCH_RULES"] = chart_switches(seasons, trend_levels)
    # Fill in the track-record table.
    values["TRACK_RECORD_ROWS"] = track_record_rows(seasons, monitors)
    # Return all values.
    return values


# -----------------------------------------------------------------------------
# 5. Writing the page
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
def build_sections(values):
    """Take the dict of values; return the HTML of all sections in the order of config.WEBSITE_SECTIONS."""
    # Start an empty list for the sections.
    sections = []
    # Go through the sections in the order of the settings file.
    for file_name, heading, display in config.WEBSITE_SECTIONS:
        # Read the section's HTML and fill in its values.
        body = fill_placeholders(Path("website/sections", file_name + ".html").read_text(encoding="utf-8"), values)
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


# Define a function that writes the finished page and copies its files.
def write_page(values):
    """Take the dict of values; write index.html, style.css and the logo into the website folder."""
    # Create the output folder if it does not exist yet.
    Path(config.WEBSITE_FOLDER).mkdir(parents=True, exist_ok=True)
    # Build the sections first, because the page template contains them.
    values["SECTIONS"] = build_sections(values)
    # Read the page template and fill in every value.
    page = fill_placeholders(Path("website/template.html").read_text(encoding="utf-8"), values)
    # Write the finished page.
    Path(config.WEBSITE_FOLDER, "index.html").write_text(page, encoding="utf-8")
    # Copy the style sheet unchanged.
    shutil.copyfile("website/style.css", Path(config.WEBSITE_FOLDER, "style.css"))
    # Copy the TUM logo unchanged.
    shutil.copyfile("website/tum-logo.svg", Path(config.WEBSITE_FOLDER, "tum-logo.svg"))


# -----------------------------------------------------------------------------
# 6. Running the build
# -----------------------------------------------------------------------------

# Run the build only when this file is started directly.
if __name__ == "__main__":
    # 6.1 Load the wastewater curve and put it on a log10 scale.
    # Load the national influenza wastewater curve.
    wastewater = load_wastewater_weekly(config.CASE_STUDY_VIRUS)
    # Take log10 of the values, as in iteration 2.
    wastewater["log_value"] = np.log10(wastewater["value"])

    # 6.2 Run the monitor on every season.
    # Get the seasons and their monitors.
    seasons, monitors = run_all_seasons(wastewater)

    # 6.3 Write the website.
    # Collect every value the page shows.
    values = page_values(wastewater, seasons, monitors)
    # Write the page.
    write_page(values)
    # Print where the website is.
    print(f"Website written to {config.WEBSITE_FOLDER}/index.html (data up to {wastewater['week_label'].max()})")
