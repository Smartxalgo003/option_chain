"""
LSTM Trainer for NIFTY Options
==============================
Trains LSTM models on Top-Notch Options Data.
Separates Weekly and Monthly models.
Uses ALL Features and Correctly Groups by Contract.
Saves artifacts for AWS deployment.
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
import tensorflow as tf
from sklearn.preprocessing import MinMaxScaler
from sklearn.model_selection import train_test_split
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
from glob import glob

# Configuration
DATA_DIR = "top_notch_options_data"
MODELS_DIR = "models"
SEQ_LENGTH = 60  # Lookback window

# ALL FEATURES (23 Features)
FEATURES = [
    'days_to_expiry', 'strike_price', 'spot_price',
    'open', 'high', 'low', 'close', 'volume', 'oi',
    'iv_calculated',
    'delta', 'gamma', 'theta', 'vega', 'rho',
    'rsi', 'macd', 'macd_signal', 'macd_hist',
    'bb_upper', 'bb_middle', 'bb_lower', 'vwap'
]
TARGET = 'close' # Predicting next close price

def load_data(mode):
    """Load and merge all CSVs for a given mode (weekly/monthly)"""
    path = os.path.join(DATA_DIR, f"{mode}_data", "*.csv")
    files = glob(path)
    
    if not files:
        print(f"⚠️ No data found for {mode}")
        return pd.DataFrame()
        
    print(f"   📂 Loading {len(files)} files for {mode}...")
    dfs = []
    for f in files:
        try:
            df = pd.read_csv(f)
            dfs.append(df)
        except Exception as e:
            print(f"   ❌ Error reading {f}: {e}")
            
    if not dfs: return pd.DataFrame()
    
    full_df = pd.concat(dfs, ignore_index=True)
    return full_df

def create_sequences(data, seq_length):
    """Create sequences for LSTM"""
    xs, ys = [], []
    for i in range(len(data) - seq_length):
        x = data[i:(i + seq_length)]
        y = data[i + seq_length, 6] # Index 6 is 'close' in our FEATURES list
        xs.append(x)
        ys.append(y)
    return np.array(xs), np.array(ys)

def train_model(mode):
    """Train LSTM model for a specific mode"""
    print(f"\n🚀 STARTING TRAINING FOR {mode.upper()}")
    
    # 1. Load Data
    df = load_data(mode)
    if df.empty:
        print("❌ Skipping: No data")
        return
    
    # Ensure features exist
    missing = [f for f in FEATURES if f not in df.columns]
    if missing:
        print(f"❌ Missing features: {missing}")
        return
        
    # 2. Preprocessing & Grouping
    print("   🔄 Grouping by contract and creating sequences...")
    
    # Handle NaNs globally first
    df = df.fillna(0)
    
    # Initialize Scaler
    scaler = MinMaxScaler()
    
    # We need to scale the data. 
    # Strategy: Fit scaler on ALL data, then transform per group? 
    # Yes, fitting on all data captures the global range.
    print("   ⚖️  Scaling data...")
    df[FEATURES] = scaler.fit_transform(df[FEATURES])
    
    # Save Scaler
    os.makedirs(MODELS_DIR, exist_ok=True)
    scaler_path = os.path.join(MODELS_DIR, f"{mode}_scaler.pkl")
    joblib.dump(scaler, scaler_path)
    print(f"   💾 Scaler saved: {scaler_path}")
    
    all_X, all_y = [], []
    
    # Group by Contract (Expiry, Option Type, Strike)
    # This ensures we don't mix data from different contracts in one sequence
    grouped = df.groupby(['expiry_date', 'option_type', 'strike_price'])
    
    for name, group in grouped:
        # Sort by time
        group = group.sort_values('timestamp')
        
        if len(group) <= SEQ_LENGTH:
            continue
            
        # Extract features matrix
        data = group[FEATURES].values
        
        # Create sequences for this specific contract
        X, y = create_sequences(data, SEQ_LENGTH)
        
        if len(X) > 0:
            all_X.append(X)
            all_y.append(y)
            
    if not all_X:
        print("⚠️ Not enough data for sequences")
        return
        
    # Concatenate all sequences
    X_final = np.concatenate(all_X)
    y_final = np.concatenate(all_y)
    
    print(f"   📊 Generated {len(X_final)} sequences from {len(grouped)} contracts")

    # Split Data
    X_train, X_test, y_train, y_test = train_test_split(X_final, y_final, test_size=0.2, shuffle=False)
    
    # 3. Build Model
    model = Sequential([
        LSTM(50, return_sequences=True, input_shape=(SEQ_LENGTH, len(FEATURES))),
        Dropout(0.2),
        LSTM(50, return_sequences=False),
        Dropout(0.2),
        Dense(25),
        Dense(1)
    ])
    
    model.compile(optimizer='adam', loss='mean_squared_error')
    
    # 4. Train
    print("   🧠 Training model...")
    history = model.fit(
        X_train, y_train,
        batch_size=32,
        epochs=5, 
        validation_data=(X_test, y_test),
        verbose=1
    )
    
    # 5. Evaluate
    loss = model.evaluate(X_test, y_test, verbose=0)
    print(f"   📉 Test Loss (MSE): {loss:.6f}")
    
    # Save Model
    model_path = os.path.join(MODELS_DIR, f"{mode}_model.keras")
    model.save(model_path)
    print(f"   💾 Model saved: {model_path}")
    
    # Save Metrics
    metrics = {
        "mode": mode,
        "test_loss_mse": loss,
        "epochs": 5,
        "training_samples": len(X_train),
        "features": FEATURES
    }
    
    metrics_path = os.path.join(MODELS_DIR, f"{mode}_metrics.json")
    with open(metrics_path, 'w') as f:
        json.dump(metrics, f, indent=2)
    print(f"   💾 Metrics saved: {metrics_path}")

def main():
    print("LSTM TRAINER (ENHANCED)")
    print("=======================")
    print(f"Features: {len(FEATURES)}")
    
    # Train Weekly
    train_model("weekly")
    
    # Train Monthly
    train_model("monthly")
    
    print("\n✅ DONE")

if __name__ == "__main__":
    main()
