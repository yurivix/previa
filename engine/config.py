# -*- coding: utf-8 -*-
"""Caminhos e constantes do engine do PrevIA.

Regra Vix: dados nunca moram dentro do projeto. Tudo sai de ORBIS_BASES_DIR.
"""
from __future__ import annotations

import os
from pathlib import Path

BASES = Path(os.getenv("ORBIS_BASES_DIR", "O:/bases"))
SQLITE = BASES / "sqlite"

# Banco de DERIVADOS do engine. Nao e' uma origem de jurisprudencia e por isso
# nao entra em ORIGENS_DISPONIVEIS do Orbis: guarda coortes, termos, padroes e
# taxas calculados a partir das origens.
ANALYTICS_DB = SQLITE / "previa_analytics.db"

# Fichas renderizadas para consumo humano.
ENTREGAS = Path(os.getenv("VIX_ENTREGAS_DIR", "O:/entregas")) / "previa" / "fichas"

# Abaixo disto uma celula nao vira recomendacao, so nota de rodape.
MIN_N_CELULA = 30

# Frequencia minima de um n-grama para entrar no log-odds.
MIN_FREQ_TERMO = 12
