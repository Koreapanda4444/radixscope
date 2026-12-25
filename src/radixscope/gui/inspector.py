from PySide6.QtCore import QSignalBlocker, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidgetItem,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from radixscope.core import (
    ExactValue,
    FloatRounding,
    IEEEFormat,
    decode_ieee754,
    format_integer,
    inspect_number,
    parse_integer,
)
from radixscope.gui.bits import BitEditor
from radixscope.gui.fields import FieldEditor
from radixscope.gui.conversion import base_input
from radixscope.gui.floating import FloatNavigator
from radixscope.gui.i18n import UI_TEXT_ROLE, LocalizedComboBox
from radixscope.gui.widgets import Workspace, control_row
from radixscope.reports import inspection_report


class InspectorWorkspace(Workspace):
    def __init__(self) -> None:
        super().__init__("Number Inspector")
        self.form.setVerticalSpacing(6)
        self.input = QLineEdit("255")
        self.base = base_input()
        self.input_mode = LocalizedComboBox()
        self.input_mode.addItems(["Number", "Expression", "Byte array"])
        self.data_type = LocalizedComboBox()
        self.data_type.addItems(["integer", "binary32", "binary64", "binary16", "bfloat16"])
        self.bit_width = QSpinBox()
        self.bit_width.setRange(1, 4096)
        self.bit_width.setValue(32)
        self.signed = QCheckBox("Signed")
        self.signed.setToolTip("Signed two's-complement interpretation of the selected bit width")
        self.pattern = QCheckBox("Raw bits")
        self.pattern.setToolTip(
            "Reinterpret the input as a bit pattern instead of converting its value"
        )
        self.byteorder = LocalizedComboBox()
        self.byteorder.addItems(["big", "little"])
        self.analysis = LocalizedComboBox()
        self.analysis.addItems(["Number representation", "Format comparison", "Numeric comparison",
                                "Floating-point arithmetic", "Type comparison"])
        self.float_operation = LocalizedComboBox()
        self.float_operation.addItems(["add", "subtract", "multiply", "divide"])
        self.float_rounding = LocalizedComboBox()
        self.float_rounding.addItems([mode.value for mode in FloatRounding])
        self.other_input = QLineEdit("256")
        self._numeric_transfer = LocalizedComboBox()
        self._numeric_transfer.addItems(["First number", "Other number"])
        self._other_bits = BitEditor()
        self._other_bits.read_only = True
        self.negative_zero = QCheckBox("Encode a zero value as -0")
        self.payload = QLineEdit("0")
        self.quiet = QCheckBox("Quiet NaN")
        self.quiet.setChecked(True)
        self._show_bits = QCheckBox("Edit bits and explore neighbors")
        self._show_bits.toggled.connect(self.update_controls)
        self._show_special = QCheckBox("Special value options")
        self._show_special.toggled.connect(self.update_controls)
        self._comparison_rows: list[dict[str, object]] = []
        self._comparison_columns: list[str] = []
        self.result_invalidated.connect(lambda: self._comparison_rows.clear())
        self._raw_hex = QLineEdit()
        self._raw_hex.setPlaceholderText("Edit the raw hexadecimal pattern, then press Enter")
        self.form.addRow("Input", self.input)
        self._base_label = QLabel("Base")
        self._width_label = QLabel("Width")
        self.form.addRow("Input format", control_row(self.input_mode, self._base_label, self.base))
        self.form.addRow("Analysis", self.analysis)
        self.form.addRow("Other number", self.other_input)
        self.form.addRow("Floating-point operation", self.float_operation)
        self.form.addRow("IEEE rounding", self.float_rounding)
        self.form.addRow("Number to reuse", self._numeric_transfer)
        self.form.addRow("Representation", control_row(
            self.data_type, self._width_label, self.bit_width
        ))
        self.form.addRow("Interpretation", control_row(self.pattern, self.signed, "Bytes",
                                                       self.byteorder))
        self.form.addRow(self._show_special)
        self.form.addRow("Signed zero", self.negative_zero)
        self.form.addRow("NaN payload (decimal)", self.payload)
        self.form.addRow("NaN kind", self.quiet)
        self.form.addRow(self._show_bits)
        self.form.addRow("Hex pattern", self._raw_hex)
        self._byte_preview = QLineEdit()
        self._byte_preview.setReadOnly(True)
        self._byte_preview.setPlaceholderText("Bytes in the selected byte order")
        self._copy_bytes = QPushButton("Copy bytes")
        self._copy_bytes.setEnabled(False)
        self._copy_bytes.clicked.connect(
            lambda: QApplication.clipboard().setText(self._byte_preview.text())
        )
        self._byte_row = control_row(self._byte_preview, self._copy_bytes)
        self.form.addRow("Byte representation", self._byte_row)
        self.result_invalidated.connect(self.clear_byte_preview)
        self.result_invalidated.connect(lambda: self._copy_bytes.setEnabled(False))
        self.bit_editor = BitEditor()
        self.bit_editor.setToolTip("Raw result bits; numeric conversion uses the input above")
        self.form.addRow(self.bit_editor)
        self.form.addRow("Other number bits", self._other_bits)
        self.float_navigator = FloatNavigator()
        self.form.addRow(self.float_navigator)
        self.float_navigator.pattern_requested.connect(self.edit_pattern)
        self.result_invalidated.connect(self.float_navigator.clear)
        self.result_ready.connect(self.show_bits)
        self.bit_editor.pattern_changed.connect(self.edit_pattern)
        self._raw_hex.editingFinished.connect(self.edit_hex)
        self._raw_hex.textEdited.connect(self.invalidate_result)
        self.result_invalidated.connect(self.bit_editor.clear)
        self.result_invalidated.connect(self._other_bits.clear)
        self.data_type.currentIndexChanged.connect(self.update_controls)
        self.analysis.currentIndexChanged.connect(self.update_controls)
        self.input.textChanged.connect(self.update_controls)
        self.pattern.toggled.connect(self.update_controls)
        self.input_mode.currentIndexChanged.connect(self.update_controls)
        self.run_button.setText("Inspect")
        self.run_button.setEnabled(True)
        self.run_button.clicked.connect(self.start_calculation)
        self.input.returnPressed.connect(self.start_calculation)
        self.update_controls()
        self.field_editor = FieldEditor()
        self.field_editor.pattern_requested.connect(self.edit_pattern)
        self.field_editor.fields_changed.connect(self.highlight_fields)
        self.result_invalidated.connect(lambda: setattr(self.field_editor, "pattern", None))
        detail = QWidget(); detail.setObjectName("bitsBody"); detail_layout = QVBoxLayout(detail)
        legend = QLabel("Sign · Exponent · Fraction · byte boundaries; bit positions use LSB 0")
        legend.setWordWrap(True); detail_layout.addWidget(legend)
        for widget in (self._raw_hex, self._byte_row, self.bit_editor, self._other_bits, self.float_navigator):
            taken = self.form.takeRow(widget)
            if taken.labelItem and taken.labelItem.widget():
                taken.labelItem.widget().hide()
                taken.labelItem.widget().deleteLater()
            detail_layout.addWidget(widget)
        self.form.setRowVisible(self._show_bits, False)
        self._show_bits.setChecked(True)
        detail_layout.addWidget(self.field_editor); detail_layout.addStretch()
        self._bits_page = QScrollArea(); self._bits_page.setWidgetResizable(True); self._bits_page.setWidget(detail)
        self._bits_index = self.result_views.addTab(self._bits_page, "Bits and fields")
        self.bind_inputs()
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(150)
        self.refresh_timer.timeout.connect(self.start_calculation)
        for combo in (self.base, self.data_type, self.bit_width, self.byteorder):
            if isinstance(combo, QSpinBox):
                combo.valueChanged.connect(lambda: self.refresh_timer.start())
            else:
                combo.currentIndexChanged.connect(lambda: self.refresh_timer.start())
        self.float_rounding.currentIndexChanged.connect(self.refresh_arithmetic)
        self.float_operation.currentIndexChanged.connect(self.refresh_arithmetic)
        for checkbox in (self.signed, self.pattern):
            checkbox.toggled.connect(lambda: self.refresh_timer.start())

    def refresh_arithmetic(self) -> None:
        if self.analysis.currentText() == "Floating-point arithmetic":
            self.refresh_timer.start()

    def update_controls(self) -> None:
        arithmetic = self.analysis.currentText() == "Floating-point arithmetic"
        if arithmetic and self.data_type.currentText() == "integer":
            self.data_type.setCurrentText("binary32")
        self.form.setRowVisible(self.float_operation, arithmetic)
        self.form.setRowVisible(self.float_rounding, arithmetic)
        integer = self.data_type.currentText() == "integer"
        comparison = self.analysis.currentText() in ("Format comparison", "Type comparison")
        numeric = self.analysis.currentText() == "Numeric comparison"
        self.form.setRowVisible(self.other_input, numeric or arithmetic)
        self.form.setRowVisible(self._numeric_transfer, numeric)
        self._other_bits.setVisible( numeric and self._show_bits.isChecked())
        self.bit_editor.read_only = numeric or arithmetic
        raw = self.pattern.isChecked() and not comparison
        self.bit_width.setEnabled(integer and not comparison)
        self.signed.setEnabled(integer and not comparison)
        self.pattern.setEnabled(not comparison)
        self.data_type.setEnabled(not comparison)
        mode_row = self.input_mode.parentWidget()
        if mode_row is not None:
            self.form.setRowVisible(mode_row, not arithmetic or raw)
        needs_base = raw or self.input_mode.currentText() == "Number"
        self._base_label.setVisible(needs_base)
        self.base.setVisible(needs_base)
        self._width_label.setVisible(integer and not comparison)
        self.bit_width.setVisible(integer and not comparison)
        self.signed.setVisible(integer and not comparison)
        byte_input = self.input_mode.currentText() == "Byte array"
        self.input_mode.setEnabled(not raw and not arithmetic or byte_input)
        self.pattern.setEnabled(not comparison and not byte_input)
        if byte_input:
            self.base.setVisible(False)
            self._base_label.setVisible(False)
        if arithmetic and not raw:
            self.input_mode.setCurrentText("Expression")
        self.base.setEnabled(raw or self.input_mode.currentText() == "Number")
        nan = self.input.text().strip().lower().lstrip("+-") == "nan"
        special = self._show_special.isChecked() or nan
        self.form.setRowVisible(self._show_bits, False)
        self._raw_hex.setVisible( not comparison and not numeric and not arithmetic
            and self._show_bits.isChecked()
        )
        self.bit_editor.setVisible( not comparison and self._show_bits.isChecked())
        self._byte_row.setVisible( not comparison and not numeric and bool(self._byte_preview.text())
        )
        self.float_navigator.setVisible( not integer and not comparison and not numeric and not arithmetic
            and self._show_bits.isChecked()
        )
        self.form.setRowVisible(self._show_special, not integer and not raw
                                and not comparison and not numeric and not arithmetic)
        self.form.setRowVisible(
            self.negative_zero, not integer and not raw and special
            and not numeric and not comparison and not arithmetic
        )
        self.form.setRowVisible(
            self.payload, not integer and not raw and special and not comparison
            and not numeric and not arithmetic
        )
        self.form.setRowVisible(
            self.quiet, not integer and not raw and special and not comparison
            and not numeric and not arithmetic
        )
        if not integer and not comparison:
            self.bit_width.setValue(IEEEFormat[self.data_type.currentText().upper()].bit_width)

    def set_result(self, report: dict[str, object], text: str | None = None) -> None:
        bits = report.get("bits")
        if isinstance(bits, str):
            try:
                from radixscope.numeric_tools import validate_fields
                fields = self.field_editor.definitions()
                validate_fields(fields, len(bits))
                if fields:
                    report["bit_fields"] = [dict(name=f.name, offset=f.offset, width=f.width,
                        signed=f.signed, value=str(f.extract(int(bits,2),len(bits)))) for f in fields]
                    text = None
            except ValueError:
                pass
        super().set_result(report, text)
        rows = report.get("type_comparison", report.get("comparison"))
        numeric = report.get("numeric_comparison")
        if isinstance(numeric, dict):
            changed = report.get("changed_positions", [])
            positions = {p for p in changed if isinstance(p, int)} if (
                isinstance(changed, list)
            ) else set()
            for key, editor in (("left_representation", self.bit_editor),
                                ("right_representation", self._other_bits)):
                item = report.get(key)
                if isinstance(item, dict) and isinstance(item.get("bits"), str):
                    bits = item["bits"]
                    editor.set_pattern(int(bits, 2), len(bits), changed=positions)
                else:
                    editor.clear()
        self._comparison_rows = [row for row in rows if isinstance(row, dict)] if (
            isinstance(rows, list)
        ) else []
        if not self._comparison_rows:
            return
        columns = ["format", "hexadecimal", "exact", "absolute_error", "relative_error",
                   "error_ulps", "effective_significand_bits", "classification",
                   "double_rounding_via_binary32", "double_rounding_via_binary64"]
        if "type_comparison" in report:
            columns = ["type", "fits", "range", "value", "wrapped", "hexadecimal", "error", "precision"]
        self._comparison_columns = columns
        self.result_table.setColumnCount(len(columns))
        self.result_table.setHorizontalHeaderLabels([key.replace("_", " ") for key in columns])
        self.result_table.setRowCount(len(self._comparison_rows))
        for row_index, row in enumerate(self._comparison_rows):
            for column, key in enumerate(columns):
                item = QTableWidgetItem(str(row.get(key)))
                if key == "classification" or isinstance(row.get(key), bool):
                    item.setData(UI_TEXT_ROLE, str(row.get(key)))
                self.result_table.setItem(row_index, column, item)
        self.result_table.resizeColumnsToContents()
        for column in range(self.result_table.columnCount()):
            self.result_table.setColumnWidth(column, min(260, max(90, self.result_table.columnWidth(column))))
        self.result_table.selectRow(0)
        self.result_views.setCurrentWidget(self.result_table.parentWidget())
        self.filter_results()
        self.translate_ui()

    def copy_selected(self) -> None:
        if not self._comparison_rows:
            super().copy_selected()
            return
        rows = sorted({index.row() for index in self.result_table.selectedIndexes()})
        QApplication.clipboard().setText("\n".join(
            "\t".join(str(self._comparison_rows[row].get(key)) for key in self._comparison_columns)
            for row in rows
        ))

    def request_transfer(self) -> None:
        report = self.current_report()
        if report is not None and isinstance(report.get("numeric_comparison"), dict):
            numeric = report["numeric_comparison"]
            assert isinstance(numeric, dict)
            side = "right" if self._numeric_transfer.currentIndex() == 1 else "left"
            selected = report.get(side + "_representation") if (
                self._transfer_mode.currentIndex()
            ) else (
                numeric.get(side)
            )
            if isinstance(selected, dict):
                self.transfer_requested.emit(
                    self._destination.currentText(), self._transfer_mode.currentIndex() == 1,
                    selected,
                )
            return
        if self._comparison_rows and "type" in self._comparison_rows[0]:
            row = max(0, self.result_table.currentRow())
            item = self._comparison_rows[row]
            raw = self._transfer_mode.currentIndex() == 1
            if raw and item.get("bits"):
                self.transfer_requested.emit(self._destination.currentText(), True, item)
            elif item.get("value") is not None:
                try:
                    from radixscope.core import parse_number
                    exact = parse_number(str(item["value"]), 10)
                    self.transfer_requested.emit(self._destination.currentText(), False, {"exact": str(exact)})
                except ValueError:
                    self.status.setText("This result has no finite numeric value; send its raw bits")
                    self.translate_ui()
            return
        if not self._comparison_rows:
            super().request_transfer()
            return
        row = max(0, self.result_table.currentRow())
        self.transfer_requested.emit(
            self._destination.currentText(), self._transfer_mode.currentIndex() == 1,
            self._comparison_rows[row],
        )

    def clear_byte_preview(self) -> None:
        self._byte_preview.clear()
        self._byte_row.setVisible( False)

    def show_bits(self, title: str, report: dict[str, object]) -> None:
        value = report.get("bytes")
        self._byte_preview.setText(str(value) if value is not None else "")
        self._copy_bytes.setEnabled(bool(self._byte_preview.text()))
        self._byte_row.setVisible(
            bool(self._byte_preview.text())
            and self.analysis.currentText() not in ("Format comparison", "Numeric comparison"),
        )
        bits = report.get("bits")
        if not isinstance(bits, str):
            self.field_editor.pattern = None
            self.bit_editor.clear()
            self.float_navigator.clear()
            self._raw_hex.clear()
            return
        if isinstance(bits, str):
            width = len(bits)
            fields = {}
            if self.data_type.currentText() != "integer":
                fraction = IEEEFormat[self.data_type.currentText().upper()].fraction_width
                fields = {"sign": (width - 1, width - 1),
                          "exponent": (fraction, width - 2), "fraction": (0, fraction - 1)}
                self.float_navigator.set_value(decode_ieee754(
                    int(bits, 2), self.data_type.currentText()
                ))
            elif self.signed.isChecked():
                fields = {"sign": (width - 1, width - 1)}
            self.bit_editor.set_pattern(int(bits, 2), width, fields)
            self.field_editor.set_pattern(int(bits, 2), width)
            self.highlight_fields()
            blocker = QSignalBlocker(self._raw_hex)
            self._raw_hex.setText(format(int(bits, 2), f"0{(width + 3) // 4}X"))
            del blocker

    def highlight_fields(self) -> None:
        if self.bit_editor.pattern is None:
            return
        from radixscope.numeric_tools import validate_fields
        try:
            fields = self.field_editor.definitions()
            validate_fields(fields, self.bit_editor.bit_count)
        except ValueError:
            return
        changed = set()
        for field in fields:
            changed.update(range(field.offset, field.offset + field.width))
        self.bit_editor.set_pattern(self.bit_editor.pattern, self.bit_editor.bit_count,
                                    self.bit_editor.fields, changed=changed)

    def snapshot(self) -> dict[str, object]:
        state = super().snapshot()
        state["named_fields"] = self.field_editor.snapshot()
        return state

    def edit_hex(self) -> None:
        if self.analysis.currentText() != "Number representation" or not self._raw_hex.isModified():
            return
        try:
            self.edit_pattern(parse_integer(self._raw_hex.text().replace(" ", ""), 16).numerator)
        except (ValueError, TypeError) as error:
            self.invalidate_result()
            self.set_error(str(error))

    def edit_pattern(self, pattern: int) -> None:
        self.refresh_timer.stop()
        self.invalidate_result()
        self._comparison_rows = []
        blockers = [QSignalBlocker(widget) for widget in (
            self.input, self.pattern, self.input_mode, self.analysis
        )]
        self.input.setText(format_integer(ExactValue(pattern), self.base.value()))
        self.pattern.setChecked(True)
        self.input_mode.setCurrentText("Number")
        self.analysis.setCurrentText("Number representation")
        del blockers
        try:
            report = inspection_report(inspect_number(
                self.input.text(), base=self.base.value(), width=self.bit_width.value(),
                signed=self.signed.isChecked(), data_type=self.data_type.currentText(),
                raw=True, byteorder=self.byteorder.currentText(),
            ))
            report["input"] = self.input.text()
            self.set_result(report)
        except (ValueError, TypeError) as error:
            self.set_error(str(error))

    def start_calculation(self) -> None:
        self.refresh_timer.stop()
        super().start_calculation()

    def restore_state(self, state: dict[str, object]) -> None:
        super().restore_state(state)
        self.update_controls()
        self.refresh_timer.stop()
        self.field_editor.restore(state.get("named_fields", []))

    def cancel_calculation(self) -> None:
        if hasattr(self, "refresh_timer"):
            self.refresh_timer.stop()
        super().cancel_calculation()
