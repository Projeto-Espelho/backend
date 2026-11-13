# SoftSkills Lab — Backend

FastAPI + SQLAlchemy 2.x + Psycopg 3 + PostgreSQL 17 + Alembic. A organização continua `route → service → repository → model → banco`, com schemas Pydantic e autenticação JWT.

O fluxo implementado é cadastro/login → questionário autenticado → sessão → respostas → cálculo → resultado persistido → recomendação → atividade → progresso. A API não usa prefixo `/api/v1`.

## Executar

A partir de `backend/`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env # somente se ainda não houver .env; preserve a configuração existente
```

Configure `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT`, `JWT_SECRET_KEY` (segredo aleatório), `JWT_ALGORITHM` e `ACCESS_TOKEN_EXPIRE_MINUTES`. O host do PostgreSQL segue `localhost`, como na implementação original. `CORS_ORIGINS` aceita origens separadas por vírgula e tem padrão `http://localhost:5173`. Não use o segredo de exemplo fora do desenvolvimento e não versione `.env`.

```bash
docker compose up -d
alembic upgrade head
python -m app.seed
python -m app.seed_activities # bootstrap V1, somente antes de enriquecer o catálogo com V2
python -m app.seed_assessment_v2
python -m app.seed_activities_v2
uvicorn app.main:app --reload
```

API: `http://localhost:8000`; documentação interativa: `http://localhost:8000/docs`.

## Seed

`python -m app.seed` usa `app/seed_data/assessment_v1.json`, uma cópia exata dos textos, competências, alternativas e valores do frontend original. Cria 3 competências, 1 instrumento, versão 1 publicada, 6 perguntas obrigatórias, 24 opções e 6 associações de peso 1, sem inversão.

O comando é transacional e idempotente: reutiliza registros compatíveis e preserva seus IDs. Conflitos com dados existentes causam rollback, sem sobrescrever uma avaliação publicada. O script não publica versões aposentadas nem altera o conteúdo de versões publicadas. Não há inserts em migrations.

## Endpoints do fluxo

Todas as rotas `/assessments` exigem `Authorization: Bearer TOKEN`.

| Método | Caminho | Uso |
|---|---|---|
| POST | `/auth/register` | Cadastro existente |
| POST | `/auth/login` | Login JSON `{email, password}` |
| GET | `/users/me` | Usuário autenticado |
| GET | `/assessments/active` | Versão publicada e perguntas/opções ordenadas, sem valores internos |
| POST | `/assessments/start` | Cria sessão para o usuário do JWT; sem body |
| GET | `/assessments/{session_id}` | Retoma a versão e as respostas da sessão |
| POST | `/assessments/{session_id}/responses` | Valida e grava/atualiza respostas |
| POST | `/assessments/{session_id}/complete` | Calcula, persiste e conclui |
| GET | `/assessments/{session_id}/result` | Consulta o resultado persistido |

Respostas são enviadas como:

```json
{
  "responses": [
    {"question_id": "UUID da pergunta", "option_id": "UUID da opção"}
  ]
}
```

Campos extras (incluindo `score`) são rejeitados. O lote deve conter pelo menos uma resposta; para uma pergunta opcional sem escolha não é necessário enviar um lote vazio. O envio parcial mantém as outras respostas. Duplicatas no mesmo lote são rejeitadas. O endpoint valida todos os itens antes de gravar. Sessões encerradas não aceitam novas respostas/finalizações (`409`); para recuperar uma conclusão já salva, use `GET .../result`. Sessão inexistente ou de outro usuário retorna `404`.

O resultado inclui `id`, `assessment_id` (ID da sessão), `completed_at`, `scoring_version`, `focus_competency_id` e `scores` com `competency_id`, `code`, `name`, `raw_score`, `normalized_score`, `level` e `level_number`.

## Catálogo

Rotas adicionadas, todas autenticadas:

- `POST /question-options`
- `GET /question-options/question/{question_id}`
- `GET /question-options/{option_id}`
- `POST /question-competencies`
- `GET /question-competencies/question/{question_id}`

Criação de opção: `{question_id, label, value, sort_order}`. `label` é aparado e não pode ficar vazio; limite de 150 caracteres; `value` é inteiro; `sort_order > 0`. Respostas HTTP não expõem `value`, inclusive na consulta do catálogo.

Associação: `{question_id, competency_id, weight: 1, reverse_scored: false}`. Peso positivo, até quatro casas decimais, conforme a precisão do banco. Questão e competência devem existir; duplicatas retornam `409`.

Questões, opções e associações só podem ser acrescentadas em versões `draft`, para que uma avaliação publicada não mude enquanto alguém responde. As demais rotas de catálogo preexistentes foram mantidas. Não foi criado um sistema de administração/roles nem um endpoint de publicação: o instrumento inicial é publicado pelo seed.

## Cálculo v1

Para cada pergunta, o backend lê `QuestionOption.value`, mínimo e máximo das opções e os vínculos `QuestionCompetency`. O valor efetivo de uma questão invertida é `mínimo + máximo − valor`. Cada competência acumula os valores efetivos, mínimos e máximos ponderados pelo peso do vínculo.

```text
raw_score = soma(valor_efetivo × peso)
normalized_score = arredondar(100 × (raw_score − soma(mínimo × peso))
                                  / (soma(máximo × peso) − soma(mínimo × peso)))
```

O arredondamento é para inteiro, com metades para cima, reproduzindo o `Math.round` do protótipo para percentuais não negativos. Com a escala 0..3 e peso 1, `5/6` resulta em **83%**, e não 83,33%. Os níveis são Inicial (0–24), Em desenvolvimento (25–49), Intermediário (50–74), Avançado (75–100). Não há cálculo de pontuação, nível ou foco no frontend.

Uma pergunta opcional não respondida contribui o mínimo efetivo (0% da sua faixa), inclusive se invertida. Questões sem opções/competências ou com escala constante são configurações inválidas. O seed não tem questões opcionais nem invertidas. A ordem inicial e o desempate do foco preservam o protótipo: criatividade, resolução e pensamento crítico. Novos códigos ficam depois, em ordem alfabética. Foco significa apenas menor pontuação, sem gerar recomendações.

A versão ativa é a versão `published` de instrumento ativo com publicação mais recente (desempate: número de versão e UUID). Sessões já iniciadas permanecem ligadas à sua versão original. Se futuramente houver múltiplos instrumentos simultâneos, será necessário definir a seleção de instrumento no produto.

A gravação de respostas e a conclusão bloqueiam a linha da sessão (`SELECT FOR UPDATE` em PostgreSQL). Resultado, três pontuações do seed, status e data de conclusão são gravados na mesma transação; falhas causam rollback.

## Testar

```bash
pip install -r requirements-dev.txt
python -m pytest -q
TEST_POSTGRES=1 python -m pytest -q
```

A execução padrão usa SQLite em memória com foreign keys. A segunda usa a conexão do `.env`, cria um schema PostgreSQL temporário exclusivo por teste, aplica as migrations reais e remove apenas esse schema ao terminar. O usuário do banco deve poder criar schemas. A concorrência de finalizações só é testada no PostgreSQL.

Cobertura: login/cadastro, JWT ausente/inválido/expirado, proprietário da sessão, outra versão, opção de outra pergunta, lotes inválidos atômicos, atualização de resposta, respostas obrigatórias, persistência, rollback, pesos/inversão, arredondamento/níveis, seed idempotente, CORS, catálogo e conclusão concorrente.

## Recomendações, atividades e progresso

O módulo backend usa as três competências existentes (`criatividade`, `resolucao`, `critico`) e exige JWT em todos os endpoints. O recomendador V1 usa os scores persistidos, prioriza os menores percentuais e seleciona no máximo uma atividade por competência, até três itens.

```text
need_score = 100 - normalized_score
recommendation_score = need_score × ActivityCompetency.weight
```

Rotas principais:

- `GET /activities` e `GET /activities/{activity_id}`.
- `POST` e `GET /assessment-results/{result_id}/recommendations`.
- `POST /recommendation-items/{item_id}/start`.
- `GET /activity-attempts` e `GET /activity-attempts/{attempt_id}`.
- `PATCH /activity-attempts/{attempt_id}/progress` com `{"progress_percent": 50}`.
- `POST /activity-attempts/{attempt_id}/complete` e `/abandon`.

A revisão `4c8e2a901b76` acrescenta unicidade de resultado/versão de algoritmo e intervalo de progresso entre 0 e 100. Aplique `alembic upgrade head` antes de usar o módulo. O seed `python -m app.seed_activities` reutiliza as competências existentes; é idempotente e não sobrescreve conteúdo conflitante.

O conteúdo atual contém “5 Porquês” ativo para resolução, “Mapa de Causas” e “Três Soluções” inativos aguardando instruções, e nenhuma atividade definida para pensamento crítico. Por isso o seed atual produz cobertura parcial, e não três recomendações. O frontend atual usa outras competências em seus mocks; não foi alterado ou integrado nesta etapa.

Consulte [RECOMENDACOES_E_PROGRESSO.md](RECOMENDACOES_E_PROGRESSO.md) para o relatório completo, contratos, regras de idempotência, transições, exemplos e pendências. Não foram criados ou ampliados testes nesta entrega; a suíte descrita acima pertence ao fluxo de avaliação anterior.

[IMPLEMENTACAO.md](IMPLEMENTACAO.md) preserva o relatório histórico da primeira etapa de avaliação e integração React.


## V2: avaliação e execução estruturada

A fonte funcional oficial é [SoftSkills_Lab_V2_Especificacao_Funcional.pdf](docs/specifications/SoftSkills_Lab_V2_Especificacao_Funcional.pdf). O relatório técnico, os contratos JSON e a relação das 36 atividades estão em [SoftSkills_Lab_V2_Implementacao.md](docs/implementation/SoftSkills_Lab_V2_Implementacao.md). As seções V1 acima descrevem o comportamento histórico.

Para atualizar uma instalação V1 existente, execute na raiz do backend, com o ambiente virtual ativado:

```bash
alembic upgrade head
python -m app.seed_assessment_v2
python -m app.seed_activities_v2
alembic check
uvicorn app.main:app --reload
```

A V2 publicada passa a atender novas sessões: 9 competências, 27 questões e 108 alternativas. Sessões V1 abertas continuam com suas perguntas e arredondamento inteiro. V2 usa `raw_score / 9 * 100`, com duas casas decimais. A versão do scoring e do recomendador é determinada pelo backend.

O catálogo contém 36 registros, com 1 ativo (5 Porquês) e 35 inativos por falta de conteúdo pedagógico completo. O recomendador V2 exige a mesma competência e nível, exclui score 100 e retorna até três itens; pode retornar nenhum. As três atividades legadas mantêm seus IDs. Depois do enriquecimento V2, reexecute os seeds V2; o seed de atividades V1 continua congelado e rejeita os tipos interativos agora preenchidos dos dois registros antes incompletos.

`POST /activity-attempts/{attempt_id}/steps/{step_id}` aceita respostas tipadas e calcula o progresso. `PATCH .../progress` permanece disponível para tentativas legadas e rejeita redução de percentual; em tentativas estruturadas, retorna 409. A listagem de histórico inclui estado de execução e metadados; a consulta individual inclui também o conteúdo para retomada. Atividades não modificam scores da avaliação. Nenhum teste foi criado, alterado ou executado nesta entrega.
