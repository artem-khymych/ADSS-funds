
from __future__ import annotations

import json
from datetime import date, datetime
from typing import Optional, List, Dict

import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from DB.db_models import (
    UserModel, PortfolioModel, AssetModel,
    PortfolioAssetModel, MarketDataModel,
    ForecastModelDB, ForecastResultModel,
    RiskMetricsModel, ReportModel,
)


class UserRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, username: str, password_hash: str,
               settings: dict | None = None) -> UserModel:
        user = UserModel(
            username=username,
            password_hash=password_hash,
            settings_json=json.dumps(settings or {}),
        )
        self.db.add(user)
        self.db.flush()
        return user

    def get_by_id(self, user_id: int) -> Optional[UserModel]:
        return self.db.query(UserModel).filter(UserModel.user_id == user_id).first()

    def get_by_username(self, username: str) -> Optional[UserModel]:
        return self.db.query(UserModel).filter(UserModel.username == username).first()

    def update_settings(self, user_id: int, settings: dict) -> bool:
        user = self.get_by_id(user_id)
        if not user:
            return False
        user.settings_json = json.dumps(settings)
        self.db.flush()
        return True

    def delete(self, user_id: int) -> bool:
        user = self.get_by_id(user_id)
        if not user:
            return False
        self.db.delete(user)
        self.db.flush()
        return True

    def get_or_create_default(self) -> UserModel:
        """Повертає дефолтного користувача (для single-user режиму)."""
        user = self.get_by_username("default")
        if not user:
            import hashlib
            user = self.create(
                username="default",
                password_hash=hashlib.sha256(b"default").hexdigest(),
            )
        return user



class PortfolioRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, name: str, user_id: int | None = None,
               description: str = "", risk_level: str = "balanced") -> PortfolioModel:
        portfolio = PortfolioModel(
            name=name,
            user_id=user_id,
            description=description,
            risk_level=risk_level,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        self.db.add(portfolio)
        self.db.flush()
        return portfolio

    def get_by_id(self, portfolio_id: int) -> Optional[PortfolioModel]:
        return (
            self.db.query(PortfolioModel)
            .filter(PortfolioModel.portfolio_id == portfolio_id)
            .first()
        )

    def get_by_name(self, name: str) -> Optional[PortfolioModel]:
        return (
            self.db.query(PortfolioModel)
            .filter(PortfolioModel.name == name)
            .first()
        )

    def list_all(self, user_id: int | None = None) -> List[PortfolioModel]:
        q = self.db.query(PortfolioModel)
        if user_id is not None:
            q = q.filter(PortfolioModel.user_id == user_id)
        return q.order_by(PortfolioModel.created_at.desc()).all()

    def update(self, portfolio_id: int, **kwargs) -> Optional[PortfolioModel]:
        portfolio = self.get_by_id(portfolio_id)
        if not portfolio:
            return None
        for k, v in kwargs.items():
            if hasattr(portfolio, k):
                setattr(portfolio, k, v)
        portfolio.updated_at = datetime.now()
        self.db.flush()
        return portfolio

    def delete(self, portfolio_id: int) -> bool:
        portfolio = self.get_by_id(portfolio_id)
        if not portfolio:
            return False
        self.db.delete(portfolio)
        self.db.flush()
        return True

    def delete_by_name(self, name: str) -> bool:
        portfolio = self.get_by_name(name)
        if not portfolio:
            return False
        self.db.delete(portfolio)
        self.db.flush()
        return True

    def exists(self, name: str) -> bool:
        return self.get_by_name(name) is not None

    def get_names(self) -> List[str]:
        rows = self.db.query(PortfolioModel.name).all()
        return [r[0] for r in rows]



class AssetRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_or_create(self, symbol: str, name: str = "",
                      asset_type: str = "stock",
                      currency: str = "USD") -> AssetModel:
        asset = self.get_by_symbol(symbol)
        if asset:
            return asset
        asset = AssetModel(
            symbol=symbol.upper(),
            name=name or symbol.upper(),
            asset_type=asset_type,
            currency=currency,
        )
        self.db.add(asset)
        self.db.flush()
        return asset

    def get_by_id(self, asset_id: int) -> Optional[AssetModel]:
        return self.db.query(AssetModel).filter(AssetModel.asset_id == asset_id).first()

    def get_by_symbol(self, symbol: str) -> Optional[AssetModel]:
        return (
            self.db.query(AssetModel)
            .filter(AssetModel.symbol == symbol.upper())
            .first()
        )

    def list_all(self) -> List[AssetModel]:
        return self.db.query(AssetModel).order_by(AssetModel.symbol).all()

    def update(self, asset_id: int, **kwargs) -> Optional[AssetModel]:
        asset = self.get_by_id(asset_id)
        if not asset:
            return None
        for k, v in kwargs.items():
            if hasattr(asset, k):
                setattr(asset, k, v)
        self.db.flush()
        return asset



class PortfolioAssetRepository:

    def __init__(self, db: Session):
        self.db = db

    def upsert(self, portfolio_id: int, asset_id: int,
               quantity: float = 0.0, weight: float = 0.0,
               purchase_price: float = 0.0,
               purchase_date: datetime | None = None) -> PortfolioAssetModel:
        pa = (
            self.db.query(PortfolioAssetModel)
            .filter(
                PortfolioAssetModel.portfolio_id == portfolio_id,
                PortfolioAssetModel.asset_id == asset_id,
            )
            .first()
        )
        if pa:
            pa.quantity = quantity
            pa.weight = weight
            pa.purchase_price = purchase_price
            if purchase_date:
                pa.purchase_date = purchase_date
        else:
            pa = PortfolioAssetModel(
                portfolio_id=portfolio_id,
                asset_id=asset_id,
                quantity=quantity,
                weight=weight,
                purchase_price=purchase_price,
                purchase_date=purchase_date or datetime.now(),
            )
            self.db.add(pa)
        self.db.flush()
        return pa

    def get_by_portfolio(self, portfolio_id: int) -> List[PortfolioAssetModel]:
        return (
            self.db.query(PortfolioAssetModel)
            .filter(PortfolioAssetModel.portfolio_id == portfolio_id)
            .all()
        )

    def delete_by_portfolio(self, portfolio_id: int) -> int:
        n = (
            self.db.query(PortfolioAssetModel)
            .filter(PortfolioAssetModel.portfolio_id == portfolio_id)
            .delete()
        )
        self.db.flush()
        return n

    def delete(self, portfolio_id: int, asset_id: int) -> bool:
        n = (
            self.db.query(PortfolioAssetModel)
            .filter(
                PortfolioAssetModel.portfolio_id == portfolio_id,
                PortfolioAssetModel.asset_id == asset_id,
            )
            .delete()
        )
        self.db.flush()
        return n > 0



class MarketDataRepository:

    def __init__(self, db: Session):
        self.db = db

    def bulk_upsert(self, asset_id: int, df: pd.DataFrame) -> int:

        count = 0
        for dt, row in df.iterrows():
            record_date = dt.date() if hasattr(dt, "date") else dt
            existing = (
                self.db.query(MarketDataModel)
                .filter(
                    MarketDataModel.asset_id == asset_id,
                    MarketDataModel.date == record_date,
                )
                .first()
            )
            values = dict(
                open_price=float(row.get("Open", 0) or 0),
                close_price=float(row.get("Close", 0) or 0),
                high_price=float(row.get("High", 0) or 0),
                low_price=float(row.get("Low", 0) or 0),
                volume=float(row.get("Volume", 0) or 0),
            )
            if existing:
                for k, v in values.items():
                    setattr(existing, k, v)
            else:
                record = MarketDataModel(asset_id=asset_id, date=record_date, **values)
                self.db.add(record)
                count += 1
        self.db.flush()
        return count

    def get_by_asset(self, asset_id: int,
                     start: date | None = None,
                     end: date | None = None) -> List[MarketDataModel]:
        q = (
            self.db.query(MarketDataModel)
            .filter(MarketDataModel.asset_id == asset_id)
        )
        if start:
            q = q.filter(MarketDataModel.date >= start)
        if end:
            q = q.filter(MarketDataModel.date <= end)
        return q.order_by(MarketDataModel.date).all()

    def to_dataframe(self, asset_id: int,
                     start: date | None = None,
                     end: date | None = None) -> pd.DataFrame:
        rows = self.get_by_asset(asset_id, start, end)
        if not rows:
            return pd.DataFrame()
        data = [
            {
                "Date": r.date,
                "Open": r.open_price,
                "Close": r.close_price,
                "High": r.high_price,
                "Low": r.low_price,
                "Volume": r.volume,
            }
            for r in rows
        ]
        df = pd.DataFrame(data).set_index("Date")
        df.index = pd.to_datetime(df.index)
        return df

    def delete_by_asset(self, asset_id: int) -> int:
        n = (
            self.db.query(MarketDataModel)
            .filter(MarketDataModel.asset_id == asset_id)
            .delete()
        )
        self.db.flush()
        return n



class ForecastRepository:

    def __init__(self, db: Session):
        self.db = db

    def save_forecast(
        self,
        asset_id: int,
        model_type: str,
        forecast_series: "pd.Series",
        parameters: dict | None = None,
        confidence_low: "pd.Series | None" = None,
        confidence_high: "pd.Series | None" = None,
    ) -> ForecastModelDB:
        fm = (
            self.db.query(ForecastModelDB)
            .filter(
                ForecastModelDB.asset_id == asset_id,
                ForecastModelDB.model_type == model_type,
            )
            .first()
        )
        if fm:
            fm.created_at = datetime.now()
            fm.parameters_json = json.dumps(parameters or {})
            self.db.query(ForecastResultModel).filter(
                ForecastResultModel.model_id == fm.model_id
            ).delete()
        else:
            fm = ForecastModelDB(
                asset_id=asset_id,
                model_type=model_type,
                parameters_json=json.dumps(parameters or {}),
            )
            self.db.add(fm)
            self.db.flush()

        for dt, price in forecast_series.items():
            fc_date = dt.date() if hasattr(dt, "date") else dt
            cl = float(confidence_low[dt]) if confidence_low is not None and dt in confidence_low else None
            ch = float(confidence_high[dt]) if confidence_high is not None and dt in confidence_high else None
            result = ForecastResultModel(
                model_id=fm.model_id,
                forecast_date=fc_date,
                predicted_price=float(price) if price is not None else None,
                confidence_low=cl,
                confidence_high=ch,
            )
            self.db.add(result)
        self.db.flush()
        return fm

    def get_latest_forecast(self, asset_id: int,
                            model_type: str) -> List[ForecastResultModel]:
        fm = (
            self.db.query(ForecastModelDB)
            .filter(
                ForecastModelDB.asset_id == asset_id,
                ForecastModelDB.model_type == model_type,
            )
            .first()
        )
        if not fm:
            return []
        return (
            self.db.query(ForecastResultModel)
            .filter(ForecastResultModel.model_id == fm.model_id)
            .order_by(ForecastResultModel.forecast_date)
            .all()
        )

    def get_all_forecasts_for_asset(self, asset_id: int) -> Dict[str, List[ForecastResultModel]]:
        models = (
            self.db.query(ForecastModelDB)
            .filter(ForecastModelDB.asset_id == asset_id)
            .all()
        )
        return {
            fm.model_type: (
                self.db.query(ForecastResultModel)
                .filter(ForecastResultModel.model_id == fm.model_id)
                .order_by(ForecastResultModel.forecast_date)
                .all()
            )
            for fm in models
        }



class RiskMetricsRepository:

    def __init__(self, db: Session):
        self.db = db

    def upsert(self, portfolio_id: int,
               var_value: float, cvar_value: float,
               beta_value: float, volatility: float,
               record_date: date | None = None) -> RiskMetricsModel:
        record_date = record_date or date.today()
        rm = (
            self.db.query(RiskMetricsModel)
            .filter(
                RiskMetricsModel.portfolio_id == portfolio_id,
                RiskMetricsModel.date == record_date,
            )
            .first()
        )
        if rm:
            rm.var_value = var_value
            rm.cvar_value = cvar_value
            rm.beta_value = beta_value
            rm.volatility = volatility
        else:
            rm = RiskMetricsModel(
                portfolio_id=portfolio_id,
                date=record_date,
                var_value=var_value,
                cvar_value=cvar_value,
                beta_value=beta_value,
                volatility=volatility,
            )
            self.db.add(rm)
        self.db.flush()
        return rm

    def get_latest(self, portfolio_id: int) -> Optional[RiskMetricsModel]:
        return (
            self.db.query(RiskMetricsModel)
            .filter(RiskMetricsModel.portfolio_id == portfolio_id)
            .order_by(RiskMetricsModel.date.desc())
            .first()
        )

    def get_history(self, portfolio_id: int,
                    start: date | None = None,
                    end: date | None = None) -> List[RiskMetricsModel]:
        q = self.db.query(RiskMetricsModel).filter(
            RiskMetricsModel.portfolio_id == portfolio_id
        )
        if start:
            q = q.filter(RiskMetricsModel.date >= start)
        if end:
            q = q.filter(RiskMetricsModel.date <= end)
        return q.order_by(RiskMetricsModel.date).all()



class ReportRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, portfolio_id: int, report_type: str,
               file_path: str | None = None) -> ReportModel:
        report = ReportModel(
            portfolio_id=portfolio_id,
            report_type=report_type,
            file_path=file_path,
        )
        self.db.add(report)
        self.db.flush()
        return report

    def get_by_portfolio(self, portfolio_id: int,
                         report_type: str | None = None) -> List[ReportModel]:
        q = (
            self.db.query(ReportModel)
            .filter(ReportModel.portfolio_id == portfolio_id)
        )
        if report_type:
            q = q.filter(ReportModel.report_type == report_type)
        return q.order_by(ReportModel.created_at.desc()).all()

    def get_latest(self, portfolio_id: int,
                   report_type: str | None = None) -> Optional[ReportModel]:
        rows = self.get_by_portfolio(portfolio_id, report_type)
        return rows[0] if rows else None

    def update_file_path(self, report_id: int, file_path: str) -> bool:
        report = self.db.query(ReportModel).filter(
            ReportModel.report_id == report_id
        ).first()
        if not report:
            return False
        report.file_path = file_path
        self.db.flush()
        return True

    def delete(self, report_id: int) -> bool:
        n = self.db.query(ReportModel).filter(
            ReportModel.report_id == report_id
        ).delete()
        self.db.flush()
        return n > 0
