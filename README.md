# Wumpus World Lab

**Disciplina:** Introdução à Inteligência Artificial  
**Semestre:** 2026.2  
**Professor:** Andre Luis Fonseca Faustino 
**Turma:** T01

---

## Integrantes do Grupo
* Lucas Emanuel da Paz Ribeiro (20250051945)
* Erick Alberth da Silva Santos (20250044619)
* Pedro Vitor de Oliveira Moura (20230036093)
* Mateus Sousa da Silva (20220046908)
* Thallys Augusto Torres de Souza (20240011552)

## Descrição do Projeto
Este projeto implementa o **Mundo de Wumpus**, um clássico da IA em que um agente explora uma caverna em grade às cegas, sem saber onde estão os poços nem o Wumpus. O objetivo é pegar o ouro e voltar à saída com vida, usando apenas as percepções locais (brisa perto de poços, fedor perto do Wumpus, brilho do ouro e grito quando o Wumpus é atingido pela flecha).

O foco do trabalho é **comparar formas de raciocinar sob incerteza**. O mesmo mundo pode ser explorado por:

* **Agentes lógicos**, que mantêm uma base de conhecimento em lógica proposicional e só se movem para células provadamente seguras. Os motores de inferência disponíveis são Forward Chaining, Resolução por refutação e DPLL.
* **Agentes probabilísticos**, que estimam a probabilidade de poço em cada célula e escolhem o caminho de menor risco. Os motores são Inferência por enumeração e Eliminação de variáveis.
* **Você mesmo**, controlando o agente pelo teclado, apenas pra brincar um pouco.

Tudo é configurável e executado por uma interface de terminal construída com [Textual](https://textual.textualize.io), e os resultados podem ser comparados com gráficos e estatísticas.

**Tecnologias:** Python · Textual · sympy · pytest  

---

## ✨ Funcionalidades

| Área | Funcionalidade | Status |
|------|----------------|:------:|
| **Mundo** | Tamanho da grade configurável pela interface | [x] |
| | Geração aleatória ou por *seed*, com *seed* sempre exibida e reutilizável | [x] |
| | Quantidade de poços fixa ou proporcional ao tamanho da grade | [x] |
| | **Wumpus móvel**, que se desloca pela caverna ao longo da expedição | [x] |
| | **Flecha única** para o agente | [x] |
| **Agentes lógicos** | Base de conhecimento com `TELL` / `ASK` | [x] |
| | Motores: DPLL, Resolução (CNF) e Encadeamento para frente, selecionáveis pela interface | [x] |
| **Agentes probabilísticos** | Motores: Enumeração e Eliminação de variáveis, selecionáveis pela interface | [x] |
| | **Heatmap em tempo real**, embutido na própria grade (apenas no modelo probabilístico) | [x] |
| **Interface** | Escolha do atuador (você ou um agente) | [x] |
| | Avanço da simulação por tecla, com percepções e ações exibidas em log lateral a cada passo | [x] |
| | Tela de benchmark: mesma configuração e mesmas seeds para todos os agentes | [x] |
| | Métricas comparáveis: vitória, pontuação (média e desvio), mortes por poço e por Wumpus, tempo por decisão | [x] |
| | Limite de passos e de tempo por decisão, para nenhum motor travar o benchmark | [x] |
| | Gráficos comparativos e histórico de benchmarks salvos | [x] |
| **Opcional** | Modo "mundo claro" (o usuário vê o mundo todo, o agente continua às cegas) | [x] |


---

**Decisões de projeto:**

* `KnowledgeBase` é uma **classe abstrata** que define o contrato `tell()` / `ask()` / `reset()` e centraliza a memória compartilhada de percepções. Ela tem duas implementações concretas: `LogicalKB` e `ProbabilisticKB`.
* O motor de inferência é **injetado** na KB (padrão *Strategy*). Assim a interface troca o motor sem mexer no agente.
* O agente **nunca acessa o ambiente diretamente**. Ele só recebe percepções, então o modo "mundo claro" é só uma opção de visualização da GUI.
* A GUI não contém regras do jogo. Ela apenas lê o estado do ambiente e do agente.
* Como o **Wumpus se move**, o conhecimento sobre ele fica separado do conhecimento sobre os poços: as crenças sobre a posição do Wumpus são **revisadas a cada vez que ele se move** (descarte seletivo das evidências de fedor e ausência de Wumpus, reconstruindo a partir da percepção atual), enquanto os poços continuam estáticos. Isso vale tanto para a `LogicalKB` quanto para a `ProbabilisticKB`.
* **Agente probabilístico:** a cada passo faz `TELL` das percepções e calcula `P(poço)` de todas as células. Entre as células desconhecidas vizinhas das visitadas, ignora as com risco (poço ou Wumpus) acima do **limiar de risco** (padrão 35%, configurável na tela de configuração) e vai à de menor custo esperado, `passos + 1000 · risco`. Se nenhuma é aceitável, volta ao início e sai da caverna. Atira a flecha quando a probabilidade de o Wumpus estar na linha de tiro chega a 50%.
* **Heatmap:** mostra apenas o risco de **poço**, que é estável. O risco de Wumpus é tratado à parte, com a evidência mais recente apenas (uniforme sobre as posições compatíveis com os fedores desde o último movimento dele), e entra só na decisão do agente.

### Motores de inferência

| Tipo | Motor | Ideia | Observação |
|------|-------|-------|------------|
| Lógico | **DPLL** | Model checking com propagação de unidade, símbolo puro e *backtracking* | Completo |
| Lógico | **Resolução** | Prova por refutação sobre a Forma Normal Conjuntiva (CNF) | Completo, pode explodir em tamanho |
| Lógico | **Encadeamento para frente** | Regras de Horn aplicadas até o ponto fixo | Rápido, mas incompleto para o Wumpus |
| Probabilístico | **Enumeração** | Soma sobre todas as atribuições consistentes com a evidência | Custo exponencial |
| Probabilístico | **Eliminação de variáveis** | Fatores, produto, soma e normalização | Mais eficiente que a enumeração |

---

## 🎮 Regras do Mundo

* O mundo é uma grade de células. O agente começa na célula inicial (segura), voltado para uma direção.
* Células podem conter **poço**, **Wumpus** ou **ouro**. Os poços e o ouro são estáticos; **o Wumpus se move** pela caverna a cada *k* turnos (k configurável, podendo ser 1).
* O fedor reflete a posição do Wumpus **no momento da percepção**. Uma vez que ele se move, fedores antigos deixam de valer, e isso precisa ser levado em conta pelos dois tipos de agente.
* **Percepções:**

| Percepção | Quando ocorre |
|-----------|---------------|
| 💨 Brisa | Célula adjacente a um poço |
| 🦨 Fedor | Célula adjacente ao Wumpus vivo |
| ✨ Brilho | Célula com ouro |
| 😱 Grito | O Wumpus foi morto pela flecha |
| 🐾 Movimento | O Wumpus se moveu neste turno (sem revelar a nova posição) |

* **Ações:** andar para frente, girar à esquerda, girar à direita, pegar o ouro, atirar a flecha **(uma única, obrigatória no escopo)** e sair da caverna.
* **Pontuação (padrão AIMA):** +1000 por sair com o ouro, −1000 por morrer, −1 por ação e −10 por usar a flecha.

### Reprodutibilidade

Toda partida tem uma *seed*. Quando o usuário escolhe "aleatório", o sistema **sorteia a seed primeiro**, usa-a para gerar o mundo e a **exibe na tela**. Assim qualquer experimento pode ser refeito exatamente no mesmo mundo, e as mesmas seeds podem ser usadas para comparar agentes de forma justa.

---

## Guia de Instalação e Execução

### 1. Instalação das Dependências
Certifique-se de ter o **Python 3.14+** instalado. Clone o repositório e instale as bibliotecas listadas no `requirements.txt`:

```bash
# Clone o repositório
git clone https://github.com/Luccas-Ribeiro/wumpus-world-project.git

# Entre na pasta do projeto
cd wumpus-world-project

# Crie e ative o ambiente virtual
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Instale as dependências
pip install -r requirements.txt
````

### 2. Como Executar

Execute o comando abaixo no terminal para iniciar o programa:

```bash
python3 main.py
```

### 3. Executar os Testes

```bash
pytest
```

---

A interface abre na **Tela Inicial** com duas opções: **Iniciar** (leva à **Configuração** → **Jogo** → **Resultado**) e **Benchmarks** (leva ao **Menu de Benchmarks**, com **Benchmark Geral**, **Embate (1v1)** e **Histórico** de benchmarks salvos). Pressione **Q** para sair.

## 📁 Estrutura dos Arquivos

```
.
├── main.py                        # Ponto de entrada (abre a interface)
├── requirements.txt
├── README.md
├── src/
│   ├── core/                      # O mundo e suas regras
│   │   ├── models.py              # Percept, Action, Direction, Position
│   │   ├── config.py              # WorldConfig (tamanho, poços, seed...)
│   │   ├── generator.py           # Geração do layout (poços, Wumpus, ouro) a partir da seed
│   │   ├── percepts.py            # Cálculo das percepções locais (função pura)
│   │   ├── environment.py         # Estado do jogo: ações, movimento, flecha e pontuação
│   │   └── records.py             # Registro e recarga de partidas (JSON)
│   ├── kb/                        # Bases de conhecimento
│   │   ├── kb_base.py             # KnowledgeBase abstrata (TELL / ASK)
│   │   ├── logical_kb.py
│   │   └── probabilistic_kb.py
│   ├── inference/                 # Motores de inferência
│   │   ├── base.py                # Interfaces dos motores
│   │   ├── logical/
│   │   │   ├── cnf.py
│   │   │   ├── common.py
│   │   │   ├── dpll.py
│   │   │   ├── resolution.py
│   │   │   └── forward_chaining.py
│   │   └── probabilistic/
│   │       ├── __init__.py        # Registro id → classe dos motores
│   │       ├── problem.py         # Evidências e fronteira extraídas da ProbabilisticKB
│   │       ├── enumeration.py
│   │       ├── variable_elimination.py
│   │       └── wumpus.py          # Risco de Wumpus (evidência mais recente)
│   ├── agents/                    # Quem joga
│   │   ├── agent_base.py
│   │   ├── random_agent.py        # Baseline para comparação
│   │   ├── logical_agent.py
│   │   └── probabilistic_agent.py
│   ├── simulation/                # Benchmark: execução em lote (sem interface)
│   │   ├── benchmark_config.py    # BenchmarkConfig (contrato entre GUI e simulation)
│   │   ├── agents.py              # Agentes que o benchmark sabe criar (registrar os novos aqui)
│   │   ├── seeds.py               # Geração da lista de seeds compartilhada
│   │   ├── runner.py              # Executa episódios e reporta progresso
│   │   ├── metrics.py             # Métricas por episódio
│   │   ├── stats.py               # Agregação (médias, desvios, taxas)
│   │   └── storage.py             # Salva config, resultados e resumo em data/
│   └── gui/                       # Interface Textual
│       ├── app.py
│       ├── state.py               # Contratos de estado entre telas e agentes
│       ├── view.py                # Montagem da visão da grade para renderização
│       ├── screens/
│       │   ├── home_screen.py             # Tela inicial (Iniciar / Benchmarks)
│       │   ├── config_screen.py           # Configuração da partida
│       │   ├── game_screen.py             # Partida (humano ou agente)
│       │   ├── result_screen.py           # Resultado da partida
│       │   ├── benchmark_menu_screen.py   # Menu de benchmarks (Geral, 1v1 e histórico)
│       │   ├── benchmark_screen.py        # Configuração e execução (Geral e Embate 1v1)
│       │   └── benchmark_results.py       # Tabelas e gráficos comparativos (VerticalScroll)
│       └── widgets/
│           ├── world_grid.py              # Grade N×N com suporte a heatmap dinâmico
│           ├── status_panel.py            # Painel lateral de status, percepções e legenda
│           └── benchmark_charts.py        # Gráficos em Textual/Rich para o benchmark
├── tests/                         # Testes obrigatórios (pytest)
│   ├── test_world.py              # Mesma seed gera o mesmo mundo
│   ├── test_inference.py          # Motores lógicos (Fase 4)
│   ├── test_inference_probabilistic.py  # Exemplo do AIMA e consistência entre motores (Fase 6)
│   ├── test_probabilistic_agent.py
│   ├── test_simulation.py         # Runner, métricas, agregação, 1v1 e persistência (Fase 7.A)
│   ├── test_gui_probabilistic.py  # Heatmap e seletor de motor na GUI
│   └── test_gui_benchmark.py      # Telas, modos e histórico de benchmark na GUI (Fase 7.B)
├── data/                          # Resultados exportados e histórico de seeds
│   └── benchmarks/                # Um diretório por benchmark: config + resultados
├── assets/                        # Prints, GIFs e gráficos
└── docs/                          # Relatório e material de apoio
```

---


  ## 🗺️ Roadmap e TODO
  ---
  
  ### Fase 1 — Mundo (`core`)
  
  **Objetivo:** ter um mundo de Wumpus jogável e reproduzível por script, sem interface.
  

  - [x] **1.1** `WorldConfig`: tamanho da grade, quantidade de poços **ou** proporção, e *seed* opcional.
  - [x] **1.2** Gerador usando uma instância própria de `random.Random(seed)`, nunca o `random` global. Se não houver seed, sortear uma e guardá-la na config.
  - [x] **1.3** Regras de posicionamento: início livre de poço e Wumpus, e ouro fora de poço.
  - [x] **1.4** **Solvabilidade como métrica, sem filtrar mundos:** `has_safe_path(layout)` faz uma BFS do início até o ouro, evitando poços e a posição inicial do Wumpus. Devolve `True` ou `False`. Mundos sem caminho seguro também são jogados, porque o agente precisa lidar com eles. O resultado vai para as métricas do benchmark (7.A.4).
  - [x] **1.5** Percepções: brisa, fedor, brilho e grito.
  - [x] **1.6** Ações e física: andar, girar, pegar, **atirar flecha** (uma única, acerta o primeiro Wumpus na linha de tiro) e sair.
  - [x] **1.7** Pontuação e condições de fim de jogo (vitória, morte por poço, morte pelo Wumpus, saída sem ouro).
  - [x] **1.8** **Wumpus móvel:** mover o Wumpus a cada *k* turnos (parâmetro de `WorldConfig`, k=1 por padrão) para uma célula vizinha livre, usando o `random.Random(seed)` do episódio, para o movimento continuar reprodutível. Recalcular a solvabilidade (1.4) só como métrica, sem regenerar o mundo, já que o Wumpus pode bloquear e desbloquear caminhos ao longo do episódio.
  - [x] **1.9** Registro de partidas: salvar config + seed em JSON e permitir refazer um mundo a partir dele.
  - [x] **1.10** **Teste obrigatório** (`tests/test_world.py`): mesma seed gera o mesmo mundo e a mesma sequência de movimentos do Wumpus. Os demais testes desta fase são opcionais.
  
  ✅ **Pronto quando:** um script roda um episódio com ações fixas, o Wumpus se move de forma determinística pela seed, e o resultado se repete usando a mesma seed.
  
  ---
  
  ### Fase 2 — Interface base e modo humano (`gui`)
  
  **Objetivo:** poder jogar e enxergar o mundo. A interface também vira a principal ferramenta de depuração das fases seguintes.
  
  - [x] **2.1** Esqueleto do app Textual com navegação entre telas: Configuração → Jogo → Resultado.
  - [x] **2.2** Tela de configuração: tamanho da grade, poços (quantidade ou proporção), seed (aleatória ou digitada) e seletor de atuador.
  - [x] **2.3** Widget da grade: agente com direção, poço, Wumpus, ouro, indicadores de brisa e fedor, células visitadas e não visitadas. Cada célula deve aceitar uma **cor de fundo dinâmica**, já preparando o heatmap da Fase 6.
  - [x] **2.4** Modo humano: controle por teclado, painel com percepções atuais, pontuação e flecha restante.
  - [x] **2.5** Modo agente (passo a passo): uma tecla (ex.: espaço) avança uma ação do agente por vez. A cada passo, a percepção e a ação são adicionadas a um `RichLog` na lateral, para acompanhar o raciocínio em tempo real. Incluir também um modo automático com controle de velocidade.
  - [x] **2.6** Exibir a seed da partida, com opção de copiar e de reutilizá-la na próxima.
  - [x] **2.7** *(opcional, mas recomendado agora)* Alternância "mundo claro / escuro". No claro, o usuário vê tudo, enquanto o agente continua às cegas.
  
  ✅ **Pronto quando:** uma pessoa joga uma partida completa pela interface e consegue refazer o mesmo mundo pela seed.
  
  ---
  
  ### Fase 3 — Bases de Conhecimento (`kb`)
  
  **Objetivo:** ter a memória do agente pronta, com `TELL` e `ASK` funcionando.
  
  - [x] **3.1** Representação de sentenças com `sympy`: símbolos (`Symbol`) e conectivos (`Not`, `Or`, `And`, `Equivalent`), com a convenção `P_x_y`, `B_x_y`, `S_x_y`, `W_x_y`.
  - [x] **3.2** `KnowledgeBase` abstrata com `tell()` e `ask()`, recebendo o motor no construtor.
  - [x] **3.3** `LogicalKB`: guarda as sentenças proposicionais (`sympy`) e gera os axiomas do mundo para qualquer tamanho N×M. Os axiomas são: início seguro, `B ⇔ poço adjacente`, `S ⇔ Wumpus adjacente` e *exatamente um* Wumpus.
  - [x] **3.4** `tell()` + `LogicalKB`: registra as percepções a cada passo e as traduz em sentenças `sympy` (separando poços estáticos e Wumpus revisável).
  - [x] **3.5** `ProbabilisticKB`: variáveis de poço com prior `p`, evidências observadas (brisas, fedores, células visitadas) e construção da rede.
  - [ ] **3.6** *(opcional)* Testes com o cenário clássico do AIMA (mundo 4×4). O mesmo exemplo já é coberto pelo teste obrigatório da tarefa 6.5.
  - [x] **3.7** **Conhecimento revisável sobre o Wumpus:** como ele se move, separar as cláusulas sobre poços (estáticas, nunca removidas) das cláusulas sobre o Wumpus (reconstruídas a cada vez que o ambiente avisa que ele se moveu). Documentar a estratégia escolhida (ex.: descartar e reconstruir os axiomas do Wumpus vs. indexar no tempo com `W_x_y_t`).

  As bases recebem o motor e as dimensões no construtor. Em cada turno ativo, chame `tell(posição, percepções)` e consulte outra célula com `ask(posição)`. O motor lógico responde se a célula é comprovadamente segura. O motor probabilístico calcula o risco de poço usando priors independentes e uma rede em que a brisa depende dos poços adjacentes.

  Em um turno com `WUMPUS_MOVED`, as bases preservam as evidências de poços e descartam o fedor e as posições antes consideradas livres de Wumpus. Em seguida, registram as percepções da posição atual. As regras de adjacência e de exatamente um Wumpus vivo continuam valendo. Ao ouvir `SCREAM`, a base lógica passa a considerar todas as células livres de Wumpus até o próximo episódio.

  ✅ **Pronto quando:** as duas KBs aceitam percepções, entregam a consulta a um motor "dummy", e a `LogicalKB` não mantém crenças obsoletas sobre o Wumpus após ele se mover.
  
  ---
  
  ### Fase 4 — Motores lógicos (`inference/logical`)
  
  **Objetivo:** três formas de provar a mesma coisa, todas atrás da mesma interface.
  
  - [x] **4.1** Conversor para **CNF**: eliminar `⇔` e `⇒`, aplicar De Morgan e distribuir `∨` sobre `∧`. DPLL e Resolução dependem dele.
  - [x] **4.2** **DPLL**: propagação de unidade, símbolo puro e *backtracking*. O `entails(KB, α)` é feito checando se `KB ∧ ¬α` é insatisfazível.
  - [x] **4.3** **Resolução por refutação**: resolve pares de cláusulas até achar a cláusula vazia, com controle contra explosão.
  - [x] **4.4** **Encadeamento para frente**: traduzir as regras do Wumpus para cláusulas de Horn (usar símbolos positivos como `SemPoço_x_y`) e propagar até o ponto fixo.
  - [x] **4.5** Interface comum `LogicalEngine` e registro `nome → classe`, para a GUI listar e selecionar os motores.
  - [x] **4.6** **Teste obrigatório** (`tests/test_inference.py`): as mesmas consultas devem dar o mesmo resultado em DPLL e Resolução. Documentar onde o Encadeamento é incompleto.
  - [x] **4.7** Instrumentação: contar inferências e medir o tempo de cada consulta. Isso alimenta as estatísticas da Fase 7.
  
  ✅ **Pronto quando:** os três motores respondem a um conjunto fixo de consultas de benchmark.

  **Como usar** (`src/inference/logical/`):

  ```python
  from src.inference.logical import create_logical_engine
  from src.kb.logical_kb import LogicalKB

  engine = create_logical_engine("dpll")   # ou "resolution" / "forward_chaining"
  kb = LogicalKB(engine, width=4)
  kb.tell(position, percepts)
  kb.ask(cell)     # True se a célula com certeza não tem poço nem Wumpus
  engine.stats     # nº de consultas, inferências, tempo e quantas vezes bateu no limite
  ```

  **Observações:**

  * A conversão pra CNF (`cnf.py`) foi feita na mão, sem o `sympy.to_cnf`. Cada sentença é convertida uma vez só e fica em cache.
  * Quando a consulta é um E (como `¬P ∧ ¬W`), cada parte é provada separado. Fica bem mais leve, principalmente na Resolução.
  * O DPLL só olha as cláusulas que têm a ver com a consulta. Assim, perguntar sobre poço não carrega as ~25 mil cláusulas do Wumpus no 15x15.
  * A Resolução explode fácil, então ela propaga os fatos da KB antes, usa conjunto de suporte e começa pelas cláusulas menores. Se passar de 20 mil cláusulas novas ou de 2 s, ela desiste e responde "não provado" (`stats.limit_hits`).
  * O Encadeamento para frente é incompleto, porque não raciocina por casos. Ex. (tem teste): fedor em (1,1) e em (0,2), e como só existe um Wumpus ele tem que estar em (1,2). DPLL e Resolução provam que (2,1) é segura, o Encadeamento não consegue.
  * Tempo médio por consulta nos nossos testes: ~1 ms no 4x4, ~10 ms no 8x8 e ~150 ms no 15x15 (nos três motores). No 15x15 a maior parte é a KB montando as sentenças de novo a cada consulta.
  
  ---
  
  ### Fase 5 — Agente lógico (`agents`)
  
  **Objetivo:** um agente que explora o mundo usando a KB lógica.
  
  - [x] **5.1** `Agent` base: o ciclo `percepção → ação`.
  - [x] **5.2** Agente aleatório, que serve de **baseline** para as estatísticas.
  - [x] **5.3** Agente lógico: faz `TELL` das percepções e `ASK` de quais células são seguras. Mantém a fronteira de células seguras ainda não visitadas.
  - [x] **5.4** Planejamento de caminho (BFS ou A\*) apenas por células seguras, considerando orientação e custo de giro, permitindo que apenas o destino seja uma célula incerta quando o fallback arriscado estiver ativo.
  - [x] **5.5** Política da flecha: `ASK` "o Wumpus está em (x,y)?" e atirar quando a posição for inferida. Como a flecha é única, decidir um critério de confiança mínima antes de atirar.
  - [x] **5.6** **Wumpus móvel:** ao ser avisado de que o Wumpus se moveu (3.7), o agente deve reconsultar a KB antes de confiar numa célula como "livre de Wumpus", já que esse tipo de inferência pode ter ficado desatualizado. Crenças sobre poços continuam valendo normalmente.
  - [x] **5.7** Política de fallback configurável quando não há célula provadamente segura: suportar **voltar ao início e sair** (conservador) ou **arriscar** (explorar célula incerta).
  - [x] **5.8** Integrar na GUI: na tela de configuração, exibir condicionalmente (apenas quando o atuador for o agente lógico) a seleção do motor e da política de fallback; na partida, usar o modo passo a passo e o log lateral da Fase 2.5 para exibir a percepção, a consulta feita à KB e a ação escolhida a cada turno.
  - [x] **5.9** *(opcional)* Testes: com motor completo e fallback conservador, o agente lógico nunca entra em célula não provada segura (evitando mortes por poço e por avançar sobre o Wumpus, mesmo com o Wumpus em movimento).
  
  ✅ **Pronto quando:** pela interface dá para escolher o motor e assistir o agente jogar um episódio completo.
  
  ---
  
  ### Fase 6 — Agente probabilístico (`inference/probabilistic`)
  
  **Objetivo:** raciocínio sob incerteza, com heatmap em tempo real.
  
  - [x] **6.1** Modelo: cada célula tem poço independente com probabilidade `p`, e a brisa é determinística em função dos vizinhos.
  - [x] **6.2** **Inferência por enumeração**: calcular `P(Poço_x_y | evidências)` separando células de fronteira das demais.
  - [x] **6.3** **Eliminação de variáveis**: fatores, restrição por evidência, produto, soma, normalização e ordem de eliminação.
  - [x] **6.4** Interface comum `ProbabilisticEngine` e registro de motores para a GUI.
  - [x] **6.5** **Teste obrigatório** (`tests/test_inference_probabilistic.py`): validar com o exemplo do AIMA (`p = 0,2`, brisas em duas células vizinhas à origem): ≈ 0,31 para `[1,3]` e `[3,1]` e ≈ 0,86 para `[2,2]`. Enumeração e Eliminação devem coincidir.
  - [x] **6.6** **Wumpus móvel:** como o fedor só reflete a posição do Wumpus no momento da percepção (3.7), a evidência sobre ele deve ser descartada a cada vez que ele se move, mantendo apenas a evidência de poços (estática). Documentar essa simplificação: o heatmap trata o risco de poço, que é estável; o risco de Wumpus é tratado à parte, com a evidência mais recente apenas.
  - [x] **6.7** Agente probabilístico: escolhe a célula de menor risco de poço (via `ProbabilisticKB`), com limiar de risco configurável (voltando à saída quando toda a fronteira exceder o limiar), e estima o risco do Wumpus separadamente a partir das evidências recentes de fedor (`kb.stenches`) para decidir quando atirar.
  - [x] **6.8** **Heatmap em tempo real, embutido na grade:** a cada passo, recalcular `P(Poço_x_y | evidências)` para todas as células e atualizar a cor de fundo do widget da grade (Fase 2.3) proporcionalmente ao risco, sem abrir uma tela separada. Isso é viável porque o widget já é redesenhado a cada turno, então basta mapear probabilidade → cor (ex.: verde a vermelho) e aplicar como estilo da célula.
  - [x] **6.9** Integrar na GUI: o heatmap aparece ligado durante toda a expedição do agente probabilístico, e desligado nos demais modos.
  
  ✅ **Pronto quando:** o agente probabilístico joga pela interface e a própria grade muda de cor a cada passo, refletindo o risco de poço em tempo real (somente neste modelo).
  
  ---
  
  ### Fase 7 — Benchmark (`simulation`)
  
  **Objetivo:** comparar os agentes de forma justa, com a mesma configuração e as mesmas seeds para todos.
  
  > **Ordem:** o **7.A** pode começar logo após a Fase 2, usando o agente aleatório. Assim o pipeline fica testado antes de existirem os agentes inteligentes. O **7.B** depende da Fase 2 (GUI base). O **7.C** depende das Fases 5 e 6.
  
  #### 7.A — Runner sem interface (`simulation/`)
  
  - [x] **7.A.1** `BenchmarkConfig` (dataclass imutável): tamanho da grade, poços (quantidade ou proporção), quantidade de episódios, lista de seeds, combinações agente + motor (incluindo parâmetros específicos, como a política de fallback do lógico e o limiar de risco do probabilístico), limite de passos por episódio e limite de tempo por decisão. Esse objeto é o contrato entre a GUI e o `simulation/`.
  - [x] **7.A.2** `seeds.py`: gera a lista de seeds **uma única vez** por benchmark (faixa `0..N-1` ou lista explícita). Todos os agentes usam exatamente essa lista.
  - [x] **7.A.3** `runner.py`: executa os episódios de cada combinação e reporta progresso por callback, para a GUI poder mostrar a barra sem depender do `runner`.
  - [x] **7.A.4** `metrics.py`: métricas por episódio. Resultado (vitória, morte por poço, morte pelo Wumpus, sem saída, timeout), solvabilidade do mundo (`has_safe_path`), pontuação, passos, flechas usadas, células exploradas, nº de inferências e tempo por decisão.
  - [x] **7.A.5** `stats.py`: agregação por combinação agente + motor e por configuração. Inclui taxa de vitória, pontuação média e desvio padrão, taxa de morte por poço e por Wumpus, e tempo médio por decisão. Os resultados também são separados por solvabilidade: vitórias em mundos com caminho seguro são o teto teórico do agente lógico.
  - [x] **7.A.6** `storage.py`: grava em `data/benchmarks/<timestamp>/` a config (JSON), os resultados por episódio (CSV) e o resumo agregado (JSON).
  - [x] **7.A.7** *(opcional)* Testes: a mesma config produz os mesmos resultados, e o limite de tempo encerra o episódio sem travar o benchmark.
  
  ✅ **Pronto quando:** um script roda N episódios com o agente aleatório e grava config + resultados, e rodar a mesma config de novo produz exatamente os mesmos números.

  **Como usar:**

  ```bash
  python -m scripts.run_benchmark --size 4 --episodes 100
  python -m scripts.run_benchmark --size 6 --episodes 100 --agent "Agente Aleatório" --pit-ratio 0.25
  ```

  Pelo código (é o que a tela da 7.B vai usar):

  ```python
  from src.simulation.benchmark_config import AgentSpec, BenchmarkConfig
  from src.simulation.runner import run_benchmark
  from src.simulation.stats import summarize
  from src.simulation.storage import save_benchmark

  config = BenchmarkConfig(size=4, episodes=100, agents=(AgentSpec("Agente Aleatório"),))
  results = run_benchmark(config, on_progress=lambda feitos, total: ...)
  summarize(results)              # um resumo por agente
  save_benchmark(config, results) # data/benchmarks/<data_hora>/
  ```

  **Pra quem está fazendo as fases 5 e 6:** pra o agente de vocês entrar no benchmark, é só registrar em `src/simulation/agents.py` uma função `(spec, seed) -> Agent`. O `spec.engine` traz o nome do motor e `spec.option("fallback")`/`spec.option("limiar")` os parâmetros. Se o agente tiver um atributo `engine` com `stats` (os motores da fase 4 já têm), o número de inferências por episódio entra sozinho nas métricas.

  **Observações:**

  * O limite de tempo é checado depois de cada decisão (não dá pra interromper uma chamada no meio em Python). Se uma decisão passar do limite, o episódio acaba como `timeout`.
  * Episódios que chegam no `max_steps` (500 por padrão) acabam como `step_limit`. O agente aleatório quase nunca chega lá, porque morre antes.
  * O agente aleatório ganha ~2% no 4x4 e no 6x6, o que serve de piso pra comparar.
  
  #### 7.B — Tela de benchmark na GUI (`gui/screens/`)
  
  - [x] **7.B.1** `benchmark_screen.py` (e `benchmark_menu_screen.py` / `home_screen.py`): monta o `BenchmarkConfig` em telas dedicadas para **Benchmark Geral** e **Embate (1v1)**, com tamanho, poços, número de episódios, faixa de seeds e políticas dos agentes (fallback do lógico e limiar de risco do probabilístico). Não contém regra de experimento.
  - [x] **7.B.2** Execução em *worker* do Textual, com barra de progresso e botão de cancelar, sem travar a interface.
  - [x] **7.B.3** `benchmark_results.py`: tabelas comparativas em `VerticalScroll`, adaptadas ao modo escolhido (comparação de todos os motores no Geral e tabela direta com deltas + seeds notáveis no Embate 1v1).
  - [x] **7.B.4** Gráficos comparativos implementados com widgets próprios do Textual/Rich (`benchmark_charts.py`): taxa de vitória, distribuição de desfechos, pontuação média, latência e inferências.
  - [x] **7.B.5** Histórico: listar os benchmarks salvos em `data/benchmarks/` para reabrir e comparar.
  
  ✅ **Pronto quando:** pela GUI dá para configurar, rodar e comparar agentes com as mesmas seeds, e reabrir um benchmark salvo.
  
  #### 7.C — Experimentos do relatório
  
  - [ ] **7.C.1** Rodar as configurações do relatório com as mesmas seeds para todos os agentes (mínimo sugerido: 100 por configuração).
  - [ ] **7.C.2** Exportar tabelas e gráficos finais para `assets/`.
  
  ✅ **Pronto quando:** qualquer integrante reproduz as tabelas do relatório a partir de `data/benchmarks/`.
  
  ---

## Resultados e Demonstração

[Adicione prints da aplicação em execução ou gráficos com os resultados do modelo/agente. Se for uma aplicação Web, coloque um print da interface.]

## Referências

  * [Link para o Dataset original]
  * [Artigo, Documentação ou Tutorial utilizado como base]
