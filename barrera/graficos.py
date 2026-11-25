"""Estilo común de las figuras: legibles en una diapositiva, una idea por gráfico."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COLOR = {
    "principal": "#1f5aa6",   # barrera borrosa (el modelo del TP)
    "referencia": "#8a8a8a",  # logit
    "falla": "#c0392b",       # barrera clásica
    "alterno": "#e08e0b",     # digital, variantes
    "dato": "#2b2b2b",        # observado
}


def estilo():
    plt.rcParams.update({
        "figure.figsize": (9, 5.2), "figure.dpi": 110,
        "font.size": 12, "axes.titlesize": 15, "axes.titleweight": "bold", "axes.labelsize": 12.5,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "grid.alpha": 0.25, "legend.frameon": False, "legend.fontsize": 11,
        "axes.formatter.use_locale": False,
    })


def calibracion(ax, tabla, etiqueta, color, marcador="o"):
    """Curva de calibración: PD predicha vs observada por decil, en escala log (los riesgos van de 0,01% a 30%)."""
    ax.plot(tabla["predicho_%"], tabla["observado_%"], marker=marcador, color=color, label=etiqueta, lw=2, ms=6)


def diagonal(ax, lo=0.005, hi=60):
    ax.plot([lo, hi], [lo, hi], ls="--", color="#bbbbbb", lw=1.2, label="Calibración perfecta")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
    ax.set_xlabel("PD predicha"); ax.set_ylabel("Default observado")
    pct_log(ax, "ambos")


def pct_log(ax, eje="y"):
    """Eje logarítmico con etiquetas en porcentaje (0,01% · 0,1% · 1% · 10%)."""
    from matplotlib.ticker import FuncFormatter, LogLocator
    f = FuncFormatter(lambda v, _: (f"{v:g}%").replace(".", ","))
    for a in (["x", "y"] if eje == "ambos" else [eje]):
        axis = ax.xaxis if a == "x" else ax.yaxis
        axis.set_major_locator(LogLocator(base=10))
        axis.set_major_formatter(f)


def coma(ax, eje="y"):
    """Ejes lineales con coma decimal (0,25 en lugar de 0.25)."""
    from matplotlib.ticker import FuncFormatter
    f = FuncFormatter(lambda v, _: (f"{v:g}").replace(".", ","))
    for a in (["x", "y"] if eje == "ambos" else [eje]):
        (ax.xaxis if a == "x" else ax.yaxis).set_major_formatter(f)


def nota(fig, texto, y=-0.02):
    """Nota al pie de la figura (fuente, aclaraciones). Bajar `y` si el eje x tiene etiquetas largas."""
    fig.text(0.01, y, texto, fontsize=9.5, color="#666666", ha="left", va="top")
