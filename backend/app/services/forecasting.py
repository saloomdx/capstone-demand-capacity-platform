import warnings
import numpy as np
import pandas as pd
from typing import Dict, Any, List

warnings.filterwarnings("ignore")


class ForecastingEngine:
    def __init__(self, data: pd.DataFrame):
        """
        data: DataFrame with columns 'period' (YYYY-MM string) and 'transaction_count' (int/float)
        """
        df = data.copy()
        df = df.sort_values("period").reset_index(drop=True)
        df["period"] = pd.to_datetime(df["period"] + "-01")
        df = df.set_index("period")
        df.index = pd.DatetimeIndex(df.index).to_period("M")
        self.series = df["transaction_count"].astype(float)
        self.periods = [str(p) for p in df.index]

    def _compute_metrics(self, actual: np.ndarray, predicted: np.ndarray) -> Dict[str, float]:
        actual = np.array(actual, dtype=float)
        predicted = np.array(predicted, dtype=float)
        n = len(actual)
        if n == 0:
            return {"mae": None, "rmse": None, "mape": None}
        mae = float(np.mean(np.abs(actual - predicted)))
        rmse = float(np.sqrt(np.mean((actual - predicted) ** 2)))
        with np.errstate(divide="ignore", invalid="ignore"):
            mape_vals = np.where(actual != 0, np.abs((actual - predicted) / actual) * 100, 0)
        mape = float(np.mean(mape_vals))
        return {"mae": round(mae, 4), "rmse": round(rmse, 4), "mape": round(mape, 4)}

    def _future_periods(self, n: int) -> List[str]:
        last = self.series.index[-1]
        future = []
        current = last
        for _ in range(n):
            current = current + 1
            future.append(str(current))
        return future

    def moving_average(self, window: int = 3, forecast_periods: int = 6) -> Dict[str, Any]:
        series = self.series
        if len(series) < window:
            return {"error": f"Not enough data points (need at least {window})"}

        # In-sample: rolling mean (min_periods=window)
        rolling = series.rolling(window=window, min_periods=window).mean()
        valid_mask = rolling.notna()
        in_sample_actual = series[valid_mask].values
        in_sample_pred = rolling[valid_mask].values
        metrics = self._compute_metrics(in_sample_actual, in_sample_pred)

        # Forecast: repeat last rolling mean
        last_ma = float(rolling.dropna().iloc[-1])
        future_pds = self._future_periods(forecast_periods)
        predictions = [round(last_ma, 2)] * forecast_periods

        return {
            "model": "moving_average",
            "predictions": predictions,
            "periods": future_pds,
            "mae": metrics["mae"],
            "rmse": metrics["rmse"],
            "mape": metrics["mape"]
        }

    def exponential_smoothing(self, forecast_periods: int = 6) -> Dict[str, Any]:
        from statsmodels.tsa.holtwinters import ExponentialSmoothing

        series = self.series
        n = len(series)
        if n < 4:
            return {"error": "Not enough data points (need at least 4)"}

        try:
            # Use seasonal if we have at least 24 months
            if n >= 24:
                model = ExponentialSmoothing(
                    series,
                    trend="add",
                    seasonal="add",
                    seasonal_periods=12,
                    initialization_method="estimated"
                )
            else:
                model = ExponentialSmoothing(
                    series,
                    trend="add",
                    seasonal=None,
                    initialization_method="estimated"
                )
            fit = model.fit(optimized=True)
            in_sample_pred = fit.fittedvalues.values
            metrics = self._compute_metrics(series.values, in_sample_pred)

            forecast = fit.forecast(forecast_periods)
            future_pds = self._future_periods(forecast_periods)
            predictions = [round(max(float(v), 0), 2) for v in forecast]

            return {
                "model": "exponential_smoothing",
                "predictions": predictions,
                "periods": future_pds,
                "mae": metrics["mae"],
                "rmse": metrics["rmse"],
                "mape": metrics["mape"]
            }
        except Exception as e:
            return {"error": str(e)}

    def sarima(self, forecast_periods: int = 6) -> Dict[str, Any]:
        from statsmodels.tsa.statespace.sarimax import SARIMAX

        series = self.series
        n = len(series)
        if n < 6:
            return {"error": "Not enough data points for SARIMA (need at least 6)"}

        try:
            if n >= 24:
                model = SARIMAX(
                    series,
                    order=(1, 1, 1),
                    seasonal_order=(1, 1, 1, 12),
                    enforce_stationarity=False,
                    enforce_invertibility=False
                )
            else:
                model = SARIMAX(
                    series,
                    order=(1, 1, 1),
                    seasonal_order=(0, 0, 0, 0),
                    enforce_stationarity=False,
                    enforce_invertibility=False
                )
            fit = model.fit(disp=False)
            in_sample_pred = fit.fittedvalues.values
            metrics = self._compute_metrics(series.values[1:], in_sample_pred[1:])

            forecast_result = fit.forecast(steps=forecast_periods)
            future_pds = self._future_periods(forecast_periods)
            predictions = [round(max(float(v), 0), 2) for v in forecast_result]

            return {
                "model": "sarima",
                "predictions": predictions,
                "periods": future_pds,
                "mae": metrics["mae"],
                "rmse": metrics["rmse"],
                "mape": metrics["mape"]
            }
        except Exception as e:
            return {"error": str(e)}

    def run_all(self, forecast_periods: int = 6) -> Dict[str, Any]:
        results = {}
        ma_result = self.moving_average(forecast_periods=forecast_periods)
        es_result = self.exponential_smoothing(forecast_periods=forecast_periods)
        sarima_result = self.sarima(forecast_periods=forecast_periods)

        results["moving_average"] = ma_result
        results["exponential_smoothing"] = es_result
        results["sarima"] = sarima_result

        # Determine best model by lowest MAPE
        best_model = None
        best_mape = float("inf")
        for model_name, res in results.items():
            if "error" not in res and res.get("mape") is not None:
                if res["mape"] < best_mape:
                    best_mape = res["mape"]
                    best_model = model_name

        results["auto_best"] = best_model or "moving_average"

        # Historical data for chart
        results["historical"] = {
            "periods": self.periods,
            "values": [float(v) for v in self.series.values]
        }

        return results
