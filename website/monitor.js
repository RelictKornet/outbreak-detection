// =============================================================================
// Website: running the outbreak detector in the browser
// -----------------------------------------------------------------------------
// What this file does:
//   Runs the method of iteration 2 on the weekly wastewater data inside the page,
//   with the viruses, method and settings the visitor picks in the settings bar, and
//   writes the key figures, the two charts (virus in wastewater and reported
//   cases, January to December, each with its prediction to 31 December; the
//   case prediction is computed by build_site.py with shared/case_estimate.py)
//   and the track record. Every step of the method mirrors a function
//   in shared/season_monitor.py, shared/detectors.py or shared/calibration.py
//   (named in the comments); tests/test_website_monitor.py checks that both give
//   the same alarms and predictions for every method, also for combined viruses.
//
// Agenda:
//   1. Colours and settings
//   2. Random numbers for the calibration
//   3. The method (mirrors the Python code)
//   4. Dates and texts
//   5. Drawing the charts
//   6. Writing the page
//   7. Starting the page
//   8. Command-line check used by the tests
//
// How to use:
//   Loaded by website/public/index.html. For the tests: node website/monitor.js <data.json> [virus,virus,...] [method]
// =============================================================================


// -----------------------------------------------------------------------------
// 1. Colours and settings
// -----------------------------------------------------------------------------

// Set the colour of the current year and the prediction (blue, first colour of the chart palette).
const CURRENT_COLOUR = "#257de0";
// Set the colours of earlier years in a fixed order, oldest year first (next colours of the chart palette).
const EARLIER_COLOURS = ["#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
// Set the colour of secondary text, axes and the dashed alarm level.
const SECONDARY_TEXT = "#666666";
// Set the colour of main text.
const PRIMARY_TEXT = "#191919";
// List the settings that hold numbers (virus and method hold text).
const NUMBER_SETTINGS = ["arl0_weeks", "outbreak_factor", "baseline_first_week", "baseline_last_week", "trend_weeks_used"];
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
function seasonOfWeek(label, fixed) {
  // Read the year.
  const year = Number(label.slice(0, 4));
  // Read the week.
  const week = Number(label.slice(6));
  // Weeks from the first season week on belong to the season of the same year, earlier weeks to the one before.
  return week >= fixed.season_first_week ? year : year - 1;
}

// Define a function that fits the outbreak-free level and noise from the summer before a season (mirrors fit_baseline).
function fitBaseline(weeks, seasonYear, settings) {
  // Take the summer weeks of the season's start year.
  const summer = rowsBetween(weeks, weekLabel(seasonYear, settings.baseline_first_week), weekLabel(seasonYear, settings.baseline_last_week));
  // Compute the mean log10 value of the summer.
  const baselineMean = summer.reduce((total, row) => total + row.log, 0) / summer.length;
  // Start an empty list for the week-to-week changes.
  const changes = [];
  // Go through the summer weeks from the second one.
  for (let index = 1; index < summer.length; index++) {
    // Keep the change from the week before.
    changes.push(summer[index].log - summer[index - 1].log);
  }
  // Compute the mean change.
  const meanChange = changes.reduce((total, change) => total + change, 0) / changes.length;
  // Compute the sample standard deviation of the changes (ddof = 1, as numpy in the Python code).
  const changeSd = Math.sqrt(changes.reduce((total, change) => total + (change - meanChange) ** 2, 0) / (changes.length - 1));
  // A change is the difference of two noisy weeks, so the noise of one week is its standard deviation divided by sqrt(2).
  return { baselineMean: baselineMean, noiseSd: changeSd / Math.SQRT2, nWeeks: summer.length };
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
function calibrateThreshold(detector, shiftSd, arl0Target, seriesList, fixed) {
  // Start the search at zero.
  let low = 0;
  // Set the upper end.
  let high = fixed.max_cusum_threshold;
  // Estimate the ARL0 at the lower end.
  const arl0Low = estimateArl0(detector, low, shiftSd, seriesList);
  // Return zero when it already meets the budget.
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
  // Fit the summer level and noise.
  const baseline = fitBaseline(weeks, seasonYear, settings);
  // Take the detector of the chosen method.
  const detector = SEASON_DETECTORS[settings.method];
  // Express the rise the CUSUM is tuned for in noise units; the other detectors do not use it.
  const shiftSd = Math.log10(settings.outbreak_factor) / baseline.noiseSd;
  // Calibrate the threshold to the false-alarm budget.
  const calibration = calibrateThreshold(detector, shiftSd, settings.arl0_weeks, seriesList, fixed);
  // Take the weeks of the season, from the first season week to the week before it in the next year.
  const season = rowsBetween(weeks, weekLabel(seasonYear, fixed.season_first_week), weekLabel(seasonYear + 1, fixed.season_first_week - 1));
  // Start an empty list for the standardised values.
  const zValues = [];
  // Start an empty list for the levels.
  const levels = [];
  // Go through the season's weeks.
  for (const row of season) {
    // Standardise the log value with the summer level and noise.
    zValues.push((row.log - baseline.baselineMean) / baseline.noiseSd);
    // Express the value as a multiple of the summer level.
    levels.push(10 ** (row.log - baseline.baselineMean));
  }
  // Find the first alarm.
  const alarmIndex = calibration.threshold === null ? null : detector(zValues, calibration.threshold, shiftSd);
  // Return everything about the season.
  return { seasonYear: seasonYear, baseline: baseline, shiftSd: shiftSd, threshold: calibration.threshold, arl0: calibration.arl0, season: season, levels: levels, alarmIndex: alarmIndex };
}

// Define a function that runs every season whose summer has enough data.
function runAllSeasons(weeks, settings, seriesList, fixed) {
  // Find the season of the first week.
  const firstSeason = seasonOfWeek(weeks[0].label, fixed);
  // Find the season of the newest week.
  const lastSeason = seasonOfWeek(weeks[weeks.length - 1].label, fixed);
  // Start an empty list for the results.
  const results = [];
  // Go through the seasons.
  for (let seasonYear = firstSeason; seasonYear <= lastSeason; seasonYear++) {
    // Run the season only when its summer has enough weeks with data.
    if (fitBaseline(weeks, seasonYear, settings).nWeeks >= fixed.min_baseline_weeks) {
      // Keep the result.
      results.push(runSeason(weeks, seasonYear, settings, seriesList, fixed));
    }
  }
  // Return the results, oldest season first.
  return results;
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

// Define a function that returns the day of the year of a date (1 January = 1).
function dayOfYear(isoDate) {
  // Count the days since 1 January of the same year.
  return (Date.UTC(Number(isoDate.slice(0, 4)), Number(isoDate.slice(5, 7)) - 1, Number(isoDate.slice(8, 10))) - Date.UTC(Number(isoDate.slice(0, 4)), 0, 1)) / 86400000 + 1;
}

// Define a function that writes a season such as 2026 as "2026/27".
function seasonName(seasonYear) {
  // Join the start year and the last two digits of the next year.
  return `${seasonYear}/${String(seasonYear + 1).slice(2)}`;
}

// Define a function that writes a week label as "week 46/2026".
function readableWeek(label) {
  // Put the week first and the year second, as in RKI reports.
  return `week ${Number(label.slice(6))}/${label.slice(0, 4)}`;
}

// Define a function that writes a date such as "2026-12-23" as "23 Dec 2026" (or "23 Dec" without the year).
function readableDate(isoDate, withYear = true) {
  // Read the date as a day in UTC.
  const day = new Date(isoDate + "T00:00:00Z");
  // Choose day and month, and the year when wanted.
  const parts = withYear ? { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" } : { day: "numeric", month: "short", timeZone: "UTC" };
  // Write the date.
  return day.toLocaleDateString("en-GB", parts);
}

// Define a function that writes a multiple of the summer level with a sensible number of digits.
function readableLevel(level) {
  // Use one decimal below 10 and none from 10 on.
  return level < 10 ? `${level.toFixed(1)}×` : `${Math.round(level)}×`;
}


// -----------------------------------------------------------------------------
// 5. Drawing the charts
// -----------------------------------------------------------------------------

// Define a function that returns the colour of a calendar year, the same whichever viruses are ticked.
function yearColour(year, palette) {
  // The current year is always blue.
  if (year === palette.current) return CURRENT_COLOUR;
  // Earlier years take the next colours in order, counted from the first year with wastewater data.
  return EARLIER_COLOURS[(year - palette.first) % EARLIER_COLOURS.length];
}

// Define a function that writes the month ticks and names below a chart.
function monthAxis(x, height, bottom, left, right) {
  // Start the list of SVG parts.
  const parts = [];
  // Go through the months.
  for (let month = 0; month < 12; month++) {
    // Find the day of the year of the month's first day (in a year with 365 days).
    const firstDay = dayOfYear(`2025-${String(month + 1).padStart(2, "0")}-01`);
    // Draw a short tick at the start of the month.
    parts.push(`<line x1="${x(firstDay)}" x2="${x(firstDay)}" y1="${height - bottom}" y2="${height - bottom + 5}" stroke="${SECONDARY_TEXT}"/>`);
    // Write the month name in the middle of the month.
    parts.push(`<text x="${x(firstDay + 15)}" y="${height - bottom + 20}" text-anchor="middle" fill="${SECONDARY_TEXT}">${MONTHS[month]}</text>`);
  }
  // Draw the x axis.
  parts.push(`<line x1="${left}" x2="${x(366)}" y1="${height - bottom}" y2="${height - bottom}" stroke="${SECONDARY_TEXT}"/>`);
  // Return the parts as one text.
  return parts.join("");
}

// Define a function that collects the points of every calendar year: each week as a multiple of its season's summer level.
function yearLines(results) {
  // Start an empty dict from year to its points.
  const lines = {};
  // Go through the seasons.
  for (const result of results) {
    // Go through the season's weeks.
    for (let index = 0; index < result.season.length; index++) {
      // Find the calendar year of the week's end day.
      const year = Number(result.season[index].weekEnd.slice(0, 4));
      // Start the year's list when needed.
      if (!lines[year]) lines[year] = [];
      // Keep the day of the year, the level and the date.
      lines[year].push({ day: dayOfYear(result.season[index].weekEnd), level: result.levels[index], weekEnd: result.season[index].weekEnd });
    }
  }
  // Return the lines.
  return lines;
}

// Define a function that turns points into SVG polylines, starting a new piece where weeks are missing.
function polylines(points, x, y, attributes) {
  // Start the list of pieces with one empty piece.
  const pieces = [[]];
  // Go through the points.
  for (let index = 0; index < points.length; index++) {
    // Start a new piece when more than a week lies between two points.
    if (index > 0 && points[index].day - points[index - 1].day > 8) pieces.push([]);
    // Add the point to the current piece.
    pieces[pieces.length - 1].push(`${x(points[index].day).toFixed(1)},${y(points[index].level).toFixed(1)}`);
  }
  // Write one polyline per piece.
  return pieces.filter((piece) => piece.length > 0).map((piece) => `<polyline points="${piece.join(" ")}" fill="none" ${attributes}/>`).join("");
}

// Define a function that collects the reported cases per 100,000 people of the ticked viruses, added up week by week.
function combinedCases(data, virusNames) {
  // Start with the weeks of the first virus: label, Sunday and value.
  const sums = new Map(data.viruses[virusNames[0]].cases.map((row) => [row[0], { sunday: row[1], value: row[2] }]));
  // Go through the other ticked viruses.
  for (const name of virusNames.slice(1)) {
    // Look up this virus's values by week label.
    const values = new Map(data.viruses[name].cases.map((row) => [row[0], row[2]]));
    // Go through the weeks kept so far.
    for (const label of [...sums.keys()]) {
      // Add this virus's value, or drop the week when this virus has no value for it.
      if (values.has(label)) sums.get(label).value += values.get(label); else sums.delete(label);
    }
  }
  // Start an empty list for the weeks.
  const weeks = [];
  // Go through the kept weeks, oldest first; each is drawn at its Wednesday, like the wastewater weeks.
  for (const [label, week] of sums) weeks.push({ label: label, wednesday: addDays(week.sunday, -4), value: week.value });
  // Return the weeks.
  return weeks;
}

// Define a function that adds up the predicted reported cases of the ticked viruses, week by week.
function combinedCasePrediction(data, virusNames, weeksUsed) {
  // Start with the predicted weeks of the first virus.
  const sums = new Map(data.viruses[virusNames[0]].cases_prediction[String(weeksUsed)].map((row) => [row[0], { sunday: row[1], value: row[2] }]));
  // Go through the other ticked viruses and add their predicted values (all viruses share the same weeks).
  for (const name of virusNames.slice(1)) for (const row of data.viruses[name].cases_prediction[String(weeksUsed)]) if (sums.has(row[0])) sums.get(row[0]).value += row[2];
  // Start an empty list for the points.
  const points = [];
  // Turn every week into a point at its Wednesday.
  for (const [label, week] of sums) points.push({ day: dayOfYear(addDays(week.sunday, -4)), level: week.value });
  // Return the points, starting at the newest week.
  return points;
}

// Define a function that draws one chart as SVG text: one line per calendar year on a log scale, with the prediction and the alarm.
function drawYearChart(view, hidden, palette) {
  // Set the size of the drawing and its margins.
  const width = 800, height = 400, left = 62, right = 16, top = 14, bottom = 40;
  // List the years, oldest first.
  const years = Object.keys(view.lines).map(Number).sort((a, b) => a - b);
  // Start the list of every value that is drawn, to set the axis range; the alarm level always stays in view.
  const drawn = view.alarmLevel ? [1, view.alarmLevel] : [];
  // Add the values of visible years.
  for (const year of years) if (!hidden.has(String(year))) drawn.push(...view.lines[year].map((point) => point.level));
  // Add the prediction when it is visible.
  if (!hidden.has("prediction")) drawn.push(...view.prediction.map((point) => point.level));
  // Keep one value when every line is hidden, so the axis still has a range.
  if (drawn.length === 0) drawn.push(1);
  // Set the bottom of the log axis a little below the smallest value.
  const yMin = Math.log10(Math.min(...drawn) * 0.85);
  // Set the top of the log axis a little above the largest value.
  const yMax = Math.log10(Math.max(...drawn) * 1.25);
  // Define the position of a day of the year on the x axis (1 January to 31 December).
  const x = (day) => left + ((day - 1) / 365) * (width - left - right);
  // Define the position of a value on the log y axis.
  const y = (level) => top + (1 - (Math.log10(level) - yMin) / (yMax - yMin)) * (height - top - bottom);
  // Start the list of SVG parts.
  const parts = [];
  // Go through round values for the grid.
  for (const tick of [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000]) {
    // Skip ticks outside the axis.
    if (Math.log10(tick) < yMin || Math.log10(tick) > yMax) continue;
    // Draw a light grid line.
    parts.push(`<line x1="${left}" x2="${width - right}" y1="${y(tick)}" y2="${y(tick)}" stroke="#e6e6e6"/>`);
    // Write the tick label with the unit sign of this chart.
    parts.push(`<text x="${left - 8}" y="${y(tick) + 4}" text-anchor="end" fill="${SECONDARY_TEXT}">${tick}${view.tickSuffix}</text>`);
  }
  // Add the months and the x axis.
  parts.push(monthAxis(x, height, bottom, left, right));
  // Name the y axis with its unit.
  parts.push(`<text transform="translate(16 ${(top + height - bottom) / 2}) rotate(-90)" text-anchor="middle" fill="${SECONDARY_TEXT}">${view.yLabel}</text>`);
  // Draw the alarm level when this chart has one.
  if (view.alarmLevel) {
    // Draw it as a dashed grey line.
    parts.push(`<line x1="${left}" x2="${width - right}" y1="${y(view.alarmLevel)}" y2="${y(view.alarmLevel)}" stroke="${SECONDARY_TEXT}" stroke-dasharray="6 3"/>`);
    // Label it in early summer, when the curves are usually low and far below the label.
    parts.push(`<text x="${x(160)}" y="${y(view.alarmLevel) - 5}" text-anchor="middle" font-size="11" fill="${SECONDARY_TEXT}">alarm level ${view.alarmLevel.toFixed(2)}× the summer level</text>`);
  }
  // Start an empty list of the year labels already placed, to keep them from overlapping.
  const placedLabels = [];
  // Go through the years, oldest first, so the current year is drawn on top.
  for (const year of years) {
    // Skip hidden years.
    if (hidden.has(String(year))) continue;
    // Check whether this is the current year.
    const isCurrent = year === palette.current;
    // Draw the year's line.
    parts.push(polylines(view.lines[year], x, y, `stroke="${yearColour(year, palette)}" stroke-width="${isCurrent ? 2.5 : 1.8}" stroke-linejoin="round"`));
    // Label earlier years above their peak; the current year is named by its blue switch above the chart.
    if (!isCurrent) {
      // Find the peak.
      const peak = view.lines[year].reduce((best, point) => (point.level > best.level ? point : best));
      // Keep the label inside the chart when the peak lies at its left or right edge.
      const labelX = Math.min(Math.max(x(peak.day), left + 20), width - right - 20);
      // Start the label just above the peak.
      let labelY = y(peak.level) - 8;
      // Move it up by one line while it would overlap a label placed before.
      while (placedLabels.some((placed) => Math.abs(placed.x - labelX) < 40 && Math.abs(placed.y - labelY) < 18)) labelY -= 16;
      // Remember where this label goes.
      placedLabels.push({ x: labelX, y: labelY });
      // Write the year above the peak.
      parts.push(`<text x="${labelX}" y="${labelY}" text-anchor="middle" fill="${SECONDARY_TEXT}">${year}</text>`);
    }
  }
  // Draw the prediction when there is one and it is visible.
  if (view.prediction.length > 1 && !hidden.has("prediction")) {
    // Draw it dashed in blue.
    parts.push(polylines(view.prediction, x, y, `stroke="${CURRENT_COLOUR}" stroke-width="2.5" stroke-dasharray="3 3"`));
  }
  // Mark the alarm when there is one and its year is visible.
  if (view.alarm && !hidden.has(String(view.alarm.year))) {
    // Find the position of the alarm.
    const alarmX = x(view.alarm.day), alarmY = y(view.alarm.level);
    // Draw a blue dot with a white ring.
    parts.push(`<circle cx="${alarmX}" cy="${alarmY}" r="6" fill="${CURRENT_COLOUR}" stroke="#ffffff" stroke-width="2"/>`);
    // Name the alarm up and to the left of the dot.
    parts.push(`<text x="${alarmX - 10}" y="${alarmY - 24}" text-anchor="end" fill="${PRIMARY_TEXT}">${view.alarm.title}</text>`);
    // Write the week on a second line.
    parts.push(`<text x="${alarmX - 10}" y="${alarmY - 9}" text-anchor="end" fill="${PRIMARY_TEXT}">${readableWeek(view.alarm.label)}</text>`);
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

// Define a function that writes the switches above a chart.
function writeSwitches(boxId, years, palette, hasPrediction, hidden, onChange) {
  // Start the list of switches, newest year first.
  const switches = [];
  // Go through the years, newest first.
  for (const year of [...years].reverse()) {
    // Add a switch with a colour swatch and the year.
    switches.push(`<label><input type="checkbox" value="${year}" ${hidden.has(String(year)) ? "" : "checked"}><span class="swatch" style="background:${yearColour(year, palette)}"></span>${year}</label>`);
  }
  // Add the prediction switch when there is a prediction.
  if (hasPrediction) switches.push(`<label><input type="checkbox" value="prediction" ${hidden.has("prediction") ? "" : "checked"}><span class="swatch swatch-dashed"></span>Prediction</label>`);
  // Find the box of the switches.
  const box = document.getElementById(boxId);
  // Write them.
  box.innerHTML = switches.join("");
  // Go through the checkboxes.
  for (const checkbox of box.querySelectorAll("input")) {
    // Hide or show the line when the checkbox changes, then redraw.
    checkbox.addEventListener("change", () => {
      // Remember the line as hidden when it is switched off.
      if (checkbox.checked) hidden.delete(checkbox.value); else hidden.add(checkbox.value);
      // Redraw.
      onChange();
    });
  }
}

// Define a function that computes everything for the chosen settings and writes the page.
function render(data, settings, seriesList, hidden, view) {
  // List the ticked viruses.
  const virusNames = settings.virus.split(",");
  // Join their short names, such as "Flu + RSV".
  const shortName = virusNames.map((name) => data.viruses[name].short_name).join(" + ");
  // Prepare the weeks of every ticked virus and combine them into one curve.
  const weeks = combineViruses(virusNames.map((name) => prepareWeeks(data.viruses[name].weeks)));
  // Use RKI's official wave starts only for a single virus that has them.
  const officialStarts = virusNames.length === 1 ? data.viruses[virusNames[0]].official_wave_start : {};
  // Find the first year with wastewater data of any virus, so a year keeps its colour whichever viruses are ticked.
  const firstYear = Math.min(...Object.values(data.viruses).map((virus) => Number(virus.weeks[0][1].slice(0, 4))));
  // Keep the colours of the years fixed: the newest year blue, earlier years in palette order from the first year.
  const palette = { first: firstYear, current: Number(weeks[weeks.length - 1].weekEnd.slice(0, 4)) };
  // Show the rise setting only for the CUSUM, the only method that uses it.
  document.getElementById("rise-setting").hidden = settings.method !== "CUSUM";
  // Show only the explanation of the chosen method.
  for (const note of document.querySelectorAll("[data-method-note]")) note.hidden = note.dataset.methodNote !== settings.method;
  // Name the ticked viruses in the settings bar.
  document.getElementById("virus-summary").textContent = shortName;
  // Add up the estimated reported cases per 100,000 people of the ticked viruses (computed by build_site.py).
  const casesPer100k = virusNames.reduce((total, name) => total + data.viruses[name].cases_per_100k, 0);
  // Collect the reported cases of the ticked viruses.
  const cases = combinedCases(data, virusNames);
  // Take the newest reported week.
  const newestCases = cases[cases.length - 1];
  // Fill the box of the reported cases with the estimate and the newest number reported to the RKI.
  fillFields({ cases_reported: `${newestCases.value.toFixed(1)} in ${readableWeek(newestCases.label)}`, cases_label: `${shortName} cases now`, cases_value: `${casesPer100k < 10 ? casesPer100k.toFixed(1) : Math.round(casesPer100k)} <span class="figure-unit">per 100,000</span>`, case_fit_first_week: readableWeek(data.fixed.case_fit_first_week) });
  // Run every season with enough summer data.
  const results = runAllSeasons(weeks, settings, seriesList, data.fixed);
  // Find the alarm box.
  const alarmFigure = document.getElementById("alarm-figure");
  // Show a message when the current season cannot be evaluated with these settings.
  if (results.length === 0 || seasonOfWeek(weeks[weeks.length - 1].label, data.fixed) !== results[results.length - 1].seasonYear) {
    // Remove the alarm colours.
    alarmFigure.className = "figure";
    // Explain in the boxes why there is no result.
    fillFields({ alarm_label: `${shortName} wave alarm`, alarm_value: "–", alarm_note: "the chosen summer weeks contain too little data", level_now: "–", level_note: "" });
    // Stop here.
    return;
  }
  // Take the current season.
  const current = results[results.length - 1];
  // Take the newest week.
  const newest = weeks[weeks.length - 1];
  // Read the newest level.
  const newestLevel = current.levels[current.levels.length - 1];
  // Predict the rest of the year and express it as multiples of the current summer level.
  const prediction = predictRestOfYear(weeks, settings.trend_weeks_used).map((row) => ({ day: dayOfYear(row.weekEnd), weekEnd: row.weekEnd, level: 10 ** (Math.log10(row.value) - current.baseline.baselineMean) }));
  // Start the prediction at the newest week, so the dashed line joins the curve.
  prediction.unshift({ day: dayOfYear(newest.weekEnd), weekEnd: newest.weekEnd, level: newestLevel });
  // Check whether the current season has an alarm.
  const hasAlarm = current.alarmIndex !== null;
  // Colour the alarm box red with an alarm and green without, always together with an icon.
  alarmFigure.className = hasAlarm ? "figure figure-alarm" : "figure figure-quiet";
  // List the settings that iteration 2 did not vary; it evaluated every method, and the rise matters only for the CUSUM.
  const evaluatedSettings = Object.keys(data.defaults).filter((name) => name !== "method" && (name !== "outbreak_factor" || settings.method === "CUSUM"));
  // Show a note when one of them differs from the evaluated value.
  document.getElementById("custom-note").hidden = evaluatedSettings.every((name) => String(settings[name]) === String(data.defaults[name]));
  // Translate the threshold from noise units into a factor: a level for the fixed threshold, a rise within one week for the jump rule.
  const thresholdFactor = 10 ** (current.threshold * current.baseline.noiseSd);
  // Start without an alarm level, because the jump rule looks at the rise and not at the level.
  let alarmLevel = null;
  // The CUSUM collects evidence above the square root of the rise it is tuned for.
  if (settings.method === "CUSUM") alarmLevel = Math.sqrt(settings.outbreak_factor);
  // The fixed threshold raises the alarm above its threshold.
  if (settings.method === "Fixed threshold") alarmLevel = thresholdFactor;
  // Describe the threshold and the false-alarm gap it reaches on simulated noise.
  const arl0Text = current.arl0 > data.fixed.calibration_series_weeks ? `more than ${data.fixed.calibration_series_weeks}` : current.arl0.toFixed(0);
  // Read the day on which the newest reported cases were published.
  const casesPublished = data.viruses[virusNames[0]].cases_published;
  // Define how a release day and the day of the next release are written.
  const releaseText = (published) => `${readableDate(published, false)}, next ${readableDate(addDays(published, data.fixed.days_between_releases), false)}`;
  // Start the rows of the track record.
  const rows = [];
  // Go through the seasons, newest first.
  for (const result of [...results].reverse()) {
    // Write the alarm week or that there was none.
    const alarmText = result.alarmIndex === null ? "no alarm" : readableWeek(result.season[result.alarmIndex].label);
    // Read the official start of the wave when RKI announced one.
    const official = officialStarts[String(result.seasonYear)];
    // Write the official start, or why there is none.
    const officialText = official ? readableWeek(official) : (Object.keys(officialStarts).length ? "not announced yet" : "–");
    // Add the row.
    rows.push(`<tr><td>${seasonName(result.seasonYear)}</td><td>${alarmText}</td><td>${officialText}</td></tr>`);
  }
  // Fill every text field of the page.
  fillFields({
    alarm_label: `${shortName} wave alarm`,
    dates_note: `wastewater ${releaseText(newest.published)}<br>cases ${releaseText(casesPublished)}`,
    alarm_value: hasAlarm ? `<span class="figure-icon" aria-hidden="true">&#9650;</span> Week ${Number(current.season[current.alarmIndex].label.slice(6))}` : `<span class="figure-icon" aria-hidden="true">&#9679;</span> None`,
    alarm_note: hasAlarm ? `alarm since ${readableWeek(current.season[current.alarmIndex].label)}` : `none in season ${seasonName(current.seasonYear)} so far`,
    level_now: readableLevel(newestLevel),
    level_note: virusNames.length === 1 ? "times the normal summer level" : "times the normal summer level, averaged over the viruses",
    detector: `threshold ${current.threshold.toFixed(2)}, first false alarm on simulated noise after ${arl0Text} weeks on average`,
    track_record_rows: rows.join(""),
    threshold_factor: thresholdFactor.toFixed(2),
    evidence_level: Math.sqrt(settings.outbreak_factor).toFixed(2),
    outbreak_factor: `${settings.outbreak_factor}`,
    arl0_weeks: `${settings.arl0_weeks}`,
    baseline_weeks: `${settings.baseline_first_week}–${settings.baseline_last_week}`,
    trend_weeks_used: `${settings.trend_weeks_used}`,
  });
  // Collect the wastewater levels of every calendar year.
  const lines = yearLines(results);
  // List the calendar years, which both charts show.
  const years = Object.keys(lines).map(Number).sort((a, b) => a - b);
  // Find the alarm week of the current season, if there is one.
  const alarmRow = hasAlarm ? current.season[current.alarmIndex] : null;
  // Describe the wastewater chart.
  const wastewaterView = {
    lines: lines,
    prediction: prediction,
    tickSuffix: "×",
    yLabel: "Times the summer level (log scale)",
    alarmLevel: alarmLevel,
    alarm: hasAlarm ? { year: Number(alarmRow.weekEnd.slice(0, 4)), day: dayOfYear(alarmRow.weekEnd), level: current.levels[current.alarmIndex], label: alarmRow.label, title: "alarm" } : null,
    ariaLabel: "Line chart of the virus level in wastewater as a multiple of the summer level, one line per calendar year, with the prediction to 31 December, the alarm level and the current alarm.",
  };
  // Start an empty dict from calendar year to its case points.
  const caseLines = {};
  // Go through the years of the wastewater chart, so both charts show the same years.
  for (const year of years) caseLines[year] = [];
  // Go through the reported weeks.
  for (const week of cases) {
    // Find the calendar year of the week's Wednesday.
    const year = Number(week.wednesday.slice(0, 4));
    // Keep the week when its year is shown.
    if (caseLines[year]) caseLines[year].push({ day: dayOfYear(week.wednesday), level: week.value });
  }
  // Remove years without any reported week.
  for (const year of years) if (caseLines[year].length === 0) delete caseLines[year];
  // Find the reported cases in the week of the wastewater alarm, to mark it on the case chart too.
  const alarmCases = hasAlarm ? cases.find((week) => week.label === alarmRow.label) : undefined;
  // Describe the case chart.
  const casesView = {
    lines: caseLines,
    prediction: combinedCasePrediction(data, virusNames, settings.trend_weeks_used),
    tickSuffix: "",
    yLabel: "Reported cases per 100,000 (log scale)",
    alarmLevel: null,
    alarm: alarmCases ? { year: Number(alarmCases.wednesday.slice(0, 4)), day: dayOfYear(alarmCases.wednesday), level: alarmCases.value, label: alarmCases.label, title: "wastewater alarm" } : null,
    ariaLabel: "Line chart of the reported cases per 100,000 people, one line per calendar year, with the prediction to 31 December from the wastewater prediction and the week of the wastewater alarm.",
  };
  // Define how the chart of the chosen tab is drawn.
  const draw = () => {
    // Draw the chosen chart.
    document.getElementById("chart").innerHTML = drawYearChart(view.tab === "cases" ? casesView : wastewaterView, hidden, palette);
    // Mark the chosen tab.
    for (const tab of document.querySelectorAll("[data-tab]")) tab.setAttribute("aria-selected", String(tab.dataset.tab === view.tab));
    // Show only the note of the chosen tab.
    for (const note of document.querySelectorAll("[data-tab-note]")) note.hidden = note.dataset.tabNote !== view.tab;
  };
  // Remember the drawing, so the tabs can redraw without computing again.
  view.draw = draw;
  // Write the switches, which redraw the chart when changed.
  writeSwitches("switches", years, palette, prediction.length > 1, hidden, draw);
  // Draw the chart.
  draw();
}


// -----------------------------------------------------------------------------
// 7. Starting the page
// -----------------------------------------------------------------------------

// Define a function that reads the settings bar.
function readSettings(form) {
  // Start an empty dict.
  const settings = {};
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
  // Find the settings bar.
  const form = document.getElementById("settings");
  // Read settings from the address, so a chosen view can be shared as a link.
  const address = new URLSearchParams(window.location.search);
  // Go through the drop-down lists.
  for (const select of form.querySelectorAll("select")) {
    // Use the value from the address when it is one of the choices.
    if (address.has(select.name) && [...select.options].some((option) => option.value === address.get(select.name))) select.value = address.get(select.name);
  }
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
  // Start with every line of the chart visible.
  const hidden = new Set();
  // Start on the wastewater tab; the drawing is filled in by render.
  const view = { tab: "wastewater", draw: () => {} };
  // Go through the two tabs above the chart.
  for (const tab of document.querySelectorAll("[data-tab]")) {
    // Switch to this tab when it is clicked, keeping the same years, viruses and settings.
    tab.addEventListener("click", () => { view.tab = tab.dataset.tab; view.draw(); });
  }
  // Define what happens when a setting changes.
  const update = () => {
    // Read the settings.
    const settings = readSettings(form);
    // Start an empty address query.
    const query = new URLSearchParams();
    // Put only settings that differ from the default into the address.
    for (const [name, value] of Object.entries(settings)) if (String(value) !== String(data.defaults[name])) query.set(name, value);
    // Update the address without reloading the page.
    window.history.replaceState(null, "", query.toString() ? `?${query}` : window.location.pathname);
    // Show all lines again, because the years can change with the virus.
    hidden.clear();
    // Compute and write the page.
    render(data, settings, seriesList, hidden, view);
  };
  // Update when a setting changes.
  form.addEventListener("change", (event) => {
    // Keep at least one virus ticked: tick the last one again when it is unticked.
    if (event.target.name === "virus" && !virusBoxes.some((box) => box.checked)) event.target.checked = true;
    // Compute and write the page.
    update();
  });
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
  // Use the default settings, optionally with other viruses (names joined with commas) and another method.
  const settings = { ...data.defaults, virus: process.argv[3] || data.defaults.virus, method: process.argv[4] || data.defaults.method };
  // Prepare the weeks of every virus and combine them.
  const weeks = combineViruses(settings.virus.split(",").map((name) => prepareWeeks(data.viruses[name].weeks)));
  // Run every season.
  const results = runAllSeasons(weeks, settings, makeCalibrationSeries(data.fixed), data.fixed);
  // Collect alarm week, threshold and levels of every season.
  const seasons = results.map((result) => ({ season: result.seasonYear, alarm_week: result.alarmIndex === null ? null : result.season[result.alarmIndex].label, threshold: result.threshold, levels: result.levels }));
  // Collect the prediction to 31 December.
  const prediction = predictRestOfYear(weeks, settings.trend_weeks_used).map((row) => [row.label, row.weekEnd, row.value]);
  // Print both as JSON.
  console.log(JSON.stringify({ seasons: seasons, prediction: prediction }));
}
