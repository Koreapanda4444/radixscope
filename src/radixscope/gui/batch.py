
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
    QTableWidgetItem,
    QDialog,
    QFileDialog,
    QPushButton,
)

from radixscope.core import RoundingMode
from radixscope.gui.conversion import base_input
from radixscope.gui.i18n import UI_TEXT_ROLE, LocalizedComboBox, tr
from radixscope.gui.import_dialog import ImportDialog
from radixscope.gui.widgets import Workspace, control_row


class BatchWorkspace(Workspace):
    def __init__(self) -> None:
        super().__init__("Batch Conversion")
        self.form.setVerticalSpacing(6)
        self._rows: list[dict[str, object]] = []
        self._columns: list[str] = []
        self._source_lines = []
        self.input = QPlainTextEdit("255\n1/3\n0.1")
        # Three source lines remain visible while long batches scroll inside this editor.
        self.input.setMinimumHeight(88)
        self.input.setMaximumHeight(112)
        self.mode = LocalizedComboBox()
        self.mode.addItems(["Number", "Expression", "Auto"])
        self.source_base = base_input()
        self.targets = QLineEdit("2, 8, 10, 16")
        self.precision = QSpinBox()
        self.precision.setRange(0, 1000)
        self.precision.setValue(16)
        self.exact_output = QCheckBox("Exact output (expansion work limits still apply)")
        self.rounding = LocalizedComboBox()
        self.rounding.addItems([mode.value for mode in RoundingMode])
        self.rounding.setCurrentText(RoundingMode.HALF_EVEN.value)
        self.row_limit = QSpinBox()
        self.row_limit.setRange(1, 1000)
        self.row_limit.setValue(1000)
        self._summary = QLabel()
        self._summary.setWordWrap(True)
        self.form.addRow("Line input", self.input)
        self.form.addRow("Input format", control_row(self.mode, "Base", self.source_base))
        self.form.addRow("Target bases", self.targets)
        self.form.addRow("Output", self.exact_output)
        self._rounding_row = control_row("Digits", self.precision, self.rounding)
        self.form.addRow("Rounded output", self._rounding_row)
        self.form.addRow("Maximum rows", self.row_limit)
        self.form.addRow("Batch status", self._summary)
        self.form.setRowVisible(self._summary, False)
        self.mode.currentIndexChanged.connect(self.update_controls)
        self.exact_output.toggled.connect(self.update_controls)
        self.run_button.setText("Convert lines")
        self.run_button.setEnabled(True)
        self.run_button.clicked.connect(self.start_calculation)
        self.result_invalidated.connect(self.clear_batch)
        self.update_controls()
        self._import_button = QPushButton("Import TXT / CSV")
        self._import_button.clicked.connect(self.import_file)
        self.form.insertRow(0, self._import_button)
        self._row_filter = LocalizedComboBox()
        self._row_filter.addItems(["All rows", "Complete", "Error", "Unprocessed"])
        self._row_filter.currentIndexChanged.connect(self.filter_results)
        self._row_filter.setToolTip("Filter batch status")
        self.result_views.widget(0).layout().insertWidget(0, self._row_filter)
        self.input.textChanged.connect(lambda: self._source_lines.clear())
        self.install_display_options()
        self.bind_inputs()

    def update_controls(self) -> None:
        self.source_base.setEnabled(self.mode.currentText() == "Number")
        self.precision.setEnabled(not self.exact_output.isChecked())
        self.rounding.setEnabled(not self.exact_output.isChecked())
        self.form.setRowVisible(self._rounding_row, not self.exact_output.isChecked())

    def clear_batch(self) -> None:
        self._rows = []
        self._summary.clear()
        self.form.setRowVisible(self._summary, False)

    def set_result(self, report: dict[str, object], text: str | None = None) -> None:
        self._rows = []
        self.result_table.setSortingEnabled(False)
        super().set_result(report, text)
        rows, bases = report.get("rows"), report.get("bases")
        assert isinstance(rows, list) and isinstance(bases, list)
        self._rows = rows
        self._columns = ["line", "status", "input", "exact", *[f"base_{base}" for base in bases], "error"]
        self.result_table.setColumnCount(len(self._columns))
        self.result_table.setHorizontalHeaderLabels(self._columns)
        self.result_table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            for column, key in enumerate(self._columns):
                canonical = self.cell_text(row, key)
                display = self._display_options.options().apply(canonical, int(key[5:])) if key.startswith("base_") and canonical else canonical
                item = QTableWidgetItem(display[:300])
                item.setToolTip(canonical[:4000])
                item.setData(Qt.ItemDataRole.UserRole, row_index)
                if key == "line": item.setData(Qt.ItemDataRole.DisplayRole, row["line"])
                if key == "status": item.setData(UI_TEXT_ROLE, canonical)
                if row.get("error"):
                    item.setForeground(QColor("#c94848"))
                    if key == "error":
                        item.setData(UI_TEXT_ROLE, str(row["error"]))
                self.result_table.setItem(row_index, column, item)
        self.result_table.resizeColumnsToContents()
        for column in range(self.result_table.columnCount()):
            self.result_table.setColumnWidth(column, min(240, max(65, self.result_table.columnWidth(column))))
        self.result_table.sortItems(0, Qt.SortOrder.AscendingOrder)
        self.result_table.setSortingEnabled(True)
        self.result_table.selectRow(0)
        self.filter_results()
        message = f"{report['processed']} / {report['total']} rows · {report['errors']} errors"
        if report["limited"]:
            message += " · Limit reached; some inputs were not processed"
        self._summary.setText(message)
        self.form.setRowVisible(self._summary, True)
        self.translate_ui()

    @staticmethod
    def cell_text(row: dict[str, object], key: str) -> str:
        if key.startswith("base_"):
            outputs = row.get("outputs")
            return (
                str(outputs.get(key.removeprefix("base_"), "")) if isinstance(outputs, dict) else ""
            )
        value = row.get(key)
        return str(value) if value is not None else ""

    def copy_selected(self) -> None:
        rows = sorted({index.row() for index in self.result_table.selectedIndexes()})
        QApplication.clipboard().setText(
            "\n".join(
                "\t".join(self.cell_text(self._rows[self.source_row(row)], key) for key in self._columns)
                for row in rows
            )
        )

    def request_transfer(self) -> None:
        if self._rows:
            self.transfer_requested.emit(
                self._destination.currentText(),
                self._transfer_mode.currentIndex() == 1,
                self._rows[self.source_row(max(0, self.result_table.currentRow()))],
            )

    def source_row(self, row):
        item = self.result_table.item(row, 0)
        return int(item.data(Qt.ItemDataRole.UserRole) or 0) if item is not None else 0

    def filter_results(self):
        super().filter_results()
        if not hasattr(self, "_row_filter") or not self._rows:
            return
        selected = self._row_filter.currentText()
        for row in range(self.result_table.rowCount()):
            index = self.source_row(row)
            if index >= len(self._rows): continue
            if selected != "All rows" and self._rows[index].get("status") != selected:
                self.result_table.setRowHidden(row, True)

    def refresh_display(self):
        report = self.current_report()
        if report is None: return
        sorting = self.result_table.isSortingEnabled()
        self.result_table.setSortingEnabled(False)
        for row in range(self.result_table.rowCount()):
            source = self._rows[self.source_row(row)]
            for column, key in enumerate(self._columns):
                if key.startswith("base_"):
                    value = self.cell_text(source, key)
                    self.result_table.item(row,column).setText(self._display_options.options().apply(value,int(key[5:]))[:300] if value else "")
        self.result_table.setSortingEnabled(sorting)

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Import numbers"), "", "TXT / CSV (*.txt *.csv)")
        if not path: return
        dialog = ImportDialog(Path(path), self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selection is not None:
            content, lines = dialog.selection
            self.input.setPlainText(content)
            self._source_lines = lines

    def snapshot(self):
        state = super().snapshot()
        state["source_lines"] = list(self._source_lines)
        return state

    def restore_state(self, state):
        super().restore_state(state)
        lines = state.get("source_lines", [])
        self._source_lines = list(lines) if isinstance(lines,list) and all(type(v) is int and v > 0 for v in lines) else []
        self.update_controls()

    def export(self, format_: str) -> None:
        self.export_report(format_)
