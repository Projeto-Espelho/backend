# SoftSkills Lab — catálogo e execução das atividades

> Registro da etapa do catálogo. O estado atual das trilhas, incentivos e pesquisa está em [Backend_Completo.md](Backend_Completo.md).

Atualização do conteúdo e validação local concluídas em 03/12/2026. Avaliação, cálculo e recomendador preservados; sem alterações no frontend, commit, push ou merge.

## 1. Diagnóstico inicial, decisões e escopo

A arquitetura encontrada usa FastAPI, SQLAlchemy e PostgreSQL: rotas chamam serviços, que usam repositórios e modelos. O catálogo JSON tinha 24 atividades executáveis, todas versão 1, distribuídas entre seis competências e quatro níveis. A avaliação já tinha 50 perguntas IPIP, cinco traços e seis competências, com scoring e recomendador v1.

A auditoria anterior às edições conferiu `seed_data/activities.json`, `seed_activities.py`, `seed.py`, `core/development.py`, os schemas de ActivityContent, o motor `activity_execution.py`, modelos, repositórios e serviços de execução, progresso e recomendação. Feedback vem do conteúdo da etapa e da opção selecionada; reflexão é persistida em `execution_state.reflections`, vinculada à etapa final. Dependências usam IDs de etapas anteriores e, nos ramos, IDs de opções.

O seed anterior recusava qualquer versão diferente de 1 e qualquer registro fora da lista corrente. O motor já protege tentativas com código, versão e SHA-256 do conteúdo validado. Alterar conteúdo em uma mesma versão quebraria essa integridade. A implementação inicial publicou 20 atividades como versão 2, arquivando suas versões 1. Para habilitar a avaliação semântica e atualizar as instruções, essas 20 atividades são publicadas como versão 3; as versões 1 e 2 permanecem históricas e inativas. Nenhum conteúdo histórico, ID, associação, recomendação ou tentativa é removido ou reescrito. Gestão do Tempo mantém integralmente suas quatro definições versão 1.

A implementação original adaptou `seed_activities.py` e publicou conteúdo/documentação. A avaliação aberta agora também integra o fluxo `progress_service.py` com seis avaliadores CrewAI selecionados pelo código da competência. O catálogo corrente continua com exatamente 24 atividades disponíveis, uma por competência/nível; registros históricos adicionais ficam inativos. A avaliação de respostas abertas não modifica scores das avaliações nem o recomendador.

## 2. Módulos e constantes finais

O fluxo continua `route → service → repository → model → PostgreSQL`, com FastAPI/SQLAlchemy/Pydantic/JWT.

- `assessment_definition.py` contém diretamente o validador IPIP, os códigos das 50 questões, a consulta dos cinco traits e a verificação da única versão oficial. Não escolhe outro validador.
- `assessment_scoring.py` contém diretamente as funções matemáticas puras e calculate_scores. Recebe perguntas/opções/QuestionTraits/respostas/traits/competências e retorna seis scores e cinco trait scores. Não escolhe outro scorer.
- `assessment_levels.py` mantém a regra única dos níveis.
- `recommendation_algorithm.py` contém diretamente validação de seis scores, ordenação e matching por competência/nível. Score 100 permanece elegível; o algoritmo não foi modificado nesta tarefa.
- `assessment_session_service.py` chama o scorer IPIP diretamente. Resultados sempre exigem cinco traits e seis competências.
- `assessment_session_repository.py` carrega exclusivamente QuestionTrait para o questionário. A persistência atômica permanece.
- `recommendation_service.py` usa diretamente ALGORITHM_VERSION e select_recommendations. Runs continuam imutáveis.
- `progress_service.py` verifica apenas o algoritmo oficial v1, sem resolver implementações por versão.

Constantes finais:

| Constante | Valor/escopo |
|---|---|
| OFFICIAL_ASSESSMENT_VERSION | 1 |
| SCORING_VERSION | v1 |
| ALGORITHM_VERSION | v1 |
| ASSESSMENT_TRAIT_CODES | extroversao, agradabilidade, conscienciosidade, estabilidade_emocional, imaginacao |
| ASSESSMENT_COMPETENCY_CODES | comprometimento, gestao_tempo, gestao_estresse, comunicacao, motivacao, assertividade |
| ACTIVITY_CATALOG_COMPETENCY_CODES | ASSESSMENT_COMPETENCY_CODES: mesmas seis, na mesma ordem |
| DEVELOPMENT_COMPETENCY_CODES | ASSESSMENT_COMPETENCY_CODES: mesmas seis, na mesma ordem |
| MAX_RECOMMENDATIONS | 3 |

As duas constantes de catálogo/progresso referenciam a tupla oficial da avaliação. O valor de ASSESSMENT_COMPETENCY_CODES não foi alterado. As versões persistidas continuam disponíveis como metadados do instrumento/scoring/recomendador, sem implementações paralelas de protótipos.

## 3. Models, tabelas e migration preservados

Migration preservada: `alembic/versions/b7e2f9016a43_ipip_personality_traits.py`, revisão `b7e2f9016a43`, descendente de `8e42b691c503`. Adiciona exclusivamente as três tabelas abaixo, respectivas FKs, constraints e índices. Nenhuma migration antiga foi editada; nenhuma tabela histórica foi alterada.

### PersonalityTrait — personality_traits

| Campo | Tipo/regra |
|---|---|
| id | UUID, PK |
| code | String(80), único, obrigatório |
| name | String(120), único, obrigatório |
| description | Text, opcional |
| sort_order | Integer, obrigatório |
| is_active | Boolean, obrigatório |
| created_at / updated_at | Timestamp com timezone |

Ordem: Extroversão, Agradabilidade, Conscienciosidade, Estabilidade Emocional e Imaginação. A descrição de Imaginação explicita Intellect/Imagination como proxy de O.

### QuestionTrait — question_traits

| Campo | Tipo/regra |
|---|---|
| question_id | UUID, PK e FK questions.id |
| trait_id | UUID, FK personality_traits.id, obrigatório, indexado |
| weight | Numeric(10,4), obrigatório; CHECK weight = 1 |
| reverse_keyed | Boolean, obrigatório; somente metadado |

A PK apenas em `question_id` impede mais de um traço por questão. A exigência de pelo menos um vínculo é validada na publicação e no scoring. `QuestionCompetency` permanece no schema, sem utilização pelo fluxo oficial.

### AssessmentTraitScore — assessment_trait_scores

| Campo | Tipo/regra |
|---|---|
| id | UUID, PK |
| assessment_result_id | UUID, FK assessment_results.id, indexado |
| trait_id | UUID, FK personality_traits.id, indexado |
| raw_score | Numeric(10,4), CHECK 10..50 |
| normalized_score | Numeric(10,2), CHECK 0..100 |
| centered_score | Numeric(10,4), CHECK -1..1 |

Há UNIQUE(assessment_result_id, trait_id). `assessment_result_scores` continua armazenando competências; seu Numeric(10,4) já suporta os escores latentes, incluindo negativos, sem migration adicional.

## 4. JSON e distribuição das perguntas

Estrutura final de `app/seed_data/assessment.json`:

```json
{
  "source": "Atividade_Big_Five.pdf - Escalas IPIP do Big Five (Versão de 10 itens por fator)",
  "version": 1,
  "traits": [{"code": "extroversao", "name": "Extroversão"}],
  "competencies": [{"code": "comprometimento", "name": "Comprometimento"}],
  "questions": [{
    "code": "EXT_01",
    "aspect": "Chave positiva (+)",
    "reverse_keyed": false,
    "trait": "extroversao",
    "text": "Sou a alma da festa.",
    "options": [{"label": "Discordo totalmente", "value": 1, "sort_order": 1}],
    "sort_order": 1
  }]
}
```

O exemplo abrevia arrays; o arquivo real tem cinco traits, seis competencies, 50 questions e 250 options. Nesta tarefa, todo o arquivo foi preservado byte a byte, confirmado por SHA-256, incluindo version=1, reverse_keyed e os cinco traits/seis competencies.

| Trait | Códigos | Ordem | Quantidade | Itens negativos |
|---|---|---|---:|---:|
| extroversao | EXT_01..EXT_10 | 1..10 | 10 | 5 |
| agradabilidade | AGR_01..AGR_10 | 11..20 | 10 | 4 |
| conscienciosidade | CON_01..CON_10 | 21..30 | 10 | 4 |
| estabilidade_emocional | EST_01..EST_10 | 31..40 | 10 | 8 |
| imaginacao | INT_01..INT_10 | 41..50 | 10 | 3 |
| **Total** | | **1..50** | **50** | **24** |

As cinco alternativas, na ordem, são Discordo totalmente, Discordo parcialmente, Nem concordo nem discordo, Concordo parcialmente e Concordo totalmente. Itens positivos já têm 1,2,3,4,5; negativos já têm 5,4,3,2,1. O scorer usa diretamente `QuestionOption.value`, sem consultar `reverse_keyed` para inverter valores.

## 5. Matemática e precisão

Para cada traço, somar dez respostas válidas:

```text
raw = Σ QuestionOption.value                 # 10..50
normalized_trait = ((raw - 10) / 40) * 100    # 0..100, 2 casas
centered_trait = (raw - 30) / 20              # [-1,1], 4 casas
```

| Raw | Normalizado | Centralizado |
|---:|---:|---:|
| 10 | 0,00 | -1,0000 |
| 20 | 25,00 | -0,5000 |
| 30 | 50,00 | 0,0000 |
| 40 | 75,00 | 0,5000 |
| 50 | 100,00 | 1,0000 |

Construção do vetor da matriz, mantendo os códigos do instrumento:

```text
O_proxy = centered(imaginacao)
C       = centered(conscienciosidade)
E       = centered(extroversao)
A       = centered(agradabilidade)
ES      = centered(estabilidade_emocional)
N       = -ES
p       = [O_proxy, C, E, A, N]ᵀ
```

A inversão ES → N ocorre somente na construção de p. O valor persistido de Estabilidade Emocional não é invertido. Imaginação não é renomeada silenciosamente para Abertura.

Matriz M, na ordem oficial das seis competências, com limites B = Σ |peso|:

| Soft skill / código | O | C | E | A | N | B |
|---|---:|---:|---:|---:|---:|---:|
| Comprometimento / comprometimento | 0 | -0.335 | 0 | 0.377 | -0.655 | 1.367 |
| Gestão do Tempo / gestao_tempo | 0.248 | -0.379 | 0.246 | 0.409 | 0 | 1.282 |
| Gestão de Estresse / gestao_estresse | 0 | 0.406 | 0 | 0 | -0.232 | 0.638 |
| Comunicação / comunicacao | 0 | 0 | 0.409 | 0 | -0.220 | 0.629 |
| Motivação / motivacao | 0 | 0 | 0.393 | 0 | 0 | 0.393 |
| Assertividade / assertividade | 0 | 0 | 0 | 0 | -0.537 | 0.537 |

```text
latent_score = linha de M · p
normalized_soft_skill = ROUND_HALF_UP(clamp(50 + 50 * (latent_score / B), 0, 100), 2 casas)
```

Todos os coeficientes são construídos de strings para Decimal. A normalização usa o latente antes do arredondamento para armazenamento. O latente persistido em `AssessmentResultScore.raw_score` tem quatro casas; percentuais são arredondados a duas casas. Numeric(10,4) dos scores foi mantido; assim, o banco pode representar 50,00 como 50,0000, com o mesmo valor. A conversão para número JSON ocorre somente na serialização pública, sem float intermediário no cálculo.

Funções puras: `normalize_trait`, `center_trait`, `build_big_five_vector`, `matrix_transform`, `normalize_soft_skill` e `score_level`.

| Faixa | level | level_number |
|---|---|---:|
| 0 ≤ score < 25 | Inicial | 1 |
| 25 ≤ score < 50 | Em desenvolvimento | 2 |
| 50 ≤ score < 75 | Intermediário | 3 |
| 75 ≤ score ≤ 100 | Avançado | 4 |

## 6. Exemplos numéricos verificados

Os exemplos e verificações de extremos desta seção vêm da validação matemática anterior, preservada como referência. Nesta tarefa, o caso neutro foi novamente executado ponta a ponta e os arquivos do cálculo foram conferidos por hash.

**Neutro:** os cinco raw scores iguais a 30 geram cinco normalizados 50,00 e cinco centralizados 0,0000. p é zero; os seis latentes são zero; as seis competências são 50,00, Intermediário/3. Foco: Comprometimento, por desempate oficial.

**Estabilidade máxima:** raw ES=50 → ES=+1 → N=-1. Assertividade: -0,537×(-1)=+0,537 → 100,00, Avançado/4.

**Estabilidade mínima:** raw ES=10 → ES=-1 → N=+1. Assertividade: -0,537 → 0,00, Inicial/1.

**Motivação:** raw Extroversão 10/30/50 → E=-1/0/+1 → latent=-0,393/0/+0,393 → score=0/50/100.

Também foram verificadas as 32 combinações dos extremos dos cinco fatores e a obtenção de ±B em cada linha da matriz. Responder todas as questões pelo valor final 1 ou 5 confirmou raw 10/50 em todos os traços, incluindo os itens negativos.

## 7. API, completion e recomendador

`GET /assessments/active` retorna version=1, 50 perguntas, cinco alternativas por pergunta. `POST /assessments/start` sempre inicia essa avaliação. O questionário expõe id/code/text/sort_order/is_required e opções id/text/sort_order; não expõe value, score, trait ou reverse_keyed.

O validador exige as 50 questões obrigatórias/ativas na ordem oficial, 250 opções, uma associação QuestionTrait por pergunta, peso 1 e dez perguntas por trait. Respostas faltantes/duplicadas e opções de outra pergunta são recusadas. Não utiliza QuestionCompetency.

Completion bloqueia a sessão, executa calculate_scores e persiste AssessmentResult, cinco AssessmentTraitScores, seis AssessmentResultScores e status/completed_at na mesma transação. A resposta é validada antes do commit; qualquer falha causa rollback. Não há dispatch por AssessmentVersion.

O resultado retorna scoring_version=v1, exatamente cinco trait_scores e seis scores. trait_scores contém trait_id/code/name/raw_score/normalized_score/centered_score. scores mantém competency_id/code/name/raw_score/normalized_score/level/level_number. O campo trait_scores é obrigatório. O foco é o menor score, com desempate pela ordem oficial das seis competências; a seleção usa Decimal.

O recomendador exige exatamente seis scores e os códigos oficiais. Ordena normalized_score crescente, desempata pela ordem oficial, limita a três itens e exige competência exata, nível exato, atividade ativa e content ready. Sem cobertura, continua para a próxima competência; nunca muda de nível. Score 100 é elegível no nível 4, com recommendation_score=0. Pontuação: `(100 - normalized_score) * ActivityCompetency.weight`.

Atividades inéditas continuam preferidas; repetição é permitida quando todas as compatíveis já foram concluídas. Runs são imutáveis por `(assessment_result_id, algorithm_version)`, sempre algorithm_version=v1. Repetir POST recupera a run existente, inclusive vazia; GET não recalcula.

## 8. Publicação, versões e integridade

`python -m app.seed` continua publicando avaliação e atividades em uma transação. `python -m app.seed_activities` publica somente o catálogo, quando as seis competências já existem. Nenhuma modificação em `seed.py` ou `core/development.py` foi necessária.

`validate_catalog` exige 24 códigos únicos e cobertura exata das seis competências × quatro níveis, versão inteira positiva, atividade ativa, peso 1, conteúdo válido/pronto, conclusão por etapas obrigatórias e presença do tipo principal. O schema do conteúdo permanece na versão 1; a versão da atividade é independente.

O seed bloqueia as linhas de competências/atividades e usa UUID5 de código/versão. A versão corrente já persistida precisa coincidir com todos os campos da definição; divergência continua causando erro. Versões anteriores são aceitas apenas para códigos do catálogo corrente, com mesmo nível e associação única à competência correta, peso 1 e conteúdo válido. Após validar a publicação, o seed desativa essas versões antigas. Código desconhecido, versão futura, associação divergente ou conteúdo inválido abortam a transação. Não há DELETE, alteração de hash ou sobrescrita do conteúdo histórico.

Em uma base vazia, a publicação cria 24 atividades/24 vínculos. Na base local que já tinha as 24 versões 1, a atualização deixa 44 registros/44 vínculos: **24 ativos e prontos + 20 versões históricas inativas**. Isso não cria duplicidade disponível: cada combinação competência/nível tem um único candidato ativo. Reexecutar o seed mantém dados, IDs e timestamps.

**Recomendações existentes:** runs continuam imutáveis e apontam para os IDs anteriores. Uma recomendação antiga de atividade arquivada retorna 409 ao tentar iniciar outra prática. Uma tentativa já iniciada continua acessível e pode ser concluída pela rota de tentativa/histórico, com conteúdo e hash originais. Novas recomendações de novas avaliações usam as versões correntes. Não se regenera automaticamente uma run nem se altera o algoritmo para contornar esse contrato.

## 9. Catálogo completo

As seis competências têm quatro níveis: Inicial, Em desenvolvimento, Intermediário e Avançado. As 20 atividades atualizadas têm duração de 6, 9, 11 e 14 minutos nos respectivos níveis. Gestão do Tempo preserva suas durações de 7, 9, 11 e 14 minutos. Todas as linhas abaixo estão ativas/prontas e têm peso 1.0. As durações são estimativas editoriais, sem medição com usuários.

| Competência | Nível | Atividade | Tipo principal | Etapas | Minutos | Validação |
|---|---|---|---|---|---:|---|
| Comprometimento | 1 — Inicial | Transforme promessas em compromissos | `guided_exercise` | 3 | 6 | API: concluída |
| Comprometimento | 2 — Em desenvolvimento | Antecipe os obstáculos | `planning` | 3 | 9 | API: concluída |
| Comprometimento | 3 — Intermediário | Compromissos em conflito | `multiple_choice` | 3 | 11 | API: concluída |
| Comprometimento | 4 — Avançado | Responsabilidade diante de uma falha | `branching_scenario` | 6 definidas / 4 por caminho | 14 | API: 3/3 caminhos |
| Gestão do Tempo | 1 — Inicial | Organize o seu dia | `planning` | 3 | 7 | API: concluída |
| Gestão do Tempo | 2 — Em desenvolvimento | Monte sua semana | `planning` | 3 | 9 | API: concluída |
| Gestão do Tempo | 3 — Intermediário | Um dia com prioridades concorrentes | `ordering` | 3 | 11 | API: concluída |
| Gestão do Tempo | 4 — Avançado | Replaneje sem perder o objetivo | `branching_scenario` | 6 definidas / 4 por caminho | 14 | API: 3/3 caminhos |
| Gestão de Estresse | 1 — Inicial | Reconheça os sinais de sobrecarga | `classification` | 3 | 6 | API: concluída |
| Gestão de Estresse | 2 — Em desenvolvimento | Pause antes de reagir | `multiple_choice` | 3 | 9 | API: concluída |
| Gestão de Estresse | 3 — Intermediário | O que está sob seu controle? | `classification` | 3 | 11 | API: concluída |
| Gestão de Estresse | 4 — Avançado | Uma jornada sob pressão | `branching_scenario` | 6 definidas / 4 por caminho | 14 | API: 3/3 caminhos |
| Comunicação | 1 — Inicial | Elimine a ambiguidade | `classification` | 3 | 6 | API: concluída |
| Comunicação | 2 — Em desenvolvimento | Aprenda a ouvir antes de responder | `multiple_choice` | 3 | 9 | API: concluída |
| Comunicação | 3 — Intermediário | Feche o ciclo da comunicação | `ordering` | 3 | 11 | API: concluída |
| Comunicação | 4 — Avançado | Comunique uma situação crítica | `branching_scenario` | 6 definidas / 4 por caminho | 14 | API: 3/3 caminhos |
| Motivação | 1 — Inicial | Encontre um motivo significativo | `guided_exercise` | 3 | 6 | API: concluída |
| Motivação | 2 — Em desenvolvimento | Comece pequeno | `planning` | 3 | 9 | API: concluída |
| Motivação | 3 — Intermediário | Quando a vontade desaparece | `multiple_choice` | 3 | 11 | API: concluída |
| Motivação | 4 — Avançado | Persistir ou mudar de direção? | `branching_scenario` | 6 definidas / 4 por caminho | 14 | API: 3/3 caminhos |
| Assertividade | 1 — Inicial | Reconheça a comunicação assertiva | `classification` | 3 | 6 | API: concluída |
| Assertividade | 2 — Em desenvolvimento | Aprenda a dizer não | `guided_exercise` | 3 | 9 | API: concluída |
| Assertividade | 3 — Intermediário | Expresse uma discordância | `ordering` | 3 | 11 | API: concluída |
| Assertividade | 4 — Avançado | Resolva um conflito profissional | `branching_scenario` | 6 definidas / 4 por caminho | 14 | API: 3/3 caminhos |

### Objetivos, códigos e tipos utilizados

| Código estável | Versão | Objetivo de aprendizagem | Tipos de etapa |
|---|---:|---|---|
| `comprometimento_o_que_eu_assumi` | 2 | Transformar intenções genéricas em compromissos claros, viáveis e verificáveis. | guided_exercise |
| `comprometimento_da_intencao_ao_combinado` | 2 | Antecipar dependências e estabelecer planos para evitar atrasos. | planning, guided_exercise |
| `comprometimento_compromissos_concorrentes` | 2 | Analisar compromissos concorrentes e negociar colaboração compatível com sua capacidade. | multiple_choice, ordering, guided_exercise |
| `comprometimento_sustente_o_compromisso` | 2 | Assumir responsabilidade, comunicar impactos e adaptar um plano de recuperação. | guided_exercise, branching_scenario |
| `gestao_tempo_organize_o_seu_dia` | 1 | Identificar tarefas do dia e distribuí-las de maneira realista. | planning, guided_exercise |
| `gestao_tempo_monte_sua_semana` | 1 | Planejar compromissos e prioridades ao longo de uma semana. | guided_exercise, planning |
| `gestao_tempo_um_dia_com_prioridades_concorrentes` | 1 | Priorizar atividades quando várias demandas parecem urgentes. | ordering, multiple_choice, guided_exercise |
| `gestao_tempo_replaneje_sem_perder_o_objetivo` | 1 | Adaptar um planejamento após imprevistos mantendo o objetivo principal. | guided_exercise, branching_scenario |
| `gestao_estresse_o_que_esta_me_estressando` | 2 | Distinguir causas de pressão, sinais de sobrecarga e ações possíveis, sem interpretações diagnósticas. | classification, guided_exercise |
| `gestao_estresse_escolha_sua_estrategia` | 2 | Responder de forma ponderada a uma situação de pressão e encaminhar esclarecimentos. | multiple_choice, ordering, guided_exercise |
| `gestao_estresse_o_que_voce_pode_mudar` | 2 | Distinguir controle e influência para direcionar esforços e comunicar mudanças necessárias. | classification, multiple_choice, guided_exercise |
| `gestao_estresse_um_imprevisto_varias_decisoes` | 2 | Reconhecer limites de capacidade e negociar prioridades, recursos e condições de trabalho. | guided_exercise, branching_scenario |
| `comunicacao_quem_entendeu_o_que` | 2 | Reconhecer ambiguidades e escrever solicitações com contexto, ação e prazo. | classification, guided_exercise |
| `comunicacao_reescreva_a_mensagem` | 2 | Praticar escuta ativa, perguntas abertas e confirmação de entendimento antes de sugerir soluções. | multiple_choice, guided_exercise |
| `comunicacao_falar_ouvir_e_confirmar` | 2 | Transferir responsabilidades e confirmar o entendimento para reduzir falhas e retrabalho. | ordering, guided_exercise |
| `comunicacao_mesma_mensagem_publicos_diferentes` | 2 | Comunicar impacto e incertezas de forma compreensível a públicos diferentes. | guided_exercise, branching_scenario |
| `motivacao_o_que_me_move` | 2 | Reconhecer razões pessoais e benefícios concretos que dão sentido ao desenvolvimento. | guided_exercise |
| `motivacao_transforme_o_objetivo_em_metas` | 2 | Transformar um objetivo amplo em pequenas ações que caibam na rotina. | guided_exercise, planning |
| `motivacao_quando_a_motivacao_diminui` | 2 | Revisar expectativas, reconhecer progresso e ajustar a continuidade de uma prática. | multiple_choice, guided_exercise |
| `motivacao_do_plano_a_persistencia` | 2 | Analisar evidências e decidir com autonomia entre persistir, adaptar, pausar ou encerrar um objetivo. | guided_exercise, branching_scenario |
| `assertividade_passivo_agressivo_ou_assertivo` | 2 | Reconhecer comunicação passiva, agressiva e assertiva e expressar limites com respeito. | classification, guided_exercise |
| `assertividade_monte_sua_resposta` | 2 | Comunicar limites de forma direta e respeitosa, sem exigir justificativas pessoais. | guided_exercise |
| `assertividade_dizer_o_que_penso_sem_ferir_o_outro` | 2 | Apresentar uma discordância com argumentos concretos e sustentar o diálogo diante de resistência. | ordering, guided_exercise |
| `assertividade_uma_semana_varios_desafios` | 2 | Comunicar limites e negociar acordos diante de conflito e resistência. | guided_exercise, branching_scenario |

São três atividades de tipo principal guided_exercise, quatro planning, quatro multiple_choice, quatro classification, três ordering e seis branching_scenario. Cada atividade pode combinar tipos de etapa. Os códigos anteriores são preservados mesmo quando o título muda; clientes devem exibir `title`, sem inferi-lo pelo código.

### Conteúdo implementado

Comprometimento trabalha definição de entrega, antecipação de dependências, negociação de compromissos concorrentes e responsabilidade diante de falhas. Gestão de Estresse distingue pressão, sinais percebidos e ações, exercita pausa e esclarecimento, controle/influência e negociação de capacidade. Comunicação trabalha ambiguidades, escuta, confirmação de entendimento e comunicação de incerteza para públicos diferentes. Motivação trabalha significado, pequenas ações, continuidade sustentável e revisão de objetivos. Assertividade trabalha reconhecimento de formas de comunicação, recusa respeitosa, discordância e negociação de limites diante de resistência.

As decisões dos cinco novos cenários de nível 4 têm consequências específicas: atraso na correção/ausência de plano/dependência inviável; erro de sobrecarga/prioridade desalinhada/capacidade ainda insuficiente; incompreensão técnica/informação insuficiente/prazo desconhecido; esforço sem resultado/nova alternativa de baixo custo/estratégia parcialmente eficaz; reação defensiva/interrupções persistentes/negação do problema. Cada caminho exige uma ação adaptada e termina no fechamento comum e na reflexão final. O cenário de Gestão do Tempo foi mantido sem alteração.

## 10. ActivityContent, dependências e execução

O schema existente foi reutilizado sem alteração: schema_version=1, status=ready, introduction, completion_mode=required_steps, steps e final_reflection. Foram validados 24 conteúdos e 90 definições de etapas.

Níveis 1–3 usam três etapas obrigatórias cada. As seis atividades de nível 4 têm seis definições: contexto, decisão com três alternativas, três consequências condicionais e fechamento comum. Cada execução percorre quatro etapas, pois apenas uma consequência é alcançável. A consequência usa `requires=[{step_id: "decisao", option_id: "..."}]`; o fechamento depende de decisao sem option_id. A regra de ordem do motor exige concluir a consequência escolhida antes do fechamento. Todas as referências apontam para etapas anteriores e opções existentes; não há ciclos.

IDs de etapas são únicos dentro do conteúdo; IDs de opções/itens são únicos dentro de cada etapa. O tipo principal de cada atividade existe em seus steps. Escolhas têm três alternativas estáveis com feedback explicativo. Ordenações têm quatro ou cinco itens e uma sequência justificável no feedback. Planejamentos contêm itens concretos e slots, com referência de alocação.

| Tipo de etapa | Resposta existente | Validação e feedback |
|---|---|---|
| guided_exercise | `{type, text}` | Texto não vazio; agente da competência avalia pertinência à atividade e retorna feedback mais `passed`. |
| multiple_choice | `{type, option_id}` | Opção válida; retorna feedback predefinido da alternativa. |
| branching_scenario | `{type, option_id}` | Opção válida; habilita a consequência correspondente e retorna feedback. |
| classification | `{type, assignments: {item_id: category_id}}` | Todos os itens vinculados a categorias existentes; feedback de referência para comparar. |
| ordering | `{type, option_ids: [...]}` | Permutação de todos os IDs sem repetição; feedback com ordem justificada. |
| planning | `{type, allocations: {item_id: slot_id}}` | Todos os itens vinculados a slots existentes; feedback com um plano possível. |

Somente `guided_exercise` usa CrewAI: o agente recebe competência, atividade completa, enunciado, respostas anteriores e texto submetido. Se `passed=false`, a etapa não é persistida e pode ser tentada novamente; se `passed=true`, o fluxo de progresso existente salva a resposta. Classificação/ordenação/planejamento continuam validando formato e referências sem corrigir semanticamente o plano ou impor capacidade por slot. Feedbacks de referência seguem disponíveis. Gestão de Estresse aborda organização, prioridades, recursos e comunicação diante de pressão cotidiana, sem orientação médica, diagnóstico ou tratamento.

### ActivityAttempt e content_hash

A arquitetura permanece intacta: execution_state guarda schema_version, mode, activity_code, activity_version, content_hash, completed_steps, answers e reflections. O hash SHA-256 usa a representação JSON canônica do ActivityContent validado. Mesma versão/conteúdo produz o mesmo hash; divergência é recusada com 409. Não foi criado mecanismo de alteração de conteúdo durante uma tentativa.

`POST /recommendation-items/{item_id}/start` inicia em in_progress/0% ou retoma a tentativa ativa. Após conclusão ou abandono, iniciar de novo cria outra tentativa. O backend controla progresso e status; PATCH arbitrário de percentual e completion antecipado foram recusados com 409.

| Sequência | Percentuais observados | Conclusão |
|---|---|---|
| Três etapas dos níveis 1–3 | 0 → 33 → 67 → 100 | completed após a terceira resposta |
| Quatro etapas alcançáveis do nível 4 | 0 → 17 → 50 → 75 → 100 | completed após fechamento |

Antes da decisão, as três consequências ainda podem ser alcançadas, por isso o primeiro progresso é 17%. Ao escolher o ramo, duas saem do denominador. Todos os percursos permaneceram monotônicos. Repetir a mesma submissão retornou o mesmo estado/feedback; GET da tentativa e completion repetido preservaram o resultado.

## 11. Ambiente, comandos e publicação local

Toda interação com PostgreSQL usou `localhost:5432`, banco `softskills_ipip_complete_dev`. Não houve acesso a bancos remotos nem alteração de `.env`. A base configurada tinha 2 usuários, 1 run, 3 itens de recomendação e 2 tentativas; essas quantidades e os hashes integrais das tabelas de usuários, avaliações, respostas, resultados, scores, recomendações e tentativas foram preservados na publicação.

A validação principal vinculou a sessão de banco da API a uma transação externa com savepoints. Autenticação, cálculo, recomendação, execução e serialização foram os serviços reais. Os testes criaram somente um usuário próprio e seus dados dentro dessa transação. Ao encerrar o servidor de validação, os hashes completos das 20 tabelas voltaram aos valores anteriores, comprovando rollback sem resíduos. A publicação definitiva foi realizada depois, em transação separada, com verificações antes do commit e segundo seed idêntico.

Comandos efetivamente executados, a partir de `backend/` salvo indicação:

```bash
PYTHONPATH=. .venv/bin/python /tmp/softskills_content_validate.py
# TestClient + PostgreSQL; ao terminar as verificações abre Uvicorn em 127.0.0.1:8018.
# Frontend existente, em outro terminal, a partir de frontend/:
VITE_API_URL=http://127.0.0.1:8018 npm run dev -- --host 127.0.0.1 --port 5178 --strictPort
/usr/bin/google-chrome --headless=new --no-sandbox --disable-gpu --remote-debugging-port=9228 --user-data-dir=/tmp/softskills-content-chrome about:blank
node /tmp/softskills_content_ui.mjs
# Encerrado o servidor de validação, seu finally executou e conferiu o rollback.
PYTHONPATH=. .venv/bin/python /tmp/softskills_content_publish.py
.venv/bin/python -m pytest tests/test_assessments.py -k 'sessions_are_bound or answers_validate or cors or completion_rolls_back' -q
# Reprodução da falha em cópia de git archive HEAD, dentro de /tmp/softskills_content_original:
/home/davi-santos/Documentos/projetos/projeto-espelho/backend/.venv/bin/python -m pytest tests/test_assessments.py -k completion_rolls_back -q --tb=short
```

Também foram executados scripts Python via entrada padrão para validar o JSON/schema, enumerar perfis de respostas reais, registrar/conferir hashes e publicar duas vezes em SQLite vazio em memória. Nesse último caso, foram criadas exatamente 24 atividades e 24 vínculos; o segundo seed manteve todos os dados. Nenhum script ou novo teste foi adicionado ao repositório. Os scripts e relatórios de execução em `/tmp` são artefatos locais da sessão, não uma nova suíte permanente.

## 12. Execução real e integração

Foram concluídos 22 questionários de 50 respostas, com valores por traço selecionados para obter cobertura das 24 combinações competência/nível nas três recomendações reais. Um questionário foi usado antes da atualização para testar preservação; 21 perfis foram usados no catálogo corrente. Nenhum score sintético foi inserido, nenhuma resposta HTTP foi fabricada e nenhum algoritmo foi substituído.

| Verificação | Resultado executado |
|---|---|
| Catálogo corrente | 24 atividades; seis competências; quatro níveis; um candidato por combinação |
| Execuções pela API | 36 conclusões do catálogo corrente; 126 submissões válidas de etapas |
| Ramificações | 18/18 caminhos, três por cada um dos seis cenários |
| Versões antigas | Uma tentativa concluída preservada e outra iniciada antes da publicação concluída depois, com hash original |
| Persistência e retomada | GET após cada etapa e start repetido nas tentativas correntes preservaram ID/respostas |
| Feedback | Comparado ao texto da etapa e da opção do conteúdo retornado; todas as novas etapas têm feedback |
| Reflexão | Persistida na etapa final de todos os percursos |
| Conclusão e histórico | Todos os percursos em completed/100%, presentes no histórico; completion repetido idempotente |
| Scores | Hashes de AssessmentResultScore e AssessmentTraitScore iguais antes/depois de cada percurso |
| Integridade | Alteração de conteúdo na mesma versão recusada com 409; seed com título conflitante recusado sem sobrescrita |
| Atualização/idempotência | 24 disponíveis + 20 históricas; segundo seed sem diferenças |
| Rollback da validação | 20/20 hashes de tabelas restaurados |

Foram verificadas **542 recusas esperadas**: 163 respostas HTTP 400, 89 respostas 422, 254 respostas 409 e 36 respostas 404. Cobrem texto vazio, tipo incompatível, opção inexistente, ordenação com repetição/omissão, mapeamentos incompletos ou inválidos, etapa inexistente, envio fora de ordem, ramo não escolhido, conclusão antecipada, percentual manual, edição de resposta concluída, hash divergente e início de versão arquivada. Essas recusas são resultados esperados, não falhas da execução.

A interface existente foi executada com Chrome, Vite e API real. Foram mais **seis conclusões**, uma por tipo principal:

| Atividade pela interface | Tipo |
|---|---|
| Encontre um motivo significativo | guided_exercise |
| Elimine a ambiguidade | classification |
| Compromissos em conflito | multiple_choice |
| Feche o ciclo da comunicação | ordering |
| Antecipe os obstáculos | planning |
| Responsabilidade diante de uma falha — caminho C | branching_scenario |

Os controles reais enviaram respostas, mostraram feedback, recuperaram respostas após recarregar a página, salvaram a reflexão final e chegaram a 100%/histórico. O resultado da avaliação permaneceu idêntico e não houve exceção de execução no navegador. Não foram executadas todas as 24 atividades pela interface; a cobertura integral e os 18 ramos foram exercitados pela API. A interface não foi modificada.

## 13. Erros encontrados, testes existentes e limites

A incompatibilidade do seed com publicação de novas versões foi corrigida sem modificar motor, schemas ou recomendador. O conteúdo passou pelas validações sem exigir adaptações nesses componentes.

Na preparação dos scripts locais, foram corrigidas expectativas de validação: o início da avaliação retorna 201, e algumas etapas do conteúdo antigo preservado não têm feedback próprio. A comparação passou a exigir igualdade com o conteúdo efetivo, mantendo a exigência de feedback em todas as novas etapas. A instância de Vite foi reiniciada com a variável correta `VITE_API_URL`. As tentativas de validação que pararam antes do fim também confirmaram rollback.

Dos quatro testes existentes selecionados, **três passaram** (isolamento por usuário, relações/atomicidade das respostas e CORS). `test_completion_rolls_back_on_database_failure` falhou porque sua injeção de falha não produziu o RuntimeError esperado. O mesmo comando foi executado em uma cópia do código anterior obtida por `git archive HEAD`, e o teste apresentou a mesma falha. Portanto, é uma incompatibilidade preexistente do teste, não uma regressão do catálogo; o teste não foi alterado. A suíte histórica completa não foi executada porque inclui expectativas do questionário antigo de seis perguntas/quatro opções. A primeira execução no sandbox ficou sem avançar e foi interrompida; a execução local liberada terminou em 1,09 s. Houve avisos de depreciação de TestClient/httpx/AnyIO; nenhuma dependência foi alterada.

As validações históricas desta implementação não incluíram avaliação semântica das respostas, estudo pedagógico com participantes ou comprovação científica/psicométrica. A avaliação CrewAI das respostas abertas foi adicionada posteriormente; não altera a validade científica ou pedagógica dos instrumentos. As classificações, ordenações e planos continuam retornando critérios de referência e validando formato/identificadores, não julgamento automático de qualidade. As quatro atividades de Gestão do Tempo, inclusive suas características de feedback, foram preservadas por exigência do escopo.

## 14. Arquivos e comprovação de preservação

| Arquivo modificado | Motivo |
|---|---|
| app/seed_data/activities.json | Publicar instruções compatíveis com avaliação semântica nas 20 atividades de versão 3; preservar Gestão do Tempo |
| app/seed_activities.py | Publicar versões correntes e arquivar versões anteriores sem sobrescrever conteúdo ou referências |
| app/agents/agents.py, app/agents/tasks.py, app/agents/crew.py | Configurar seis avaliadores CrewAI, retorno estruturado e contexto integral da atividade |
| app/services/progress_service.py, app/schemas/progress.py | Avaliar respostas abertas, permitir nova tentativa e retornar feedback/resultado |
| README.md | Atualizar publicação, distribuição, execução e resultados da validação |
| docs/implementation/SoftSkills_Lab_Implementacao.md | Registrar diagnóstico, catálogo, objetivos, validações, preservação e limites |

Arquivos criados no repositório: nenhum. Arquivos removidos: nenhum. Os scripts auxiliares ficaram em `/tmp`.

Antes de qualquer edição, foram registrados hashes SHA-256 dos arquivos versionados nos dois repositórios e dos registros completos de Gestão do Tempo, usando JSON canônico com chaves ordenadas, UTF-8 e separadores compactos. Os quatro hashes abaixo são idênticos antes/depois:

| Código | SHA-256 do registro completo |
|---|---|
| `gestao_tempo_organize_o_seu_dia` | `277dbf407dc11d66537f44639f102e3c16d5153c88d7c3ec64510af54f4c390d` |
| `gestao_tempo_monte_sua_semana` | `e86704851aff73cafa9ff70ff89b740105682b6d2013c970ec8e7307511c186f` |
| `gestao_tempo_um_dia_com_prioridades_concorrentes` | `17c74c4a9ea3bc428e141937571d00c5b7b40e92cb171f1b8eae92f2768708c3` |
| `gestao_tempo_replaneje_sem_perder_o_objetivo` | `6d832804eaec450e28a5a27b97d78761e6f98f366297e3a502f47bb75516d7fe` |

A comparação dos arquivos confirmou alterações apenas nos quatro caminhos listados. Permaneceram idênticos o questionário/alternativas, seed da avaliação, schemas, models, migrations, cálculo do Big Five, matriz, normalização, faixas, recomendador, motor de execução, progresso, testes, dependências e todos os arquivos versionados do frontend. O código dos seeds `app/seed.py` e `app/core/development.py` também permaneceu idêntico. Na publicação local, os quatro registros completos de Gestão do Tempo no banco, inclusive timestamps, não mudaram.

## 15. Situação final

O catálogo está completo e publicado no banco local configurado, com 24 atividades disponíveis/prontas e executáveis. A base conserva 20 versões históricas inativas e todos os dados dos dois usuários existentes. Nenhuma configuração permanente foi alterada. Nenhum banco remoto foi acessado e não houve commit, push ou merge.

As limitações concretas são a falha preexistente de um teste histórico, documentada acima, e a imutabilidade das recomendações antigas: elas não migram automaticamente para novas versões. Tentativas já iniciadas continuam pelo histórico, enquanto novas avaliações geram recomendações do catálogo corrente. Não há outra pendência de implementação ou execução identificada para este catálogo.
