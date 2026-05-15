

from __future__ import annotations

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHBoxLayout, QPushButton, QTabWidget, QGroupBox, QHeaderView,
    QStackedWidget,
)
from PyQt5.QtCore import Qt

from Views.model_metrics_view import ModelMetricsView
from Views.loading_overlay import LoadingOverlay


class AnalysisView(QWidget):
    def __init__(self):
        super().__init__()
        self._carousel_titles = [
            "Прогнози моделей",
            "Технічні індикатори",
            "Сценарії Monte Carlo",
            "АКФ та ЧАКФ",
        ]
        self._current_analysis_ticker = ""

        main_layout = QVBoxLayout(self)

        title = QLabel("Результати аналізу активів")
        title.setStyleSheet("font-weight: bold; font-size: 16px;")
        main_layout.addWidget(title)

        header_layout = QHBoxLayout()
        header_label = QLabel("Оберіть актив для деталізації:")
        self.asset_selector = QPushButton("Оберіть актив...")
        self.asset_selector.setMinimumWidth(220)
        header_layout.addWidget(header_label)
        header_layout.addWidget(self.asset_selector)
        header_layout.addStretch()
        main_layout.addLayout(header_layout)

        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        self.general_tab = QWidget()
        self._setup_general_tab()
        self.tabs.addTab(self.general_tab, "Загальний аналіз")

        self.forecast_tab = QWidget()
        self._setup_forecast_tab()
        self.tabs.addTab(self.forecast_tab, "Прогнози та сценарії")

        self.metrics_view = ModelMetricsView()
        self.tabs.addTab(self.metrics_view, "Метрики моделей")

        self.portfolio_tab = QWidget()
        self._setup_portfolio_tab()
        self.tabs.addTab(self.portfolio_tab, "Варіанти портфелів")



        self._overlay = LoadingOverlay(self)

    def show_loading(self, title: str = "Підбір гіперпараметрів"):
        self._overlay.show_overlay(title)

    def hide_loading(self):
        self._overlay.hide_overlay()

    def update_loading(self, step: int, total: int, msg: str):
        self._overlay.set_message(msg)
        self._overlay.set_progress(step, total)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._overlay.resize(self.size())

    def _setup_general_tab(self):
        layout = QVBoxLayout(self.general_tab)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Ticker", "Ціна", "Волатильність", "Sharpe", "VaR95", "Прогноз 30д"
        ])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setStyleSheet("""
            QTableWidget { gridline-color:#dce3ec; border:1px solid #c8d0da; border-radius:4px; }
            QHeaderView::section { background:#1F3864; color:white; padding:6px; border:none; font-weight:bold; }
        """)
        layout.addWidget(self.table)

    def _setup_forecast_tab(self):
        layout = QVBoxLayout(self.forecast_tab)

        nav_layout = QHBoxLayout()
        self.prev_slide_btn = QPushButton("◀")
        self.prev_slide_btn.setFixedWidth(44)
        self.next_slide_btn = QPushButton("▶")
        self.next_slide_btn.setFixedWidth(44)
        self.carousel_title = QLabel(self._carousel_titles[0])
        self.carousel_title.setAlignment(Qt.AlignCenter)
        self.carousel_title.setStyleSheet("font-weight: bold; font-size: 15px;")
        nav_layout.addWidget(self.prev_slide_btn)
        nav_layout.addStretch()
        nav_layout.addWidget(self.carousel_title)
        nav_layout.addStretch()
        nav_layout.addWidget(self.next_slide_btn)
        layout.addLayout(nav_layout)

        self.forecast_stack = QStackedWidget()
        layout.addWidget(self.forecast_stack, 1)

        self._setup_forecast_slide()
        self._setup_indicators_slide()
        self._setup_monte_carlo_slide()
        self._setup_correlation_slide()

        self.prev_slide_btn.clicked.connect(lambda: self._change_slide(-1))
        self.next_slide_btn.clicked.connect(lambda: self._change_slide(1))
        self._update_carousel_header()

        self.forecast_table = QTableWidget()
        self.forecast_table.setColumnCount(4)
        self.forecast_table.setHorizontalHeaderLabels([
            "Метод", "Прогноз ціни", "Очікувана зміна (%)", "Прибуток/Збиток"
        ])
        self.forecast_table.hide()
        layout.addWidget(self.forecast_table)

    def _setup_forecast_slide(self):
        slide = QWidget()
        slide_layout = QVBoxLayout(slide)
        self.forecast_figure = Figure(figsize=(12, 7))
        self.forecast_canvas = FigureCanvas(self.forecast_figure)
        slide_layout.addWidget(self.forecast_canvas)
        self.forecast_stack.addWidget(slide)

    def _setup_indicators_slide(self):
        slide = QWidget()
        slide_layout = QVBoxLayout(slide)

        info_label = QLabel("Ключові технічні індикатори для обраного активу")
        info_label.setStyleSheet("font-size: 13px; color: #4f5b66;")
        slide_layout.addWidget(info_label)

        self.indicators_table = QTableWidget()
        self.indicators_table.setColumnCount(2)
        self.indicators_table.setHorizontalHeaderLabels(["Індикатор", "Значення"])
        self.indicators_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.indicators_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.indicators_table.verticalHeader().setVisible(False)
        self.indicators_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.indicators_table.setSelectionMode(QTableWidget.NoSelection)
        slide_layout.addWidget(self.indicators_table)

        self.forecast_stack.addWidget(slide)

    def _setup_monte_carlo_slide(self):
        slide = QWidget()
        slide_layout = QVBoxLayout(slide)

        self.monte_carlo_figure = Figure(figsize=(12, 6))
        self.monte_carlo_canvas = FigureCanvas(self.monte_carlo_figure)
        slide_layout.addWidget(self.monte_carlo_canvas)

        self.monte_carlo_table = QTableWidget()
        self.monte_carlo_table.setColumnCount(4)
        self.monte_carlo_table.setHorizontalHeaderLabels([
            "Сценарій", "Ціна", "Квантиль", "Прибуток/Збиток"
        ])
        self.monte_carlo_table.horizontalHeader().setStretchLastSection(True)
        slide_layout.addWidget(self.monte_carlo_table)

        self.forecast_stack.addWidget(slide)

    def _setup_correlation_slide(self):
        slide = QWidget()
        slide_layout = QVBoxLayout(slide)
        self.correlation_figure = Figure(figsize=(12, 6))
        self.correlation_canvas = FigureCanvas(self.correlation_figure)
        slide_layout.addWidget(self.correlation_canvas)
        self.forecast_stack.addWidget(slide)

    def _change_slide(self, delta: int):
        count = self.forecast_stack.count()
        index = (self.forecast_stack.currentIndex() + delta) % count
        self.forecast_stack.setCurrentIndex(index)
        self._update_carousel_header()

    def _update_carousel_header(self):
        index = self.forecast_stack.currentIndex()
        title = self._carousel_titles[index]
        if self._current_analysis_ticker:
            title = f"{title}: {self._current_analysis_ticker}"
        self.carousel_title.setText(title)

    def _setup_portfolio_tab(self):
        layout = QVBoxLayout(self.portfolio_tab)

        opt_label = QLabel("Оберіть варіант формування портфеля:")
        opt_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(opt_label)

        btns = QHBoxLayout()
        self.stable_btn = QPushButton("Стабільний\n(мінімум ризику)")
        self.optimal_btn = QPushButton("Оптимальний\n(max Sharpe)")
        self.risky_btn = QPushButton("Ризиковий\n(max прибуток)")

        for btn in [self.stable_btn, self.optimal_btn, self.risky_btn]:
            btn.setMinimumHeight(60)
            btn.setStyleSheet("""
                QPushButton { font-size:12px; padding:10px; }
                QPushButton:hover { background-color:#e0e0e0; }
            """)

        btns.addWidget(self.stable_btn)
        btns.addWidget(self.optimal_btn)
        btns.addWidget(self.risky_btn)
        layout.addLayout(btns)

        alloc_label = QLabel("Розподіл активів у портфелі:")
        alloc_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(alloc_label)

        self.allocation_table = QTableWidget()
        self.allocation_table.setColumnCount(2)
        self.allocation_table.setHorizontalHeaderLabels(["Актив", "Вага (%)"])
        self.allocation_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.allocation_table)

        self.portfolio_figure = Figure(figsize=(10, 4))
        self.portfolio_canvas = FigureCanvas(self.portfolio_figure)
        layout.addWidget(self.portfolio_canvas)

        metrics_group = QGroupBox("Метрики обраного портфеля")
        metrics_layout = QVBoxLayout()
        self.metrics_label = QLabel("Оберіть варіант портфеля для перегляду метрик")
        self.metrics_label.setWordWrap(True)
        metrics_layout.addWidget(self.metrics_label)
        metrics_group.setLayout(metrics_layout)
        layout.addWidget(metrics_group)

    def display_forecast_details(self, ticker: str, analysis: dict, current_capital: float = 10000):
        self._current_analysis_ticker = ticker
        self._update_carousel_header()

        current_price = analysis.get("current_price", 0)
        forecasts = analysis.get("forecast", {})
        mc_data = analysis.get("monte_carlo", {})
        indicators = analysis.get("technical_indicators", {})
        corr_diag = analysis.get("correlation_diagnostics", {})

        methods = list(forecasts.keys())
        values = [forecasts[m] for m in methods]
        shares = current_capital / current_price if current_price > 0 else 0

        self._draw_forecast_slide(ticker, current_price, methods, values, shares, current_capital)
        self._fill_indicators_table(indicators)
        self._draw_monte_carlo_slide(current_price, mc_data, shares)
        self._draw_correlation_slide(corr_diag)

    def _draw_forecast_slide(
        self,
        ticker: str,
        current_price: float,
        methods: list,
        values: list,
        shares: float,
        current_capital: float,
    ):
        self.forecast_figure.clear()
        gs = self.forecast_figure.add_gridspec(2, 1, hspace=0.4)

        ax1 = self.forecast_figure.add_subplot(gs[0, 0])
        if methods:
            colors = plt.cm.viridis(np.linspace(0, 1, len(methods)))
            bars = ax1.bar(range(len(methods)), values, color=colors, alpha=0.75)
            ax1.axhline(y=current_price, color="r", linestyle="--", label="Поточна ціна")
            ax1.set_xticks(range(len(methods)))
            ax1.set_xticklabels([m.upper() for m in methods], rotation=20, ha="right")
            ax1.set_ylabel("Прогнозована ціна ($)")
            ax1.set_title(f"Прогнози ціни для {ticker} (30 днів)", fontweight="bold")
            ax1.legend()
            ax1.grid(True, alpha=0.3)
            for bar, val in zip(bars, values):
                ax1.text(bar.get_x() + bar.get_width() / 2.0, bar.get_height(),
                         f"${val:.2f}", ha="center", va="bottom", fontsize=9)
        else:
            ax1.text(0.5, 0.5, "Прогнози ще недоступні", ha="center", va="center",
                     transform=ax1.transAxes, fontsize=12)
            ax1.set_title(f"Прогнози ціни для {ticker} (30 днів)", fontweight="bold")
            ax1.axis("off")

        ax2 = self.forecast_figure.add_subplot(gs[1, 0])
        profits = [(val - current_price) * shares for val in values]
        if methods:
            colors_profit = ["#2e7d32" if p > 0 else "#c62828" for p in profits]
            bars = ax2.barh(range(len(methods)), profits, color=colors_profit, alpha=0.75)
            ax2.set_yticks(range(len(methods)))
            ax2.set_yticklabels([m.upper() for m in methods])
            ax2.set_xlabel("Прибуток/Збиток ($)")
            ax2.set_title(f"Очікуваний P/L (капітал: ${current_capital:.0f})", fontweight="bold")
            ax2.axvline(x=0, color="k", linewidth=0.8)
            ax2.grid(True, alpha=0.3, axis="x")
            for bar, profit in zip(bars, profits):
                ax2.text(
                    bar.get_width(),
                    bar.get_y() + bar.get_height() / 2.0,
                    f" ${profit:,.0f}",
                    ha="left" if profit > 0 else "right",
                    va="center",
                    fontsize=9,
                )
        else:
            ax2.text(0.5, 0.5, "P/L буде доступний після прогнозування", ha="center", va="center",
                     transform=ax2.transAxes, fontsize=12)
            ax2.set_title(f"Очікуваний P/L (капітал: ${current_capital:.0f})", fontweight="bold")
            ax2.axis("off")

        self.forecast_canvas.draw()

    def _fill_indicators_table(self, indicators: dict):
        indicator_items = [
            ("RSI", indicators.get("RSI")),
            ("MACD", indicators.get("MACD")),
            ("Signal Line", indicators.get("Signal_Line")),
            ("SMA 20", indicators.get("SMA_20")),
            ("SMA 50", indicators.get("SMA_50")),
            ("EMA 20", indicators.get("EMA_20")),
            ("Bollinger Upper", indicators.get("BB_Upper")),
            ("Bollinger Lower", indicators.get("BB_Lower")),
        ]
        self.indicators_table.setRowCount(len(indicator_items))
        for row, (name, value) in enumerate(indicator_items):
            self.indicators_table.setItem(row, 0, QTableWidgetItem(name))
            if value is None or (isinstance(value, float) and np.isnan(value)):
                display_value = "n/a"
            else:
                display_value = f"{float(value):.4f}"
            self.indicators_table.setItem(row, 1, QTableWidgetItem(display_value))

    def _draw_monte_carlo_slide(self, current_price: float, mc_data: dict, shares: float):
        self.monte_carlo_figure.clear()
        ax = self.monte_carlo_figure.add_subplot(111)

        mc_mean = mc_data.get("mean_final_price", current_price)
        mc_5 = mc_data.get("percentile_5", current_price * 0.9)
        mc_95 = mc_data.get("percentile_95", current_price * 1.1)
        scenarios = ["Песимістичний\n(5%)", "Очікуваний\n(50%)", "Оптимістичний\n(95%)"]
        mc_values = [mc_5, mc_mean, mc_95]
        colors = ["#d32f2f", "#ffa726", "#66bb6a"]
        bars = ax.bar(scenarios, mc_values, color=colors, alpha=0.75)
        ax.axhline(y=current_price, color="#1565c0", linestyle="--", label="Поточна ціна")
        ax.set_ylabel("Ціна ($)")
        ax.set_title("Сценарії Monte Carlo", fontweight="bold")
        ax.legend()
        ax.grid(True, alpha=0.3)
        for bar, val in zip(bars, mc_values):
            change = ((val - current_price) / current_price) * 100 if current_price else 0
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                bar.get_height(),
                f"${val:.2f}\n({change:+.1f}%)",
                ha="center",
                va="bottom",
                fontsize=9,
            )
        self.monte_carlo_canvas.draw()

        mc_scenarios = [
            ("Песимістичний (5%)", mc_5, 0.05),
            ("Очікуваний (середній)", mc_mean, 0.50),
            ("Оптимістичний (95%)", mc_95, 0.95),
        ]
        self.monte_carlo_table.setRowCount(len(mc_scenarios))
        for i, (name, price, prob) in enumerate(mc_scenarios):
            profit = (price - current_price) * shares
            self.monte_carlo_table.setItem(i, 0, QTableWidgetItem(name))
            self.monte_carlo_table.setItem(i, 1, QTableWidgetItem(f"${price:.2f}"))
            self.monte_carlo_table.setItem(i, 2, QTableWidgetItem(f"{prob * 100:.0f}%"))
            profit_item = QTableWidgetItem(f"${profit:,.2f}")
            profit_item.setForeground(Qt.green if profit > 0 else Qt.red)
            self.monte_carlo_table.setItem(i, 3, profit_item)

    def _draw_correlation_slide(self, corr_diag: dict):
        self.correlation_figure.clear()
        gs = self.correlation_figure.add_gridspec(2, 1, hspace=0.4)
        lags = corr_diag.get("lags", [0])

        ax1 = self.correlation_figure.add_subplot(gs[0, 0])
        acf_values = corr_diag.get("acf", [1.0])
        ax1.axhline(0, color="black", linewidth=0.8)
        ax1.vlines(lags, [0], acf_values, color="#1f77b4", linewidth=2)
        ax1.scatter(lags, acf_values, color="#1f77b4", s=32)
        ax1.set_title("АКФ денних дохідностей", fontweight="bold")
        ax1.set_xlabel("Лаг")
        ax1.set_ylabel("ACF")
        ax1.grid(True, alpha=0.3)

        ax2 = self.correlation_figure.add_subplot(gs[1, 0])
        pacf_values = corr_diag.get("pacf", [1.0])
        ax2.axhline(0, color="black", linewidth=0.8)
        ax2.vlines(lags, [0], pacf_values, color="#ff7f0e", linewidth=2)
        ax2.scatter(lags, pacf_values, color="#ff7f0e", s=32)
        ax2.set_title("ЧАКФ денних дохідностей", fontweight="bold")
        ax2.set_xlabel("Лаг")
        ax2.set_ylabel("PACF")
        ax2.grid(True, alpha=0.3)

        self.correlation_canvas.draw()

    def display_portfolio_allocation(self, alloc: dict, portfolio_type: str, metrics: dict = None):
        at = self.allocation_table
        at.setRowCount(len(alloc))
        for i, (ticker, weight) in enumerate(alloc.items()):
            at.setItem(i, 0, QTableWidgetItem(ticker))
            at.setItem(i, 1, QTableWidgetItem(f"{weight * 100:.2f}%"))

        self.portfolio_figure.clear()
        ax = self.portfolio_figure.add_subplot(111)
        labels = list(alloc.keys())
        sizes = [alloc[key] * 100 for key in labels]
        colors = plt.cm.Set3(np.linspace(0, 1, len(labels)))
        _, _, autotexts = ax.pie(
            sizes,
            labels=labels,
            colors=colors,
            autopct="%1.1f%%",
            startangle=90,
        )
        for item in autotexts:
            item.set_color("white")
            item.set_fontweight("bold")
        ax.set_title(f"Розподіл активів: {portfolio_type}", fontweight="bold", pad=20)
        self.portfolio_canvas.draw()
