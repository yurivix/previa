# -*- coding: utf-8 -*-
"""Contrato entre os estagios: o schema do previa_analytics.db.

Cada estagio so conhece as tabelas que le e a que escreve. Nenhum estagio
importa outro estagio.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from config import ANALYTICS_DB

SCHEMA = """
create table if not exists ficha (
  ficha_id     text primary key,
  origem       text not null,
  assunto      text not null,
  periodo_ini  text,
  periodo_fim  text,
  n_ganha      integer,
  n_perde      integer,
  taxa_base    real,
  gerado_em    text,
  params_json  text
);

create table if not exists coorte (
  ficha_id    text not null,
  nr_processo text not null,
  rotulo      text not null check (rotulo in ('ganha','perde')),
  resultado   text,
  magistrado  text,
  data        text,
  primary key (ficha_id, nr_processo)
);

create table if not exists termo (
  ficha_id   text not null,
  termo      text not null,
  lado       text not null check (lado in ('ganha','perde')),
  z          real,
  df_ganha   integer,
  df_perde   integer,
  pct_ganha  real,
  pct_perde  real,
  vazamento  integer default 0,
  primary key (ficha_id, termo)
);

create table if not exists padrao (
  ficha_id    text not null,
  lado        text not null,
  texto       text not null,
  n_lado      integer,
  n_outro     integer,
  pct_lado    real,
  pct_outro   real,
  vazamento   integer default 0,
  primary key (ficha_id, lado, texto)
);

create table if not exists taxa (
  ficha_id  text not null,
  fator     text not null,
  valor     text not null,
  n         integer,
  n_ganha   integer,
  pct_exito real,
  lift      real,
  primary key (ficha_id, fator, valor)
);

create table if not exists checklist_item (
  ficha_id  text not null,
  eixo      text not null,
  titulo    text,
  tipo      text,
  status    text,
  n_perde   integer,
  n_ganha   integer,
  pct_perde real,
  pct_ganha real,
  primary key (ficha_id, eixo)
);

create table if not exists eixo_juiz (
  ficha_id   text not null,
  magistrado text not null,
  eixo       text not null,
  n_derrotas integer,
  n_uso      integer,
  pct        real,
  primary key (ficha_id, magistrado, eixo)
);

create table if not exists alerta (
  ficha_id  text not null,
  estagio   text not null,
  nivel     text not null,
  mensagem  text not null
);

create index if not exists ix_termo_ficha on termo(ficha_id, z);
create index if not exists ix_taxa_ficha  on taxa(ficha_id, fator);
"""


# Colunas acrescentadas depois da primeira versao do schema. `create table if
# not exists` nao as adiciona em banco ja criado, entao aplicamos na conexao.
MIGRACOES = [("padrao", "vazamento", "integer default 0")]


def conectar() -> sqlite3.Connection:
    ANALYTICS_DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ANALYTICS_DB)
    con.executescript(SCHEMA)
    for tabela, coluna, tipo in MIGRACOES:
        existentes = {r[1] for r in con.execute(f"pragma table_info({tabela})")}
        if coluna not in existentes:
            con.execute(f"alter table {tabela} add column {coluna} {tipo}")
    return con


def agora() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def limpar(con: sqlite3.Connection, tabela: str, ficha_id: str) -> None:
    """Estagio e' reexecutavel: apaga o que ele mesmo escreveu antes."""
    con.execute(f"delete from {tabela} where ficha_id = ?", (ficha_id,))


def alerta(con: sqlite3.Connection, ficha_id: str, estagio: str,
           nivel: str, mensagem: str) -> None:
    con.execute(
        "insert into alerta (ficha_id, estagio, nivel, mensagem) values (?,?,?,?)",
        (ficha_id, estagio, nivel, mensagem))
