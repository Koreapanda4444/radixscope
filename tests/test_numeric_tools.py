import tempfile
import unittest
from pathlib import Path
from radixscope.numeric_tools import BitField, DisplayFormat, compare_types, parse_byte_array, validate_fields
from radixscope.imports import read_import
from radixscope.core import ExactValue


class NumericToolsTests(unittest.TestCase):
    def test_byte_orders_and_widths(self):
        self.assertEqual(parse_byte_array('0xFF, 00', 16, 'little'), 255)
        self.assertEqual(parse_byte_array('FF:00', 16, 'big'), 65280)
        for text, width in [('FF', 16), ('GG FF', 16), ('FF', 7), ('F', 8)]:
            with self.assertRaises(ValueError): parse_byte_array(text, width, 'big')

    def test_signed_field_edit_preserves_other_bits(self):
        f = BitField('signed', 4, 4, True)
        self.assertEqual(f.extract(0xF5, 8), -1)
        self.assertEqual(f.replace(0xF5, -8, 8), 0x85)
        with self.assertRaises(ValueError): validate_fields([f, BitField('other', 3, 2)], 8)
        with self.assertRaises(ValueError): f.replace(0, 8, 8)

    def test_format_is_presentation_only(self):
        f = DisplayFormat(True, True, 4, '_', True)
        self.assertEqual(f.apply('-ABCD1234.000', 16), '-0xabcd_1234')
        self.assertEqual(f.apply('0.(30)', 10), '10#0.(30)')

    def test_type_comparison(self):
        rows = {r['type']: r for r in compare_types(ExactValue(255), 12)}
        self.assertFalse(rows['int8']['fits'])
        self.assertEqual(rows['int8']['wrapped'], '-1')
        self.assertTrue(rows['uint8']['fits'])
        self.assertIn('uint12', rows)
        self.assertEqual(rows['binary16']['error'], '0')

    def test_import_bom_csv_quoted_header_and_lines(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'numbers.csv'
            p.write_text('\ufeffname,value\n"a,b",255\nx,1/3\n', encoding='utf-8')
            data = read_import(p)
            self.assertEqual(data.column(1, True), ('255\n1/3', [2, 3]))
            p.write_text('a,b\n1\n', encoding='utf-8')
            with self.assertRaises(ValueError): read_import(p).column(1, True)


if __name__ == '__main__': unittest.main()
