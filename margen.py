# Margen de Stake. La CDN da probabilidades sin margen (p1+p2 = 1), asi que 1/mp es la cuota
# justa, no la que paga Stake. Factor = cuota real / (1/mp), segun la probabilidad de mercado
# (mp) del lado. Medianas medidas con muestras.py la noche del 13-14/12/2026: 715 filas de la
# Czech Liga Pro, 47 partidos, 0-8 min antes del inicio, margen medio 11,9 %.
# Puntos = centro de cada tramo de 0,05; interpolacion lineal entre ellos y fijo en los extremos.
TABLA = [(0.325, 0.848), (0.375, 0.864), (0.425, 0.882), (0.475, 0.882), (0.525, 0.896),
         (0.575, 0.899), (0.625, 0.914), (0.675, 0.918), (0.725, 0.913), (0.775, 0.939)]

def factor(mp):
    if mp <= TABLA[0][0]:
        return TABLA[0][1]
    for (x0, y0), (x1, y1) in zip(TABLA, TABLA[1:]):
        if mp <= x1:
            return y0 + (y1 - y0) * (mp - x0) / (x1 - x0)
    return TABLA[-1][1]

def cuota_est(mp):
    """Cuota que se estima que paga Stake para un lado con probabilidad de mercado mp."""
    return factor(mp) / mp
