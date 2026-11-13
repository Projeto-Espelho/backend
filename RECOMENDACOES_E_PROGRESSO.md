# Backend — recomendações V1, atividades e progresso

## 1. Resultado da implementação

Foi implementado o fluxo `AssessmentResult → RecommendationRun → RecommendationItem → Activity → ActivityAttempt → Progress`, preservando `route → service → repository → model → PostgreSQL`, os schemas Pydantic, UUIDs e JWT existentes. Nenhuma alteração no fluxo de autenticação ou cálculo da avaliação foi necessária.

Todas as operações novas exigem `get_current_user()`. O usuário vem exclusivamente do JWT. O cliente não informa scores, pesos, prioridade, versão do algoritmo nem proprietário. Recursos de outro usuário retornam `404`, assim como recursos inexistentes.

**O backend possui a infraestrutura completa do fluxo, mas o conteúdo inicial tem cobertura parcial:** somente “Desafio: 5 Porquês” dispõe de instruções existentes compatíveis e está ativo. O recomendador pode retornar menos de três itens.

Não foram criados, ampliados, reestruturados ou executados testes automatizados nesta etapa. Nenhum arquivo do frontend foi alterado. Não houve commit ou push.

## 2. Inventário de arquivos

Arquivos criados, todos dentro de `backend/`:

| Camada | Arquivos |
|---|---|
| Constantes | `app/core/development.py` |
| Schemas | `app/schemas/activity.py`, `app/schemas/recommendation.py`, `app/schemas/progress.py` |
| Repositories | `app/repositories/activity_repository.py`, `app/repositories/recommendation_repository.py`, `app/repositories/progress_repository.py` |
| Services | `app/services/activity_service.py`, `app/services/recommendation_service.py`, `app/services/recommendation_algorithm.py`, `app/services/progress_service.py` |
| Routes | `app/api/routes/activities.py`, `app/api/routes/recommendations.py`, `app/api/routes/activity_attempts.py` |
| Seed | `app/seed_activities.py`, `app/seed_data/activities_v1.json` |
| Migration | `alembic/versions/4c8e2a901b76_recommendation_and_progress_constraints.py` |
| Documentação | `RECOMENDACOES_E_PROGRESSO.md` |

Arquivos alterados:

- `app/core/errors.py`: adiciona `DevelopmentError` seguindo o tratamento de erros de negócio já utilizado.
- `app/main.py`: registra os três routers, o handler do novo erro e permite `PATCH` no CORS.
- `app/models/recommendation.py`: unicidade de resultado/versão do algoritmo em `RecommendationRun`.
- `app/models/progress.py`: constraint do intervalo de `progress_percent`.
- `README.md`: comandos e referência ao novo módulo.

Não foram alterados os models de avaliação/atividade/competência, os seeds anteriores, as migrations anteriores, os testes, suas configurações/dependências nem arquivos `.env`.

## 3. Schemas adicionados

| Arquivo | Schemas |
|---|---|
| `activity.py` | `ActivityCompetencySummary`, `ActivityCompetencyResponse`, `ActivityResponse` |
| `recommendation.py` | `RecommendationItemResponse`, `RecommendationRunResponse` |
| `progress.py` | `ActivityProgressUpdate`, `ActivityAttemptResponse`, `ProgressSummary`, `CompetencyProgressResponse`, `ActivityHistoryResponse` |

As respostas de atividade incluem título, descrição, instruções, dificuldade, duração, tipo, estado ativo, datas e vínculos com competências. Recomendações trazem esses dados aninhados e o motivo/prioridade. O histórico traz a atividade completa e a competência que originou a recomendação, quando houver.

`ActivityProgressUpdate` aceita apenas um inteiro de 0 a 100. Campos extras, strings numéricas, números fracionários e booleanos são rejeitados com `422`.

## 4. Responsabilidades das camadas

- `activity_repository`: catálogo ativo, detalhes, vínculos e candidatos do recomendador.
- `recommendation_repository`: ownership via resultado/sessão, consulta de run/itens e gravação atômica da run com seus itens.
- `progress_repository`: ownership das tentativas, locks, gravação, atividades concluídas e histórico do usuário.
- `activity_service`: consultas e serialização dos dados de atividades, com vínculos carregados em lote.
- `recommendation_algorithm`: regra V1 e seleção determinística centralizadas, sem SQL/HTTP.
- `recommendation_service`: coordena ownership, reutilização/geração e resposta da recomendação.
- `progress_service`: início, atualização, conclusão, abandono e resumo do histórico.

Foram reutilizados `get_result_scores`, `get_competency_by_id`, `SessionLocal`, `get_db`, `get_current_user` e `ensure_values` do seed existente. Não houve refatoração dos repositories anteriores.

## 5. Endpoints

Todos exigem `Authorization: Bearer TOKEN`.

| Método | Caminho | Responsabilidade |
|---|---|---|
| GET | `/activities` | Lista atividades ativas ligadas às competências deste módulo |
| GET | `/activities/{activity_id}` | Detalhes de uma atividade ativa; `404` para inativa/inexistente |
| POST | `/assessment-results/{result_id}/recommendations` | Gera ou reutiliza a recomendação V1 do próprio resultado |
| GET | `/assessment-results/{result_id}/recommendations` | Consulta a recomendação existente; não gera automaticamente |
| POST | `/recommendation-items/{item_id}/start` | Inicia ou retoma uma tentativa da atividade recomendada |
| GET | `/activity-attempts` | Histórico e resumo do próprio usuário |
| GET | `/activity-attempts/{attempt_id}` | Detalhes de uma tentativa do próprio usuário |
| PATCH | `/activity-attempts/{attempt_id}/progress` | Atualiza percentual; 100 também conclui |
| POST | `/activity-attempts/{attempt_id}/complete` | Conclui de forma idempotente |
| POST | `/activity-attempts/{attempt_id}/abandon` | Abandona de forma idempotente, preservando histórico |

POSTs deste módulo não exigem body. O PATCH exige `{ "progress_percent": 50 }`. Não existe parâmetro de usuário em body/query/path. Os POSTs retornam `200`, tanto na criação quanto na reutilização. Não foram criadas rotas de administração, edição/exclusão de atividades, `/recommendations/latest` ou `/progress` como alias.

**Identificadores:** `result_id` é `AssessmentResult.id`, o campo `id` da resposta da avaliação. Não é `assessment_id`, que no contrato existente identifica a sessão. `item_id` identifica `RecommendationItem`; `attempt_id` identifica `ActivityAttempt`; `activity_id` identifica o catálogo. Esses UUIDs não são intercambiáveis.

## 6. Regra exata do recomendador V1

Constantes em `app/services/recommendation_algorithm.py`:

```python
ALGORITHM_VERSION = "v1"
MAX_RECOMMENDATIONS = 3
MAX_NORMALIZED_SCORE = Decimal("100")
SCORE_PRECISION = Decimal("0.0001")
MAX_STORED_SCORE = Decimal("999999.9999")
```

Escopo de competências centralizado em `app/core/development.py`: `criatividade`, `resolucao`, `critico`. Competências fora dessa lista ou inativas não participam da seleção. Nenhuma nova competência é criada.

1. Busca o resultado ligado a uma sessão concluída pertencente ao usuário autenticado.
2. Se existe run para `(result_id, "v1")`, retorna a mesma run e os mesmos itens persistidos, sem recalcular.
3. Busca os `AssessmentResultScore` persistidos e mantém somente as competências ativas do escopo.
4. Valida percentuais finitos no intervalo de 0 a 100. Resultado sem nenhuma competência ativa do escopo retorna `409`.
5. Ordena competências por `normalized_score` crescente. Empates seguem `criatividade`, `resolucao`, `critico`, depois UUID.
6. Para cada competência, busca candidatos ativos com vínculo `ActivityCompetency`; descarta atividades já selecionadas nesta run.
7. Se há candidatas que o usuário nunca concluiu, usa apenas essas. Caso contrário, permite candidatas já concluídas como fallback.
8. Calcula o score de cada candidata e ordena por score decrescente, peso decrescente, título sem distinção de caixa e UUID crescente.
9. Escolhe somente a primeira candidata daquela competência. Define `priority` sequencial a partir de 1, atribui competência/motivo e continua até no máximo três itens.
10. Competências sem candidata são puladas. A V1 não completa vagas escolhendo várias atividades da mesma competência.

Fórmula:

```text
need_score = 100 - normalized_score
recommendation_score = need_score × ActivityCompetency.weight
```

Exemplo: score normalizado 35 → necessidade 65; peso 1 → recomendação 65; peso 0,8 → recomendação 52. O cálculo usa `Decimal`, com quatro casas decimais e arredondamento de metades para cima, conforme o `Numeric(10,4)` existente. Pesos devem ser positivos e finitos; score que exceda a precisão do banco resulta em `409` e nenhuma run parcial é salva.

**Prioridade de competência vem antes do peso entre competências.** A V1 não faz uma ordenação global de todas as atividades: uma atividade com score numérico menor pode ter prioridade maior por atender a competência com maior necessidade. Se a necessidade é zero, ainda pode existir recomendação de prática; o peso e os demais desempates determinam a seleção.

Uma atividade associada a múltiplas competências aparece no máximo uma vez, atribuída à primeira competência para a qual foi escolhida. Não há otimização combinatória para maximizar cobertura.

## 7. Atividades concluídas, runs e itens

Uma atividade é considerada já concluída se existe qualquer `ActivityAttempt` concluído do mesmo usuário para seu `activity_id`. Abandono e atividade em andamento não contam como conclusão. O histórico de outro usuário nunca participa desse filtro.

A preferência por inéditas e o fallback são aplicados aos candidatos ainda disponíveis depois de excluir os itens já escolhidos nesta run. O motivo do fallback informa que se trata de uma repetição sem alternativa inédita disponível naquela seleção.

`RecommendationRun` representa uma execução V1 sobre um resultado; grava resultado, versão e data. `RecommendationItem` guarda atividade, competência escolhida, prioridade, score e motivo. Exemplo de motivo:

> Resolução de Problemas Complexos foi priorizada por apresentar score normalizado de 35%.

Run e itens são salvos em uma única transação. A geração bloqueia a linha do resultado durante a seleção/criação; uma constraint única também protege contra duplicação. A constraint existente `(recommendation_run_id, activity_id)` impede itens repetidos. Falhas de persistência fazem rollback.

A run é um registro da seleção naquele momento: concluir atividades, editar o catálogo ou adicionar conteúdo depois **não recalcula** uma run existente. Se não existir nenhuma candidata, uma run com `items: []` também é persistida e reutilizada. Regeração explícita é uma evolução futura; nesta V1, um novo resultado permite uma nova seleção.

Consultar uma run histórica mantém os itens originalmente gravados, inclusive se uma atividade foi desativada depois; `activity.is_active` informa isso. Uma atividade desativada não pode ser iniciada. O catálogo normal só retorna atividades ativas.

## 8. Tentativas e transições de progresso

O início verifica a cadeia `RecommendationItem → RecommendationRun → AssessmentResult → AssessmentSession → user_id`. Também verifica atividade ativa, competência ativa dentro do escopo e existência do vínculo atividade/competência.

A tentativa nova recebe:

```text
user_id = current_user.id
activity_id = item.activity_id
recommendation_item_id = item.id
status = in_progress
progress_percent = 0
started_at = agora UTC
last_accessed_at = agora UTC
completed_at = null
```

Para evitar tentativas ativas duplicadas, o início bloqueia a linha do usuário e procura tentativa `not_started`/`in_progress` para a mesma atividade. Se existir, reaproveita seu ID, percentual e atribuição original; atualiza `last_accessed_at`. Isso funciona mesmo que a nova solicitação venha de outro item/run da mesma pessoa. Tentativa legada `not_started` é iniciada.

Se a tentativa anterior já terminou ou foi abandonada, um novo início pode criar outra tentativa, preservando a anterior. A idempotência de início cobre tentativas ativas; a repetição após encerrar é uma nova prática.

| Operação | Tentativa aberta | Já concluída | Já abandonada |
|---|---|---|---|
| PATCH 0–99 | Mantém `in_progress`, atualiza percentual e acesso | `409` | `409` |
| PATCH 100 | Conclui e preenche datas | Retorna a mesma tentativa, sem alterar datas | `409` |
| POST complete | Conclui com 100 e preenche datas | Retorna a mesma tentativa, sem alterar datas | `409` |
| POST abandon | Marca `abandoned`, preserva percentual e atualiza acesso | `409` | Retorna a mesma tentativa |

Atualizações bloqueiam a linha da tentativa. Percentual pode aumentar ou diminuir enquanto ela estiver aberta; nenhuma transição reabre uma tentativa encerrada. Concluir também preenche `started_at` se uma tentativa legada não o tiver. Atividades desativadas depois do início continuam no histórico e a tentativa aberta pode ser concluída ou abandonada.

## 9. Histórico e resumo por competência

`GET /activity-attempts` consulta apenas o usuário do JWT e agrupa tentativas em `not_started`, `in_progress`, `completed` e `abandoned`. Cada grupo está ordenado por data de criação decrescente e UUID. Não há consulta de histórico por `user_id` enviado pelo cliente.

Cada item contém ID da tentativa, ID da atividade, ID da recomendação de origem, competência de origem quando disponível, status, percentual, datas e detalhes da atividade. Atividades inativas continuam visíveis no histórico. Para tentativas sem recomendação, `recommendation_item_id` e a competência de origem podem ser nulos; os vínculos da atividade permanecem disponíveis.

Resumo:

```text
total_started = quantidade de in_progress + completed + abandoned
total_completed = quantidade de tentativas completed
completion_percentage = total_completed / total_started × 100
```

Se não existem tentativas iniciadas, retorna 0%. O percentual tem até duas casas decimais. Repetições contam como tentativas distintas no resumo; registros legados `not_started` não entram no denominador.

`competencies[].completed_activities` conta **atividades distintas concluídas** para cada uma das três competências, usando os vínculos atuais de `ActivityCompetency`. Repetir a mesma atividade não aumenta esse contador. Uma atividade multicompetência pode contribuir para mais de um contador; a soma não precisa ser igual a `total_completed`. As três competências cadastradas são retornadas mesmo quando o contador é zero.

## 10. Migration e integridade

Nova revisão: **`4c8e2a901b76`**, sucessora de `11bb873e237b`.

- `uq_recommendation_result_algorithm`: `UNIQUE(assessment_result_id, algorithm_version)` em `recommendation_runs`, para proteger a idempotência também no banco.
- `ck_activity_attempt_progress_range`: `CHECK(progress_percent >= 0 AND progress_percent <= 100)` em `activity_attempts`, para impedir percentuais inválidos independentemente da API.

Os models refletem essas constraints. Nenhuma tabela foi recriada. O downgrade remove somente essas duas constraints. Nenhuma migration antiga foi editada e nenhum dado é apagado/regravado automaticamente pela migration. Se outro ambiente já contiver duplicatas ou percentuais inválidos, o upgrade falhará e esses registros precisarão de revisão antes de reaplicar.

A unicidade de tentativas abertas foi resolvida pelo lock no início, sem nova constraint ou índice parcial. Escritas futuras que contornem esse serviço precisam respeitar a mesma regra; operações SQL externas não estão cobertas por essa garantia de aplicação.

## 11. Seed e origem do conteúdo

Comandos exatos, a partir de `backend/`:

```bash
source .venv/bin/activate
alembic upgrade head
python -m app.seed            # caso as três competências/avaliação ainda não existam
python -m app.seed_activities
```

O seed de atividades não cria competências. Usa as existentes pelo código e exige as três ativas. É transacional, reutiliza atividades compatíveis por UUID determinístico ou título, verifica vínculos e não duplica registros em reexecuções. O lock das competências em ordem fixa serializa chamadas concorrentes deste seed.

Não há sobrescrita silenciosa: conteúdo, estado ou associações incompatíveis fazem rollback com mensagem de conflito. Atividades de mesmo título ambíguas também exigem revisão. O seed pode preencher associações ausentes compatíveis, mas não remove associações nem reativa registros alterados externamente. Alterações editoriais futuras em registros já semeados precisam de uma atualização de dados deliberada; repetir o seed atual não publica conteúdo novo automaticamente.

Conteúdo reaproveitado do **histórico real do frontend, commit `2ad1b75`**, arquivos `src/pages/Recommendations.jsx` e `src/pages/Challenge.jsx`. O frontend não é dependência de execução do seed; os dados estão em JSON no backend.

| Atividade | Competência | Peso | Dificuldade | Minutos | Estado |
|---|---|---|---|---|---|
| Desafio: 5 Porquês | `resolucao` | 1 | Iniciante | 10 | Ativa, descrição e cinco passos originais |
| Mapa de Causas | `resolucao` | 1 | Intermediário | 15 | Inativa, descrição/instruções pedagógicas pendentes |
| Três Soluções | `criatividade` | 1 | Intermediário | 10 | Inativa, descrição/instruções pedagógicas pendentes |

Os dois registros incompletos têm `instructions: null` e a descrição administrativa “Conteúdo demonstrativo pendente de definição pela equipe.” Essa descrição não representa conteúdo educacional. `activity_type` é `guided_exercise` para 5 Porquês e nulo nos registros incompletos.

**Pensamento crítico (`critico`) ainda não tem atividade compatível existente.** Não foi inventado um conteúdo para preencher essa lacuna. Com o seed atual, uma avaliação com as três competências gera uma recomendação: 5 Porquês. A equipe precisa completar as duas atividades inativas e definir uma para pensamento crítico para alcançar cobertura das três competências.

## 12. Exemplos de requests e responses

Exemplos ilustrativos; substitua os UUIDs pelos IDs reais. As respostas abaixo mostram recortes dos campos principais; os schemas completos estão em `/docs` e `/openapi.json`. Os exemplos não representam dados pessoais nem resultados criados durante esta tarefa.

### Consultar catálogo

```http
GET /activities
Authorization: Bearer TOKEN
```

```json
[
  {
    "id": "UUID_ATIVIDADE",
    "title": "Desafio: 5 Porquês",
    "description": "Escolha um problema real que você enfrentou recentemente e pergunte “por quê?” cinco vezes, aprofundando-se cada vez mais até chegar na causa raiz do problema.",
    "instructions": "1. Descreva o problema em uma frase.\n2. Pergunte “por quê?” e anote a resposta.\n3. Repita o processo mais quatro vezes.\n4. Identifique a causa raiz.\n5. Pense em possíveis soluções.",
    "difficulty": "Iniciante",
    "estimated_minutes": 10,
    "activity_type": "guided_exercise",
    "is_active": true,
    "competencies": [
      {"competency": {"id": "UUID_COMPETENCIA", "code": "resolucao", "name": "Resolução de Problemas Complexos"}, "weight": 1.0}
    ]
  }
]
```

`GET /activities/{activity_id}` retorna o mesmo objeto individual. Atividade inativa ou ID inexistente: `404 {"detail":"Activity not found"}`.

### Gerar ou consultar recomendação

```http
POST /assessment-results/UUID_RESULTADO/recommendations
Authorization: Bearer TOKEN
```

```json
{
  "id": "UUID_RUN",
  "assessment_result_id": "UUID_RESULTADO",
  "algorithm_version": "v1",
  "generated_at": "2026-11-12T15:00:00Z",
  "items": [
    {
      "id": "UUID_ITEM",
      "priority": 1,
      "recommendation_score": 65.0,
      "reason": "Resolução de Problemas Complexos foi priorizada por apresentar score normalizado de 35%.",
      "competency": {"id": "UUID_COMPETENCIA", "code": "resolucao", "name": "Resolução de Problemas Complexos"},
      "activity": {"id": "UUID_ATIVIDADE", "title": "Desafio: 5 Porquês", "difficulty": "Iniciante", "estimated_minutes": 10, "is_active": true}
    }
  ]
}
```

A propriedade `activity` real traz também descrição, instruções, tipo, datas e vínculos, como no catálogo. `GET` na mesma URL consulta a run; retorna `404` se ela ainda não tiver sido gerada. Repetir o `POST` preserva os IDs. Outro usuário recebe `404` tanto no GET quanto no POST.

### Iniciar atividade

```http
POST /recommendation-items/UUID_ITEM/start
Authorization: Bearer TOKEN
```

```json
{
  "id": "UUID_TENTATIVA",
  "activity_id": "UUID_ATIVIDADE",
  "recommendation_item_id": "UUID_ITEM",
  "competency": {"id": "UUID_COMPETENCIA", "code": "resolucao", "name": "Resolução de Problemas Complexos"},
  "status": "in_progress",
  "progress_percent": 0,
  "started_at": "2026-11-12T15:01:00Z",
  "completed_at": null,
  "last_accessed_at": "2026-11-12T15:01:00Z"
}
```

A resposta completa inclui `created_at`, `updated_at` e `activity` aninhada. Repetir enquanto a tentativa estiver aberta retorna o mesmo ID.

### Atualizar e concluir

```http
PATCH /activity-attempts/UUID_TENTATIVA/progress
Authorization: Bearer TOKEN
Content-Type: application/json

{"progress_percent": 50}
```

Retorna a tentativa com `status: "in_progress"`, `progress_percent: 50` e acesso atualizado.

```http
POST /activity-attempts/UUID_TENTATIVA/complete
Authorization: Bearer TOKEN
```

```json
{
  "id": "UUID_TENTATIVA",
  "status": "completed",
  "progress_percent": 100,
  "completed_at": "2026-11-12T15:11:00Z",
  "last_accessed_at": "2026-11-12T15:11:00Z"
}
```

O restante do objeto da tentativa também é retornado. Repetir preserva `completed_at`. `PATCH` com 100 tem o mesmo efeito. `PATCH` com 50 depois da conclusão retorna `409`.

### Abandonar

```http
POST /activity-attempts/UUID_TENTATIVA/abandon
Authorization: Bearer TOKEN
```

Retorna a mesma tentativa com `status: "abandoned"`, percentual preservado e acesso atualizado. Repetir mantém o resultado; não apaga dados.

### Histórico

```http
GET /activity-attempts
Authorization: Bearer TOKEN
```

Exemplo de usuário sem tentativas:

```json
{
  "not_started": [],
  "in_progress": [],
  "completed": [],
  "abandoned": [],
  "summary": {"total_started": 0, "total_completed": 0, "completion_percentage": 0.0},
  "competencies": [
    {"id": "UUID_CRIATIVIDADE", "code": "criatividade", "name": "Criatividade, Originalidade e Iniciativa", "completed_activities": 0},
    {"id": "UUID_RESOLUCAO", "code": "resolucao", "name": "Resolução de Problemas Complexos", "completed_activities": 0},
    {"id": "UUID_CRITICO", "code": "critico", "name": "Pensamento Crítico e Inovação", "completed_activities": 0}
  ]
}
```

Com cinco tentativas iniciadas e três concluídas, o resumo seria `total_started: 5`, `total_completed: 3`, `completion_percentage: 60.0`; os arrays conteriam objetos completos de tentativa.

## 13. Pendências e limitações

- **Conteúdo:** falta uma atividade compatível com `critico`; Mapa de Causas e Três Soluções precisam de descrição/instruções antes de ativação. Não houve uso do documento externo nem criação de novas competências.
- **Incompatibilidade atual do frontend:** seus metadados/mocks usam `conscienciosidade`, `extroversao` e `neuroticismo`, enquanto este backend mantém exclusivamente `criatividade`, `resolucao`, `critico`. Nenhuma equivalência automática foi criada. A equipe precisa resolver essa diferença antes de integrar as telas.
- **Contrato futuro do frontend:** o código atual menciona `/recommendations`, `/activities/{id}/start` e `/activities/{id}/complete`, além de `duration`/`steps` e feedback. O contrato deste módulo usa resultado → item → tentativa, `estimated_minutes` e `instructions` textual. A futura integração deverá consumir esses IDs e contratos corretamente.
- **Feedback/checklist:** `ActivityAttempt` não tem campos de reflexão, avaliação de dificuldade ou marcação individual de passos. Esta entrega persiste percentual/status, não feedback. Acrescentar esses recursos exige decisão de produto e modelagem posterior.
- **Snapshot:** run/itens preservam scores/prioridades/motivos, mas os dados descritivos das atividades e os vínculos de competências são lidos do catálogo atual, pois os models não armazenam cópias históricas desses conteúdos.
- **Abandono:** não existe `abandoned_at`; o horário da transição fica em `last_accessed_at`/`updated_at`, sem nova coluna.
- **Catálogo:** não há código natural único para atividades; o seed usa UUID determinístico, reaproveitamento por título e verificação de conflitos. Não foi criado painel ou endpoint de edição.
- **Regeneração:** não há atualização de run existente, refresh automático ou endpoint de “última recomendação”. Uma nova avaliação gera outro resultado e pode gerar nova run.
- **Volume:** catálogo e histórico ainda não são paginados. Isso pode ser adicionado quando necessário sem alterar a regra V1.
- **Estados legados:** a API admite os quatro estados documentados; não foi criada uma migração de saneamento de possíveis valores arbitrários gravados diretamente no banco.
- **Percentual de atividade:** é progresso informado pelo usuário validado na API; não é medição de competência, e concluir atividade não altera os scores oficiais da avaliação.

Nenhuma parte da infraestrutura solicitada exigiu alteração significativa da arquitetura. A cobertura pedagógica completa ficou pendente por ausência de conteúdo existente, conforme a restrição de não inventá-lo. Os endpoints opcionais de abandono e resumo por competência foram implementados; o endpoint opcional de última recomendação ficou fora.

## 14. Verificações desta entrega

- Imports e sintaxe verificados com `compileall` e importação do FastAPI.
- OpenAPI gerado com os dez endpoints novos e seus schemas.
- Inicialização real do Uvicorn concluída.
- Nova migration aplicada no PostgreSQL local; `alembic check` não detectou operações pendentes entre models e banco.
- Seed executado duas vezes; três atividades e três vínculos, uma atividade ativa e duas inativas, mantendo as três competências existentes.
- Hashes dos arquivos protegidos comparados: frontend, migrations antigas e testes/dependências existentes sem alterações.
- Nenhuma suíte automatizada criada, configurada, ampliada ou executada. A validação funcional completa de ownership, concorrência e transições fica para a etapa separada solicitada.
- Sem commit, push ou alteração de `.env`.
