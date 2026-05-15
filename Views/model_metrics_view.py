"""
ModelMetricsView - read-only tab for forecast model metrics and parameters.
"""

from __future__ import annotations

from typing import Dict

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QSplitter, QScrollArea, QGroupBox,
    QTabWidget, QHeaderView, QSizePolicy,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont


METHOD_COLORS = {
    "arima": "#E8A838",
    "rf": "#5CC87A",
    "xgboost": "#E85C5C",
    "lstm": "#8B6BE8",
    "transformer": "#2EC4B6",
}
METHOD_LABELS = {
    "arima": "ARIMA",
    "rf": "Random Forest",
    "xgboost": "XGBoost",
    "lstm": "LSTM",
    "transformer": "Transformer",
}


def _fmt(v, key=""):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "-"
    if key == "r2":
        return f"{v:.4f}"
    if key in ("mape", "smape"):
        return f"{v:.2f} %"
    if key == "train_s":
        return f"{v:.1f} s"
    if key in ("mae", "rmse", "cv_mae"):
        return f"{v:.3f}"
    return f"{v}"


def _status_color(status: str) -> QColor:
    return {
        "ok": QColor("#27AE60"),
        "fallback": QColor("#E8A838"),
        "error": QColor("#E74C3C"),
    }.get(status, QColor("#888888"))


class ModelMetricsView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._sessions: Dict[str, object] = {}
        self._setup_ui()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        hdr = QHBoxLayout()
        title = QLabel("Метрики та гіперпараметри прогнозних моделей")
        title.setFont(QFont("Arial", 13, QFont.Bold))
        title.setStyleSheet("color: #1F3864;")
        title.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        title.setWordWrap(False)
        hdr.addWidget(title)
        hdr.addStretch()

        self._status_label = QLabel("Немає даних")
        self._status_label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._status_label.setStyleSheet("color:#7f8c8d; font-size:11px;")
        hdr.addWidget(self._status_label)
        root.addLayout(hdr)

        splitter = QSplitter(Qt.Horizontal)

        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(6)

        lbl_tbl = QLabel("Зведена таблиця метрик")
        lbl_tbl.setFont(QFont("Arial", 10, QFont.Bold))
        lbl_tbl.setStyleSheet("color:#2E75B6;")
        lv.addWidget(lbl_tbl)

        self._metrics_table = QTableWidget()
        self._metrics_table.setColumnCount(10)
        self._metrics_table.setHorizontalHeaderLabels([
            "Тікер", "Метод", "MAE", "RMSE", "MAPE", "SMAPE", "R²", "CV MAE", "Час(с)", "Статус"
        ])
        self._metrics_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._metrics_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._metrics_table.setSelectionBehavior(QTableWidget.SelectRows)
        self._metrics_table.setAlternatingRowColors(True)
        self._metrics_table.setStyleSheet("""
            QTableWidget {
                gridline-color: #dce3ec;
                border: 1px solid #c8d0da;
                border-radius: 4px;
                font-size: 11px;
            }
            QHeaderView::section {
                background-color: #1F3864;
                color: white;
                padding: 6px;
                font-weight: bold;
                border: none;
                font-size: 11px;
            }
            QTableWidget::item:selected {
                background-color: #d0e8f8;
                color: #1a1a2e;
            }
        """)
        self._metrics_table.selectionModel().selectionChanged.connect(self._on_row_selected)
        lv.addWidget(self._metrics_table)

        self._best_label = QLabel("")
        self._best_label.setWordWrap(True)
        self._best_label.setStyleSheet(
            "background:#eaf4fb; border:1px solid #aed6ef; border-radius:4px;"
            "padding:6px 8px; font-size:11px; color:#1a3a55;"
        )
        lv.addWidget(self._best_label)
        splitter.addWidget(left)

        right_tabs = QTabWidget()
        right_tabs.setStyleSheet("""
            QTabBar::tab { padding:6px 14px; font-size:11px; }
            QTabBar::tab:selected { background:#2E75B6; color:white; font-weight:bold; }
        """)

        self._chart_tab = QWidget()
        cv = QVBoxLayout(self._chart_tab)
        cv.setContentsMargins(4, 4, 4, 4)
        self._fig_metrics = Figure(figsize=(8, 5), tight_layout=True)
        self._canvas_metrics = FigureCanvas(self._fig_metrics)
        cv.addWidget(self._canvas_metrics)
        right_tabs.addTab(self._chart_tab, "Порівняння метрик")

        self._fc_tab = QWidget()
        fv = QVBoxLayout(self._fc_tab)
        fv.setContentsMargins(4, 4, 4, 4)
        self._fig_fc = Figure(figsize=(8, 5), tight_layout=True)
        self._canvas_fc = FigureCanvas(self._fig_fc)
        fv.addWidget(self._canvas_fc)
        right_tabs.addTab(self._fc_tab, "Прогнози")

        self._params_tab = QWidget()
        pv = QVBoxLayout(self._params_tab)
        pv.setContentsMargins(8, 8, 8, 8)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border:none;")
        self._params_inner = QWidget()
        self._params_layout = QVBoxLayout(self._params_inner)
        self._params_layout.setSpacing(10)
        self._params_layout.addStretch()
        scroll.setWidget(self._params_inner)
        pv.addWidget(scroll)
        right_tabs.addTab(self._params_tab, "Гіперпараметри")

        splitter.addWidget(right_tabs)
        splitter.setSizes([520, 620])
        root.addWidget(splitter)

    def update_sessions(self, sessions: Dict[str, object]):
        self._sessions = sessions
        self._populate_table(sessions)
        self._populate_params(sessions)
        self._draw_metrics_chart(sessions)
        if sessions:
            first_ticker = next(iter(sessions))
            self._draw_forecast_chart(sessions[first_ticker])
        count = sum(len(s.results) for s in sessions.values())
        self._status_label.setText(f"{len(sessions)} тікерів  •  {count} моделей")

    def clear(self):
        self._sessions = {}
        self._metrics_table.setRowCount(0)
        self._best_label.setText("")
        self._fig_metrics.clear()
        self._canvas_metrics.draw()
        self._fig_fc.clear()
        self._canvas_fc.draw()
        for i in reversed(range(self._params_layout.count() - 1)):
            widget = self._params_layout.itemAt(i).widget()
            if widget:
                widget.deleteLater()
        self._status_label.setText("Немає даних")

    def _populate_table(self, sessions: Dict[str, object]):
        rows = []
        for session in sessions.values():
            rows.extend(session.to_summary_rows())

        self._metrics_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            vals = [
                row["ticker"],
                METHOD_LABELS.get(row["method"], row["method"]),
                _fmt(row["mae"], "mae"),
                _fmt(row["rmse"], "rmse"),
                _fmt(row["mape"], "mape"),
                _fmt(row["smape"], "smape"),
                _fmt(row["r2"], "r2"),
                _fmt(row["cv_mae"], "cv_mae"),
                _fmt(row["train_s"], "train_s"),
                row["status"].upper(),
            ]
            for j, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignCenter)
                if j == 9:
                    item.setForeground(_status_color(row["status"]))
                    item.setFont(QFont("Arial", 9, QFont.Bold))
                self._metrics_table.setItem(i, j, item)

        if rows:
            best_mape = min(
                (r for r in rows if r["status"] == "ok" and np.isfinite(r["mape"])),
                key=lambda r: r["mape"],
                default=None,
            )
            if best_mape:
                method_label = METHOD_LABELS.get(best_mape["method"], best_mape["method"])
                self._best_label.setText(
                    f"  Найкраща модель за <b>MAPE</b>: <b>{method_label}</b> для <b>{best_mape['ticker']}</b>"
                    f"    MAPE = {_fmt(best_mape['mape'], 'mape')}"
                    f"    SMAPE = {_fmt(best_mape['smape'], 'smape')}"
                )

    def _on_row_selected(self, selected, _):
        indexes = selected.indexes()
        if not indexes:
            return
        row = indexes[0].row()
        ticker_item = self._metrics_table.item(row, 0)
        if not ticker_item:
            return
        ticker = ticker_item.text()
        if ticker in self._sessions:
            self._draw_forecast_chart(self._sessions[ticker])

    def _draw_metrics_chart(self, sessions: Dict[str, object]):
        self._fig_metrics.clear()

        all_rows = []
        for session in sessions.values():
            all_rows.extend([r for r in session.to_summary_rows() if r["status"] == "ok"])
        if not all_rows:
            return

        gs = self._fig_metrics.add_gridspec(2, 1, hspace=0.55)
        labels = [f"{r['ticker']}\n{METHOD_LABELS.get(r['method'], r['method'])}" for r in all_rows]
        colors = [METHOD_COLORS.get(r["method"], "#888") for r in all_rows]

        ax1 = self._fig_metrics.add_subplot(gs[0])
        mape_vals = [r["mape"] if np.isfinite(r["mape"]) else 0 for r in all_rows]
        bars = ax1.bar(range(len(labels)), mape_vals, color=colors, alpha=0.85, width=0.6)
        ax1.set_xticks(range(len(labels)))
        ax1.set_xticklabels(labels, fontsize=7.5, rotation=30, ha="right")
        ax1.set_ylabel("MAPE (%)", fontsize=8)
        ax1.set_title("Mean Absolute Percentage Error по моделях", fontsize=9, fontweight="bold")
        ax1.grid(axis="y", alpha=0.3)
        for bar, val in zip(bars, mape_vals):
            if val > 0:
                ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                         f"{val:.1f}%", ha="center", va="bottom", fontsize=7)

        ax2 = self._fig_metrics.add_subplot(gs[1])
        smape_vals = [r["smape"] if np.isfinite(r["smape"]) else 0 for r in all_rows]
        bars2 = ax2.bar(range(len(labels)), smape_vals, color=colors, alpha=0.85, width=0.6)
        ax2.set_xticks(range(len(labels)))
        ax2.set_xticklabels(labels, fontsize=7.5, rotation=30, ha="right")
        ax2.set_ylabel("SMAPE (%)", fontsize=8)
        ax2.set_title("Symmetric Mean Absolute Percentage Error по моделях", fontsize=9, fontweight="bold")
        ax2.grid(axis="y", alpha=0.3)
        for bar, val in zip(bars2, smape_vals):
            if val > 0:
                ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                         f"{val:.1f}%", ha="center", va="bottom", fontsize=7)

        patches = [mpatches.Patch(color=METHOD_COLORS[m], label=METHOD_LABELS[m]) for m in METHOD_COLORS]
        self._fig_metrics.legend(handles=patches, loc="upper right", fontsize=7.5, framealpha=0.8)
        self._canvas_metrics.draw()

    def _draw_forecast_chart(self, session):
        self._fig_fc.clear()
        ax = self._fig_fc.add_subplot(111)

        ok = [r for r in session.results if r.status == "ok" and not r.forecast.empty]
        if not ok:
            ax.text(0.5, 0.5, "Немає прогнозних даних", ha="center", va="center",
                    transform=ax.transAxes, fontsize=11, color="#888")
            self._canvas_fc.draw()
            return

        for result in ok:
            color = METHOD_COLORS.get(result.method, "#888")
            label = METHOD_LABELS.get(result.method, result.method)
            ax.plot(result.forecast.index, result.forecast.values,
                    label=label, color=color, linewidth=1.8, alpha=0.85)

        if session.consensus_forecast is not None and not session.consensus_forecast.empty:
            ax.plot(session.consensus_forecast.index, session.consensus_forecast.values,
                    label="Консенсус", color="#1F3864", linewidth=2.5, linestyle="--", zorder=10)
            fs = session.forecast_stats
            if fs:
                ci_lo = fs.get("confidence_interval_lower")
                ci_hi = fs.get("confidence_interval_upper")
                if ci_lo is not None and ci_hi is not None:
                    ax.fill_between(
                        session.consensus_forecast.index, ci_lo, ci_hi,
                        alpha=0.12, color="#2E75B6", label="95% довірчий інтервал",
                    )

        ax.set_title(f"Прогнози на 30 днів - {session.ticker}", fontsize=10, fontweight="bold")
        ax.set_xlabel("Дата", fontsize=8)
        ax.set_ylabel("Ціна ($)", fontsize=8)
        ax.legend(fontsize=8, framealpha=0.85)
        ax.grid(True, alpha=0.3)
        ax.tick_params(axis="x", rotation=30, labelsize=7.5)
        self._fig_fc.tight_layout()
        self._canvas_fc.draw()

    def _populate_params(self, sessions: Dict[str, object]):
        for i in reversed(range(self._params_layout.count() - 1)):
            widget = self._params_layout.itemAt(i).widget()
            if widget:
                widget.deleteLater()

        for ticker, session in sessions.items():
            group = QGroupBox(f"  {ticker}")
            group.setStyleSheet("""
                QGroupBox {
                    font-weight: bold;
                    font-size: 12px;
                    color: #1F3864;
                    border: 1.5px solid #adc6e4;
                    border-radius: 6px;
                    margin-top: 10px;
                    padding-top: 10px;
                    background: #f7fafd;
                }
                QGroupBox::title {
                    subcontrol-origin: margin;
                    left: 12px;
                    padding: 0 6px;
                    color: #1F3864;
                }
            """)
            gv = QVBoxLayout(group)
            gv.setSpacing(6)

            for result in session.results:
                color = METHOD_COLORS.get(result.method, "#888")
                label_txt = METHOD_LABELS.get(result.method, result.method)

                row_w = QWidget()
                row_w.setStyleSheet(
                    f"background:{color}22; border-radius:4px; border-left:3px solid {color};"
                )
                row_h = QHBoxLayout(row_w)
                row_h.setContentsMargins(8, 4, 8, 4)

                name_lbl = QLabel(f"<b>{label_txt}</b>")
                name_lbl.setStyleSheet(f"color:{color}; background:transparent; border:none;")
                status_lbl = QLabel(f"[{result.status.upper()}]")
                status_lbl.setStyleSheet(
                    f"color:{_status_color(result.status).name()}; "
                    "background:transparent; border:none; font-size:10px;"
                )
                time_lbl = QLabel(f"{result.training_time_sec:.1f}s")
                time_lbl.setStyleSheet("color:#666; background:transparent; border:none; font-size:10px;")

                row_h.addWidget(name_lbl)
                row_h.addStretch()
                row_h.addWidget(status_lbl)
                row_h.addWidget(time_lbl)
                gv.addWidget(row_w)

                if result.best_params:
                    params_str = "  |  ".join(f"{k}: <b>{v}</b>" for k, v in result.best_params.items())
                    p_lbl = QLabel(params_str)
                    p_lbl.setTextFormat(Qt.RichText)
                    p_lbl.setWordWrap(True)
                    p_lbl.setStyleSheet(
                        "color:#2c3e50; font-size:10px; padding:2px 8px;"
                        "background:transparent; border:none;"
                    )
                    gv.addWidget(p_lbl)

                if result.metrics:
                    m = result.metrics
                    met_str = (
                        f"MAE <b>{_fmt(m.get('mae'), 'mae')}</b>  "
                        f"RMSE <b>{_fmt(m.get('rmse'), 'rmse')}</b>  "
                        f"MAPE <b>{_fmt(m.get('mape'), 'mape')}</b>  "
                        f"SMAPE <b>{_fmt(m.get('smape'), 'smape')}</b>  "
                        f"R² <b>{_fmt(m.get('r2'), 'r2')}</b>"
                    )
                    m_lbl = QLabel(met_str)
                    m_lbl.setTextFormat(Qt.RichText)
                    m_lbl.setStyleSheet(
                        "color:#555; font-size:10px; padding:0 8px 4px 8px;"
                        "background:transparent; border:none;"
                    )
                    gv.addWidget(m_lbl)

                if result.error_msg:
                    err_lbl = QLabel(f"Error: {result.error_msg}")
                    err_lbl.setWordWrap(True)
                    err_lbl.setStyleSheet(
                        "color:#a94442; font-size:10px; padding:0 8px 6px 8px;"
                        "background:transparent; border:none;"
                    )
                    gv.addWidget(err_lbl)

            self._params_layout.insertWidget(self._params_layout.count() - 1, group)
