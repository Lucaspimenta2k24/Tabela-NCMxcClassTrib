# Painel NCM/NBS × cClassTrib (Streamlit)

Versão Streamlit do painel consultivo de classificação tributária da CBS (reforma tributária).
Mesma base e mesmas regras do painel publicado: consulta por NCM/NBS e por cClassTrib, tabela
com filtros, catálogo, data de referência e fontes oficiais.

## Como executar

```bash
pip install -r requirements.txt
streamlit run app.py
```

O navegador abre em http://localhost:8501.

## Atualização da base

A base vem da calculadora oficial da Receita Federal (repositório público no GitHub).
Há duas formas de atualizar:

- **Manual:** botão **Verificar atualização da base oficial**, na barra lateral.
- **Diária:** agende o comando abaixo (cron, Agendador de Tarefas do Windows ou GitHub Actions):

```bash
cd /caminho/para/painel_streamlit && python3 dados.py >> dados.log 2>&1
```

O `dados.py` só regenera o arquivo quando a base oficial muda. O app recarrega o
`dados_painel.json` sozinho, sem precisar reiniciar.

## Arquivos

- `app.py`: a interface (consulta, tabela, catálogo, fontes e atualização).
- `dados.py`: baixa a base oficial e gera o `dados_painel.json`.
- `dados_painel.json`: base já gerada (versão V0074, de 26/11/2026).
- `requirements.txt`: dependência (Streamlit 1.46 ou superior).
- `.streamlit/config.toml`: cor de destaque da marca. O visual (claro ou escuro) segue o tema do sistema operacional.

Se o `dados_painel.json` não existir, o app o gera na primeira execução (precisa de internet).

## Aviso

Painel consultivo, sem valor oficial. A classificação correta depende da operação, do regime
e da legislação vigente. Confirme na tabela oficial antes de emitir a nota.
