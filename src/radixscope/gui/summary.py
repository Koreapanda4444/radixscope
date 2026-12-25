"""Compact result views and reusable output formatting controls."""
from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QFormLayout, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)
from radixscope.gui.i18n import LocalizedComboBox, localize, tr
from radixscope.numeric_tools import DisplayFormat


class DisplayOptions(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.prefix = QCheckBox('Radix prefix')
        self.lower = QCheckBox('Lowercase digits')
        self.trim = QCheckBox('Trim trailing zeros')
        self.group = QSpinBox(); self.group.setRange(0, 8)
        self.group.setSpecialValueText('No grouping')
        self.separator = LocalizedComboBox(); self.separator.addItems(['Space', 'Underscore', 'Comma'])
        layout = QFormLayout(self); layout.setContentsMargins(0, 0, 0, 0)
        layout.addRow(self.prefix, self.lower)
        layout.addRow('Digit group size', self.group)
        layout.addRow('Separator', self.separator)
        layout.addRow(self.trim)
        for c in (self.prefix, self.lower, self.trim): c.toggled.connect(self.changed)
        self.group.valueChanged.connect(self.changed)
        self.separator.currentIndexChanged.connect(self.changed)

    def options(self):
        return DisplayFormat(self.prefix.isChecked(), self.lower.isChecked(), self.group.value(),
                             [' ', '_', ','][self.separator.currentIndex()], self.trim.isChecked())

    def snapshot(self):
        return dict(prefix=self.prefix.isChecked(), lowercase=self.lower.isChecked(),
                    trim_zeros=self.trim.isChecked(), group=self.group.value(),
                    separator=self.separator.currentIndex())

    def restore(self, state):
        if not isinstance(state, dict): return
        from PySide6.QtCore import QSignalBlocker
        blockers = [QSignalBlocker(w) for w in (self.prefix, self.lower, self.trim, self.group, self.separator)]
        self.prefix.setChecked(state.get('prefix') is True)
        self.lower.setChecked(state.get('lowercase') is True)
        self.trim.setChecked(state.get('trim_zeros') is True)
        g = state.get('group', 0); s = state.get('separator', 0)
        self.group.setValue(g if type(g) is int and 0 <= g <= 8 else 0)
        self.separator.setCurrentIndex(s if type(s) is int and 0 <= s <= 2 else 0)
        del blockers


class ResultSummary(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True); self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.body = QWidget(); self.body.setObjectName("summaryBody"); self.layout_ = QVBoxLayout(self.body)
        self.layout_.setContentsMargins(12, 14, 12, 12); self.layout_.setSpacing(10)
        self.setWidget(self.body)
        self.set_report({})

    def clear(self):
        while self.layout_.count():
            item = self.layout_.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        self.layout_.addStretch()

    def row(self, name, canonical, display=None, hero=False):
        panel = QWidget(); panel.setObjectName('resultCard')
        layout = QVBoxLayout(panel); layout.setContentsMargins(12, 10, 12, 10)
        label = QLabel(name); label.setObjectName('resultLabel'); layout.addWidget(label)
        line = QHBoxLayout()
        value = QLineEdit(str(canonical) if display is None else str(display))
        value.setReadOnly(True); value.setObjectName('heroValue' if hero else 'resultValue')
        value.setCursorPosition(0); value.setAccessibleName(name)
        copy = QPushButton('Copy'); copy.setMaximumWidth(80)
        copy.setToolTip('Copy canonical value')
        copy.clicked.connect(lambda: QApplication.clipboard().setText(str(canonical)))
        line.addWidget(value, 1); line.addWidget(copy); layout.addLayout(line)
        self.layout_.insertWidget(self.layout_.count() - 1, panel)

    def set_report(self, report, options=None):
        self.clear(); options = options or DisplayFormat()
        exact = report.get('exact', report.get('value', report.get('source_exact')))
        if report.get('source_exact') is not None:
            self.row('Exact input value', report['source_exact'])
        if exact is not None:
            self.row('Represented value' if report.get('format') else 'Exact value', exact, hero=True)
        for key, label in [('exact_result', 'Mathematical result'), ('overflowed', 'Overflow'),
                           ('representation_error', 'Representation error'), ('selected_width_error','Selected width error')]:
            if key in report: self.row(label, report[key], tr(str(report[key])))
        for key, label in [('hexadecimal','Hex pattern'), ('bytes','Byte representation'),
                           ('classification','Classification'), ('absolute_error','Absolute error'),
                           ('relative_error','Relative error'), ('ulp','ULP'), ('error_ulps','Error in ULPs')]:
            if key in report: self.row(label, report[key], tr(str(report[key])))
        fields = report.get('field_bits')
        if isinstance(fields, dict):
            self.row('IEEE fields', ' | '.join(str(fields.get(key,'')) for key in ('sign','exponent','fraction')))
        outputs = report.get('outputs', {})
        if isinstance(outputs, dict):
            for base, text in outputs.items():
                canonical = text
                if "…" in str(text) and exact is not None:
                    from radixscope.core import parse_number, format_integer, ExactValue
                    value = parse_number(str(exact), 10)
                    canonical = format_integer(ExactValue(value.numerator), int(base)) + "/" + format_integer(ExactValue(value.denominator), int(base))
                self.row('Base ' + str(base), canonical, options.apply(str(text), int(base)))
        comparison = report.get('numeric_comparison')
        if isinstance(comparison, dict):
            for key in ('relation','difference','absolute_difference'):
                if key in comparison: self.row(key.replace('_',' ').capitalize(), comparison[key])
        if not report:
            label = QLabel('Enter a value and run a calculation')
            label.setWordWrap(True); self.layout_.insertWidget(0, label)
        elif exact is None and not outputs and not fields and not comparison:
            label = QLabel('Detailed analysis is available in Results and Text report')
            label.setWordWrap(True); self.layout_.insertWidget(0, label)
        localize(self)
