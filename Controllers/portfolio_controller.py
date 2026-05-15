
from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

import numpy as np
from PyQt5.QtWidgets import QMessageBox, QMenu, QDialog
from PyQt5.QtCore import Qt, QThread, QObject, pyqtSignal

from Model.asset import Asset
from Model.decision_support_system import DecisionSupportSystem
from Model.portfolio import Portfolio
from DB.portfolio_storage_db import PortfolioStorageDB
from Model.forecast_model_tuned import ForecastModelTuned, TuningSession
from Views.main_view import MainView
from Views.method_selection_dialog import MethodSelectionDialog


# ─── Worker ───────────────────────────────────────────────────────────────────

class _TuningWorker(QObject):
    progress = pyqtSignal(int, int, str)
    finished = pyqtSignal(dict)   # {ticker: TuningSession}
    error    = pyqtSignal(str)

    def __init__(self, tickers: List[str], analyses: Dict[str, dict], methods: List[str]):
        super().__init__()
        self._tickers  = tickers
        self._analyses = analyses
        self._methods  = methods

    def run(self):
        try:
            import pandas as pd
            sessions: Dict[str, TuningSession] = {}

            total = len(self._tickers)
            for idx, ticker in enumerate(self._tickers):
                analysis = self._analyses.get(ticker, {})
                if "error" in analysis:
                    continue

                # Відновлюємо pd.Series Close з аналізу
                asset = Asset(ticker=ticker, quantity=1)
                asset.load_data("1y")
                if asset.data.empty:
                    continue
                close = asset.data["Close"].dropna()

                def _progress(step, tot, msg, _idx=idx, _total=total):
                    overall_step = _idx * len(self._methods) + step
                    overall_tot  = _total * len(self._methods)
                    self.progress.emit(overall_step, overall_tot, msg)

                tuner   = ForecastModelTuned(progress_callback=_progress)
                session = tuner.tune_and_forecast(ticker, close, periods=30, methods=self._methods)
                sessions[ticker] = session

            self.finished.emit(sessions)
        except Exception as e:
            self.error.emit(str(e))



class PortfolioController:
    def __init__(self, model: DecisionSupportSystem, view: MainView):
        self.model   = model
        self.view    = view
        self.storage = PortfolioStorageDB()

        self.current_portfolio:  Optional[Portfolio]          = None
        self.current_analyses:   Dict[str, dict]              = {}
        self._tuning_sessions:   Dict[str, TuningSession]     = {}
        self._selected_allocation: Optional[Dict[str, float]] = None
        self._selected_strategy:   Optional[str]              = None
        self._portfolio_quality_reports: Dict[str, Dict]      = {}
        self._thread: Optional[QThread] = None
        self._worker: Optional[_TuningWorker] = None
        self._selected_methods: List[str] = list(ForecastModelTuned.AVAILABLE_METHODS)

        self._connect_signals()
        self._load_existing_portfolios()


    def _connect_signals(self):
        v = self.view
        v.create_portfolio.analyze_btn.clicked.connect(self.on_analyze_assets)
        v.analysis_view.stable_btn.clicked.connect(self.on_choose_stable)
        v.analysis_view.optimal_btn.clicked.connect(self.on_choose_optimal)
        v.analysis_view.risky_btn.clicked.connect(self.on_choose_risky)
        v.create_portfolio.create_btn.clicked.connect(self.on_create_portfolio_after_analysis)
        v.analysis_view.asset_selector.clicked.connect(self.on_select_asset_for_forecast)
        v.dashboard.refresh_btn.clicked.connect(self._on_refresh_dashboard)
        v.dashboard.update_charts_btn.clicked.connect(self._on_refresh_dashboard)
        v.dashboard.load_portfolio_signal.connect(self.on_load_portfolio)
        v.dashboard.delete_portfolio_signal.connect(self.on_delete_portfolio)

    def _on_refresh_dashboard(self):
        self._update_dashboard()
        self.view.statusBar().showMessage("Dashboard оновлено", 2000)

    def on_load_portfolio(self, name: str):
        p = self.load_portfolio(name)
        if p:
            self.current_portfolio = p
            QMessageBox.information(
                self.view, "Портфель завантажено",
                f"'{name}' успішно завантажено.\nАктивів: {len(p.assets)}\n"
                f"Вартість: ${p.get_total_value():,.2f}",
            )

    def on_delete_portfolio(self, name: str):
        if self.delete_portfolio(name):
            QMessageBox.information(self.view, "Видалено",
                                    f"Портфель '{name}' видалено")
        else:
            QMessageBox.warning(self.view, "Помилка",
                                f"Не вдалося видалити '{name}'")


    def _load_existing_portfolios(self):
        try:
            existing = {p.name for p in self.model.portfolios}
            for info in self.storage.list_portfolios():
                if info["name"] not in existing:
                    p = self.storage.load_portfolio(info["name"])
                    if p:
                        self.model.portfolios.append(p)
                        existing.add(p.name)
            self._update_dashboard()
            self.view.statusBar().showMessage(
                f"Завантажено {len(self.model.portfolios)} портфелів з БД", 3000
            )
        except Exception as e:
            print(f"[PortfolioController] load error: {e}")


    def on_analyze_assets(self):
        self._selected_allocation = None
        self._selected_strategy   = None

        tickers = [t for t, cb in self.view.create_portfolio.assets_checks.items()
                   if cb.isChecked()]
        if not tickers:
            QMessageBox.warning(self.view, "Помилка", "Оберіть принаймні один актив")
            return

        methods_dialog = MethodSelectionDialog(self._selected_methods, self.view)
        if methods_dialog.exec_() != QDialog.Accepted:
            return
        self._selected_methods = methods_dialog.selected_methods()

        portfolio_name = self.view.create_portfolio.portfolio_name_input.text().strip()
        if not portfolio_name:
            QMessageBox.warning(self.view, "Помилка",
                                "Введіть назву портфеля перед аналізом")
            return

        self.view.statusBar().showMessage("Аналіз активів…")
        table = self.view.analysis_view.table
        table.setRowCount(len(tickers))
        self.current_analyses = {}

        for i, t in enumerate(tickers):
            try:
                a = self.model.analyze_asset_enhanced(t, period="1y")
                self.current_analyses[t] = a
                table.setItem(i, 0, self._item(a.get("ticker", t)))
                table.setItem(i, 1, self._item(f"${a.get('current_price', 0):.2f}"))
                table.setItem(i, 2, self._item(f"{a.get('volatility', 0):.4f}"))
                table.setItem(i, 3, self._item(f"{a.get('sharpe_ratio', 0):.4f}"))
                table.setItem(i, 4, self._item(f"{a.get('var_95', 0):.4f}"))
                """                
                fs = a.get("forecast_statistics", {})
                c  = fs.get("consensus", 0)
                cp = a.get("current_price", 0)
                if c > 0 and cp > 0:
                    table.setItem(i, 5, self._item(f"${c:.2f} ({(c-cp)/cp*100:+.1f}%)"))
                else:
                    table.setItem(i, 5, self._item("n/a"))
                """
            except Exception as e:
                QMessageBox.warning(self.view, "Помилка",
                                    f"Не вдалося проаналізувати {t}: {e}")

        p = Portfolio(portfolio_name or f"Temp_{datetime.now().strftime('%H%M%S')}")
        for t in tickers:
            asset = Asset(ticker=t, quantity=1.0)
            asset.load_data("1y")
            p.add_asset(asset)
        self.current_portfolio = p

        self.view.analysis_view.show_loading("Підбір гіперпараметрів моделей")
        total_steps = len(tickers) * len(self._selected_methods)
        methods_hint = ", ".join(m.upper() for m in self._selected_methods)
        self.view.analysis_view.update_loading(0, total_steps, f"Запуск: {methods_hint}")
        self.view.tabs.setCurrentWidget(self.view.analysis_view)

        self._thread = QThread()
        self._worker = _TuningWorker(tickers, self.current_analyses, self._selected_methods)
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_tuning_progress)
        self._worker.finished.connect(self._on_tuning_done)
        self._worker.error.connect(self._on_tuning_error)
        self._worker.finished.connect(self._thread.quit)
        self._worker.error.connect(self._thread.quit)

        self._thread.start()

    def _on_tuning_progress(self, step: int, total: int, msg: str):
        self.view.analysis_view.update_loading(step, total, msg)
        self.view.statusBar().showMessage(msg)

    def _on_tuning_done(self, sessions: Dict[str, TuningSession]):
        self.view.analysis_view.hide_loading()
        self._tuning_sessions = sessions

        self.view.analysis_view.metrics_view.update_sessions(sessions)
       
        for ticker, session in sessions.items():
            try:
                if ticker in self.current_analyses:
                    fs = session.forecast_stats
                    self.current_analyses[ticker]["forecast_statistics"] = fs
                    fc_dict = {}
                    for r in session.results:
                        if r.status == "ok" and not r.forecast.empty:
                            fc_dict[f"{r.method}_30d"] = float(r.forecast.iloc[-1])
                    self.current_analyses[ticker]["forecast"] = fc_dict
                    self.storage.save_forecast_results(ticker, self.current_analyses[ticker])


            except Exception as e:
                print(f"[Tuning] forecast save error {ticker}: {e}")
        
        for t, session in sessions.items():
            try:
                table = self.view.analysis_view.table
                a = self.current_analyses[t]  
                i = list(self.current_analyses.keys()).index(t)
                fs = a.get("forecast_statistics", {})
                c  = fs.get("consensus", 0)
                cp = a.get("current_price", 0)
                if c > 0 and cp > 0:
                    table.setItem(i, 5, self._item(f"${c:.2f} ({(c-cp)/cp*100:+.1f}%)"))
                else:
                    table.setItem(i, 5, self._item("n/a"))
                    
            except Exception as e:
                QMessageBox.warning(self.view, "Помилка",
                                    f"Не вдалося проаналізувати {t}: {e}")
       
        try:
            if hasattr(self.model, "build_three_portfolios_enhanced"):
                three = self.model.build_three_portfolios_enhanced(self.current_portfolio)
            else:
                three = self.model.build_three_portfolios(self.current_portfolio)
            self._last_three = three
            self._calculate_enhanced_metrics(three)
            self.display_allocation_with_enhanced_metrics(
                three["stable"], "Стабільний",
                self._portfolio_quality_reports.get("stable"),
            )
            self.update_asset_selector_menu(list(sessions.keys()))
            self.view.analysis_view.tabs.setCurrentIndex(0)

            self.view.statusBar().showMessage(
                "Підбір гіперпараметрів завершено. Оберіть стратегію.", 5000
            )
            QMessageBox.information(
                self.view, "Аналіз завершено",
                f"Підбір гіперпараметрів завершено для {len(sessions)} активів.\n\n"
                "Результати метрик доступні на вкладці «Метрики моделей».\n\n"
                "Оберіть стратегію формування портфеля:",
            )
        except Exception as e:
            QMessageBox.warning(self.view, "Помилка", f"Побудова варіантів: {e}")

    def _on_tuning_error(self, msg: str):
        self.view.analysis_view.hide_loading()
        self.view.statusBar().showMessage("Помилка підбору гіперпараметрів", 4000)
        QMessageBox.warning(self.view, "Помилка підбору", msg)


    def _calculate_enhanced_metrics(self, three: Dict):
        if not hasattr(self.model, "enhanced_optimizer"):
            return
        for name, alloc in three.items():
            try:
                report = self.model.get_portfolio_quality_report(alloc)
                self._portfolio_quality_reports[name] = report
            except Exception:
                self._portfolio_quality_reports[name] = {
                    "portfolio_metrics": self.calculate_portfolio_metrics(alloc)
                }


    def _choose_strategy(self, key: str, label: str):
        if not hasattr(self, "_last_three"):
            return
        self._selected_allocation = self._last_three[key]
        self._selected_strategy   = label
        qr = self._portfolio_quality_reports.get(key, {})
        self.display_allocation_with_enhanced_metrics(self._selected_allocation, label, qr)
        self.view.analysis_view.tabs.setCurrentIndex(2)
        m = qr.get("portfolio_metrics", {})
        QMessageBox.information(
            self.view, f"Стратегію обрано: {label}",
            f"• Очікувана дохідність: {m.get('expected_return', 0)*100:.2f}%\n"
            f"• Волатильність: {m.get('expected_volatility', 0)*100:.2f}%\n"
            f"• Sharpe: {m.get('expected_sharpe', 0):.2f}\n"
            f"• Composite Score: {m.get('composite_score', 0):.2f}/1.0\n\n"
            "Перейдіть до вкладки «Створення портфеля» для збереження.",
        )
        self._enable_create_button()

    def on_choose_stable(self):  self._choose_strategy("stable",  "Стабільний")
    def on_choose_optimal(self): self._choose_strategy("optimal", "Оптимальний")
    def on_choose_risky(self):   self._choose_strategy("risky",   "Ризиковий")

    def _enable_create_button(self):
        btn = self.view.create_portfolio.create_btn
        btn.setEnabled(True)
        btn.setStyleSheet("""
            QPushButton { background-color:#27ae60; color:white; font-weight:bold;
                          padding:12px 24px; border-radius:6px; font-size:14px; }
            QPushButton:hover { background-color:#229954; }
        """)


    def on_create_portfolio_after_analysis(self):
        if not self._selected_allocation or not self._selected_strategy:
            QMessageBox.warning(self.view, "Помилка",
                                "Проведіть аналіз та оберіть стратегію!")
            return

        pname = self.view.create_portfolio.portfolio_name_input.text().strip()
        if not pname:
            QMessageBox.warning(self.view, "Помилка", "Введіть назву портфеля")
            return

        description = self.view.create_portfolio.portfolio_description.toPlainText().strip()

        if pname in self.storage.get_portfolio_names():
            reply = QMessageBox.question(
                self.view, "Портфель існує",
                f"Портфель '{pname}' вже існує. Перезаписати?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if reply == QMessageBox.No:
                return

        try:
            capital = float(self.view.create_portfolio.capital_edit.text().strip())
            if capital <= 0:
                raise ValueError
        except Exception:
            QMessageBox.warning(self.view, "Помилка", "Введіть коректне значення капіталу")
            return

        portfolio = Portfolio(pname)
        sk = self._selected_strategy.lower()
        qr = self._portfolio_quality_reports.get(sk, {})
        m  = qr.get("portfolio_metrics", {})

        portfolio.description = (
            f"{description}\n\nСтратегія: {self._selected_strategy}\n"
            f"Очікувана дохідність: {m.get('expected_return',0)*100:.2f}%\n"
            f"Sharpe: {m.get('expected_sharpe',0):.2f}"
        )
        portfolio.risk_level = {"Стабільний": "conservative",
                                "Оптимальний": "balanced",
                                "Ризиковий":   "aggressive"}.get(
            self._selected_strategy, "balanced"
        )

        total_value = 0.0
        for ticker, weight in self._selected_allocation.items():
            asset = Asset(ticker=ticker, quantity=0.0)
            asset.load_data("1y")
            price = asset.get_current_price() or 1.0
            qty   = (capital * weight) / price
            asset.quantity       = float(qty)
            asset.purchase_price = price
            portfolio.add_asset(asset)
            total_value += qty * price

        if self.storage.save_portfolio(portfolio):
            self.model.portfolios = [p for p in self.model.portfolios if p.name != pname]
            self.model.portfolios.append(portfolio)
            QMessageBox.information(
                self.view, "Успіх",
                f"Портфель '{pname}' збережено у БД!\n"
                f"Стратегія: {self._selected_strategy}\n"
                f"Вартість: ${total_value:,.2f}",
            )
            self._update_dashboard()
            self.view.tabs.setCurrentWidget(self.view.dashboard)
            self.view.create_portfolio.portfolio_name_input.clear()
            self.view.create_portfolio.portfolio_description.clear()
            self._selected_allocation = None
            self._selected_strategy   = None
            self.view.create_portfolio.create_btn.setEnabled(False)
        else:
            QMessageBox.critical(self.view, "Помилка",
                                 "Не вдалося зберегти портфель у БД")


    def load_portfolio(self, name: str) -> Optional[Portfolio]:
        for p in self.model.portfolios:
            if p.name == name:
                return p
        p = self.storage.load_portfolio(name)
        if p:
            self.model.portfolios.append(p)
        return p

    def delete_portfolio(self, name: str) -> bool:
        try:
            if self.storage.delete_portfolio(name):
                self.model.portfolios = [
                    p for p in self.model.portfolios if p.name != name
                ]
                self._update_dashboard()
                return True
            return False
        except Exception as e:
            QMessageBox.critical(self.view, "Помилка", f"Не вдалося видалити: {e}")
            return False


    def display_allocation_with_enhanced_metrics(
        self, alloc: Dict[str, float], portfolio_type: str, qr: Dict = None
    ):
        metrics = (
            qr["portfolio_metrics"]
            if qr and "portfolio_metrics" in qr
            else self.calculate_portfolio_metrics(alloc)
        )
        self.view.analysis_view.display_portfolio_allocation(alloc, portfolio_type, metrics)

    def calculate_portfolio_metrics(self, allocation: Dict[str, float]) -> Dict:
        if not self.current_portfolio:
            return {}
        returns_df = self.current_portfolio.get_portfolio_returns()
        if returns_df.empty:
            return {}
        tickers = list(allocation.keys())
        weights = np.array([allocation[t] for t in tickers])
        mean_returns = returns_df[tickers].mean().values
        portfolio_return = np.dot(weights, mean_returns)
        cov_matrix = returns_df[tickers].cov().values
        portfolio_variance = np.dot(weights.T, np.dot(cov_matrix, weights))
        portfolio_volatility = np.sqrt(portfolio_variance)
        sharpe = portfolio_return / portfolio_volatility if portfolio_volatility > 0 else 0
        var_95 = np.percentile((returns_df[tickers] * weights).sum(axis=1), 5)
        return {"return": portfolio_return, "volatility": portfolio_volatility,
                "sharpe": sharpe, "var": var_95}

    def update_asset_selector_menu(self, tickers: List[str]):
        menu = QMenu(self.view)
        for ticker in tickers:
            action = menu.addAction(ticker)
            action.triggered.connect(
                lambda checked, t=ticker: self.show_forecast_details(t)
            )
        self.view.analysis_view.asset_selector.setMenu(menu)
        self.view.analysis_view.asset_selector.setText(
            f"Оберіть актив ({len(tickers)} доступно)"
        )

    def on_select_asset_for_forecast(self):
        btn = self.view.analysis_view.asset_selector
        if btn.menu():
            btn.menu().exec_(btn.mapToGlobal(btn.rect().bottomLeft()))

    def show_forecast_details(self, ticker: str):
        if ticker not in self.current_analyses:
            QMessageBox.warning(self.view, "Помилка", f"Аналіз для {ticker} не знайдено")
            return
        try:
            capital = float(self.view.create_portfolio.capital_edit.text().strip())
        except Exception:
            capital = 10000.0
        self.view.analysis_view.display_forecast_details(
            ticker, self.current_analyses[ticker], capital
        )
        self.view.analysis_view.tabs.setCurrentIndex(1)
        self.view.analysis_view.asset_selector.setText(f"Обрано: {ticker}")

        if ticker in self._tuning_sessions:
            self.view.analysis_view.metrics_view._draw_forecast_chart(
                self._tuning_sessions[ticker]
            )

    def _update_dashboard(self):
        self.view.dashboard.update_statistics(self.model.portfolios)
        self.view.dashboard.update_portfolios_table(self.model.portfolios)
        self.view.dashboard.update_charts(self.model.portfolios)

        tbl = self.view.dashboard.recent_table
        tbl.setRowCount(len(self.model.portfolios))
        for i, p in enumerate(self.model.portfolios):
            tbl.setItem(i, 0, self._item(p.name))
            tbl.setItem(i, 1, self._item(f"${p.get_total_value():.2f}"))
            ret = p.calculate_portfolio_return() * 100
            ret_item = self._item(f"{ret:+.2f}%")
            from PyQt5.QtGui import QColor
            ret_item.setForeground(
                QColor("#27ae60") if ret > 0 else QColor("#e74c3c")
            )
            tbl.setItem(i, 2, ret_item)

    def _item(self, text: str):
        from PyQt5.QtWidgets import QTableWidgetItem
        item = QTableWidgetItem(str(text))
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        return item
