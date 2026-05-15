from __future__ import annotations

import time
import warnings
from dataclasses import dataclass, field
from datetime import timedelta
from itertools import product
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import RandomizedSearchCV, TimeSeriesSplit

warnings.filterwarnings("ignore")


@dataclass
class ModelResult:
    method: str
    ticker: str
    forecast: pd.Series
    best_params: Dict
    metrics: Dict[str, float]
    training_time_sec: float
    status: str = "ok"
    error_msg: str = ""


@dataclass
class TuningSession:
    ticker: str
    results: List[ModelResult] = field(default_factory=list)
    consensus_forecast: Optional[pd.Series] = None
    forecast_stats: Dict = field(default_factory=dict)

    def add(self, result: ModelResult):
        self.results.append(result)

    def best_by(self, metric: str = "rmse") -> Optional[ModelResult]:
        valid = [r for r in self.results if r.status == "ok" and metric in r.metrics]
        if not valid:
            return None
        return min(valid, key=lambda r: r.metrics[metric])

    def to_summary_rows(self) -> List[Dict]:
        return [
            {
                "ticker": r.ticker,
                "method": r.method,
                "mae": r.metrics.get("mae", float("nan")),
                "rmse": r.metrics.get("rmse", float("nan")),
                "mape": r.metrics.get("mape", float("nan")),
                "smape": r.metrics.get("smape", float("nan")),
                "r2": r.metrics.get("r2", float("nan")),
                "cv_mae": r.metrics.get("cv_mae_mean", float("nan")),
                "cv_std": r.metrics.get("cv_mae_std", float("nan")),
                "train_s": r.training_time_sec,
                "status": r.status,
                "params": r.best_params,
            }
            for r in self.results
        ]


def _mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    mask = y_true != 0
    if not mask.any():
        return float("nan")
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100)


def _smape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    denominator = np.abs(y_true) + np.abs(y_pred)
    mask = denominator != 0
    if not mask.any():
        return float("nan")
    return float(np.mean(200.0 * np.abs(y_pred[mask] - y_true[mask]) / denominator[mask]))


def _eval_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mape = _mape(y_true, y_pred)
    smape = _smape(y_true, y_pred)
    r2 = float(r2_score(y_true, y_pred)) if len(y_true) > 1 else float("nan")
    return {"mae": mae, "rmse": rmse, "mape": mape, "smape": smape, "r2": r2}


def _build_xy(series: np.ndarray, lookback: int) -> Tuple[np.ndarray, np.ndarray]:
    X, y = [], []
    for i in range(lookback, len(series)):
        X.append(series[i - lookback:i])
        y.append(series[i])
    return np.array(X), np.array(y)


def _forecast_autoregressive(model, last_seq: np.ndarray, steps: int) -> np.ndarray:
    seq = last_seq.copy()
    preds = []
    for _ in range(steps):
        pred = float(model.predict(seq.reshape(1, -1))[0])
        preds.append(pred)
        seq = np.append(seq[1:], pred)
    return np.array(preds)


def _make_dates(anchor: pd.Timestamp, periods: int) -> pd.DatetimeIndex:
    return pd.date_range(start=anchor + timedelta(days=1), periods=periods, freq="D")


class ForecastModelTuned:
    DEFAULT_PERIODS = 30
    CV_SPLITS = 3
    TEST_RATIO = 0.15
    AVAILABLE_METHODS = ("arima", "rf", "xgboost", "lstm", "transformer")

    def __init__(self, progress_callback: Optional[Callable] = None):
        self.progress_cb = progress_callback or (lambda *args: None)

    def arima_forecast(self, data: pd.Series, periods: int = DEFAULT_PERIODS, **_) -> pd.Series:
        return self._tune_arima("series", data, periods).forecast

    def random_forest_forecast(self, data: pd.Series, periods: int = DEFAULT_PERIODS, **_) -> pd.Series:
        return self._tune_rf("series", data, periods).forecast

    def xgboost_forecast(self, data: pd.Series, periods: int = DEFAULT_PERIODS, **_) -> pd.Series:
        return self._tune_xgboost("series", data, periods).forecast

    def lstm_forecast(
        self,
        data: pd.Series,
        lookback: int = 60,
        epochs: int = 50,
        periods: int = DEFAULT_PERIODS,
    ) -> pd.Series:
        return self._train_lstm(
            "series", data, periods, params={"lookback": lookback, "epochs": epochs}
        ).forecast

    def transformer_forecast(
        self,
        data: pd.Series,
        lookback: int = 60,
        epochs: int = 50,
        periods: int = DEFAULT_PERIODS,
        d_model: int = 64,
        n_heads: int = 4,
    ) -> pd.Series:
        return self._train_transformer(
            "series",
            data,
            periods,
            params={"lookback": lookback, "epochs": epochs, "d_model": d_model, "n_heads": n_heads},
        ).forecast

    def tune_and_forecast(
        self,
        ticker: str,
        close: pd.Series,
        periods: int = DEFAULT_PERIODS,
        methods: Optional[List[str]] = None,
    ) -> TuningSession:
        methods = methods or list(self.AVAILABLE_METHODS)
        session = TuningSession(ticker=ticker)

        dispatch = {
            "arima": self._tune_arima,
            "rf": self._tune_rf,
            "xgboost": self._tune_xgboost,
            "lstm": self._train_lstm,
            "transformer": self._train_transformer,
        }

        total_steps = len(methods)
        for step, method in enumerate(methods):
            fn = dispatch.get(method)
            if fn is None:
                continue
            self.progress_cb(step, total_steps, f"{ticker}: {method.upper()}...")
            try:
                session.add(fn(ticker, close, periods))
            except Exception as e:
                if method != "rf":
                    session.add(self._fallback_to_rf(ticker, close, periods, method, str(e)))
                else:
                    session.add(
                        ModelResult(
                            method="rf",
                            ticker=ticker,
                            forecast=pd.Series(dtype=float),
                            best_params={},
                            metrics={},
                            training_time_sec=0.0,
                            status="error",
                            error_msg=str(e),
                        )
                    )

        self.progress_cb(total_steps, total_steps, f"{ticker}: consensus...")
        self._build_consensus(session, close)
        return session

    def _rf_baseline_result(
        self,
        ticker: str,
        close: pd.Series,
        periods: int,
        status: str = "ok",
        error_msg: str = "",
        extra_params: Optional[Dict] = None,
    ) -> ModelResult:
        from sklearn.ensemble import RandomForestRegressor

        t0 = time.time()
        close = close.dropna()
        values = close.values.astype(float)
        lookback = 20 if len(values) > 50 else max(5, min(10, len(values) // 3))
        if len(values) <= lookback + 2:
            forecast = pd.Series(
                np.repeat(values[-1] if len(values) else 0.0, periods),
                index=_make_dates(close.index[-1], periods) if len(close.index) else pd.date_range("2000-01-01", periods=periods, freq="D"),
            )
            return ModelResult(
                method="rf",
                ticker=ticker,
                forecast=forecast,
                best_params={"lookback": lookback, **(extra_params or {})},
                metrics={},
                training_time_sec=time.time() - t0,
                status=status,
                error_msg=error_msg,
            )

        n_test = max(periods, int(len(values) * self.TEST_RATIO))
        if len(values) - n_test <= lookback:
            n_test = max(1, len(values) - lookback - 1)

        X_train, y_train = _build_xy(values[:-n_test], lookback)
        X_all, y_all = _build_xy(values, lookback)
        model = RandomForestRegressor(n_estimators=100, random_state=42)

        metrics = {}
        if len(X_train) > 0:
            model.fit(X_train, y_train)
            X_test, y_test = _build_xy(values[-n_test - lookback:], lookback)
            if len(X_test) > 0:
                metrics = _eval_metrics(y_test, model.predict(X_test))
        metrics.update(cv_mae_mean=float("nan"), cv_mae_std=float("nan"))

        model.fit(X_all, y_all)
        forecast = pd.Series(
            _forecast_autoregressive(model, values[-lookback:], periods),
            index=_make_dates(close.index[-1], periods),
        )
        return ModelResult(
            method="rf",
            ticker=ticker,
            forecast=forecast,
            best_params={"lookback": lookback, "n_estimators": 100, **(extra_params or {})},
            metrics=metrics,
            training_time_sec=time.time() - t0,
            status=status,
            error_msg=error_msg,
        )

    def _fallback_to_rf(
        self,
        ticker: str,
        close: pd.Series,
        periods: int,
        method_name: str,
        error_msg: str,
        extra_params: Optional[Dict] = None,
    ) -> ModelResult:
        fallback = self._rf_baseline_result(
            ticker=ticker,
            close=close,
            periods=periods,
            status="fallback",
            error_msg=error_msg,
            extra_params={"fallback_to": "rf", **(extra_params or {})},
        )
        fallback.method = method_name
        return fallback

    def _forecast_lstm_series(self, close: pd.Series, periods: int, lookback: int, epochs: int) -> pd.Series:
        from sklearn.preprocessing import MinMaxScaler
        from tensorflow import keras

        scaler = MinMaxScaler(feature_range=(0, 1))
        scaled = scaler.fit_transform(close.values.reshape(-1, 1))

        X_train, y_train = [], []
        for i in range(lookback, len(scaled)):
            X_train.append(scaled[i - lookback:i, 0])
            y_train.append(scaled[i, 0])

        X_train = np.array(X_train)
        y_train = np.array(y_train)
        X_train = X_train.reshape((X_train.shape[0], X_train.shape[1], 1))

        model = keras.Sequential(
            [
                keras.layers.Input(shape=(lookback, 1)),
                keras.layers.LSTM(50, return_sequences=True),
                keras.layers.Dropout(0.2),
                keras.layers.LSTM(50),
                keras.layers.Dropout(0.2),
                keras.layers.Dense(25),
                keras.layers.Dense(1),
            ]
        )
        model.compile(optimizer="adam", loss="mean_squared_error")
        model.fit(X_train, y_train, batch_size=32, epochs=epochs, verbose=0)

        last_sequence = scaled[-lookback:]
        forecast_values = []
        for _ in range(periods):
            next_pred = model.predict(last_sequence.reshape(1, lookback, 1), verbose=0)
            forecast_values.append(next_pred[0, 0])
            last_sequence = np.append(last_sequence[1:], next_pred[0, 0]).reshape(-1, 1)

        forecast_values = scaler.inverse_transform(np.array(forecast_values).reshape(-1, 1)).flatten()
        return pd.Series(forecast_values, index=_make_dates(close.index[-1], periods))

    def _forecast_transformer_series(
        self,
        close: pd.Series,
        periods: int,
        lookback: int,
        epochs: int,
        d_model: int,
        n_heads: int,
    ) -> pd.Series:
        from sklearn.preprocessing import MinMaxScaler
        from tensorflow import keras

        scaler = MinMaxScaler(feature_range=(0, 1))
        scaled = scaler.fit_transform(close.values.reshape(-1, 1))

        X_train, y_train = [], []
        for i in range(lookback, len(scaled)):
            X_train.append(scaled[i - lookback:i, 0])
            y_train.append(scaled[i, 0])

        X_train = np.array(X_train)
        y_train = np.array(y_train)
        X_train = X_train.reshape((X_train.shape[0], X_train.shape[1], 1))

        inputs = keras.Input(shape=(lookback, 1))
        x = keras.layers.Dense(d_model)(inputs)
        attn_output = keras.layers.MultiHeadAttention(
            num_heads=n_heads,
            key_dim=max(1, d_model // n_heads),
        )(x, x)
        x = keras.layers.Add()([x, attn_output])
        x = keras.layers.LayerNormalization()(x)
        ff = keras.layers.Dense(d_model * 2, activation="relu")(x)
        ff = keras.layers.Dense(d_model)(ff)
        x = keras.layers.Add()([x, ff])
        x = keras.layers.LayerNormalization()(x)
        x = keras.layers.GlobalAveragePooling1D()(x)
        x = keras.layers.Dense(32, activation="relu")(x)
        outputs = keras.layers.Dense(1)(x)

        model = keras.Model(inputs=inputs, outputs=outputs)
        model.compile(optimizer="adam", loss="mean_squared_error")
        model.fit(X_train, y_train, batch_size=32, epochs=epochs, verbose=0)

        last_sequence = scaled[-lookback:]
        forecast_values = []
        for _ in range(periods):
            next_pred = model.predict(last_sequence.reshape(1, lookback, 1), verbose=0)
            forecast_values.append(next_pred[0, 0])
            last_sequence = np.append(last_sequence[1:], next_pred[0, 0]).reshape(-1, 1)

        forecast_values = scaler.inverse_transform(np.array(forecast_values).reshape(-1, 1)).flatten()
        return pd.Series(forecast_values, index=_make_dates(close.index[-1], periods))

    def _run_neural_method(
        self,
        ticker: str,
        close: pd.Series,
        periods: int,
        method_name: str,
        params: Dict,
        forecast_builder: Callable[..., pd.Series],
    ) -> ModelResult:
        t0 = time.time()
        close = close.dropna()
        values = close.values.astype(float)
        lookback = int(params.get("lookback", 60))
        if len(values) < max(lookback + 5, periods + lookback + 1):
            return self._fallback_to_rf(ticker, close, periods, method_name, "Not enough history for neural training.", params)

        n_test = max(periods, int(len(values) * self.TEST_RATIO))
        if len(values) - n_test <= lookback:
            n_test = max(1, len(values) - lookback - 1)
        if n_test <= 0:
            return self._fallback_to_rf(ticker, close, periods, method_name, "Unable to build holdout split.", params)

        train = close.iloc[:-n_test]
        test = close.iloc[-n_test:]
        try:
            test_forecast = forecast_builder(train, periods=n_test, **params)
            y_pred = test_forecast.iloc[: len(test)].to_numpy(dtype=float)
            y_true = test.iloc[: len(y_pred)].to_numpy(dtype=float)
            metrics = _eval_metrics(y_true, y_pred)
            metrics.update(cv_mae_mean=float("nan"), cv_mae_std=float("nan"))

            forecast = forecast_builder(close, periods=periods, **params)
            return ModelResult(
                method=method_name,
                ticker=ticker,
                forecast=forecast,
                best_params=params.copy(),
                metrics=metrics,
                training_time_sec=time.time() - t0,
            )
        except Exception as e:
            return self._fallback_to_rf(ticker, close, periods, method_name, str(e), params)

    def _train_lstm(
        self,
        ticker: str,
        close: pd.Series,
        periods: int,
        params: Optional[Dict] = None,
    ) -> ModelResult:
        params = params or {"lookback": 60, "epochs": 50}
        return self._run_neural_method(
            ticker=ticker,
            close=close,
            periods=periods,
            method_name="lstm",
            params=params,
            forecast_builder=self._forecast_lstm_series,
        )

    def _train_transformer(
        self,
        ticker: str,
        close: pd.Series,
        periods: int,
        params: Optional[Dict] = None,
    ) -> ModelResult:
        params = params or {"lookback": 60, "epochs": 50, "d_model": 64, "n_heads": 4}
        return self._run_neural_method(
            ticker=ticker,
            close=close,
            periods=periods,
            method_name="transformer",
            params=params,
            forecast_builder=self._forecast_transformer_series,
        )

    def _tune_arima(self, ticker: str, close: pd.Series, periods: int) -> ModelResult:
        try:
            from statsmodels.tsa.arima.model import ARIMA
        except Exception as e:
            return self._fallback_to_rf(ticker, close, periods, "arima", str(e))

        t0 = time.time()
        close = close.dropna()
        values = close.values.astype(float)
        if len(values) < 20:
            return self._fallback_to_rf(ticker, close, periods, "arima", "Not enough history for ARIMA.")

        n_test = max(periods, int(len(values) * self.TEST_RATIO))
        if len(values) - n_test < 10:
            n_test = max(1, len(values) // 5)
        train = values[:-n_test]
        test = values[-n_test:]
        if len(train) < 10:
            return self._fallback_to_rf(ticker, close, periods, "arima", "Training split is too short for ARIMA.")

        best_aic, best_order = float("inf"), (1, 1, 0)
        for p, d, q in product(range(0, 5), range(0, 3), range(0, 3)):
            try:
                model = ARIMA(train, order=(p, d, q)).fit()
                if np.isfinite(model.aic) and model.aic < best_aic:
                    best_aic = model.aic
                    best_order = (p, d, q)
            except Exception:
                continue

        if not np.isfinite(best_aic):
            return self._fallback_to_rf(ticker, close, periods, "arima", "ARIMA grid search did not find a valid model.")

        try:
            model_tr = ARIMA(train, order=best_order).fit()
            fc_test = model_tr.forecast(steps=n_test)
            metrics = _eval_metrics(test[: len(fc_test)], fc_test[: len(test)])
        except Exception:
            metrics = {
                "mae": float("nan"),
                "rmse": float("nan"),
                "mape": float("nan"),
                "smape": float("nan"),
                "r2": float("nan"),
            }
        metrics.update(cv_mae_mean=float("nan"), cv_mae_std=float("nan"))

        try:
            final_model = ARIMA(close, order=best_order).fit()
            forecast = pd.Series(final_model.forecast(steps=periods).values, index=_make_dates(close.index[-1], periods))
        except Exception as e:
            return self._fallback_to_rf(ticker, close, periods, "arima", str(e), {"p": best_order[0], "d": best_order[1], "q": best_order[2]})

        return ModelResult(
            method="arima",
            ticker=ticker,
            forecast=forecast,
            best_params={"p": best_order[0], "d": best_order[1], "q": best_order[2], "aic": round(best_aic, 2)},
            metrics=metrics,
            training_time_sec=time.time() - t0,
        )

    def _tune_rf(self, ticker: str, close: pd.Series, periods: int) -> ModelResult:
        try:
            from sklearn.ensemble import RandomForestRegressor
        except Exception as e:
            return ModelResult(
                method="rf",
                ticker=ticker,
                forecast=pd.Series(dtype=float),
                best_params={},
                metrics={},
                training_time_sec=0.0,
                status="error",
                error_msg=str(e),
            )

        t0 = time.time()
        close = close.dropna()
        values = close.values.astype(float)
        n_test = max(periods, int(len(values) * self.TEST_RATIO))
        if len(values) - n_test < 15:
            return self._rf_baseline_result(ticker, close, periods)

        param_dist = {
            "n_estimators": [50, 100, 150, 200],
            "max_depth": [None, 5, 10, 15],
            "min_samples_split": [2, 5, 10],
            "max_features": ["sqrt", "log2", 0.7],
        }
        best_lookback, best_model, best_score, best_params = 20, None, float("inf"), {}

        for lookback in [10, 20, 30]:
            X_train, y_train = _build_xy(values[:-n_test], lookback)
            if len(X_train) < 15:
                continue
            search = RandomizedSearchCV(
                RandomForestRegressor(random_state=42),
                param_distributions=param_dist,
                n_iter=12,
                cv=TimeSeriesSplit(n_splits=self.CV_SPLITS),
                scoring="neg_mean_absolute_error",
                n_jobs=-1,
                random_state=42,
            )
            search.fit(X_train, y_train)
            score = -search.best_score_
            if score < best_score:
                best_score = score
                best_lookback = lookback
                best_model = search.best_estimator_
                best_params = search.best_params_

        if best_model is None:
            return self._rf_baseline_result(ticker, close, periods)

        X_test, y_test = _build_xy(values[-n_test - best_lookback:], best_lookback)
        metrics = _eval_metrics(y_test, best_model.predict(X_test))
        metrics.update(cv_mae_mean=best_score, cv_mae_std=0.0)

        X_all, y_all = _build_xy(values, best_lookback)
        best_model.fit(X_all, y_all)
        forecast = pd.Series(
            _forecast_autoregressive(best_model, values[-best_lookback:], periods),
            index=_make_dates(close.index[-1], periods),
        )
        return ModelResult(
            method="rf",
            ticker=ticker,
            forecast=forecast,
            best_params={**best_params, "lookback": best_lookback},
            metrics=metrics,
            training_time_sec=time.time() - t0,
        )

    def _tune_xgboost(self, ticker: str, close: pd.Series, periods: int) -> ModelResult:
        try:
            import xgboost as xgb
        except Exception as e:
            return self._fallback_to_rf(ticker, close, periods, "xgboost", str(e))

        t0 = time.time()
        close = close.dropna()
        values = close.values.astype(float)
        n_test = max(periods, int(len(values) * self.TEST_RATIO))
        if len(values) - n_test < 15:
            return self._fallback_to_rf(ticker, close, periods, "xgboost", "Not enough history for XGBoost.")

        param_dist = {
            "n_estimators": [50, 100, 150, 200],
            "max_depth": [3, 5, 7, 9],
            "learning_rate": [0.01, 0.05, 0.1, 0.2],
            "subsample": [0.7, 0.8, 1.0],
            "colsample_bytree": [0.7, 0.8, 1.0],
            "reg_alpha": [0, 0.1, 0.5],
            "reg_lambda": [1, 1.5, 2],
        }
        best_lookback, best_model, best_score, best_params = 20, None, float("inf"), {}

        for lookback in [10, 20, 30]:
            X_train, y_train = _build_xy(values[:-n_test], lookback)
            if len(X_train) < 15:
                continue
            search = RandomizedSearchCV(
                xgb.XGBRegressor(random_state=42, verbosity=0),
                param_distributions=param_dist,
                n_iter=15,
                cv=TimeSeriesSplit(n_splits=self.CV_SPLITS),
                scoring="neg_mean_absolute_error",
                n_jobs=-1,
                random_state=42,
            )
            search.fit(X_train, y_train)
            score = -search.best_score_
            if score < best_score:
                best_score = score
                best_lookback = lookback
                best_model = search.best_estimator_
                best_params = search.best_params_

        if best_model is None:
            return self._fallback_to_rf(ticker, close, periods, "xgboost", "XGBoost search did not find a valid model.")

        X_test, y_test = _build_xy(values[-n_test - best_lookback:], best_lookback)
        metrics = _eval_metrics(y_test, best_model.predict(X_test))
        metrics.update(cv_mae_mean=best_score, cv_mae_std=0.0)

        X_all, y_all = _build_xy(values, best_lookback)
        best_model.fit(X_all, y_all)
        forecast = pd.Series(
            _forecast_autoregressive(best_model, values[-best_lookback:], periods),
            index=_make_dates(close.index[-1], periods),
        )
        return ModelResult(
            method="xgboost",
            ticker=ticker,
            forecast=forecast,
            best_params={**best_params, "lookback": best_lookback},
            metrics=metrics,
            training_time_sec=time.time() - t0,
        )

    def _build_consensus(self, session: TuningSession, close: pd.Series):
        ok_results = [r for r in session.results if r.status == "ok" and not r.forecast.empty]
        if not ok_results:
            session.consensus_forecast = pd.Series(dtype=float)
            session.forecast_stats = {}
            return

        rmse_vals = [r.metrics.get("rmse", float("inf")) for r in ok_results]
        rmse_vals = [v if np.isfinite(v) else 1e9 for v in rmse_vals]
        if all(v >= 1e8 for v in rmse_vals):
            weights = np.ones(len(ok_results)) / len(ok_results)
        else:
            inv = np.array([1.0 / max(v, 1e-9) for v in rmse_vals])
            weights = inv / inv.sum()

        index = ok_results[0].forecast.index
        matrix = []
        for result, weight in zip(ok_results, weights):
            aligned = result.forecast.reindex(index, method="nearest").ffill()
            matrix.append(aligned.values * weight)

        consensus = np.sum(matrix, axis=0)
        session.consensus_forecast = pd.Series(consensus, index=index)

        last_values = [r.forecast.iloc[-1] for r in ok_results if not r.forecast.empty]
        consensus_last = float(session.consensus_forecast.iloc[-1])
        forecast_std = float(np.std(last_values)) if len(last_values) > 1 else 0.0
        session.forecast_stats = {
            "consensus": consensus_last,
            "std_dev": forecast_std,
            "confidence_interval_lower": consensus_last - 1.96 * forecast_std,
            "confidence_interval_upper": consensus_last + 1.96 * forecast_std,
            "min_forecast": min(last_values),
            "max_forecast": max(last_values),
            "weighted_weights": {r.method: float(w) for r, w in zip(ok_results, weights)},
        }
