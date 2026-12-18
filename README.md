# Painel consultivo NCM/NBS × cClassTrib (CBS)

Para cada NCM ou NBS, o painel indica o cClassTrib e o tratamento da CBS (100% tributado, com redução ou alíquota zero), com base na calculadora oficial da Receita Federal (repositório público, licença MIT). Os vínculos dos anexos II, III, IX, X e XI da LC 214/2025 foram conferidos com o texto publicado pelo Senado Federal.

## Arquivos

- `app.py`: interface (Streamlit).
- `dados.py`: gera e atualiza `dados_painel.json`. Baixa a base oficial, aplica os ajustes dos anexos e verifica as fontes oficiais.
- `anexos_oficiais.json`: códigos NBS de cada item dos anexos II, III, IX, X e XI, mais o NCM da vinhaça (anexo IX, item 35), com a fonte de cada item.
- `fontes_oficiais.json`: endereços oficiais exibidos no painel e verificados pelo botão de atualização.
- `dados_painel.json`: base gerada (pode ser regenerada a qualquer momento).
- `requirements.txt` e `.streamlit/config.toml`: dependências e aparência.
- `.github/workflows/atualizar-base.yml`: atualização diária automática (opcional).

## Rodar no computador

```
pip install -r requirements.txt
python dados.py
streamlit run app.py
```

Na primeira vez, `python dados.py` baixa o repositório oficial da Receita e gera a base. Nas vezes seguintes, só refaz o que mudou.

## Atualizar a base oficial

- No painel: aba **Fontes e atualização**, botão **Atualizar base oficial e verificar fontes**. O botão baixa a base oficial mais recente, reaplica os ajustes dos anexos e registra a situação de cada endereço oficial.
- No terminal: `python dados.py`. Com `python dados.py --so-fontes`, apenas verifica os endereços oficiais.
- Automática: o workflow do GitHub roda todo dia às 07:00 (Brasília) e salva `dados_painel.json` no repositório quando a base muda.

## Ajustes dos anexos (NBS e NCM)

A base oficial da calculadora traz os vínculos dos anexos II, III, IX, X e XI deslocados em posição em vários itens. Por exemplo, o NBS 1.2301.91.00 (Serviços de enfermagem) aparecia no item de odontologia. O arquivo `anexos_oficiais.json` substitui esses vínculos pelos códigos publicados na LC 214/2025. Os ajustes são reaplicados a cada atualização. Se a Receita corrigir a base, o resultado continua igual ao da lei. Se a lei mudar, basta alterar o arquivo.

## Publicar no GitHub e no Streamlit

1. Crie um repositório e envie todos os arquivos desta pasta, inclusive a pasta `.github`.
2. No GitHub, em Settings > Actions > General > Workflow permissions, marque "Read and write permissions" para o workflow salvar a base.
3. No Streamlit Community Cloud (share.streamlit.io), crie o app apontando para o repositório, com o arquivo principal `app.py`.

## Limitações

- O painel ajuda na classificação, mas não substitui a consulta à legislação e às fontes oficiais antes de emitir a nota.
- A verificação das fontes compara o conteúdo de cada endereço. Uma página que mude de layout aparece como "alterada" e precisa ser conferida.
- Itens da lei sem código NBS (II/9, IX/34, X/49 a 54 e XI/1.4 a 1.12, vetados ou pendentes) não têm vínculo NBS.
