"""
Головний контролер додатку
Керує навігацією та координацією між іншими контролерами
"""

from PyQt5.QtWidgets import QMessageBox
from Views.main_view import MainView
from Controllers.portfolio_controller import PortfolioController
from Controllers.analytics_controller import AnalyticsController
from Controllers.report_controller import ReportController
from Model.decision_support_system import DecisionSupportSystem


class MainController:

    def __init__(self):

        self.dss = DecisionSupportSystem()

        self.main_view = MainView()

        self.portfolio_controller = PortfolioController(
            self.main_view.dashboard_view
        )

        self.analytics_controller = AnalyticsController(
            self.main_view.optimization_view,
            self.dss
        )

        self.report_controller = ReportController(
            self.main_view.report_view,
            self.dss
        )

        self.setup_connections()

        self.load_initial_data()

    def setup_connections(self):

        self.main_view.dashboard_view.create_portfolio_btn.clicked.connect(
            self.show_create_portfolio
        )

        self.main_view.create_portfolio_view.next_btn.clicked.connect(
            self.show_optimization
        )

        for btn in self.main_view.optimization_view.select_strategy_btns:
            btn.clicked.connect(self.show_report)

        nav_buttons = self.main_view.findChildren(object)
        for widget in nav_buttons:
            if hasattr(widget, 'text'):
                text = widget.text()
                if text == "Головна":
                    widget.clicked.connect(self.show_dashboard)
                elif text == "Портфелі":
                    widget.clicked.connect(self.show_create_portfolio)
                elif text == "Аналітика":
                    widget.clicked.connect(self.show_optimization)
                elif text == "Звіти":
                    widget.clicked.connect(self.show_report)

    def show_dashboard(self):
        self.main_view.stacked_widget.setCurrentWidget(
            self.main_view.dashboard_view
        )
        self.portfolio_controller.update_dashboard()

    def show_create_portfolio(self):
        self.main_view.stacked_widget.setCurrentWidget(
            self.main_view.create_portfolio_view
        )

    def show_optimization(self):
        portfolio_data = self.portfolio_controller.get_portfolio_form_data()

        if not portfolio_data['assets']:
            QMessageBox.warning(
                self.main_view,
                "Помилка",
                "Будь ласка, оберіть хоча б один актив"
            )
            return

        success = self.portfolio_controller.create_portfolio_from_form(
            portfolio_data
        )

        if success:
            self.main_view.stacked_widget.setCurrentWidget(
                self.main_view.optimization_view
            )
            self.analytics_controller.update_optimization_view(
                self.portfolio_controller.current_portfolio
            )

    def show_report(self):
        if not self.portfolio_controller.current_portfolio:
            QMessageBox.warning(
                self.main_view,
                "Помилка",
                "Спочатку створіть портфель"
            )
            return

        self.main_view.stacked_widget.setCurrentWidget(
            self.main_view.report_view
        )
        self.report_controller.generate_report(
            self.portfolio_controller.current_portfolio
        )

    def load_initial_data(self):
        self.portfolio_controller.create_portfolio()
        self.portfolio_controller.update_dashboard()

    def show(self):
        self.main_view.show()