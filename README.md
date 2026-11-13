# SoftSkills Lab — Backend

FastAPI, SQLAlchemy 2, PostgreSQL/Psycopg, Alembic, Pydantic e JWT. Fluxo: autenticação → avaliação oficial → resultado → recomendação por competência e nível → execução da atividade → progresso → reavaliação.

A avaliação oficial atual é **Assessment Version 1**, com **9 competências e 27 questões**. O questionário anterior de 3 competências e 6 questões era um protótipo de desenvolvimento e não possuía respostas reais de usuários. Por isso não foi mantido como uma versão oficial separada.

A [especificação funcional](docs/specifications/SoftSkills_Lab_V2_Especificacao_Funcional.pdf) continua válida para conteúdo e regras. O nome V2 do PDF e sua proposta de coexistência foram superados pela decisão de produto; o arquivo não foi alterado. O [relatório técnico oficial](docs/implementation/SoftSkills_Lab_Implementacao.md) descreve a consolidação, contratos, banco local e verificações.

## Instalação em banco limpo

Na raiz `backend/`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env # somente se ainda não existir; preserve a configuração atual
```

Configure POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, POSTGRES_PORT, JWT_SECRET_KEY, JWT_ALGORITHM e ACCESS_TOKEN_EXPIRE_MINUTES. O host é localhost. CORS_ORIGINS mantém o padrão http://localhost:5173. Não versione `.env`.

```bash
docker compose up -d
alembic upgrade head
python -m app.seed
alembic check
uvicorn app.main:app --reload
```

`python -m app.seed` executa os dois domínios na mesma transação: avaliação e atividades. O resultado é 9 competências, 1 instrumento, 1 versão oficial publicada, 27 questões, 108 alternativas, 27 vínculos e 36 atividades. Conflitos abortam com rollback; repetir o seed não duplica nem sobrescreve os registros. `python -m app.seed_activities` continua disponível para conferência isolada do catálogo já semeado. Não há comandos de seed v1/v2.

## Banco local anterior

A inspeção encontrou no banco `softskills` duas versões de desenvolvimento (6 e 27 questões), uma sessão concluída do protótipo, seis respostas, um resultado e três scores; nenhuma run, item de recomendação ou tentativa de atividade. Pelo esclarecimento do produto, esses registros são de desenvolvimento; o banco não possui um marcador que comprove sua origem. Eles **não foram apagados**.

O seed bloqueia a consolidação se houver sessões/respostas dependentes. Não existe opção de forçar a remoção desses dados. A conversão de definições reconhecidas e sem uso exige a opção explícita:

```bash
python -m app.seed --consolidate-unused
```

Essa opção reutiliza o ID da versão 1, substitui o questionário do protótipo e remove a antiga versão 2 reconhecida, somente quando não existem dependências. Conteúdo desconhecido ou aposentado é recusado. Não use a API oficial sobre definições antigas: elas são rejeitadas, sem executar o algoritmo do protótipo.

Para validar a instalação limpa, foi criado o banco separado **softskills_official_dev**, com migrations e seed já aplicados. `.env` continua apontando para o banco anterior. Para usar o banco oficial preparado nesta tarefa:

```bash
export POSTGRES_DB=softskills_official_dev
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

Essa escolha vale para o terminal atual e seus processos. Não apaga o banco `softskills`. O [relatório técnico](docs/implementation/SoftSkills_Lab_Implementacao.md#banco-local-e-limpeza-opcional-de-desenvolvimento) contém o procedimento opcional de limpeza do ambiente de desenvolvimento, que não foi executado.

## Avaliação e scoring oficial

Ordem das competências: criatividade, resolucao, critico, gestao_tempo, gestao_estresse, lideranca, comunicacao, motivacao, assertividade. Questões intercaladas nessa ordem para os sufixos 01, 02 e 03. Cada questão tem quatro alternativas 0..3, uma competência, peso 1 e nenhuma inversão. Valores internos não aparecem no questionário enviado ao cliente.

```text
scoring_version = "v1"
raw_score = soma das três respostas                     # 0..9
normalized_score = ROUND_HALF_UP(raw_score / 9 * 100, 2 casas)
2 + 2 + 2 → 6 → 66,67% → Intermediário, nível 3
```

Níveis: 0 ≤ score < 25 → Inicial/1; 25 ≤ score < 50 → Em desenvolvimento/2; 50 ≤ score < 75 → Intermediário/3; 75 ≤ score ≤ 100 → Avançado/4. Só há uma implementação de scoring; a conclusão exige 27 respostas válidas e produz exatamente nove scores numa transação.

## Recomendações e atividades

`algorithm_version="v1"` identifica o único recomendador oficial: exclui score 100, ordena percentuais crescentes com desempate pela ordem fixa das nove competências e procura atividades ativas/prontas da mesma competência e do mesmo nível. Pula competências sem cobertura e continua até três itens. Não faz fallback entre níveis. Prefere atividades ainda não concluídas e permite repetição quando todas as elegíveis foram concluídas. Pontuação: `(100 - normalized_score) * weight`.

Runs são imutáveis e únicas por resultado/algoritmo. O catálogo possui 36 atividades, mas somente **Desafio: 5 Porquês está ativo**. As outras 35 aguardam conteúdo pedagógico aprovado. Portanto, é válido receber menos de três recomendações ou uma lista vazia.

A prática mantém code/version/level/content e execution_state. Toda nova tentativa oficial usa execução estruturada. O backend calcula progresso pelos steps obrigatórios; o cliente não define percentual. A conclusão de uma atividade não altera scores ou nível. Reavaliação cria outra sessão e outro resultado para a mesma Assessment Version 1.

## Endpoints

A API não usa prefixo `/api/v1`. Todas as rotas de avaliação, resultados, atividades e tentativas exigem JWT. Recurso inexistente ou de outro usuário retorna 404.

| Método | Caminho | Uso |
|---|---|---|
| POST | /auth/register e /auth/login | Cadastro e login existentes |
| GET | /users/me | Usuário autenticado |
| GET | /assessments/active | Questionário oficial publicado |
| POST | /assessments/start | Nova sessão; sem body |
| GET | /assessments/{session_id} | Retomada da sessão |
| POST | /assessments/{session_id}/responses | Salva respostas |
| POST | /assessments/{session_id}/complete | Persiste resultado e nove scores |
| GET | /assessments/{session_id}/result | Consulta resultado |
| POST/GET | /assessment-results/{result_id}/recommendations | Gera ou recupera run |
| GET | /activities e /activities/{activity_id} | Catálogo ativo |
| POST | /recommendation-items/{item_id}/start | Inicia ou retoma tentativa aberta |
| GET | /activity-attempts e /activity-attempts/{attempt_id} | Histórico e retomada |
| POST | /activity-attempts/{attempt_id}/steps/{step_id} | Resposta tipada e progresso automático |
| PATCH | /activity-attempts/{attempt_id}/progress | Retorna 409: usar submissão de etapas |
| POST | /activity-attempts/{attempt_id}/complete | Conclui somente com os requisitos atendidos |
| POST | /activity-attempts/{attempt_id}/abandon | Preserva estado e progresso, sem reabrir |

As rotas existentes de catálogo de instrumentos, versões, questões, opções e vínculos permanecem. Alterações do questionário são restritas a versões draft. Nenhuma versão nova é criada ao repetir a avaliação.

Respostas da avaliação:

```json
{"responses":[{"question_id":"UUID","option_id":"UUID"}]}
```

Submissão de step guided_exercise:

```json
{"answer":{"type":"guided_exercise","text":"Resposta do usuário"}}
```

O retorno contém `attempt`, `step_id` e `feedback` pré-definido, ou lista vazia quando ausente. Campos extras são rejeitados. Contratos dos seis tipos de atividade estão no relatório e em `/docs`.

## Verificação desta correção

Foram utilizados compileall, imports, geração de OpenAPI, inicialização Uvicorn, Alembic, execução/reexecução do seed e consultas manuais. Nenhum teste, fixture ou mock foi criado; nenhum teste existente foi modificado ou executado. Os testes anteriores ainda refletem contratos do protótipo e precisam de revisão em tarefa separada.

IMPLEMENTACAO.md e RECOMENDACOES_E_PROGRESSO.md são registros históricos do desenvolvimento, não descrevem a arquitetura oficial atual.
