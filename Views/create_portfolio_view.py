from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QPushButton, QHBoxLayout, QGridLayout, QWidget,
                             QLabel, QLineEdit, QVBoxLayout, QCheckBox, QTextEdit,
                             QScrollArea, QGroupBox, QCompleter)
from PyQt5.QtGui import QFont


class CreatePortfolioView(QWidget):
    def __init__(self):
        super().__init__()
        self.setup_ui()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)

        title = QLabel("Створення нового портфеля")
        title.setStyleSheet("""
            font-weight: bold; 
            font-size: 22px;
            color: #2c3e50;
            padding: 10px;
        """)
        main_layout.addWidget(title)

        info_group = self._create_info_group()
        main_layout.addWidget(info_group)

        assets_group = self._create_assets_group()
        main_layout.addWidget(assets_group)

        buttons_layout = self._create_buttons_layout()
        main_layout.addLayout(buttons_layout)

    def _create_info_group(self) -> QGroupBox:
        """Створення групи основної інформації"""
        group = QGroupBox("Основна інформація")
        group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 14px;
                border: 2px solid #3498db;
                border-radius: 8px;
                margin-top: 15px;
                padding-top: 15px;
                background-color: #f8f9fa;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 8px;
                color: #2c3e50;
            }
        """)

        layout = QVBoxLayout()
        layout.setSpacing(12)

        # Назва портфеля
        name_layout = QHBoxLayout()
        name_label = QLabel("Назва портфеля:")
        name_label.setStyleSheet("font-weight: bold; color: #34495e;")
        name_label.setMinimumWidth(150)

        self.portfolio_name_input = QLineEdit()
        self.portfolio_name_input.setPlaceholderText("Наприклад: Мій інвестиційний портфель")
        self.portfolio_name_input.setStyleSheet("""
            QLineEdit {
                padding: 8px;
                border: 2px solid #bdc3c7;
                border-radius: 5px;
                background-color: white;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 2px solid #3498db;
            }
        """)

        name_layout.addWidget(name_label)
        name_layout.addWidget(self.portfolio_name_input)
        layout.addLayout(name_layout)

        # Опис портфеля
        desc_label = QLabel("Опис портфеля:")
        desc_label.setStyleSheet("font-weight: bold; color: #34495e;")
        layout.addWidget(desc_label)

        self.portfolio_description = QTextEdit()
        self.portfolio_description.setPlaceholderText(
            "Введіть опис портфеля: стратегія, цілі, особливості...\n"
            "Наприклад: Довгостроковий портфель зростання з фокусом на технологічні компанії"
        )
        self.portfolio_description.setMaximumHeight(100)
        self.portfolio_description.setStyleSheet("""
            QTextEdit {
                padding: 8px;
                border: 2px solid #bdc3c7;
                border-radius: 5px;
                background-color: white;
                font-size: 13px;
            }
            QTextEdit:focus {
                border: 2px solid #3498db;
            }
        """)
        layout.addWidget(self.portfolio_description)

        capital_layout = QHBoxLayout()
        capital_label = QLabel("Початковий капітал:")
        capital_label.setStyleSheet("font-weight: bold; color: #34495e;")
        capital_label.setMinimumWidth(150)

        self.capital_edit = QLineEdit("100000")
        self.capital_edit.setPlaceholderText("100000")
        self.capital_edit.setStyleSheet("""
            QLineEdit {
                padding: 8px;
                border: 2px solid #bdc3c7;
                border-radius: 5px;
                background-color: white;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 2px solid #3498db;
            }
        """)

        capital_currency = QLabel("USD")
        capital_currency.setStyleSheet("font-weight: bold; color: #7f8c8d; font-size: 13px;")

        capital_layout.addWidget(capital_label)
        capital_layout.addWidget(self.capital_edit)
        capital_layout.addWidget(capital_currency)
        capital_layout.addStretch()
        layout.addLayout(capital_layout)

        group.setLayout(layout)
        return group

    def _create_assets_group(self) -> QGroupBox:
        """Створення групи вибору активів"""
        group = QGroupBox("Вибір активів")
        group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 14px;
                border: 2px solid #27ae60;
                border-radius: 8px;
                margin-top: 15px;
                padding-top: 15px;
                background-color: #f8f9fa;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 8px;
                color: #2c3e50;
            }
        """)

        layout = QVBoxLayout()
        layout.setSpacing(12)

        # Пошук акції
        search_layout = QHBoxLayout()
        search_label = QLabel("Додати акцію:")
        search_label.setStyleSheet("font-weight: bold; color: #34495e;")

        self.ticker_input = QLineEdit()
        self.ticker_input.setPlaceholderText("Введіть тікер (наприклад: AAPL, TSLA)")
        self.ticker_input.setStyleSheet("""
            QLineEdit {
                padding: 8px;
                border: 2px solid #bdc3c7;
                border-radius: 5px;
                background-color: white;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 2px solid #27ae60;
            }
        """)

        # Автодоповнення для популярних тікерів
        popular_tickers = self._get_popular_tickers()
        completer = QCompleter(popular_tickers)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.ticker_input.setCompleter(completer)

        self.add_ticker_btn = QPushButton("➕ Додати")
        self.add_ticker_btn.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                font-weight: bold;
                padding: 8px 20px;
                border-radius: 5px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #229954;
            }
        """)
        self.add_ticker_btn.clicked.connect(self._add_custom_ticker)

        search_layout.addWidget(search_label)
        search_layout.addWidget(self.ticker_input, stretch=1)
        search_layout.addWidget(self.add_ticker_btn)
        layout.addLayout(search_layout)

        # Підказка
        hint_label = QLabel("Підказка: Оберіть активи зі списку або додайте власні тікери")
        hint_label.setStyleSheet("color: #7f8c8d; font-style: italic; font-size: 12px;")
        layout.addWidget(hint_label)

        # Список популярних акцій
        assets_label = QLabel("Популярні акції:")
        assets_label.setStyleSheet("font-weight: bold; color: #34495e; margin-top: 10px;")
        layout.addWidget(assets_label)

        # Scroll area для чекбоксів
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMaximumHeight(250)
        scroll.setStyleSheet("""
            QScrollArea {
                border: 1px solid #bdc3c7;
                border-radius: 5px;
                background-color: white;
            }
        """)

        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)

        self.assets_checks = {}

        categories = {
            "Технології": ["AAPL", "MSFT", "GOOGL", "META", "NVDA", "TSLA", "AMD", "INTC"],
            "Фінанси": ["JPM", "V", "MA", "BAC"],
            "Споживчий сектор": ["AMZN", "WMT", "COST", "NKE"],
            "⚕Охорона здоров'я": ["JNJ", "UNH", "PFE", "ABBV"]
        }

        for category, tickers in categories.items():
            cat_label = QLabel(category)
            cat_label.setStyleSheet("""
                font-weight: bold; 
                color: #2c3e50; 
                font-size: 13px;
                padding: 5px;
                background-color: #ecf0f1;
                border-radius: 3px;
            """)
            scroll_layout.addWidget(cat_label)

            cat_grid = QGridLayout()
            cat_grid.setSpacing(8)

            for i, ticker in enumerate(tickers):
                cb = QCheckBox(ticker)
                cb.setStyleSheet("""
                    QCheckBox {
                        font-size: 13px;
                        padding: 5px;
                    }
                    QCheckBox::indicator {
                        width: 18px;
                        height: 18px;
                    }
                    QCheckBox::indicator:unchecked {
                        border: 2px solid #bdc3c7;
                        border-radius: 3px;
                        background-color: white;
                    }
                    QCheckBox::indicator:checked {
                        border: 2px solid #27ae60;
                        border-radius: 3px;
                        background-color: #27ae60;
                    }
                """)

                if len(self.assets_checks) < 3:
                    cb.setChecked(True)

                self.assets_checks[ticker] = cb
                cat_grid.addWidget(cb, i // 4, i % 4)

            scroll_layout.addLayout(cat_grid)

        scroll_layout.addStretch()
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll)

        # Лічильник обраних активів
        self.selected_count_label = QLabel("Обрано активів: 3")
        self.selected_count_label.setStyleSheet("""
            font-weight: bold; 
            color: #27ae60; 
            font-size: 13px;
            padding: 5px;
        """)
        layout.addWidget(self.selected_count_label)

        for cb in self.assets_checks.values():
            cb.stateChanged.connect(self._update_selected_count)

        group.setLayout(layout)
        return group

    def _create_buttons_layout(self) -> QHBoxLayout:
        layout = QHBoxLayout()
        layout.setSpacing(10)

        self.analyze_btn = QPushButton("Проаналізувати обрані активи")
        self.analyze_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                font-weight: bold;
                padding: 12px 24px;
                border-radius: 6px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
            QPushButton:pressed {
                background-color: #21618c;
            }
        """)

        self.create_btn = QPushButton("Створити портфель")
        self.create_btn.setEnabled(False)
        self.create_btn.setStyleSheet("""
            QPushButton {
                background-color: #95a5a6;
                color: white;
                font-weight: bold;
                padding: 12px 24px;
                border-radius: 6px;
                font-size: 14px;
            }
            QPushButton:disabled {
                background-color: #bdc3c7;
            }
        """)

        layout.addWidget(self.analyze_btn)
        layout.addWidget(self.create_btn)
        layout.addStretch()

        return layout

    def _get_popular_tickers(self) -> list:
        return [
            "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "NVDA", "AMD", "INTC",
            "JPM", "V", "MA", "BAC", "WMT", "COST", "NKE", "JNJ", "UNH", "PFE", "ABBV"
        ]

    def _add_custom_ticker(self):
        ticker = self.ticker_input.text().strip().upper()

        if not ticker:
            return

        if ticker in self.assets_checks:
            self.assets_checks[ticker].setChecked(True)
            self.ticker_input.clear()
            return

        cb = QCheckBox(f"{ticker} (користувацький)")
        cb.setChecked(True)
        cb.setStyleSheet("""
            QCheckBox {
                font-size: 13px;
                padding: 5px;
                color: #e67e22;
                font-weight: bold;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
            QCheckBox::indicator:unchecked {
                border: 2px solid #bdc3c7;
                border-radius: 3px;
                background-color: white;
            }
            QCheckBox::indicator:checked {
                border: 2px solid #e67e22;
                border-radius: 3px;
                background-color: #e67e22;
            }
        """)
        cb.stateChanged.connect(self._update_selected_count)

        self.assets_checks[ticker] = cb

        scroll_areas = self.findChildren(QScrollArea)
        if scroll_areas:
            scroll_widget = scroll_areas[0].widget()
            scroll_widget.layout().insertWidget(0, cb)

        self.ticker_input.clear()
        self._update_selected_count()

    def _update_selected_count(self):
        count = sum(1 for cb in self.assets_checks.values() if cb.isChecked())
        self.selected_count_label.setText(f"Обрано активів: {count}")

        if count == 0:
            color = "#e74c3c"
        elif count < 5:
            color = "#f39c12"
        else:
            color = "#27ae60"

        self.selected_count_label.setStyleSheet(f"""
            font-weight: bold; 
            color: {color}; 
            font-size: 13px;
            padding: 5px;
        """)