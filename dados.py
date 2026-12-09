#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dados.py: gera e atualiza dados_painel.json com a base oficial da Receita Federal.

Fonte: Calculadora de Tributos da reforma tributária do consumo, código-fonte público em
https://github.com/ReceitaFederal/calculadora-rtc-regime-regular
Os dados (NCM/NBS x cClassTrib, anexos, CST, percentuais e vigências) saem dos scripts
Flyway do próprio projeto: criação B0001 e migrações V* em ordem numérica.

Uso:
    python dados.py            # atualiza só se a base oficial mudou
    python dados.py --forcar   # reconstrói mesmo sem mudança
"""

import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import re
import sqlite3
import sys
import tarfile
import tempfile
import urllib.request
from collections import defaultdict
from pathlib import Path

REPO_TGZ = ("https://github.com/ReceitaFederal/calculadora-rtc-regime-regular/"
            "archive/refs/heads/master.tar.gz")
DIR = Path(__file__).resolve().parent
JSON_PATH = DIR / "dados_painel.json"
CACHE = DIR / "cache"
PRAGMA_FK = re.compile(r"^\s*PRAGMA\s+foreign_keys\s*=\s*(ON|OFF)\s*;\s*$", re.I | re.M)


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 16), b""):
            h.update(bloco)
    return h.hexdigest()


def baixar(destino):
    req = urllib.request.Request(REPO_TGZ, headers={"User-Agent": "painel-cclasstrib/1.0"})
    with urllib.request.urlopen(req, timeout=300) as resp, open(destino, "wb") as out:
        for bloco in iter(lambda: resp.read(1 << 16), b""):
            out.write(bloco)


def ler(caminho):
    with open(caminho, encoding="utf-8", errors="replace") as f:
        return f.read()


def executar(con, sql, transacional):
    """Executa um script Flyway. PRAGMAs de chave estrangeira ficam fora da transação;
    o restante de cada migração roda em BEGIN/COMMIT, para que defer_foreign_keys funcione."""
    pos, partes = 0, []
    for m in PRAGMA_FK.finditer(sql):
        partes.append(("sql", sql[pos:m.start()]))
        partes.append(("pragma", m.group(0).strip()))
        pos = m.end()
    partes.append(("sql", sql[pos:]))
    for tipo, trecho in partes:
        if tipo == "pragma":
            con.execute(trecho)
        elif trecho.strip():
            try:
                con.executescript(("BEGIN;\n" + trecho + "\n;COMMIT;") if transacional else trecho)
            except Exception:
                try:
                    con.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise


def construir_banco(pasta_sql, caminho_db):
    if os.path.exists(caminho_db):
        os.remove(caminho_db)
    con = sqlite3.connect(caminho_db, isolation_level=None)
    executar(con, ler(os.path.join(pasta_sql, "criacao", "beforeMigrate.sql")), False)
    executar(con, ler(os.path.join(pasta_sql, "criacao", "B0001__sistema_tributario_completo.sql")), False)

    def ordem(p):
        m = re.match(r"V(\d+)__", os.path.basename(p))
        return int(m.group(1)) if m else 10 ** 9

    migracoes = sorted(glob.glob(os.path.join(pasta_sql, "manutencao", "V*.sql")), key=ordem)
    for p in migracoes:
        executar(con, ler(p), True)
    executar(con, ler(os.path.join(pasta_sql, "criacao", "afterMigrate.sql")), False)
    con.execute("PRAGMA foreign_keys = ON")
    return con, len(migracoes)


def limpa(texto):
    return re.sub(r"\s+", " ", texto or "").strip()


def extrair_dados(con, data_ref):
    q = lambda sql: con.execute(sql).fetchall()

    csts = {sid: {"cd": cd, "desc": limpa(desc)} for sid, cd, desc in q(
        "SELECT SITR_ID, SITR_CD, SITR_DESCRICAO FROM SITUACAO_TRIBUTARIA")}

    pct = defaultdict(list)
    for cid, sigla, valor, ini, fim in q(
            "SELECT p.PERE_CLTR_ID, t.TBTO_SIGLA, p.PERE_VALOR, p.PERE_INICIO_VIGENCIA, p.PERE_FIM_VIGENCIA "
            "FROM PERCENTUAL_REDUCAO p JOIN TRIBUTO t ON t.TBTO_ID = p.PERE_TBTO_ID"):
        pct[cid].append([sigla, valor, ini, fim])

    leg = defaultdict(list)
    for cid, curto, ref, ini, fim in q(
            "SELECT fc.FDCL_CLTR_ID, fl.FDLG_TEXTO_CURTO, fl.FDLG_REFERENCIA_NORMATIVA, "
            "fc.FDCL_INICIO_VIGENCIA, fc.FDCL_FIM_VIGENCIA "
            "FROM FUNDAMENTACAO_CLASSIFICACAO fc JOIN FUNDAMENTACAO_LEGAL fl ON fl.FDLG_ID = fc.FDCL_FDLG_ID"):
        if (ini or "") <= data_ref and (fim is None or fim >= data_ref):
            leg[cid].append([limpa(curto), limpa(ref)])

    cltr = {}
    for cid, cd, desc, sid, tipo, nomen, ini, fim in q(
            "SELECT CLTR_ID, CLTR_CD, CLTR_DESCRICAO, CLTR_SITR_ID, CLTR_TIPO_ALIQUOTA, "
            "CLTR_NOMENCLATURA, CLTR_INICIO_VIGENCIA, CLTR_FIM_VIGENCIA FROM CLASSIFICACAO_TRIBUTARIA"):
        cltr[cid] = {"cd": cd, "desc": limpa(desc), "cst": sid, "tipo": tipo or "",
                     "nomen": nomen or "", "ini": ini, "fim": fim,
                     "pct": pct.get(cid, []), "leg": leg.get(cid, [])[:4]}

    def regras(sql):
        return [{"id": i, "cod": cod, "cltr": cid, "anx": anx or "", "item": item or "",
                 "txt": limpa(txt)[:400], "ini": ini, "fim": fim}
                for i, cod, cid, anx, item, txt, ini, fim in q(sql)]

    ncm = regras(
        "SELECT na.NCMA_ID, na.NCMA_NCM_CD, na.NCMA_CLTR_ID, an.ANXO_NUMERO, an.ANXO_NUMERO_ITEM, "
        "an.ANXO_TEXTO_ITEM, na.NCMA_INICIO_VIGENCIA, na.NCMA_FIM_VIGENCIA "
        "FROM NCM_APLICAVEL na LEFT JOIN ANEXO an ON an.ANXO_ID = na.NCMA_ANXO_ID")
    nbs = regras(
        "SELECT na.NBSA_ID, na.NBSA_NBS_CD, na.NBSA_CLTR_ID, an.ANXO_NUMERO, an.ANXO_NUMERO_ITEM, "
        "an.ANXO_TEXTO_ITEM, na.NBSA_INICIO_VIGENCIA, na.NBSA_FIM_VIGENCIA "
        "FROM NBS_APLICAVEL na LEFT JOIN ANEXO an ON an.ANXO_ID = na.NBSA_ANXO_ID")

    ncm_exc = [{"rid": r, "cod": c, "ini": i, "fim": f} for r, c, i, f in q(
        "SELECT ENCM_NCMA_ID, ENCM_NCM_CD, ENCM_INICIO_VIGENCIA, ENCM_FIM_VIGENCIA FROM EXCECAO_NCM_APLICAVEL")]
    nbs_exc = [{"rid": r, "cod": c, "ini": i, "fim": f} for r, c, i, f in q(
        "SELECT ENBS_NBSA_ID, ENBS_NBS_CD, ENBS_INICIO_VIGENCIA, ENBS_FIM_VIGENCIA FROM EXCECAO_NBS_APLICAVEL")]

    def descricoes(tabela, col_cod, col_desc, col_fim, usados):
        saida = {}
        sql = (f"SELECT {col_cod}, {col_desc} FROM {tabela} "
               f"ORDER BY {col_cod}, COALESCE({col_fim}, '9999-12-31') DESC")
        for cod, desc in q(sql):
            if cod in usados and cod not in saida:
                saida[cod] = re.sub(r"^[\s\-–]+", "", limpa(desc))[:250]
        return saida

    ncm_desc = descricoes("NCM", "NCM_CD", "NCM_DESCRICAO", "NCM_FIM_VIGENCIA",
                          {r["cod"] for r in ncm} | {e["cod"] for e in ncm_exc})
    nbs_desc = descricoes("NBS", "NBS_CD", "NBS_DESCRICAO", "NBS_FIM_VIGENCIA",
                          {r["cod"] for r in nbs} | {e["cod"] for e in nbs_exc})

    versao_data, versao_desc, versao = con.execute(
        "SELECT VRBD_DATA, VRBD_DESCRICAO, VRBD_VERSAO_BASE_DADO FROM VERSAO_BASE_DADO "
        "ORDER BY rowid DESC LIMIT 1").fetchone()

    return {
        "meta": {
            "gerado_em": dt.datetime.now().strftime("%d/%m/%Y %H:%M"),
            "data_ref_padrao": data_ref,
            "versao_base": versao,
            "data_versao_base": str(versao_data)[:10],
            "descricao_versao": limpa(versao_desc),
        },
        "csts": csts,
        "cltr": cltr,
        "ncm": ncm,
        "ncm_exc": ncm_exc,
        "nbs": nbs,
        "nbs_exc": nbs_exc,
        "ncm_desc": ncm_desc,
        "nbs_desc": nbs_desc,
    }


def atualizar(forcar=False, data_ref=None):
    """Verifica a base oficial e regenera dados_painel.json se ela mudou.
    Devolve (mudou, mensagem)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    tgz = CACHE / "repo.tar.gz"
    baixar(tgz)
    assinatura = sha256(tgz)
    arq_assinatura = CACHE / "ultimo.sha256"
    anterior = arq_assinatura.read_text(encoding="utf-8").strip() if arq_assinatura.exists() else ""
    if assinatura == anterior and not forcar and JSON_PATH.exists():
        return False, "Base oficial sem alterações desde a última verificação."

    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(tgz) as t:
            membros = [m for m in t.getmembers() if "/flyway/sql/" in m.name]
            try:
                t.extractall(tmp, members=membros, filter="data")
            except TypeError:  # Python anterior ao 3.12 não tem o parâmetro filter
                t.extractall(tmp, members=membros)
        pastas = glob.glob(os.path.join(tmp, "*", "flyway", "sql"))
        if not pastas:
            raise RuntimeError("estrutura do repositório mudou: pasta flyway/sql não encontrada")
        con, _ = construir_banco(pastas[0], str(CACHE / "rtc.db"))
        base = extrair_dados(con, data_ref or dt.date.today().isoformat())
        con.close()

    tmp_json = JSON_PATH.with_suffix(".json.tmp")
    with open(tmp_json, "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp_json, JSON_PATH)
    arq_assinatura.write_text(assinatura, encoding="utf-8")
    m = base["meta"]
    return True, (f"Base atualizada: {m['versao_base']} ({m['data_versao_base']}), "
                  f"{len(base['ncm'])} regras NCM, {len(base['nbs'])} regras NBS, "
                  f"{len(base['cltr'])} cClassTrib.")


def main():
    ap = argparse.ArgumentParser(description="Atualiza dados_painel.json com a base oficial da Receita Federal.")
    ap.add_argument("--forcar", action="store_true", help="reconstrói mesmo sem mudança na base")
    args = ap.parse_args()
    try:
        _, mensagem = atualizar(forcar=args.forcar)
    except Exception as erro:
        print(f"Falha na atualização: {erro}", file=sys.stderr)
        return 1
    print(mensagem)
    return 0


if __name__ == "__main__":
    sys.exit(main())
