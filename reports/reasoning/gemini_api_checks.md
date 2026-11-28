# Gemini integration checks — 2026-11-28

Both checks use one saved RF alert and its measured features from
`reports/esp32/v2_test_01`. They are reanalysis, not new live ESP32 captures.

- `gemini_api_check_20261128T112348Z`: network-restricted attempt failed with
  `APIConnectionError`; RF alert submission and error recording worked.
- `gemini_api_check_20261128T112406Z`: retry with network access returned a valid
  Gemini response; one successful request, zero errors.

The prompt was subsequently improved to define the `Long_*` features as counts
in a ten-second window, not long-duration connections. Separate synthetic API
smoke checks also succeeded. These results do not evaluate explanation accuracy.

`alert_to_result_s` in these reanalysis artifacts includes the elapsed time since
the original saved alert, so it is not live detection latency. `api_latency_s`
measures the API operation during this check. No mitigation was executed.
