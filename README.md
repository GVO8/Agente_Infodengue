# 🦟 Analista InfoDengue — agente ReAct com LangChain

Aplicação que recebe perguntas em linguagem natural sobre **dengue, chikungunya e zika** em
municípios brasileiros, transforma cada pergunta em consultas à
[API do InfoDengue](https://info.dengue.mat.br/services/api) e devolve:

1. uma **resposta em texto** à pergunta, baseada apenas nos números retornados pela API;
2. uma **tabela padronizada** com todos os registros consultados (sempre as mesmas 25 colunas,
   na mesma ordem), com gráfico da série e download em CSV.

Trabalho do **TP3** — integração de ferramentas, agentes ReAct e memória conversacional com LLMs.

---

## 1. Problema

O InfoDengue (Fiocruz/FGV) publica toda semana, para cada município do Brasil, casos notificados,
casos estimados (nowcasting), incidência, número de reprodução (Rt), nível de alerta e dados de
clima. Os dados são abertos, mas **consultá-los exige conhecimento técnico**:

- a API identifica o município pelo **geocódigo IBGE de 7 dígitos**, não pelo nome;
- o período é informado em **semanas epidemiológicas** (domingo a sábado, com regra própria para a
  semana 1), e não em datas ou meses;
- a resposta é um JSON com nomes de campos pouco intuitivos (`p_inc100k`, `casos_est`, `p_rt1`,
  `nivel`...), números como texto, datas em milissegundos e ordem decrescente;
- comparar municípios ou doenças exige várias chamadas e consolidação manual.

**Objetivo:** permitir que qualquer pessoa pergunte, por exemplo, *"Como está a dengue em Niterói
nas últimas 8 semanas?"* e receba a resposta com os dados que a sustentam.

**Público-alvo:** gestores e técnicos de vigilância em saúde de municípios pequenos, jornalistas de
dados, professores e estudantes, e cidadãos curiosos que não programam.

**Funcionalidades:**

| Funcionalidade | Como |
| --- | --- |
| Entender perguntas em português (município, doença, período) | LLM + prompt de sistema |
| Resolver nome de município → geocódigo, inclusive sem acento e com desambiguação por UF | tool `buscar_municipio` (API IBGE) |
| Converter datas/meses/anos em semanas epidemiológicas | tool `calcular_semana_epidemiologica` |
| Consultar o InfoDengue e calcular totais, pico, tendência e níveis de alerta | tool `consultar_infodengue` |
| Comparar municípios e doenças | várias chamadas da tool no mesmo raciocínio |
| Perguntas de acompanhamento ("e em Contagem?") | memória conversacional por conversa |
| Tabela padronizada + gráfico + CSV | interface Streamlit (e CLI) |

## 2. Solução e arquitetura

```
TP3_Agente_InfoDengue/
├── app.py                     # interface Streamlit
├── cli.py                     # interface de linha de comando
├── avaliar_casos_de_uso.py    # roda os casos de uso e gera relatório em Markdown
├── infodengue_agent/
│   ├── config.py              # Qwen 3.5 via Ollama (ChatOllama) + verificação do servidor
│   ├── agent.py               # agente ReAct (create_agent) + memória (InMemorySaver)
│   ├── tools.py               # as 3 ferramentas do agente
│   ├── infodengue.py          # cliente da API + padronização da tabela + resumo para o LLM
│   ├── ibge.py                # busca de geocódigo na API de Localidades do IBGE (com cache)
│   └── epiweeks.py            # calendário de semanas epidemiológicas
├── resultados_casos_de_uso.md # relatório da execução real dos casos de uso com o Qwen 3.5
└── tests/                     # 38 testes automatizados (sem rede e sem Ollama)
```

### Framework e LLM

- **LangChain 1.x** (`langchain.agents.create_agent`) sobre **LangGraph**.
- LLM: **Qwen 3.5** (Alibaba, pesos abertos), executado **localmente pelo Ollama** e integrado ao
  LangChain pelo `ChatOllama` (pacote `langchain-ollama`). É o único LLM da aplicação; não há chave
  de API. Temperatura 0 para decisões estáveis e janela de contexto de 16 mil tokens.
- O tamanho do modelo é escolhido no `.env` (`QWEN_MODELO`) ou na barra lateral:

  | Tag no Ollama | Download | Quando usar |
  | --- | --- | --- |
  | `qwen3.5:4b` (padrão) | 3,3 GB | roda em notebook sem GPU (16 GB de RAM); é o modelo testado neste trabalho |
  | `qwen3.5:9b` | 6,6 GB | mais preciso na escolha de ferramentas; bem mais lento sem GPU |
  | `qwen3.5:27b` | 17 GB | mais preciso; pede GPU ou bastante RAM |
  | `qwen3.5:35b-a3b` | 22 GB | MoE com 3B parâmetros ativos: preciso e relativamente rápido |

- **Modo raciocínio (thinking)** opcional (`QWEN_RACIOCINIO=true` ou o botão na barra lateral): o
  Qwen 3.5 raciocina antes de agir e esse raciocínio aparece como "Pensamento" no rastro ReAct.

### Por que o Qwen 3.5

O enunciado cita Gemini e GPT-4 como exemplos de LLM apropriado; a escolha aqui foi o Qwen 3.5 por
cinco motivos:

1. **Suporte nativo a ferramentas.** O Qwen 3.5 foi treinado para *tool calling* (aparece com a
   capacidade `tools` na biblioteca do Ollama), que é exatamente o que o laço ReAct do
   `create_agent` exige: o modelo decide qual ferramenta chamar e com quais argumentos, em formato
   estruturado, sem depender de *parsing* frágil de texto.
2. **Raciocínio explícito.** O modo *thinking* do Qwen 3.5 expõe o "Pensamento" do ciclo ReAct de forma
   nativa, separado da resposta final, o que deixa o rastro do agente mais transparente para o usuário
   e para a avaliação do trabalho.
3. **Sem custo e sem chave de API.** Roda na própria máquina: não há cobrança por token, cota diária
   nem risco de vazar chave no repositório. Quem for executar o projeto não precisa criar conta em
   nenhum provedor.
4. **Privacidade e soberania dos dados.** As perguntas do usuário não saem do computador; só as
   consultas às APIs públicas do InfoDengue e do IBGE usam a internet. Isso é relevante para o público
   de vigilância em saúde, que muitas vezes não pode enviar informações para serviços externos.
5. **Pesos abertos, suporte multilíngue (inclusive português) e vários tamanhos.** O mesmo código roda de um
   notebook (4B/9B) a um servidor com GPU (27B/35B), trocando só a tag do modelo, e o resultado é
   reproduzível porque a versão do modelo não muda sem aviso como numa API fechada.

**Contrapartidas assumidas:** um modelo local é mais lento que uma API em nuvem, principalmente sem
GPU, e modelos menores erram mais na escolha de argumentos. A arquitetura compensa isso: os cálculos
(totais, pico, tendência, semanas epidemiológicas) ficam nas ferramentas em Python, e não no modelo;
as ferramentas validam os parâmetros e devolvem erros claros para o agente se corrigir; e o prompt
proíbe inventar números.

### Ferramentas (tools)

| Nome | Descrição (resumida) | Função |
| --- | --- | --- |
| `buscar_municipio(nome, uf?)` | Encontra o geocódigo IBGE de um município pelo nome | Baixa uma vez a lista oficial de 5.571 municípios do IBGE (cache em `data/`), busca sem acentos: nome exato → começa com → contém. Retorna vários candidatos quando o nome é ambíguo. |
| `calcular_semana_epidemiologica(data_inicio?, data_fim?)` | Converte datas em SE no formato AAAASS e informa a SE atual | Implementa a regra do calendário epidemiológico (SE 1 = semana de domingo a sábado que contém 4 de janeiro). |
| `consultar_infodengue(geocodigo, doenca, se_inicial?, se_final?, ultimas_semanas?)` | Consulta casos, estimativas, incidência, Rt, alerta e clima de um município | Valida parâmetros, chama `/api/alertcity` com novas tentativas em falha de rede, padroniza os registros e devolve **(a)** um resumo com totais/pico/tendência para o LLM e **(b)** a tabela completa como *artifact*, que vai direto para a interface sem ocupar o contexto do LLM. |

As tools nunca lançam exceção para o agente: erros viram uma observação `ERRO: ...`, que o agente lê
para se corrigir (por exemplo, perguntar a UF ou explicar que influenza não está no InfoDengue).

### ReAct (raciocinar → agir → observar)

`create_agent` monta o laço ReAct como um grafo: o nó do **modelo** raciocina e decide a próxima
**ação** (uma chamada de ferramenta); o nó de **ferramentas** executa e devolve a **observação**
(`ToolMessage`); o laço se repete até o modelo responder sem chamar ferramentas. O prompt de
sistema pede um "Pensamento:" curto antes de cada ação. Na interface, o expansor
**"Raciocínio do agente (ReAct)"** mostra cada pensamento, ação (ferramenta + argumentos) e observação.

Exemplo ilustrativo de rastro para *"Compare a dengue em Campinas e Ribeirão Preto em março de 2024"*
(os geocódigos e as SE são os reais; a redação dos pensamentos varia conforme o LLM):

```
💭 Pensamento: preciso dos geocódigos e das semanas de março de 2024.
🛠️ Ação: buscar_municipio({"nome": "Campinas", "uf": "SP"})
👀 Observação: Campinas/SP: geocódigo 3509502
🛠️ Ação: buscar_municipio({"nome": "Ribeirão Preto", "uf": "SP"})
🛠️ Ação: calcular_semana_epidemiologica({"data_inicio": "2024-03-01", "data_fim": "2024-03-31"})
👀 Observação: ... SE 202409 ... SE 202414
🛠️ Ação: consultar_infodengue({"geocodigo": 3509502, "doenca": "dengue", "se_inicial": 202409, "se_final": 202414})
🛠️ Ação: consultar_infodengue({"geocodigo": 3543402, ...})
✅ Resposta final comparando incidências + tabela com as 12 semanas (6 de cada município)
```

Com o modo *thinking* ligado, o raciocínio interno do Qwen 3.5 entra no rastro como "Pensamento".

O prompt de sistema é **dinâmico** (middleware `@dynamic_prompt`): a cada chamada ele injeta a data
de hoje e a SE atual, para o agente entender "últimas semanas", "este ano" etc.

### Memória conversacional

O checkpointer `InMemorySaver` do LangGraph guarda o histórico completo de mensagens (perguntas,
chamadas de ferramenta, observações e respostas) de cada conversa, identificada por `thread_id`.
A cada pergunta o agente recebe esse histórico, então entende acompanhamentos como *"E em Contagem,
no mesmo período?"* ou *"E de dengue?"*. Na interface, cada aba do navegador tem a própria conversa;
o botão **Nova conversa** (ou `/nova` no CLI) começa do zero.

### Tabela padronizada

Toda consulta produz as mesmas colunas, nesta ordem (definidas em `infodengue.COLUNAS_PADRAO`):

`Município · UF · Geocódigo IBGE · Doença · SE (AAAASS) · Início da semana · Fim da semana ·
Casos notificados · Casos estimados · Casos estimados (mín.) · Casos estimados (máx.) ·
Incidência por 100 mil hab. · Rt · Prob. Rt > 1 · Nível de alerta · Cor do alerta · População ·
Temp. mín./média/máx. (°C) · Umidade mín./média/máx. (%) · Clima receptivo · Transmissão sustentada`

Quando a pergunta envolve vários municípios ou doenças, as tabelas são empilhadas numa só, em ordem
cronológica dentro de cada consulta. Números que a API manda como texto são convertidos, datas em
milissegundos viram AAAA-MM-DD e o nível 1–4 ganha a cor correspondente.

## 3. Como executar

Pré-requisitos: Python 3.11+, o [Ollama](https://ollama.com/download) instalado e cerca de 4 GB de
disco para o modelo padrão. As APIs do InfoDengue e do IBGE são abertas e não pedem chave.

```bash
# 1. Baixe o Qwen 3.5 no Ollama (uma vez só; deixe o Ollama aberto ao usar o app)
ollama pull qwen3.5:4b          # ou qwen3.5:9b para mais precisão, se a máquina aguentar

# 2. Prepare o projeto
git clone <url-do-repositorio>
cd TP3_Agente_InfoDengue
python -m venv .venv
# Windows: .venv\Scripts\activate    |    Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # Windows: copy .env.example .env   (opcional: muda tamanho/thinking)
```

**Interface web (Streamlit):**

```bash
streamlit run app.py
```

Abra <http://localhost:8501>, escreva a pergunta ou clique num dos exemplos da barra lateral. O
tamanho do Qwen 3.5 e o modo raciocínio podem ser trocados na barra lateral. Se o Ollama estiver
fechado ou o modelo não tiver sido baixado, a interface mostra o comando exato para resolver.

**Linha de comando:**

```bash
python cli.py --mostrar-raciocinio
python cli.py --modelo qwen3.5:9b --raciocinio --mostrar-raciocinio
# comandos: /nova (nova conversa), /csv arquivo.csv (salva a última tabela), /sair
```

**Testes automatizados** (não usam rede nem Ollama; o LLM é simulado):

```bash
pytest
```

**Casos de uso com o Qwen 3.5 real** (gera `resultados_casos_de_uso.md`):

```bash
python avaliar_casos_de_uso.py
```

## 4. Casos de uso e testes

### Casos de uso definidos

| ID | Pergunta | O que valida | Comportamento esperado |
| --- | --- | --- | --- |
| CU1 | Como está a dengue no Rio de Janeiro nas últimas 4 semanas? | período relativo, situação atual | `buscar_municipio` → `consultar_infodengue(ultimas_semanas=4)`; resposta com casos, Rt, tendência e cor do alerta; tabela com 4 linhas |
| CU2 | Quantos casos de chikungunya Belo Horizonte teve em 2024? Qual foi a pior semana? | ano inteiro, agregação, pico | período SE 202401–202452; total e semana de pico vindos do resumo da tool; tabela com 52 linhas |
| CU3 | E em Contagem, no mesmo período? | **memória** | mantém doença e período do CU2 sem o usuário repetir |
| CU4 | E de dengue, em Contagem? | **memória** + troca de parâmetro | mantém município e período, troca só a doença |
| CU5 | Compare a incidência de dengue em Campinas e Ribeirão Preto em março de 2024. | conversão de datas, múltiplas ações, comparação | 2 buscas + conversão de datas + 2 consultas; tabela consolidada dos dois municípios |
| CU6 | Como está a zika em Bom Jesus? | ambiguidade | encontra 5 "Bom Jesus" (PB, PI, RN, RS, SC) e **pergunta a UF** em vez de chutar |
| CU7 | E a situação da influenza em Curitiba? | fora do escopo, tratamento de erro | explica que o InfoDengue cobre apenas dengue, chikungunya e zika |

### Resultados observados

**Ferramentas contra as APIs reais** (executadas em 04/12/2026):

- `buscar_municipio("bom jesus")` → 5 candidatos (PB, PI, RN, RS, SC), exatamente o caso que leva o
  agente a perguntar a UF (CU6); `buscar_municipio("sao paulo", "sp")` → 3550308, sem acento.
- `calcular_semana_epidemiologica("2024-03-01", "31/03/2024")` → SE 202409 a SE 202414, aceitando os
  dois formatos de data.
- `consultar_infodengue(3106200, "chikungunya", 202401, 202452)` (CU2) → 52 semanas,
  **15.929 casos notificados** em Belo Horizonte em 2024, pico na **SE 202408 (1.048 casos,
  43,8/100 mil hab.)**.
- `consultar_infodengue(3304557, "dengue", ultimas_semanas=4)` (CU1) → SE 202644 a 202647, com
  tendência, Rt e cor do alerta de cada semana; a SE corrente (202648) ainda não estava publicada, por
  isso a tool busca algumas semanas a mais e fica com as 4 mais recentes que existem.
- `consultar_infodengue(..., doenca="influenza")` (CU7) → `ERRO: Doença 'influenza' não suportada...`,
  sem quebrar o agente.

**Testes automatizados** (`pytest`, 38 testes, todos passando): calendário epidemiológico (viradas
de ano, ano com 53 semanas, conferido contra a data de início que a própria API devolve),
padronização da tabela a partir de uma resposta real gravada, montagem dos parâmetros da API,
tratamento de erros da API, busca de municípios sem acento e ambígua, **laço ReAct completo com um
LLM roteirizado** (pensamento → ação → observação → tabela → resposta), **memória** (a 2ª pergunta
enxerga a 1ª; conversas diferentes não se misturam), configuração do Qwen 3.5 (Ollama fora do ar,
modelo não baixado, modelo que não é Qwen 3.5, extração do *thinking*) e renderização da tabela na
interface Streamlit.

**Agente com o Qwen 3.5 real** (`qwen3.5:4b`, thinking desligado, notebook Intel Core i5-1335U
com 16 GB de RAM e sem GPU, 04/12/2026). O relatório completo, com as ações, as respostas e as tabelas,
está em [`resultados_casos_de_uso.md`](resultados_casos_de_uso.md). Todos os números citados nas
respostas foram conferidos contra a API.

| ID | Ações do agente | Tempo | Resultado |
| --- | --- | --- | --- |
| CU1 | `buscar_municipio` → `consultar_infodengue(ultimas_semanas=4)` | 113 s | ✅ SE 202644–202647 (01/11 a 28/11/2026): 919 notificados, 1.102 estimados, pico na SE 202645 (420, alerta laranja), última semana verde com Rt 0,333 |
| CU2 | `buscar_municipio` → `consultar_infodengue(202401–202452)` | 156 s | ✅ 15.929 casos de chikungunya em BH; pior semana SE 202408 (18 a 24/02/2024, 1.048 casos); alerta máximo laranja entre as SE 202404 e 202410 |
| CU3 | `buscar_municipio` → `consultar_infodengue` (erro de argumento) → `consultar_infodengue` corrigido | 183 s | ✅ **Memória:** manteve chikungunya e 2024 sem o usuário repetir; 4.885 casos em Contagem, pico na SE 202411 (380) |
| CU4 | `consultar_infodengue` (erro de argumento) → `consultar_infodengue` corrigido | 198 s | ✅ **Memória:** reaproveitou o geocódigo de Contagem e o período, trocou só a doença; 101.743 casos de dengue, pico na SE 202410 (9.885), alerta vermelho entre as SE 202402 e 202422 |
| CU5 | 2× `buscar_municipio` → `calcular_semana_epidemiologica` → 2× `consultar_infodengue` | 164 s | ✅ Campinas 48.639 × Ribeirão Preto 16.818 casos (2,9×), incidência acumulada 4.156,3 × 2.393,2 por 100 mil, as duas cidades em alerta vermelho nas 6 semanas; tabela consolidada com 12 linhas |
| CU6 | `buscar_municipio("Bom Jesus")` | 52 s | ✅ Não consultou: listou as 5 opções (PB, PI, RN, RS, SC) e pediu a UF |
| CU7 | nenhuma | 37 s | ✅ Explicou que só há dados de dengue, chikungunya e zika e ofereceu consultar outra arbovirose |

**O ReAct se corrigindo sozinho:** no CU3 e no CU4 o Qwen 4B passou o geocódigo em notação
científica (`"3.118601e+06"`). A validação da ferramenta rejeitou o argumento, o agente leu o erro
como observação e repetiu a chamada com `3118601`, sem intervenção do usuário.

**Como os resultados foram melhorados (3 rodadas):** a primeira execução acertou todos os totais e
picos, que vêm prontos das ferramentas, mas errou o texto livre ao redor deles: disse que o pico de
fevereiro estava "na segunda metade do ano", chamou março de "primavera", encerrou o período em 31/03
em vez de 06/04 e, no CU6 e no CU7, respondeu com o rótulo "Pensamento:" sem listar as opções de
"Bom Jesus". As correções foram:

1. regras no prompt para não usar "Pensamento:" na resposta final e para não afirmar meses, estações ou
   intervalos que não estejam nos dados, além de um filtro que remove esse rótulo se ele aparecer;
2. o resumo da `consultar_infodengue` passou a trazer as datas já em DD/MM/AAAA, o início e o fim
   exatos do período, o nível de alerta da semana de pico e o maior nível do período com suas semanas;
3. a `buscar_municipio`, quando encontra mais de um município, passou a dizer na própria observação
   que o agente deve perguntar a UF, listando as opções.

A lição para modelos pequenos: **quanto mais pronta a informação chega na observação, menos o modelo
precisa deduzir, e menos ele erra.** Ainda restam imprecisões leves de redação. No CU1, por exemplo,
ele diz que o "último dia de notificação" foi 22/11, quando na verdade a última semana (iniciada em
22/11) teve 0 casos notificados e 109 estimados. Por isso a tabela padronizada e o rastro ReAct ficam
visíveis ao usuário.

## 5. Reflexão: agente × abordagem manual

**Sem o agente**, responder *"Compare a dengue em Campinas e Ribeirão Preto em março de 2024"* exige:
descobrir os geocódigos no site do IBGE; descobrir que março de 2024 vai da SE 9 à SE 14 (e por quê);
montar duas URLs com `geocode`, `disease`, `ew_start`, `ew_end`, `ey_start`, `ey_end`; baixar os JSON;
converter textos em números e milissegundos em datas; renomear campos como `p_inc100k`; inverter a
ordem; juntar as tabelas numa planilha; calcular totais e médias; e só então escrever a conclusão.
São de 15 a 30 minutos para quem já conhece a API, e uma barreira real para quem não programa. Uma
pergunta seguinte ("e em Sorocaba?") recomeça boa parte do trabalho.

**Com o agente**, a mesma pergunta levou menos de 3 minutos no Qwen 3.5 4B rodando num notebook sem
GPU (CU5), sem nenhum conhecimento da API por parte do usuário, e:

- o **raciocínio ReAct** decompõe a pergunta e encadeia as ferramentas na ordem certa, inclusive
  repetindo chamadas para comparações e corrigindo-se quando uma ferramenta devolve erro;
- as **ferramentas** garantem precisão: o LLM não "lembra" números, ele os busca na fonte oficial, e os
  cálculos (totais, pico, tendência) são feitos em Python, não pelo modelo;
- a **memória** torna a exploração natural: perguntas curtas de acompanhamento herdam o contexto;
- a **tabela padronizada** mantém a transparência: o usuário vê e baixa exatamente os registros que
  embasam a resposta, em formato estável para reuso em planilhas.

**Limites:** o LLM ainda pode interpretar mal um período ambíguo ("no verão") ou escolher um intervalo
diferente do pretendido — por isso a resposta cita as SE usadas e o rastro ReAct fica visível. Casos das
semanas recentes são estimativas que o InfoDengue revisa. A memória `InMemorySaver` vive enquanto o
processo roda. Com o Qwen 3.5 4B local, sem GPU, cada resposta levou de 37 s a pouco mais de
3 minutos; com GPU ou com um modelo maior (9B/27B), a velocidade e a precisão do texto melhoram. Para
produção, trocaria por um checkpointer persistente (SQLite/Postgres) e acrescentaria
resumo do histórico para conversas longas.

## 6. Fontes e uso de IA

- Dados: [InfoDengue](https://info.dengue.mat.br) — Fiocruz e FGV;
  [API de Localidades do IBGE](https://servicodados.ibge.gov.br/api/docs/localidades).
- Modelo: [Qwen 3.5 no Ollama](https://ollama.com/library/qwen3.5) (Alibaba / Qwen Team);
  [LangChain — ChatOllama](https://docs.langchain.com/oss/python/integrations/chat/ollama).
- Documentação: [LangChain — Agents](https://docs.langchain.com/oss/python/langchain/agents),
  [LangGraph — Persistence](https://docs.langchain.com/oss/python/langgraph/persistence),
  [Streamlit](https://docs.streamlit.io).
- **Uso de IA (citação obrigatória):** o código e este README foram desenvolvidos com o auxílio do
  **Claude Code (Anthropic, modelo Claude Opus 5.5)**, usado para propor a arquitetura, escrever os
  módulos, os testes e a documentação. Todas as saídas foram revisadas e conferidas por mim: os testes
  automatizados foram executados e as ferramentas foram validadas contra as APIs reais do InfoDengue e
  do IBGE.
