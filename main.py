
import sys

from PyQt5.QtWidgets import QMessageBox, QApplication

from Model.decision_support_system import DecisionSupportSystem
from Views.main_view import MainView
from Controllers.portfolio_controller import PortfolioController


class AppController:
  
    def __init__(self):

        self.model = DecisionSupportSystem()
        self.view = MainView()

        self.portfolio_controller = PortfolioController(self.model, self.view)

        self._connect_dashboard_signals()

        self.refresh_dashboard()

    def _connect_dashboard_signals(self):
        self.view.dashboard.refresh_btn.clicked.connect(self.refresh_dashboard)

        self.view.dashboard.load_portfolio_signal.connect(self.on_load_portfolio)
        self.view.dashboard.delete_portfolio_signal.connect(self.on_delete_portfolio)

    def refresh_dashboard(self):
        try:
            self.view.dashboard.update_statistics(self.model.portfolios)

            self.view.dashboard.update_portfolios_table(self.model.portfolios)

            self.view.statusBar().showMessage(
                f"Dashboard оновлено. Портфелів: {len(self.model.portfolios)}",
                3000
            )
        except Exception as e:
            print(f"Error refreshing dashboard: {e}")
            QMessageBox.warning(
                self.view,
                "Помилка",
                f"Не вдалося оновити Dashboard: {str(e)}"
            )

    def on_load_portfolio(self, portfolio_name: str):

        try:
            # Завантажуємо портфель (він вже є в моделі, просто отримуємо посилання)
            portfolio = self.portfolio_controller.load_portfolio(portfolio_name)

            if portfolio:
                # Показуємо інформацію про портфель
                info = f"""
Портфель: {portfolio.name}
Опис: {portfolio.description}
Створено: {portfolio.created_date.strftime('%d.%m.%Y')}

Активів: {len(portfolio.assets)}
Загальна вартість: ${portfolio.get_total_value():,.2f}
Прибуток/Збиток: ${portfolio.get_total_profit_loss():,.2f} ({portfolio.get_total_profit_loss_percent():+.2f}%)

Очікувана дохідність: {portfolio.calculate_portfolio_return() * 100:.2f}%
Волатильність: {portfolio.calculate_portfolio_risk() * 100:.2f}%
Sharpe Ratio: {portfolio.calculate_portfolio_sharpe():.2f}
"""

                QMessageBox.information(
                    self.view,
                    f"Портфель: {portfolio_name}",
                    info
                )


        except Exception as e:
            QMessageBox.critical(
                self.view,
                "Помилка",
                f"Не вдалося завантажити портфель: {str(e)}"
            )

    def on_delete_portfolio(self, portfolio_name: str):

        try:
            if self.portfolio_controller.delete_portfolio(portfolio_name):
                QMessageBox.information(
                    self.view,
                    "Успіх",
                    f"Портфель '{portfolio_name}' успішно видалено"
                )

                # Оновлюємо Dashboard
                self.refresh_dashboard()
            else:
                QMessageBox.warning(
                    self.view,
                    "Помилка",
                    f"Не вдалося видалити портфель '{portfolio_name}'"
                )

        except Exception as e:
            QMessageBox.critical(
                self.view,
                "Помилка",
                f"Помилка при видаленні портфеля: {str(e)}"
            )

    def run(self):
        self.view.show()
        return self.view

def main():
    app = QApplication(sys.argv)

    #app.setStyle('Plastique')

    controller = AppController()

    controller.run()

    sys.exit(app.exec_())

if __name__ == '__main__':
    main()