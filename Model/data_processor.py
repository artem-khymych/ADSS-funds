import pandas as pd
import warnings
class DataProcessor:
    def validate_data(self, data: pd.DataFrame) -> pd.DataFrame:
        if data.empty:
            return data
        data = data.dropna(how='all')
        data = data[data['Close'] > 0]
        data = data[data['Volume'] >= 0]
        return data

    def fill_missing_values(self, data: pd.DataFrame, method: str = 'ffill') -> pd.DataFrame:
        if method == 'ffill':
            return data.ffill().bfill()
        elif method == 'interpolate':
            return data.interpolate(method='linear')
        return data

    def calculate_technical_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        if data.empty:
            return data
        df = data.copy()
        df['SMA_20'] = df['Close'].rolling(window=20).mean()
        df['SMA_50'] = df['Close'].rolling(window=50).mean()
        df['EMA_20'] = df['Close'].ewm(span=20, adjust=False).mean()

        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))

        exp1 = df['Close'].ewm(span=12, adjust=False).mean()
        exp2 = df['Close'].ewm(span=26, adjust=False).mean()
        df['MACD'] = exp1 - exp2
        df['Signal_Line'] = df['MACD'].ewm(span=9, adjust=False).mean()

        bb_mid = df['Close'].rolling(window=20).mean()
        bb_std = df['Close'].rolling(window=20).std()
        df['BB_Upper'] = bb_mid + 2 * bb_std
        df['BB_Lower'] = bb_mid - 2 * bb_std

        return df
