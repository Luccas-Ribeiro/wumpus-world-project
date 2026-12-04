"""Testes do agente probabilístico (Task 6.7)."""

import pytest

from src.agents import ProbabilisticAgent, RandomAgent
from src.core.config import WorldConfig
from src.core.environment import Outcome, WumpusEnvironment
from src.core.models import Action, Percept, Position
from src.inference.probabilistic import PROBABILISTIC_ENGINES, EnumerationEngine


def make_agent(**kwargs) -> ProbabilisticAgent:
    agent = ProbabilisticAgent(**kwargs)
    agent.reset(4)
    return agent


def play(agent, config: WorldConfig, limit: int = 400) -> tuple[Outcome | None, int, list[Action]]:
    env = WumpusEnvironment()
    env.reset(config)
    agent.reset(config.size)
    actions: list[Action] = []
    while not env.is_over() and len(actions) < limit:
        action = agent.act(env.percepts())
        actions.append(action)
        env.step(action)
    return env.outcome(), env.score(), actions


def prior_of(config: WorldConfig) -> float:
    return config.resolved_pit_count() / config.free_cells()


def test_pega_o_ouro_ao_ver_o_brilho_e_depois_sai_pelo_inicio():
    agent = make_agent()

    assert agent.act([Percept.GLITTER]) is Action.GRAB
    # Com o ouro e ainda no início, só resta sair.
    assert agent.act([]) is Action.CLIMB


def test_sem_percepcoes_explora_a_celula_vizinha_mais_barata():
    agent = make_agent()

    assert agent.act([]) is Action.FORWARD  # já está virado para o norte
    assert "Alvo (0,1)" in agent.explanation


def test_atira_quando_o_wumpus_esta_na_linha_de_tiro():
    agent = make_agent()

    # Fedor na origem: o Wumpus está em (1,0) ou (0,1), 50% cada. Está virado ao norte.
    assert agent.act([Percept.STENCH]) is Action.SHOOT


def test_nao_atira_sem_evidencia_suficiente_e_so_atira_uma_vez():
    agent = make_agent()
    assert agent.act([]) is not Action.SHOOT

    agent = make_agent()
    assert agent.act([Percept.STENCH]) is Action.SHOOT
    assert agent.act([Percept.SCREAM]) is not Action.SHOOT


def test_limiar_de_tiro_mais_alto_exige_mais_certeza():
    agent = make_agent(shoot_threshold=0.6)
    # Na origem só há dois vizinhos a 50%: nenhuma direção chega a 60%, então não atira.
    assert agent.act([Percept.STENCH]) is not Action.SHOOT


def test_a_flecha_e_usada_em_algum_episodio_com_o_wumpus_parado():
    shots = 0
    for seed in range(30):
        config = WorldConfig(size=4, seed=seed, wumpus_move_every=1000)
        _, _, actions = play(ProbabilisticAgent(pit_prior=prior_of(config)), config)
        shots += actions.count(Action.SHOOT)
        assert actions.count(Action.SHOOT) <= 1

    assert shots > 0


def test_sai_da_caverna_quando_nenhuma_celula_e_aceitavel():
    agent = make_agent()

    # Brisa na origem: os dois vizinhos têm ~56% de poço, acima do limiar padrão.
    assert agent.act([Percept.BREEZE]) is Action.CLIMB
    assert "voltar e sair" in agent.explanation


def test_limiar_maior_aceita_o_risco_que_o_padrao_recusa():
    agent = make_agent(risk_threshold=0.7)

    assert agent.act([Percept.BREEZE]) in (Action.FORWARD, Action.TURN_RIGHT)


def test_mapa_de_risco_cobre_toda_a_grade_e_acompanha_a_evidencia():
    agent = make_agent()
    initial = agent.risk_map()
    assert len(initial) == 16
    assert initial[Position(0, 0)] == 0.0
    assert initial[Position(2, 2)] == pytest.approx(0.2)

    agent.act([Percept.BREEZE])
    risk = agent.risk_map()
    assert risk[Position(1, 0)] == pytest.approx(0.2 / 0.36)
    assert risk[Position(0, 1)] == pytest.approx(0.2 / 0.36)
    assert risk[Position(3, 3)] == pytest.approx(0.2)
    assert agent.risk_map() is not agent.risk_map()  # cópia: a GUI não altera o agente


def test_validacao_dos_parametros_e_uso_antes_do_reset():
    with pytest.raises(ValueError):
        ProbabilisticAgent(risk_threshold=1.5)
    with pytest.raises(ValueError):
        ProbabilisticAgent(shoot_threshold=0.0)
    with pytest.raises(RuntimeError):
        ProbabilisticAgent().act([])


@pytest.mark.parametrize("seed", range(8))
def test_episodio_termina_e_e_reprodutivel(seed):
    config = WorldConfig(size=5, seed=seed, wumpus_move_every=3)
    first = play(ProbabilisticAgent(pit_prior=prior_of(config)), config)
    second = play(ProbabilisticAgent(pit_prior=prior_of(config)), config)

    assert first[0] is not None, "o episódio deveria terminar dentro do limite de passos"
    assert first == second


@pytest.mark.parametrize("seed", range(8))
def test_os_dois_motores_levam_ao_mesmo_episodio(seed):
    config = WorldConfig(size=5, seed=seed, wumpus_move_every=4)
    runs = [
        play(ProbabilisticAgent(engine_class(), pit_prior=prior_of(config)), config)
        for engine_class in PROBABILISTIC_ENGINES.values()
    ]

    assert runs[0] == runs[1]


def test_so_sai_com_o_ouro_ou_volta_ao_inicio_antes_de_sair():
    for seed in range(20):
        config = WorldConfig(size=4, seed=seed, wumpus_move_every=1000)
        outcome, _, actions = play(ProbabilisticAgent(pit_prior=prior_of(config)), config)
        if outcome is Outcome.WIN:
            assert actions[-1] is Action.CLIMB and Action.GRAB in actions
        if outcome is Outcome.LEFT_WITHOUT_GOLD:
            assert actions[-1] is Action.CLIMB and Action.GRAB not in actions


def test_joga_melhor_que_o_agente_aleatorio_com_o_wumpus_parado():
    wins = 0
    probabilistic_total = random_total = 0
    for seed in range(40):
        config = WorldConfig(size=4, seed=seed, wumpus_move_every=1000)
        outcome, score, _ = play(
            ProbabilisticAgent(EnumerationEngine(), pit_prior=prior_of(config)), config
        )
        wins += outcome is Outcome.WIN
        probabilistic_total += score
        random_total += play(RandomAgent(seed), config)[1]

    assert wins >= 5
    assert probabilistic_total > random_total


def test_gui_monta_o_agente_probabilistico_a_partir_da_sessao():
    from src.gui.state import ActuatorType, GameSessionConfig, build_agent

    world = WorldConfig(size=5, seed=3, pit_count=6)
    session = GameSessionConfig(
        world=world,
        actuator=ActuatorType.AGENT_PROBABILISTIC,
        prob_engine="enumeration",
        risk_threshold=0.2,
    )

    agent = build_agent(session)

    assert isinstance(agent, ProbabilisticAgent)
    assert isinstance(agent.engine, EnumerationEngine)
    agent.reset(world.size)
    # O prior do agente é a densidade real de poços: 6 poços em 24 células livres.
    assert agent.risk_map()[Position(4, 4)] == pytest.approx(6 / 24)
    # E o limiar configurado vale: brisa na origem deixa os vizinhos acima de 20%.
    assert agent.act([Percept.BREEZE]) is Action.CLIMB
