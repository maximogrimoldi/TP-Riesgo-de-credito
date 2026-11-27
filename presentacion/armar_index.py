"""Genera presentacion/index.html (documento completo, para abrir en el navegador) a partir de presentacion.html."""
from pathlib import Path

aqui = Path(__file__).resolve().parent
s = (aqui / "presentacion.html").read_text(encoding="utf-8")
cabeza = ('<!doctype html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
          '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
          '<style>[hidden]{display:none!important} body{margin:0;font-size:14px}</style>\n'
          '<!-- Generado por armar_index.py a partir de presentacion.html. No editar a mano. -->\n')
i = s.index("<style>\n/* Layout")
cuerpo = s[i:].replace("</style>\n", "</style>\n</head>\n<body>\n", 1)
(aqui / "index.html").write_text(cabeza + s[:i] + cuerpo + "\n</body>\n</html>\n", encoding="utf-8")
print("index.html generado")
