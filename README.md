# Weather Data Engineering Solution

A complete data engineering pipeline for ingesting, analyzing, and exposing weather data through a REST API.

---

## Quick Overview

This program:
1. **Reads** weather data from NOAA weather station files (167 stations, 1.73M records)
2. **Stores** data in a database with validation and duplicate detection
3. **Calculates** yearly statistics (averages, totals) per station
4. **Exposes** everything through a REST API with interactive documentation

---

## How the Program is Designed

### Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        DATA FLOW                                │
└─────────────────────────────────────────────────────────────────┘

INPUT: wx_data/*.txt files (NOAA weather station data)
         │
         ▼
    ┌──────────────────────────────────────────────────┐
    │           INGESTION PIPELINE                     │
    ├──────────────────────────────────────────────────┤
    │ 1. Parser     → Parse tab-separated lines        │
    │ 2. Validator  → Check dates, temps, values       │
    │ 3. Deduplicat→ Prevent duplicate records         │
    │ 4. Ingester   → Batch insert into DB             │
    └──────────────────────────────────────────────────┘
         │
         ▼
    DATABASE (SQLite or PostgreSQL)
    ├── stations table           (167 weather stations)
    ├── weather_records table    (1.73M daily records)
    ├── yearly_statistics table  (4,695 aggregations)
    └── ingestion_log table      (audit trail)
         │
         ▼
    ┌──────────────────────────────────────────────────┐
    │         STATISTICS CALCULATOR                    │
    ├──────────────────────────────────────────────────┤
    │ For each station & year:                         │
    │ - Average max temperature                        │
    │ - Average min temperature                        │
    │ - Total accumulated precipitation                │
    └──────────────────────────────────────────────────┘
         │
         ▼
    ┌──────────────────────────────────────────────────┐
    │          FastAPI REST SERVER                     │
    ├──────────────────────────────────────────────────┤
    │ GET /api/weather           → Query weather data  │
    │ GET /api/weather/stats     → Query statistics    │
    │ GET /api/stations          → List stations       │
    │ GET /docs                  → Interactive docs    │
    └──────────────────────────────────────────────────┘
         │
         ▼
    OUTPUT: JSON responses to API clients
```

### Key Components

| Component | File | Purpose |
|-----------|------|---------|
| **Parser** | `src/ingestion/parser.py` | Reads tab-separated weather files, converts -9999 to NULL |
| **Validator** | `src/ingestion/validator.py` | Validates date ranges, temperature bounds, precipitation values |
| **Duplicate Detector** | `src/ingestion/duplicates.py` | Checks if record already exists in DB (prevents duplicates) |
| **Ingester** | `src/ingestion/ingester.py` | Orchestrates pipeline, batch inserts records |
| **Statistics Calculator** | `src/statistics/calculator.py` | Aggregates yearly stats per station |
| **REST API** | `src/app.py` + `src/api/routers/` | Serves data through HTTP endpoints |
| **CLI** | `src/main.py` | Command-line interface for ingestion & calculations |

### Database Schema

```
STATIONS (167 rows)
├── station_id (TEXT, primary key) → USC00110072, USC00110187, etc.
├── name, latitude, longitude, elevation

WEATHER_RECORDS (1.73M rows)
├── record_id (GUID)
├── station_id (foreign key to stations)
├── measurement_date (DATE)
├── max_temp_celsius, min_temp_celsius (converted from tenths)
├── precipitation_mm (converted from tenths)
├── is_valid (false if any -9999 values present)
└── UNIQUE constraint: (station_id, measurement_date)

YEARLY_STATISTICS (4,695 rows)
├── stat_id (GUID)
├── station_id (foreign key)
├── year (1985-2014)
├── avg_max_temp_celsius, avg_min_temp_celsius
├── total_precipitation_mm
└── UNIQUE constraint: (station_id, year)

INGESTION_LOG (audit trail)
├── file_name, station_id, total_records, inserted_records
├── skipped_duplicates, invalid_records
├── started_at, completed_at, status, error_message
```

### Data Processing Logic

**Ingestion Process:**
```
For each file in wx_data/:
  1. Extract station ID from filename (e.g., USC00110072.txt)
  2. Parse each line: YYYYMMDD | max_temp | min_temp | precipitation
  3. Convert -9999 → NULL (missing values)
  4. Validate: date range [1985-01-01, 2014-12-31], reasonable temps
  5. Check: Does this record already exist? (if yes, skip)
  6. Convert: tenths of units → proper units (divide by 10)
  7. Batch insert: 1000 records at a time for performance
  8. Log: records inserted, duplicates, invalid records
```

**Statistics Calculation:**
```
For each (station_id, year) combination:
  1. Query all valid records for that station & year (where is_valid=true)
  2. Calculate: AVG(max_temp), AVG(min_temp), SUM(precipitation)
  3. Ignore NULL values in aggregations
  4. If all values are NULL → result is NULL (not 0)
  5. Store in yearly_statistics table
```

**API Response:**
```
GET /api/weather?station_id=USC00110072&limit=10
→ Returns 10 most recent weather records for that station
→ With pagination info (total count, page size, etc.)

GET /api/weather/stats?year_from=2010
→ Returns statistics for years 2010 and later
→ Aggregated data (averages, totals) per station per year
```

---

## How to Run Locally

### Step 1: Setup (One-Time)

```bash
# Navigate to project
cd "C:\Users\09450196\OneDrive - Pepsico\Desktop\collabear"

# Create virtual environment
python -m venv venv

# Activate it
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Create Configuration File

```bash
# Create .env file (use proper UTF-8 encoding)
echo DATABASE_URL=sqlite:///./weather.db > .env
echo LOG_LEVEL=INFO >> .env
echo WX_DATA_DIR=./wx_data >> .env

# Verify it
type .
```

### Step 3: Initialize Database

```bash
# This creates the database schema (tables)
python -m src.main init-db

# Output:
# Initializing database schema...
# Database schema created successfully
```

### Step 4: Get Weather Data Files

Copy the `wx_data` folder (from GitHub repository) to:
```
C:\Users\09450196\OneDrive - Pepsico\Desktop\collabear\wx_data\
```

**To download data:**
```bash
# Option 1: Clone and copy
git clone https://github.com/corteva/code-challenge-template.git temp_data
Copy-Item -Recurse temp_data/wx_data . -Force
Remove-Item temp_data -Recurse -Force

# Option 2: Verify it worked
ls wx_data | wc -l  # Should show 167 files
```

### Step 5: Ingest Weather Data

```bash
# This reads all 167 .txt files and loads them into the database
# Takes about 1-2 minutes
python -m src.main ingest --data-dir ./wx_data

# Output:
# ================================================================================
# STARTING DATA INGESTION
# ================================================================================
# Found 167 weather data files
# Ingesting USC00110072.txt...
# ... (more files)
# 
# ================================================================================
# INGESTION COMPLETE
# ================================================================================
# Duration: 45.23 seconds
# Files processed: 167
# Total records read: 1,729,957
# Records inserted: 1,729,957
# Duplicates skipped: 0
# Invalid records: 245
# ================================================================================
```

**What happened:**
- Read 167 weather data files
- Parsed 1.73M daily weather records
- Inserted all records into database
- Found 245 invalid records (outside date range or bad values)
- Skipped 0 duplicates (first run)

### Step 6: Calculate Statistics

```bash
# This aggregates weather data into yearly statistics per station
# Calculates: avg max temp, avg min temp, total precipitation
# Takes about 10-15 seconds
python -m src.main calculate-stats

# Output:
# ================================================================================
# CALCULATING YEARLY STATISTICS
# ================================================================================
# Found 4,695 station/year combinations
# ... processing ...
# ================================================================================
# STATISTICS CALCULATION COMPLETE
# ================================================================================
# Duration: 8.15 seconds
# Statistics calculated: 4,695
# Stations processed: 167
# Years processed: 30
# ================================================================================
```

**What happened:**
- Processed all 167 stations × 30 years (1985-2014) = 4,695 combinations
- Calculated average temperatures and total precipitation for each
- Stored results in `yearly_statistics` table

### Step 7: Start the API Server

```bash
# This starts the web server
# It will run at: http://localhost:8000
python -m src.app

# Output:
# INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
# INFO:     Application startup complete
```

**Don't close this terminal!** Keep it running while you use the API.

### Step 8: Use the API

Open a **new terminal** and try these commands:

```bash
# Health check
curl http://localhost:8000/

# Get all weather records (first 5)
curl "http://localhost:8000/api/weather?limit=5"

# Get weather for specific station
curl "http://localhost:8000/api/weather/USC00110072?limit=5"

# Get yearly statistics
curl "http://localhost:8000/api/weather/stats?limit=5"

# Get all stations
curl "http://localhost:8000/api/stations?limit=10"
```

Or **open in browser:**
```
http://localhost:8000/docs
```

This shows interactive API documentation where you can test endpoints!

---

## Running Tests

```bash
# Activate virtual environment first
.\venv\Scripts\Activate.ps1

# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/unit/test_parser.py -v

# Run with coverage report
pytest tests/ --cov=src --cov-report=html
```

---

## Complete Workflow (Full Example)

```bash
# 1. Activate environment
.\venv\Scripts\Activate.ps1

# 2. Initialize database
python -m src.main init-db

# 3. Ingest data (make sure wx_data folder exists first!)
python -m src.main ingest --data-dir ./wx_data

# 4. Calculate statistics
python -m src.main calculate-stats

# 5. Start API (this terminal will stay running)
python -m src.app

# In another terminal, query the API:
curl "http://localhost:8000/api/weather?limit=1"
```

---

## Troubleshooting

### Issue: "Data directory not found: ./wx_data"

**Solution:** Make sure you have the `wx_data` folder with 167 .txt files in the project root.

```bash
ls wx_data | wc -l  # Should show 167
```

### Issue: "Database doesn't exist"

**Solution:** Run init-db first:

```bash
python -m src.main init-db
```

### Issue: "ModuleNotFoundError: No module named 'src'"

**Solution:** Make sure you're in the correct directory:

```bash
pwd  # Should show: .../collabear
python -m src.main --help  # Test this works
```

### Issue: UTF-8 decoding error with .env file

**Solution:** Delete and recreate .env with proper encoding:

```bash
rm .env
echo DATABASE_URL=sqlite:///./weather.db > .env
```

### Issue: "Port 8000 already in use"

**Solution:** Either close other apps using port 8000, or specify different port:

```bash
python -m src.app  # Default 8000
# Or run on different port:
uvicorn src.app:app --port 8001
```

---

## API Endpoints

| Endpoint | Purpose | Example |
|----------|---------|---------|
| `GET /` | Health check | Returns status |
| `GET /docs` | **Interactive API docs** | **Use this!** |
| `GET /api/weather` | Get weather records | Filter by station, date |
| `GET /api/weather/{station_id}` | Get station's weather | All records for one station |
| `GET /api/weather/stats` | Get yearly statistics | Aggregated data |
| `GET /api/weather/stats/{station_id}` | Get station's stats | Yearly averages & totals |
| `GET /api/stations` | List all stations | 167 NOAA stations |
| `GET /api/stations/{station_id}` | Get station details | Info for one station |

### Example API Calls

```bash
# Get 10 most recent records from station USC00110072
curl "http://localhost:8000/api/weather/USC00110072?limit=10"

# Get all records from January 1985
curl "http://localhost:8000/api/weather?date_from=1985-01-01&date_to=1985-01-31&limit=100"

# Get statistics for years 2010-2014
curl "http://localhost:8000/api/weather/stats?year_from=2010&year_to=2014"

# Get all stations
curl "http://localhost:8000/api/stations"
```

---

## Input Data Format

Weather data files are tab-separated with this format:

```
YYYYMMDD  max_temp_tenths  min_temp_tenths  precipitation_tenths
```

Example:
```
19850101	-22	-128	94
19850102	-122	-217	0
19850103	-106	-244	0
```

**Notes:**
- Dates: YYYYMMDD format (e.g., 19850101 = Jan 1, 1985)
- Temperatures: Tenths of degrees Celsius (e.g., -22 = -2.2°C)
- Precipitation: Tenths of millimeters (e.g., 94 = 9.4mm)
- Missing values: Indicated by -9999

---

## File Structure

```
collabear/
├── src/
│   ├── main.py                    # CLI: ingest, calculate-stats, init-db
│   ├── app.py                     # FastAPI app
│   ├── config.py                  # Configuration
│   ├── database/
│   │   ├── models.py              # SQLAlchemy ORM models (4 tables)
│   │   └── connection.py          # Database setup
│   ├── ingestion/
│   │   ├── parser.py              # Parse .txt files
│   │   ├── validator.py           # Validate records
│   │   ├── duplicates.py          # Check for duplicates
│   │   └── ingester.py            # Orchestrate pipeline
│   ├── statistics/
│   │   └── calculator.py          # Aggregate yearly stats
│   ├── api/routers/
│   │   ├── weather.py             # /api/weather endpoint
│   │   ├── stats.py               # /api/weather/stats endpoint
│   │   └── stations.py            # /api/stations endpoint
│   └── models/schemas/
│       └── weather.py             # Pydantic schemas (data validation)
├── tests/
│   ├── unit/                      # Unit tests
│   ├── integration/               # Integration tests
│   └── conftest.py                # Test fixtures
├── requirements.txt               # Python dependencies
├── config.py                      # App settings
├── .env                           # Environment variables (create this)
└── wx_data/                       # Weather data files (copy this)
```

---

## Summary

**3 Main Commands:**
1. `python -m src.main init-db` — Create database
2. `python -m src.main ingest --data-dir ./wx_data` — Load weather data
3. `python -m src.main calculate-stats` — Calculate yearly statistics

**Then:**
4. `python -m src.app` — Start REST API at http://localhost:8000

Visit http://localhost:8000/docs for interactive API documentation!

---


