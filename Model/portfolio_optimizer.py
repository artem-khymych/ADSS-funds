

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple
from scipy.optimize import minimize
import warnings

warnings.filterwarnings('ignore')


class EnhancedPortfolioOptimizer:

    def __init__(self):
        self.risk_free_rate = 0.02

    def calculate_portfolio_metrics(self, weights: np.ndarray, returns: pd.DataFrame) -> Tuple[float, float]:
        portfolio_return = np.sum(returns.mean() * weights) * 252
        portfolio_std = np.sqrt(np.dot(weights.T, np.dot(returns.cov() * 252, weights)))
        return portfolio_return, portfolio_std

    def negative_sharpe_ratio(self, weights: np.ndarray, returns: pd.DataFrame,
                              risk_free_rate: float = 0.02) -> float:
        p_return, p_std = self.calculate_portfolio_metrics(weights, returns)
        if p_std == 0:
            return 0.0
        return -(p_return - risk_free_rate) / p_std

    def calculate_forecast_score(self, analysis: Dict) -> float:

        current_price = analysis.get('current_price', 0)
        if current_price <= 0:
            return 0.5

        forecasts = analysis.get('forecast', {})
        mc_data = analysis.get('monte_carlo', {})

        scores = []

        forecast_stats = analysis.get('forecast_statistics', {})
        consensus = forecast_stats.get('consensus', current_price)
        expected_return = (consensus - current_price) / current_price
        scores.append(self._normalize_return(expected_return))

        prob_profit = mc_data.get('prob_profit', 0.5)
        prob_significant_gain = mc_data.get('prob_significant_gain', 0)
        mc_score = 0.6 * prob_profit + 0.4 * prob_significant_gain
        scores.append(mc_score)

        percentile_95 = mc_data.get('percentile_95', current_price)
        percentile_5 = mc_data.get('percentile_5', current_price)
        upside = (percentile_95 - current_price) / current_price
        downside = abs((percentile_5 - current_price) / current_price)

        if upside + downside > 0:
            asymmetry_score = upside / (upside + downside)
            scores.append(asymmetry_score)

        forecast_std = forecast_stats.get('std_dev', 0)
        if forecast_std > 0:
            consistency = 1 / (1 + forecast_std / current_price)
            scores.append(consistency)

        return np.mean(scores)

    def calculate_technical_score(self, analysis: Dict) -> float:

        indicators = analysis.get('technical_indicators', {})
        current_price = analysis.get('current_price', 0)

        scores = []

        rsi = indicators.get('RSI', 50)
        if rsi < 30:
            rsi_score = 0.8
        elif rsi > 70:
            rsi_score = 0.3
        else:
            rsi_score = 0.5 + 0.3 * (50 - abs(rsi - 50)) / 20
        scores.append(rsi_score)

        macd = indicators.get('MACD', 0)
        macd_score = 0.5 + np.tanh(macd / current_price * 100) * 0.5
        scores.append(macd_score)

        sma_20 = indicators.get('SMA_20', current_price)
        sma_50 = indicators.get('SMA_50', current_price)

        if current_price > sma_20 > sma_50:
            ma_score = 0.8
        elif current_price > sma_20 and current_price > sma_50:
            ma_score = 0.6
        elif current_price < sma_20 < sma_50:
            ma_score = 0.2
        else:
            ma_score = 0.4
        scores.append(ma_score)

        return np.mean(scores)

    def calculate_risk_score(self, analysis: Dict) -> float:

        volatility = analysis.get('volatility', 0.3)
        var_95 = abs(analysis.get('var_95', -0.05))
        cvar_95 = abs(analysis.get('cvar_95', -0.07))

        vol_score = 1 / (1 + volatility * 10)
        var_score = 1 / (1 + var_95 * 20)
        cvar_score = 1 / (1 + cvar_95 * 15)

        mc_data = analysis.get('monte_carlo', {})
        prob_loss = mc_data.get('prob_significant_loss', 0.2)
        loss_score = 1 - prob_loss

        return np.mean([vol_score, var_score, cvar_score, loss_score])

    def calculate_composite_score(self, analysis: Dict,
                                  forecast_weight: float = 0.4,
                                  technical_weight: float = 0.3,
                                  risk_weight: float = 0.3) -> Dict:

        forecast_score = self.calculate_forecast_score(analysis)
        technical_score = self.calculate_technical_score(analysis)
        risk_score = self.calculate_risk_score(analysis)

        composite = (forecast_score * forecast_weight +
                     technical_score * technical_weight +
                     risk_score * risk_weight)

        return {
            'composite': composite,
            'forecast': forecast_score,
            'technical': technical_score,
            'risk': risk_score,
            'sharpe_ratio': analysis.get('sharpe_ratio', 0)
        }

    def _normalize_return(self, return_value: float) -> float:
        # Використовуємо sigmoid для нормалізації
        return 1 / (1 + np.exp(-return_value * 10))

    def build_enhanced_three_portfolios(self, portfolio, analyses: Dict[str, Dict]) -> Dict[str, Dict[str, float]]:

        returns_df = portfolio.get_portfolio_returns()
        allocation = portfolio.get_asset_allocation()
        tickers = list(allocation.keys())
        n = len(tickers)

        result = {'stable': {}, 'optimal': {}, 'risky': {}}

        if returns_df.empty or n == 0:
            for k in result:
                for t in tickers:
                    result[k][t] = float(1.0 / n) if n else 0.0
            return result

        scores = {}
        for ticker in tickers:
            if ticker in analyses:
                scores[ticker] = self.calculate_composite_score(analyses[ticker])
            else:
                scores[ticker] = {
                    'composite': 0.5,
                    'forecast': 0.5,
                    'technical': 0.5,
                    'risk': 0.5,
                    'sharpe_ratio': 0
                }

        stable_weights = self._build_stable_portfolio(returns_df, tickers, scores)
        for t, w in zip(tickers, stable_weights):
            result['stable'][t] = float(w)

        optimal_weights = self._build_optimal_portfolio(returns_df, tickers, scores)
        for t, w in zip(tickers, optimal_weights):
            result['optimal'][t] = float(w)

        risky_weights = self._build_risky_portfolio(tickers, scores)
        for t, w in zip(tickers, risky_weights):
            result['risky'][t] = float(w)

        return result

    def _build_stable_portfolio(self, returns_df: pd.DataFrame,
                                tickers: List[str],
                                scores: Dict) -> np.ndarray:

        n = len(tickers)

        def objective(w):
            return self.calculate_portfolio_metrics(w, returns_df)[1]  # std

        def enhanced_objective(w):
            base_risk = objective(w)
            risk_scores = np.array([scores[t]['risk'] for t in tickers])
            risk_bonus = -np.dot(w, risk_scores) * 0.1
            return base_risk + risk_bonus

        constraints = {'type': 'eq', 'fun': lambda x: np.sum(x) - 1}
        bounds = tuple((0, 0.4) for _ in range(n))
        initial = np.array([1 / n] * n)

        result = minimize(enhanced_objective, initial, method='SLSQP',
                          bounds=bounds, constraints=constraints)

        return result.x

    def _build_optimal_portfolio(self, returns_df: pd.DataFrame,
                                 tickers: List[str],
                                 scores: Dict) -> np.ndarray:

        n = len(tickers)

        def enhanced_sharpe(w):
            sharpe = self.negative_sharpe_ratio(w, returns_df, self.risk_free_rate)
            # Додаємо бонус за високий composite score
            composite_scores = np.array([scores[t]['composite'] for t in tickers])
            composite_bonus = -np.dot(w, composite_scores) * 0.3
            return sharpe + composite_bonus

        constraints = {'type': 'eq', 'fun': lambda x: np.sum(x) - 1}
        bounds = tuple((0, 0.5) for _ in range(n))
        initial = np.array([1 / n] * n)

        result = minimize(enhanced_sharpe, initial, method='SLSQP',
                          bounds=bounds, constraints=constraints)

        return result.x

    def _build_risky_portfolio(self, tickers: List[str],
                               scores: Dict) -> np.ndarray:

        n = len(tickers)

        forecast_scores = np.array([scores[t]['forecast'] for t in tickers])
        technical_scores = np.array([scores[t]['technical'] for t in tickers])

        combined_scores = 0.6 * forecast_scores + 0.4 * technical_scores

        if np.all(combined_scores == 0):
            weights = np.array([1.0 / n] * n)
        else:
            shifted = combined_scores - combined_scores.min() + 0.01
            powered = shifted ** 2
            weights = powered / powered.sum()

        weights = np.clip(weights, 0.05, 0.6)
        weights = weights / weights.sum()

        return weights

    def calculate_portfolio_expected_metrics(self, weights: Dict[str, float],
                                             analyses: Dict[str, Dict]) -> Dict:

        tickers = list(weights.keys())
        weight_array = np.array([weights[t] for t in tickers])

        expected_returns = []
        for ticker in tickers:
            if ticker in analyses:
                analysis = analyses[ticker]
                expected_ret = analysis.get('expected_returns', {}).get('30d', 0)
                expected_returns.append(expected_ret)
            else:
                expected_returns.append(0)

        expected_returns = np.array(expected_returns)
        portfolio_expected_return = np.dot(weight_array, expected_returns)

        # Risk metrics
        volatilities = []
        vars = []
        for ticker in tickers:
            if ticker in analyses:
                volatilities.append(analyses[ticker].get('volatility', 0.2))
                vars.append(abs(analyses[ticker].get('var_95', -0.05)))
            else:
                volatilities.append(0.2)
                vars.append(0.05)

        portfolio_vol = np.sqrt(np.dot(weight_array ** 2, np.array(volatilities) ** 2))
        portfolio_var = np.dot(weight_array, np.array(vars))

        composite_scores = []
        for ticker in tickers:
            if ticker in analyses:
                score = self.calculate_composite_score(analyses[ticker])
                composite_scores.append(score['composite'])
            else:
                composite_scores.append(0.5)

        portfolio_score = np.dot(weight_array, np.array(composite_scores))

        return {
            'expected_return': portfolio_expected_return,
            'expected_volatility': portfolio_vol,
            'expected_var': portfolio_var,
            'expected_sharpe': portfolio_expected_return / portfolio_vol if portfolio_vol > 0 else 0,
            'composite_score': portfolio_score
        }

