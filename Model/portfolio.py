import numpy as np
import pandas as pd
from datetime import datetime
from typing import List, Dict
from Model.risk_analyzer import RiskAnalyzer
from Model.portfolio_optimizer import EnhancedPortfolioOptimizer as PortfolioOptimizer


class Portfolio:
    def __init__(self, name: str):

        self.name = name
        self.assets = []
        self.created_date = datetime.now()
        self.description = ""
        self.risk_level = "balanced"  # conservative, balanced, aggressive

    def add_asset(self, asset):

        if asset not in self.assets:
            self.assets.append(asset)

    def remove_asset(self, ticker: str):

        self.assets = [a for a in self.assets if a.ticker != ticker]

    def get_asset(self, ticker: str):

        for asset in self.assets:
            if asset.ticker == ticker:
                return asset
        return None

    def get_total_value(self) -> float:
        return sum(asset.get_value() for asset in self.assets)

    def get_total_cost(self) -> float:
        return sum(asset.quantity * asset.purchase_price for asset in self.assets)

    def get_total_profit_loss(self) -> float:
        return self.get_total_value() - self.get_total_cost()

    def get_total_profit_loss_percent(self) -> float:
        cost = self.get_total_cost()
        if cost == 0:
            return 0.0
        return (self.get_total_profit_loss() / cost) * 100

    def get_asset_allocation(self) -> Dict[str, float]:

        total_value = self.get_total_value()
        if total_value == 0:
            return {}

        allocation = {}
        for asset in self.assets:
            asset_value = asset.get_value()
            allocation[asset.ticker] = asset_value / total_value

        return allocation

    def get_portfolio_returns(self) -> pd.DataFrame:

        returns_dict = {}
        for asset in self.assets:
            returns = asset.get_returns()
            if not returns.empty:
                returns_dict[asset.ticker] = returns

        if not returns_dict:
            return pd.DataFrame()

        returns_df = pd.DataFrame(returns_dict)
        returns_df = returns_df.dropna()
        return returns_df

    def calculate_portfolio_return(self, annualize: bool = True) -> float:

        returns_df = self.get_portfolio_returns()
        if returns_df.empty:
            return 0.0

        weights = np.array(list(self.get_asset_allocation().values()))
        returns = returns_df.mean().values

        portfolio_return = np.sum(returns * weights)

        if annualize:
            portfolio_return *= 252

        return portfolio_return

    def calculate_portfolio_risk(self, annualize: bool = True) -> float:

        returns_df = self.get_portfolio_returns()
        if returns_df.empty:
            return 0.0

        weights = np.array(list(self.get_asset_allocation().values()))
        cov_matrix = returns_df.cov()

        if annualize:
            cov_matrix *= 252

        portfolio_variance = np.dot(weights.T, np.dot(cov_matrix, weights))
        return np.sqrt(portfolio_variance)

    def calculate_portfolio_sharpe(self, risk_free_rate: float = 0.02) -> float:

        portfolio_return = self.calculate_portfolio_return()
        portfolio_risk = self.calculate_portfolio_risk()

        if portfolio_risk == 0:
            return 0.0

        return (portfolio_return - risk_free_rate) / portfolio_risk

    def calculate_portfolio_beta(self, market_returns: pd.Series) -> float:

        returns_df = self.get_portfolio_returns()
        if returns_df.empty:
            return 0.0

        weights = np.array(list(self.get_asset_allocation().values()))
        portfolio_returns = (returns_df * weights).sum(axis=1)

        return RiskAnalyzer.calculate_beta(portfolio_returns, market_returns)

    def optimize_portfolio(self, method: str = 'markowitz') -> Dict[str, Dict[str, float]]:

        returns_df = self.get_portfolio_returns()
        if returns_df.empty:
            return {}

        if method == 'markowitz':
            optimal_weights = PortfolioOptimizer.markowitz_optimization(returns_df)
        else:
            optimal_weights = {}

        result = {}
        for strategy, weights in optimal_weights.items():
            result[strategy] = {
                asset.ticker: weight
                for asset, weight in zip(self.assets, weights)
            }

        return result

    def calculate_var(self, confidence_level: float = 0.95,
                      time_horizon: int = 1) -> float:

        returns_df = self.get_portfolio_returns()
        if returns_df.empty:
            return 0.0

        weights = np.array(list(self.get_asset_allocation().values()))
        portfolio_returns = (returns_df * weights).sum(axis=1)

        var = RiskAnalyzer.calculate_var(portfolio_returns, confidence_level)

        return var * np.sqrt(time_horizon)

    def calculate_cvar(self, confidence_level: float = 0.95,
                       time_horizon: int = 1) -> float:

        returns_df = self.get_portfolio_returns()
        if returns_df.empty:
            return 0.0

        weights = np.array(list(self.get_asset_allocation().values()))
        portfolio_returns = (returns_df * weights).sum(axis=1)

        cvar = RiskAnalyzer.calculate_cvar(portfolio_returns, confidence_level)

        return cvar * np.sqrt(time_horizon)

    def rebalance(self, target_allocation: Dict[str, float]):

        total_value = self.get_total_value()

        for asset in self.assets:
            if asset.ticker in target_allocation:
                target_weight = target_allocation[asset.ticker]
                target_value = total_value * target_weight
                current_price = asset.get_current_price()

                if current_price > 0:
                    asset.quantity = target_value / current_price

    def get_diversification_ratio(self) -> float:

        returns_df = self.get_portfolio_returns()
        if returns_df.empty:
            return 0.0

        weights = np.array(list(self.get_asset_allocation().values()))

        individual_vols = returns_df.std() * np.sqrt(252)
        weighted_vol = np.sum(weights * individual_vols)

        portfolio_vol = self.calculate_portfolio_risk()

        if portfolio_vol == 0:
            return 0.0

        return weighted_vol / portfolio_vol

    def generate_report(self) -> Dict:

        return {
            'name': self.name,
            'description': self.description,
            'created_date': self.created_date.strftime('%Y-%m-%d'),
            'risk_level': self.risk_level,
            'total_value': self.get_total_value(),
            'total_cost': self.get_total_cost(),
            'profit_loss': self.get_total_profit_loss(),
            'profit_loss_percent': self.get_total_profit_loss_percent(),
            'asset_count': len(self.assets),
            'allocation': self.get_asset_allocation(),
            'expected_return': self.calculate_portfolio_return(),
            'risk': self.calculate_portfolio_risk(),
            'sharpe_ratio': self.calculate_portfolio_sharpe(),
            'var_95': self.calculate_var(0.95),
            'cvar_95': self.calculate_cvar(0.95),
            'diversification_ratio': self.get_diversification_ratio()
        }

    def __repr__(self):
        return f"Portfolio(name='{self.name}', assets={len(self.assets)}, value=${self.get_total_value():.2f})"