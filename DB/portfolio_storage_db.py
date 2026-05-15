
from __future__ import annotations

import json
from datetime import datetime
from typing import List, Dict, Optional

from DB.database import get_db, init_db
from DB.db_repository import (
    UserRepository, PortfolioRepository,
    AssetRepository, PortfolioAssetRepository,
    MarketDataRepository, RiskMetricsRepository,
    ReportRepository,
)
from Model.asset import Asset
from Model.portfolio import Portfolio


class PortfolioStorageDB:


    def __init__(self):
        init_db()


    def save_portfolio(self, portfolio: Portfolio) -> bool:
        try:
            with get_db() as db:
                user_repo = UserRepository(db)
                portfolio_repo = PortfolioRepository(db)
                asset_repo = AssetRepository(db)
                pa_repo = PortfolioAssetRepository(db)
                risk_repo = RiskMetricsRepository(db)

                default_user = user_repo.get_or_create_default()

                pm = portfolio_repo.get_by_name(portfolio.name)
                if pm:
                    pm = portfolio_repo.update(
                        pm.portfolio_id,
                        description=getattr(portfolio, "description", ""),
                        risk_level=getattr(portfolio, "risk_level", "balanced"),
                    )
                    pa_repo.delete_by_portfolio(pm.portfolio_id)
                else:
                    pm = portfolio_repo.create(
                        name=portfolio.name,
                        user_id=default_user.user_id,
                        description=getattr(portfolio, "description", ""),
                        risk_level=getattr(portfolio, "risk_level", "balanced"),
                    )
                    pm.created_at = getattr(portfolio, "created_date", datetime.now())

                allocation = portfolio.get_asset_allocation()
                for asset in portfolio.assets:
                    am = asset_repo.get_or_create(symbol=asset.ticker)
                    weight = allocation.get(asset.ticker, 0.0)
                    purchase_date = getattr(asset, "purchase_date", datetime.now())
                    if not isinstance(purchase_date, datetime):
                        purchase_date = datetime.now()

                    pa_repo.upsert(
                        portfolio_id=pm.portfolio_id,
                        asset_id=am.asset_id,
                        quantity=float(asset.quantity),
                        weight=float(weight),
                        purchase_price=float(getattr(asset, "purchase_price", 0.0)),
                        purchase_date=purchase_date,
                    )

                    if not asset.data.empty:
                        md_repo = MarketDataRepository(db)
                        md_repo.bulk_upsert(am.asset_id, asset.data)

                try:
                    report = portfolio.generate_report()
                    risk_repo.upsert(
                        portfolio_id=pm.portfolio_id,
                        var_value=float(report.get("var_95", 0) or 0),
                        cvar_value=float(report.get("cvar_95", 0) or 0),
                        beta_value=0.0,
                        volatility=float(report.get("risk", 0) or 0),
                    )
                except Exception as e:
                    print(f"[DB] Попередження: не вдалося зберегти ризик-метрики: {e}")

            return True

        except Exception as e:
            print(f"[DB] Помилка збереження портфеля '{portfolio.name}': {e}")
            return False

    def load_portfolio(self, name: str) -> Optional[Portfolio]:
        try:
            with get_db() as db:
                portfolio_repo = PortfolioRepository(db)
                pa_repo = PortfolioAssetRepository(db)
                asset_repo = AssetRepository(db)

                pm = portfolio_repo.get_by_name(name)
                if not pm:
                    return None

                portfolio = Portfolio(pm.name)
                portfolio.description = pm.description
                portfolio.risk_level = pm.risk_level
                portfolio.created_date = pm.created_at

                for pa in pa_repo.get_by_portfolio(pm.portfolio_id):
                    am = asset_repo.get_by_id(pa.asset_id)
                    if not am:
                        continue

                    asset = Asset(ticker=am.symbol, quantity=pa.quantity)
                    asset.purchase_price = pa.purchase_price
                    asset.purchase_date = pa.purchase_date

                    asset.load_data(period="2y")

                    portfolio.add_asset(asset)

            return portfolio

        except Exception as e:
            print(f"[DB] Помилка завантаження портфеля '{name}': {e}")
            return None

    def list_portfolios(self) -> List[Dict]:
        try:
            with get_db() as db:
                portfolio_repo = PortfolioRepository(db)
                pa_repo = PortfolioAssetRepository(db)

                result = []
                for pm in portfolio_repo.list_all():
                    assets = pa_repo.get_by_portfolio(pm.portfolio_id)
                    result.append({
                        "name": pm.name,
                        "created_date": pm.created_at.isoformat(),
                        "asset_count": len(assets),
                        "risk_level": pm.risk_level,
                        "description": pm.description,
                    })
                return result

        except Exception as e:
            print(f"[DB] Помилка отримання списку портфелів: {e}")
            return []

    def delete_portfolio(self, name: str) -> bool:
        try:
            with get_db() as db:
                portfolio_repo = PortfolioRepository(db)
                return portfolio_repo.delete_by_name(name)
        except Exception as e:
            print(f"[DB] Помилка видалення портфеля '{name}': {e}")
            return False

    def get_portfolio_names(self) -> List[str]:
        try:
            with get_db() as db:
                return PortfolioRepository(db).get_names()
        except Exception as e:
            print(f"[DB] Помилка отримання назв: {e}")
            return []

    def save_report_record(self, portfolio_name: str,
                           report_type: str,
                           file_path: str | None = None) -> bool:
        try:
            with get_db() as db:
                pm = PortfolioRepository(db).get_by_name(portfolio_name)
                if not pm:
                    return False
                ReportRepository(db).create(pm.portfolio_id, report_type, file_path)
            return True
        except Exception as e:
            print(f"[DB] Помилка збереження запису звіту: {e}")
            return False

    def get_report_history(self, portfolio_name: str,
                           report_type: str | None = None) -> List[Dict]:
        try:
            with get_db() as db:
                pm = PortfolioRepository(db).get_by_name(portfolio_name)
                if not pm:
                    return []
                reports = ReportRepository(db).get_by_portfolio(
                    pm.portfolio_id, report_type
                )
                return [
                    {
                        "report_id": r.report_id,
                        "report_type": r.report_type,
                        "created_at": r.created_at.isoformat(),
                        "file_path": r.file_path,
                    }
                    for r in reports
                ]
        except Exception as e:
            print(f"[DB] Помилка отримання звітів: {e}")
            return []

    def get_risk_history(self, portfolio_name: str) -> List[Dict]:
        try:
            with get_db() as db:
                pm = PortfolioRepository(db).get_by_name(portfolio_name)
                if not pm:
                    return []
                metrics = RiskMetricsRepository(db).get_history(pm.portfolio_id)
                return [
                    {
                        "date": str(m.date),
                        "var": m.var_value,
                        "cvar": m.cvar_value,
                        "beta": m.beta_value,
                        "volatility": m.volatility,
                    }
                    for m in metrics
                ]
        except Exception as e:
            print(f"[DB] Помилка отримання ризик-метрик: {e}")
            return []

    def save_forecast_results(self, ticker: str, analysis: Dict) -> bool:
        try:
            from DB.db_repository import ForecastRepository
            import pandas as pd

            with get_db() as db:
                am = AssetRepository(db).get_or_create(symbol=ticker)
                forecast_repo = ForecastRepository(db)

                forecasts = analysis.get("forecast", {})
                for model_type, last_price in forecasts.items():
                    if last_price is None:
                        continue
                    from datetime import timedelta
                    future_date = (datetime.now() + timedelta(days=30)).date()
                    series = pd.Series(
                        [float(last_price)],
                        index=pd.DatetimeIndex([pd.Timestamp(future_date)])
                    )

                    # Довірчі інтервали (якщо є)
                    stats = analysis.get("forecast_statistics", {})
                    if stats:
                        ci_low = pd.Series(
                            [stats.get("confidence_interval_lower", last_price)],
                            index=series.index
                        )
                        ci_high = pd.Series(
                            [stats.get("confidence_interval_upper", last_price)],
                            index=series.index
                        )
                    else:
                        ci_low = ci_high = None

                    forecast_repo.save_forecast(
                        asset_id=am.asset_id,
                        model_type=model_type.replace("_30d", ""),
                        forecast_series=series,
                        confidence_low=ci_low,
                        confidence_high=ci_high,
                    )
            return True
        except Exception as e:
            print(f"[DB] Помилка збереження прогнозів для {ticker}: {e}")
            return False

    def migrate_from_json(self, storage_dir: str = "portfolios") -> int:

        import os
        from Model.portfolio_storage import PortfolioStorage  # старе сховище

        old_storage = PortfolioStorage(storage_dir)
        old_list = old_storage.list_portfolios()
        migrated = 0

        for info in old_list:
            name = info["name"]
            if name in self.get_portfolio_names():
                print(f"[Migration] Портфель '{name}' вже існує в БД — пропущено")
                continue
            portfolio = old_storage.load_portfolio(name)
            if portfolio and self.save_portfolio(portfolio):
                migrated += 1
                print(f"[Migration] ✓ '{name}' перенесено до БД")
            else:
                print(f"[Migration] ✗ не вдалося перенести '{name}'")

        return migrated
