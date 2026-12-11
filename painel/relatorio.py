"""Consultas das NFs de transferência emitidas por uma loja no mês.

Regras:
- Transferência = Fiscal_NF com CFOP em cfops_transferencia (unidades.json) e NFe AUTORIZADA.
- Número da NF = Fiscal_NFe.NF; data = Fiscal_NF.Data_Emissao; valor = Fiscal_NF.Total_NF.
- Itens em Fiscal_NF_Produto (NF -> Fiscal_NF.Codigo); a soma dos itens bate com o Total_NF.
- Grupo = Grupo_Produto do cadastro da loja emissora (os códigos de grupo mudam entre lojas,
  por isso o navegador junta os grupos pela descrição).
- Filial de destino = CNPJ do destinatário (filiais em unidades.json); fora da lista, o nome da nota.
"""
import re
from datetime import date

from .banco import consultar_varios, num
from .config import CFOPS, FILIAIS

_FILTRO = f"""
    nf.CFOP IN ({",".join("'" + c + "'" for c in CFOPS)})
    AND nf.Data_Emissao >= ? AND nf.Data_Emissao < ?
    AND EXISTS (SELECT 1 FROM Fiscal_NFe e WHERE e.Codigo_Fiscal_NF = nf.Codigo AND e.Situacao = 'AUTORIZADA')
"""

SQL_NOTAS = f"""
SELECT nf.Codigo, nf.Data_Emissao, nf.CPF_CGC, nf.Nome, nf.CFOP, nf.Total_NF,
       (SELECT MAX(e.NF) FROM Fiscal_NFe e WHERE e.Codigo_Fiscal_NF = nf.Codigo AND e.Situacao = 'AUTORIZADA') AS Numero
FROM Fiscal_NF nf
WHERE {_FILTRO}
"""

SQL_ITENS = f"""
SELECT i.NF, i.Produto, MAX(i.Descricao) AS Descricao, MAX(i.Unidade) AS Unidade,
       MAX(g.Descricao) AS Grupo, SUM(i.Quantidade) AS Qtde, SUM(i.Total) AS Valor
FROM Fiscal_NF nf
JOIN Fiscal_NF_Produto i ON i.NF = nf.Codigo
LEFT JOIN Produto p ON p.Codigo = i.Produto
LEFT JOIN Grupo_Produto g ON g.Codigo = p.Grupo
WHERE {_FILTRO}
GROUP BY i.NF, i.Produto
"""


def _periodo(ano, mes):
    inicio = date(ano, mes, 1)
    fim = date(ano + 1, 1, 1) if mes == 12 else date(ano, mes + 1, 1)
    return inicio.isoformat(), fim.isoformat()


def destino(cnpj, nome):
    return FILIAIS.get(re.sub(r"\D", "", cnpj or "")) or re.sub(r"\s+", " ", nome or "").strip() or "Sem destinatário"


def transferencias(u, ano, mes):
    """Notas e itens transferidos pela loja u no mês, já no formato do navegador."""
    params = _periodo(ano, mes)
    timeout = u.get("timeout", 30)
    r = consultar_varios({
        "notas": (u, SQL_NOTAS, params, timeout),
        "itens": (u, SQL_ITENS, params, timeout),
    })
    notas = [{
        "id": n["Codigo"],
        "nf": str(n["Numero"] or ""),
        "data": n["Data_Emissao"].date().isoformat() if n["Data_Emissao"] else "",
        "destino": destino(n["CPF_CGC"], n["Nome"]),
        "cfop": n["CFOP"],
        "valor": round(num(n["Total_NF"]), 2),
    } for n in r["notas"]]
    itens = [{
        "nota": i["NF"],
        "codigo": i["Produto"],
        "descricao": (i["Descricao"] or "").strip(),
        "unidade": (i["Unidade"] or "").strip().upper(),
        "grupo": (i["Grupo"] or "SEM GRUPO").strip().upper(),
        "qtde": round(num(i["Qtde"]), 3),
        "valor": round(num(i["Valor"]), 2),
    } for i in r["itens"]]
    return {"loja": u["slug"], "nome": u["nome"], "notas": notas, "itens": itens}


# ------------------------------------------------------------------
# Entradas: notas de transferência recebidas pela loja (Entrada_Produto)
# ------------------------------------------------------------------
# Transferência recebida = nota de entrada cuja NF-e foi emitida por um CNPJ da empresa
# (a raiz do CNPJ, 8 primeiros dígitos, vem das filiais em unidades.json). Data = Data_Entrada.
_RAIZES = sorted({c[:8] for c in FILIAIS})

_FILTRO_ENTRADA = f"""
    e.Data_Entrada >= ? AND e.Data_Entrada < ?
    AND SUBSTRING(e.Chave_NFE, 7, 8) IN ({",".join("'" + r + "'" for r in _RAIZES)})
"""

SQL_ENTRADAS_NOTAS = f"""
SELECT e.Chave, e.Nota_Fiscal, e.Data_Entrada, e.Data_Emissao, SUBSTRING(e.Chave_NFE, 7, 14) AS CNPJ,
       e.Nome_Fornecedor, e.CFOP_Nota_Entrada, e.Valor_Nota
FROM Entrada_Produto e
WHERE {_FILTRO_ENTRADA}
"""

# a unidade do item é um código numérico: a sigla vem do cadastro do produto
SQL_ENTRADAS_ITENS = f"""
SELECT i.Chave AS NF, i.Codigo_Produto AS Produto, MAX(p.Nome) AS Descricao, MAX(p.Unidade) AS Unidade,
       MAX(g.Descricao) AS Grupo, SUM(i.Quantidade) AS Qtde, SUM(i.Valor_Total) AS Valor
FROM Entrada_Produto e
JOIN Entrada_Produto_Itens i ON i.Chave = e.Chave
LEFT JOIN Produto p ON p.Codigo = i.Codigo_Produto
LEFT JOIN Grupo_Produto g ON g.Codigo = p.Grupo
WHERE {_FILTRO_ENTRADA}
GROUP BY i.Chave, i.Codigo_Produto
"""


def _cfop(c):
    c = re.sub(r"\D", "", str(c or ""))
    return f"{c[0]}.{c[1:]}" if len(c) == 4 else c


def _dia(d):
    return d.date().isoformat() if d else ""


def entradas(u, ano, mes):
    """Notas de transferência recebidas pela loja u no mês (data de entrada), no formato do navegador."""
    params = _periodo(ano, mes)
    timeout = u.get("timeout", 30)
    r = consultar_varios({
        "notas": (u, SQL_ENTRADAS_NOTAS, params, timeout),
        "itens": (u, SQL_ENTRADAS_ITENS, params, timeout),
    })
    notas = [{
        "id": n["Chave"],
        "nf": (n["Nota_Fiscal"] or "").strip().lstrip("0"),
        "data": _dia(n["Data_Entrada"]),
        "emissao": _dia(n["Data_Emissao"]),
        "origem": destino(n["CNPJ"], n["Nome_Fornecedor"]),
        "cfop": _cfop(n["CFOP_Nota_Entrada"]),
        "valor": round(num(n["Valor_Nota"]), 2),
    } for n in r["notas"]]
    itens = [{
        "nota": i["NF"],
        "codigo": i["Produto"],
        "descricao": (i["Descricao"] or "").strip(),
        "unidade": (i["Unidade"] or "").strip().upper(),
        "grupo": (i["Grupo"] or "SEM GRUPO").strip().upper(),
        "qtde": round(num(i["Qtde"]), 3),
        "valor": round(num(i["Valor"]), 2),
    } for i in r["itens"]]
    return {"loja": u["slug"], "nome": u["nome"], "notas": notas, "itens": itens}
