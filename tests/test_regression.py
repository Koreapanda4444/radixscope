"""Cross-checks independent of the presentation implementation."""
import math
import random
import struct
import unittest
from radixscope.core import ExactValue, parse_number, evaluate_expression, encode_ieee754, decode_ieee754, IEEEFormat
from radixscope.core.formatting import format_exact, format_rounded, RoundingMode
from radixscope.calculations import calculate


class RegressionTests(unittest.TestCase):
    def test_radix_rational_roundtrips(self):
        rng=random.Random(417)
        for _ in range(500):
            value=ExactValue(rng.randint(-10000,10000),rng.randint(1,150))
            base=rng.randint(2,36)
            self.assertEqual(parse_number(format_exact(value,base),base),value)

    def test_float_encodings_against_struct(self):
        rng=random.Random(812)
        for fmt,code in ((IEEEFormat.BINARY16,'>e'),(IEEEFormat.BINARY32,'>f'),(IEEEFormat.BINARY64,'>d')):
            for _ in range(1000):
                value=struct.unpack('>d',rng.getrandbits(64).to_bytes(8,'big'))[0]
                if not math.isfinite(value):continue
                try:expected=int.from_bytes(struct.pack(code,value),'big')
                except OverflowError:
                    expected=(int(value<0)<<(fmt.bit_width-1))|(((1<<fmt.exponent_width)-1)<<fmt.fraction_width)
                self.assertEqual(encode_ieee754(value,fmt).pattern,expected)

    def test_all_16bit_finite_patterns(self):
        for fmt in (IEEEFormat.BINARY16,IEEEFormat.BFLOAT16):
            for pattern in range(65536):
                decoded=decode_ieee754(pattern,fmt)
                exact=decoded.exact
                if exact is not None:
                    self.assertEqual(encode_ieee754(exact,fmt,negative_zero=exact.numerator==0 and bool(decoded.sign_bit)).pattern,pattern)

    def test_rounding_and_exact_expression(self):
        expected={'truncate':'-2','half-up':'-3','half-even':'-2','floor':'-3','ceiling':'-2'}
        for mode in RoundingMode:self.assertEqual(format_rounded(ExactValue(-5,2),10,0,mode),expected[mode.value])
        self.assertEqual(evaluate_expression('(0xFF & 0x0F) << 2'),ExactValue(60))

    def test_integer_overflow_width_comparison(self):
        state=dict(input='255',calculation_mode='Fixed-width integer',base=10,bit_width=8,signed=False,
                   pattern=False,byteorder='big',operation='add',operand='1',extract=False,compare_widths=True)
        report=calculate('Calculation',state)
        self.assertTrue(report['overflowed']);self.assertEqual(report['value'],0)
        self.assertEqual(report['width_comparison'][1]['value'],256)
