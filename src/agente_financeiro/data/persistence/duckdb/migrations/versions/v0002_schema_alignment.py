
"""Alinhamento do schema de proveniência com os modelos de domínio."""

from pathlib import Path

import duckdb

from agente_financeiro.data.persistence.duckdb.migrations.runner import (
    Migration,
)

VERSION = 2
NAME = "provenance_transformation_schema_alignment"


def apply(connection: duckdb.DuckDBPyConnection) -> None:
    """Migra os metadados de transformação para estrutura compatível.

    A V0001 exige transformation_name e transformation_version
    simultaneamente. O modelo de domínio permite que cada campo
    seja informado independentemente.

    Os valores legados são preservados na nova tabela antes de
    limpar as colunas antigas. A tabela original e suas FKs não
    são reconstruídas.
    """

    connection.execute(
        """
        CREATE TABLE provenance_transformations (
            provenance_id UUID PRIMARY KEY,
            transformation_name VARCHAR,
            transformation_version VARCHAR,

            FOREIGN KEY (provenance_id)
                REFERENCES provenance_records(provenance_id),

            CHECK (
                transformation_name IS NOT NULL
                OR transformation_version IS NOT NULL
            ),

            CHECK (
                transformation_name IS NULL
                OR length(transformation_name) <= 256
            ),

            CHECK (
                transformation_version IS NULL
                OR length(transformation_version) <= 64
            )
        )
        """
    )

    connection.execute(
        """
        INSERT INTO provenance_transformations (
            provenance_id,
            transformation_name,
            transformation_version
        )
        SELECT
            provenance_id,
            transformation_name,
            transformation_version
        FROM provenance_records
        WHERE
            transformation_name IS NOT NULL
            OR transformation_version IS NOT NULL
        """
    )

    connection.execute(
        """
        UPDATE provenance_records
        SET
            transformation_name = NULL,
            transformation_version = NULL
        WHERE
            transformation_name IS NOT NULL
            OR transformation_version IS NOT NULL
        """
    )


MIGRATION = Migration(
    version=VERSION,
    name=NAME,
    source_path=Path(__file__).resolve(),
    apply=apply,
)
