"""Salida didáctica de cada script: PREGUNTA → CÓMO → RESULTADO → QUÉ SIGNIFICA.

Lo que se imprime también se guarda:
  resultados/tablas/NN_*.csv        los números
  resultados/figuras/NN_*.png       los gráficos
  resultados/resumenes/NN.md        el resumen del script
  resultados/resumen.md             todos los resúmenes juntos, en orden
"""
import numbers
import textwrap
import time

import pandas as pd

import config

ANCHO = 88


def num(x, dec=3):
    """Número con coma decimal y punto de miles (formato argentino)."""
    if isinstance(x, numbers.Integral) or float(x).is_integer():
        return f"{int(x):,}".replace(",", ".")
    s = f"{x:,.{dec}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def _markdown(df):
    """Tabla en Markdown sin dependencias extra."""
    cols = [df.index.name or ""] + [str(c) for c in df.columns]
    filas = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for idx, r in df.iterrows():
        filas.append("| " + " | ".join([str(idx)] + [str(v) for v in r.values]) + " |")
    return "\n".join(filas)


class Reporte:
    def __init__(self, numero, titulo, pregunta, como):
        self.numero, self.titulo = numero, titulo
        self.t0 = time.time()
        self.md = [f"## {numero} · {titulo}\n", f"**Pregunta.** {pregunta}\n", f"**Cómo.** {como}\n"]
        for d in (config.FIGURAS, config.TABLAS, config.RESUMENES):
            d.mkdir(parents=True, exist_ok=True)
        print("═" * ANCHO)
        print(f"{numero} · {titulo}")
        print("═" * ANCHO)
        self._bloque("PREGUNTA", pregunta)
        self._bloque("CÓMO", como)
        print("\nRESULTADO")

    @staticmethod
    def _bloque(etiqueta, texto):
        cuerpo = textwrap.fill(texto, ANCHO - 11, subsequent_indent=" " * 11)
        print(f"{etiqueta:<10} {cuerpo}")

    def paso(self, texto):
        """Mensaje de avance (no va al resumen)."""
        print(f"  … {texto}", flush=True)

    def dato(self, etiqueta, valor, dec=3, unidad=""):
        v = num(valor, dec) if isinstance(valor, numbers.Number) else str(valor)
        print(f"  {etiqueta:<52} {v}{unidad}")
        self.md.append(f"- {etiqueta}: **{v}{unidad}**")

    def tabla(self, df, nombre, dec=3, titulo=None):
        """Imprime la tabla con formato, la guarda en CSV y la agrega al resumen."""
        df.to_csv(config.TABLAS / f"{self.numero}_{nombre}.csv")
        f = df.copy()
        for c in f.columns:
            if pd.api.types.is_numeric_dtype(f[c]):
                f[c] = f[c].map(lambda x: num(x, dec) if pd.notna(x) else "—")
        if titulo:
            print(f"\n  {titulo}")
            self.md.append(f"\n**{titulo}**\n")
        print(textwrap.indent(f.to_string(), "  "))
        self.md.append("\n" + _markdown(f) + "\n")

    def figura(self, fig, nombre, descripcion):
        import matplotlib.pyplot as plt
        ruta = config.FIGURAS / f"{self.numero}_{nombre}.png"
        fig.savefig(ruta, dpi=160, bbox_inches="tight")
        plt.close(fig)
        print(f"\n  Figura: {ruta.relative_to(config.RAIZ)}  ({descripcion})")
        self.md.append(f"\n![{descripcion}](figuras/{ruta.name})\n")

    def conclusion(self, *ideas):
        print("\nQUÉ SIGNIFICA")
        self.md.append("\n**Qué significa.**\n")
        for idea in ideas:
            print(textwrap.fill(idea, ANCHO - 2, initial_indent="  → ", subsequent_indent="    "))
            self.md.append(f"- {idea}")
        self._cerrar()

    def _cerrar(self):
        (config.RESUMENES / f"{self.numero}.md").write_text("\n".join(self.md) + "\n", encoding="utf-8")
        partes = sorted(config.RESUMENES.glob("*.md"))
        encabezado = ("# Resumen de resultados\n\nGenerado automáticamente por los scripts de `analisis/`. "
                      "No editar a mano.\n\n")
        (config.RESULTADOS / "resumen.md").write_text(
            encabezado + "\n---\n\n".join(p.read_text(encoding="utf-8") for p in partes), encoding="utf-8")
        print(f"\n({time.time() - self.t0:.0f} s · resumen actualizado en resultados/resumen.md)\n")
