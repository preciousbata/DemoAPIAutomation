# Restful-Booker API Automation Suite

Automated API test framework for [Restful-Booker](https://restful-booker.herokuapp.com) built with `pytest`, `requests`, and strict `pydantic` v2 validation.

## Project Structure

```text
.
├── clients/
│   ├── __init__.py
│   ├── auth_client.py        # /ping and /auth endpoint client
│   ├── base_client.py        # Stateless Session wrapper, log sanitization, bounded retries
│   └── booking_client.py     # /booking CRUD client (Cookie token & Basic auth)
├── config/
│   ├── __init__.py
│   └── settings.py           # Env/.env/CLI configuration & URL normalization
├── factories/
│   ├── __init__.py
│   └── booking_factory.py    # UUID-suffixed payload builders & tracked teardown cleanup
├── schemas/
│   ├── __init__.py
│   ├── auth.py               # Strict AuthSuccessResponse & AuthErrorResponse models
│   └── booking.py            # Strict Booking, BookingDates (YYYY-MM-DD), CreateBookingResponse, BookingIdItem
├── tests/
│   ├── __init__.py
│   ├── test_auth.py
│   ├── test_booking_lifecycle.py
│   ├── test_create_booking.py
│   ├── test_delete_booking.py
│   ├── test_framework_units.py
│   ├── test_get_booking.py
│   ├── test_patch_booking.py
│   ├── test_ping.py
│   └── test_update_booking.py
├── .env.example
├── .gitignore
├── azure-pipelines.yml
├── conftest.py
├── pytest.ini
└── requirements.txt
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Optional environment configuration (defaults work out of the box):

```bash
cp .env.example .env
```

Supported environment variables:

| Variable | Default | Description |
| --- | --- | --- |
| `BASE_URL` | `https://restful-booker.herokuapp.com` | Target Restful-Booker base URL (trailing slashes normalized) |
| `BOOKER_USERNAME` | `admin` | Username for `/auth` and Basic auth |
| `BOOKER_PASSWORD` | `password123` | Password for `/auth` and Basic auth |
| `REQUEST_TIMEOUT` | `10.0` | HTTP request timeout in seconds |

## Running Tests

### Run full suite sequentially
```bash
pytest -v
```

### Run by marker (`smoke`, `regression`, or `unit`)
```bash
pytest -m smoke -v
pytest -m regression -v
pytest -m unit -v
```

### Run in parallel with `pytest-xdist`
```bash
pytest -n auto -v
```

### Override target base URL via CLI
```bash
pytest --base-url=https://restful-booker.herokuapp.com -v
```

### CI Execution with JUnit XML Report
See [azure-pipelines.yml](azure-pipelines.yml) for a full Azure DevOps pipeline using a `restful-booker` container service, `pytest-xdist`, and JUnit XML publishing:

```bash
mkdir -p reports
pytest -n auto --junitxml=reports/junit.xml
```

## Design Highlights & Known Restful-Booker Quirks

- **Stateless HTTP Client**: `BaseClient` clears `session.cookies` before and after every request and passes auth explicitly per request (`Cookie: token=...` or `HTTPBasicAuth`).
- **Log Sanitization**: Sensitive headers (`Cookie`, `Set-Cookie`, `Authorization`) and sensitive keys (`password`, `token`, `secret`) are masked before logging.
- **Bounded Retries**: Retries on transient network errors (`Timeout`, `ConnectionError`) are enabled strictly for idempotent `GET` calls and fixture teardown `DELETE` calls.
- **Parallel Safety (`pytest-xdist`)**: Booking factories use UUID-suffixed names (`exact match` on name filters; `membership match` on shared date filters).
- **Documented Restful-Booker API Quirks**:
  - `GET /ping` returns `201 Created` (`text/plain`).
  - `POST /auth` returns `200 OK` with `{"reason": "Bad credentials"}` for invalid/missing credentials.
  - `PUT`, `PATCH`, and `DELETE` on non-existent or already-deleted IDs return `405 Method Not Allowed`.
  - `GET /booking/{id}` returns `418 I'm a Teapot` for unsupported `Accept` headers.
  - `POST /booking` returns `500` on missing required fields and coerces invalid date strings to `"0NaN-NaN-NaN"` with `200 OK` (tested against raw JSON while keeping strict `BookingDates` validation intact).
