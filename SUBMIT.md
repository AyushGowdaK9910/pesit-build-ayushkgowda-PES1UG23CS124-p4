# P4 – Pincode serviceability API

## How to run

```bash
pip install -r requirements.txt && python3 app.py
```

Then open: **http://127.0.0.1:8000/serviceability?pincode=560067&cod_amount=1200**

Other URLs to try:
- `http://127.0.0.1:8000/serviceability?pincode=560020&cod_amount=6000`: serviceable, COD over the limit
- `http://127.0.0.1:8000/serviceability?pincode=560014&cod_amount=500`: serviceable, COD disabled
- `http://127.0.0.1:8000/serviceability?pincode=560023&cod_amount=500`: not serviceable
- `http://127.0.0.1:8000/serviceability?pincode=560034&cod_amount=1200`: pincode not in the data
- `http://127.0.0.1:8000/`: a small form for trying it in the browser

Tests: `python3 -m unittest -v`

Example response:
```json
{"pincode":"560020","city":"Bengaluru","serviceable":true,"cod_allowed":false,
 "cod_amount":6000,"max_cod":5000,"reason":"COD amount 6000 exceeds the limit of 5000 for this pincode"}
```

## Assumptions I made

1. **COD is allowed only if** the pincode is serviceable, `cod_allowed = Y`, and `cod_amount <= max_cod`. The limit is inclusive, so 5000 on a 5000 limit is allowed.
2. **A non-serviceable pincode never gets COD**, even if its row says `cod_allowed = Y` (e.g. 560023, 560999). You can't collect cash on a parcel you don't deliver.
3. **Unknown pincode** (not in the CSV, like the 560034 example in the problem statement) means not serviceable, returned as HTTP 200 with a reason. It is a valid question with a "no" answer, not an error.
4. **Invalid input returns HTTP 400**: the pincode must be exactly 6 digits and cannot start with 0. `cod_amount` must be a positive number; 0, negatives, `nan` and text are rejected. Leading and trailing spaces are trimmed.
5. **`cod_amount` is optional.** If it is missing, the API reports whether COD is available at all for the pincode and returns `max_cod`.
6. **Duplicate rows** (411001 appears twice and the rows conflict): I keep the more restrictive values (AND of the flags, minimum of the limits) and log a warning at startup. Wrongly allowing COD costs more than wrongly refusing it.
7. **Blank `max_cod`** (411045): treated as "limit not configured", so COD is refused. **`max_cod = 0`** also refuses COD.
8. Amounts are in rupees and decimals are accepted. The data is loaded once at startup from `p4_pincodes.csv`, next to `app.py`, using a relative path.
9. The `city` column is informational only; it is not used in any decision.

## One thing the AI got wrong and how I caught it

_TODO: write this in your own words from what you saw during the round._

## One bug I hit and how I fixed it

I first planned to run Flask on its default port 5000. On macOS, `http://127.0.0.1:5000/` returned **403 Forbidden** without reaching my app, because the AirPlay Receiver service (ControlCenter) listens on port 5000. I found this with `curl -w "%{http_code}"`. The fix was to run on port **8000** by default, overridable with the `PORT` env var, so the URL in this file works on a panel member's Mac.

## What I would do with more time

- Move the data into SQLite or Postgres and add an admin endpoint to update the data without a restart. The CSV is fine for 28 rows.
- Validate the CSV more strictly at startup (report bad rows to the data owner instead of only logging them), and confirm the duplicate-row rule with the business.
- Add a batch endpoint (`POST /serviceability` with a list of pincodes) for sellers booking many shipments.
- Return machine-readable reason codes (`NOT_SERVICEABLE`, `COD_LIMIT_EXCEEDED`, …) next to the human-readable text.
- Containerise it, add request logging and metrics, and deploy it so the URL works without a local setup.
