"""Constantes fisicas usadas pelo modulo de fisica.

Todos os valores aqui sao padroes. Nada no restante do codigo deve escrever
"9.81" diretamente: sempre importar daqui, para que o valor possa ser alterado
pelo usuario nas Configuracoes.
"""

# Aceleracao da gravidade padrao (m/s^2)
G_EARTH = 9.81

# Presets de gravidade para uso futuro na tela de Configuracoes
GRAVITY_PRESETS = {
    "terra": 9.81,
    "lua": 1.62,
    "marte": 3.72,
    "jupiter": 24.79,
}

# Densidade do ar ao nivel do mar, 15 C (kg/m^3). Usada apenas pelo modelo
# experimental com arrasto.
AIR_DENSITY = 1.225

# Coeficientes de arrasto tipicos por formato (adimensional).
DRAG_COEFFICIENTS = {
    "esfera": 0.47,
    "cubo": 1.05,
    "cilindro": 0.82,
    "placa": 1.28,
    "gota": 0.04,
    "irregular": 0.80,
}

# Densidades tipicas de materiais (kg/m^3), usadas para estimar massa quando o
# usuario informa apenas material e dimensoes.
MATERIAL_DENSITIES = {
    "aco": 7850.0,
    "aluminio": 2700.0,
    "madeira": 700.0,
    "plastico": 950.0,
    "borracha": 1150.0,
    "vidro": 2500.0,
    "agua": 1000.0,
    "isopor": 30.0,
    "papel": 800.0,
}
