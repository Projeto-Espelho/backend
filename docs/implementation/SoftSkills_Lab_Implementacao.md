# SoftSkills Lab — catálogo oficial e fluxo completo do backend

Relatório de implementação e validação em 26/11/2026, branch `feat/ipip-bigfive-softskills`. Trabalho exclusivo do backend; sem merge, commit ou push.

## 1. Estado anterior, resultado e escopo

A avaliação já estava consolidada em Assessment Version 1: 50 perguntas IPIP, cinco traits, seis soft skills, scoring_version=v1 e algorithm_version=v1. Essa arquitetura foi preservada integralmente nesta tarefa.

O catálogo anterior continha 36 atividades de nove competências: uma ativa/ready (`resolucao_desafio_5_porques`) e 35 drafts inativos. A única ativa estava fora das seis competências da avaliação, por isso uma RecommendationRun válida retornava items=[]. No seed completo anterior, a união entre catálogo e avaliação criava dez competências.

O catálogo final contém **24 atividades, seis competências, quatro níveis, exatamente uma por competência/nível, todas version=1, ativas, ready e com peso 1.0**. Há quatro atividades novas de Comprometimento, 20 atividades reescritas preservando os códigos das outras cinco competências e 16 registros legados removidos exclusivamente do JSON oficial. Nenhum DELETE foi adicionado ao runtime/seed.

```text
Assessment Version 1: 50 respostas IPIP
→ 5 PersonalityTraits / 5 AssessmentTraitScores
→ centralização e matriz
→ 6 AssessmentResultScores
→ 3 recomendações com catálogo íntegro
→ ActivityAttempt → etapas → 100% / completed → histórico
scoring_version = "v1"; algorithm_version = "v1"
```

As seis competências, na ordem de desempate, são Comprometimento (`comprometimento`), Gestão de Tempo (`gestao_tempo`), Gestão de Estresse (`gestao_estresse`), Comunicação (`comunicacao`), Motivação (`motivacao`) e Assertividade (`assertividade`). Avaliação, catálogo e progresso usam o mesmo escopo.

A matriz continua sendo a da seção 3.1, equação (2), do PDF de requisitos da macroentrega disponível na raiz do backend. As soft skills são índices inferidos pela matriz, sujeitos a validação empírica; a normalização usa limites teóricos, não percentis normativos. A presente tarefa não revisou perguntas, opções, pesos, cálculos ou interpretação do instrumento.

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

## 8. Seed oficial e recusa de conflitos

`python -m app.seed` chama seed_assessment e seed_activities na mesma transação. O primeiro já cria as seis competências oficiais; foi removida a criação redundante das nove competências antigas. A avaliação mantém seus UUID5, advisory lock transacional, lock da versão e regras de publicação, sem nenhuma alteração em seed_assessment.

`validate_catalog` confere a cobertura exata do produto cartesiano das seis competências × níveis 1–4, 24 códigos únicos, versão inteira 1, active=true, peso 1, ActivityContent válido/ready, completion_mode=required_steps e presença do tipo principal entre as etapas. Se faltar uma combinação, houver duplicidade, draft ou atividade inativa, o seed falha antes de criar atividades.

O seed de atividades bloqueia as linhas de competências/atividades, exige exatamente as seis competências ativas, recusa registros estranhos e usa UUID5 baseado em code/version. Para registros existentes, confere todos os campos sem sobrescrever. Cada atividade recebe exatamente um ActivityCompetency com peso 1.0; associações extras ou divergentes causam erro. Não há conversão de legado por título/legacy_key, exclusão, migração automática do banco antigo ou mutação de conteúdo usado por uma tentativa.

O banco de validação foi criado vazio. Reexecutar o seed na mesma definição mantém linhas, IDs e timestamps. Aplicar esse seed a um banco com o catálogo antigo é recusado; deve-se selecionar a nova base local.

## 9. Catálogo completo

Todas as linhas abaixo têm version=1 e weight=1.0. `estimated_minutes` é um inteiro dentro da faixa solicitada. A distribuição é exatamente quatro atividades por competência e seis por nível.

| code | title | competency | level | activity_type | estimated_minutes | active | ready |
|---|---|---|---:|---|---:|---|---|
| `comprometimento_o_que_eu_assumi` | O que eu assumi? | comprometimento | 1 | guided_exercise | 6 | true | true |
| `comprometimento_da_intencao_ao_combinado` | Da intenção ao combinado | comprometimento | 2 | planning | 9 | true | true |
| `comprometimento_compromissos_concorrentes` | Compromissos concorrentes | comprometimento | 3 | multiple_choice | 11 | true | true |
| `comprometimento_sustente_o_compromisso` | Sustente o compromisso sob pressão | comprometimento | 4 | branching_scenario | 14 | true | true |
| `gestao_tempo_organize_o_seu_dia` | Organize o seu dia | gestao_tempo | 1 | planning | 7 | true | true |
| `gestao_tempo_monte_sua_semana` | Monte sua semana | gestao_tempo | 2 | planning | 9 | true | true |
| `gestao_tempo_um_dia_com_prioridades_concorrentes` | Um dia com prioridades concorrentes | gestao_tempo | 3 | ordering | 11 | true | true |
| `gestao_tempo_replaneje_sem_perder_o_objetivo` | Replaneje sem perder o objetivo | gestao_tempo | 4 | branching_scenario | 14 | true | true |
| `gestao_estresse_o_que_esta_me_estressando` | O que está me estressando? | gestao_estresse | 1 | guided_exercise | 6 | true | true |
| `gestao_estresse_escolha_sua_estrategia` | Escolha sua estratégia | gestao_estresse | 2 | multiple_choice | 9 | true | true |
| `gestao_estresse_o_que_voce_pode_mudar` | O que você pode mudar? | gestao_estresse | 3 | classification | 11 | true | true |
| `gestao_estresse_um_imprevisto_varias_decisoes` | Um imprevisto, várias decisões | gestao_estresse | 4 | branching_scenario | 14 | true | true |
| `comunicacao_quem_entendeu_o_que` | Quem entendeu o quê? | comunicacao | 1 | classification | 6 | true | true |
| `comunicacao_reescreva_a_mensagem` | Reescreva a mensagem | comunicacao | 2 | guided_exercise | 9 | true | true |
| `comunicacao_falar_ouvir_e_confirmar` | Falar, ouvir e confirmar | comunicacao | 3 | ordering | 11 | true | true |
| `comunicacao_mesma_mensagem_publicos_diferentes` | Mesma mensagem, públicos diferentes | comunicacao | 4 | branching_scenario | 14 | true | true |
| `motivacao_o_que_me_move` | O que me move? | motivacao | 1 | guided_exercise | 6 | true | true |
| `motivacao_transforme_o_objetivo_em_metas` | Transforme o objetivo em metas | motivacao | 2 | planning | 9 | true | true |
| `motivacao_quando_a_motivacao_diminui` | Quando a motivação diminui | motivacao | 3 | multiple_choice | 11 | true | true |
| `motivacao_do_plano_a_persistencia` | Do plano à persistência | motivacao | 4 | branching_scenario | 14 | true | true |
| `assertividade_passivo_agressivo_ou_assertivo` | Passivo, agressivo ou assertivo? | assertividade | 1 | classification | 6 | true | true |
| `assertividade_monte_sua_resposta` | Monte sua resposta | assertividade | 2 | ordering | 9 | true | true |
| `assertividade_dizer_o_que_penso_sem_ferir_o_outro` | Dizer o que penso sem ferir o outro | assertividade | 3 | multiple_choice | 11 | true | true |
| `assertividade_uma_semana_varios_desafios` | Uma semana, vários desafios | assertividade | 4 | branching_scenario | 14 | true | true |

Distribuição por tipo principal (uma atividade pode conter etapas de outros tipos):

| activity_type | Atividades |
|---|---:|
| guided_exercise | 4 |
| planning | 4 |
| multiple_choice | 4 |
| branching_scenario | 6 |
| ordering | 3 |
| classification | 3 |

### Conteúdo novo de Comprometimento

| Nível | Conteúdo executável |
|---|---|
| 1 | Identificar o combinado, a entrega observável e uma próxima ação de até 15 minutos; três respostas textuais com feedback de referência. |
| 2 | Transformar “melhorar a apresentação” em entrega de cinco slides; alocar quatro ações em três momentos; registrar responsável, prazo, critérios e aviso de impedimento. |
| 3 | Resolver conflito entre revisão de orçamento e ajuda a uma colega; duas escolhas com três opções/feedback cada e uma comunicação final de proposta viável. |
| 4 | Relatório com tabela atrasada: negociar parcial, prazo ou fonte alternativa; cada decisão abre uma consequência própria; um novo imprevisto exige plano final e comunicação. |

### Conteúdo reaproveitado e legado removido

Foram preservados os 20 codes das atividades de Gestão de Tempo, Gestão de Estresse, Comunicação, Motivação e Assertividade, mantendo a correspondência de título/nível. Todos os 20 drafts receberam conteúdo executável novo: introdução, cenários, itens/opções, feedback, etapas e reflexão final. O código estável não implica reaproveitamento de conteúdo incompleto. A tabela acima identifica integralmente essas 20 atividades e as quatro novas de Comprometimento.

Os 16 codes abaixo saíram do seed oficial, quatro de cada competência legada. Isso representa substituição do arquivo de catálogo; nenhum banco anterior foi apagado ou convertido.

- `criatividade_inove_sob_restricoes`.
- `criatividade_mude_uma_regra`.
- `criatividade_tres_caminhos`.
- `criatividade_tres_solucoes`.
- `critico_compare_os_argumentos`.
- `critico_decisao_sob_incerteza`.
- `critico_fato_opiniao_ou_suposicao`.
- `critico_que_evidencia_falta`.
- `lideranca_divida_as_responsabilidades`.
- `lideranca_lidando_com_uma_crise_no_projeto`.
- `lideranca_o_grupo_esta_em_desacordo`.
- `lideranca_o_que_um_bom_lider_faria`.
- `resolucao_desafio_5_porques`.
- `resolucao_mapa_de_causas`.
- `resolucao_o_plano_parou_de_funcionar`.
- `resolucao_qual_solucao_escolher`.

## 10. ActivityContent, dependências e execução

O schema existente foi reutilizado sem alteração: schema_version=1, status=ready, introduction, completion_mode=required_steps, steps e final_reflection. Não há placeholders. Foram validados 24 conteúdos e 90 definições de etapas.

Níveis 1–3 usam três etapas obrigatórias cada. As seis atividades de nível 4 têm seis definições: contexto, decisão com três alternativas, três consequências condicionais e fechamento comum. Cada execução percorre quatro etapas, pois apenas uma consequência é alcançável. A consequência usa `requires=[{step_id: "decisao", option_id: "..."}]`; o fechamento depende de decisao sem option_id. A regra de ordem do motor exige concluir a consequência escolhida antes do fechamento. Todas as referências apontam para etapas anteriores e opções existentes; não há ciclos.

IDs de etapas são únicos dentro do conteúdo; IDs de opções/itens são únicos dentro de cada etapa. O tipo principal de cada atividade existe em seus steps. Escolhas têm três alternativas estáveis com feedback explicativo. Ordenações têm quatro itens e uma sequência justificável no feedback. Planejamentos contêm itens concretos e slots, com referência de alocação.

| Tipo de etapa | Resposta existente | Validação e feedback |
|---|---|---|
| guided_exercise | `{type, text}` | Texto não vazio; sem avaliação semântica ou certo/errado subjetivo. |
| multiple_choice | `{type, option_id}` | Opção válida; retorna feedback predefinido da alternativa. |
| branching_scenario | `{type, option_id}` | Opção válida; habilita a consequência correspondente e retorna feedback. |
| classification | `{type, assignments: {item_id: category_id}}` | Todos os itens vinculados a categorias existentes; feedback de referência para comparar. |
| ordering | `{type, option_ids: [...]}` | Permutação de todos os IDs sem repetição; feedback com ordem justificada. |
| planning | `{type, allocations: {item_id: slot_id}}` | Todos os itens vinculados a slots existentes; feedback com um plano possível. |

Não foram adicionados gabaritos, IA ou julgamentos automáticos. Classificação/ordenação/planejamento validam formato e referências; não corrigem semanticamente a resposta nem impõem capacidade por slot. Feedbacks explicam critérios para comparação pelo usuário. Gestão de Estresse aborda organização, prioridades, recursos e comunicação diante de pressão cotidiana, sem orientação médica, diagnóstico ou tratamento.

### ActivityAttempt e content_hash

A arquitetura permanece intacta: execution_state guarda schema_version, mode, activity_code, activity_version, content_hash, completed_steps, answers e reflections. O hash SHA-256 usa a representação JSON canônica do ActivityContent validado. Mesma versão/conteúdo produz o mesmo hash; divergência é recusada com 409. Não foi criado mecanismo de alteração de conteúdo durante uma tentativa.

`POST /recommendation-items/{item_id}/start` inicia em in_progress/0% ou retoma a tentativa ativa. Após conclusão ou abandono, iniciar de novo cria outra tentativa. O backend controla progresso e status; PATCH arbitrário de percentual e completion antecipado foram recusados com 409.

| Sequência | Percentuais observados | Conclusão |
|---|---|---|
| Três etapas dos níveis 1–3 | 0 → 33 → 67 → 100 | completed após a terceira resposta |
| Quatro etapas alcançáveis do nível 4 | 0 → 17 → 50 → 75 → 100 | completed após fechamento |

Antes da decisão, as três consequências ainda podem ser alcançadas, por isso o primeiro progresso é 17%. Ao escolher o ramo, duas saem do denominador. Todos os percursos permaneceram monotônicos. Repetir a mesma submissão retornou o mesmo estado/feedback; GET da tentativa e completion repetido preservaram o resultado.

## 11. Novo banco local, comandos e contagens

Antes de criar o banco foram impressos e verificados:

```text
HOST: localhost
PORT: 5432
CURRENT DATABASE: softskills
NEW LOCAL DATABASE: softskills_ipip_complete_dev
```

O engine foi conferido como local, sem parâmetros de conexão inesperados nem PGHOSTADDR externo. Executou-se `CREATE DATABASE "softskills_ipip_complete_dev"`; nenhum DROP. Não foi acessado Railway ou outro banco remoto. `.env` foi preservado; POSTGRES_DB foi definido temporariamente nos processos de validação.

```bash
export POSTGRES_DB=softskills_ipip_complete_dev
alembic upgrade head
python -m app.seed
python -m app.seed
alembic check
```

O upgrade aplicou a cadeia completa até `b7e2f9016a43`. O primeiro seed publicou Assessment Version 1 e criou as 24 atividades/24 associações. O segundo seed concluiu sem alterações: snapshot de **todas** as tabelas, incluindo IDs, conteúdo e timestamps, idêntico ao primeiro. `alembic check`: `No new upgrade operations detected.`

Contagens finais, após rollback de todos os dados manuais:

| Tabela/escopo | Quantidade |
|---|---:|
| assessment_instruments | 1 |
| assessment_versions | 1, version=1, published |
| questions / question_options | 50 / 250 |
| personality_traits / question_traits | 5 / 50 |
| question_competencies | 0 |
| competencies | 6, somente oficiais |
| activities / activity_competencies | 24 / 24 |
| activities active / ready | 24 / 24 |
| activities version=1 / weight=1 | 24 / 24 |
| Atividades por competência | 4 para cada uma das seis |
| Atividades por nível | 6 em cada nível 1–4 |
| users | 0 |
| assessment_sessions / assessment_responses | 0 / 0 |
| assessment_results | 0 |
| assessment_result_scores / assessment_trait_scores | 0 / 0 |
| recommendation_runs / recommendation_items | 0 / 0 |
| activity_attempts | 0 |

## 12. Validações manuais de recomendação

Os cenários abaixo usaram resultados sintéticos temporários autorizados para exercitar o recomendador. Não representam perfis necessariamente produzidos pela matriz (por exemplo, todos 100 simultaneamente). O fluxo end-to-end da seção seguinte calculou o resultado real a partir das 50 respostas.

| Cenário | Scores na ordem oficial | Recomendações na ordem de prioridade | recommendation_score |
|---|---|---|---|
| A — variados | 65, 15, 80, 40, 5, 90 | motivacao nível 1; gestao_tempo nível 1; comunicacao nível 2 | 95; 85; 60 |
| B — todos 50 | 50, 50, 50, 50, 50, 50 | comprometimento nível 3; gestao_tempo nível 3; gestao_estresse nível 3 | 50; 50; 50 |
| C — todos 100 | 100, 100, 100, 100, 100, 100 | comprometimento nível 4; gestao_tempo nível 4; gestao_estresse nível 4 | 0; 0; 0 |
| D — 10/20/30 | 10, 85, 90, 20, 30, 95 | comprometimento nível 1; comunicacao nível 1; motivacao nível 2 | 90; 80; 70 |

Todos retornaram exatamente três itens e algorithm_version=v1; POST repetido e GET retornaram a mesma run. O cálculo permaneceu need_score=100−normalized_score; recommendation_score=need_score×weight. Nenhuma alteração em recommendation_algorithm ou recommendation_service foi necessária.

A ausência de fallback foi confirmada passando ao algoritmo o perfil todos 50 com candidatos somente de nível 2: nenhum candidato foi aceito. Com o catálogo completo, cada combinação tem seu candidato exato. Após concluir Comprometimento/1, uma nova avaliação sintética no mesmo nível recomendou o mesmo code com motivo de repetição. Nova prática gerou nova tentativa sem alterar a anterior.

## 13. Validação end-to-end e dos seis tipos

A API foi exercitada por TestClient com PostgreSQL real e autenticação JWT real. Apenas a dependência de sessão de banco foi vinculada a uma transação externa com savepoints, permitindo descartar também dados de serviços que fazem commit. Não houve substituição do scorer, recomendador, autenticação ou motor de execução.

Fluxo completo validado:

1. POST /auth/register e POST /auth/login criaram usuário/token temporários.
2. GET /assessments/active retornou versão 1, 50 questões e cinco opções por questão.
3. POST /assessments/start e POST responses salvaram 50 respostas com valor final 3.
4. POST complete persistiu cinco traits (raw 30, normalized 50, centered 0) e seis skills (normalized 50, nível 3), scoring_version=v1.
5. POST recommendations gerou três itens na ordem Comprometimento, Gestão de Tempo, Gestão de Estresse.
6. Start da primeira recomendação criou/retomou a mesma tentativa ativa.
7. Respostas tipadas, feedbacks, completed_steps, answers e reflection foram persistidos; progresso 0/33/67/100.
8. Última etapa resultou em completed e completed_at; GET da tentativa e completion repetido confirmaram o estado.
9. GET /activity-attempts confirmou histórico, resumo e competências.

Depois, executaram-se **todas as 24 atividades** via start e submissões HTTP: 18 sequências dos níveis 1–3 e três caminhos para cada um dos seis cenários de nível 4, totalizando 36 percursos do catálogo. Somada a primeira tentativa end-to-end, foram **37 tentativas concluídas**. Todos os seis tipos de etapa receberam respostas válidas; os feedbacks retornados foram comparados aos textos predefinidos do conteúdo. Cada uma das 18 opções de ramificação terminou em 100%/completed, sem bloqueio de caminho.

| Tipo principal | Atividades verificadas | Percursos do catálogo concluídos |
|---|---:|---:|
| guided_exercise | 4 | 4 |
| planning | 4 | 4 |
| multiple_choice | 4 | 4 |
| classification | 3 | 3 |
| ordering | 3 | 3 |
| branching_scenario | 6 | 18 |
| **Total** | **24** | **36** |

### Histórico e integridade

A consulta final temporária retornou not_started=1, in_progress=1, completed=37 e abandoned=1. O registro not_started foi inserido manualmente com execution_state válido para conferir essa categoria, pois a rota start inicia diretamente em in_progress. As demais categorias vieram das operações de API. O resumo foi total_started=39, total_completed=37, completion_percentage=94.87; cada competência tinha quatro atividades distintas concluídas, sem contar repetições duas vezes.

Snapshots completos de AssessmentResultScore e AssessmentTraitScore foram comparados antes/depois da execução: nenhuma linha/campo mudou. O GET do resultado real também permaneceu idêntico. Hash consistente foi verificado em cada tentativa e uma cópia de estado com hash divergente foi recusada com 409.

Ao final, rollback da transação externa restaurou exatamente o snapshot do banco recém-semeado, incluindo timestamps, conteúdo e ausência de dados de usuários/prática. Scripts e relatórios auxiliares permaneceram apenas em /tmp.

### Recusas e verificações complementares

Foram recusadas 11 variações inválidas do catálogo: falta de combinação, cobertura duplicada, code duplicado, inactive, draft, peso diferente de 1, versão diferente de 1, dependência cíclica, opção inexistente em requires, step ID repetido e option ID repetido.

Seis conflitos persistidos temporariamente foram recusados pelo seed completo: título divergente, atividade inativa, peso divergente, competência extra, atividade extra e associação extra. Comparações antes/depois confirmaram que o seed não sobrescreveu nem apagou os registros conflitantes; cada experimento foi revertido por savepoint.

| Verificação | Resultado |
|---|---|
| Import da aplicação e compileall | Passaram |
| Migrations do zero | Passaram |
| Primeiro seed / segundo seed | Passaram, estado idêntico |
| alembic check | Limpo |
| FastAPI startup | TestClient e Uvicorn real passaram |
| GET /health | 200 |
| GET /openapi.json | 200, 37 caminhos |
| Quatro cenários de recomendação | Três itens em cada cenário |
| Seis tipos / 24 atividades / 18 caminhos ramificados | Todos concluídos |
| Histórico, repetição, content_hash | Passaram |
| Scores antes/depois da prática | Idênticos |
| Dados manuais após rollback | Nenhum |
| git diff --check | Limpo |

Não foram criados ou alterados testes automatizados, fixtures ou mocks no repositório. A suíte existente não foi executada nesta tarefa. Houve somente aviso de depreciação da integração TestClient/httpx, sem falha da validação; dependências permaneceram inalteradas.

## 14. Arquivos alterados e preservação

| Arquivo alterado | Mudança |
|---|---|
| app/core/development.py | Catálogo e progresso passam a usar exatamente as seis competências da avaliação; valores do instrumento/traits/competências da avaliação preservados. |
| app/seed.py | Remove a criação das competências legadas; chama avaliação e catálogo oficial; atualiza resumo. |
| app/seed_activities.py | Valida cobertura 24/6/4, conteúdo pronto, flags, peso, versão e conflitos; elimina conversão de legacy_key. |
| app/seed_data/activities.json | Substitui 36 registros antigos por 24 atividades executáveis. |
| README.md | Atualiza catálogo, banco, execução, recomendações e validações. |
| docs/implementation/SoftSkills_Lab_Implementacao.md | Este relatório completo, mantendo a documentação matemática da avaliação. |

**Arquivos criados no repositório: nenhum. Arquivos removidos do repositório: nenhum.** Os 16 registros removidos são entradas de JSON. Scripts manuais em /tmp não integram o repositório.

Comparação SHA-256 com o início desta tarefa confirmou preservação integral de assessment.json, assessment_definition.py, assessment_scoring.py, assessment_levels.py, seed_assessment.py, recommendation_algorithm.py, recommendation_service.py, progress_service.py, activity_execution.py, schemas, models (incluindo personality.py e ActivityAttempt), migrations (incluindo a dos traits), testes e .env. As únicas alterações de código fora do JSON foram as três listadas na tabela. Não houve mudança semântica de pergunta, opção, matriz, normalização, nível, Assessment Version ou scoring/algorithm version.

O frontend permaneceu sem alterações, confirmado no diff/status do seu repositório. Nenhum commit, push ou merge foi executado.

## 15. Pendências e uso da base

Não há pendência do catálogo ou do fluxo de backend solicitado. As 24 atividades estão executáveis e o recomendador tem cobertura completa. Integração do frontend, avaliação pedagógica com usuários e atualização dos testes históricos são trabalhos futuros, fora do escopo desta entrega. As durações são estimativas editoriais, ainda sem medição com usuários.

Para usar a base validada, definir `POSTGRES_DB=softskills_ipip_complete_dev` no terminal que inicia o backend. `.env` continua com sua configuração anterior; os bancos anteriores foram preservados. O seed não converte bancos antigos automaticamente. O Uvicorn temporário da validação foi encerrado após verificar startup/health/OpenAPI.
