"""Named LSB-based fields with explicit validation and atomic editing."""
from dataclasses import asdict
from PySide6.QtCore import Signal, Qt, QSignalBlocker
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)
from radixscope.numeric_tools import BitField, validate_fields
from radixscope.gui.i18n import localize


class FieldEditor(QWidget):
    pattern_requested = Signal(object)
    fields_changed = Signal()

    def __init__(self):
        super().__init__()
        self.pattern = None; self.width = 0
        layout = QVBoxLayout(self); layout.setContentsMargins(0, 0, 0, 0)
        caption = QLabel('Bit fields · offsets count from LSB 0; overlapping fields are rejected')
        caption.setWordWrap(True); layout.addWidget(caption)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(['Name', 'Offset', 'Width', 'Signed', 'Value'])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False); self.table.setMinimumHeight(150)
        self.table.setColumnWidth(0, 110)
        for col in (1, 2, 3): self.table.setColumnWidth(col, 65)
        layout.addWidget(self.table)
        row = QHBoxLayout(); add = QPushButton('Add field'); remove = QPushButton('Remove field')
        apply = QPushButton('Apply field values')
        add.clicked.connect(self.add_field); remove.clicked.connect(self.remove_field); apply.clicked.connect(self.apply_values)
        for button in (add, remove, apply): row.addWidget(button)
        layout.addLayout(row)
        self.error = QLabel(); self.error.setWordWrap(True); self.error.setObjectName('error');layout.addWidget(self.error)
        self.table.cellChanged.connect(lambda row,col: self.changed() if col != 4 else None)

    def add_field(self):
        if self.table.rowCount() >= 64: return
        blocker = QSignalBlocker(self.table); row = self.table.rowCount();self.table.insertRow(row)
        for col, value in enumerate([f'field{row + 1}', '0', '1', '', '0']):
            item = QTableWidgetItem(value)
            if col == 3:
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
            self.table.setItem(row, col, item)
        del blocker
        self.changed()

    def remove_field(self):
        row = self.table.currentRow()
        if row >= 0: self.table.removeRow(row); self.changed()

    def definitions(self):
        result = []
        for row in range(self.table.rowCount()):
            result.append(BitField(self.table.item(row,0).text(), int(self.table.item(row,1).text()),
                                   int(self.table.item(row,2).text()),
                                   self.table.item(row,3).checkState() == Qt.CheckState.Checked))
        return result

    def changed(self):
        self.error.clear()
        try:
            fields = self.definitions()
            validate_fields(fields, self.width or 4096)
            self.fields_changed.emit()
            self.update_values()
        except ValueError as error: self.error.setText(str(error))
        localize(self)

    def update_values(self):
        if self.pattern is None: return
        fields = self.definitions(); validate_fields(fields, self.width)
        blocker = QSignalBlocker(self.table)
        for row, field in enumerate(fields): self.table.item(row,4).setText(str(field.extract(self.pattern,self.width)))
        del blocker

    def set_pattern(self, pattern, width):
        self.pattern = pattern; self.width = width
        try:
            self.update_values();self.error.clear()
        except ValueError as error:self.error.setText(str(error));localize(self)

    def apply_values(self):
        if self.pattern is None: return
        try:
            fields = self.definitions();validate_fields(fields,self.width)
            pattern = self.pattern
            for row, field in enumerate(fields):
                pattern = field.replace(pattern,int(self.table.item(row,4).text()),self.width)
            self.error.clear();self.pattern_requested.emit(pattern)
        except ValueError as error:self.error.setText(str(error));localize(self)

    def snapshot(self):
        try: return [asdict(f) for f in self.definitions()]
        except ValueError: return []

    def restore(self, state):
        if not isinstance(state,list) or len(state)>64:return
        blocker = QSignalBlocker(self.table);self.table.setRowCount(0)
        for definition in state:
            if not isinstance(definition,dict):continue
            try:field=BitField(**definition);field.validate(4096)
            except (ValueError,TypeError):continue
            row=self.table.rowCount();self.table.insertRow(row)
            for col,value in enumerate([field.name,str(field.offset),str(field.width),'','0']):
                item=QTableWidgetItem(value)
                if col==3:
                    item.setFlags(Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(Qt.CheckState.Checked if field.signed else Qt.CheckState.Unchecked)
                self.table.setItem(row,col,item)
        del blocker
