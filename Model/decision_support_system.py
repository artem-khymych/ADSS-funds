import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from scipy.optimize import minimize
from scipy.stats import norm
import warnings

from Model.asset import Asset
from Model.data_processor import DataProcessor
from Model.forecast_model_tuned import ForecastModelTuned
from Model.portfolio import Portfolio
from Model.portfolio_optimizer import  EnhancedPortfolioOptimizer
from Model.risk_analyzer import RiskAnalyzer


class DecisionSupportSystem:

    def __init__(self):
        self.portfolios: List[Portfolio] = []
        self.data_processor = DataProcessor()
        self.risk_analyzer = RiskAnalyzer()
        self.forecast_model = ForecastModelTuned()
        self.enhanced_optimizer = EnhancedPortfolioOptimizer()
    def create_portfolio(self, name: str) -> Portfolio:
        portfolio = Portfolio(name)
        self.portfolios.append(portfolio)
        return portfolio

    @staticmethod
    def _compute_acf(values: np.ndarray, nlags: int) -> np.ndarray:
        if len(values) < 2:
            return np.array([1.0])

        centered = values - np.mean(values)
        variance = np.dot(centered, centered)
        if variance <= 0:
            return np.array([1.0])

        max_lag = min(nlags, len(centered) - 1)
        acf = [1.0]
        for lag in range(1, max_lag + 1):
            cov = np.dot(centered[:-lag], centered[lag:])
            acf.append(float(cov / variance))
        return np.array(acf)

    @staticmethod
    def _compute_pacf_from_acf(acf: np.ndarray) -> np.ndarray:
        if len(acf) <= 1:
            return np.array([1.0])

        pacf = np.zeros(len(acf), dtype=float)
        pacf[0] = 1.0

        for lag in range(1, len(acf)):
            matrix = np.empty((lag, lag), dtype=float)
            for row in range(lag):
                for col in range(lag):
                    matrix[row, col] = acf[abs(row - col)]
            rhs = acf[1:lag + 1]
            try:
                coeffs = np.linalg.solve(matrix, rhs)
                pacf[lag] = float(coeffs[-1])
            except np.linalg.LinAlgError:
                pacf[lag] = np.nan

        return pacf

    def _build_correlation_diagnostics(self, series: pd.Series, max_lags: int = 20) -> Dict:
        clean = series.dropna().astype(float)
        if clean.empty:
            return {"lags": [0], "acf": [1.0], "pacf": [1.0]}

        values = clean.to_numpy()
        lags = min(max_lags, max(len(values) // 2, 1), len(values) - 1 if len(values) > 1 else 0)
        acf = self._compute_acf(values, lags)
        pacf = self._compute_pacf_from_acf(acf)

        return {
            "lags": list(range(len(acf))),
            "acf": [float(v) for v in acf],
            "pacf": [float(v) for v in pacf],
        }

    def analyze_asset_enhanced(self, ticker: str, period: str = "2y") -> Dict:

        asset = Asset(ticker=ticker, quantity=1)
        asset.load_data(period)

        if asset.data.empty:
            return {'error': f'No data available for {ticker}'}

        processed_data = self.data_processor.validate_data(asset.data)
        processed_data = self.data_processor.fill_missing_values(processed_data)
        processed_data = self.data_processor.calculate_technical_indicators(processed_data)

        returns = asset.get_returns()
        current_price = asset.get_current_price()
        diagnostics = self._build_correlation_diagnostics(returns, max_lags=20)

        """        
        forecast_arima = self.forecast_model.arima_forecast(
            processed_data['Close'], periods=30
        )
        forecast_random_forest = self.forecast_model.random_forest_forecast(
            processed_data['Close'], periods=30
        )
        forecast_xgboost = self.forecast_model.xgboost_forecast(
            processed_data['Close'], periods=30
        )"""
        mc_simulations = self.risk_analyzer.monte_carlo_simulation(
            returns, current_price, days=252, simulations=1000
        )

        final_prices = mc_simulations[:, -1]
        mc_stats = {
            'mean_final_price': final_prices.mean(),
            'median_final_price': np.median(final_prices),
            'std_final_price': final_prices.std(),
            'percentile_5': np.percentile(final_prices, 5),
            'percentile_25': np.percentile(final_prices, 25),
            'percentile_75': np.percentile(final_prices, 75),
            'percentile_95': np.percentile(final_prices, 95),
            'min_price': final_prices.min(),
            'max_price': final_prices.max(),
            'prob_profit': (final_prices > current_price).sum() / len(final_prices),
            'prob_loss': (final_prices < current_price).sum() / len(final_prices),
            'prob_significant_gain': (final_prices > current_price * 1.1).sum() / len(final_prices),
            'prob_significant_loss': (final_prices < current_price * 0.9).sum() / len(final_prices),
        }

        """# Збираємо всі прогнози
        forecast_dict = {
            'arima_30d': forecast_arima.iloc[-1],
            'rf_30d': forecast_random_forest.iloc[-1],
            'xgboost_30d': forecast_xgboost.iloc[-1]
        }"""

        """valid_forecasts = [v for v in forecast_dict.values() if not np.isnan(v)]
        consensus_forecast = np.mean(valid_forecasts) if valid_forecasts else current_price

        # Розрахунок довірчих інтервалів
        forecast_std = np.std(valid_forecasts) if len(valid_forecasts) > 1 else 0"""

        analysis = {
            'ticker': ticker,
            'current_price': current_price,
            'volatility': self.risk_analyzer.calculate_volatility(returns),
            'var_95': self.risk_analyzer.calculate_var(returns, 0.95),
            'cvar_95': self.risk_analyzer.calculate_cvar(returns, 0.95),
            'sharpe_ratio': self.risk_analyzer.calculate_sharpe_ratio(returns),
            'technical_indicators': {
                'RSI': processed_data['RSI'].iloc[-1],
                'MACD': processed_data['MACD'].iloc[-1],
                'SMA_20': processed_data['SMA_20'].iloc[-1],
                'SMA_50': processed_data['SMA_50'].iloc[-1],
                'EMA_20': processed_data['EMA_20'].iloc[-1],
                'Signal_Line': processed_data['Signal_Line'].iloc[-1],
                'BB_Upper': processed_data['BB_Upper'].iloc[-1],
                'BB_Lower': processed_data['BB_Lower'].iloc[-1],
            },
            'monte_carlo': mc_stats,
            'correlation_diagnostics': diagnostics,
        }
        return analysis
        """            
        'forecast': forecast_dict,
        'forecast_statistics': {
            'consensus': consensus_forecast,
            'std_dev': forecast_std,
            'confidence_interval_lower': consensus_forecast - 1.96 * forecast_std,
            'confidence_interval_upper': consensus_forecast + 1.96 * forecast_std,
            'min_forecast': min(valid_forecasts) if valid_forecasts else current_price,
            'max_forecast': max(valid_forecasts) if valid_forecasts else current_price,
        },
        
        'expected_returns': {
            '30d': ((consensus_forecast - current_price) / current_price),
            'best_case': ((mc_stats['percentile_95'] - current_price) / current_price),
            'worst_case': ((mc_stats['percentile_5'] - current_price) / current_price),
        }
        """



    def get_forecast_scenarios(self, analysis: Dict, investment_amount: float = 10000) -> List[Dict]:

        current_price = analysis.get('current_price', 0)
        if current_price <= 0:
            return []

        shares = investment_amount / current_price
        forecasts = analysis.get('forecast', {})
        mc_data = analysis.get('monte_carlo', {})

        scenarios = []

        for method, price in forecasts.items():
            profit = (price - current_price) * shares
            return_pct = ((price - current_price) / current_price) * 100

            scenarios.append({
                'name': f'{method.upper()} (30 days)',
                'price': price,
                'profit': profit,
                'return_pct': return_pct,
                'type': 'forecast'
            })

        mc_scenarios = [
            ('Песимістичний (5%)', mc_data.get('percentile_5', current_price), 0.05),
            ('Реалістичний (50%)', mc_data.get('mean_final_price', current_price), 0.50),
            ('Оптимістичний (95%)', mc_data.get('percentile_95', current_price), 0.95),
        ]

        for name, price, probability in mc_scenarios:
            profit = (price - current_price) * shares
            return_pct = ((price - current_price) / current_price) * 100

            scenarios.append({
                'name': name,
                'price': price,
                'profit': profit,
                'return_pct': return_pct,
                'probability': probability,
                'type': 'monte_carlo'
            })

        return scenarios
    def analyze_asset(self, ticker: str, period: str = "2y") -> Dict:
        asset = Asset(ticker=ticker, quantity=1)
        asset.load_data(period)

        if asset.data.empty:
            return {'error': f'No data available for {ticker}'}

        processed_data = self.data_processor.validate_data(asset.data)
        processed_data = self.data_processor.fill_missing_values(processed_data)
        processed_data = self.data_processor.calculate_technical_indicators(processed_data)

        returns = asset.get_returns()

        forecast_lstm = self.forecast_model.lstm_forecast(
            processed_data['Close'], periods=30
        )
        forecast_arima = self.forecast_model.arima_forecast(
            processed_data['Close'], periods=30
        )

        forecast_transformer = self.forecast_model.transformer_forecast(
            processed_data['Close'], periods=30
        )
        forecast_random_forest = self.forecast_model.random_forest_forecast(
            processed_data['Close'], periods=30
        )
        forecast_xgboost = self.forecast_model.xgboost_forecast(
            processed_data['Close'], periods=30
        )

        mc_simulations = self.risk_analyzer.monte_carlo_simulation(
            returns, asset.get_current_price(), days=252, simulations=1000
        )

        analysis = {
            'ticker': ticker,
            'current_price': asset.get_current_price(),
            'volatility': self.risk_analyzer.calculate_volatility(returns),
            'var_95': self.risk_analyzer.calculate_var(returns, 0.95),
            'cvar_95': self.risk_analyzer.calculate_cvar(returns, 0.95),
            'sharpe_ratio': self.risk_analyzer.calculate_sharpe_ratio(returns),
            'technical_indicators': {
                'RSI': processed_data['RSI'].iloc[-1],
                'MACD': processed_data['MACD'].iloc[-1],
                'SMA_20': processed_data['SMA_20'].iloc[-1],
                'SMA_50': processed_data['SMA_50'].iloc[-1]
            },
            'forecast': {
                'lstm_30d': forecast_lstm.iloc[-1],
                'arima_30d': forecast_arima.iloc[-1],
                #'prophet_30d': forecast_prophet.iloc[-1],
                'transformer_30d': forecast_transformer.iloc[-1],
                'rf_30d': forecast_random_forest.iloc[-1],
                'xgboost_30d': forecast_xgboost.iloc[-1]
            },
            'monte_carlo': {
                'mean_final_price': mc_simulations[:, -1].mean(),
                'percentile_5': np.percentile(mc_simulations[:, -1], 5),
                'percentile_95': np.percentile(mc_simulations[:, -1], 95)
            }
        }

        return analysis

    def compare_assets(self, tickers: List[str]) -> pd.DataFrame:
        results = []

        for ticker in tickers:
            analysis = self.analyze_asset(ticker)
            if 'error' not in analysis:
                results.append({
                    'Ticker': ticker,
                    'Price': analysis['current_price'],
                    'Volatility': analysis['volatility'],
                    'Sharpe': analysis['sharpe_ratio'],
                    'VaR_95': analysis['var_95'],
                    'CVaR_95': analysis['cvar_95']
                })

        return pd.DataFrame(results)

    def stress_test_portfolio(self, portfolio: Portfolio, scenarios: Dict[str, float]) -> Dict:
        current_value = portfolio.get_total_value()
        results = {}

        for scenario_name, shock_percent in scenarios.items():
            shocked_value = current_value * (1 + shock_percent)
            loss = current_value - shocked_value
            results[scenario_name] = {
                'shocked_value': shocked_value,
                'loss': loss,
                'loss_percent': shock_percent * 100
            }

        return results

    '''    
    def build_three_portfolios(self, portfolio: Portfolio) -> Dict[str, Dict[str, float]]:
        """
        Given a Portfolio with assets loaded, produce:
         - 'stable' : min variance weights (from optimizer)
         - 'optimal': max Sharpe weights
         - 'risky'  : tilt weights by expected returns (top returns get more)
        """
        returns_df = portfolio.get_portfolio_returns()
        allocation = portfolio.get_asset_allocation()
        tickers = list(allocation.keys())
        n = len(tickers)
        result = {'stable': {}, 'optimal': {}, 'risky': {}}

        if returns_df.empty or n == 0:
            # default equal splits
            for k in result:
                for t in tickers:
                    result[k][t] = float(1.0 / n) if n else 0.0
            return result

        opt = self.optimizer.markowitz_optimization(returns_df)
        # assign stable = min_variance, optimal = max_sharpe
        min_var_w = opt.get('min_variance', np.array([1.0 / n] * n))
        max_sharpe_w = opt.get('max_sharpe', np.array([1.0 / n] * n))

        for t, w in zip(tickers, min_var_w):
            result['stable'][t] = float(w)
        for t, w in zip(tickers, max_sharpe_w):
            result['optimal'][t] = float(w)

        # risky: take expected returns and normalize, then amplify (e.g., square) to increase tilt
        expected_returns = returns_df.mean().values
        if np.all(expected_returns == 0):
            risky_w = np.array([1.0 / n] * n)
        else:
            # shift to positive then power to increase tilt
            shifted = expected_returns - expected_returns.min() + 1e-6
            tilted = shifted ** 1.5
            risky_w = tilted / tilted.sum()
        for t, w in zip(tickers, risky_w):
            result['risky'][t] = float(w)

        return result
        '''

    def build_three_portfolios_enhanced(self, portfolio: Portfolio) -> Dict[str, Dict[str, float]]:

        analyses = {}
        for asset in portfolio.assets:
            ticker = asset.ticker
            try:
                analysis = self.analyze_asset_enhanced(ticker, period="1y")
                if 'error' not in analysis:
                    analyses[ticker] = analysis
            except Exception as e:
                print(f"Error analyzing {ticker}: {e}")
                continue

        result = self.enhanced_optimizer.build_enhanced_three_portfolios(
            portfolio, analyses
        )

        return result

    def get_portfolio_quality_report(self, allocation: Dict[str, float]) -> Dict:

        analyses = {}

        for ticker in allocation.keys():
            try:
                analysis = self.analyze_asset_enhanced(ticker, period="1y")
                if 'error' not in analysis:
                    analyses[ticker] = analysis
            except Exception as e:
                print(f"Error in quality report for {ticker}: {e}")
                continue

        if not analyses:
            return {}

        expected_metrics = self.enhanced_optimizer.calculate_portfolio_expected_metrics(
            allocation, analyses
        )

        asset_scores = {}
        for ticker, weight in allocation.items():
            if ticker in analyses:
                score = self.enhanced_optimizer.calculate_composite_score(analyses[ticker])
                expected_returns = analyses[ticker].get('expected_returns', {})

                asset_scores[ticker] = {
                    'weight': weight,
                    'scores': score,
                    'expected_return_30d': expected_returns.get('30d', 0),
                    'expected_return_best': expected_returns.get('best_case', 0),
                    'expected_return_worst': expected_returns.get('worst_case', 0),
                    'current_price': analyses[ticker].get('current_price', 0),
                    'volatility': analyses[ticker].get('volatility', 0)
                }

        top_performers = self._get_top_assets(asset_scores, 3)

        risk_contributors = self._get_risk_contributors(analyses, allocation)

        forecast_distribution = self._analyze_forecast_distribution(asset_scores)

        return {
            'portfolio_metrics': expected_metrics,
            'asset_details': asset_scores,
            'top_performers': top_performers,
            'risk_contributors': risk_contributors,
            'forecast_distribution': forecast_distribution,
            'recommendation': self._generate_recommendation(expected_metrics, asset_scores)
        }

    def _get_top_assets(self, asset_scores: Dict, n: int = 3) -> List:
        sorted_assets = sorted(
            asset_scores.items(),
            key=lambda x: x[1]['scores']['composite'],
            reverse=True
        )
        return [
            {
                'ticker': ticker,
                'weight': data['weight'],
                'composite_score': data['scores']['composite'],
                'forecast_score': data['scores']['forecast'],
                'technical_score': data['scores']['technical'],
                'risk_score': data['scores']['risk']
            }
            for ticker, data in sorted_assets[:n]
        ]

    def _get_risk_contributors(self, analyses: Dict, allocation: Dict) -> List:
        risk_contributions = []

        for ticker, weight in allocation.items():
            if ticker in analyses:
                vol = analyses[ticker].get('volatility', 0)
                var_95 = abs(analyses[ticker].get('var_95', 0))

                risk_contributions.append({
                    'ticker': ticker,
                    'weight': weight,
                    'volatility': vol,
                    'var_95': var_95,
                    'risk_contribution': weight * vol
                })

        return sorted(
            risk_contributions,
            key=lambda x: x['risk_contribution'],
            reverse=True
        )

    def _analyze_forecast_distribution(self, asset_scores: Dict) -> Dict:
        bullish = []
        bearish = []
        neutral = []

        for ticker, data in asset_scores.items():
            expected_return = data.get('expected_return_30d', 0)
            weight = data.get('weight', 0)

            if expected_return > 0.05:  # > 5%
                bullish.append({'ticker': ticker, 'weight': weight, 'return': expected_return})
            elif expected_return < -0.02:  # < -2%
                bearish.append({'ticker': ticker, 'weight': weight, 'return': expected_return})
            else:
                neutral.append({'ticker': ticker, 'weight': weight, 'return': expected_return})

        return {
            'bullish': {
                'assets': bullish,
                'total_weight': sum(a['weight'] for a in bullish),
                'avg_return': np.mean([a['return'] for a in bullish]) if bullish else 0
            },
            'bearish': {
                'assets': bearish,
                'total_weight': sum(a['weight'] for a in bearish),
                'avg_return': np.mean([a['return'] for a in bearish]) if bearish else 0
            },
            'neutral': {
                'assets': neutral,
                'total_weight': sum(a['weight'] for a in neutral),
                'avg_return': np.mean([a['return'] for a in neutral]) if neutral else 0
            }
        }

    def _generate_recommendation(self, metrics: Dict, asset_scores: Dict) -> str:
        """Генерація рекомендації на основі аналізу"""
        expected_return = metrics.get('expected_return', 0)
        expected_vol = metrics.get('expected_volatility', 0)
        sharpe = metrics.get('expected_sharpe', 0)
        composite = metrics.get('composite_score', 0.5)

        recommendations = []

        if expected_return > 0.15:
            recommendations.append("Високий потенціал дохідності (>15%)")
        elif expected_return > 0.08:
            recommendations.append("Помірний потенціал дохідності (8-15%)")
        else:
            recommendations.append("Низький очікуваний прибуток (<8%)")

        if expected_vol < 0.15:
            recommendations.append("Низька волатильність (<15%)")
        elif expected_vol < 0.25:
            recommendations.append("Помірна волатильність (15-25%)")
        else:
            recommendations.append("Висока волатильність (>25%)")

        if sharpe > 1.5:
            recommendations.append("Відмінне співвідношення ризик/дохідність")
        elif sharpe > 1.0:
            recommendations.append("Гарне співвідношення ризик/дохідність")
        else:
            recommendations.append("Низьке співвідношення ризик/дохідність")

        if composite > 0.7:
            recommendations.append("Високі показники за всіма метриками")
        elif composite > 0.5:
            recommendations.append("Збалансовані показники")
        else:
            recommendations.append("Слабкі показники, розгляньте ребалансування")

        return "\n".join(recommendations)
