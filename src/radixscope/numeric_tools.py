"""Presentation and representation helpers; all arithmetic uses the existing Core."""
import re
from dataclasses import dataclass

from radixscope.core import ExactValue, FixedWidthInteger, IEEEFormat, encode_ieee754


@dataclass(frozen=True)
class DisplayFormat:
    prefix: bool = False
    lowercase: bool = False
    group: int = 0
    separator: str = " "
    trim_zeros: bool = False

    def apply(self, text: str, base: int) -> str:
        # Only decorate canonical radix strings, never expressions or exact ratios.
        sign = "-" if text.startswith("-") else ""
        body = text[len(sign):]
        integer, dot, fraction = body.partition(".")
        if self.trim_zeros and dot and "(" not in fraction and "…" not in fraction:
            fraction = fraction.rstrip("0")
            dot = "." if fraction else ""
        if self.group > 0:
            integer = self.separator.join(reversed([
                integer[max(0, end - self.group):end]
                for end in range(len(integer), 0, -self.group)
            ]))
        body = integer + dot + fraction
        if self.lowercase:
            body = body.lower()
        prefix = ({2: "0b", 8: "0o", 16: "0x"}.get(base, f"{base}#")
                  if self.prefix else "")
        return sign + prefix + body


def parse_byte_array(text: str, width: int, byteorder: str) -> int:
    if not 1 <= width <= 4096:
        raise ValueError("Byte input width must be between 1 and 4096")
    if byteorder not in ("big", "little"):
        raise ValueError("Byte order must be big or little")
    if len(text) > 4096:
        raise ValueError("Byte input is too long")
    tokens = re.split(r"[\s,:;\-]+", text.strip())
    if not tokens or any(not re.fullmatch(r"(?:0[xX])?[0-9a-fA-F]{2}", t) for t in tokens):
        raise ValueError("Enter two hex digits per byte, separated by spaces, commas, colons or dashes")
    data = bytes(int(t, 16) for t in tokens)
    if len(data) != (width + 7) // 8:
        raise ValueError("Byte count does not match the selected width")
    pattern = int.from_bytes(data, byteorder)
    if pattern >= 1 << width:
        raise ValueError("Unused high bits must be zero")
    return pattern


@dataclass(frozen=True)
class BitField:
    name: str
    offset: int
    width: int
    signed: bool = False

    def validate(self, total: int) -> None:
        if not isinstance(self.name, str) or not self.name.strip() or len(self.name) > 80:
            raise ValueError("Field name must contain 1–80 characters")
        if type(self.signed) is not bool:
            raise ValueError("Field signedness must be a boolean")
        if type(self.offset) is not int or type(self.width) is not int or not (
            self.offset >= 0 and self.width > 0 and self.offset + self.width <= total
        ):
            raise ValueError("Field range is outside the selected width")

    def extract(self, pattern: int, total: int) -> int:
        self.validate(total)
        return FixedWidthInteger.from_bit_pattern(
            (pattern >> self.offset) & ((1 << self.width) - 1), self.width, self.signed
        ).value

    def replace(self, pattern: int, value: int, total: int) -> int:
        self.validate(total)
        encoded = FixedWidthInteger(value, self.width, self.signed).bit_pattern
        mask = ((1 << self.width) - 1) << self.offset
        return (pattern & ~mask) | (encoded << self.offset)


def validate_fields(fields: list[BitField], total: int) -> None:
    used = 0
    names = set()
    if len(fields) > 64:
        raise ValueError("At most 64 fields are supported")
    for field in fields:
        field.validate(total)
        mask = ((1 << field.width) - 1) << field.offset
        if mask & used:
            raise ValueError("Bit fields must not overlap")
        if field.name in names:
            raise ValueError("Field names must be unique")
        used |= mask
        names.add(field.name)


def compare_types(value: ExactValue, width: int) -> list[dict[str, object]]:
    rows = []
    for bits in dict.fromkeys((8, 16, 32, 64, width)):
        for signed in (False, True):
            low = -(1 << (bits - 1)) if signed else 0
            high = (1 << (bits - int(signed))) - 1
            fits = value.is_integer and low <= value.numerator <= high
            wrapped = FixedWidthInteger.from_bit_pattern(
                value.numerator % (1 << bits), bits, signed
            ) if value.is_integer else None
            rows.append({"type": ("int" if signed else "uint") + str(bits),
                         "range": f"{ExactValue(low)} … {ExactValue(high)}", "fits": fits,
                         "value": str(value) if fits else None,
                         "wrapped": str(wrapped.value) if wrapped else None,
                         "hexadecimal": format(wrapped.bit_pattern, f"0{(bits + 3) // 4}X") if wrapped else None,
                         "error": "0" if fits else None, "precision": str(bits),
                         "width": bits, "signed": signed, "bits": wrapped.bits if wrapped else None})
    for fmt in IEEEFormat:
        encoded = encode_ieee754(value, fmt)
        exact = encoded.exact
        maximum = ((1 << fmt.fraction_width) * 2 - 1)
        exponent = fmt.bias - fmt.fraction_width
        bound = ExactValue(maximum * (1 << exponent)) if exponent >= 0 else ExactValue(maximum, 1 << -exponent)
        rows.append({"type": fmt.label, "range": f"±{bound}",
                     "fits": exact == value, "value": str(exact) if exact is not None else encoded.classification.value,
                     "wrapped": None, "hexadecimal": encoded.hexadecimal,
                     "error": str(abs(exact - value)) if exact is not None else None,
                     "precision": str(fmt.fraction_width + 1), "width": fmt.bit_width,
                     "bits": encoded.bits, "format": fmt.label, "classification": encoded.classification.value})
    return rows
