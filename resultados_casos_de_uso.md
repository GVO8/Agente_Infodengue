# Resultados dos casos de uso
Execução em 04/12/2026 15:04 com Qwen 3.5 via Ollama (`qwen3.5:4b`, thinking desligado).

## CU1 — Situação recente de um município
**Pergunta:** Como está a dengue no Rio de Janeiro nas últimas 4 semanas?

**Ações do agente (2, 112.8s):**

- `buscar_municipio({"nome": "Rio de Janeiro", "uf": "RJ"})`
- `consultar_infodengue({"geocodigo": 3304557, "doenca": "dengue", "ultimas_semanas": "4"})`

**Resposta:**

A dengue no Rio de Janeiro nas últimas 4 semanas (de 01/11 a 28/11/2026) apresenta uma tendência de queda nos casos, com o último dia de notificação registrado em 22/11.

**Resumo da situação:**
*   **Período:** SE 202644 (01/11 a 07/11) até SE 202647 (22/11 a 28/11).
*   **Casos notificados:** 919.
*   **Casos estimados:** 1.102.
*   **Média semanal de casos estimados:** 275,6.
*   **Pico da epidemia:** Ocorre na semana de 08/11 a 14/11 (SE 202645), com 420 casos estimados e nível de alerta Laranja (3).

**Evolução semanal:**
*   **SE 202644 (01/11 - 07/11):** 386 notificados, 402 estimados. Nível Verde.
*   **SE 202645 (08/11 - 14/11):** 398 notificados, 420 estimados. Nível Laranja (pico).
*   **SE 202646 (15/11 - 21/11):** 135 notificados, 171,5 estimados. Nível Laranja.
*   **SE 202647 (22/11 - 28/11):** 0 notificados, 109 estimados. Nível Verde.

A incidência acumulada no período foi de 16,6 por 100 mil habitantes. A última semana registrou o nível de alerta mais baixo (Verde), com uma taxa de reprodução efetiva (Rt) de 0,333, indicando queda significativa na transmissão da doença.

*Observação: Os casos estimados das semanas mais recentes são baseados em nowcasting e podem ser revisados.*

**Tabela padronizada:** 4 registros (primeiras linhas)

| Município      | UF   | Doença   |   SE (AAAASS) |   Casos notificados |   Casos estimados |   Incidência por 100 mil hab. | Cor do alerta   |
|:---------------|:-----|:---------|--------------:|--------------------:|------------------:|------------------------------:|:----------------|
| Rio de Janeiro | RJ   | dengue   |        202644 |                 386 |             402   |                          6.07 | Verde           |
| Rio de Janeiro | RJ   | dengue   |        202645 |                 398 |             420   |                          6.34 | Laranja         |
| Rio de Janeiro | RJ   | dengue   |        202646 |                 135 |             171.5 |                          2.59 | Laranja         |
| Rio de Janeiro | RJ   | dengue   |        202647 |                   0 |             109   |                          1.65 | Verde           |

## CU2 — Total anual com conversão de período
**Pergunta:** Quantos casos de chikungunya Belo Horizonte teve em 2024? Qual foi a pior semana?

**Ações do agente (2, 156.2s):**

- `buscar_municipio({"nome": "Belo Horizonte", "uf": "MG"})`
- `consultar_infodengue({"geocodigo": 3106200, "doenca": "chikungunya", "se_inicial": "202401", "se_final": "202452"})`

**Resposta:**

Belo Horizonte/MG registrou **15.929 casos** de chikungunya em 2024.

A pior semana foi a **SE 202408** (de 18/02/2024 a 24/02/2024), com **1.048 casos estimados**.

**Detalhes do período:**
*   **Total de casos notificados:** 15.929
*   **Pico da epidemia:** SE 202408 (1.048 casos)
*   **Nível de alerta mais alto:** Laranja (3), observado entre as semanas 202404 e 202410.

**Tabela padronizada:** 52 registros (primeiras linhas)

| Município      | UF   | Doença      |   SE (AAAASS) |   Casos notificados |   Casos estimados |   Incidência por 100 mil hab. | Cor do alerta   |
|:---------------|:-----|:------------|--------------:|--------------------:|------------------:|------------------------------:|:----------------|
| Belo Horizonte | MG   | chikungunya |        202401 |                 128 |               128 |                          5.35 | Amarelo         |
| Belo Horizonte | MG   | chikungunya |        202402 |                 244 |               244 |                         10.2  | Amarelo         |
| Belo Horizonte | MG   | chikungunya |        202403 |                 475 |               475 |                         19.85 | Amarelo         |
| Belo Horizonte | MG   | chikungunya |        202404 |                 672 |               672 |                         28.09 | Laranja         |
| Belo Horizonte | MG   | chikungunya |        202405 |                 733 |               733 |                         30.64 | Laranja         |
| Belo Horizonte | MG   | chikungunya |        202406 |                 821 |               821 |                         34.31 | Laranja         |

## CU3 — Acompanhamento usando a memória
**Pergunta:** E em Contagem, no mesmo período?

**Ações do agente (3, 183.3s):**

- `buscar_municipio({"nome": "Contagem", "uf": "MG"})`
- `consultar_infodengue({"geocodigo": "3.1186e+06", "doenca": "chikungunya", "se_inicial": "202401", "se_final": "202452"})`
- `consultar_infodengue({"geocodigo": 3118601, "doenca": "chikungunya", "se_inicial": "202401", "se_final": "202452"})`

**Resposta:**

Contagem/MG registrou **4.885 casos** de chikungunya em 2024.

A pior semana foi a **SE 202411** (de 10/03/2024 a 16/03/2024), com **380 casos estimados**.

**Detalhes do período:**
*   **Total de casos notificados:** 4.885
*   **Pico da epidemia:** SE 202411 (380 casos)
*   **Nível de alerta mais alto:** Laranja (3), observado entre as semanas 202405 e 202412.

**Tabela padronizada:** 52 registros (primeiras linhas)

| Município   | UF   | Doença      |   SE (AAAASS) |   Casos notificados |   Casos estimados |   Incidência por 100 mil hab. | Cor do alerta   |
|:------------|:-----|:------------|--------------:|--------------------:|------------------:|------------------------------:|:----------------|
| Contagem    | MG   | chikungunya |        202401 |                  20 |                20 |                          3.25 | Amarelo         |
| Contagem    | MG   | chikungunya |        202402 |                  24 |                24 |                          3.9  | Amarelo         |
| Contagem    | MG   | chikungunya |        202403 |                  37 |                37 |                          6.01 | Amarelo         |
| Contagem    | MG   | chikungunya |        202404 |                  79 |                79 |                         12.83 | Amarelo         |
| Contagem    | MG   | chikungunya |        202405 |                 145 |               145 |                         23.55 | Laranja         |
| Contagem    | MG   | chikungunya |        202406 |                 168 |               168 |                         27.29 | Laranja         |

## CU4 — Troca de doença mantendo o contexto
**Pergunta:** E de dengue, em Contagem?

**Ações do agente (2, 197.8s):**

- `consultar_infodengue({"geocodigo": "3.118601e+06", "doenca": "dengue", "se_inicial": "202401", "se_final": "202452"})`
- `consultar_infodengue({"geocodigo": 3118601, "doenca": "dengue", "se_inicial": "202401", "se_final": "202452"})`

**Resposta:**

Contagem/MG registrou **101.743 casos** de dengue em 2024.

A pior semana foi a **SE 202410** (de 03/03/2024 a 09/03/2024), com **9.885 casos estimados**.

**Detalhes do período:**
*   **Total de casos notificados:** 101.743
*   **Pico da epidemia:** SE 202410 (9.885 casos)
*   **Nível de alerta mais alto:** Vermelho (4), observado entre as semanas 202402 e 202422.

**Tabela padronizada:** 52 registros (primeiras linhas)

| Município   | UF   | Doença   |   SE (AAAASS) |   Casos notificados |   Casos estimados |   Incidência por 100 mil hab. | Cor do alerta   |
|:------------|:-----|:---------|--------------:|--------------------:|------------------:|------------------------------:|:----------------|
| Contagem    | MG   | dengue   |        202401 |                 682 |               682 |                        110.78 | Amarelo         |
| Contagem    | MG   | dengue   |        202402 |                 936 |               936 |                        152.04 | Vermelho        |
| Contagem    | MG   | dengue   |        202403 |                1504 |              1504 |                        244.31 | Vermelho        |
| Contagem    | MG   | dengue   |        202404 |                2729 |              2729 |                        443.29 | Vermelho        |
| Contagem    | MG   | dengue   |        202405 |                4958 |              4958 |                        805.37 | Vermelho        |
| Contagem    | MG   | dengue   |        202406 |                6411 |              6411 |                       1041.39 | Vermelho        |

## CU5 — Comparação entre municípios
**Pergunta:** Compare a incidência de dengue em Campinas e Ribeirão Preto em março de 2024.

**Ações do agente (5, 164.3s):**

- `buscar_municipio({"nome": "Campinas", "uf": "SP"})`
- `buscar_municipio({"nome": "Ribeirão Preto", "uf": "SP"})`
- `calcular_semana_epidemiologica({"data_inicio": "2024-03-01", "data_fim": "2024-03-31"})`
- `consultar_infodengue({"geocodigo": 3509502, "doenca": "dengue", "se_inicial": "202409", "se_final": "202414"})`
- `consultar_infodengue({"geocodigo": 3543402, "doenca": "dengue", "se_inicial": "202409", "se_final": "202414"})`

**Resposta:**

**Campinas/SP registrou quase três vezes mais casos de dengue que Ribeirão Preto/SP no período analisado.**

No período da semana epidemiológica 202409 (25/02/2024) à 202414 (06/04/2024), ambos os municípios apresentaram uma situação crítica, mantendo o **nível de alerta máximo (Vermelho)** durante todo o intervalo.

**Comparativo:**
*   **Campinas/SP:** Totalizou **48.639 casos notificados**, com uma média semanal de 8.106,5 casos. A incidência acumulada foi de 4.156,3 por 100 mil habitantes. O pico ocorreu na última semana (SE 202414) com 10.739 casos estimados e uma taxa de reprodução efetiva (Rt) de 1,235.
*   **Ribeirão Preto/SP:** Totalizou **16.818 casos notificados**, com uma média semanal de 2.803 casos. A incidência acumulada foi de 2.393,2 por 100 mil habitantes. O pico também ocorreu na última semana (SE 202414) com 3.152 casos estimados e uma Rt de 1,176.

**Detalhes da última semana (SE 202414 - 31/03 a 06/04):**
*   **Campinas:** 10.739 casos notificados (estimados), incidência de 917,67 por 100 mil hab., Rt=1,235.
*   **Ribeirão Preto:** 3.152 casos notificados (estimados), incidência de 448,53 por 100 mil hab., Rt=1,176.

Ambos os municípios apresentaram a mesma tendência de alerta vermelho constante durante o período, com picos coincidentes na semana final do intervalo analisado. As estimativas das semanas mais recentes são sujeitas a revisão (nowcasting).

**Tabela padronizada:** 12 registros (primeiras linhas)

| Município   | UF   | Doença   |   SE (AAAASS) |   Casos notificados |   Casos estimados |   Incidência por 100 mil hab. | Cor do alerta   |
|:------------|:-----|:---------|--------------:|--------------------:|------------------:|------------------------------:|:----------------|
| Campinas    | SP   | dengue   |        202409 |                5500 |              5500 |                        469.99 | Vermelho        |
| Campinas    | SP   | dengue   |        202410 |                6550 |              6550 |                        559.71 | Vermelho        |
| Campinas    | SP   | dengue   |        202411 |                8111 |              8111 |                        693.1  | Vermelho        |
| Campinas    | SP   | dengue   |        202412 |                9434 |              9434 |                        806.15 | Vermelho        |
| Campinas    | SP   | dengue   |        202413 |                8305 |              8305 |                        709.68 | Vermelho        |
| Campinas    | SP   | dengue   |        202414 |               10739 |             10739 |                        917.67 | Vermelho        |

## CU6 — Município ambíguo (deve pedir a UF)
**Pergunta:** Como está a zika em Bom Jesus?

**Ações do agente (1, 51.9s):**

- `buscar_municipio({"nome": "Bom Jesus"})`

**Resposta:**

Há vários municípios com o nome "Bom Jesus" no Brasil. Por favor, indique qual estado você está interessado:

*   Bom Jesus/PB (Paraíba)
*   Bom Jesus/PI (Piauí)
*   Bom Jesus/RN (Rio Grande do Norte)
*   Bom Jesus/RS (Rio Grande do Sul)
*   Bom Jesus/SC (Santa Catarina)

## CU7 — Fora do escopo da API
**Pergunta:** E a situação da influenza em Curitiba?

**Ações do agente (0, 37.3s):**

- (nenhuma ferramenta usada)

**Resposta:**

A situação atual de influenza não está disponível para consulta através deste sistema, pois o assistente possui acesso exclusivo aos dados das arboviroses (Dengue, Chikungunya e Zika) no Brasil. Para obter informações sobre a influenza, seria necessário utilizar outras fontes de dados epidemiológicos específicas para essa doença.

Gostaria de verificar os dados de alguma outra arbovirose em Curitiba ou em algum outro município?
