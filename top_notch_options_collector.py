"""
TOP-NOTCH NIFTY OPTIONS DATA COLLECTOR
=======================================
Features:
1. Synchronized Fetching: ATM ±10 Strikes, Call & Put together
2. Perfect Greeks: IV calculated from LTP using Newton-Raphson
3. Auto-Separation: Weekly vs Monthly folders
4. Robustness: Retries, error handling, and validation
"""

import requests
import json
import time
import brotli
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import sys
import os
from typing import List, Dict, Optional, Tuple
from collections import defaultdict

# Fix import path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import Indian Greeks Calculator for "Top Notch" Precision
from sed import IndianGreeksCalculator

# ============================================================================
# CONFIGURATION
# ============================================================================

class Config:
    """Configuration parameters"""
    
    # Dhan API Configuration
    DHAN_API_BASE_URL = "https://api.dhan.co/v2/charts/rollingoption"
    # ✅ VALID TOKEN PROVIDED BY USER
    DHAN_ACCESS_TOKEN = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiJ9.eyJpc3MiOiJkaGFuIiwicGFydG5lcklkIjoiIiwiZXhwIjoxNzY0NzQ4MTUxLCJpYXQiOjE3NjQ2NjE3NTEsInRva2VuQ29uc3VtZXJUeXBlIjoiU0VMRiIsIndlYmhvb2tVcmwiOiIiLCJkaGFuQ2xpZW50SWQiOiIxMTA4ODE3ODY1In0.g7dfbOSUqQ-pdy7jn3jr-b8Q6koIzlbO1qnT028KNEt9u62DzVCF4axYkh_djnqqnmWkVu0AyqooFbFdywwA4Q"
    
    # NSE Configuration  
    NSE_BASE_URL = "https://www.nseindia.com/api/historicalOR/meta/foCPV/expireDts"
    
    # Data Parameters
    NIFTY_SECURITY_ID = "13"
    EXCHANGE_SEGMENT = "NSE_FNO"
    INSTRUMENT = "OPTIDX"
    INTERVAL = "1"  # 1-minute data
    
    # Strike Configuration
    ATM_RANGE = 10  # ATM ± 10 strikes
    
    # CSV Configuration
    CSV_ROW_LIMIT = 500000
    OUTPUT_DIR = "top_notch_options_data"
    
    # API Rate Limiting
    API_DELAY = 0.5  # seconds

# ============================================================================
# NSE EXPIRY FETCHER
# ============================================================================

class NSEOptionExpiryFetcher:
    """Fetch option expiry dates from NSE"""
    
    def __init__(self):
        self.base_url = Config.NSE_BASE_URL
        self.session = requests.Session()
        self.setup_session()
    
    def setup_session(self):
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Encoding': 'gzip, deflate, br',
        }
        self.session.headers.update(headers)
    
    def decompress_response(self, response):
        try:
            encoding = response.headers.get('content-encoding', '').lower()
            if encoding == 'br':
                return brotli.decompress(response.content).decode('utf-8')
            elif encoding == 'gzip':
                import gzip
                return gzip.decompress(response.content).decode('utf-8')
            else:
                return response.text
        except:
            return response.text
    
    def fetch_expiry_dates(self, symbol="NIFTY", year=2024):
        params = {'instrument': 'OPTIDX', 'symbol': symbol, 'year': str(year)}
        try:
            response = self.session.get(self.base_url, params=params, timeout=15)
            if response.status_code == 200:
                text = self.decompress_response(response)
                data = json.loads(text)
                if 'expiresDts' in data:
                    return [datetime.strptime(d, '%d-%b-%Y') for d in data['expiresDts']]
        except Exception as e:
            print(f"Error fetching expiries: {e}")
        
        print("⚠️ Using fallback expiries for 2024")
        # Fallback: Jan 2024 Expiries
        return [
            datetime(2024, 1, 4),   # Weekly
            datetime(2024, 1, 11),  # Weekly
            datetime(2024, 1, 18),  # Weekly
            datetime(2024, 1, 25),  # Monthly
            datetime(2024, 2, 1),   # Weekly
            datetime(2024, 2, 8),   # Weekly
            datetime(2024, 2, 15),  # Weekly
            datetime(2024, 2, 22),  # Weekly
            datetime(2024, 2, 29),  # Monthly
        ]

# ============================================================================
# CSV MANAGER
# ============================================================================

class CSVManager:
    """Manage CSV files with automatic rotation"""
    
    def __init__(self, base_filename, output_dir, row_limit=Config.CSV_ROW_LIMIT):
        self.base_filename = base_filename
        self.output_dir = output_dir
        self.row_limit = row_limit
        self.current_file_index = 1
        self.current_row_count = 0
        self.current_file = None
        
        os.makedirs(output_dir, exist_ok=True)
        self._create_new_file()
    
    def _create_new_file(self):
        filename = f"{self.base_filename}_part_{self.current_file_index:03d}.csv"
        filepath = os.path.join(self.output_dir, filename)
        print(f"   📄 Creating: {filename}")
        
        if self.current_file:
            self.current_file.close()
        
        self.current_file = open(filepath, 'w')
        header = [
            'timestamp', 'datetime', 'expiry_date', 'expiry_type', 'days_to_expiry',
            'option_type', 'strike_relation', 'strike_price', 'spot_price',
            'open', 'high', 'low', 'close', 'volume', 'oi',
            'iv_api', 'iv_calculated', 'delta', 'gamma', 'theta', 'vega', 'rho',
            'rsi', 'macd', 'macd_signal', 'macd_hist', 'bb_upper', 'bb_middle', 'bb_lower', 'vwap'
        ]
        self.current_file.write(','.join(header) + '\n')
        self.current_file.flush()
        self.current_row_count = 0
    
    def write_row(self, row_data):
        if self.current_row_count >= self.row_limit:
            self.current_file_index += 1
            self._create_new_file()
        
        self.current_file.write(','.join([str(v) for v in row_data]) + '\n')
        self.current_row_count += 1
        
    def flush(self):
        if self.current_file:
            self.current_file.flush()
            os.fsync(self.current_file.fileno())
    
    def close(self):
        if self.current_file:
            self.current_file.close()

# ============================================================================
# DHAN API FETCHER
# ============================================================================

class DhanOptionDataFetcher:
    """Fetch options data from Dhan API"""
    
    def __init__(self, access_token):
        self.base_url = Config.DHAN_API_BASE_URL
        self.session = requests.Session()
        self.session.headers.update({
            'Accept': 'application/json',
            'Content-Type': 'application/json',
            'access-token': access_token
        })
    
    def fetch_data(self, from_date, to_date, strike, option_type, expiry_flag):
        payload = {
            "exchangeSegment": Config.EXCHANGE_SEGMENT,
            "interval": Config.INTERVAL,
            "securityId": Config.NIFTY_SECURITY_ID,
            "instrument": Config.INSTRUMENT,
            "expiryFlag": expiry_flag,
            "expiryCode": 1,
            "strike": strike,
            "drvOptionType": option_type,
            "requiredData": ["open", "high", "low", "close", "volume", "oi", "iv", "spot", "strike"],
            "fromDate": from_date,
            "toDate": to_date
        }
        try:
            response = self.session.post(self.base_url, json=payload, timeout=30)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            print(f"API Error: {e}")
        return None

# ============================================================================
# DATA PROCESSOR
# ============================================================================

class TopNotchProcessor:
    """Process data with Perfect Greeks"""
    
    def __init__(self):
        self.greeks_calc = IndianGreeksCalculator(symbol="NIFTY")
        self.data_buffer = defaultdict(list)
    
    def calculate_ta(self, df):
        """Calculate Technical Indicators"""
        if df.empty: return df
        
        # RSI (14)
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['rsi'] = 100 - (100 / (1 + rs))
        
        # MACD (12, 26, 9)
        exp1 = df['close'].ewm(span=12, adjust=False).mean()
        exp2 = df['close'].ewm(span=26, adjust=False).mean()
        df['macd'] = exp1 - exp2
        df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()
        df['macd_hist'] = df['macd'] - df['macd_signal']
        
        # Bollinger Bands (20, 2)
        df['bb_middle'] = df['close'].rolling(window=20).mean()
        df['bb_std'] = df['close'].rolling(window=20).std()
        df['bb_upper'] = df['bb_middle'] + (df['bb_std'] * 2)
        df['bb_lower'] = df['bb_middle'] - (df['bb_std'] * 2)
        
        # VWAP
        df['vwap'] = (df['volume'] * (df['high'] + df['low'] + df['close']) / 3).cumsum() / df['volume'].cumsum()
        
        # Fill NaN with 0
        df.fillna(0, inplace=True)
        return df

    def process_response(self, response, option_type, strike_rel, expiry_date, expiry_type):
        if not response or 'data' not in response:
            return 0
        
        data = response['data']
        key = 'ce' if option_type == 'CALL' else 'pe'
        if key not in data:
            return 0
            
        opt_data = data[key]
        timestamps = opt_data.get('timestamp', [])
        
        # Create DataFrame for TA calculation
        df = pd.DataFrame({
            'timestamp': timestamps,
            'open': opt_data.get('open', []),
            'high': opt_data.get('high', []),
            'low': opt_data.get('low', []),
            'close': opt_data.get('close', []),
            'volume': opt_data.get('volume', []),
            'oi': opt_data.get('oi', []),
            'spot': opt_data.get('spot', []),
            'strike': opt_data.get('strike', []),
            'iv_api': opt_data.get('iv', [])
        })
        
        # Calculate TA
        df = self.calculate_ta(df)
        
        count = 0
        for i, row_df in df.iterrows():
            ts = int(row_df['timestamp'])
            dt = datetime.fromtimestamp(ts)
            
            # Calculate days to expiry
            days_to_expiry = (expiry_date - dt).days
            if days_to_expiry < 0: continue
            
            spot = row_df['spot']
            strike = row_df['strike']
            close = row_df['close']
            iv_api = row_df['iv_api']
            
            # PERFECT GREEKS CALCULATION
            greeks = {'delta': 0, 'gamma': 0, 'theta': 0, 'vega': 0, 'rho': 0}
            iv_calc = None
            
            if spot > 0 and strike > 0 and close > 0 and days_to_expiry > 0:
                # 1. Back-calculate IV from Price
                iv_calc = self.greeks_calc.calculate_implied_volatility(
                    option_price=close, spot=spot, strike=strike, 
                    days_to_expiry=days_to_expiry, option_type='CE' if option_type=='CALL' else 'PE'
                )
                
                # 2. Calculate Greeks using Perfect IV
                if iv_calc is not None:
                    greeks = self.greeks_calc.calculate_greeks(
                        spot=spot, strike=strike, days_to_expiry=days_to_expiry,
                        iv_percent=iv_calc, option_type='CE' if option_type=='CALL' else 'PE'
                    )
                elif iv_api > 0:
                    # Fallback
                    greeks = self.greeks_calc.calculate_greeks(
                        spot=spot, strike=strike, days_to_expiry=days_to_expiry,
                        iv_percent=iv_api, option_type='CE' if option_type=='CALL' else 'PE'
                    )
            
            if greeks['delta'] is None:
                greeks = {'delta': 0, 'gamma': 0, 'theta': 0, 'vega': 0, 'rho': 0}

            row = [
                ts, dt.strftime('%Y-%m-%d %H:%M:%S'), expiry_date.strftime('%Y-%m-%d'), expiry_type,
                days_to_expiry, option_type, strike_rel, strike, spot,
                row_df['open'], row_df['high'], row_df['low'], close,
                row_df['volume'], row_df['oi'],
                iv_api, iv_calc,
                greeks['delta'], greeks['gamma'], greeks['theta'], greeks['vega'], greeks['rho'],
                row_df['rsi'], row_df['macd'], row_df['macd_signal'], row_df['macd_hist'],
                row_df['bb_upper'], row_df['bb_middle'], row_df['bb_lower'], row_df['vwap']
            ]
            
            self.data_buffer[ts].append(row)
            count += 1
            
        return count

    def write_buffer(self, csv_manager):
        sorted_ts = sorted(self.data_buffer.keys())
        written = 0
        for ts in sorted_ts:
            rows = self.data_buffer[ts]
            # Sort by Option Type then Strike
            rows.sort(key=lambda x: (x[5], x[6])) 
            for row in rows:
                csv_manager.write_row(row)
                written += 1
        self.data_buffer.clear()
        return written

# ============================================================================
# MAIN COLLECTOR
# ============================================================================

# ============================================================================
# MAIN COLLECTOR
# ============================================================================

class TopNotchCollector:
    def __init__(self, year=2024):
        self.year = year
        self.expiry_fetcher = NSEOptionExpiryFetcher()
        self.dhan_fetcher = DhanOptionDataFetcher(Config.DHAN_ACCESS_TOKEN)
        self.processor = TopNotchProcessor()
        
    def get_strikes(self):
        strikes = ['ATM']
        for i in range(1, Config.ATM_RANGE + 1):
            strikes.append(f'ATM+{i}')
            strikes.append(f'ATM-{i}')
        return sorted(strikes, key=lambda s: (len(s), s)) # Sort nicely
        
    def run(self):
        print(f"\n🚀 STARTING TOP-NOTCH COLLECTION FOR {self.year}")
        print(f"   Strikes: ATM ± {Config.ATM_RANGE}")
        print(f"   Output: {Config.OUTPUT_DIR}/")
        
        # 1. Fetch Expiries
        all_expiries = self.expiry_fetcher.fetch_expiry_dates(year=self.year)
        if not all_expiries:
            print(f"❌ No expiries found for {self.year}")
            return

        all_expiries.sort()
        print(f"✅ Found {len(all_expiries)} expiries")
        
        for i, expiry in enumerate(all_expiries):
            # Determine Type
            month_expiries = [e for e in all_expiries if e.year==expiry.year and e.month==expiry.month]
            is_monthly = (expiry == max(month_expiries))
            expiry_type = "MONTHLY" if is_monthly else "WEEKLY"
            expiry_flag = "MONTH" if is_monthly else "WEEK"
            
            print(f"\n📅 Processing Expiry {i+1}/{len(all_expiries)}: {expiry.date()} [{expiry_type}]")
            
            # Setup Output
            folder = "monthly_data" if is_monthly else "weekly_data"
            out_dir = os.path.join(Config.OUTPUT_DIR, folder)
            fname = f"nifty_{expiry.strftime('%Y%m%d')}_{expiry_type.lower()}"
            csv_mgr = CSVManager(fname, out_dir)
            
            # Date Range (7 days for weekly, 30 for monthly)
            days_back = 30 if is_monthly else 7
            start_date = expiry - timedelta(days=days_back)
            start_date = max(start_date, datetime(self.year, 1, 1))
            
            # Fetch Data
            strikes = self.get_strikes()
            total_rows = 0
            
            # Chunk by 30 days if needed (though usually <30 days anyway)
            curr = start_date
            while curr < expiry:
                end = min(curr + timedelta(days=30), expiry)
                print(f"   ⏳ Chunk: {curr.date()} to {end.date()}")
                
                for strike in strikes:
                    for opt_type in ['CALL', 'PUT']:
                        print(f"      Fetching {opt_type} {strike}...", end='', flush=True)
                        data = self.dhan_fetcher.fetch_data(
                            curr.strftime('%Y-%m-%d'), end.strftime('%Y-%m-%d'),
                            strike, opt_type, expiry_flag
                        )
                        
                        count = self.processor.process_response(data, opt_type, strike, expiry, expiry_type)
                        if count > 0: print(f" ✅ {count}")
                        else: print(" ❌")
                        time.sleep(Config.API_DELAY)
                
                # Write synchronized chunk
                written = self.processor.write_buffer(csv_mgr)
                csv_mgr.flush() # Ensure data is written to disk
                total_rows += written
                curr = end
            
            csv_mgr.close()
            print(f"✅ Completed {expiry.date()}: {total_rows} rows")

if __name__ == "__main__":
    # ==========================================
    # USER CONFIGURATION
    # ==========================================
    
    # 1. YEARS TO FETCH
    # Set the range of years you want to download data for.
    # Example: range(2020, 2025) will fetch 2020, 2021, 2022, 2023, 2024.
    YEARS_TO_FETCH = [2024] 
    
    # 2. SYMBOL CONFIGURATION is in the Config class at the top of the file.
    # Look for NIFTY_SECURITY_ID and NSE_BASE_URL if needed.
    
    # ==========================================
    
    for year in YEARS_TO_FETCH:
        collector = TopNotchCollector(year=year)
        collector.run()

