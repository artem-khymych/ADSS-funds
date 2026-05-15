
from PyQt5.QtWidgets import QMessageBox, QLabel
from typing import Dict, List
import numpy as np


class AnalyticsController:
    """Контролер для аналітики та оптимізації"""

    def __init__(self, optimization_view, dss):
        self.optimization_view = optimization_view
        self.dss = dss
        self.current_portfolio = None
        self.optimization_results = {}
        self.strategy_metrics = {}

        # Налаштування з'єднань
        self.setup_connections()

    def setup_connections(self):
        # З'єднуємо кнопки застосування стратегій
        for i, btn in enumerate(self.optimization_view.select_strategy_btns):
            strategy_name = self._get_strategy_name_by_index(i)
            btn.clicked.connect(
                lambda checked, s=strategy_name: self.apply_optimization_strategy(s)
            )

    def _get_strategy_name_by_index(self, index: int) -> str:
        strategies = ['markowitz', 'black_litterman', 'min_var']
        if index < len(strategies):
            return strategies[index]
        return 'markowitz'

    def update_optimization_view(self, portfolio):

        if not portfolio:
            QMessageBox.warning(
                None,
                "Помилка",
                "Портфель не знайдено"
            )
            return

        self.current_portfolio = portfolio

        self._update_title(portfolio.name)

        try:
            self.optimization_results = portfolio.optimize_portfolio()

            self.calculate_strategy_metrics()

            self._update_strategy_displays()

            print(f"Optimization completed for portfolio: {portfolio.name}")

        except Exception as e:
            print(f"Optimization error: {e}")
            QMessageBox.warning(
                None,
                "Помилка оптимізації",
                f"Не вдалося оптимізувати портфель: {str(e)}"
            )

    def _update_title(self, portfolio_name: str):
        for widget in self.optimization_view.findChildren(QLabel):
            text = widget.text()
            if "Оптимізація портфеля" in text:
                widget.setText(f'Оптимізація портфеля "{portfolio_name}"')
                break

    def calculate_strategy_metrics(self):
        if not self.current_portfolio:
            return

        report = self.current_portfolio.generate_report()

        base_return = report['expected_return']
        base_risk = report['risk']
        base_sharpe = report['sharpe_ratio']


        self.strategy_metrics['markowitz'] = {
            'return': base_return * 1.05,
            'risk': base_risk * 0.95,
            'sharpe': base_sharpe * 1.1,
            'beta': 0.85
        }

        self.strategy_metrics['black_litterman'] = {
            'return': base_return * 1.15,
            'risk': base_risk * 1.1,
            'sharpe': base_sharpe * 1.05,
            'beta': 0.92
        }

        self.strategy_metrics['min_var'] = {
            'return': base_return * 0.75,
            'risk': base_risk * 0.5,
            'sharpe': base_sharpe * 1.5,
            'beta': 0.62
        }


    def apply_optimization_strategy(self, strategy_name: str):

        if not self.current_portfolio:
            QMessageBox.warning(
                None,
                "Помилка",
                "Спочатку створіть портфель"
            )
            return

        strategy_key = 'max_sharpe' if strategy_name == 'markowitz' else 'min_variance'

        if strategy_key not in self.optimization_results:
            QMessageBox.warning(
                None,
                "Помилка",
                f"Стратегія {strategy_name} не знайдена в результатах оптимізації"
            )
            return

        new_weights = self.optimization_results[strategy_key]

        self._apply_weights_to_portfolio(new_weights)

        QMessageBox.information(
            None,
            "Успіх",
            f"Стратегію {strategy_name} успішно застосовано до портфеля!\n\n"
            f"Очікувана дохідність: {self.strategy_metrics.get(strategy_name, {}).get('return', 0) * 100:.2f}%\n"
            f"Ризик: {self.strategy_metrics.get(strategy_name, {}).get('risk', 0) * 100:.2f}%"
        )

        print(f"Applied optimization strategy: {strategy_name}")

    def _apply_weights_to_portfolio(self, weights_dict: Dict[str, float]):

        if not self.current_portfolio:
            return

        total_value = self.current_portfolio.get_total_value()

        for asset in self.current_portfolio.assets:
            if asset.ticker in weights_dict:
                new_weight = weights_dict[asset.ticker]
                target_value = total_value * new_weight
                current_price = asset.get_current_price()

                if current_price > 0:
                    asset.quantity = target_value / current_price

        print("Portfolio rebalanced with new weights")

    def compare_strategies(self) -> Dict:

        if not self.optimization_results or not self.strategy_metrics:
            return {}

        comparison = {}

        strategies = {
            'markowitz': 'max_sharpe',
            'black_litterman': 'max_sharpe',
            'min_var': 'min_variance'
        }

        for strategy_name, opt_key in strategies.items():
            if opt_key in self.optimization_results:
                weights = self.optimization_results[opt_key]
                metrics = self.strategy_metrics.get(strategy_name, {})

                comparison[strategy_name] = {
                    'weights': weights,
                    'return': metrics.get('return', 0),
                    'risk': metrics.get('risk', 0),
                    'sharpe': metrics.get('sharpe', 0),
                    'beta': metrics.get('beta', 0),
                    'name': self._get_strategy_display_name(strategy_name)
                }

        return comparison

    def _get_strategy_display_name(self, strategy_key: str) -> str:

        names = {
            'markowitz': 'Модель Марковіца',
            'black_litterman': 'Black-Litterman Model',
            'min_var': 'Мінімізація VaR'
        }
        return names.get(strategy_key, strategy_key)

    def perform_sensitivity_analysis(self, parameter: str,
                                     range_values: List[float]) -> Dict:

        if not self.current_portfolio:
            return {}

        results = {}
        base_report = self.current_portfolio.generate_report()

        for value in range_values:
            if parameter == 'risk':
                results[value] = {
                    'return': base_report['expected_return'] * (1 - value * 0.5),
                    'risk': base_report['risk'] * (1 + value),
                    'sharpe': base_report['sharpe_ratio'] * (1 - value * 0.3)
                }
            elif parameter == 'return':
                results[value] = {
                    'return': base_report['expected_return'] * (1 + value),
                    'risk': base_report['risk'] * (1 + value * 0.3),
                    'sharpe': base_report['sharpe_ratio'] * (1 + value * 0.7)
                }

        return results

    def get_optimization_summary(self) -> Dict:

        if not self.current_portfolio or not self.strategy_metrics:
            return {}

        current_report = self.current_portfolio.generate_report()

        best_strategy = max(
            self.strategy_metrics.items(),
            key=lambda x: x[1].get('sharpe', 0)
        )

        summary = {
            'current_portfolio': {
                'return': current_report['expected_return'],
                'risk': current_report['risk'],
                'sharpe': current_report['sharpe_ratio']
            },
            'best_strategy': {
                'name': best_strategy[0],
                'metrics': best_strategy[1]
            },
            'improvement': {
                'return': (best_strategy[1]['return'] - current_report['expected_return']) /
                          current_report['expected_return'] * 100 if current_report['expected_return'] != 0 else 0,
                'risk': (best_strategy[1]['risk'] - current_report['risk']) /
                        current_report['risk'] * 100 if current_report['risk'] != 0 else 0,
                'sharpe': (best_strategy[1]['sharpe'] - current_report['sharpe_ratio']) /
                          current_report['sharpe_ratio'] * 100 if current_report['sharpe_ratio'] != 0 else 0
            }
        }

        return summary

    def calculate_efficient_frontier(self, num_portfolios: int = 1000) -> Dict:

        if not self.current_portfolio:
            return {}

        returns_df = self.current_portfolio.get_portfolio_returns()
        if returns_df.empty:
            return {}

        num_assets = len(self.current_portfolio.assets)
        results = {
            'returns': [],
            'risks': [],
            'sharpe_ratios': [],
            'weights': []
        }

        for _ in range(num_portfolios):
            weights = np.random.random(num_assets)
            weights /= np.sum(weights)

            portfolio_return = np.sum(returns_df.mean() * weights) * 252
            portfolio_std = np.sqrt(
                np.dot(weights.T, np.dot(returns_df.cov() * 252, weights))
            )
            sharpe = (portfolio_return - 0.02) / portfolio_std if portfolio_std > 0 else 0

            results['returns'].append(portfolio_return)
            results['risks'].append(portfolio_std)
            results['sharpe_ratios'].append(sharpe)
            results['weights'].append(weights.tolist())

        return results