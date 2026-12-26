// =============================================================================
// Website: running the outbreak detector in the browser
// -----------------------------------------------------------------------------
// What this file does:
//   Runs the method of iteration 2 on the weekly wastewater data inside the page,
//   with the viruses, method and settings the visitor picks in the settings sentence, and
//   writes the key figures, the chart of the chosen year (virus in wastewater on
//   the left axis, reported cases on the right axis, the alarm threshold, the
//   alarm, the outbreaks and the predictions to 31 December) and the matrix of all
//   methods and signals. Every step of the method mirrors a function
//   in shared/season_monitor.py, shared/detectors.py, shared/calibration.py or shared/case_estimate.py
//   (named in the comments); tests/test_website_monitor.py checks that both give
//   the same alarms and predictions for every method, also for combined viruses.
//
// Agenda:
//   1. Colours and settings
//   2. Random numbers for the calibration
//   3. The method (mirrors the Python code)
//   4. Dates and texts
//   5. Drawing the chart
//   6. Writing the page
//   7. Starting the page
//   8. Command-line check used by the tests
//
// How to use:
//   Loaded by website/public/index.html. For the tests: node website/monitor.js <data.json> [virus,virus,...] [method] [signal] [severity]
// =============================================================================


// -----------------------------------------------------------------------------
// 1. Colours and settings
// -----------------------------------------------------------------------------

// Set the colour of the wastewater line and its axis (blue; the legend in style.css uses the same colours).
const WASTEWATER_COLOUR = "#1f6fcc";
// Set the colour of the reported cases line and its axis (orange).
const CASES_COLOUR = "#c2560c";
// Set the colour of the alarm (red, as in the alarm box).
const ALARM_COLOUR = "#dc3c3d";
// Set the colour of the area of an outbreak (light grey).
const OUTBREAK_COLOUR = "#ececec";
// Set the colour of the baseline stripes where outbreak and baseline overlap.
const HATCH_BASELINE_COLOUR = "#cfe1f8";
// Set the colour of the outbreak stripes there.
const HATCH_OUTBREAK_COLOUR = "#dcdcdc";
// Set the colour of the area of the baseline weeks (light blue).
const BASELINE_COLOUR = "#eaf2fc";
// Set the colour of secondary text, axes and the dashed alarm threshold.
const SECONDARY_TEXT = "#666666";
// List the settings that hold numbers (virus, signal, method and the unit of the false-alarm budget hold text).
const NUMBER_SETTINGS = ["year", "arl0_weeks", "trend_weeks_used", "false_alarm_number"];
// Set the short month names for the x axis.
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];


// -----------------------------------------------------------------------------
// 2. Random numbers for the calibration
// -----------------------------------------------------------------------------

// Define a function that returns a random number generator with a fixed seed (mulberry32), so every visit gives the same thresholds.
function makeRandomGenerator(seed) {
  // Keep the internal state as a 32-bit whole number.
  let state = seed >>> 0;
  // Return a function that gives the next number between 0 and 1.
  return function () {
    // Move the state forward by a fixed odd step.
    state = (state + 0x6d2b79f5) >>> 0;
    // Mix the bits of the state.
    let mixed = Math.imul(state ^ (state >>> 15), 1 | state);
    // Mix them a second time.
    mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed;
    // Scale the result to a number between 0 and 1.
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
  };
}

// Define a function that simulates outbreak-free standardised weekly values (mirrors make_calibration_series).
function makeCalibrationSeries(fixed) {
  // Create the generator from the project's seed.
  const random = makeRandomGenerator(fixed.random_seed);
  // Start an empty list for the series.
  const seriesList = [];
  // Go through the series.
  for (let run = 0; run < fixed.n_calibration_series; run++) {
    // Create an empty series of the fixed length.
    const series = new Float64Array(fixed.calibration_series_weeks);
    // Go through the weeks.
    for (let week = 0; week < series.length; week++) {
      // Draw one standard normal value with the Box-Muller formula (1 - random avoids log(0)).
      series[week] = Math.sqrt(-2 * Math.log(1 - random())) * Math.cos(2 * Math.PI * random());
    }
    // Keep the series.
    seriesList.push(series);
  }
  // Return the series.
  return seriesList;
}


// -----------------------------------------------------------------------------
// 3. The method (mirrors the Python code)
// -----------------------------------------------------------------------------

// Define a function that writes a week label such as "2026-W05" (mirrors the labels of shared/rki_data.py).
function weekLabel(year, week) {
  // Pad the week to two digits.
  return `${year}-W${String(week).padStart(2, "0")}`;
}

// Define a function that returns the ISO week label of a date such as "2026-12-23" (mirrors iso_week_label).
function isoWeekLabel(isoDate) {
  // Read the date as a day in UTC.
  const day = new Date(isoDate + "T00:00:00Z");
  // Move to the Thursday of the same ISO week (Monday = 0), which decides the ISO year.
  day.setUTCDate(day.getUTCDate() - ((day.getUTCDay() + 6) % 7) + 3);
  // Find 4 January of that year, which always lies in ISO week 1.
  const fourthJanuary = new Date(Date.UTC(day.getUTCFullYear(), 0, 4));
  // Count the weeks between the Thursday of week 1 and this Thursday.
  const week = 1 + Math.round((day - fourthJanuary) / 86400000 / 7 - 3 / 7 + ((fourthJanuary.getUTCDay() + 6) % 7) / 7);
  // Join year and week.
  return weekLabel(day.getUTCFullYear(), week);
}

// Define a function that keeps the weeks between two labels, both included (mirrors rows_between).
function rowsBetween(weeks, firstLabel, lastLabel) {
  // Keep the rows whose label lies in the range; labels sort like the weeks they name.
  return weeks.filter((row) => row.label >= firstLabel && row.label <= lastLabel);
}

// Define a function that returns the season a week belongs to (mirrors season_of_week).
function seasonOfWeek(label, settings) {
  // Read the year.
  const year = Number(label.slice(0, 4));
  // Read the week.
  const week = Number(label.slice(6));
  // Weeks after the baseline belong to the season of the same year, earlier weeks to the one before.
  return week > settings.baseline_last_week ? year : year - 1;
}

// Define a function that fits the outbreak-free level and noise from the baseline weeks before a season (mirrors fit_baseline).
function fitBaseline(weeks, seasonYear, settings) {
  // Take the baseline weeks of the season's start year.
  const baselineWeeks = rowsBetween(weeks, weekLabel(seasonYear, settings.baseline_first_week), weekLabel(seasonYear, settings.baseline_last_week));
  // Compute the mean log10 value of the baseline weeks.
  const baselineMean = baselineWeeks.reduce((total, row) => total + row.log, 0) / baselineWeeks.length;
  // Start an empty list for the week-to-week changes.
  const changes = [];
  // Go through the baseline weeks from the second one.
  for (let index = 1; index < baselineWeeks.length; index++) {
    // Keep the change from the week before.
    changes.push(baselineWeeks[index].log - baselineWeeks[index - 1].log);
  }
  // Compute the mean change.
  const meanChange = changes.reduce((total, change) => total + change, 0) / changes.length;
  // Compute the sample standard deviation of the changes (ddof = 1, as numpy in the Python code).
  const changeSd = Math.sqrt(changes.reduce((total, change) => total + (change - meanChange) ** 2, 0) / (changes.length - 1));
  // A change is the difference of two noisy weeks, so the noise of one week is its standard deviation divided by sqrt(2).
  return { baselineMean: baselineMean, noiseSd: changeSd / Math.SQRT2, nWeeks: baselineWeeks.length };
}

// Define the fixed threshold: return the first week above the threshold, or null (mirrors fixed_threshold_first_alarm).
function fixedThresholdFirstAlarm(zValues, threshold, shiftSd) {
  // Go through the weeks.
  for (let week = 0; week < zValues.length; week++) {
    // Return the week when its value is above the threshold.
    if (zValues[week] > threshold) return week;
  }
  // Return no alarm.
  return null;
}

// Define the jump rule: return the first week that rose by more than the threshold, or null (mirrors jump_rule_first_alarm).
function jumpRuleFirstAlarm(zValues, threshold, shiftSd) {
  // Start at week 1, because week 0 has no previous week to compare with.
  for (let week = 1; week < zValues.length; week++) {
    // Return the week when its rise since the week before is above the threshold.
    if (zValues[week] - zValues[week - 1] > threshold) return week;
  }
  // Return no alarm.
  return null;
}

// Define the normal CUSUM: return the first week whose statistic exceeds the threshold, or null (mirrors normal_cusum_first_alarm).
function normalCusumFirstAlarm(zValues, threshold, shiftSd) {
  // Start the statistic at zero.
  let statistic = 0;
  // Go through the weeks.
  for (let week = 0; week < zValues.length; week++) {
    // Add the evidence of this week and never go below zero.
    statistic = Math.max(0, statistic + zValues[week] - shiftSd / 2);
    // Raise the alarm when the statistic crosses the threshold.
    if (statistic > threshold) {
      // Return the alarm week.
      return week;
    }
  }
  // Return no alarm.
  return null;
}

// Store each detector under the name used in Python (mirrors SEASON_DETECTORS).
const SEASON_DETECTORS = {
  // The fixed threshold.
  "Fixed threshold": fixedThresholdFirstAlarm,
  // The jump rule.
  "Jump rule": jumpRuleFirstAlarm,
  // The normal CUSUM.
  "CUSUM": normalCusumFirstAlarm,
};

// Define a function that estimates the mean number of weeks until a false alarm (mirrors estimate_arl0).
function estimateArl0(detector, threshold, shiftSd, seriesList) {
  // Start the sum of quiet weeks at zero.
  let quietWeeks = 0;
  // Go through the outbreak-free series.
  for (const series of seriesList) {
    // Find the first (false) alarm.
    const alarmWeek = detector(series, threshold, shiftSd);
    // Count a series without alarm as its full length, plus the alarm week itself.
    quietWeeks += (alarmWeek === null ? series.length : alarmWeek) + 1;
  }
  // Return the mean.
  return quietWeeks / seriesList.length;
}

// Define a function that finds the smallest threshold reaching the false-alarm budget by bisection (mirrors calibrate_threshold with decimals).
function calibrateThreshold(detector, shiftSd, arl0Target, seriesList, lowestThreshold, fixed) {
  // Start the search at the lowest threshold the severity allows.
  let low = lowestThreshold;
  // Set the upper end.
  let high = fixed.max_cusum_threshold;
  // Estimate the ARL0 at the lower end.
  const arl0Low = estimateArl0(detector, low, shiftSd, seriesList);
  // Return the lowest threshold when it already meets the budget.
  if (arl0Low >= arl0Target) {
    // Return the threshold and its ARL0.
    return { threshold: low, arl0: arl0Low };
  }
  // Estimate the ARL0 at the upper end.
  let arl0High = estimateArl0(detector, high, shiftSd, seriesList);
  // Return no threshold when even the largest one fails.
  if (arl0High < arl0Target) {
    // Return nothing.
    return { threshold: null, arl0: null };
  }
  // Halve the range a fixed number of times.
  for (let step = 0; step < fixed.n_bisection_steps; step++) {
    // Take the middle.
    const middle = (low + high) / 2;
    // Estimate its ARL0.
    const arl0Middle = estimateArl0(detector, middle, shiftSd, seriesList);
    // Move the lower end up when the middle has too many false alarms.
    if (arl0Middle < arl0Target) {
      // Keep searching above the middle.
      low = middle;
    } else {
      // Keep searching below the middle.
      high = middle;
      // Remember the ARL0 of the new upper end.
      arl0High = arl0Middle;
    }
  }
  // Return the smallest threshold found that meets the budget.
  return { threshold: high, arl0: arl0High };
}

// Define a function that calibrates the chosen detector and runs it through one season (mirrors run_season).
function runSeason(weeks, seasonYear, settings, seriesList, fixed) {
  // Fit the baseline level and noise.
  const baseline = fitBaseline(weeks, seasonYear, settings);
  // Take the detector of the chosen method.
  const detector = SEASON_DETECTORS[settings.method];
  // Express the outbreak severity in noise units.
  const shiftSd = Math.log10(settings.severity) / baseline.noiseSd;
  // Require a rise of at least half the severity (on the log scale); the CUSUM already subtracts it from every week, so its threshold starts at zero.
  const lowestThreshold = settings.method === "CUSUM" ? 0 : shiftSd / 2;
  // Calibrate the threshold to the false-alarm budget.
  const calibration = calibrateThreshold(detector, shiftSd, settings.arl0_weeks, seriesList, lowestThreshold, fixed);
  // Take the weeks of the season, from the week after the baseline to the last baseline week of the next year.
  const season = rowsBetween(weeks, weekLabel(seasonYear, settings.baseline_last_week + 1), weekLabel(seasonYear + 1, settings.baseline_last_week));
  // Start an empty list for the standardised values.
  const zValues = [];
  // Start an empty list for the levels.
  const levels = [];
  // Go through the season's weeks.
  for (const row of season) {
    // Standardise the log value with the baseline level and noise.
    zValues.push((row.log - baseline.baselineMean) / baseline.noiseSd);
    // Express the value as a multiple of the baseline.
    levels.push(10 ** (row.log - baseline.baselineMean));
  }
  // Find the first alarm.
  const alarmIndex = calibration.threshold === null ? null : detector(zValues, calibration.threshold, shiftSd);
  // Return everything about the season.
  return { seasonYear: seasonYear, baseline: baseline, shiftSd: shiftSd, threshold: calibration.threshold, season: season, levels: levels, alarmIndex: alarmIndex };
}

// Define a function that runs every season whose baseline weeks have enough data.
function runAllSeasons(weeks, settings, seriesList, fixed) {
  // Find the season of the first week.
  const firstSeason = seasonOfWeek(weeks[0].label, settings);
  // Find the season of the newest week.
  const lastSeason = seasonOfWeek(weeks[weeks.length - 1].label, settings);
  // Start an empty list for the results.
  const results = [];
  // Go through the seasons.
  for (let seasonYear = firstSeason; seasonYear <= lastSeason; seasonYear++) {
    // Run the season only when its baseline has enough weeks with data.
    if (fitBaseline(weeks, seasonYear, settings).nWeeks >= fixed.min_baseline_weeks) {
      // Keep the result.
      results.push(runSeason(weeks, seasonYear, settings, seriesList, fixed));
    }
  }
  // Return the results, oldest season first.
  return results;
}

// Define a function that finds the actual outbreak of a season: the first and the last week in which the reported cases reach the chosen severity, a multiple of their normal level (computed by normal_case_level in Python with all finished seasons).
function outbreakOfSeason(caseWeeks, seasonYear, settings, data) {
  // Say that the outbreak is unknown before the first season with comparable case numbers.
  if (seasonYear < data.fixed.first_outbreak_season) return { first: null, last: null };
  // Compute the number of cases that counts as an outbreak.
  const limit = settings.severity * data.normal_case_levels[settings.virus];
  // Take the weeks of the season; its last weeks are the next baseline, so an outbreak can overlap with it.
  const season = rowsBetween(caseWeeks, weekLabel(seasonYear, settings.baseline_last_week + 1), weekLabel(seasonYear + 1, settings.baseline_last_week));
  // Keep the weeks that reach it.
  const outbreakWeeks = season.filter((row) => row.count >= limit);
  // Say that there was no outbreak when no week does.
  if (outbreakWeeks.length === 0) return { first: null, last: null };
  // Return the first and the last week.
  return { first: outbreakWeeks[0], last: outbreakWeeks[outbreakWeeks.length - 1] };
}

// Define a function that moves a week label such as "2026-W51" a number of years back (mirrors label_years_back).
function labelYearsBack(label, yearsBack) {
  // Subtract the years from the year part and keep the week part.
  return `${Number(label.slice(0, 4)) - yearsBack}${label.slice(4)}`;
}

// Define a function that predicts every remaining week of the newest week's calendar year (mirrors predict_rest_of_year).
function predictRestOfYear(weeks, weeksUsed) {
  // Take the newest week.
  const newest = weeks[weeks.length - 1];
  // Take log10 of the most recent values that define the trend.
  const recentLogs = weeks.slice(-weeksUsed).map((row) => row.log);
  // Start with no trend, for a series that is too short.
  let slopePerWeek = 0;
  // Fit a straight line to the recent log values when there are at least two weeks (same as numpy.polyfit with degree 1).
  if (recentLogs.length >= 2) {
    // Compute the mean week number.
    const meanWeek = (recentLogs.length - 1) / 2;
    // Compute the mean log value.
    const meanLog = recentLogs.reduce((total, log) => total + log, 0) / recentLogs.length;
    // Start the two sums of the least-squares slope.
    let numerator = 0, denominator = 0;
    // Go through the recent weeks.
    for (let week = 0; week < recentLogs.length; week++) {
      // Add the product of the deviations.
      numerator += (week - meanWeek) * (recentLogs[week] - meanLog);
      // Add the squared deviation of the week.
      denominator += (week - meanWeek) ** 2;
    }
    // The slope is the change in log10 per week.
    slopePerWeek = numerator / denominator;
  }
  // Look up every value by its week label.
  const valueByLabel = new Map(weeks.map((row) => [row.label, row.value]));
  // Count how many earlier years the data could contain.
  const nEarlierYears = Number(newest.label.slice(0, 4)) - Number(weeks[0].label.slice(0, 4));
  // Start an empty list for the predictions.
  const predictions = [];
  // Start one week after the newest week.
  let weekEnd = addDays(newest.weekEnd, 7);
  // Go on until the week ends in the next calendar year.
  for (let weeksAhead = 1; weekEnd.slice(0, 4) === newest.weekEnd.slice(0, 4); weeksAhead++) {
    // Write the label of the predicted week.
    const label = isoWeekLabel(weekEnd);
    // Forecast 1, the trend: continue the slope of the recent weeks.
    const trendLogChange = slopePerWeek * weeksAhead;
    // Start an empty list for forecast 2, the change in earlier years over the same calendar weeks.
    const earlierLogChanges = [];
    // Go through the earlier years.
    for (let yearsBack = 1; yearsBack <= nEarlierYears; yearsBack++) {
      // Look up the value in the same week as the newest week, that many years earlier.
      const startValue = valueByLabel.get(labelYearsBack(newest.label, yearsBack));
      // Look up the value in the predicted week, that many years earlier.
      const endValue = valueByLabel.get(labelYearsBack(label, yearsBack));
      // Use the year only when both weeks have data.
      if (startValue !== undefined && endValue !== undefined) earlierLogChanges.push(Math.log10(endValue / startValue));
    }
    // Combine both forecasts with equal weights when earlier years exist, otherwise use the trend alone.
    const logChange = earlierLogChanges.length > 0 ? (trendLogChange + earlierLogChanges.reduce((total, change) => total + change, 0) / earlierLogChanges.length) / 2 : trendLogChange;
    // Keep the predicted week.
    predictions.push({ label: label, weekEnd: weekEnd, value: newest.value * 10 ** logChange });
    // Move one week on.
    weekEnd = addDays(weekEnd, 7);
  }
  // Return the predictions.
  return predictions;
}

// Define a function that predicts the reported cases of one virus from its wastewater prediction (mirrors predict_cases_rest_of_year).
function predictCasesRestOfYear(weeks, fit, weeksUsed) {
  // Start with the newest week and add the predicted weeks; the history of the cases is not used.
  const predicted = [weeks[weeks.length - 1], ...predictRestOfYear(weeks, weeksUsed)];
  // Put every wastewater value on the fitted line and go back from log10.
  return predicted.map((row) => ({ label: row.label, value: 10 ** (fit.intercept + fit.slope * Math.log10(row.value)) }));
}

// Define a function that turns the weekly rows of the data into objects with the log10 value.
function prepareWeeks(rows) {
  // Map every row [label, week end, published, value] to an object.
  return rows.map((row) => ({ label: row[0], weekEnd: row[1], published: row[2], value: row[3], log: Math.log10(row[3]) }));
}

// Define a function that combines the weekly curves of several viruses into one (mirrors combine_viruses).
function combineViruses(weekLists) {
  // Return a single virus unchanged.
  if (weekLists.length === 1) return weekLists[0];
  // Look up the log10 values of every other virus by week label.
  const others = weekLists.slice(1).map((weeks) => new Map(weeks.map((row) => [row.label, row.log])));
  // Start an empty list for the combined weeks.
  const combined = [];
  // Go through the weeks of the first virus.
  for (const row of weekLists[0]) {
    // Skip weeks that another virus has no value for.
    if (!others.every((logs) => logs.has(row.label))) continue;
    // Average the log10 values, so every virus counts the same whatever its amount.
    const meanLog = others.reduce((total, logs) => total + logs.get(row.label), row.log) / weekLists.length;
    // Go back from log10 to the value (the geometric mean).
    const value = 10 ** meanLog;
    // Keep the week with the dates of the first virus.
    combined.push({ label: row.label, weekEnd: row.weekEnd, published: row.published, value: value, log: Math.log10(value) });
  }
  // Return the combined weeks, oldest first.
  return combined;
}


// -----------------------------------------------------------------------------
// 4. Dates and texts
// -----------------------------------------------------------------------------

// Define a function that adds days to a date such as "2026-12-23".
function addDays(isoDate, days) {
  // Read the date as a day in UTC.
  const day = new Date(isoDate + "T00:00:00Z");
  // Move it by the number of days.
  day.setUTCDate(day.getUTCDate() + days);
  // Return the date in the same format.
  return day.toISOString().slice(0, 10);
}

// Define a function that returns the Wednesday of an ISO week such as "2026-W50".
function wednesdayOfWeek(label) {
  // Find 4 January of the year, which always lies in ISO week 1.
  const fourthJanuary = new Date(`${label.slice(0, 4)}-01-04T00:00:00Z`);
  // Count the days from 4 January to the Wednesday of week 1 (Monday = 0, Wednesday = 2).
  const daysToWednesday = 2 - ((fourthJanuary.getUTCDay() + 6) % 7);
  // Add the weeks up to the wanted week.
  return addDays(`${label.slice(0, 4)}-01-04`, daysToWednesday + 7 * (Number(label.slice(6)) - 1));
}

// Define a function that returns the day of the year of a date (1 January = 1).
function dayOfYear(isoDate) {
  // Count the days since 1 January of the same year.
  return (Date.UTC(Number(isoDate.slice(0, 4)), Number(isoDate.slice(5, 7)) - 1, Number(isoDate.slice(8, 10))) - Date.UTC(Number(isoDate.slice(0, 4)), 0, 1)) / 86400000 + 1;
}

// Define a function that writes a date such as "2026-12-23" as "23 Dec 2026".
function readableDate(isoDate) {
  // Read the date as a day in UTC and write it.
  return new Date(isoDate + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

// Define a function that writes how many days ago a date was, seen from today in Germany.
function daysAgoText(isoDate) {
  // Read today's date in Germany; the Swedish format writes it as 2026-12-26.
  const today = new Date().toLocaleDateString("sv-SE", { timeZone: "Europe/Berlin" });
  // Count the days since the date, at least zero.
  const days = Math.max(0, Math.round((new Date(today) - new Date(isoDate)) / 86400000));
  // Write the number of days, with the words in smaller letters.
  return `${days} <span class="figure-unit">${days === 1 ? "day" : "days"} ago</span>`;
}

// Define a function that writes a multiple of the baseline with a sensible number of digits.
function readableLevel(level) {
  // Use one decimal below 10 and none from 10 on.
  return level < 10 ? `${level.toFixed(1)}×` : `${Math.round(level)}×`;
}


// -----------------------------------------------------------------------------
// 5. Drawing the chart
// -----------------------------------------------------------------------------

// Define a function that writes the month ticks and names below a chart.
function monthAxis(x, height, bottom, left, right) {
  // Start the list of SVG parts.
  const parts = [];
  // Check whether a month is too narrow for its short name, as on a phone.
  const narrow = x(31) - x(1) < 30;
  // Go through the months.
  for (let month = 0; month < 12; month++) {
    // Find the day of the year of the month's first day (in a year with 365 days).
    const firstDay = dayOfYear(`2025-${String(month + 1).padStart(2, "0")}-01`);
    // Draw a short tick at the start of the month.
    parts.push(`<line x1="${x(firstDay)}" x2="${x(firstDay)}" y1="${height - bottom}" y2="${height - bottom + 5}" stroke="${SECONDARY_TEXT}"/>`);
    // Write the month name in the middle of the month, or only its first letter on a phone.
    parts.push(`<text x="${x(firstDay + 15)}" y="${height - bottom + 20}" text-anchor="middle" fill="${SECONDARY_TEXT}">${narrow ? MONTHS[month][0] : MONTHS[month]}</text>`);
  }
  // Draw the x axis.
  parts.push(`<line x1="${left}" x2="${x(366)}" y1="${height - bottom}" y2="${height - bottom}" stroke="${SECONDARY_TEXT}"/>`);
  // Return the parts as one text.
  return parts.join("");
}

// Define a function that turns dated values into the points of one calendar year.
function pointsOfYear(rows, year) {
  // Keep the weeks of the year with a value above zero, because a log axis has no zero.
  return rows.filter((row) => Number(row.weekEnd.slice(0, 4)) === year && row.value > 0).map((row) => ({ day: dayOfYear(row.weekEnd), value: row.value }));
}

// Define a function that writes the alarm threshold of one season in the unit of the chart: above it, a week raises the alarm.
function thresholdRows(result, settings, per100kPerCase) {
  // Start an empty list for the weeks.
  const rows = [];
  // Go through the season's weeks.
  for (let index = 0; index < result.season.length; index++) {
    // The fixed threshold lies a fixed number of noise units above the baseline.
    let logLimit = result.baseline.baselineMean + result.threshold * result.baseline.noiseSd;
    // The CUSUM first subtracts half of the rise it is tuned for, so a single week must lie that much higher.
    if (settings.method === "CUSUM") logLimit += (result.shiftSd / 2) * result.baseline.noiseSd;
    // The jump rule compares with the week before.
    if (settings.method === "Jump rule") {
      // Skip the first week, which has no week before.
      if (index === 0) continue;
      // Measure from the week before instead of the baseline.
      logLimit = result.season[index - 1].log + result.threshold * result.baseline.noiseSd;
    }
    // Go back from log10 to the unit of the wastewater.
    let value = 10 ** logLimit;
    // For reported cases, take away the one that was added before the logarithm and turn the number of cases into cases per 100,000 people.
    if (settings.signal === "Reported cases") value = (value - 1) * per100kPerCase;
    // Keep the date and the threshold.
    rows.push({ weekEnd: result.season[index].weekEnd, value: value });
  }
  // Return the weeks.
  return rows;
}

// Define a function that turns points into SVG polylines, starting a new piece where weeks are missing.
function polylines(points, x, y, attributes, longestGapDays = 8) {
  // Start the list of pieces with one empty piece.
  const pieces = [[]];
  // Go through the points.
  for (let index = 0; index < points.length; index++) {
    // Start a new piece when too many days lie between two points (normally more than a week).
    if (index > 0 && points[index].day - points[index - 1].day > longestGapDays) pieces.push([]);
    // Add the point to the current piece.
    pieces[pieces.length - 1].push(`${x(points[index].day).toFixed(1)},${y(points[index].value).toFixed(1)}`);
  }
  // Write one polyline per piece.
  return pieces.filter((piece) => piece.length > 0).map((piece) => `<polyline points="${piece.join(" ")}" fill="none" ${attributes}/>`).join("");
}

// Define a function that collects the reported cases of the ticked viruses, added up week by week.
function combinedCases(data, virusNames) {
  // Start with the weeks of the first virus: label, Sunday, cases per 100,000 people and number of cases.
  const sums = new Map(data.viruses[virusNames[0]].cases.map((row) => [row[0], { sunday: row[1], value: row[2], count: row[3] }]));
  // Go through the other ticked viruses.
  for (const name of virusNames.slice(1)) {
    // Look up this virus's weeks by week label.
    const values = new Map(data.viruses[name].cases.map((row) => [row[0], row]));
    // Go through the weeks kept so far.
    for (const label of [...sums.keys()]) {
      // Drop the week when this virus has no value for it.
      if (!values.has(label)) { sums.delete(label); continue; }
      // Add this virus's cases per 100,000 people.
      sums.get(label).value += values.get(label)[2];
      // Add this virus's number of cases.
      sums.get(label).count += values.get(label)[3];
    }
  }
  // Start an empty list for the weeks.
  const weeks = [];
  // Go through the kept weeks, oldest first; each is drawn at its Wednesday, like the wastewater weeks; the detectors use log10 of the number of cases plus one, as in iteration 2.
  for (const [label, week] of sums) weeks.push({ label: label, weekEnd: addDays(week.sunday, -4), value: week.value, count: week.count, log: Math.log10(week.count + 1) });
  // Return the weeks.
  return weeks;
}

// Define a function that returns the weeks of the signal the alarm uses.
function signalWeeks(data, settings) {
  // List the ticked viruses.
  const virusNames = settings.virus.split(",");
  // Take the reported cases when they are chosen.
  if (settings.signal === "Reported cases") return combinedCases(data, virusNames);
  // Take the combined wastewater curve otherwise.
  return combineViruses(virusNames.map((name) => prepareWeeks(data.viruses[name].weeks)));
}

// Define a function that adds up the predicted reported cases of the ticked viruses, week by week.
function combinedCasePrediction(data, virusNames, weeksUsed) {
  // Start an empty dict from week label to the sum.
  const sums = new Map();
  // Go through the ticked viruses.
  for (const name of virusNames) {
    // Predict the cases of this virus from its own wastewater.
    const predicted = predictCasesRestOfYear(prepareWeeks(data.viruses[name].weeks), data.viruses[name].case_fit, weeksUsed);
    // Add every week to the sum.
    for (const row of predicted) sums.set(row.label, (sums.get(row.label) || 0) + row.value);
  }
  // Return the weeks at their Wednesday, starting at the newest week.
  return [...sums].map(([label, value]) => ({ label: label, weekEnd: wednesdayOfWeek(label), value: value }));
}

// Define a function that builds a log axis: the position of a value and the round values to label.
function logAxis(values, top, bottom, headroom) {
  // Start the axis a little below the smallest value.
  const low = Math.log10(Math.min(...values) * 0.85);
  // Leave the wanted room above the largest value.
  const high = Math.log10(Math.max(...values) * headroom);
  // Define the position of a value between the bottom and the top of the drawing.
  const position = (value) => bottom - ((Math.log10(value) - low) / (high - low)) * (bottom - top);
  // Start an empty list for the round values.
  const ticks = [];
  // Go through the powers of ten from 0.001 to 10 million.
  for (let power = -3; power <= 7; power++) {
    // Go through 1, 2 and 5 times this power.
    for (const step of [1, 2, 5]) {
      // Compute the value; toPrecision removes tiny rounding errors.
      const tick = Number((step * 10 ** power).toPrecision(1));
      // Keep it when it lies on the axis.
      if (Math.log10(tick) >= low && Math.log10(tick) <= high) ticks.push(tick);
    }
  }
  // Return the position function and the round values.
  return { position: position, ticks: ticks };
}

// Define a function that draws the chart of one year as SVG text: wastewater (left axis), reported cases (right axis), threshold, alarms and outbreaks.
function drawChart(view) {
  // Draw the chart as wide as its place on the page, between 320 and 800, so its texts stay readable on a phone.
  const width = Math.max(320, Math.min(800, view.pageWidth));
  // Set the height and the margins; the top margin holds the labels of the alarms.
  const height = width < 600 ? 360 : 440, left = 84, right = 66, top = 28, bottom = 40;
  // Define the position of a day of the year on the x axis (1 January to 31 December).
  const x = (day) => left + ((day - 1) / 365) * (width - left - right);
  // Build the left axis from the wastewater and its prediction, and from the threshold when the alarm uses the wastewater.
  const leftAxis = logAxis([...view.wastewater, ...view.wastewaterPrediction, ...(view.alarmUsesCases ? [] : view.thresholds.flat())].map((point) => point.value), top, height - bottom, 1.15);
  // Build the right axis from the reported cases and their prediction, and from the threshold when the alarm uses the cases, with more room above, so the two lines do not hide each other.
  const rightAxis = logAxis([...view.cases, ...view.casesPrediction, ...(view.alarmUsesCases ? view.thresholds.flat() : [])].map((point) => point.value), top, height - bottom, 5);
  // Draw the threshold and the alarm on the axis of the signal the alarm uses.
  const alarmAxis = view.alarmUsesCases ? rightAxis : leftAxis;
  // Start the list of SVG parts.
  const parts = [];
  // Define diagonal stripes in the colours of the baseline and the outbreak, a little darker than the areas so they can be told apart.
  parts.push(`<defs><pattern id="hatch" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="14" height="14" fill="${HATCH_BASELINE_COLOUR}"/><rect width="7" height="14" fill="${HATCH_OUTBREAK_COLOUR}"/></pattern></defs>`);
  // Mark the baseline weeks when the year has them.
  if (view.baseline) {
    // Draw them as a light blue area.
    parts.push(`<rect x="${x(view.baseline.firstDay)}" y="${top}" width="${x(view.baseline.lastDay) - x(view.baseline.firstDay)}" height="${height - top - bottom}" fill="${BASELINE_COLOUR}"/>`);
  }
  // Go through the outbreaks.
  for (const outbreak of view.outbreaks) {
    // Draw the outbreak as a grey area.
    parts.push(`<rect x="${x(outbreak.firstDay)}" y="${top}" width="${x(outbreak.lastDay) - x(outbreak.firstDay)}" height="${height - top - bottom}" fill="${OUTBREAK_COLOUR}"/>`);
    // Go on with the next outbreak when the year has no baseline weeks to overlap with.
    if (!view.baseline) continue;
    // Find the first day that belongs to both the outbreak and the baseline.
    const overlapFirst = Math.max(outbreak.firstDay, view.baseline.firstDay);
    // Find the last such day.
    const overlapLast = Math.min(outbreak.lastDay, view.baseline.lastDay);
    // Draw the shared days hatched in both colours.
    if (overlapFirst < overlapLast) parts.push(`<rect x="${x(overlapFirst)}" y="${top}" width="${x(overlapLast) - x(overlapFirst)}" height="${height - top - bottom}" fill="url(#hatch)"/>`);
  }
  // Go through the round values of the left axis.
  for (const tick of leftAxis.ticks) {
    // Draw a light grid line.
    parts.push(`<line x1="${left}" x2="${width - right}" y1="${leftAxis.position(tick)}" y2="${leftAxis.position(tick)}" stroke="#e0e0e0"/>`);
    // Write the value in the colour of the wastewater line.
    parts.push(`<text x="${left - 8}" y="${leftAxis.position(tick) + 4}" text-anchor="end" fill="${WASTEWATER_COLOUR}">${tick.toLocaleString("en-GB")}</text>`);
  }
  // Go through the round values of the right axis and write them in the colour of the cases line.
  for (const tick of rightAxis.ticks) parts.push(`<text x="${width - right + 8}" y="${rightAxis.position(tick) + 4}" fill="${CASES_COLOUR}">${tick.toLocaleString("en-GB")}</text>`);
  // Add the months and the x axis.
  parts.push(monthAxis(x, height, bottom, left, right));
  // Name the left axis.
  parts.push(`<text transform="translate(16 ${(top + height - bottom) / 2}) rotate(-90)" text-anchor="middle" font-weight="600" fill="${WASTEWATER_COLOUR}">Virus in wastewater (gene copies per litre)</text>`);
  // Name the right axis.
  parts.push(`<text transform="translate(${width - 8} ${(top + height - bottom) / 2}) rotate(-90)" text-anchor="middle" font-weight="600" fill="${CASES_COLOUR}">Reported cases per 100,000 people</text>`);
  // Draw the alarm threshold as one dashed grey line per season, because every season has its own baseline.
  for (const threshold of view.thresholds) parts.push(polylines(threshold, x, alarmAxis.position, `stroke="${SECONDARY_TEXT}" stroke-width="1.5" stroke-dasharray="6 3"`, 366));
  // Draw the reported cases.
  parts.push(polylines(view.cases, x, rightAxis.position, `stroke="${CASES_COLOUR}" stroke-width="2.5" stroke-linejoin="round"`));
  // Draw their prediction dotted.
  parts.push(polylines(view.casesPrediction, x, rightAxis.position, `stroke="${CASES_COLOUR}" stroke-width="2.5" stroke-dasharray="3 3"`));
  // Draw the wastewater.
  parts.push(polylines(view.wastewater, x, leftAxis.position, `stroke="${WASTEWATER_COLOUR}" stroke-width="2.5" stroke-linejoin="round"`));
  // Draw its prediction dotted.
  parts.push(polylines(view.wastewaterPrediction, x, leftAxis.position, `stroke="${WASTEWATER_COLOUR}" stroke-width="2.5" stroke-dasharray="3 3"`));
  // Go through the alarms of the year.
  for (const alarm of view.alarms) {
    // Draw a red vertical line in the week of the alarm.
    parts.push(`<line x1="${x(alarm.day)}" x2="${x(alarm.day)}" y1="${top - 8}" y2="${height - bottom}" stroke="${ALARM_COLOUR}" stroke-width="1.5"/>`);
    // Mark the value that raised the alarm.
    parts.push(`<circle cx="${x(alarm.day)}" cy="${alarmAxis.position(alarm.value)}" r="5" fill="${ALARM_COLOUR}" stroke="#ffffff" stroke-width="2"/>`);
    // Write the week above the line, centred on it.
    parts.push(`<text x="${x(alarm.day)}" y="16" text-anchor="middle" font-weight="600" fill="${ALARM_COLOUR}">&#9650; ${alarm.title}</text>`);
  }
  // Wrap the parts in one SVG element that scales with the page.
  return `<svg viewBox="0 0 ${width} ${height}" font-size="13" font-family="inherit" role="img" aria-label="${view.ariaLabel}">${parts.join("")}</svg>`;
}


// -----------------------------------------------------------------------------
// 6. Writing the page
// -----------------------------------------------------------------------------

// Define a function that fills every element marked with data-field="name" with its text.
function fillFields(fields) {
  // Go through the fields.
  for (const [name, text] of Object.entries(fields)) {
    // Go through every element with this field name.
    for (const element of document.querySelectorAll(`[data-field="${name}"]`)) element.innerHTML = text;
  }
}

// Define a function that lists the calendar years that can be shown: those with weeks in a season with enough baseline data, newest first.
function shownYears(data, settings) {
  // Take the weeks of the signal the alarm uses.
  const weeks = signalWeeks(data, settings);
  // Start an empty list for the years.
  const years = [];
  // Go through the weeks.
  for (const row of weeks) {
    // Read the calendar year.
    const year = Number(row.weekEnd.slice(0, 4));
    // Skip years that are already in the list.
    if (years.includes(year)) continue;
    // Keep the year when the baseline of this week's season has enough weeks with data.
    if (fitBaseline(weeks, seasonOfWeek(row.label, settings), settings).nWeeks >= data.fixed.min_baseline_weeks) years.unshift(year);
  }
  // Return the years.
  return years;
}

// Define a function that lists the outbreaks of one year with the days to shade.
function outbreaksOfYear(results, year) {
  // Start an empty list.
  const shown = [];
  // Go through the seasons.
  for (const result of results) {
    // Skip seasons in which the reported cases never reached the outbreak severity.
    if (result.outbreak.first === null) continue;
    // Take the first week that reaches the severity.
    const first = result.outbreak.first;
    // Take the last week that reaches it.
    const last = result.outbreak.last;
    // Skip outbreaks outside the year.
    if (Number(first.weekEnd.slice(0, 4)) > year || Number(last.weekEnd.slice(0, 4)) < year) continue;
    // Check whether the outbreak began the year before.
    const beganBefore = Number(first.weekEnd.slice(0, 4)) < year;
    // Check whether it goes on after the year.
    const endsAfter = Number(last.weekEnd.slice(0, 4)) > year;
    // Keep the days within the year.
    shown.push({ firstDay: beganBefore ? 1 : dayOfYear(first.weekEnd), lastDay: endsAfter ? 366 : dayOfYear(last.weekEnd) });
  }
  // Return the outbreaks.
  return shown;
}

// Define a function that counts the weeks from the outbreak to the alarm of a season (negative = the alarm came first).
function delayWeeks(result) {
  // There is nothing to compare without an alarm or without an outbreak.
  if (result.alarmIndex === null || result.outbreak.first === null) return null;
  // Count the weeks between the two dates.
  return Math.round((new Date(result.season[result.alarmIndex].weekEnd) - new Date(result.outbreak.first.weekEnd)) / 86400000 / 7);
}

// Define a function that checks the baseline weeks after a season for a false alarm, as iteration 2 does (mirrors real_runs and make_matrix).
function hasFalseAlarm(weeks, result, settings) {
  // Read the year of these baseline weeks.
  const year = result.seasonYear + 1;
  // Say that it is unknown while they are not over.
  if (weeks[weeks.length - 1].label <= weekLabel(year, settings.baseline_last_week)) return null;
  // Take the baseline weeks.
  const summer = rowsBetween(weeks, weekLabel(year, settings.baseline_first_week), weekLabel(year, settings.baseline_last_week));
  // Express them in the noise units of the season before.
  const zValues = summer.map((row) => (row.log - result.baseline.baselineMean) / result.baseline.noiseSd);
  // Start the detector again and check whether it raises an alarm, which is false because there should be no wave.
  return SEASON_DETECTORS[settings.method](zValues, result.threshold, result.shiftSd) !== null;
}

// Define a function that fills the matrix of iteration 2 for the chosen settings: every method on every signal.
function compareMethods(data, settings, seriesList) {
  // Collect the reported cases, which define the outbreak.
  const cases = combinedCases(data, settings.virus.split(","));
  // Start an empty list for the cells: one entry per method and signal.
  const entries = [];
  // Go through the methods.
  for (const method of Object.keys(SEASON_DETECTORS)) {
    // Go through the signals.
    for (const signal of data.fixed.signals) {
      // Replace the method and the signal, and keep every other setting.
      const chosen = { ...settings, method: method, signal: signal };
      // Take the weeks of the signal.
      const weeks = signalWeeks(data, chosen);
      // Run every season.
      const results = runAllSeasons(weeks, chosen, seriesList, data.fixed);
      // Start an empty dict from season to delay.
      const delays = {};
      // Start an empty dict from season to whether a false alarm followed.
      const falseAlarms = {};
      // Go through the seasons.
      for (const result of results) {
        // Find the outbreak of the season.
        result.outbreak = outbreakOfSeason(cases, result.seasonYear, chosen, data);
        // Store the weeks from the outbreak to the alarm.
        delays[result.seasonYear] = delayWeeks(result);
        // Check the baseline weeks after the season.
        falseAlarms[result.seasonYear] = hasFalseAlarm(weeks, result, chosen);
      }
      // Keep the entry.
      entries.push({ method: method, signal: signal, delays: delays, falseAlarms: falseAlarms });
    }
  }
  // Return the entries.
  return entries;
}

// Define a function that writes the results of the chosen year as a table with one line per method.
function fillComparison(data, settings, seriesList) {
  // Compute the results of every method, signal and season.
  const entries = compareMethods(data, settings, seriesList);
  // Write the signals above their two columns.
  const signals = data.fixed.signals.map((signal) => `<th colspan="2">${signal}</th>`).join("");
  // Write the names of the two columns under every signal.
  const columns = data.fixed.signals.map(() => "<th>Delay (weeks)</th><th>False alarms</th>").join("");
  // Start an empty list for the lines.
  const lines = [];
  // Go through the methods.
  for (const method of Object.keys(SEASON_DETECTORS)) {
    // Start the line with the name of the method.
    let line = `<td>${method}</td>`;
    // Go through the two entries of this method, one per signal.
    for (const entry of entries.filter((candidate) => candidate.method === method)) {
      // Mark the cells of the chosen method and signal.
      const mark = method === settings.method && entry.signal === settings.signal ? ' class="chosen"' : "";
      // Take the delay of the season that starts in the chosen year; it is missing when the signal has no such season.
      const delay = entry.delays[settings.year] ?? null;
      // Write it with its sign, or a dash without an alarm or an outbreak.
      line += `<td${mark}>${delay === null ? "–" : (delay > 0 ? "+" : delay < 0 ? "−" : "") + Math.abs(delay)}</td>`;
      // Take the result of the baseline weeks of the chosen year, which follow the season of the year before.
      const falseAlarm = entry.falseAlarms[settings.year - 1] ?? null;
      // Write the number of false alarms, 0 or 1 because the detector stops at its first alarm, or a dash when it is unknown.
      line += `<td${mark}>${falseAlarm === null ? "–" : Number(falseAlarm)}</td>`;
    }
    // Keep the line.
    lines.push(`<tr>${line}</tr>`);
  }
  // Write the table into the page.
  fillFields({ comparison_head: `<tr><th rowspan="2">Method</th>${signals}</tr><tr>${columns}</tr>`, comparison_rows: lines.join("") });
}

// Define a function that computes everything for the chosen settings and writes the page.
function render(data, settings, seriesList) {
  // List the ticked viruses.
  const virusNames = settings.virus.split(",");
  // Join their short names, such as "Flu + RSV".
  const shortName = virusNames.map((name) => data.viruses[name].short_name).join(" + ");
  // Prepare the weeks of every ticked virus and combine them into one curve.
  const weeks = combineViruses(virusNames.map((name) => prepareWeeks(data.viruses[name].weeks)));
  // Name the ticked viruses in the settings sentence.
  document.getElementById("virus-summary").textContent = shortName;
  // Add up the estimated reported cases per 100,000 people of the ticked viruses (computed by build_site.py).
  const casesPer100k = virusNames.reduce((total, name) => total + data.viruses[name].cases_per_100k, 0);
  // Collect the reported cases of the ticked viruses.
  const cases = combinedCases(data, virusNames);
  // Take the newest reported week.
  const newestCases = cases[cases.length - 1];
  // Fill the box of the reported cases with the estimate.
  fillFields({ cases_label: `${shortName} cases now`, cases_value: `${casesPer100k < 10 ? casesPer100k.toFixed(1) : Math.round(casesPer100k)} <span class="figure-unit">per 100,000</span>` });
  // Write the day of the newest wastewater data into its source box.
  fillFields({ published_wastewater: readableDate(weeks[weeks.length - 1].published) });
  // Write the day of the newest case numbers of every virus into its source box.
  for (const virus of Object.values(data.viruses)) fillFields({ [`published_${virus.short_name}`]: readableDate(virus.cases_published) });
  // Take the weeks of the signal the alarm uses.
  const alarmWeeks = signalWeeks(data, settings);
  // Check whether these are the reported cases.
  const alarmUsesCases = settings.signal === "Reported cases";
  // Name the signal in the box of the level.
  fillFields({ level_label: alarmUsesCases ? "Case level now" : "Virus level now" });
  // Run every season with enough baseline data.
  const results = runAllSeasons(alarmWeeks, settings, seriesList, data.fixed);
  // Start an empty list for the outbreaks of all seasons, also those without enough data for an alarm.
  const outbreakSeasons = [];
  // Find the outbreak of every season with reported cases, up to the newest one.
  for (let seasonYear = data.fixed.first_outbreak_season; seasonYear <= seasonOfWeek(newestCases.label, settings); seasonYear++) outbreakSeasons.push({ outbreak: outbreakOfSeason(cases, seasonYear, settings, data) });
  // Find the outbreak of every season in the reported cases, whichever signal the alarm uses.
  for (const result of results) result.outbreak = outbreakOfSeason(cases, result.seasonYear, settings, data);
  // Find the box of the outbreak status.
  const statusFigure = document.getElementById("status-figure");
  // Show a message when the current season has too little data for a baseline.
  if (results.length === 0 || seasonOfWeek(alarmWeeks[alarmWeeks.length - 1].label, settings) !== results[results.length - 1].seasonYear) {
    // Remove the status colours.
    statusFigure.className = "figure";
    // Write a dash into the boxes without a result.
    fillFields({ status_label: `${shortName} status now`, status_value: "–", level_now: "–", comparison_head: "", comparison_rows: "" });
    // Remove the chart.
    document.getElementById("chart").innerHTML = "";
    // Stop here.
    return;
  }
  // Take the current season.
  const current = results[results.length - 1];
  // Take the newest week.
  const newest = weeks[weeks.length - 1];
  // Read the newest level.
  const newestLevel = current.levels[current.levels.length - 1];
  // Check whether the current season has an alarm.
  const hasAlarm = current.alarmIndex !== null;
  // Take the outbreak of the current season.
  const outbreak = current.outbreak;
  // Start with the normal situation: no alarm in this season, or its outbreak is over.
  let status = { name: "Normal situation", icon: "&#9679;", style: "figure-quiet" };
  // An outbreak is coming when there is an alarm, but the reported cases have not reached the outbreak severity yet.
  if (hasAlarm && outbreak.first === null) status = { name: "Upcoming outbreak", icon: "&#9670;", style: "figure-upcoming" };
  // There is an outbreak when the newest week of reported cases reaches the outbreak severity.
  if (outbreak.first !== null && outbreak.last.label === newestCases.label) status = { name: "Current outbreak", icon: "&#9650;", style: "figure-alarm" };
  // Colour the box, always together with an icon.
  statusFigure.className = `figure ${status.style}`;
  // List the settings with one evaluated value in iteration 2, which compared all methods.
  const evaluatedSettings = ["virus", "arl0_weeks", "trend_weeks_used", "severity"];
  // Show a note when one of them differs from the evaluated value.
  document.getElementById("custom-note").hidden = evaluatedSettings.every((name) => String(settings[name]) === String(data.defaults[name]));
  // Read the day on which the newest reported cases were published.
  const casesPublished = data.viruses[virusNames[0]].cases_published;
  // Fill every text field of the page.
  fillFields({
    status_label: `${shortName} status now`,
    updated_value: daysAgoText(newest.published > casesPublished ? newest.published : casesPublished),
    status_value: `<span class="figure-icon" aria-hidden="true">${status.icon}</span> ${status.name}`,
    level_now: readableLevel(newestLevel),
  });
  // Fill the comparison of all methods and signals.
  fillComparison(data, settings, seriesList);
  // Check whether the chosen year is the newest one, the only one with a prediction.
  const isNewestYear = settings.year === Number(newest.weekEnd.slice(0, 4));
  // Show the trend setting only then.
  document.getElementById("trend-setting").hidden = !isNewestYear;
  // Show the prediction in the legend only for the newest year.
  for (const entry of document.querySelectorAll(".prediction-legend")) entry.hidden = !isNewestYear;
  // Predict the wastewater for the rest of the year, starting at the newest week so the dotted line joins the curve.
  const wastewaterPrediction = [newest, ...predictRestOfYear(weeks, settings.trend_weeks_used)];
  // Start an empty list for the alarms of the year.
  const alarms = [];
  // Go through the seasons.
  for (const result of results) {
    // Skip seasons without an alarm.
    if (result.alarmIndex === null) continue;
    // Take the week of the alarm.
    const row = result.season[result.alarmIndex];
    // Keep the alarm when it lies in the chosen year.
    if (Number(row.weekEnd.slice(0, 4)) === settings.year) alarms.push({ day: dayOfYear(row.weekEnd), value: row.value, title: `week ${Number(row.label.slice(6))}` });
  }
  // Find the week with the most cases, to measure how many cases per 100,000 people one case stands for.
  const largestWeek = cases.reduce((largest, row) => (row.count > largest.count ? row : largest));
  // Collect the alarm threshold of the year, one list per season.
  const thresholds = results.map((result) => pointsOfYear(thresholdRows(result, settings, largestWeek.value / largestWeek.count), settings.year)).filter((points) => points.length > 0);
  // Continue the newest one in the newest year; the jump rule cannot, because it needs the week before.
  if (isNewestYear && settings.method !== "Jump rule") {
    // Find the last week of the current season, where its threshold stops being valid.
    const seasonEnd = wednesdayOfWeek(weekLabel(current.seasonYear + 1, settings.baseline_last_week));
    // Take the list of the current season.
    const points = thresholds[thresholds.length - 1];
    // Continue it to this week, or to 31 December when the season goes on after the year.
    points.push({ day: Number(seasonEnd.slice(0, 4)) === settings.year ? dayOfYear(seasonEnd) : 365, value: points[points.length - 1].value });
  }
  // Start without baseline weeks to mark.
  let baseline = null;
  // Mark the baseline weeks when they are used for the season that starts in the chosen year.
  if (results.some((result) => result.seasonYear === settings.year)) {
    // Find the Monday of the first week; week 1 can begin in the year before.
    const firstDate = addDays(wednesdayOfWeek(weekLabel(settings.year, settings.baseline_first_week)), -2);
    // Find the Sunday of the last week.
    const lastDate = addDays(wednesdayOfWeek(weekLabel(settings.year, settings.baseline_last_week)), 4);
    // Keep the days.
    baseline = { firstDay: Number(firstDate.slice(0, 4)) < settings.year ? 1 : dayOfYear(firstDate), lastDay: dayOfYear(lastDate) };
  }
  // Find the outbreaks of the year.
  const outbreaks = outbreaksOfYear(outbreakSeasons, settings.year);
  // Draw the chart.
  document.getElementById("chart").innerHTML = drawChart({
    pageWidth: document.getElementById("chart").clientWidth,
    wastewater: pointsOfYear(weeks, settings.year),
    wastewaterPrediction: isNewestYear ? pointsOfYear(wastewaterPrediction, settings.year) : [],
    cases: pointsOfYear(cases, settings.year),
    casesPrediction: isNewestYear ? pointsOfYear(combinedCasePrediction(data, virusNames, settings.trend_weeks_used), settings.year) : [],
    thresholds: thresholds,
    alarmUsesCases: alarmUsesCases,
    baseline: baseline,
    alarms: alarms,
    outbreaks: outbreaks,
    ariaLabel: `Line chart of ${shortName} in ${settings.year}: virus in wastewater on the left axis, reported cases per 100,000 people on the right axis, the alarm threshold, the alarm and the outbreaks.`,
  });
}


// -----------------------------------------------------------------------------
// 7. Starting the page
// -----------------------------------------------------------------------------

// Define a function that corrects a typed number: empty becomes the default, and the value stays within its limits.
function correctNumber(input) {
  // Read the typed number, or the default when nothing valid was typed.
  const typed = input.value === "" ? Number(input.defaultValue) : Number(input.value);
  // Keep it between the smallest and the largest value.
  const limited = Math.min(Math.max(typed, Number(input.min)), Number(input.max));
  // Write it back as a whole number, or with at most two decimals when the field allows decimals.
  input.value = input.step === "1" ? Math.round(limited) : Math.round(limited * 100) / 100;
}

// Define a function that reads the settings sentence.
function readSettings(form, data) {
  // Read the fixed values of the method.
  const fixed = data.fixed;
  // Start with the defaults, which hold the baseline weeks, because the sentence does not change them.
  const settings = { ...data.defaults };
  // Find the unit of the false-alarm budget.
  const unit = form.elements.false_alarm_unit;
  // Allow the same longest budget in both units.
  form.elements.false_alarm_number.max = unit.value === "year" ? fixed.max_false_alarm_years : 12 * fixed.max_false_alarm_years;
  // Go through the number fields.
  for (const input of form.querySelectorAll('input[type="number"]')) {
    // Correct the typed value.
    correctNumber(input);
    // Store it.
    settings[input.name] = Number(input.value);
  }
  // Write "year" or "years" to match the number.
  for (const option of unit.options) option.textContent = settings.false_alarm_number === 1 ? option.value : `${option.value}s`;
  // Turn the budget into weeks, the unit of the ARL0.
  settings.arl0_weeks = Math.round(settings.false_alarm_number * (unit.value === "year" ? fixed.weeks_per_year : fixed.weeks_per_year / 12));
  // Go through the drop-down lists and store each value as a number or as text.
  for (const select of form.querySelectorAll("select")) settings[select.name] = NUMBER_SETTINGS.includes(select.name) ? Number(select.value) : select.value;
  // Join the ticked viruses, in the order of the list, with commas.
  settings.virus = [...form.querySelectorAll('input[name="virus"]:checked')].map((box) => box.value).join(",");
  // Return the settings.
  return settings;
}

// Define a function that starts the page.
function start() {
  // Read the data written into the page by build_site.py.
  const data = JSON.parse(document.getElementById("data").textContent);
  // Find the settings sentence.
  const form = document.getElementById("settings");
  // Read settings from the address, so a chosen view can be shared as a link.
  const address = new URLSearchParams(window.location.search);
  // Go through the drop-down lists.
  for (const select of form.querySelectorAll("select")) {
    // Use the value from the address when it is one of the choices.
    if (address.has(select.name) && [...select.options].some((option) => option.value === address.get(select.name))) select.value = address.get(select.name);
  }
  // Go through the number fields and use the values from the address; readSettings corrects them when needed.
  for (const input of form.querySelectorAll('input[type="number"]')) if (address.has(input.name)) input.value = address.get(input.name);
  // Find the virus tick boxes.
  const virusBoxes = [...form.querySelectorAll('input[name="virus"]')];
  // Tick the viruses named in the address, when at least one of them exists.
  if (address.has("virus") && virusBoxes.some((box) => address.get("virus").split(",").includes(box.value))) {
    // Tick exactly the named viruses.
    for (const box of virusBoxes) box.checked = address.get("virus").split(",").includes(box.value);
  }
  // Find the drop-down of the viruses.
  const picker = document.getElementById("virus-picker");
  // Close it when the visitor clicks anywhere else on the page.
  document.addEventListener("click", (event) => { if (!picker.contains(event.target)) picker.open = false; });
  // Simulate the outbreak-free series once.
  const seriesList = makeCalibrationSeries(data.fixed);
  // Define what happens when a setting changes.
  const update = () => {
    // Read the settings.
    const settings = readSettings(form, data);
    // List the years with data for the ticked viruses.
    const years = shownYears(data, settings);
    // Switch off every other year in the drop-down list.
    for (const option of form.elements.year.options) option.disabled = !years.includes(Number(option.value));
    // Show the newest year when the chosen one has no data.
    if (years.length > 0 && !years.includes(settings.year)) settings.year = years[0];
    // Write the year into the drop-down list.
    form.elements.year.value = settings.year;
    // Start an empty address query.
    const query = new URLSearchParams();
    // Put only settings that differ from the default into the address; the weeks of the ARL0 follow from the number and the unit.
    for (const [name, value] of Object.entries(settings)) if (name !== "arl0_weeks" && String(value) !== String(data.defaults[name])) query.set(name, value);
    // Update the address without reloading the page.
    window.history.replaceState(null, "", query.toString() ? `?${query}` : window.location.pathname);
    // Compute and write the page.
    render(data, settings, seriesList);
  };
  // Update when a setting changes.
  form.addEventListener("change", (event) => {
    // Keep at least one virus ticked: tick the last one again when it is unticked.
    if (event.target.name === "virus" && !virusBoxes.some((box) => box.checked)) event.target.checked = true;
    // Compute and write the page.
    update();
  });
  // Update when the page becomes narrow or wide, for example when a phone is turned, so the chart fits again.
  window.matchMedia("(max-width: 720px)").addEventListener("change", update);
  // Update after the reset button has restored the defaults.
  form.addEventListener("reset", () => setTimeout(update, 0));
  // Write the page for the first time.
  update();
}

// Start the page once it is loaded, when running in a browser.
if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", start);


// -----------------------------------------------------------------------------
// 8. Command-line check used by the tests
// -----------------------------------------------------------------------------

// Run the check only when this file is started with node.
if (typeof module !== "undefined" && require.main === module) {
  // Read the data file named on the command line.
  const data = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8"));
  // Use the default settings, optionally with other viruses (names joined with commas), another method, another signal and another severity.
  const settings = { ...data.defaults, virus: process.argv[3] || data.defaults.virus, method: process.argv[4] || data.defaults.method, signal: process.argv[5] || data.defaults.signal, severity: Number(process.argv[6] || data.defaults.severity) };
  // Prepare the weeks of every virus and combine them.
  const weeks = combineViruses(settings.virus.split(",").map((name) => prepareWeeks(data.viruses[name].weeks)));
  // Run every season.
  const results = runAllSeasons(signalWeeks(data, settings), settings, makeCalibrationSeries(data.fixed), data.fixed);
  // Find the outbreak of every season.
  for (const result of results) result.outbreak = outbreakOfSeason(combinedCases(data, settings.virus.split(",")), result.seasonYear, settings, data);
  // Collect alarm week, outbreak week, threshold and levels of every season.
  const seasons = results.map((result) => ({ season: result.seasonYear, alarm_week: result.alarmIndex === null ? null : result.season[result.alarmIndex].label, outbreak_week: result.outbreak.first === null ? null : result.outbreak.first.label, threshold: result.threshold, levels: result.levels }));
  // Collect the prediction to 31 December.
  const prediction = predictRestOfYear(weeks, settings.trend_weeks_used).map((row) => [row.label, row.weekEnd, row.value]);
  // Collect the predicted reported cases.
  const casesPrediction = combinedCasePrediction(data, settings.virus.split(","), settings.trend_weeks_used).map((row) => [row.label, row.value]);
  // Print everything as JSON.
  // Fill the matrix of all methods and signals.
  const matrix = compareMethods(data, settings, makeCalibrationSeries(data.fixed));
  // Print everything.
  console.log(JSON.stringify({ matrix: matrix, seasons: seasons, prediction: prediction, cases_prediction: casesPrediction }));
}
