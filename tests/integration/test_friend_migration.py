"""Migração de relações direcionais para amizades canônicas."""

import importlib.util
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError


def _migration():
    arquivos = list(Path("migrations/versions").glob("*_amizades_mutuas.py"))
    assert len(arquivos) == 1
    spec = importlib.util.spec_from_file_location("amizades_mutuas", arquivos[0])
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _banco_antigo(engine):
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE user (
                    id INTEGER PRIMARY KEY,
                    name VARCHAR(80) NOT NULL,
                    email VARCHAR(254) NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    avatar_id INTEGER NOT NULL,
                    created_at DATETIME NOT NULL
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE friend (
                    owner_user_id INTEGER NOT NULL REFERENCES user(id) ON DELETE CASCADE,
                    friend_user_id INTEGER NOT NULL REFERENCES user(id) ON DELETE CASCADE,
                    created_at DATETIME NOT NULL,
                    PRIMARY KEY (owner_user_id, friend_user_id),
                    CONSTRAINT ck_friend_not_self CHECK (owner_user_id <> friend_user_id)
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE racha_member (
                    racha_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL REFERENCES user(id) ON DELETE CASCADE,
                    PRIMARY KEY (racha_id, user_id)
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO user (id, name, email, password_hash, avatar_id, created_at)
                VALUES
                    (1, 'Ana', 'ana@example.com', 'hash', 1, '2026-01-01'),
                    (2, 'Bia', 'bia@example.com', 'hash', 1, '2026-01-01'),
                    (3, 'Caio', 'caio@example.com', 'hash', 1, '2026-01-01')
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO friend (owner_user_id, friend_user_id, created_at)
                VALUES
                    (1, 2, '2026-01-01'),
                    (2, 1, '2026-01-02'),
                    (1, 3, '2026-01-03')
                """
            )
        )
        conn.execute(text("INSERT INTO racha_member (racha_id, user_id) VALUES (10, 1)"))


def _executar_migracao(engine, nome):
    modulo = _migration()
    with engine.begin() as conn:
        modulo.op = Operations(MigrationContext.configure(conn))
        getattr(modulo, nome)()


def test_migracao_consolida_relacoes_reciprocas_e_preserva_outras_tabelas(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'amizades-legadas.db'}")
    _banco_antigo(engine)

    _executar_migracao(engine, "upgrade")

    with engine.connect() as conn:
        relacoes = conn.execute(
            text("SELECT user_low_id, user_high_id, status FROM friendship ORDER BY user_low_id")
        ).all()
        assert relacoes == [(1, 2, "accepted"), (1, 3, "accepted")]
        assert conn.execute(text("SELECT COUNT(*) FROM user")).scalar_one() == 3
        assert conn.execute(text("SELECT user_id FROM racha_member")).scalar_one() == 1
        assert conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='friendship'")
        ).scalar_one() == "friendship"
        assert conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='friend'")
        ).first() is None
        assert conn.execute(text("PRAGMA foreign_key_check")).all() == []


def test_downgrade_recusa_perder_convites_pendentes(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'amizades-pendentes.db'}")
    _banco_antigo(engine)
    _executar_migracao(engine, "upgrade")
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO friendship
                    (user_low_id, user_high_id, requested_by_user_id, status, created_at)
                VALUES (2, 3, 2, 'pending', '2026-01-04')
                """
            )
        )

    with pytest.raises(RuntimeError, match="convites pendentes"):
        _executar_migracao(engine, "downgrade")


def test_downgrade_restabelece_relacao_aceita_nos_dois_sentidos(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'amizades-downgrade.db'}")
    _banco_antigo(engine)
    _executar_migracao(engine, "upgrade")

    _executar_migracao(engine, "downgrade")

    with engine.connect() as conn:
        relacoes = conn.execute(
            text("SELECT owner_user_id, friend_user_id FROM friend ORDER BY owner_user_id")
        ).all()
        assert relacoes == [(1, 2), (1, 3), (2, 1), (3, 1)]
        assert conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='friendship'")
        ).first() is None
        assert conn.execute(text("PRAGMA foreign_key_check")).all() == []


@pytest.mark.parametrize(
    "user_low_id, user_high_id, requester_id, status",
    [
        (1, 1, 1, "pending"),
        (1, 3, 1, "blocked"),
        (1, 3, 2, "pending"),
        (1, 3, None, "pending"),
        (1, 2, 1, "pending"),
        (2, 1, 2, "pending"),
    ],
)
def test_restricoes_rejeitam_relacoes_invalidas(
    tmp_path, user_low_id, user_high_id, requester_id, status
):
    engine = create_engine(f"sqlite:///{tmp_path / 'amizades-invalidas.db'}")
    _banco_antigo(engine)
    _executar_migracao(engine, "upgrade")

    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO friendship
                        (user_low_id, user_high_id, requested_by_user_id, status, created_at)
                    VALUES (:low, :high, :requester, :status, '2026-01-04')
                    """
                ),
                {
                    "low": user_low_id,
                    "high": user_high_id,
                    "requester": requester_id,
                    "status": status,
                },
            )
