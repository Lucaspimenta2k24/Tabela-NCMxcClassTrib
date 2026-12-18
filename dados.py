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
ARQ_ANEXOS = DIR / "anexos_oficiais.json"
ARQ_FONTES = DIR / "fontes_oficiais.json"
ARQ_ESTADO_FONTES = DIR / "fontes_estado.json"
ARQ_ESTADO_BASE = CACHE / "estado_base.json"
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



def carregar_json(caminho, padrao):
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else padrao


def sha256_de_bytes(conteudo):
    return hashlib.sha256(conteudo).hexdigest()


# Ajustes oficiais dos anexos da LC 214/2025 (NBS e NCM), aplicados a cada atualização.
ANEXOS_NBS = {"II", "III", "IX", "X", "XI"}


def cltr_id_vigente(base, cd, dia):
    for cid, r in base["cltr"].items():
        if r["cd"] == cd and ativo_em(r["ini"], r["fim"], dia):
            return cid
    raise RuntimeError(f"cClassTrib {cd} não está vigente em {dia}")


def ativo_em(ini, fim, dia):
    return (not ini or ini <= dia) and (not fim or fim >= dia)


def nome_oficial(con, tabela, col_cd, col_desc, col_fim, cod):
    linha = con.execute(
        f"SELECT {col_desc} FROM {tabela} WHERE {col_cd} = ? "
        f"ORDER BY COALESCE({col_fim}, '9999-12-31') DESC LIMIT 1", (cod,)).fetchone()
    return re.sub(r"^[\s\-–]+", "", limpa(linha[0]))[:250] if linha else ""


def aplicar_ajustes(base, con):
    aj = json.loads(ARQ_ANEXOS.read_text(encoding="utf-8"))
    dia = aj["vigencia"]
    proximo = -1
    # 1) NBS: os vínculos dos anexos revisados passam a ser os códigos publicados na lei
    antes = len(base["nbs"])
    # só saem os vínculos ligados aos itens dos anexos revisados; as regras sem anexo (gerais) ficam
    base["nbs"] = [r for r in base["nbs"] if r["anx"] not in ANEXOS_NBS]
    nbs_removidos = antes - len(base["nbs"])
    nbs_novos = 0
    for it in aj["nbs_itens"]:
        for cod in it["nbs"]:
            for cd in it["cltr"]:
                base["nbs"].append({"id": proximo, "cod": cod, "cltr": cltr_id_vigente(base, cd, dia),
                                    "anx": it["anexo"], "item": it["item"], "txt": it["texto"][:400],
                                    "ini": dia, "fim": None})
                proximo -= 1
                nbs_novos += 1
    # 2) NCM: vinhaça (IX/35) e cClassTrib corretos para os produtos dos anexos X e XI
    for it in aj["ncm_itens"]:
        for cod in it["ncm"]:
            for cd in it["cltr"]:
                if any(r["cod"] == cod and r["anx"] == it["anexo"] and r["item"] == it["item"] for r in base["ncm"]):
                    continue
                base["ncm"].append({"id": proximo, "cod": cod, "cltr": cltr_id_vigente(base, cd, dia),
                                    "anx": it["anexo"], "item": it["item"], "txt": it["texto"][:400],
                                    "ini": dia, "fim": None})
                proximo -= 1
    # regras sem anexo que repetem um vínculo oficial (mesmo código e cClassTrib) saem, para não duplicar
    oficiais = {(r["cod"], r["cltr"]) for r in base["nbs"] if r["anx"] in ANEXOS_NBS}
    base["nbs"] = [r for r in base["nbs"] if r["anx"] != "" or (r["cod"], r["cltr"]) not in oficiais]
    cid_x = cltr_id_vigente(base, "200039", dia)
    cid_xi = cltr_id_vigente(base, "200043", dia)
    cd_de = lambda cid: base["cltr"][cid]["cd"]
    corrig_x = 0
    for r in base["ncm"]:
        if r["anx"] == "X" and cd_de(r["cltr"]) == "200038":
            r["cltr"] = cid_x
            corrig_x += 1
    chaves_xi = {(r["cod"], r["item"]) for r in base["ncm"] if r["anx"] == "XI" and cd_de(r["cltr"]) == "200043"}
    nova, retirados_xi, reatribuidos_xi = [], 0, 0
    for r in base["ncm"]:
        if r["anx"] == "XI" and cd_de(r["cltr"]) == "200044":  # 200044 vale só para serviços (art. 142, II)
            if (r["cod"], r["item"]) in chaves_xi:
                retirados_xi += 1
                continue
            r = dict(r, cltr=cid_xi)
            reatribuidos_xi += 1
        nova.append(r)
    base["ncm"] = nova
    # 3) descrições oficiais dos códigos que entraram no painel
    for r in base["nbs"]:
        if r["cod"] not in base["nbs_desc"]:
            base["nbs_desc"][r["cod"]] = nome_oficial(con, "NBS", "NBS_CD", "NBS_DESCRICAO", "NBS_FIM_VIGENCIA", r["cod"]) or r["txt"][:250]
    for r in base["ncm"]:
        if r["cod"] not in base["ncm_desc"]:
            base["ncm_desc"][r["cod"]] = nome_oficial(con, "NCM", "NCM_CD", "NCM_DESCRICAO", "NCM_FIM_VIGENCIA", r["cod"]) or r["txt"][:250]
    base["meta"]["descricao_versao"] += " · Vínculos NBS dos anexos II, III, IX, X e XI conferidos com a LC 214/2025."
    info = {"fonte": aj["fonte"], "vigencia": dia, "nbs_removidos": nbs_removidos, "nbs_novos": nbs_novos,
            "ncm_x_corrigidos": corrig_x, "ncm_xi_retirados": retirados_xi, "ncm_xi_reatribuidos": reatribuidos_xi}
    base["meta"]["ajustes"] = info
    return info


# Fontes oficiais: verificação pelo conteúdo publicado em cada endereço.
def listar_fontes():
    fontes = carregar_json(ARQ_FONTES, {"fontes": []})["fontes"]
    estado = carregar_json(ARQ_ESTADO_FONTES, {})
    saida = []
    for f in fontes:
        e = estado.get(f["id"], {})
        saida.append({**f, "situacao": e.get("situacao", "ainda não verificada"),
                      "verificado_em": e.get("verificado_em", "—"), "acessivel": e.get("acessivel")})
    return saida


def verificar_fontes(timeout=25):
    fontes = carregar_json(ARQ_FONTES, {"fontes": []})["fontes"]
    estado = carregar_json(ARQ_ESTADO_FONTES, {})
    agora = dt.datetime.now().strftime("%d/%m/%Y %H:%M")
    for f in fontes:
        anterior = estado.get(f["id"], {})
        try:
            req = urllib.request.Request(f.get("verificar_em", f["url"]), headers={"User-Agent": "painel-cclasstrib/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                corpo = resp.read(8_000_000)
            digest = sha256_de_bytes(corpo)
            if "sha" not in anterior:
                situacao = "primeira verificação (referência registrada)"
            elif anterior["sha"] == digest:
                situacao = "sem alteração"
            else:
                situacao = "alterada: conferir o conteúdo"
            estado[f["id"]] = {"sha": digest, "situacao": situacao, "verificado_em": agora, "acessivel": True}
        except Exception as erro:  # sem rede, página fora do ar, etc.
            estado[f["id"]] = {**anterior, "situacao": "indisponível agora", "verificado_em": agora,
                               "acessivel": False, "erro": str(erro)[:160]}
    ARQ_ESTADO_FONTES.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")
    return listar_fontes()


def atualizar(forcar=False, data_ref=None):
    """Atualiza a base oficial (repositório da Receita) e reaplica os ajustes dos anexos.
    Devolve (mudou, mensagem)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    tgz = CACHE / "repo.tar.gz"
    baixar(tgz)
    sha_repo = sha256(tgz)
    sha_ajustes = sha256(ARQ_ANEXOS)
    sha_codigo = sha256(Path(__file__))
    estado = carregar_json(ARQ_ESTADO_BASE, {})
    reconstruir = forcar or not (CACHE / "rtc.db").exists() or sha_repo != estado.get("repo")
    regerar = (reconstruir or not JSON_PATH.exists() or estado.get("ajustes") != sha_ajustes
               or estado.get("codigo") != sha_codigo)
    if not regerar:
        return False, "Base oficial, ajustes e gerador sem alterações desde a última atualização."
    if reconstruir:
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
    else:
        con = sqlite3.connect(str(CACHE / "rtc.db"), isolation_level=None)
    base = extrair_dados(con, data_ref or dt.date.today().isoformat())
    info = aplicar_ajustes(base, con)
    con.close()
    tmp_json = JSON_PATH.with_suffix(".json.tmp")
    with open(tmp_json, "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp_json, JSON_PATH)
    ARQ_ESTADO_BASE.write_text(json.dumps({"repo": sha_repo, "ajustes": sha_ajustes, "codigo": sha_codigo,
                                           "atualizado_em": dt.datetime.now().isoformat(timespec="minutes")},
                                          ensure_ascii=False), encoding="utf-8")
    m = base["meta"]
    return True, (f"Base atualizada: {m['versao_base']} ({m['data_versao_base']}). "
                  f"Ajustes LC 214: {info['nbs_novos']} vínculos NBS aplicados "
                  f"({info['nbs_removidos']} antigos substituídos); NCM: {info['ncm_x_corrigidos']} do Anexo X "
                  f"e {info['ncm_xi_retirados'] + info['ncm_xi_reatribuidos']} do Anexo XI corrigidos.")


def main():
    ap = argparse.ArgumentParser(description="Atualiza a base oficial, os ajustes dos anexos e as fontes.")
    ap.add_argument("--forcar", action="store_true", help="reconstrói a base mesmo sem mudança")
    ap.add_argument("--so-fontes", action="store_true", help="apenas verifica as fontes oficiais")
    args = ap.parse_args()
    try:
        if not args.so_fontes:
            _, mensagem = atualizar(forcar=args.forcar)
            print(mensagem)
        for f in verificar_fontes():
            print(f"  {f['nome']}: {f['situacao']}")
    except Exception as erro:
        print(f"Falha na atualização: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
