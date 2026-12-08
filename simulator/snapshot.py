"""
Image de preuve simulée (PNG, bibliothèque standard seulement) : vue de dessus du parking, la voiture mal garée en
rouge à cheval sur deux places, la plaque et l'heure écrites dans l'image. Remplace la photo de la caméra intérieure
tant que le Raspberry Pi n'est pas branché ; le backend la traite exactement comme une vraie photo (type, taille,
empreinte SHA-256).
"""
import struct
import zlib

# Police 5x7 (une ligne = 5 bits) pour les caractères utiles : chiffres, lettres des plaques, heure.
FONT = {
    "0": [14, 17, 19, 21, 25, 17, 14], "1": [4, 12, 4, 4, 4, 4, 14], "2": [14, 17, 1, 2, 4, 8, 31],
    "3": [31, 2, 4, 2, 1, 17, 14], "4": [2, 6, 10, 18, 31, 2, 2], "5": [31, 16, 30, 1, 1, 17, 14],
    "6": [6, 8, 16, 30, 17, 17, 14], "7": [31, 1, 2, 4, 8, 8, 8], "8": [14, 17, 17, 14, 17, 17, 14],
    "9": [14, 17, 17, 15, 1, 2, 12], ":": [0, 12, 12, 0, 12, 12, 0], "-": [0, 0, 0, 31, 0, 0, 0],
    " ": [0] * 7, ".": [0, 0, 0, 0, 0, 12, 12], "/": [1, 1, 2, 4, 8, 16, 16],
    "A": [14, 17, 17, 31, 17, 17, 17], "B": [30, 17, 17, 30, 17, 17, 30], "C": [14, 17, 16, 16, 16, 17, 14],
    "D": [30, 17, 17, 17, 17, 17, 30], "E": [31, 16, 16, 30, 16, 16, 31], "F": [31, 16, 16, 30, 16, 16, 16],
    "G": [14, 17, 16, 23, 17, 17, 15], "H": [17, 17, 17, 31, 17, 17, 17], "I": [14, 4, 4, 4, 4, 4, 14],
    "J": [7, 2, 2, 2, 2, 18, 12], "K": [17, 18, 20, 24, 20, 18, 17], "L": [16, 16, 16, 16, 16, 16, 31],
    "M": [17, 27, 21, 21, 17, 17, 17], "N": [17, 17, 25, 21, 19, 17, 17], "O": [14, 17, 17, 17, 17, 17, 14],
    "P": [30, 17, 17, 30, 16, 16, 16], "Q": [14, 17, 17, 17, 21, 18, 13], "R": [30, 17, 17, 30, 20, 18, 17],
    "S": [15, 16, 16, 14, 1, 1, 30], "T": [31, 4, 4, 4, 4, 4, 4], "U": [17, 17, 17, 17, 17, 17, 14],
    "V": [17, 17, 17, 17, 17, 10, 4], "W": [17, 17, 17, 21, 21, 21, 10], "X": [17, 17, 10, 4, 10, 17, 17],
    "Y": [17, 17, 10, 4, 4, 4, 4], "Z": [31, 1, 2, 4, 8, 16, 31],
}

ASPHALT, LINE, CAR, BAD, TEXT, BAND = (58, 62, 70), (235, 235, 225), (120, 130, 145), (220, 50, 47), (255, 255, 255), (20, 24, 32)


class Canvas:
    def __init__(self, width: int, height: int, color: tuple[int, int, int]):
        self.w, self.h = width, height
        self.px = bytearray(bytes(color) * (width * height))

    def rect(self, x: int, y: int, w: int, h: int, color: tuple[int, int, int]) -> None:
        for yy in range(max(0, y), min(self.h, y + h)):
            start, end = max(0, x), min(self.w, x + w)
            if start < end:
                self.px[(yy * self.w + start) * 3:(yy * self.w + end) * 3] = bytes(color) * (end - start)

    def frame(self, x: int, y: int, w: int, h: int, color: tuple[int, int, int], t: int = 3) -> None:
        self.rect(x, y, w, t, color)
        self.rect(x, y + h - t, w, t, color)
        self.rect(x, y, t, h, color)
        self.rect(x + w - t, y, t, h, color)

    def text(self, x: int, y: int, text: str, color: tuple[int, int, int], scale: int = 2) -> None:
        for ch in text.upper():
            rows = FONT.get(ch, FONT[" "])
            for r, bits in enumerate(rows):
                for c in range(5):
                    if bits >> (4 - c) & 1:
                        self.rect(x + c * scale, y + r * scale, scale, scale, color)
            x += 6 * scale

    def png(self) -> bytes:
        raw = b"".join(b"\x00" + bytes(self.px[y * self.w * 3:(y + 1) * self.w * 3]) for y in range(self.h))

        def chunk(kind: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

        header = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def wrong_parking(slots: int, occupied: dict[int, str], slot: int, plate: str, timestamp: str, parking: str) -> bytes:
    """Vue de dessus : places numérotées, voitures garées en gris, la voiture fautive en rouge sur deux places."""
    per_row = min(slots, 10)
    rows = (slots + per_row - 1) // per_row
    sw, sh, margin, band = 64, 110, 16, 34
    width, height = margin * 2 + per_row * sw, band + margin * 2 + rows * sh + 30
    cv = Canvas(width, height, ASPHALT)
    cv.rect(0, 0, width, band, BAND)
    cv.text(10, 10, f"{parking} CAMERA INTERIEURE - SIMULATION", TEXT)
    for n in range(1, slots + 1):
        col, row = (n - 1) % per_row, (n - 1) // per_row
        x, y = margin + col * sw, band + margin + row * sh
        cv.frame(x, y, sw, sh, LINE, 2)
        cv.text(x + 6, y + sh - 18, f"{n:02d}", LINE)
        if n in occupied and n != slot:
            cv.rect(x + 12, y + 14, sw - 24, sh - 44, CAR)
    # Voiture fautive : décalée d'une demi-place, de travers sur la ligne de séparation.
    col, row = (slot - 1) % per_row, (slot - 1) // per_row
    x, y = margin + col * sw + sw // 2, band + margin + row * sh
    if col == per_row - 1:
        x -= sw
    cv.rect(x, y + 10, sw - 8, sh - 40, BAD)
    cv.frame(x - 4, y + 6, sw, sh - 32, TEXT, 2)
    cv.text(margin, height - 26, f"{timestamp}  {plate}", TEXT)
    return cv.png()
