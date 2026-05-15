"""
Модуль для збереження та завантаження портфелів
"""
import json
import os
from datetime import datetime
from typing import List, Dict, Optional
from Model.portfolio import Portfolio
from Model.asset import Asset


class PortfolioStorage:

    def __init__(self, storage_dir: str = "portfolios"):

        self.storage_dir = storage_dir
        if not os.path.exists(storage_dir):
            os.makedirs(storage_dir)

    def save_portfolio(self, portfolio: Portfolio) -> bool:

        try:
            portfolio_data = {
                'name': portfolio.name,
                'description': getattr(portfolio, 'description', ''),
                'risk_level': getattr(portfolio, 'risk_level', 'balanced'),
                'created_date': portfolio.created_date.isoformat(),
                'assets': []
            }

            for asset in portfolio.assets:
                asset_data = {
                    'ticker': asset.ticker,
                    'quantity': asset.quantity,
                    'purchase_price': getattr(asset, 'purchase_price', asset.get_current_price()),
                    'purchase_date': getattr(asset, 'purchase_date', datetime.now()).isoformat()
                }
                portfolio_data['assets'].append(asset_data)

            filename = self._get_filename(portfolio.name)
            filepath = os.path.join(self.storage_dir, filename)

            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(portfolio_data, f, ensure_ascii=False, indent=2)

            return True

        except Exception as e:
            print(f"Error saving portfolio: {e}")
            return False

    def load_portfolio(self, name: str) -> Optional[Portfolio]:

        try:
            filename = self._get_filename(name)
            filepath = os.path.join(self.storage_dir, filename)

            if not os.path.exists(filepath):
                return None

            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)

            portfolio = Portfolio(data['name'])
            portfolio.description = data.get('description', '')
            portfolio.risk_level = data.get('risk_level', 'balanced')
            portfolio.created_date = datetime.fromisoformat(data['created_date'])

            for asset_data in data['assets']:
                asset = Asset(
                    ticker=asset_data['ticker'],
                    quantity=asset_data['quantity']
                )
                asset.purchase_price = asset_data.get('purchase_price', 0)
                asset.purchase_date = datetime.fromisoformat(
                    asset_data.get('purchase_date', datetime.now().isoformat())
                )
                asset.load_data(period="2y")
                portfolio.add_asset(asset)

            return portfolio

        except Exception as e:
            print(f"Error loading portfolio: {e}")
            return None
    def get_portfolio_names(self):
        portfolios = self.list_portfolios()
        return [port['name'] for port in portfolios]

    def list_portfolios(self) -> List[Dict]:

        portfolios = []

        try:
            for filename in os.listdir(self.storage_dir):
                if filename.endswith('.json'):
                    filepath = os.path.join(self.storage_dir, filename)

                    with open(filepath, 'r', encoding='utf-8') as f:
                        data = json.load(f)

                    portfolios.append({
                        'name': data['name'],
                        'created_date': data['created_date'],
                        'asset_count': len(data['assets']),
                        'risk_level': data.get('risk_level', 'balanced')
                    })
        except Exception as e:
            print(f"Error listing portfolios: {e}")

        return portfolios

    def delete_portfolio(self, name: str) -> bool:

        try:
            filename = self._get_filename(name)
            filepath = os.path.join(self.storage_dir, filename)

            if os.path.exists(filepath):
                os.remove(filepath)
                return True
            return False

        except Exception as e:
            print(f"Error deleting portfolio: {e}")
            return False

    def _get_filename(self, portfolio_name: str) -> str:

        # Заміна небезпечних символів
        safe_name = "".join(c if c.isalnum() or c in ('-', '_') else '_'
                            for c in portfolio_name)
        return f"{safe_name}.json"