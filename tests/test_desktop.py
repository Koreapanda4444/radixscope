import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import tempfile
import time
import unittest
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from radixscope.gui.app import create_application, MainWindow
from radixscope.gui.import_dialog import ImportDialog
from radixscope.settings import SettingsStore
from radixscope.exports import report_csv


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.app = create_application()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = SettingsStore(Path(self.temp.name) / 'state.json')
        self.window = MainWindow(self.store); self.window.show(); self.app.processEvents()

    def tearDown(self):
        self.window.close(); self.app.processEvents(); self.temp.cleanup()

    def wait_result(self, workspace, timeout=4):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.app.processEvents()
            if workspace.job is None and workspace.current_report() is not None:
                return workspace.current_report()
            time.sleep(.01)
        self.fail('No result: ' + workspace.error.text())

    def test_all_workspaces_and_language_theme_preserve_data(self):
        for index, workspace in enumerate(self.window.workspaces):
            self.window.tabs.setCurrentIndex(index)
            workspace.run_button.click();self.wait_result(workspace)
        before = [(ws.snapshot(), ws.current_report()) for ws in self.window.workspaces]
        for language in ('ko', 'en', 'ko', 'en'):
            self.store.preferences['language'] = language;self.window.apply_language()
            for theme in ('Dark','Light','System'):
                self.store.preferences['theme']=theme;self.window.apply_theme();self.app.processEvents()
                self.assertEqual(before, [(ws.snapshot(),ws.current_report()) for ws in self.window.workspaces])
        for size in ((640,480),(900,650),(1220,800)):
            self.window.resize(*size);self.app.processEvents()
            for ws in self.window.workspaces:
                self.window.tabs.setCurrentWidget(ws);self.app.processEvents()
                self.assertTrue(ws.run_button.isVisible())
                self.assertGreater(ws.result_views.height(),75)

    def test_live_history_stale_results_and_manual(self):
        ws=self.window.workspaces[0]
        ws.live_conversion.setChecked(True);ws.input.setText('256')
        report=self.wait_result(ws)
        self.assertEqual(report['exact'],'256');self.assertEqual(self.store.history,[])
        ws.input.setText('257');self.assertIsNone(ws.current_report())
        self.assertEqual(self.wait_result(ws)['exact'],'257')
        ws.calculate();self.wait_result(ws);self.assertEqual(len(self.store.history),1)
        ws._display_options.prefix.setChecked(True)
        ws._display_options.lower.setChecked(True)
        self.assertEqual(ws.current_report()['outputs']['16'],'101')
        ws.input.setText('1e400000');self.app.processEvents()
        ws.cancel_calculation();self.assertIsNone(ws.job)

    def test_byte_input_signed_zero_and_bitfield_apply(self):
        ws=self.window.workspaces[2];self.window.tabs.setCurrentWidget(ws)
        ws.input_mode.setCurrentText('Byte array');ws.data_type.setCurrentText('binary32')
        ws.input.setText('00 00 00 80');ws.byteorder.setCurrentText('little');ws.start_calculation()
        report=self.wait_result(ws)
        self.assertEqual(report['hexadecimal'],'80000000');self.assertEqual(report['sign'],1)
        ws.data_type.setCurrentText('integer');ws.bit_width.setValue(16);ws.input.setText('F5 00');ws.start_calculation()
        self.wait_result(ws)
        ws.field_editor.add_field();t=ws.field_editor.table
        t.item(0,1).setText('4');t.item(0,2).setText('4');t.item(0,3).setCheckState(Qt.CheckState.Checked)
        t.item(0,4).setText('-8');ws.field_editor.apply_values()
        self.assertEqual(ws.current_report()['hexadecimal'],'0085')
        self.assertEqual(ws.current_report()['bit_fields'][0]['value'],'-8')
        state=ws.snapshot();ws.restore_state(state);self.assertEqual(ws.snapshot()['named_fields'],state['named_fields'])

    def test_batch_import_sort_copy_filter_and_export(self):
        path=Path(self.temp.name)/'input.csv';path.write_text('\ufeffname,value\na,255\nb,BAD\nc,10\n',encoding='utf-8')
        dialog=ImportDialog(path,self.window);dialog.column.setCurrentIndex(1);dialog.accept_selection()
        content,lines=dialog.selection
        ws=self.window.workspaces[3];ws.input.setPlainText(content);ws._source_lines=lines
        ws.row_limit.setValue(2);ws.start_calculation();report=self.wait_result(ws)
        self.assertEqual([r['line'] for r in report['rows']],[2,3,4])
        self.assertEqual([r['status'] for r in report['rows']],['Complete','Error','Unprocessed'])
        ws.result_table.sortItems(0,Qt.SortOrder.DescendingOrder);ws.result_table.selectRow(0);ws.copy_selected()
        self.assertIn('Unprocessed',self.app.clipboard().text())
        ws._row_filter.setCurrentText('Error')
        visible=[i for i in range(3) if not ws.result_table.isRowHidden(i)]
        self.assertEqual(len(visible),1)
        self.assertEqual(ws._rows[ws.source_row(visible[0])]['input'],'BAD')
        self.assertIn('Unprocessed',report_csv(report))
        ws._display_options.trim.setChecked(True)
        self.assertEqual(report['rows'][0]['outputs']['10'],'255.0000000000000000')
        ws.input.setPlainText('20');self.assertEqual(ws._source_lines,[])

    def test_bit_digits_remain_digits_and_summary_copy_translates(self):
        ws=self.window.workspaces[2];ws.data_type.setCurrentText('binary32')
        ws.input.setText('0.1');ws.start_calculation();self.wait_result(ws)
        for language in ('ko','en','ko','en'):
            self.store.preferences['language']=language;self.window.apply_language()
            self.assertTrue(all(button.text() in ('0','1') for button in ws.bit_editor.buttons.values()))
        self.assertFalse(ws._show_bits.isVisible())

    def test_type_comparison_and_format_comparison(self):
        ws=self.window.workspaces[2];ws.analysis.setCurrentText('Type comparison')
        ws.input.setText('1/3');ws.start_calculation();report=self.wait_result(ws)
        self.assertTrue(all(not row['fits'] for row in report['type_comparison']))
        ws.analysis.setCurrentText('Format comparison');ws.start_calculation()
        self.assertEqual(len(self.wait_result(ws)['comparison']),4)


if __name__=='__main__':unittest.main()
