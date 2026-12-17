"""Gera o Pix "copia e cola" (BR Code estatico, sem valor) e o QR em SVG.

Uso: python gerar_pix.py <saida.svg>
"""
import sys
import qrcode
import qrcode.image.svg

CHAVE = "+5591984074247"   # chave Pix = celular 91 98407-4247
NOME = "EMERSON JOSIEL"
CIDADE = "BRASIL"


def f(i, v):
    return "%s%02d%s" % (i, len(v), v)


def crc16(s):
    crc = 0xFFFF
    for ch in s.encode("utf-8"):
        crc ^= ch << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return "%04X" % crc


conta = f("00", "br.gov.bcb.pix") + f("01", CHAVE)
payload = (f("00", "01") + f("26", conta) + f("52", "0000") + f("53", "986") + f("58", "BR")
           + f("59", NOME) + f("60", CIDADE) + f("62", f("05", "***")) + "6304")
payload += crc16(payload)
print(payload)
img = qrcode.make(payload, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
img.save(sys.argv[1])
