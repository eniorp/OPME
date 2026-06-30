import argparse
import csv
import getpass
import os
import sys
from pathlib import Path

import oracledb

CSV_ENTRADA = Path(r"c:\enio\claude.code\kitOPME\itensOpme.csv")
CSV_SAIDA = Path(r"c:\enio\claude.code\kitOPME\materiais_inseridos.csv")

DSN = "10.200.0.138/info"
USER = "mksaude"


def ativar_modo_thick(lib_dir: str | None = None):
    """Inicializa o Oracle Client (modo thick).

    Necessário quando o servidor usa verificador de senha antigo
    (erro DPY-3015 em modo thin). Requer Oracle Instant Client instalado.
    """
    lib_dir = lib_dir or os.environ.get("ORACLE_CLIENT_LIB_DIR")
    try:
        if lib_dir:
            oracledb.init_oracle_client(lib_dir=lib_dir)
        else:
            oracledb.init_oracle_client()
    except oracledb.Error as e:
        print(
            "Falha ao inicializar Oracle Client (modo thick).\n"
            "Instale o Oracle Instant Client e informe o caminho via\n"
            "--client-dir ou variável de ambiente ORACLE_CLIENT_LIB_DIR.\n"
            f"Detalhe: {e}",
            file=sys.stderr,
        )
        sys.exit(3)

SQL_INSERT = """
INSERT INTO materiais
    (id, codigo, unidade_id, grupo_id, nome, empresa_id,
     ativo, unidade_est_id, usar_lote, sep_etapa_unica_dia,tipo_insumo)
VALUES
    (seq_materiais.NEXTVAL, :codigo, 56, 264, :nome, 1,
     'S', 56, 'N', 0,'99')
RETURNING id INTO :id_out
"""

def material_existe(conn, nome: str) -> bool:
    sql = "SELECT COUNT(*) FROM materiais WHERE nome = :nome AND empresa_id = 1 and TIPO_INSUMO = '99'"
    with conn.cursor() as cur:
        cur.execute(sql, {"nome": nome})
        count = cur.fetchone()[0]
    return count > 0

def ler_csv(caminho: Path):
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            with caminho.open("r", encoding=encoding, newline="") as f:
                reader = csv.reader(f, delimiter=";")
                linhas = list(reader)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise RuntimeError(f"Não foi possível decodificar {caminho}")

    if not linhas:
        return []

    registros = []
    for linha in linhas[1:]:
        if not linha or all(not c.strip() for c in linha):
            continue
        if len(linha) < 2:
            continue
        codigo = linha[0].strip()
        nome = linha[1].strip()
        if not codigo or not nome:
            continue
        registros.append((codigo, nome))
    return registros


def main():
    parser = argparse.ArgumentParser(
        description="Insere itens OPME na tabela materiais (Oracle)."
    )
    parser.add_argument(
        "--password",
        "-p",
        help="Senha do usuário Oracle. Se omitida, será solicitada.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Não faz commit, apenas simula.",
    )
    parser.add_argument(
        "--client-dir",
        help=(
            "Diretório do Oracle Instant Client (modo thick). "
            "Também pode ser informado via env ORACLE_CLIENT_LIB_DIR."
        ),
    )
    parser.add_argument(
        "--thin",
        action="store_true",
        help="Força modo thin (padrão é thick por causa do DPY-3015).",
    )
    args = parser.parse_args()

    if not args.thin:
        ativar_modo_thick(args.client_dir)

    password = args.password or getpass.getpass(f"Senha Oracle para {USER}@{DSN}: ")
    print(password)
    registros = ler_csv(CSV_ENTRADA)
    if not registros:
        print("Nenhum registro encontrado no CSV.", file=sys.stderr)
        sys.exit(1)

    print(f"Lidos {len(registros)} registros de {CSV_ENTRADA}")

    inseridos = []
    try:
        conn = oracledb.connect(user=USER, password=password, dsn=DSN)
    except oracledb.Error as e:
        print(f"Erro ao conectar no Oracle: {e}", file=sys.stderr)
        sys.exit(2)

    try:
        with conn.cursor() as cur:
            for codigo, nome in registros:
                id_out = cur.var(oracledb.NUMBER)
                try:
                  if not material_existe(conn, nome):
                    material_existe
                    cur.execute(
                        SQL_INSERT,
                        codigo=codigo,
                        nome=nome,
                        id_out=id_out,
                    )
                    novo_id = id_out.getvalue()
                    if isinstance(novo_id, list):
                        novo_id = novo_id[0]
                    novo_id = int(novo_id)
                    inseridos.append((novo_id, codigo, nome))
                    print(f"  OK  id={novo_id}  codigo={codigo}  nome={nome}")
                except oracledb.Error as e:
                    print(
                        f"  ERRO inserindo codigo={codigo} nome={nome}: {e}",
                        file=sys.stderr,
                    )

        if args.dry_run:
            conn.rollback()
            print("Dry-run: rollback executado, nada foi gravado.")
        else:
            conn.commit()
            print(f"Commit realizado. {len(inseridos)} registros gravados.")
    finally:
        conn.close()

    with CSV_SAIDA.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["id", "codigo", "nome"])
        writer.writerows(inseridos)

    print(f"CSV de saída gerado: {CSV_SAIDA}")


if __name__ == "__main__":
    main()
