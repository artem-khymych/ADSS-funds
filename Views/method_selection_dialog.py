from __future__ import annotations

from typing import Dict, List

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)


class MethodSelectionDialog(QDialog):
    METHOD_LABELS: Dict[str, str] = {
        "arima": "ARIMA",
        "rf": "Random Forest",
        "xgboost": "XGBoost",
        "lstm": "LSTM",
        "transformer": "Transformer",
    }

    def __init__(self, selected: List[str] | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Вибір методів прогнозування")
        self.setModal(True)
        self.resize(460, 360)

        selected = selected or list(self.METHOD_LABELS.keys())
        self._checks: Dict[str, QCheckBox] = {}

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel("Оберіть методи, які будуть використані для цього аналізу.")
        title.setWordWrap(True)
        title.setStyleSheet("font-size:14px; font-weight:bold; color:#1F3864;")
        layout.addWidget(title)

        hint = QLabel(
            "Чим більше методів обрано, тим вищою може бути потенційна точність "
            "узгодженого прогнозу, але тим довше триватиме навчання."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(
            "padding:10px; background:#eef6fb; border:1px solid #c7dff1; "
            "border-radius:6px; color:#274b63; font-size:12px;"
        )
        layout.addWidget(hint)

        for key, label in self.METHOD_LABELS.items():
            checkbox = QCheckBox(label)
            checkbox.setChecked(key in selected)
            checkbox.setStyleSheet("font-size:13px; padding:4px 0;")
            self._checks[key] = checkbox
            layout.addWidget(checkbox)

        buttons_row = QHBoxLayout()
        select_all_btn = QPushButton("Обрати все")
        select_all_btn.clicked.connect(self._select_all)
        min_btn = QPushButton("Мінімум")
        min_btn.clicked.connect(self._select_minimum)
        buttons_row.addWidget(select_all_btn)
        buttons_row.addWidget(min_btn)
        buttons_row.addStretch()
        layout.addLayout(buttons_row)

        self._error_label = QLabel("")
        self._error_label.setStyleSheet("color:#c0392b; font-size:12px;")
        self._error_label.setAlignment(Qt.AlignLeft)
        layout.addWidget(self._error_label)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept_if_valid)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_methods(self) -> List[str]:
        return [key for key, checkbox in self._checks.items() if checkbox.isChecked()]

    def _select_all(self):
        for checkbox in self._checks.values():
            checkbox.setChecked(True)

    def _select_minimum(self):
        for key, checkbox in self._checks.items():
            checkbox.setChecked(key in {"rf", "arima"})

    def _accept_if_valid(self):
        selected = self.selected_methods()
        if not selected:
            self._error_label.setText("Потрібно обрати хоча б один метод.")
            return
        if "rf" not in selected:
            self._error_label.setText("Рекомендовано лишати Random Forest, оскільки це fallback-метод.")
            return
        self.accept()
