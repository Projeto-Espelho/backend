# SoftSkills Lab — Backend

A primeira versão oficial do produto é **Assessment Version 1**, com **50 perguntas IPIP → cinco traços Big Five → transformação matricial → seis soft skills → até três recomendações**. O scoring e o recomendador usam `v1`.

FastAPI, SQLAlchemy 2, PostgreSQL/Psycopg, Alembic, Pydantic e JWT. O [relatório técnico](docs/implementation/SoftSkills_Lab_Implementacao.md) contém arquitetura, fórmulas, matriz, contratos e resultados da validação. Os instrumentos anteriores eram protótipos de desenvolvimento e não integram o fluxo oficial; não há dispatch entre implementações antigas e atuais.

## Ambiente local

Na pasta `backend/`, utilize o ambiente virtual e configure as variáveis de PostgreSQL/JWT conforme `.env.example`. Preserve `.env` existente e não o versione.

```bash
source .venv/bin/activate
export POSTGRES_DB=softskills_ipip_dev
alembic upgrade head
python -m app.seed
alembic check
uvicorn app.main:app --reload
```

O banco **softskills_ipip_dev** foi criado limpo em **localhost:5432**, em 26/11/2026. Toda a cadeia de migrations e dois seeds foram executados. `.env` não foi alterado; a variável acima seleciona o banco no terminal atual. Nenhum banco remoto, Railway ou produção foi acessado. Não foi necessário executar DROP nem importar dados dos protótipos.

O seed completo cria/confere a avaliação e o catálogo existente em uma transação. Em banco limpo:

| Estrutura | Contagem |
|---|---:|
| Instrumento / versão publicada | 1 / 1, version=1 |
| Perguntas / alternativas | 50 / 250 |
| PersonalityTraits / QuestionTraits | 5 / 50 |
| QuestionCompetencies | 0 |
| Competências | 10: seis oficiais e quatro exclusivas do catálogo |
| Atividades | 36: uma ativa e 35 inativas |

A base fica sem usuários, sessões, respostas, resultados, recomendações ou tentativas de teste. Repetir o seed não duplica nem modifica uma definição idêntica. Divergências são recusadas, sem conversão ou remoção automática de dados. `python -m app.seed_assessment` publica apenas a avaliação; `python -m app.seed_activities` importa/confere o catálogo quando suas competências já existem.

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

O recomendador ordena por normalized_score crescente e desempata por comprometimento, gestao_tempo, gestao_estresse, comunicacao, motivacao e assertividade. Seleciona até três atividades ativas/prontas da mesma competência e exatamente do mesmo nível. Score 100 é elegível, com recommendation_score zero. Sem cobertura, passa à próxima competência; não há fallback entre níveis. A pontuação permanece `(100 - normalized_score) * weight`.

Runs são imutáveis por `(assessment_result_id, algorithm_version)`. POST repetido recupera a run, inclusive vazia. Prefere atividades inéditas quando disponíveis; prática não altera scores da avaliação.

**Pendência do catálogo:** a única atividade ativa é `resolucao_desafio_5_porques`, fora das seis competências oficiais. O retorno atual `items=[]` é esperado. Nenhuma atividade de Comprometimento foi criada, nenhum draft ativado e nenhum conteúdo pedagógico alterado.

## Validações e pendências

Passaram compileall, import, upgrade até b7e2f9016a43, dois seeds com igualdade de dados/IDs/timestamps, alembic check, startup real do Uvicorn, /health e OpenAPI. A API autenticada foi validada com casos neutro/extremos, completion, recomendação, recusa de seed divergente e rollback forçado. Dados temporários foram descartados ao final.

Os oito testes existentes de fronteiras dos níveis passaram. Os demais ainda contêm expectativas de protótipos descontinuados e não foram executados nem alterados. Nenhum teste novo foi criado.

Frontend e catálogo de atividades ficam para tarefas posteriores. A interface deverá usar 50 perguntas, cinco trait_scores, seis scores e tratar recomendações vazias como válidas. `IMPLEMENTACAO.md` e `RECOMENDACOES_E_PROGRESSO.md` são registros históricos, não contratos atuais. Sem merge, commit ou push nesta tarefa.
