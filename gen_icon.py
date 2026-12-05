import struct
import zlib
from pathlib import Path

W = H = 256
BG = (15, 23, 42, 255)
FG = (56, 189, 248, 255)
FG2 = (14, 165, 233, 255)


def cor(x, y):
    # gota: circulo embaixo + triangulo em cima
    no_circulo = (x - 128) ** 2 + (y - 150) ** 2 <= 70 ** 2
    no_tri = 40 <= y <= 150 and abs(x - 128) <= (y - 40) * 50 / 110
    if not (no_circulo or no_tri):
        return BG
    # brilho no canto superior esquerdo
    if (x - 105) ** 2 + (y - 130) ** 2 <= 22 ** 2:
        return (224, 242, 254, 255)
    if (x - 128) ** 2 + (y - 150) ** 2 > 55 ** 2:
        return FG2
    return FG


def chunk(tipo: bytes, dados: bytes) -> bytes:
    return (
        struct.pack(">I", len(dados))
        + tipo
        + dados
        + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF)
    )


linhas = b""
for y in range(H):
    linhas += b"\x00" + b"".join(bytes(cor(x, y)) for x in range(W))

png = (
    b"\x89PNG\r\n\x1a\n"
    + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 6, 0, 0, 0))
    + chunk(b"IDAT", zlib.compress(linhas, 9))
    + chunk(b"IEND", b"")
)

destino = Path(__file__).parent / "brand"
destino.mkdir(parents=True, exist_ok=True)
(destino / "icon.png").write_bytes(png)
(destino / "logo.png").write_bytes(png)
print("GERADO", len(png), "bytes")
