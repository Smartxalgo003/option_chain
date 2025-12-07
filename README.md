# NIFTY Options Data Collector

A robust, production-ready tool to collect historical NIFTY options data from Dhan API, calculate "Perfect Greeks" (using Newton-Raphson method), and organize data into Weekly and Monthly CSVs.

## Features
- **Synchronized Fetching**: Fetches Call (CE) and Put (PE) data together for ATM ±10 strikes.
- **Perfect Greeks**: Calculates Delta, Gamma, Theta, Vega, and Rho using the Black-Scholes-Merton model, with Implied Volatility (IV) back-calculated from the Last Traded Price (LTP).
- **Auto-Organization**: Automatically separates data into `weekly_data` and `monthly_data` folders.
- **Technical Indicators**: Calculates RSI, MACD, Bollinger Bands, and VWAP.

## Requirements
- Python 3.8+
- Dhan API Access Token

### Installation
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   *(If `requirements.txt` is missing, install: `requests pandas numpy scipy brotli pytz`)*

## Configuration

### 1. Setting the Dhan Token
Open `top_notch_options_collector.py` and update the `DHAN_ACCESS_TOKEN` in the `Config` class:
```python
class Config:
    # ...
    DHAN_ACCESS_TOKEN = "YOUR_ACCESS_TOKEN_HERE"
```

### 2. Changing the Stock Symbol
To change the stock (e.g., from NIFTY to BANKNIFTY), update the `Config` class in `top_notch_options_collector.py`:
```python
class Config:
    # ...
    # Change Security ID (13 for NIFTY, 25 for BANKNIFTY, etc.)
    NIFTY_SECURITY_ID = "25" 
    
    # Change Symbol Name (for file naming)
    # You might need to adjust the code slightly if the script hardcodes "NIFTY" in some print statements, 
    # but the core logic uses these config variables.
```

### 3. Changing the Time Range (Last 5 Years)
Scroll to the bottom of `top_notch_options_collector.py` to the `if __name__ == "__main__":` block.
Modify the `YEARS_TO_FETCH` list:

**For a single year:**
```python
YEARS_TO_FETCH = [2024]
```

**For the last 5 years (e.g., 2020-2024):**
```python
YEARS_TO_FETCH = range(2020, 2025) # 2025 is exclusive
```

## Usage
Run the collector:
```bash
python top_notch_options_collector.py
```

The script will:
1. Fetch expiry dates for the specified years.
2. Iterate through each expiry (Weekly and Monthly).
3. Download 1-minute options data for ATM ±10 strikes.
4. Calculate Greeks and Technical Indicators.
5. Save CSV files to `top_notch_options_data/weekly_data` and `top_notch_options_data/monthly_data`.

## Output Format
The generated CSVs contain the following columns:
- **Time**: `timestamp`, `datetime`
- **Contract**: `expiry_date`, `expiry_type`, `days_to_expiry`, `option_type`, `strike_price`
- **Price**: `open`, `high`, `low`, `close`, `volume`, `oi`, `spot_price`
- **Greeks**: `iv_calculated` (Perfect IV), `delta`, `gamma`, `theta`, `vega`, `rho`
- **Technical**: `rsi`, `macd`, `bb_upper`, `vwap`, etc.
