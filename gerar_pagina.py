#!/usr/bin/env python3
"""Gera o index.html do Lunar On Time a partir do CSV (ou .zip) da consulta mestra.

Uso:
    python3 gerar_pagina.py CAMINHO_DO_CSV_OU_ZIP [--saida index.html] [--modelo index.html]

O modelo é um index.html existente: o script troca só os dados embutidos
(gzip + base64 dentro de <script id="payload">) e o carimbo do cabeçalho.
Colunas esperadas do CSV: pacote_id, pacote, cod_pacote, tipo_pacote, trilha_id,
trilha, trilha_ordem, no_id, pai_id, nivel, titulo, ordem, tipo, obrigatorio,
material_ordem, material_id, material, material_status, jw, duracao_seg,
gravado_em, codigo, fonte_codigo, qtd_codigos_escopo.
"""
import argparse, base64, csv, gzip, io, json, re, sys, zipfile
from pathlib import Path

csv.field_size_limit(10**9)

TIPO = {"videos": 0, "documents": 1, "quizzes": 2, "exams": 3, "blogs": 4}
STATUS = {"PUBLISHED": 1, "DRAFT": 2, "ARCHIVED": 3}
FONTE = {"directus": 1, "escopo": 2}
OBRIG = {"obrigatorio": 1, "opcional": 2}


def ler_linhas(caminho):
    p = Path(caminho)
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            with z.open(nome) as f:
                return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline="")))
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


COLUNAS = ["pacote_id", "pacote", "cod_pacote", "tipo_pacote", "trilha_id", "trilha", "trilha_ordem",
           "no_id", "pai_id", "nivel", "titulo", "ordem", "tipo", "obrigatorio", "material_ordem",
           "material_id", "material", "material_status", "jw", "duracao_seg", "gravado_em", "codigo",
           "fonte_codigo", "qtd_codigos_escopo"]


def falhar(msg):
    print("ERRO: " + msg, file=sys.stderr)
    sys.exit(2)


def conferir_colunas(linhas):
    if not linhas:
        falhar("o CSV veio vazio (sem nenhuma linha de dados).")
    faltam = [c for c in COLUNAS if c not in linhas[0]]
    if faltam:
        falhar("o CSV não tem as colunas esperadas: " + ", ".join(faltam) + ". Confira se é o resultado da consulta mestra.")


def numero(txt):
    return int(txt.replace(".", ""))


def proteger(html_modelo, n_linhas, n_pacotes):
    """Recusa dados que destoam muito da versão atual da página (ex.: download cortado)."""
    m = re.search(r'<div class="m">([\d\.]+) linhas do CSV · ([\d\.]+) pacotes</div>', html_modelo)
    if not m:
        print("aviso: não achei o carimbo anterior; proteção por tamanho ignorada.")
        return
    ant_l, ant_p = numero(m.group(1)), numero(m.group(2))
    if not (0.9 * ant_l <= n_linhas <= 1.25 * ant_l):
        falhar(f"{n_linhas} linhas no CSV novo contra {ant_l} na página atual (aceito entre 90% e 125%). Nada foi alterado.")
    if not (0.9 * ant_p <= n_pacotes <= 1.25 * ant_p):
        falhar(f"{n_pacotes} pacotes no CSV novo contra {ant_p} na página atual (aceito entre 90% e 125%). Nada foi alterado.")


def inteiro(v, padrao=0):
    v = (v or "").strip()
    if not v:
        return padrao
    try:
        return int(round(float(v)))
    except ValueError:
        return padrao


def montar(linhas):
    S, SI = [], {}

    def si(s):
        s = s if s is not None else ""
        i = SI.get(s)
        if i is None:
            i = SI[s] = len(S)
            S.append(s)
        return i

    si("")
    trilhas, trilha_idx = [], {}
    pacotes, pacote_idx = [], {}
    nos, no_idx, no_dados = [], {}, {}
    ativos, ativo_idx = [], {}
    no_ativos = {}

    for r in linhas:
        tid = r["trilha_id"]
        if tid not in trilha_idx:
            trilha_idx[tid] = len(trilhas)
            trilhas.append([tid, si(r["trilha"]), []])
        pid = r["pacote_id"]
        if pid not in pacote_idx:
            pacote_idx[pid] = len(pacotes)
            pacotes.append({"id": pid, "nome": r["pacote"].strip(), "cod": r["cod_pacote"], "tipo": r["tipo_pacote"], "tr": {}})
        pk = pacotes[pacote_idx[pid]]
        if tid not in pk["tr"]:
            pk["tr"][tid] = (inteiro(r["trilha_ordem"], 10**9), len(pk["tr"]))

        nid = r["no_id"]
        if nid not in no_idx:
            no_idx[nid] = len(nos)
            nos.append(nid)
            no_dados[nid] = r
            no_ativos[nid] = {}

        mid = r["material_id"]
        if not mid:
            continue
        if mid not in ativo_idx:
            ativo_idx[mid] = len(ativos)
            tipo = TIPO.get(r["tipo"], 5)
            dur = inteiro(r["duracao_seg"], -1) if tipo == 0 else -1
            ativos.append([
                tipo, si(r["material"]), STATUS.get(r["material_status"].strip().upper(), 0),
                si(r["jw"].strip()), dur, si(r["gravado_em"]), si(r["codigo"]),
                FONTE.get(r["fonte_codigo"], 0), inteiro(r["qtd_codigos_escopo"]), mid,
            ])
        chave = (inteiro(r["material_ordem"]), mid)
        no_ativos[nid].setdefault(chave, OBRIG.get(r["obrigatorio"].strip(), 0))

    N = []
    for nid in nos:
        r = no_dados[nid]
        pai = -1 if inteiro(r["nivel"], 1) <= 1 else no_idx.get(r["pai_id"], -1)
        mats = [[ativo_idx[m], ob] for (_, m), ob in sorted(no_ativos[nid].items(), key=lambda kv: kv[0][0])]
        N.append([si(r["titulo"]), pai, inteiro(r["ordem"]), nid, trilha_idx[r["trilha_id"]], mats])

    raizes = [[] for _ in trilhas]
    for i, n in enumerate(N):
        if n[1] < 0:
            raizes[n[4]].append(i)
    for t, rs in zip(trilhas, raizes):
        t[2] = sorted(rs, key=lambda i: (N[i][2], i))

    P = []
    for pk in pacotes:
        ordem = sorted(pk["tr"].items(), key=lambda kv: kv[1])
        P.append([pk["id"], si(pk["nome"]), pk["cod"], si(pk["tipo"]), [trilha_idx[t] for t, _ in ordem]])

    return {"s": S, "p": P, "t": trilhas, "n": N, "a": ativos}


def br(n):
    return f"{n:,}".replace(",", ".")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--saida", default="index.html")
    ap.add_argument("--modelo", default="index.html")
    ap.add_argument("--data", help="dd/mm/aaaa (padrão: data no nome do arquivo)")
    ap.add_argument("--proteger", action="store_true", help="recusa CSV que destoe muito da página atual")
    a = ap.parse_args()

    linhas = ler_linhas(a.csv)
    conferir_colunas(linhas)
    dados = montar(linhas)
    if not (dados["p"] and dados["t"] and dados["n"]):
        falhar("o CSV não gerou pacotes, trilhas ou nós.")

    data = a.data
    if not data:
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", Path(a.csv).name)
        data = f"{m.group(3)}/{m.group(2)}/{m.group(1)}" if m else ""

    bruto = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    payload = base64.b64encode(gzip.compress(bruto, 9, mtime=0)).decode("ascii")

    html = Path(a.modelo).read_text(encoding="utf-8")
    if a.proteger:
        proteger(html, len(linhas), len(dados["p"]))
    ini = html.index('<script id="payload" type="text/plain">') + len('<script id="payload" type="text/plain">')
    fim = html.index("</script>", ini)
    html = html[:ini] + payload + html[fim:]

    html, n1 = re.subn(r'(<div class="d">)Consulta de [^<]*(</div>)', lambda m: f"{m.group(1)}Consulta de {data}{m.group(2)}", html, count=1)
    html, n2 = re.subn(r'(<div class="m">)[^<]*(</div>)', lambda m: f"{m.group(1)}{br(len(linhas))} linhas do CSV · {br(len(dados['p']))} pacotes{m.group(2)}", html, count=1)
    html, n3 = re.subn(r"Descompactando [\d\. ]+ ?(?:mil )?linhas\.", f"Descompactando {round(len(linhas) / 1000)} mil linhas.", html, count=1)
    if not (n1 and n2 and n3):
        sys.exit("Não achei o carimbo do cabeçalho no modelo; confira o index.html.")

    temp = Path(a.saida).with_name(Path(a.saida).name + ".tmp")
    temp.write_text(html, encoding="utf-8")
    # confere que os dados embutidos abrem e batem com o que foi montado
    lido = re.search(r'<script id="payload" type="text/plain">(.*?)</script>', temp.read_text(encoding="utf-8"), re.S).group(1)
    volta = json.loads(gzip.decompress(base64.b64decode(lido)).decode("utf-8"))
    if (len(volta["p"]), len(volta["t"]), len(volta["n"]), len(volta["a"])) != (len(dados["p"]), len(dados["t"]), len(dados["n"]), len(dados["a"])):
        temp.unlink()
        falhar("os dados embutidos não conferem com o que foi gerado.")
    temp.replace(a.saida)
    print(f"{len(linhas)} linhas -> {len(dados['p'])} pacotes, {len(dados['t'])} trilhas, {len(dados['n'])} nós, {len(dados['a'])} materiais, {len(dados['s'])} textos")
    print(f"gravado em {a.saida} ({Path(a.saida).stat().st_size/1e6:.1f} MB)")


if __name__ == "__main__":
    main()
