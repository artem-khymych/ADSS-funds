import yfinance as yf
import pandas as pd
from datetime import datetime
from dataclasses import dataclass, field


@dataclass
class Asset:

    ticker: str
    quantity: float
    purchase_price: float = 0.0
    purchase_date: datetime = field(default_factory=datetime.now)
    data: pd.DataFrame = field(default_factory=pd.DataFrame)

    def __post_init__(self):
        if self.purchase_price == 0.0:
            self.purchase_price = self.get_current_price()
        if not isinstance(self.purchase_date, datetime):
            self.purchase_date = datetime.now()

    def load_data(self, period: str = "2y"):

        try:
            stock = yf.Ticker(self.ticker)
            self.data = stock.history(period=period)
            if self.data.empty:
                raise ValueError(f"No data for {self.ticker}")
        except Exception as e:
            print(f"Error loading {self.ticker}: {e}")
            self.data = pd.DataFrame()

    def get_current_price(self) -> float:
        if not self.data.empty:
            return float(self.data['Close'].iloc[-1])
        return 0.0

    def get_returns(self) -> pd.Series:
        if not self.data.empty:
            return self.data['Close'].pct_change().dropna()
        return pd.Series()

    def get_value(self) -> float:
        return self.quantity * self.get_current_price()

    def get_profit_loss(self) -> float:
        current_value = self.get_value()
        initial_value = self.quantity * self.purchase_price
        return current_value - initial_value

    def get_profit_loss_percent(self) -> float:
        initial_value = self.quantity * self.purchase_price
        if initial_value == 0:
            return 0.0
        return (self.get_profit_loss() / initial_value) * 100