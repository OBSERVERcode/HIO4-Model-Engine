"""Read-only game country names and flag data for UI labels."""
from __future__ import annotations

import re
import base64
import struct
import zlib
from pathlib import Path

def country_flags(game_root, tags):
    result = {}
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    for tag in tags:
        ppm = flag_ppm(game_root, tag)
        if not ppm:
            continue
        _, dimensions, _, pixels = ppm.split(b'\n', 3)
        width, height = map(int, dimensions.split())
        rows = b''.join(b'\0' + pixels[y*width*3:(y+1)*width*3] for y in range(height))
        png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b'')
        result[tag] = 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')
    return result


def country_names(game_root: Path, language: str = "simp_chinese", variant: str = "base") -> dict[str, str]:
    file = game_root / "localisation" / language / f"countries_l_{language}.yml"
    if not file.is_file():
        return {}
    values = {}
    variants = {}
    for key, value in re.findall(r'^\s*([A-Z][A-Z0-9_]+):\d*\s*"((?:[^"\\]|\\.)*)"',
                                 file.read_text(encoding="utf-8-sig"), re.MULTILINE):
        if "_" not in key:
            values[key] = value
        elif variant != "base" and key.endswith("_" + variant) and not key.endswith("_DEF"):
            variants[key[:-(len(variant) + 1)]] = value
    values.update(variants)
    return values


def flag_ppm(game_root: Path, tag: str, variant: str = "base") -> bytes | None:
    """Decode 16/24/32-bit uncompressed or RLE TGA into Tk's PPM format."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", tag):
        return None
    stem = tag if variant == "base" else f"{tag}_{variant}"
    # Use the original large flag, never the 10x7 thumbnail. Resolve the
    # starting ideology for countries whose flags only exist as variants.
    stems = [stem]
    if variant == "base":
        for history in sorted((game_root / "history/countries").glob(tag + " - *.txt")):
            text = re.sub(r"#[^\n]*", "", history.read_text(encoding="utf-8-sig", errors="replace"))
            ideology = re.search(r"\bruling_party\s*=\s*(\w+)", text)
            if ideology:
                stems.append(tag + "_" + ideology.group(1))
    file = next((game_root / "gfx/flags" / (name + ".tga") for name in stems
                 if (game_root / "gfx/flags" / (name + ".tga")).is_file()), game_root / "gfx/flags" / (stem + ".tga"))
    if not file.is_file():
        return None
    data = file.read_bytes()
    if len(data) < 18:
        return None
    image_type, depth = data[2], data[16]
    width = int.from_bytes(data[12:14], "little")
    height = int.from_bytes(data[14:16], "little")
    if image_type not in (2, 10) or depth not in (16, 24, 32) or not 1 <= width <= 512 or not 1 <= height <= 512:
        return None
    pixel_size = depth // 8
    offset = 18 + data[0]
    pixels = []
    while len(pixels) < width * height:
        if image_type == 10:
            if offset >= len(data):
                return None
            header = data[offset]
            offset += 1
            count = (header & 127) + 1
            if header & 128:
                pixel = data[offset:offset + pixel_size]
                offset += pixel_size
                pixels.extend([pixel] * count)
                continue
        else:
            count = width * height - len(pixels)
        for _ in range(count):
            pixel = data[offset:offset + pixel_size]
            if len(pixel) != pixel_size:
                return None
            pixels.append(pixel)
            offset += pixel_size
    rows = [pixels[i:i + width] for i in range(0, width * height, width)]
    if not data[17] & 0x20:
        rows.reverse()
    if data[17] & 0x10:
        rows = [list(reversed(row)) for row in rows]
    def rgb_pixel(pixel):
        if depth == 16:
            value = int.from_bytes(pixel, 'little')
            return bytes(((value >> 10 & 31) * 255 // 31, (value >> 5 & 31) * 255 // 31, (value & 31) * 255 // 31))
        return bytes((pixel[2], pixel[1], pixel[0]))
    rgb = b"".join(rgb_pixel(p) for row in rows for p in row)
    return f"P6\n{width} {height}\n255\n".encode("ascii") + rgb


def _balanced(text: str, start: int) -> tuple[str, int]:
    opening = text.index("{", start)
    depth = 0
    quote = False
    escaped = False
    for pos in range(opening, len(text)):
        char = text[pos]
        if escaped:
            escaped = False
        elif char == "\\" and quote:
            escaped = True
        elif char == '"':
            quote = not quote
        elif not quote:
            depth += (char == "{") - (char == "}")
            if depth == 0:
                return text[start:pos + 1], pos + 1
    raise ValueError("配置块未闭合")


def scan_equipment(roots: list[Path]) -> list[dict]:
    """Discover definitions from game and declared mods in their load order.

    This is an interface catalog, not a claim that a route has been adapted.
    Every declaration is retained, including duplicate keys from later mods.
    """
    found = []
    for order, root in enumerate(roots):
        directory = root / "common/units/equipment"
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.txt")):
            original = path.read_text(encoding="utf-8-sig", errors="replace")
            text = re.sub(r'"(?:\\.|[^"\\])*"|#[^\n]*',
                          lambda match: match.group() if match.group().startswith('"') else " " * len(match.group()), original)
            for wrapper in ("equipments", "duplicate_archetypes"):
                for outer in re.finditer(r"(?m)^\s*" + wrapper + r"\s*=\s*\{", text):
                    block, _ = _balanced(text, outer.start())
                    interior = block[block.index("{") + 1:-1]
                    position = 0
                    pattern = re.compile(r"(?m)^\s*([A-Za-z_][\w]*)\s*=\s*\{")
                    while match := pattern.search(interior, position):
                        name = match.group(1)
                        declaration, position = _balanced(interior, match.start())
                        fields = {}
                        for field in ("archetype", "parent", "sprite", "interface_category", "is_archetype"):
                            value = re.search(r"\b" + field + r'\s*=\s*("[^"]*"|[A-Za-z0-9_]+)', declaration)
                            if value:
                                fields[field] = value.group(1).strip('"')
                        found.append({"name": name, "wrapper": wrapper, "fields": fields,
                                      "source": str(path), "load_order": order,
                                      "has_module_slots": "module_slots" in declaration})
    return found
