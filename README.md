# Relatório de transferências

Relatório de uma página com as **transferências entre filiais** (NF-e emitidas), com dados ao vivo do SQL Server (SISMOURA) de cada loja.

- **Porta:** 3008. Ela vem de `PORT` no `.env`.
- **Tecnologia:** Python 3.10 ou mais novo, Flask (Waitress no servidor) e `mssql-python` (já traz o driver).
- **Iniciar local:** `Abrir Relatorio.bat` ou `python app.py` → http://localhost:3008
- **Servidor:** `python app.py --producao` (aceita acesso da rede).

## Publicar no servidor (Windows)

1. Copie a pasta do projeto para o servidor.
2. Tenha o Python 3.10+ instalado.
3. Crie o `.env` a partir do `.env.example` (porta, lojas e logins do banco).
4. Clique duas vezes em `servidor\instalar.bat` e confirme o pedido de administrador.

Sobe sozinho ao ligar o computador (tarefa agendada "Relatorio de transferencias (3008)"), reinicia se cair,
e fica acessível em http://NOME-DO-SERVIDOR:3008. Log: `logs\servidor.log`.
O servidor precisa enxergar os bancos das lojas listadas em `LOJAS` (mesma rede do Relatório gerencial).
Para atualizar: copie os arquivos novos e rode o `instalar.bat` de novo.
Servidor com internet ruim: leve junto a pasta `servidor\pacotes` (pacotes prontos para Python 3.15, Windows 64 bits).
Com ela, o instalador não baixa nada. Para gerar de novo, num computador com internet:
`python -m pip download --only-binary :all: --python-version 3.15 --platform win_amd64 -r requirements.txt -d servidor/pacotes`
Para remover: `servidor\desinstalar.bat` (não apaga dados).

## O que a página mostra

- **Abas:** **Saídas** (NF-e emitidas pelas lojas) e **Entradas** (notas de transferência lançadas na entrada de cada loja).
  As duas têm o mesmo layout; nas entradas o Sankey vai de filial de origem → grupo → loja recebedora.
- **Filtros:** mês, ano, loja (emissora nas saídas, recebedora nas entradas) e grupo de produto.
- **Indicadores:** total transferido, notas emitidas, filiais de destino e produtos.
- **Sankey do fluxo:** loja emissora → grupo de produto (7 maiores + "Outros grupos") → filial de destino, com fitas em degradê
  (cor da origem → cor do destino) e brilho animado no sentido do fluxo. Cada loja tem a mesma cor como origem e como destino.
  Passar o mouse mostra valor e % do total; clicar numa loja, grupo ou filial aplica o filtro correspondente.
  Com "reduzir movimento" ligado no sistema, as animações são desligadas.
- **Produtos transferidos:** código, descrição (com o grupo), quantidade (com a unidade) e valor.
  O total mostra a quantidade somada por unidade (ex.: 1.234,5 KG + 320 UN) e o valor.
- **Notas emitidas:** número da NF, data de emissão, origem → destino (com CFOP) e valor.
- As duas tabelas têm busca, ordenação por coluna e botão **CSV** (abre direto no Excel).

O servidor só busca o mês. Loja, grupo e filial são filtrados no navegador, sem nova consulta.
O botão **Atualizar** ignora o cache (15 minutos) e consulta o banco de novo.

## Regras

| Item | Regra |
|---|---|
| Transferência | `Fiscal_NF` com CFOP 5.152, 5.409, 5.552 ou 5.557 e `Fiscal_NFe.Situacao = 'AUTORIZADA'` |
| Número da NF | `Fiscal_NFe.NF` |
| Data | `Fiscal_NF.Data_Emissao` |
| Valor da nota | `Fiscal_NF.Total_NF` (igual à soma dos itens) |
| Itens | `Fiscal_NF_Produto` (`NF` = `Fiscal_NF.Codigo`) |
| Grupo | `Grupo_Produto` do cadastro da loja emissora, juntado **pela descrição** entre lojas |
| Filial de destino | CNPJ do destinatário → nome em `filiais` de `config/unidades.json` |
| **Entradas:** transferência recebida | `Entrada_Produto` cuja `Chave_NFE` foi emitida por um CNPJ da empresa (raiz dos CNPJs em `filiais`) |
| Entradas: data / valor | `Entrada_Produto.Data_Entrada` / `Valor_Nota` |
| Entradas: itens | `Entrada_Produto_Itens` (`Quantidade`, `Valor_Total`); descrição, unidade e grupo do cadastro da loja recebedora |
| Entradas: filial de origem | CNPJ do emitente (posições 7–20 da chave) → nome em `filiais` |

Com um grupo escolhido, notas e totais mostram só o valor dos itens desse grupo.
Os nomes de grupo mudam um pouco entre lojas (ex.: "CARNES AUTO SERVIÇO" e "CARNES DE AUTO SERVIÇO") e aparecem separados no filtro.

O CD não emite NF de transferência no próprio banco, por isso fica fora de `LOJAS` (as transferências do CD
estão na planilha do Relatório gerencial). Para incluir uma nova filial de destino, acrescente o CNPJ em `filiais`.

## Onde fica cada coisa

```
app.py                  servidor web (rotas e cache por loja/mês)
painel/config.py        lê .env e config/unidades.json
painel/banco.py         consultas somente leitura (READ UNCOMMITTED, rollback no fim)
painel/relatorio.py     SQL das notas e itens de transferência (saídas e entradas)
config/unidades.json    lojas emissoras, CFOPs e nomes das filiais pelo CNPJ. Sem senhas
web/                    página, CSS e JS. É a única pasta entregue ao navegador
```

## Segurança

- As senhas ficam só no `.env` (fora do git e do navegador). Copie `.env.example` para `.env` e preencha.
- Só são servidas a página e `web/assets`; `.env`, `config/` e o código respondem 404.
- Não tem login: mantenha o acesso restrito à rede interna.
