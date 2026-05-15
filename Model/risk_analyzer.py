import pandas as pd
import numpy as np

import warnings

warnings.filterwarnings('ignore')

class RiskAnalyzer:

    def calculate_volatility(self, returns: pd.Series, annualize: bool = True) -> float:
        volatility = returns.std()
        if annualize:
            volatility *= np.sqrt(252)
        return volatility

    def calculate_var(self, returns: pd.Series, confidence_level: float = 0.95) -> float:
        var = np.percentile(returns, (1 - confidence_level) * 100)
        return var

    def calculate_cvar(self, returns: pd.Series, confidence_level: float = 0.95) -> float:
        var = self.calculate_var(returns, confidence_level)
        cvar = returns[returns <= var].mean()
        return cvar

    def calculate_sharpe_ratio(self, returns: pd.Series, risk_free_rate: float = 0.02) -> float:
        excess_returns = returns.mean() * 252 - risk_free_rate
        volatility = self.calculate_volatility(returns)
        if volatility == 0:
            return 0.0
        return excess_returns / volatility

    def calculate_beta(self, asset_returns: pd.Series, market_returns: pd.Series) -> float:
        covariance = np.cov(asset_returns, market_returns)[0][1]
        market_variance = np.var(market_returns)
        if market_variance == 0:
            return 0.0
        return covariance / market_variance

    def monte_carlo_simulation(self, returns: pd.Series, initial_value: float,
                               days: int = 252, simulations: int = 1000) -> np.ndarray:
        mean = returns.mean()
        std = returns.std()

        results = np.zeros((simulations, days))

        for i in range(simulations):
            daily_returns = np.random.normal(mean, std, days)
            price_series = initial_value * np.cumprod(1 + daily_returns)
            results[i] = price_series

        return results

