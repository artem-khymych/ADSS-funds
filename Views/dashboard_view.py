from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QLabel, QTableWidget,
                             QTableWidgetItem, QHBoxLayout, QPushButton,
                             QGroupBox, QGridLayout, QHeaderView, QMessageBox,
                             QTabWidget, QComboBox)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import numpy as np
import pandas as pd
import yfinance as yf


class DashboardView(QWidget):
    load_portfolio_signal = pyqtSignal(str)
    delete_portfolio_signal = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.sp500_data = None
        self.setup_ui()
        self._load_sp500_data()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)

        title = QLabel(" Головна панель ")
        title.setStyleSheet("""
            font-weight: bold; 
            font-size: 20px;
            color: #2c3e50;
            padding: 10px;
        """)
        main_layout.addWidget(title)

        stats_group = self._create_stats_group()
        main_layout.addWidget(stats_group)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 2px solid #bdc3c7;
                border-radius: 5px;
            }
            QTabBar::tab {
                background-color: #ecf0f1;
                color: #2c3e50;
                padding: 8px 16px;
                margin-right: 2px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background-color: #3498db;
                color: white;
            }
            QTabBar::tab:hover {
                background-color: #5dade2;
            }
        """)

        portfolios_tab = self._create_portfolios_tab()
        self.tabs.addTab(portfolios_tab, "   Список портфелів    ")

        charts_tab = self._create_charts_tab()
        self.tabs.addTab(charts_tab, "   Аналітика та графіки   ")

        main_layout.addWidget(self.tabs)

        buttons_layout = self._create_buttons_layout()
        main_layout.addLayout(buttons_layout)

    def _create_stats_group(self) -> QGroupBox:
        group = QGroupBox(" Загальна статистика ")
        group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 14px;
                border: 2px solid #bdc3c7;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)

        layout = QGridLayout()

        self.total_portfolios_label = QLabel("0")
        self.total_value_label = QLabel("$0.00")
        self.total_profit_label = QLabel("$0.00")
        self.best_performer_label = QLabel("-")

        for label in [self.total_portfolios_label, self.total_value_label,
                      self.total_profit_label, self.best_performer_label]:
            label.setStyleSheet("font-size: 18px; font-weight: bold; color: #2980b9;")

        # Додаємо до сітки
        layout.addWidget(QLabel("Портфелів:"), 0, 0)
        layout.addWidget(self.total_portfolios_label, 0, 1)

        layout.addWidget(QLabel("Загальна вартість:"), 0, 2)
        layout.addWidget(self.total_value_label, 0, 3)

        layout.addWidget(QLabel("Прибуток/Збиток:"), 1, 0)
        layout.addWidget(self.total_profit_label, 1, 1)

        layout.addWidget(QLabel("Найкращий:"), 1, 2)
        layout.addWidget(self.best_performer_label, 1, 3)

        group.setLayout(layout)
        return group

    def _create_portfolios_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        self.recent_table = QTableWidget()
        self.recent_table.setColumnCount(5)
        self.recent_table.setHorizontalHeaderLabels([
            "Назва", "Вартість", "Дохідність", "Активів", "Дії"
        ])

        self.recent_table.horizontalHeader().setStretchLastSection(False)
        self.recent_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.recent_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.recent_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.recent_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.recent_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Fixed)
        self.recent_table.setColumnWidth(4, 200)

        self.recent_table.setStyleSheet("""
            QTableWidget {
                gridline-color: #bdc3c7;
                border: 1px solid #bdc3c7;
                border-radius: 3px;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QHeaderView::section {
                background-color: #34495e;
                color: white;
                padding: 8px;
                border: none;
                font-weight: bold;
            }
        """)

        self.recent_table.setAlternatingRowColors(True)
        self.recent_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.recent_table.setEditTriggers(QTableWidget.NoEditTriggers)

        layout.addWidget(self.recent_table)
        return widget

    def _create_charts_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        controls_layout = QHBoxLayout()

        controls_layout.addWidget(QLabel("Період:"))
        self.period_combo = QComboBox()
        self.period_combo.addItems(["1 тиждень", "1 місяць", "6 місяців", "1 рік", "2 роки"])
        self.period_combo.setCurrentText("1 тиждень")
        self.period_combo.currentTextChanged.connect(self._on_period_changed)
        controls_layout.addWidget(self.period_combo)

        controls_layout.addStretch()

        self.update_charts_btn = QPushButton("Оновити графіки")
        self.update_charts_btn.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                font-weight: bold;
                padding: 8px 16px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #229954;
            }
        """)
        self.update_charts_btn.clicked.connect(self._update_all_charts)
        controls_layout.addWidget(self.update_charts_btn)

        layout.addLayout(controls_layout)

        self.portfolio_stats_table = QTableWidget()
        self.portfolio_stats_table.setColumnCount(5)
        self.portfolio_stats_table.setHorizontalHeaderLabels([
            "Портфель", "Дата створення", "Дохідність", "Волатильність", "Sharpe Ratio"
        ])
        self.portfolio_stats_table.horizontalHeader().setStretchLastSection(True)
        self.portfolio_stats_table.setMaximumHeight(150)
        self.portfolio_stats_table.setStyleSheet("""
            QTableWidget {
                gridline-color: #bdc3c7;
                border: 1px solid #bdc3c7;
                border-radius: 3px;
            }
            QHeaderView::section {
                background-color: #34495e;
                color: white;
                padding: 5px;
                border: none;
                font-weight: bold;
                font-size: 10px;
            }
        """)
        #layout.addWidget(self.portfolio_stats_table)

        self.fig1 = Figure(figsize=(12, 5))
        self.canvas1 = FigureCanvas(self.fig1)
        layout.addWidget(self.canvas1)

        self.fig2 = Figure(figsize=(12, 5))
        self.canvas2 = FigureCanvas(self.fig2)
        layout.addWidget(self.canvas2)

        return widget

    def _create_buttons_layout(self) -> QHBoxLayout:
        layout = QHBoxLayout()

        self.refresh_btn = QPushButton("Оновити дані")
        self.refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                font-weight: bold;
                padding: 10px 20px;
                border-radius: 5px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
        """)

        layout.addWidget(self.refresh_btn)
        layout.addStretch()

        return layout

    def _load_sp500_data(self):
        try:
            sp500 = yf.Ticker("^GSPC")
            self.sp500_data = sp500.history(period="2y")
            if not self.sp500_data.empty:
                self.sp500_data['Returns'] = self.sp500_data['Close'].pct_change()
                self.sp500_data['Cumulative'] = (1 + self.sp500_data['Returns']).cumprod()
        except Exception as e:
            print(f"Error loading S&P 500 data: {e}")
            self.sp500_data = None

    def _get_period_days(self, period_text: str) -> int:
        mapping = {
            "1 тиждень": 7,
            "1 місяць": 30,
            "6 місяців": 180,
            "1 рік": 365,
            "2 роки": 730,
        }
        return mapping.get(period_text, 7)

    def _on_period_changed(self):
        pass

    def _update_all_charts(self):
        if hasattr(self, '_current_portfolios'):
            self.update_charts(self._current_portfolios)

    def _normalize_timestamp(self, cutoff_date, index):
        if index.tz is not None:
            if cutoff_date.tz is None:
                return cutoff_date.tz_localize('UTC').tz_convert(index.tz)
            else:
                return cutoff_date.tz_convert(index.tz)
        else:
            if cutoff_date.tz is not None:
                return cutoff_date.tz_localize(None)
            else:
                return cutoff_date

    def update_statistics(self, portfolios: list):
        if not portfolios:
            self.total_portfolios_label.setText("0")
            self.total_value_label.setText("$0.00")
            self.total_profit_label.setText("$0.00")
            self.best_performer_label.setText("-")
            return

        total_value = sum(p.get_total_value() for p in portfolios)
        total_profit = sum(p.get_total_profit_loss() for p in portfolios)

        best = max(portfolios, key=lambda p: p.get_total_profit_loss_percent())

        self.total_portfolios_label.setText(str(len(portfolios)))
        self.total_value_label.setText(f"${total_value:,.2f}")

        profit_color = "#27ae60" if total_profit >= 0 else "#e74c3c"
        self.total_profit_label.setText(f"${total_profit:,.2f}")
        self.total_profit_label.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {profit_color};")

        best_text = f"{best.name} ({best.get_total_profit_loss_percent():+.2f}%)"
        self.best_performer_label.setText(best_text)

    def update_portfolios_table(self, portfolios: list):
        self.recent_table.setRowCount(len(portfolios))

        for i, portfolio in enumerate(portfolios):
            name_item = QTableWidgetItem(portfolio.name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
            self.recent_table.setItem(i, 0, name_item)

            value = portfolio.get_total_value()
            value_item = QTableWidgetItem(f"${value:,.2f}")
            value_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            value_item.setFlags(value_item.flags() & ~Qt.ItemIsEditable)
            self.recent_table.setItem(i, 1, value_item)

            profit_pct = portfolio.get_total_profit_loss_percent()
            profit_item = QTableWidgetItem(f"{profit_pct:+.2f}%")
            profit_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            profit_item.setFlags(profit_item.flags() & ~Qt.ItemIsEditable)

            if profit_pct > 0:
                profit_item.setForeground(QColor("#27ae60"))
            elif profit_pct < 0:
                profit_item.setForeground(QColor("#e74c3c"))

            self.recent_table.setItem(i, 2, profit_item)

            assets_item = QTableWidgetItem(str(len(portfolio.assets)))
            assets_item.setTextAlignment(Qt.AlignCenter)
            assets_item.setFlags(assets_item.flags() & ~Qt.ItemIsEditable)
            self.recent_table.setItem(i, 3, assets_item)

            actions_widget = self._create_action_buttons(portfolio.name)
            self.recent_table.setCellWidget(i, 4, actions_widget)

    def update_charts(self, portfolios: list):
        self._current_portfolios = portfolios

        if not portfolios:
            self._clear_charts()
            self._clear_stats_table()
            return

        period_days = self._get_period_days(self.period_combo.currentText())

        self._update_portfolio_stats_table(portfolios)

        self._plot_portfolios_comparison(portfolios, period_days)

        self._plot_sp500_comparison(portfolios, period_days)

    def _plot_portfolios_comparison(self, portfolios: list, days: int):
        self.fig1.clear()
        ax = self.fig1.add_subplot(111)

        cutoff_date = (
                pd.Timestamp.today()
                .normalize()
                - pd.Timedelta(days=days)
        )

        global_start = None
        global_end = None

        for portfolio in portfolios:
            try:
                returns_df = portfolio.get_portfolio_returns()
                if returns_df.empty:
                    continue

                returns_df = self._to_date_index(returns_df)

                created_date = pd.Timestamp(portfolio.created_date).normalize()
                start_date = max(cutoff_date, created_date)

                returns_df = returns_df.loc[returns_df.index >= start_date]
                if returns_df.empty:
                    continue

                weights = np.array(list(portfolio.get_asset_allocation().values()))
                portfolio_returns = (returns_df * weights).sum(axis=1)

                portfolio_value = (1 + portfolio_returns).cumprod()

                ax.plot(
                    portfolio_value.index,
                    portfolio_value.values,
                    label=portfolio.name,
                    linewidth=2
                )

                global_start = start_date if global_start is None else min(global_start, start_date)
                global_end = portfolio_value.index.max()

            except Exception as e:
                print(f"Error plotting {portfolio.name}: {e}")

        if global_start and global_end:
            ax.set_xlim(global_start, global_end)

        ax.set_title("Вартість портфелів за період", fontsize=14, fontweight="bold")
        ax.set_xlabel("Дата")
        ax.set_ylabel("Відносна вартість")
        ax.legend()
        ax.grid(True, alpha=0.3)

        ax.text(
            0.02, 0.98,
            f"Період: {self.period_combo.currentText()}",
            transform=ax.transAxes,
            va="top",
            fontsize=9,
            bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.3)
        )

        self.fig1.tight_layout()
        self.canvas1.draw()

    def _plot_sp500_comparison(self, portfolios: list, days: int):
        self.fig2.clear()
        ax = self.fig2.add_subplot(111)

        if self.sp500_data is None or self.sp500_data.empty:
            ax.text(0.5, 0.5, "Немає даних S&P 500", ha="center", va="center")
            self.canvas2.draw()
            return

        cutoff_date = (
                pd.Timestamp.today()
                .normalize()
                - pd.Timedelta(days=days)
        )

        sp500 = self._to_date_index(self.sp500_data)

        sp500 = sp500.loc[sp500.index >= cutoff_date]

        sp500_value = sp500["Cumulative"]

        ax.plot(
            sp500_value.index,
            sp500_value.values,
            label="S&P 500",
            linestyle="--",
            linewidth=2
        )

        for portfolio in portfolios:
            try:
                returns_df = portfolio.get_portfolio_returns()
                if returns_df.empty:
                    continue

                returns_df = self._to_date_index(returns_df)

                created = pd.Timestamp(portfolio.created_date).normalize()
                start = max(cutoff_date, created)

                returns_df = returns_df.loc[returns_df.index >= start]
                if returns_df.empty:
                    continue

                weights = np.array(list(portfolio.get_asset_allocation().values()))
                portfolio_returns = (returns_df * weights).sum(axis=1)
                portfolio_value = (1 + portfolio_returns).cumprod()

                ax.plot(
                    portfolio_value.index,
                    portfolio_value.values,
                    label=portfolio.name,
                    linewidth=2
                )

            except Exception as e:
                print(f"Error plotting {portfolio.name}: {e}")

        ax.set_xlim(cutoff_date, sp500_value.index.max())

        ax.set_title("Портфелі vs S&P 500", fontsize=14, fontweight="bold")
        ax.set_xlabel("Дата")
        ax.set_ylabel("Відносна вартість")
        ax.legend()
        ax.grid(True, alpha=0.3)

        ax.text(
            0.02, 0.98,
            f"Період: {self.period_combo.currentText()}",
            transform=ax.transAxes,
            va="top",
            fontsize=9,
            bbox=dict(boxstyle="round", facecolor="lightblue", alpha=0.3)
        )

        self.fig2.tight_layout()
        self.canvas2.draw()

    def _to_date_index(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df.index = pd.to_datetime(df.index)

        if df.index.tz is not None:
            df.index = df.index.tz_convert(None)

        df.index = df.index.normalize()
        return df

    def _clear_charts(self):
        self.fig1.clear()
        self.fig2.clear()

        ax1 = self.fig1.add_subplot(111)
        ax1.text(0.5, 0.5, 'Немає даних для відображення',
                 ha='center', va='center', fontsize=12)

        ax2 = self.fig2.add_subplot(111)
        ax2.text(0.5, 0.5, 'Немає даних для відображення',
                 ha='center', va='center', fontsize=12)

        self.canvas1.draw()
        self.canvas2.draw()

    def _clear_stats_table(self):
        self.portfolio_stats_table.setRowCount(0)

    def _update_portfolio_stats_table(self, portfolios: list):
        self.portfolio_stats_table.setRowCount(len(portfolios))

        for i, portfolio in enumerate(portfolios):
            name_item = QTableWidgetItem(portfolio.name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
            self.portfolio_stats_table.setItem(i, 0, name_item)

            created_date = portfolio.created_date.strftime('%Y-%m-%d')
            date_item = QTableWidgetItem(created_date)
            date_item.setFlags(date_item.flags() & ~Qt.ItemIsEditable)
            date_item.setTextAlignment(Qt.AlignCenter)
            self.portfolio_stats_table.setItem(i, 1, date_item)

            try:
                returns_df = portfolio.get_portfolio_returns()
                if not returns_df.empty:
                    portfolio_created = pd.Timestamp(portfolio.created_date)
                    portfolio_created_normalized = self._normalize_timestamp(
                        portfolio_created, returns_df.index
                    )

                    returns_since_creation = returns_df[
                        returns_df.index >= portfolio_created_normalized
                        ]

                    if not returns_since_creation.empty:
                        weights = np.array(list(portfolio.get_asset_allocation().values()))
                        portfolio_returns = (returns_since_creation * weights).sum(axis=1)
                        cumulative_return = ((1 + portfolio_returns).prod() - 1) * 100

                        return_item = QTableWidgetItem(f"{cumulative_return:+.2f}%")
                        return_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                        return_item.setFlags(return_item.flags() & ~Qt.ItemIsEditable)

                        if cumulative_return > 0:
                            return_item.setForeground(QColor("#27ae60"))
                        elif cumulative_return < 0:
                            return_item.setForeground(QColor("#e74c3c"))

                        self.portfolio_stats_table.setItem(i, 2, return_item)
                    else:
                        return_item = QTableWidgetItem("N/A")
                        return_item.setTextAlignment(Qt.AlignCenter)
                        return_item.setFlags(return_item.flags() & ~Qt.ItemIsEditable)
                        self.portfolio_stats_table.setItem(i, 2, return_item)
                else:
                    return_item = QTableWidgetItem("N/A")
                    return_item.setTextAlignment(Qt.AlignCenter)
                    return_item.setFlags(return_item.flags() & ~Qt.ItemIsEditable)
                    self.portfolio_stats_table.setItem(i, 2, return_item)
            except Exception as e:
                print(f"Error calculating returns for {portfolio.name}: {e}")
                return_item = QTableWidgetItem("Error")
                return_item.setTextAlignment(Qt.AlignCenter)
                return_item.setFlags(return_item.flags() & ~Qt.ItemIsEditable)
                self.portfolio_stats_table.setItem(i, 2, return_item)

            try:
                volatility = portfolio.calculate_portfolio_risk() * 100
                vol_item = QTableWidgetItem(f"{volatility:.2f}%")
                vol_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                vol_item.setFlags(vol_item.flags() & ~Qt.ItemIsEditable)
                self.portfolio_stats_table.setItem(i, 3, vol_item)
            except:
                vol_item = QTableWidgetItem("N/A")
                vol_item.setTextAlignment(Qt.AlignCenter)
                vol_item.setFlags(vol_item.flags() & ~Qt.ItemIsEditable)
                self.portfolio_stats_table.setItem(i, 3, vol_item)

            try:
                sharpe = portfolio.calculate_portfolio_sharpe()
                sharpe_item = QTableWidgetItem(f"{sharpe:.3f}")
                sharpe_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                sharpe_item.setFlags(sharpe_item.flags() & ~Qt.ItemIsEditable)
                self.portfolio_stats_table.setItem(i, 4, sharpe_item)
            except:
                sharpe_item = QTableWidgetItem("N/A")
                sharpe_item.setTextAlignment(Qt.AlignCenter)
                sharpe_item.setFlags(sharpe_item.flags() & ~Qt.ItemIsEditable)
                self.portfolio_stats_table.setItem(i, 4, sharpe_item)

    def _create_action_buttons(self, portfolio_name: str) -> QWidget:
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(5, 2, 5, 2)
        layout.setSpacing(5)

        load_btn = QPushButton(" Відкрити ")
        load_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                font-weight: bold;
                padding: 5px 10px;
                border-radius: 3px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
        """)
        load_btn.clicked.connect(lambda: self.load_portfolio_signal.emit(portfolio_name))

        delete_btn = QPushButton(" Видалити ")
        delete_btn.setStyleSheet("""
            QPushButton {
                background-color: #e74c3c;
                color: white;
                font-weight: bold;
                padding: 5px 10px;
                border-radius: 3px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #c0392b;
            }
        """)
        delete_btn.clicked.connect(lambda: self._confirm_delete(portfolio_name))

        layout.addWidget(load_btn)
        layout.addWidget(delete_btn)

        return widget

    def _confirm_delete(self, portfolio_name: str):
        reply = QMessageBox.question(
            self,
            "Підтвердження видалення",
            f"Ви впевнені, що хочете видалити портфель '{portfolio_name}'?\n\n"
            "Ця дія незворотня!",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.delete_portfolio_signal.emit(portfolio_name)

    def clear_table(self):
        """Очищення таблиці"""
        self.recent_table.setRowCount(0)