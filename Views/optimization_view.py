import sys
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QPushButton, QTableWidget,
                             QTableWidgetItem, QLineEdit, QComboBox, QCheckBox,
                             QTabWidget, QGridLayout, QScrollArea, QFrame)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

class OptimizationView(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)

        title = QLabel("Оптимізація портфеля \"Збалансований портфель\"")
        title.setStyleSheet("font-size: 16px; font-weight: bold;")
        scroll_layout.addWidget(title)

        subtitle = QLabel("Виберіть стратегію оптимізації для досягнення найкращого співвідношення ризику та дохідності")
        scroll_layout.addWidget(subtitle)

        self.select_strategy_btns = []

        strategies = [
            ("Модель Марковіца (Modern Portfolio Theory)",
             "Класична модель оптимізації, що прагне до максимальної дохідності при заданому рівні ризику",
             "16.2%", "2.8%", "1.92", "0.85"),
            ("Black-Litterman Model",
             "Вдосконалена модель оптимізації, що дозволяє комбінувати очікування інвестора",
             "18.5%", "3.4%", "1.78", "0.92"),
            ("Мінімізація VaR (Value at Risk)",
             "Мінімізація ризиків на основі максимально можливих очікуваних втрат",
             "11.8%", "1.5%", "2.15", "0.62")
        ]

        for strategy_name, description, ret, risk, sharpe, beta in strategies:
            strategy_widget = QWidget()
            strategy_widget.setStyleSheet("border: 1px solid #ccc; border-radius: 5px; padding: 10px;")
            strategy_layout = QVBoxLayout(strategy_widget)

            header_layout = QHBoxLayout()
            header_layout.addWidget(QLabel(strategy_name))
            header_layout.addStretch()
            btn = QPushButton("ЗАСТОСУВАТИ")
            btn.setStyleSheet("background-color: #6366f1; color: white;")
            self.select_strategy_btns.append(btn)
            header_layout.addWidget(btn)
            strategy_layout.addLayout(header_layout)

            strategy_layout.addWidget(QLabel(description))

            metrics_layout = QHBoxLayout()
            metrics = [
                (ret, "Очікувана дохідність"),
                (risk, "Ризик (СКВ)"),
                (sharpe, "Коеф. Шарпа"),
                (beta, "Бета коеф.")
            ]

            for value, label in metrics:
                metric_widget = QWidget()
                metric_layout = QVBoxLayout(metric_widget)
                value_label = QLabel(value)
                value_label.setStyleSheet("font-size: 18px; font-weight: bold;")
                metric_layout.addWidget(value_label)
                metric_layout.addWidget(QLabel(label))
                metrics_layout.addWidget(metric_widget)

            strategy_layout.addLayout(metrics_layout)

            scroll_layout.addWidget(strategy_widget)

        scroll_layout.addStretch()
        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)

        nav_layout = QHBoxLayout()
        nav_layout.addStretch()
        for i in range(1, 5):
            btn = QPushButton(str(i))
            nav_layout.addWidget(btn)
        layout.addLayout(nav_layout)

