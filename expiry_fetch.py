import requests
import json
import time
import brotli
from datetime import datetime
import pandas as pd
import sys
import os

class NSEOptionExpiryFetcher:
    """
    Production-ready NSE Option Expiry Date Fetcher
    """
    
    def __init__(self):
        self.base_url = "https://www.nseindia.com/api/historicalOR/meta/foCPV/expireDts"
        self.session = requests.Session()
        self.setup_session()
    
    def setup_session(self):
        """Setup session with proper headers"""
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Referer': 'https://www.nseindia.com/option-chain',
            'Sec-Fetch-Dest': 'empty',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Site': 'same-origin',
            'Cache-Control': 'no-cache',
        }
        self.session.headers.update(headers)
    
    def decompress_response(self, response):
        """
        Decompress response content based on encoding
        """
        content = response.content
        encoding = response.headers.get('content-encoding', '').lower()
        
        try:
            if encoding == 'br':
                # Brotli compression (most common for NSE)
                decompressed = brotli.decompress(content)
                return decompressed.decode('utf-8')
            
            elif encoding == 'gzip':
                import gzip
                decompressed = gzip.decompress(content)
                return decompressed.decode('utf-8')
            
            elif encoding == 'deflate':
                import zlib
                decompressed = zlib.decompress(content)
                return decompressed.decode('utf-8')
            
            else:
                # No compression or unknown
                return response.text
                
        except Exception as e:
            print(f"Error decompressing {encoding} content: {e}")
            # Fallback to raw text
            try:
                return response.text
            except:
                return None
    
    def fetch_expiry_dates(self, symbol="NIFTY", instrument="OPTIDX", year=2024, retries=3):
        """
        Fetch option expiry dates with retry logic
        
        Args:
            symbol (str): Symbol name (NIFTY, BANKNIFTY, etc.)
            instrument (str): OPTIDX for indices, OPTSTK for stocks
            year (int): Year for expiry dates
            retries (int): Number of retry attempts
            
        Returns:
            dict: Response data with expiry dates or None if failed
        """
        
        params = {
            'instrument': instrument,
            'symbol': symbol,
            'year': str(year)
        }
        
        for attempt in range(retries):
            try:
                print(f"Fetching {symbol} {instrument} {year} (attempt {attempt + 1}/{retries})...")
                
                response = self.session.get(
                    self.base_url,
                    params=params,
                    timeout=15
                )
                
                if response.status_code == 200:
                    # Decompress the response
                    text_content = self.decompress_response(response)
                    
                    if text_content:
                        try:
                            data = json.loads(text_content)
                            
                            if 'expiresDts' in data:
                                dates_count = len(data['expiresDts'])
                                print(f"✅ Success! Found {dates_count} expiry dates for {symbol}")
                                return data
                            else:
                                print(f"❌ No 'expiresDts' in response for {symbol}")
                                
                        except json.JSONDecodeError as e:
                            print(f"❌ JSON parsing error for {symbol}: {e}")
                    else:
                        print(f"❌ Failed to decompress response for {symbol}")
                
                elif response.status_code == 403:
                    print(f"❌ Access forbidden (403) for {symbol} - NSE blocking request")
                    
                elif response.status_code == 404:
                    print(f"❌ Data not found (404) for {symbol} - check symbol/year")
                    
                else:
                    print(f"❌ HTTP {response.status_code} for {symbol}")
                
            except requests.exceptions.Timeout:
                print(f"⏰ Timeout for {symbol} on attempt {attempt + 1}")
                
            except requests.exceptions.RequestException as e:
                print(f"❌ Request error for {symbol}: {e}")
            
            # Wait before retry (exponential backoff)
            if attempt < retries - 1:
                wait_time = 2 ** attempt
                print(f"⏳ Waiting {wait_time} seconds before retry...")
                time.sleep(wait_time)
        
        print(f"❌ Failed to fetch {symbol} after {retries} attempts")
        return None
    
    def save_to_json(self, data, symbol, instrument, year, output_dir="."):
        """Save data to JSON file"""
        filename = os.path.join(output_dir, f"{symbol}_{instrument}_{year}_expiry.json")
        
        output_data = {
            'metadata': {
                'symbol': symbol,
                'instrument': instrument,
                'year': year,
                'fetched_at': datetime.now().isoformat(),
                'total_dates': len(data.get('expiresDts', []))
            },
            'data': data
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)
        
        return filename
    
    def save_to_csv(self, data, symbol, instrument, year, output_dir="."):
        """Save data to CSV file with analysis"""
        filename = os.path.join(output_dir, f"{symbol}_{instrument}_{year}_expiry.csv")
        
        df = pd.DataFrame({
            'expiry_date': data['expiresDts'],
            'symbol': symbol,
            'instrument': instrument,
            'year': year
        })
        
        # Parse dates and add analysis columns
        df['expiry_datetime'] = pd.to_datetime(df['expiry_date'], format='%d-%b-%Y')
        df['month'] = df['expiry_datetime'].dt.month_name()
        df['day_of_week'] = df['expiry_datetime'].dt.day_name()
        df['week_of_month'] = ((df['expiry_datetime'].dt.day - 1) // 7) + 1
        df['quarter'] = df['expiry_datetime'].dt.quarter
        
        # Sort by date
        df = df.sort_values('expiry_datetime')
        
        df.to_csv(filename, index=False)
        return filename
    
    def analyze_pattern(self, data, symbol):
        """Analyze expiry date patterns"""
        if not data or 'expiresDts' not in data:
            return
        
        dates = pd.to_datetime(data['expiresDts'], format='%d-%b-%Y')
        df = pd.DataFrame({'dates': dates})
        
        print(f"\n📊 Analysis for {symbol}:")
        print("-" * 30)
        
        # Monthly distribution
        monthly_dist = df['dates'].dt.month_name().value_counts()
        print("Monthly distribution:")
        for month, count in monthly_dist.sort_index().items():
            print(f"  {month}: {count} dates")
        
        # Day of week
        dow_dist = df['dates'].dt.day_name().value_counts()
        print(f"\nDay of week distribution:")
        for day, count in dow_dist.items():
            print(f"  {day}: {count} dates")
    
    def close(self):
        """Close the session"""
        self.session.close()


def check_dependencies():
    """Check if required libraries are installed"""
    missing_deps = []
    
    try:
        import brotli
    except ImportError:
        missing_deps.append('brotli')
    
    try:
        import pandas
    except ImportError:
        missing_deps.append('pandas')
    
    try:
        import requests
    except ImportError:
        missing_deps.append('requests')
    
    if missing_deps:
        print(f"❌ Missing dependencies: {', '.join(missing_deps)}")
        print(f"Install with: pip install {' '.join(missing_deps)}")
        return False
    
    return True


def main():
    """Main function"""
    print("NSE Options Expiry Date Fetcher")
    print("=" * 40)
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Create fetcher
    fetcher = NSEOptionExpiryFetcher()
    
    # Define what to fetch
    symbols_to_fetch = [
        ("NIFTY", "OPTIDX", 2024),
        ("BANKNIFTY", "OPTIDX", 2024),
        # Add more symbols as needed:
        # ("NIFTY", "OPTIDX", 2023),
        # ("RELIANCE", "OPTSTK", 2024),
    ]
    
    # Create output directory
    output_dir = "nse_expiry_data"
    os.makedirs(output_dir, exist_ok=True)
    
    successful_fetches = []
    
    try:
        for symbol, instrument, year in symbols_to_fetch:
            print(f"\n🎯 Processing: {symbol} {instrument} {year}")
            
            # Fetch data
            data = fetcher.fetch_expiry_dates(symbol, instrument, year)
            
            if data and 'expiresDts' in data:
                # Save files
                json_file = fetcher.save_to_json(data, symbol, instrument, year, output_dir)
                csv_file = fetcher.save_to_csv(data, symbol, instrument, year, output_dir)
                
                print(f"💾 Saved to: {json_file}")
                print(f"💾 Saved to: {csv_file}")
                
                # Analyze patterns
                fetcher.analyze_pattern(data, symbol)
                
                successful_fetches.append({
                    'symbol': symbol,
                    'instrument': instrument,
                    'year': year,
                    'count': len(data['expiresDts']),
                    'json_file': json_file,
                    'csv_file': csv_file
                })
            
            # Add delay between requests
            time.sleep(1)
    
    finally:
        fetcher.close()
    
    # Final summary
    print(f"\n🏆 Final Summary:")
    print("=" * 20)
    
    if successful_fetches:
        print(f"✅ Successfully fetched {len(successful_fetches)} datasets:")
        
        for result in successful_fetches:
            print(f"  📈 {result['symbol']} {result['instrument']} {result['year']}: {result['count']} dates")
        
        print(f"\n📁 All files saved in: {output_dir}/")
        
    else:
        print("❌ No data fetched successfully")
        print("Check your internet connection and try again")


if __name__ == "__main__":
    main()