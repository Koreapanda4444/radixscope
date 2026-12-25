from pathlib import Path
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
    QTableWidget, QTableWidgetItem, QVBoxLayout)
from radixscope.gui.i18n import LocalizedComboBox, localize, tr
from radixscope.imports import read_import


class ImportDialog(QDialog):
    def __init__(self, path: Path, parent=None):
        super().__init__(parent)
        self.path = path; self.data = None; self.selection = None
        self.setWindowTitle('Import numbers');self.resize(720, 500)
        layout = QVBoxLayout(self); form = QFormLayout()
        self.encoding = LocalizedComboBox();self.encoding.addItems(['UTF-8', 'UTF-16', 'CP949', 'Latin-1'])
        self.delimiter = LocalizedComboBox();self.delimiter.addItems(['Comma', 'Semicolon', 'Tab', 'Pipe'])
        self.header = QCheckBox('First record is a header');self.header.setChecked(path.suffix.lower()=='.csv')
        self.column = LocalizedComboBox()
        form.addRow('Encoding',self.encoding);form.addRow('Delimiter',self.delimiter)
        form.addRow(self.header);form.addRow('Column',self.column);layout.addLayout(form)
        self.preview = QTableWidget();self.preview.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.preview,1)
        self.error = QLabel();self.error.setWordWrap(True);self.error.setObjectName('error');layout.addWidget(self.error)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept_selection);self.buttons.rejected.connect(self.reject);layout.addWidget(self.buttons)
        self.encoding.currentIndexChanged.connect(self.reload);self.delimiter.currentIndexChanged.connect(self.reload)
        self.header.toggled.connect(self.refresh_preview);self.column.currentIndexChanged.connect(self.validate_selection)
        self.reload();localize(self)

    def reload(self):
        try:
            self.data=read_import(self.path,['utf-8-sig','utf-16','cp949','latin-1'][self.encoding.currentIndex()],
                                  [',',';','\t','|'][self.delimiter.currentIndex()])
            self.error.clear();self.refresh_preview()
        except (OSError,ValueError,UnicodeError) as error:
            self.data=None;self.error.setText(str(error));self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        localize(self)

    def refresh_preview(self):
        if self.data is None:return
        from PySide6.QtCore import QSignalBlocker
        old=self.column.currentIndex();blocker=QSignalBlocker(self.column);self.column.clear()
        count=max(len(row) for row in self.data.rows)
        labels=[str(i+1) for i in range(count)]
        if self.header.isChecked():labels=[self.data.rows[0][i] if i<len(self.data.rows[0]) else str(i+1) for i in range(count)]
        for i,label in enumerate(labels): self.column.addItem(str(i+1)+' · '+label)
        self.column.setCurrentIndex(max(0,min(old,count-1)));del blocker
        start=1 if self.header.isChecked() else 0
        rows=self.data.rows[start:start+20];self.preview.setColumnCount(count);self.preview.setRowCount(len(rows))
        self.preview.setHorizontalHeaderLabels(labels)
        for r,row in enumerate(rows):
            self.preview.setVerticalHeaderItem(r,QTableWidgetItem(str(self.data.lines[start+r])))
            for c,value in enumerate(row):self.preview.setItem(r,c,QTableWidgetItem(value[:300]))
        self.preview.resizeColumnsToContents();self.validate_selection()

    def validate_selection(self):
        self.selection=None
        if self.data is not None:
            try:
                self.selection=self.data.column(self.column.currentIndex(),self.header.isChecked());self.error.clear()
            except ValueError as error:self.error.setText(str(error))
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(self.selection is not None)
        localize(self)

    def accept_selection(self):
        self.validate_selection()
        if self.selection is not None:self.accept()
