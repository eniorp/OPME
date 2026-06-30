"""Importa kits cirúrgicos OPME a partir de kitsOPME.csv para o Oracle.

CSV de entrada (delimitado por ';'):
    especialidade;tuss;kit;itemOpme;material_id

Para cada grupo (tuss, kit) o script:
  1. busca/cria tipo_proc_opme  pelo nome da especialidade   -> tipo_id
  2. busca exame em exames pelo TUSS (codigo) e ativo='S'   -> exame_id_aux
  3. vincula tipo_proc_opmexexame                            (tipo_id, exame_id)
  4. busca/cria kit_cirurgias pelo nome do kit              -> kit_id
  5. vincula tipo_proc_opmexkit                              (tipo_id, kit_id)
  6. busca/cria kit_cirurgiasxitens                          (kit_id, exame_id) -> item_id
  7. para cada linha do grupo, vincula kit_cirurgiasxmat     (item_id, material_id)

Todos os passos verificam existência antes de inserir, então o script é seguro
para reprocessar o mesmo CSV.
"""

import argparse
import csv
import getpass
import os
import sys
import unicodedata
from collections import OrderedDict
from pathlib import Path

import oracledb


def normalizar(texto: str) -> str:
    """UPPERCASE + remove acentos/diacríticos + colapsa espaços.

    Ex.: 'Ressecção endoscópica de próstata' -> 'RESSECCAO ENDOSCOPICA DE PROSTATA'
    Evita problema de NLS no Oracle quando o charset do banco não comporta multibyte.
    """
    if texto is None:
        return ""
    nfkd = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in nfkd if not unicodedata.combining(c))
    return " ".join(sem_acento.upper().split())

#CSV_ENTRADA = Path(r"c:\enio\claude.code\kitOPME\kitsOPME.csv")
CSV_ENTRADA = Path(r"C:\enio\claude.code\kitOPME\kitopme2.0.csv")
CSV_SAIDA = Path(r"c:\enio\claude.code\kitOPME\kits_inseridos.csv")

DSN = "10.200.0.138/info"
USER = "mksaude"


def ativar_modo_thick(lib_dir: str | None = None):
    lib_dir = lib_dir or os.environ.get("ORACLE_CLIENT_LIB_DIR")
    try:
        if lib_dir:
            oracledb.init_oracle_client(lib_dir=lib_dir)
        else:
            oracledb.init_oracle_client()
    except oracledb.Error as e:
        print(
            "Falha ao inicializar Oracle Client (modo thick).\n"
            "Use --client-dir ou env ORACLE_CLIENT_LIB_DIR.\n"
            f"Detalhe: {e}",
            file=sys.stderr,
        )
        sys.exit(3)


def ler_csv(caminho: Path):
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            with caminho.open("r", encoding=encoding, newline="") as f:
                linhas = list(csv.reader(f, delimiter=";"))
            break
        except UnicodeDecodeError:
            continue
    else:
        raise RuntimeError(f"Não foi possível decodificar {caminho}")

    if not linhas:
        return []

    registros = []
    for n, linha in enumerate(linhas[1:], start=2):
        if not linha or all(not c.strip() for c in linha):
            continue
        if len(linha) < 5:
            print(f"  linha {n} ignorada (colunas insuficientes): {linha}", file=sys.stderr)
            continue
        especialidade = normalizar(linha[0])
        tuss = normalizar(linha[1])
        kit = normalizar(linha[2])
        item_opme = normalizar(linha[3])
        material_id_raw = linha[4].strip()
        if not especialidade or not tuss or not kit or not material_id_raw:
            print(f"  linha {n} ignorada (campo obrigatório vazio): {linha}", file=sys.stderr)
            continue
        try:
            material_id = int(material_id_raw)
        except ValueError:
            print(f"  linha {n} ignorada (material_id não numérico): {material_id_raw}", file=sys.stderr)
            continue
        registros.append({
            "especialidade": especialidade,
            "tuss": tuss,
            "kit": kit,
            "item_opme": item_opme,
            "material_id": material_id,
        })
    return registros


def agrupar(registros):
    grupos = OrderedDict()
    for r in registros:
        chave = (r["especialidade"],r["tuss"], r["kit"])
      
        if chave not in grupos:
            print('chave',chave)
            grupos[chave] = {
                "especialidade": r["especialidade"],
                "tuss": r["tuss"],
                "kit": r["kit"],
                "materiais": [],
            }
        grupos[chave]["materiais"].append(r["material_id"])
    return list(grupos.values())


def _scalar(cur, sql, **binds):
    cur.execute(sql, binds)
    row = cur.fetchone()
    return row[0] if row else None


def _insert_returning_id(cur, sql, **binds):
    id_out = cur.var(oracledb.NUMBER)
    binds["id_out"] = id_out
    cur.execute(sql, binds)
    val = id_out.getvalue()
    if isinstance(val, list):
        val = val[0]
    return int(val)


def get_or_create_tipo_proc_opme(cur, especialidade):
    existente = _scalar(
        cur,
        "SELECT id FROM tipo_proc_opme WHERE nome = :nome",
        nome=especialidade,
    )
    if existente is not None:
        return int(existente), "existente"

    ordem = _scalar(cur, "SELECT NVL(MAX(ordem), 0) + 1 FROM tipo_proc_opme") or 1

    novo = _insert_returning_id(
        cur,
        """
        INSERT INTO tipo_proc_opme
            (id, empresa_id, nome, ativo, alt_qtde, ordem,
             vincula_marca_kit, info_kitxmarcas,INFO_MSG,INFO_MARCAS)
        VALUES
            (seq_tipo_proc_opme.NEXTVAL, 1, :nome, 1, 1, :ordem, 1, 1,0,0)
        RETURNING id INTO :id_out
        """,
        nome=especialidade,
        ordem=int(ordem),
    )
    return novo, "criado"

def inserir_tipo_proc_opmexespec(cursor, tipo_id):
    codigos_esp = [
        183, 150, 190, 350, 380, 330, 130, 260, 250, 430,
        265, 51, 251, 120, 20, 340, 31, 310, 261, 270,
        785, 171, 290, 640, 160, 90, 60, 230, 100, 140,
        400, 601, 999, 760, 401, 300, 30, 420, 180, 360,
        184, 271, 10, 780, 181
    ]

    espec_ids = []
    nao_encontrados = []
    for cd in codigos_esp:
        eid = _scalar(
            cursor,
            "SELECT id FROM especialidades WHERE codigo = :cdEsp",
            cdEsp=str(cd),
        )
        if eid is None:
            nao_encontrados.append(cd)
        else:
            espec_ids.append(int(eid))

    if nao_encontrados:
        print(
            f"  AVISO: {len(nao_encontrados)} código(s) de especialidade sem id em especialidades: {nao_encontrados}",
            file=sys.stderr,
        )

    cursor.execute(
        "SELECT espec_id FROM tipo_proc_opmexespec WHERE tipo_id = :t",
        {"t": tipo_id},
    )
    ja_vinculados = {int(r[0]) for r in cursor.fetchall()}
    novos = [e for e in espec_ids if e not in ja_vinculados]

    if not novos:
        print(
            f"  tipo_proc_opmexespec: {len(espec_ids)} já vinculado(s) ao tipo {tipo_id}, nada a inserir."
        )
        return

    sql = """
        insert into tipo_proc_opmexespec (id, tipo_id, espec_id)
        values (seq_tipo_proc_opmexespec.nextval, :1, :2)
    """
    dados = [(tipo_id, e) for e in novos]
    cursor.executemany(sql, dados)

    print(
        f"  tipo_proc_opmexespec: {len(novos)} inserido(s) "
        f"(de {len(espec_ids)} código(s) resolvido(s); {len(ja_vinculados)} já existia(m))."
    )
    

def get_exame_id(cur, tuss):
    return _scalar(
        cur,
        "SELECT id FROM exames WHERE codigo = :tuss AND ativo = 'S'",
        tuss=tuss,
    )


def link_tipo_proc_opmexexame(cur, tipo_id, exame_id):
    existente = _scalar(
        cur,
        "SELECT id FROM tipo_proc_opmexexame WHERE tipo_id = :t AND exame_id = :e",
        t=tipo_id, e=exame_id,
    )
    if existente is not None:
        return int(existente), "existente"
    novo = _insert_returning_id(
        cur,
        """
        INSERT INTO tipo_proc_opmexexame (id, tipo_id, exame_id)
        VALUES (seq_tipo_proc_opmexexame.NEXTVAL, :tipo_id, :exame_id)
        RETURNING id INTO :id_out
        """,
        tipo_id=tipo_id, exame_id=exame_id,
    )
    return novo, "criado"


def get_or_create_kit_cirurgias(cur, nome):
    existente = _scalar(
        cur,
        "SELECT id FROM kit_cirurgias WHERE nome = :nome",
        nome=nome,
    )
    if existente is not None:
        return int(existente), "existente"
    novo = _insert_returning_id(
        cur,
        """
        INSERT INTO kit_cirurgias (id, nome, ativo, empresa_id, criado_wizard)
        VALUES (seq_kit_cirurgias.NEXTVAL, :nome, 'S', 1, 0)
        RETURNING id INTO :id_out
        """,
        nome=nome,
    )
    return novo, "criado"


def link_tipo_proc_opmexkit(cur, tipo_id, kit_id):
    existente = _scalar(
        cur,
        "SELECT id FROM tipo_proc_opmexkit WHERE tipo_id = :t AND kit_id = :k",
        t=tipo_id, k=kit_id,
    )
    if existente is not None:
        return int(existente), "existente"
    novo = _insert_returning_id(
        cur,
        """
        INSERT INTO tipo_proc_opmexkit (id, tipo_id, kit_id, ordem)
        VALUES (seq_tipo_proc_opmexkit.NEXTVAL, :tipo_id, :kit_id, 1)
        RETURNING id INTO :id_out
        """,
        tipo_id=tipo_id, kit_id=kit_id,
    )
    tipokit_id = _scalar(
        cur,
        "SELECT id FROM tipo_proc_opmexkit WHERE tipo_id = :t AND kit_id = :k",
        t=tipo_id, k=kit_id,
    )    
    _insert_returning_id(
        cur,
        """
        insert into tipo_proc_opmexkitxmarca values(seq_tipo_proc_opmexkitxmarca.nextval,:tipokit_id,'A CRITÉRIO DA OPERADORA',0,'',1)
        RETURNING id INTO :id_out
        """,
        tipokit_id=tipokit_id,
    )

    return novo, "criado"


def get_or_create_kit_cirurgiasxitens(cur, kit_id, exame_id):
    existente = _scalar(
        cur,
        "SELECT id FROM kit_cirurgiasxitens WHERE kit_id = :k AND exame_id = :e",
        k=kit_id, e=exame_id,
    )
    if existente is not None:
        return int(existente), "existente"
    novo = _insert_returning_id(
        cur,
        """
        INSERT INTO kit_cirurgiasxitens (id, kit_id, exame_id, qtde)
        VALUES (seq_kit_cirurgiasxitens.NEXTVAL, :kit_id, :exame_id, 1)
        RETURNING id INTO :id_out
        """,
        kit_id=kit_id, exame_id=exame_id,
    )
    return novo, "criado"


def link_kit_cirurgiasxmat(cur, item_id, material_id):
    existente = _scalar(
        cur,
        "SELECT id FROM kit_cirurgiasxmat WHERE item_id = :i AND material_id = :m",
        i=item_id, m=material_id,
    )
    if existente is not None:
        return int(existente), "existente"
    novo = _insert_returning_id(
        cur,
        """
        INSERT INTO kit_cirurgiasxmat (id, item_id, material_id, qtde)
        VALUES (seq_kit_cirurgiasxmat.NEXTVAL, :item_id, :material_id, 1)
        RETURNING id INTO :id_out
        """,
        item_id=item_id, material_id=material_id,
    )
    return novo, "criado"


def main():
    parser = argparse.ArgumentParser(
        description="Importa kits OPME para o Oracle a partir de kitsOPME.csv"
    )
    parser.add_argument("--password", "-p", help="Senha do usuário Oracle.")
    parser.add_argument("--dry-run", action="store_true", help="Rollback no final.")
    parser.add_argument("--client-dir", help="Diretório do Oracle Instant Client.")
    parser.add_argument("--thin", action="store_true", help="Força modo thin.")
    args = parser.parse_args()

    if not args.thin:
        ativar_modo_thick(args.client_dir)

    password = args.password or getpass.getpass(f"Senha Oracle para {USER}@{DSN}: ")

    registros = ler_csv(CSV_ENTRADA)
    if not registros:
        print("Nenhum registro encontrado no CSV.", file=sys.stderr)
        sys.exit(1)
    grupos = agrupar(registros)
    print(f"Lidos {len(registros)} registros, agrupados em {len(grupos)} kit(s).")
    print(grupos)

    try:
        conn = oracledb.connect(user=USER, password=password, dsn=DSN)
    except oracledb.Error as e:
        print(f"Erro ao conectar no Oracle: {e}", file=sys.stderr)
        sys.exit(2)

    resumo = []
    try:
        with conn.cursor() as cur:
            
            
            for g in grupos:
                especialidade = g["especialidade"]
                tuss = g["tuss"]
                kit = g["kit"]
                materiais = g["materiais"]
                print(f"\n== Kit: {kit!r}  especialidade={especialidade}  tuss={tuss}  ({len(materiais)} material(is)) ==")

                try:
                    tipo_id, st = get_or_create_tipo_proc_opme(cur, especialidade)
                    print(f"  tipo_proc_opme        id={tipo_id} ({st})")

                    inserir_tipo_proc_opmexespec(cur,tipo_id=tipo_id)
                    print(f"  tipo_proc_opmexespec    id={tipo_id} ({45})")
                    
                    exame_id_aux = get_exame_id(cur, tuss)
                    if exame_id_aux is None:
                        print(f"  AVISO: exame ativo não encontrado para tuss={tuss}. Pulando kit.")
                        continue
                    exame_id_aux = int(exame_id_aux)
                    print(f"  exames                id={exame_id_aux}")

                    _, st = link_tipo_proc_opmexexame(cur, tipo_id, exame_id_aux)
                    print(f"  tipo_proc_opmexexame  ({st})")

                    kit_id, st = get_or_create_kit_cirurgias(cur, kit )
                    print(f"  kit_cirurgias         id={kit_id} ({st})")

                    _, st = link_tipo_proc_opmexkit(cur, tipo_id, kit_id)
                    print(f"  tipo_proc_opmexkit    ({st})")

                    item_id, st = get_or_create_kit_cirurgiasxitens(cur, kit_id, exame_id_aux)
                    print(f"  kit_cirurgiasxitens   id={item_id} ({st})")

                    for material_id in materiais:
                        _, st = link_kit_cirurgiasxmat(cur, item_id, material_id)
                        print(f"    kit_cirurgiasxmat  material_id={material_id} ({st})")

                    resumo.append({
                        "especialidade": especialidade,
                        "tuss": tuss,
                        "kit": kit,
                        "tipo_id": tipo_id,
                        "exame_id": exame_id_aux,
                        "kit_id": kit_id,
                        "item_id": item_id,
                        "materiais": ";".join(str(m) for m in materiais),
                    })
                except oracledb.Error as e:
                    print(f"  ERRO no kit {kit!r}: {e}", file=sys.stderr)
                    raise

        if args.dry_run:
            conn.rollback()
            print("\nDry-run: rollback executado, nada gravado.")
        else:
            conn.commit()
            print(f"\nCommit realizado. {len(resumo)} kit(s) processado(s).")
    finally:
        conn.close()

    with CSV_SAIDA.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["especialidade", "tuss", "kit", "tipo_id", "exame_id", "kit_id", "item_id", "materiais"],
            delimiter=";",
        )
        writer.writeheader()
        writer.writerows(resumo)
    print(f"Resumo gravado em: {CSV_SAIDA}")



if __name__ == "__main__":
    main()
