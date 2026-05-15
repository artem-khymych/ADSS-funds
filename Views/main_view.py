
from PyQt5.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QLabel, QTabWidget

from Model.decision_support_system import DecisionSupportSystem
from Views.analytics_view import AnalysisView
from Views.create_portfolio_view import CreatePortfolioView
from Views.dashboard_view import DashboardView


class MainView(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("СППР-ФІ (MVC)")
        self.setGeometry(100, 100, 1100, 700)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)

        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # instantiate views
        self.dashboard = DashboardView()
        self.create_portfolio = CreatePortfolioView()
        self.analysis_view = AnalysisView()
        #self.report_view = ReportView()

        self.tabs.addTab(self.dashboard, "Головна")
        self.tabs.addTab(self.create_portfolio, "Створення портфеля")
        self.tabs.addTab(self.analysis_view, "Аналіз")
        #self.tabs.addTab(self.report_view, "Звіти")

