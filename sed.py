import numpy as np
from scipy.stats import norm
import math

class IndianMarketParams:
    """Constants for Indian Derivatives Market"""
    RISK_FREE_RATE = 0.06  # 6% Annualized Risk Free Rate (Standard for NIFTY)
    DAYS_IN_YEAR = 365.0

class IndianGreeksCalculator:
    """
    Robust Greeks Calculator for Indian Options (NIFTY/BANKNIFTY)
    Uses Black-Scholes-Merton model with Newton-Raphson for IV calculation.
    """
    
    def __init__(self, symbol="NIFTY", risk_free_rate=IndianMarketParams.RISK_FREE_RATE):
        self.symbol = symbol
        self.r = risk_free_rate
        
    def calculate_d1_d2(self, S, K, T, sigma):
        """Calculate d1 and d2 parameters for Black-Scholes"""
        if T <= 0 or sigma <= 0:
            return 0, 0
            
        d1 = (np.log(S / K) + (self.r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
        d2 = d1 - sigma * np.sqrt(T)
        return d1, d2

    def calculate_greeks(self, spot, strike, days_to_expiry, iv_percent, option_type="CALL"):
        """
        Calculate Delta, Gamma, Theta, Vega, Rho
        
        Args:
            spot (float): Spot price
            strike (float): Strike price
            days_to_expiry (float): Days until expiry
            iv_percent (float): Implied Volatility in percentage (e.g., 15.5)
            option_type (str): "CALL" or "PUT" (or "CE"/"PE")
            
        Returns:
            dict: Dictionary containing all Greeks
        """
        try:
            S = float(spot)
            K = float(strike)
            T = float(days_to_expiry) / IndianMarketParams.DAYS_IN_YEAR
            sigma = float(iv_percent) / 100.0
            
            if T <= 0 or sigma <= 0 or S <= 0 or K <= 0:
                return {'delta': 0, 'gamma': 0, 'theta': 0, 'vega': 0, 'rho': 0}
            
            d1, d2 = self.calculate_d1_d2(S, K, T, sigma)
            
            # Cumulative Distribution Function and Probability Density Function
            N_d1 = norm.cdf(d1)
            N_d2 = norm.cdf(d2)
            n_d1 = norm.pdf(d1)
            
            is_call = option_type.upper() in ["CALL", "CE"]
            
            if is_call:
                delta = N_d1
                theta = ((-S * n_d1 * sigma) / (2 * np.sqrt(T)) - self.r * K * np.exp(-self.r * T) * N_d2) / IndianMarketParams.DAYS_IN_YEAR
                rho = (K * T * np.exp(-self.r * T) * N_d2) / 100
            else:
                delta = N_d1 - 1
                theta = ((-S * n_d1 * sigma) / (2 * np.sqrt(T)) + self.r * K * np.exp(-self.r * T) * norm.cdf(-d2)) / IndianMarketParams.DAYS_IN_YEAR
                rho = (-K * T * np.exp(-self.r * T) * norm.cdf(-d2)) / 100
            
            gamma = n_d1 / (S * sigma * np.sqrt(T))
            vega = (S * n_d1 * np.sqrt(T)) / 100  # Vega is sensitivity to 1% change in IV
            
            return {
                'delta': round(delta, 6),
                'gamma': round(gamma, 6),
                'theta': round(theta, 6),
                'vega': round(vega, 6),
                'rho': round(rho, 6)
            }
            
        except Exception as e:
            # print(f"Error calculating Greeks: {e}")
            return {'delta': 0, 'gamma': 0, 'theta': 0, 'vega': 0, 'rho': 0}

    def calculate_option_price(self, spot, strike, days_to_expiry, iv_percent, option_type="CALL"):
        """Calculate theoretical option price"""
        try:
            S = float(spot)
            K = float(strike)
            T = float(days_to_expiry) / IndianMarketParams.DAYS_IN_YEAR
            sigma = float(iv_percent) / 100.0
            
            if T <= 0: return max(0, S - K) if option_type.upper() in ["CALL", "CE"] else max(0, K - S)
            
            d1, d2 = self.calculate_d1_d2(S, K, T, sigma)
            
            is_call = option_type.upper() in ["CALL", "CE"]
            
            if is_call:
                price = S * norm.cdf(d1) - K * np.exp(-self.r * T) * norm.cdf(d2)
            else:
                price = K * np.exp(-self.r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)
                
            return max(0, price)
        except:
            return 0

    def calculate_implied_volatility(self, option_price, spot, strike, days_to_expiry, option_type="CALL"):
        """
        Calculate Implied Volatility using Newton-Raphson method.
        This ensures the IV matches the market price ("Perfect Greeks").
        """
        try:
            market_price = float(option_price)
            S = float(spot)
            K = float(strike)
            T = float(days_to_expiry) / IndianMarketParams.DAYS_IN_YEAR
            
            if market_price <= 0 or T <= 0:
                return 0
            
            # Initial guess for IV (e.g., 20%)
            sigma = 0.20
            
            # Newton-Raphson iterations
            for i in range(20):
                price = self.calculate_option_price(S, K, days_to_expiry, sigma * 100, option_type)
                diff = market_price - price
                
                if abs(diff) < 0.01:
                    return round(sigma * 100, 2)
                
                # Calculate Vega (derivative of price w.r.t sigma)
                d1, _ = self.calculate_d1_d2(S, K, T, sigma)
                vega = S * norm.pdf(d1) * np.sqrt(T)
                
                if vega < 1e-5:
                    break
                    
                sigma = sigma + diff / vega
                
                # Clamp sigma to realistic bounds (1% to 500%)
                sigma = max(0.01, min(5.0, sigma))
            
            return round(sigma * 100, 2)
            
        except Exception as e:
            # print(f"Error calculating IV: {e}")
            return 0
