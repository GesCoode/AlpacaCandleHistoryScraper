from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
import pandas as pd
import datetime
import os
import pytz
import pandas_market_calendars as mcal

# === CONFIG ===
API_KEY = ""
API_SECRET = ""

client = StockHistoricalDataClient(API_KEY, API_SECRET)

# Date range
start_date = datetime.datetime(2025, 1, 1)
end_date = datetime.datetime(2025, 5, 1)

# Filters
MarketOpen = "09:30"   # ET
MarketClosed = "16:00" # ET

market_open_time = datetime.datetime.strptime(MarketOpen, "%H:%M").time()
market_close_time = datetime.datetime.strptime(MarketClosed, "%H:%M").time()

et = pytz.timezone("US/Eastern")

output_folder = r"C:\Users\jeroe\Desktop\Stock\Datasets 2025-2025 4 months"
os.makedirs(output_folder, exist_ok=True)

# Stock list
stocks = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "NVDA", "JPM", "V", "JNJ",
    "WMT", "PG", "DIS", "HD", "BAC", "MA", "NFLX", "ADBE", "PYPL", "CSCO",
    "XOM", "CVX", "KO", "PEP", "NKE", "INTC", "T", "CRM", "ORCL", "MRK",
    "IBM", "ABBV", "MCD", "COST", "WFC", "QCOM", "ACN", "UPS", "BA", "BMY",
    "TXN", "LLY", "LOW", "CAT", "GE", "MMM", "DE", "SPG", "GS", "F",
    "PLD", "AMGN", "MDT", "SCHW", "NOW", "GM", "ISRG", "LMT", "ADP",
    "SYK", "CB", "ZTS", "CI", "CME", "MO", "CCI", "TMO", "EL",
    "VRTX", "BDX", "SO", "SHW", "FIS", "CL", "DUK", "CSX", "PNC",
    "ATVI", "EW", "EMR", "APD", "ICE", "CTAS", "MNST", "MET", "AEP", "EXC",
    "DHR", "ITW", "NEM", "KMB", "KR", "HUM", "MCO", "AIG", "ALL"
]

# --- Get actual trading days using NYSE calendar ---
nyse = mcal.get_calendar("NYSE")
schedule = nyse.schedule(start_date=start_date, end_date=end_date)
trading_days = schedule.index  # actual trading days

print(f"Total trading days: {len(trading_days)}")

print("Starting Alpaca data fetch with trading calendar...")

for symbol in stocks:
    print(f"\n📈 Fetching {symbol}...")
    try:
        request_params = StockBarsRequest(
            symbol_or_symbols=[symbol],
            timeframe=TimeFrame.Minute,
            start=start_date,
            end=end_date
        )
        bars = client.get_stock_bars(request_params)
        df = bars.df.reset_index()

        if df.empty:
            print(f"⚠️ No data for {symbol}")
            continue

        # Convert timestamps to US Eastern
        df["timestamp"] = pd.to_datetime(df["timestamp"]).dt.tz_convert(et)
        df["symbol"] = symbol

        # --- Create full minute index based on trading days ---
        full_index = []
        for day in trading_days:
            day = day.tz_localize(et)
            day_start = datetime.datetime.combine(day.date(), market_open_time).replace(tzinfo=et)
            day_end = datetime.datetime.combine(day.date(), market_close_time).replace(tzinfo=et)
            minutes = pd.date_range(start=day_start, end=day_end, freq="1min")
            full_index.extend(minutes)

        df = df.set_index("timestamp").reindex(full_index)
        df["symbol"] = df["symbol"].ffill()

        # --- Only keep rows starting from the first real bar ---
        first_valid_index = df["open"].first_valid_index()
        if first_valid_index is not None:
            df = df.loc[first_valid_index:]  # remove all synthetic minutes before first real bar
            numeric_cols = ["open", "high", "low", "close", "volume", "trade_count", "vwap"]
            df.loc[:, numeric_cols] = df.loc[:, numeric_cols].ffill().fillna(0.0)
        else:
            # If somehow there are no valid bars, just skip
            print(f"⚠️ No valid bars for {symbol}")
            continue

        # Ensure all numeric columns are properly numeric
        numeric_cols = ["open", "high", "low", "close", "volume", "trade_count", "vwap"]
        df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)

        df.reset_index(inplace=True)
        df.rename(columns={"index": "timestamp"}, inplace=True)

        # --- Save CSV ---
        filename = f"{symbol}_{start_date.strftime('%Y-%m-%d')}_{end_date.strftime('%Y-%m-%d')}.csv"
        filepath = os.path.join(output_folder, filename)
        df.to_csv(filepath, index=False, float_format="%.6f")

        synthetic_count = (df["volume"] == 0).sum()
        print(f"✅ Saved {filepath} | {len(df)} rows ({synthetic_count} synthetic)")

    except Exception as e:
        print(f"❌ Error fetching {symbol}: {e}")

