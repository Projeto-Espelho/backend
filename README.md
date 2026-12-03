# SoftSkills Lab — Backend

A primeira versão oficial do produto é **Assessment Version 1**, com **50 perguntas IPIP → cinco traços Big Five → transformação matricial → seis soft skills → até três recomendações**. O scoring e o recomendador usam `v1`.

FastAPI, SQLAlchemy 2, PostgreSQL/Psycopg, Alembic, Pydantic e JWT. O [relatório técnico](docs/implementation/SoftSkills_Lab_Implementacao.md) contém arquitetura, fórmulas, matriz, contratos e resultados da validação. Os instrumentos anteriores eram protótipos de desenvolvimento e não integram o fluxo oficial; não há dispatch entre implementações antigas e atuais.

## Ambiente local

Na pasta `backend/`, utilize o ambiente virtual e configure as variáveis de PostgreSQL/JWT conforme `.env.example`. Preserve `.env` existente e não o versione.

```bash
source .venv/bin/activate
export POSTGRES_DB=softskills_ipip_complete_dev
alembic upgrade head
python -m app.seed
python -m app.seed  # confere idempotência
alembic check
uvicorn app.main:app --reload
```

O banco **softskills_ipip_complete_dev** foi criado limpo em **localhost:5432**, em 26/11/2026. Toda a cadeia de migrations e dois seeds foram executados. `.env` não foi alterado; a variável acima seleciona o banco no terminal atual. Nenhum banco remoto, Railway ou produção foi acessado. Não foi necessário executar DROP nem importar dados dos protótipos.

O seed completo cria/confere a avaliação e o catálogo oficial em uma transação. Em banco limpo:

| Estrutura | Contagem |
|---|---:|
| Instrumento / versão publicada | 1 / 1, version=1 |
| Perguntas / alternativas | 50 / 250 |
| PersonalityTraits / QuestionTraits | 5 / 50 |
| QuestionCompetencies | 0 |
| Competências | 6, compartilhadas pela avaliação e pelo catálogo |
| Atividades / ActivityCompetencies | 24 / 24 |
| Atividades ativas / prontas | 24 / 24 |
| Cobertura | 4 atividades por competência; 6 por nível |

A base fica sem usuários, sessões, respostas, resultados, recomendações ou tentativas de teste. Repetir o seed não duplica nem modifica uma definição idêntica. Divergências na mesma versão são recusadas, sem sobrescrita ou remoção de dados. `python -m app.seed_assessment` publica apenas a avaliação; `python -m app.seed_activities` importa/confere o catálogo quando as seis competências já existem. O seed exige exatamente uma atividade corrente por competência/nível, versão inteira positiva, active/ready e peso 1. Versões anteriores dos mesmos códigos são preservadas inativas; seus conteúdos e referências não são sobrescritos. Falta, duplicidade ou conteúdo inválido no JSON causam falha; dados persistidos conflitantes são recusados sem sobrescrita ou exclusão.

## Arquitetura e cálculo

- `assessment_definition.py`: único validador IPIP, com 50 questões obrigatórias/ativas, cinco alternativas por questão, um trait por questão e dez questões por trait.
- `assessment_scoring.py`: único scorer, com `SCORING_VERSION="v1"` e cálculos em Decimal.
- `assessment_levels.py`: regra compartilhada dos níveis.
- `recommendation_algorithm.py`: único recomendador, com `ALGORITHM_VERSION="v1"` e seis competências.

PersonalityTrait, QuestionTrait e AssessmentTraitScore continuam separados de Competency e AssessmentResultScore. A migration `b7e2f9016a43_ipip_personality_traits.py`, seus IDs e toda a cadeia anterior foram preservados. QuestionCompetency permanece no schema, sem participar do fluxo oficial.

```text
raw_trait = soma dos dez valores escolhidos                  # 10..50
normalized_trait = ((raw_trait - 10) / 40) * 100              # 0..100
centered_trait = (raw_trait - 30) / 20                        # [-1,1]
p = [centered(imaginacao), centered(conscienciosidade),
     centered(extroversao), centered(agradabilidade),
     -centered(estabilidade_emocional)]
latent = M × p
B = soma dos valores absolutos da linha de M
normalized_soft_skill = clamp(50 + 50 * (latent / B), 0, 100)
```

A matemática e a matriz foram mantidas. Imaginação é proxy operacional de O; N é o inverso de Estabilidade Emocional somente no vetor. Itens negativos já têm valores invertidos no JSON; `reverse_keyed` é metadado. Nenhuma segunda inversão é aplicada.

ROUND_HALF_UP: percentuais com duas casas; centralização e latente persistido com quatro. `AssessmentResultScore.raw_score` é o score latente da matriz.

| Faixa | Nível | Nome |
|---|---:|---|
| 0 ≤ score < 25 | 1 | Inicial |
| 25 ≤ score < 50 | 2 | Em desenvolvimento |
| 50 ≤ score < 75 | 3 | Intermediário |
| 75 ≤ score ≤ 100 | 4 | Avançado |

Os traços vêm do instrumento IPIP utilizado no projeto; as soft skills são índices inferidos pela matriz e sujeitos a validação empírica. Não constituem diagnóstico psicológico. Os percentuais usam limites teóricos, não percentis normativos.

## API e recomendação

| Método | Caminho | Contrato |
|---|---|---|
| GET | /assessments/active | Version 1, 50 questões e cinco opções por questão |
| POST | /assessments/start | Inicia a avaliação oficial, sem body |
| GET | /assessments/{session_id} | Retoma a sessão |
| POST | /assessments/{session_id}/responses | Salva question_id/option_id |
| POST | /assessments/{session_id}/complete | Persiste resultado, cinco traits e seis skills atomicamente |
| GET | /assessments/{session_id}/result | Retorna scoring_version=v1, cinco trait_scores e seis scores |
| POST/GET | /assessment-results/{result_id}/recommendations | Cria/recupera run imutável, algorithm_version=v1 |
| GET | /activities e /activities/{activity_id} | Catálogo ativo |
| POST | /recommendation-items/{item_id}/start | Inicia/retoma prática |
| GET | /activity-attempts e /activity-attempts/{attempt_id} | Histórico e retomada |
| POST | /activity-attempts/{attempt_id}/steps/{step_id} | Resposta tipada e progresso calculado pelo backend |

As rotas de avaliação, resultados e prática exigem JWT. O questionário não expõe score, value, trait ou reverse_keyed. O retorno das perguntas mantém id/code/text/sort_order/is_required e options id/text/sort_order. A submissão continua:

```json
{"responses":[{"question_id":"UUID","option_id":"UUID"}]}
```

`trait_scores` contém trait_id/code/name/raw_score/normalized_score/centered_score. `scores` contém competency_id/code/name/raw_score/normalized_score/level/level_number. A conclusão e os scores são gravados na mesma transação, com rollback completo em caso de falha.

O recomendador ordena por normalized_score crescente e desempata por comprometimento, gestao_tempo, gestao_estresse, comunicacao, motivacao e assertividade. Seleciona até três atividades ativas/prontas da mesma competência e exatamente do mesmo nível. Com o catálogo oficial íntegro, um resultado válido recebe três itens, inclusive se todos os scores forem 100 (Comprometimento, Gestão de Tempo e Gestão de Estresse, nível 4). Score 100 é elegível, com recommendation_score zero. Sem cobertura, passa à próxima competência; não há fallback entre níveis. A pontuação permanece `(100 - normalized_score) * weight`.

Runs são imutáveis por `(assessment_result_id, algorithm_version)`. POST repetido recupera a run, inclusive vazia. Prefere atividades inéditas quando disponíveis; com uma atividade por competência/nível, a repetição é permitida em uma nova avaliação no mesmo nível. Uma nova prática após conclusão cria outra tentativa. A prática não altera os scores de competências ou traits da avaliação.

## Catálogo e execução

O catálogo oficial contém exclusivamente Comprometimento, Gestão de Tempo, Gestão de Estresse, Comunicação, Motivação e Assertividade, nessa ordem. Cada competência tem uma atividade nos níveis 1–4. As quatro de Gestão do Tempo mantêm version=1 e conteúdo integralmente preservado; as 20 demais usam version=2. As 24 correntes usam is_active=true, content.status=ready e weight=1.0. A [tabela completa](docs/implementation/SoftSkills_Lab_Implementacao.md#9-catálogo-completo) inclui códigos, títulos, níveis, tipos e duração.

| Tipo principal | Atividades |
|---|---:|
| guided_exercise | 3 |
| planning | 4 |
| multiple_choice | 4 |
| classification | 4 |
| ordering | 3 |
| branching_scenario | 6 |

Em uma base vazia, são criadas 24 atividades. Ao atualizar a base oficial anterior, ficam 24 disponíveis e 20 versões históricas inativas, preservando IDs, conteúdo, hashes de tentativas e vínculos. Recomendações antigas continuam imutáveis: iniciar uma versão arquivada retorna 409; tentativas já iniciadas podem continuar pelo histórico. Novas avaliações recomendam as versões correntes.

ActivityContent mantém schema_version=1, introduction, steps, final_reflection e completion_mode=required_steps. Níveis 1–3 têm três etapas obrigatórias; nível 4 tem seis definições, das quais quatro são percorridas em cada ramo. As dependências `requires` referenciam etapas anteriores e opções válidas; todos os caminhos têm fechamento.

ActivityAttempt preserva execution_state, content_hash, completed_steps, answers e reflections. O backend calcula o progresso e conclui automaticamente após as etapas obrigatórias alcançáveis: 0→33→67→100 nas sequências de três etapas e 0→17→50→75→100 nos cenários ramificados. Não é possível definir o percentual manualmente. GET /activity-attempts retorna not_started, in_progress, completed, abandoned, resumo e atividades distintas concluídas por competência.

Respostas seguem o tipo da etapa: text, option_id, option_ids, assignments ou allocations. Feedback é predefinido; texto livre não recebe julgamento semântico. Classificação/ordenação/planejamento recebem referências para comparação; o backend valida itens, opções e formato, sem corrigir semanticamente o plano ou impor capacidade aos slots. As atividades de Gestão de Estresse tratam de organização cotidiana de pressão. Não incluem diagnóstico ou tratamento.

## Validações e limites

Em 03/12/2026, a API real com PostgreSQL local concluiu as 24 atividades correntes em 36 percursos, cobrindo os 18 caminhos ramificados e 126 etapas. Foram verificados respostas inválidas, ordem/dependências, feedback, reflexão, persistência, retomada, histórico e conclusão a 100%. Os scores de traits e competências permaneceram idênticos. A atualização preservou tentativas antigas e foi idempotente. A validação usou 22 avaliações completas com respostas reais, sem inserir scores sintéticos.

A interface existente concluiu mais seis atividades, cobrindo os seis tipos principais, com recarregamento, feedback e reflexão. A transação de validação foi revertida e conferida por hash das 20 tabelas. Depois, o catálogo foi publicado no banco local configurado (`softskills_ipip_complete_dev`): 24 disponíveis, 20 versões históricas inativas, usuários e seus dados preservados. Gestão do Tempo foi comparada por hash dos quatro registros completos e por igualdade das linhas do banco.

Três testes existentes passaram. Um teste histórico de injeção de falha no commit falhou também na cópia do código anterior, confirmando problema preexistente; a suíte histórica completa não foi executada. Não foram criados testes permanentes nem alterados frontend, dependências, avaliação, motor ou recomendador. O [relatório completo](docs/implementation/SoftSkills_Lab_Implementacao.md) registra comandos, catálogo, objetivos, hashes, erros e limites. Sem commit, push ou merge.
