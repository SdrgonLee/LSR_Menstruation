# Menstruation for Home Assistant

A local, profile-based menstrual cycle tracker and calendar for Home Assistant.

> Predictions are simple calendar estimates. They are not medical advice and must not be used for contraception.

## Requirements

- Home Assistant 2025.8 or newer
- Calendar default colors require Home Assistant 2026.2 or newer; older versions keep the theme color

## Features

- Locally stores period start/end dates in Home Assistant
- Lets you start a period today or up to 14 days late by selecting its actual start date
- Estimates the next period from up to six recent plausible cycle intervals
- Estimates ovulation and the fertile window
- Creates one Home Assistant device per profile
- Provides date sensors, binary sensors, current-period controls, editable historical record dates, and four read-only standard calendar entities
- Localizes entity names, calendar event titles, actions, and errors in Korean or English
- Shows ovulation as its own calendar event without an overlapping fertile-window event on that day
- Deletes a profile's stored records when the profile is removed from Home Assistant

## Install

Copy `custom_components/menstruation` into the same path under your Home Assistant configuration directory and restart Home Assistant. Then open **Settings → Devices & services → Add integration → Menstruation**.

### HACS custom repository

1. In HACS, open **Custom repositories**.
2. Add `https://github.com/SdrgonLee/LSR_Menstruation` as an **Integration**.
3. Download **Menstruation**, restart Home Assistant, and add it from **Settings → Devices & services**.

## Record a period

Open **Settings → Devices & services → Menstruation → your profile device**. Controls appear in the device's **Controls** section and historical inputs in **Configuration**.

### A period starting now or in the last two weeks

1. Leave **Period start date** on today, or select the day the period actually started. Dates up to 14 days ago are accepted.
2. Press **Start period**. The ongoing record uses the selected date and the recorded calendar fills through today.
3. Press **End period** when the period finishes.

The start-date control resets to today after a period starts or ends, and rolls over to the new day at midnight while it is still on today's date. If the selected date becomes too old before **Start period** is pressed, the action is rejected and the date must be adjusted.

The in-progress state is stored locally and survives Home Assistant restarts. Button availability switches immediately: **Start period** is available when no period is in progress, and **End period** is available while one is in progress. Ending a period is rejected if the result would exceed 15 days; if an ongoing record has already passed that limit, delete it with `menstruation.delete_period` using its start date.

### A past period

1. **Past period start date** and **Past period end date** default to a completed period ending yesterday, using the configured default period length.
2. Adjust the dates. Changing the start date keeps the current duration and clamps the end date to today when needed.
3. Press **Save selected period**.

End dates cannot be in the future, cannot be before the start date, and the inclusive period cannot exceed 15 days. Saving a completed period with the same start date replaces that completed record. An in-progress period cannot be overwritten by the historical form; end it first.

### Correct or delete a record

Use Developer tools → Actions or automation actions:

```yaml
action: menstruation.record_period
data:
  config_entry_id: "YOUR_PROFILE_ENTRY_ID"
  start_date: "2026-08-15"
  end_date: "2026-08-19"
```

- `end_date` is optional. When omitted, the configured default period length is used for display.
- Calling `record_period` with the same start date replaces a completed record.
- To resume an accidentally ended period, select its original start date and press **Start period**; that replaces the completed record with an ongoing one.
- To delete a record by its start date:

```yaml
action: menstruation.delete_period
data:
  config_entry_id: "YOUR_PROFILE_ENTRY_ID"
  start_date: "2026-08-15"
```

Open **Developer tools → Actions → Menstruation** to see the localized action descriptions and field selectors.

## Default calendar card

The four calendars appear in Home Assistant's sidebar Calendar automatically. Fertile windows and ovulation use separate calendar entities so ovulation can have a darker default color. They also work with the built-in dashboard calendar card and third-party cards that consume standard `calendar.*` entities.

```yaml
type: calendar
title: Cycle calendar
initial_view: dayGridMonth
entities:
  - calendar.my_cycle_recorded_periods
  - calendar.my_cycle_predicted_periods
  - calendar.my_cycle_fertility_estimates
  - calendar.my_cycle_ovulation_estimates
```

Actual entity IDs depend on the profile name and can be copied from the profile's device page. Predicted and fertile calendars show the current or upcoming cycle plus the next 59 future cycles, even after a long gap in records.

## Calculation

- Cycle length: rounded mean (halves rounded up) of the last six intervals between recorded starts, ignoring intervals outside 15–60 days
- Average cycle sensor: unknown until at least one plausible interval exists; its `intervals_used` and `configured_default` attributes explain the value
- Fallback cycle: configured value (default 28 days)
- Ovulation estimate: predicted period start minus the configured luteal phase (default 14 days)
- Fertile window: five days before through one day after estimated ovulation
- A `next_period` sensor's `records_used` attribute counts the record starts that feed the cycle average

## Privacy

All records are stored under Home Assistant's `.storage` directory and are not sent externally. Removing a profile deletes its local record store. Existing Home Assistant backups are not modified by profile removal.

## License

MIT License. See [LICENSE](LICENSE).
