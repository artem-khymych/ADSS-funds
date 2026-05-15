
from __future__ import annotations

from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Float, DateTime,
    ForeignKey, Text, Date, UniqueConstraint,
)
from sqlalchemy.orm import relationship
from DB.database import Base


# ════════════════════════════════════════════════════════════════════════════
# User
# ════════════════════════════════════════════════════════════════════════════
class UserModel(Base):
    __allow_unmapped__ = True
    """Таблиця користувачів."""
    __tablename__ = "users"

    user_id: int = Column(Integer, primary_key=True, autoincrement=True)
    username: str = Column(String(64), unique=True, nullable=False)
    password_hash: str = Column(String(256), nullable=False)
    settings_json: str = Column(Text, default="{}", nullable=False)

    # Relationships
    portfolios: list[PortfolioModel] = relationship(
        "PortfolioModel", back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User id={self.user_id} username={self.username!r}>"


# ════════════════════════════════════════════════════════════════════════════
# Portfolio
# ════════════════════════════════════════════════════════════════════════════
class PortfolioModel(Base):
    __allow_unmapped__ = True
    """Таблиця портфелів."""
    __tablename__ = "portfolios"

    portfolio_id: int = Column(Integer, primary_key=True, autoincrement=True)
    user_id: int | None = Column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    name: str = Column(String(128), unique=True, nullable=False)
    description: str = Column(Text, default="", nullable=False)
    risk_level: str = Column(String(32), default="balanced", nullable=False)
    created_at: datetime = Column(DateTime, default=datetime.now, nullable=False)
    updated_at: datetime = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False
    )

    # Relationships
    user: UserModel = relationship("UserModel", back_populates="portfolios")
    portfolio_assets: list[PortfolioAssetModel] = relationship(
        "PortfolioAssetModel", back_populates="portfolio", cascade="all, delete-orphan"
    )
    risk_metrics: list[RiskMetricsModel] = relationship(
        "RiskMetricsModel", back_populates="portfolio", cascade="all, delete-orphan"
    )
    reports: list[ReportModel] = relationship(
        "ReportModel", back_populates="portfolio", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Portfolio id={self.portfolio_id} name={self.name!r}>"


# ════════════════════════════════════════════════════════════════════════════
# Asset  (довідник інструментів)
# ════════════════════════════════════════════════════════════════════════════
class AssetModel(Base):
    __allow_unmapped__ = True
    """Довідник фінансових інструментів."""
    __tablename__ = "assets"

    asset_id: int = Column(Integer, primary_key=True, autoincrement=True)
    symbol: str = Column(String(16), unique=True, nullable=False)
    name: str | None = Column(String(128), nullable=True)
    asset_type: str = Column(String(32), default="stock", nullable=False)
    currency: str = Column(String(8), default="USD", nullable=False)

    # Relationships
    portfolio_assets: list[PortfolioAssetModel] = relationship(
        "PortfolioAssetModel", back_populates="asset"
    )
    market_data: list[MarketDataModel] = relationship(
        "MarketDataModel", back_populates="asset", cascade="all, delete-orphan"
    )
    forecast_models: list[ForecastModelDB] = relationship(
        "ForecastModelDB", back_populates="asset", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Asset id={self.asset_id} symbol={self.symbol!r}>"


# ════════════════════════════════════════════════════════════════════════════
# PortfolioAssets  (зв'язок M:N між Portfolio та Asset)
# ════════════════════════════════════════════════════════════════════════════
class PortfolioAssetModel(Base):
    __allow_unmapped__ = True
    """Активи в портфелі (вага, кількість)."""
    __tablename__ = "portfolio_assets"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: int = Column(
        Integer, ForeignKey("portfolios.portfolio_id", ondelete="CASCADE"), nullable=False
    )
    asset_id: int = Column(
        Integer, ForeignKey("assets.asset_id", ondelete="RESTRICT"), nullable=False
    )
    quantity: float = Column(Float, default=0.0, nullable=False)
    weight: float = Column(Float, default=0.0, nullable=False)
    purchase_price: float = Column(Float, default=0.0, nullable=False)
    purchase_date: datetime = Column(DateTime, default=datetime.now, nullable=False)

    __table_args__ = (
        UniqueConstraint("portfolio_id", "asset_id", name="uq_portfolio_asset"),
    )

    # Relationships
    portfolio: PortfolioModel = relationship("PortfolioModel", back_populates="portfolio_assets")
    asset: AssetModel = relationship("AssetModel", back_populates="portfolio_assets")

    def __repr__(self) -> str:
        return (
            f"<PortfolioAsset portfolio={self.portfolio_id} "
            f"asset={self.asset_id} qty={self.quantity}>"
        )


# ════════════════════════════════════════════════════════════════════════════
# MarketData
# ════════════════════════════════════════════════════════════════════════════
class MarketDataModel(Base):
    __allow_unmapped__ = True
    """Ринкові дані (OHLCV) по активу."""
    __tablename__ = "market_data"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    asset_id: int = Column(
        Integer, ForeignKey("assets.asset_id", ondelete="CASCADE"), nullable=False
    )
    date: date = Column(Date, nullable=False)
    open_price: float | None = Column(Float, nullable=True)
    close_price: float | None = Column(Float, nullable=True)
    high_price: float | None = Column(Float, nullable=True)
    low_price: float | None = Column(Float, nullable=True)
    volume: float | None = Column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint("asset_id", "date", name="uq_market_data_asset_date"),
    )

    asset: AssetModel = relationship("AssetModel", back_populates="market_data")

    def __repr__(self) -> str:
        return f"<MarketData asset={self.asset_id} date={self.date}>"


# ════════════════════════════════════════════════════════════════════════════
# ForecastModel  (метадані навченої моделі)
# ════════════════════════════════════════════════════════════════════════════
class ForecastModelDB(Base):
    __allow_unmapped__ = True
    """Записи про прогнозні моделі для активів."""
    __tablename__ = "forecast_models"

    model_id: int = Column(Integer, primary_key=True, autoincrement=True)
    asset_id: int = Column(
        Integer, ForeignKey("assets.asset_id", ondelete="CASCADE"), nullable=False
    )
    model_type: str = Column(String(32), nullable=False)   # lr, arima, rf, xgboost …
    created_at: datetime = Column(DateTime, default=datetime.now, nullable=False)
    parameters_json: str = Column(Text, default="{}", nullable=False)

    # Relationships
    asset: AssetModel = relationship("AssetModel", back_populates="forecast_models")
    forecast_results: list[ForecastResultModel] = relationship(
        "ForecastResultModel", back_populates="model", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return (
            f"<ForecastModel id={self.model_id} "
            f"asset={self.asset_id} type={self.model_type!r}>"
        )


# ════════════════════════════════════════════════════════════════════════════
# ForecastResults
# ════════════════════════════════════════════════════════════════════════════
class ForecastResultModel(Base):
    __allow_unmapped__ = True
    """Результати прогнозування ціни."""
    __tablename__ = "forecast_results"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    model_id: int = Column(
        Integer, ForeignKey("forecast_models.model_id", ondelete="CASCADE"), nullable=False
    )
    forecast_date: date = Column(Date, nullable=False)
    predicted_price: float | None = Column(Float, nullable=True)
    confidence_low: float | None = Column(Float, nullable=True)
    confidence_high: float | None = Column(Float, nullable=True)

    model: ForecastModelDB = relationship("ForecastModelDB", back_populates="forecast_results")

    def __repr__(self) -> str:
        return (
            f"<ForecastResult model={self.model_id} "
            f"date={self.forecast_date} price={self.predicted_price}>"
        )


# ════════════════════════════════════════════════════════════════════════════
# RiskMetrics
# ════════════════════════════════════════════════════════════════════════════
class RiskMetricsModel(Base):
    __allow_unmapped__ = True
    """Ризикові метрики портфеля (розраховуються щодня / на вимогу)."""
    __tablename__ = "risk_metrics"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: int = Column(
        Integer, ForeignKey("portfolios.portfolio_id", ondelete="CASCADE"), nullable=False
    )
    date: date = Column(Date, nullable=False, default=date.today)
    var_value: float | None = Column(Float, nullable=True)
    cvar_value: float | None = Column(Float, nullable=True)
    beta_value: float | None = Column(Float, nullable=True)
    volatility: float | None = Column(Float, nullable=True)

    __table_args__ = (
        UniqueConstraint("portfolio_id", "date", name="uq_risk_metrics_portfolio_date"),
    )

    portfolio: PortfolioModel = relationship("PortfolioModel", back_populates="risk_metrics")

    def __repr__(self) -> str:
        return f"<RiskMetrics portfolio={self.portfolio_id} date={self.date}>"


# ════════════════════════════════════════════════════════════════════════════
# Reports
# ════════════════════════════════════════════════════════════════════════════
class ReportModel(Base):
    __allow_unmapped__ = True
    """Записи про згенеровані звіти."""
    __tablename__ = "reports"

    report_id: int = Column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: int = Column(
        Integer, ForeignKey("portfolios.portfolio_id", ondelete="CASCADE"), nullable=False
    )
    created_at: datetime = Column(DateTime, default=datetime.now, nullable=False)
    report_type: str = Column(String(32), nullable=False)   # pdf, xlsx, html
    file_path: str | None = Column(String(256), nullable=True)

    portfolio: PortfolioModel = relationship("PortfolioModel", back_populates="reports")

    def __repr__(self) -> str:
        return (
            f"<Report id={self.report_id} "
            f"portfolio={self.portfolio_id} type={self.report_type!r}>"
        )
