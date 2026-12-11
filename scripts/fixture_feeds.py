"""Servidor local de feeds RSS de TESTE (dados fictícios claramente marcados), para testar o painel sem internet.

Uso: python scripts/fixture_feeds.py [porta]  → feeds em http://127.0.0.1:<porta>/<categoria>.xml
Combine com config/user.toml apontando news.feeds para esses endereços. NÃO é fonte de notícias reais.
"""
from __future__ import annotations

import datetime as dt
import http.server
import struct
import sys
import zlib
from email.utils import format_datetime

TOPICS = {
    "internacional": ["[TESTE] Cúpula internacional discute acordo climático", "[TESTE] Eleições em país europeu têm alta participação",
                      "[TESTE] Missão humanitária chega a região afetada por enchentes"],
    "tecnologia": ["[TESTE] Novo processador promete eficiência recorde", "[TESTE] Atualização do sistema traz modo de foco",
                   "[TESTE] Startup brasileira lança satélite de observação"],
    "ia": ["[TESTE] Modelo de linguagem aberto supera versão anterior", "[TESTE] Universidade publica estudo sobre IA na medicina"],
    "ciencia": ["[TESTE] Telescópio registra galáxia distante em detalhe", "[TESTE] Pesquisadores sequenciam genoma de planta amazônica"],
    "economia": ["[TESTE] Bolsa fecha em alta com otimismo do mercado", "[TESTE] Inflação desacelera pelo terceiro mês seguido"],
    "nacional": ["[TESTE] Frente fria derruba temperaturas no Sul", "[TESTE] Cúpula internacional discute acordo climático sobre metas"],
}
COLORS = [(65, 227, 255), (161, 139, 255), (77, 255, 195), (255, 181, 71), (44, 123, 255), (255, 120, 170)]


def png(color, w=480, h=270) -> bytes:
    raw = b"".join(b"\x00" + b"".join(bytes((int(color[0] * (0.25 + 0.75 * x / w)), int(color[1] * (0.25 + 0.75 * y / h)),
                                                   int(color[2] * 0.6))) for x in range(w)) for y in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")


def feed(cat: str, port: int) -> bytes:
    now = dt.datetime.now(dt.timezone.utc)
    items = []
    for i, title in enumerate(TOPICS[cat]):
        pub = now - dt.timedelta(hours=1 + i * 3 + len(cat) % 3)
        img = f'<media:content url="http://127.0.0.1:{port}/img/{cat}{i}.png" medium="image"/>' if i != 1 else ""
        items.append(f"""<item><title>{title}</title><link>https://example.com/{cat}/{i}</link>
<description>Conteúdo fictício para teste da interface. O evento ocorreu em 9 de dezembro, segundo a nota.</description>
<pubDate>{format_datetime(pub)}</pubDate>{img}</item>""")
    old = now - dt.timedelta(days=3)
    items.append(f"<item><title>[TESTE] Notícia antiga que deve ser filtrada</title><link>https://example.com/{cat}/old</link>"
                 f"<pubDate>{format_datetime(old)}</pubDate></item>")
    return f"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">
<channel><title>Feed de teste {cat}</title>{''.join(items)}</channel></rss>""".encode()


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        port = self.server.server_address[1]
        if self.path.startswith("/img/"):
            name = self.path[5:-4]
            body, ctype = png(COLORS[hash(name) % len(COLORS)]), "image/png"
        elif self.path.endswith(".xml") and self.path[1:-4] in TOPICS:
            body, ctype = feed(self.path[1:-4], port), "application/rss+xml"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8790
    print(f"Feeds de teste em http://127.0.0.1:{port}/<categoria>.xml")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
