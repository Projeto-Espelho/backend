# SoftSkills Lab — primeira versão oficial IPIP

Relatório de simplificação e validação em 26/11/2026, branch `feat/ipip-bigfive-softskills`. Trabalho exclusivo do backend; sem merge, commit ou push.

## 1. Decisão e arquitetura antes/depois

A implementação anterior mantinha dois caminhos: o protótipo de 27 perguntas/nove competências e o IPIP de 50 perguntas/cinco traços/seis índices. Por decisão do produto, os instrumentos anteriores são protótipos de desenvolvimento, sem necessidade de compatibilidade. Os dispatchers, scorers e validadores paralelos foram removidos.

O único contrato oficial agora é:

```text
Assessment Version 1
50 respostas IPIP
→ 5 PersonalityTraits / 5 AssessmentTraitScores
→ normalização e centralização
→ p = [O_proxy, C, E, A, N]ᵀ
→ matriz do projeto
→ 6 AssessmentResultScores
→ até 3 recomendações
scoring_version = "v1"
algorithm_version = "v1"
```

A matemática já validada foi preservada, assim como os textos e o chaveamento dos itens. As tabelas de traits, os models e todas as migrations permaneceram intactos. A transição foi feita em um banco local novo, sem importar registros dos protótipos.

A matriz continua sendo a da seção 3.1, equação (2), do PDF de requisitos da macroentrega disponível na raiz do backend. Os traços vêm do instrumento IPIP usado pelo projeto; as soft skills são índices inferidos pela matriz, sujeitos a validação empírica. Não constituem diagnóstico psicológico. A normalização usa limites teóricos, sem percentis normativos ou estatísticas dos usuários.

## 2. Módulos e constantes finais

O fluxo continua `route → service → repository → model → PostgreSQL`, com FastAPI/SQLAlchemy/Pydantic/JWT.

- `assessment_definition.py` contém diretamente o validador IPIP, os códigos das 50 questões, a consulta dos cinco traits e a verificação da única versão oficial. Não escolhe outro validador.
- `assessment_scoring.py` contém diretamente as funções matemáticas puras e calculate_scores. Recebe perguntas/opções/QuestionTraits/respostas/traits/competências e retorna seis scores e cinco trait scores. Não escolhe outro scorer.
- `assessment_levels.py` mantém a regra única dos níveis.
- `recommendation_algorithm.py` contém diretamente validação de seis scores, ordenação e matching por competência/nível. Os parâmetros de política histórica e a exclusão de score 100 foram removidos.
- `recommendation_matching.py` foi absorvido pelo recomendador único; não há wrapper adicional.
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
| ACTIVITY_CATALOG_COMPETENCY_CODES | criatividade, resolucao, critico, gestao_tempo, gestao_estresse, lideranca, comunicacao, motivacao, assertividade |
| DEVELOPMENT_COMPETENCY_CODES | União ordenada dos códigos do catálogo e da avaliação |
| MAX_RECOMMENDATIONS | 3 |

Essa separação permite manter o catálogo existente, sem tratar seus nove códigos como competências do scoring oficial. As versões persistidas continuam disponíveis como metadados do instrumento/scoring/recomendador, sem implementações paralelas de protótipos.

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

O exemplo abrevia arrays; o arquivo real tem cinco traits, seis competencies, 50 questions e 250 options. Nesta simplificação, a única alteração no JSON foi version: 2 → 1. Todo o restante foi comparado byte a byte com o arquivo anterior, incluindo reverse_keyed e os cinco traits/seis competencies.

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

**Neutro:** os cinco raw scores iguais a 30 geram cinco normalizados 50,00 e cinco centralizados 0,0000. p é zero; os seis latentes são zero; as seis competências são 50,00, Intermediário/3. Foco: Comprometimento, por desempate oficial.

**Estabilidade máxima:** raw ES=50 → ES=+1 → N=-1. Assertividade: -0,537×(-1)=+0,537 → 100,00, Avançado/4.

**Estabilidade mínima:** raw ES=10 → ES=-1 → N=+1. Assertividade: -0,537 → 0,00, Inicial/1.

**Motivação:** raw Extroversão 10/30/50 → E=-1/0/+1 → latent=-0,393/0/+0,393 → score=0/50/100.

Também foram verificadas as 32 combinações dos extremos dos cinco fatores e a obtenção de ±B em cada linha da matriz. Responder todas as questões pelo valor final 1 ou 5 confirmou raw 10/50 em todos os traços, incluindo os itens negativos.

## 7. API, completion e recomendador

`GET /assessments/active` retorna version=1, 50 perguntas, cinco alternativas por pergunta. `POST /assessments/start` sempre inicia essa avaliação. O questionário expõe id/code/text/sort_order/is_required e opções id/text/sort_order; não expõe value, score, trait ou reverse_keyed.

O validador exige as 50 questões obrigatórias/ativas na ordem oficial, 250 opções, uma associação QuestionTrait por pergunta, peso 1 e dez perguntas por trait. Respostas faltantes/duplicadas e opções de outra pergunta são recusadas. Não utiliza QuestionCompetency.

Completion bloqueia a sessão, executa calculate_scores e persiste AssessmentResult, cinco AssessmentTraitScores, seis AssessmentResultScores e status/completed_at na mesma transação. A resposta é validada antes do commit; qualquer falha causa rollback. Não há dispatch por AssessmentVersion.

O resultado retorna scoring_version=v1, exatamente cinco trait_scores e seis scores. trait_scores contém trait_id/code/name/raw_score/normalized_score/centered_score. scores mantém competency_id/code/name/raw_score/normalized_score/level/level_number. O campo trait_scores deixou de ter um default vazio de compatibilidade. O foco é o menor score, com desempate pela ordem oficial das seis competências; a seleção usa Decimal.

O recomendador exige exatamente seis scores e os códigos oficiais. Ordena normalized_score crescente, desempata pela ordem oficial, limita a três itens e exige competência exata, nível exato, atividade ativa e content ready. Sem cobertura, continua para a próxima competência; nunca muda de nível. Score 100 é elegível no nível 4, com recommendation_score=0. Pontuação: `(100 - normalized_score) * ActivityCompetency.weight`.

Atividades inéditas continuam preferidas; repetição é permitida quando todas as compatíveis já foram concluídas. Runs são imutáveis por `(assessment_result_id, algorithm_version)`, agora sempre algorithm_version=v1. Repetir POST recupera a run existente, inclusive vazia; GET não recalcula.

## 8. Seed único e catálogo

O seed agora cria apenas a Assessment Version 1. Publica a definição IPIP nova ou confere que a versão existente é idêntica e publicada. Usa UUID5, advisory lock transacional e lock da versão. Conflitos de definição, outras versões do instrumento ou status incompatível geram erro claro. Não há DELETE, reconstrução, conversão de protótipos ou remoção de dados no seed/runtime.

O seed completo executa avaliação, garantia das competências do catálogo e seed de atividades numa transação. O catálogo continua independente da avaliação. Reexecução mantém IDs, valores e timestamps.

`activities.json` e `seed_activities.py` permaneceram intactos. O banco limpo recebeu os mesmos 36 registros do catálogo existente, com uma atividade ativa e 35 drafts inativos. Nenhuma definição nova, conteúdo pedagógico ou atividade de Comprometimento foi criada. A atividade ativa `resolucao_desafio_5_porques` pertence a resolucao, fora das seis competências oficiais; portanto `items=[]` é o comportamento atual esperado.

## 9. Banco local limpo e comandos

Antes da criação foram impressos/verificados:

```text
Host: localhost
Porta: 5432
Banco configurado anteriormente: softskills
Novo banco local: softskills_ipip_dev
```

A configuração do engine usa localhost e não contém URL remota. O script também recusaria um PGHOSTADDR externo ou opções inesperadas de conexão. Foi seguida a preferência por CREATE de um banco novo; nenhum DROP foi executado. Nenhum banco remoto, Railway ou produção foi acessado. `.env` permaneceu byte a byte igual.

A operação executada foi `CREATE DATABASE "softskills_ipip_dev"` na conexão PostgreSQL local, seguida destes comandos com POSTGRES_DB temporário:

```bash
export POSTGRES_DB=softskills_ipip_dev
alembic upgrade head
python -m app.seed
python -m app.seed
alembic check
```

Upgrade aplicou a cadeia existente até b7e2f9016a43. Primeiro seed criou a única versão 1 publicada, avaliação IPIP e catálogo. Segundo seed passou e a comparação de todas as linhas confirmou igualdade de dados, IDs e timestamps. `alembic check` retornou `No new upgrade operations detected.`

Não foram importados usuários, sessões, respostas, resultados, runs ou tentativas dos protótipos. Todos os dados temporários das validações foram criados dentro de uma transação externa e descartados por rollback, inclusive os registros cujos serviços executaram commit em savepoints.

Contagens finais:

| Tabela/escopo | Quantidade |
|---|---:|
| assessment_instruments | 1 |
| assessment_versions | 1, version=1, published |
| questions | 50 |
| question_options | 250 |
| personality_traits | 5 |
| question_traits | 50 |
| question_competencies | 0 |
| competencies | 10, incluindo as seis oficiais |
| activities / activity_competencies | 36 / 36 |
| activities ativas / inativas | 1 / 35 |
| users | 0 |
| assessment_sessions / assessment_responses | 0 / 0 |
| assessment_results | 0 |
| assessment_trait_scores / assessment_result_scores | 0 / 0 |
| recommendation_runs / recommendation_items | 0 / 0 |
| activity_attempts | 0 |

Os cinco traits possuem dez questões cada. O banco contém também quatro competências exclusivas do catálogo; nenhum trait foi cadastrado como Competency.

## 10. Validações executadas

| Verificação | Resultado |
|---|---|
| python -m compileall app | Passou |
| Import da aplicação | Passou |
| Imports dos módulos removidos | Nenhuma referência no código |
| alembic upgrade head | Passou, até b7e2f9016a43 |
| Primeiro seed | Passou |
| Segundo seed | Passou; dados/IDs/timestamps idênticos |
| alembic check | Limpo |
| FastAPI startup | TestClient/lifespan e Uvicorn real passaram |
| GET /health | 200 |
| GET /openapi.json | 200, 37 caminhos |
| GET /assessments/active autenticado | 200, version=1, 50 questões, cinco opções; sem campos internos |
| Completion neutro | scoring v1; cinco traits raw=30/normalized=50/centered=0; seis skills latent=0/normalized=50/Intermediário/3 |
| Extremos ES | Raw 10/50 → Assertividade 0/100 |
| Extremos Extroversão | Raw 10/30/50 → Motivação 0/50/100 |
| 32 extremos dos fatores | Scores dentro de 0..100 e limites B preservados |
| Falha forçada no INSERT dos traits | Rollback completo; sessão permanece in_progress |
| Seed com definição divergente | Recusado, sem apagar ou sobrescrever dados |
| RecommendationRun | algorithm_version=v1, items vazio com catálogo atual; GET/POST repetidos idênticos |
| Recomendador em memória | Ordem oficial, score 100 elegível, score de recomendação zero, 0–3 itens e sem fallback de nível |
| Limpeza dos dados manuais | Estado final idêntico ao snapshot do banco recém-semeado |
| Testes existentes dos níveis | Oito passaram; 14 outros testes não executados |

A preservação matemática foi verificada comparando as árvores sintáticas de todas as funções do scorer anterior IPIP e do scorer consolidado, normalizando somente os nomes das constantes e uma mensagem de erro. MATRIX e BOUNDS também são idênticos. A implementação dos níveis só teve o docstring atualizado.

O JSON atual é byte a byte igual ao anterior após substituir exclusivamente a ocorrência de version 2 por version 1. Todos os models, migrations, testes, activities.json e .env foram comparados por hashes e preservados. O frontend permaneceu sem alterações.

Os dez grupos de validações manuais passaram. Scripts temporários ficaram em `/tmp`; nenhum teste foi criado ou alterado. A autenticação da validação de API usou JWT e usuário temporário, sem importar usuários antigos. A suíte antiga contém expectativas de protótipos descontinuados; somente os testes ainda aplicáveis dos níveis foram executados. Avisos de depreciação do TestClient não impediram as verificações.

## 11. Arquivos alterados, removidos e mantidos

Alterados:

- `README.md` e `docs/implementation/SoftSkills_Lab_Implementacao.md`: documentam somente o contrato oficial IPIP e a transição local.
- `app/core/development.py`: versão 1 e nomes de constantes sem sufixos de versão.
- `app/services/assessment_definition.py`: recebe o validador IPIP e elimina o dispatch.
- `app/services/assessment_scoring.py`: recebe integralmente a matemática IPIP, com SCORING_VERSION=v1.
- `app/services/assessment_levels.py`: apenas descrição do escopo; regra preservada.
- `app/services/recommendation_algorithm.py`: recebe o matching das seis competências, com ALGORITHM_VERSION=v1.
- `app/services/assessment_session_service.py`: scorer direto, cinco traits/seis scores obrigatórios.
- `app/services/recommendation_service.py`: algoritmo direto, sem dispatch.
- `app/services/progress_service.py`: valida somente o algoritmo oficial.
- `app/repositories/assessment_session_repository.py`: carrega somente QuestionTrait.
- `app/schemas/assessment_flow.py`: trait_scores obrigatório, sem default vazio histórico.
- `app/seed_assessment.py`: criação/conferência da única versão, sem reconstrução/conversão.
- `app/seed.py` e `app/seed_common.py`: nomenclatura do instrumento único.
- `app/seed_data/assessment.json`: somente version 2 → 1.

Removidos, depois de consolidar todos os consumidores:

- `app/services/assessment_definition_v1.py`.
- `app/services/assessment_definition_v2.py`.
- `app/services/assessment_scoring_v1.py`.
- `app/services/assessment_scoring_v2.py`.
- `app/services/recommendation_algorithm_v1.py`.
- `app/services/recommendation_algorithm_v2.py`.
- `app/services/recommendation_matching.py`, absorvido pelo algoritmo único.

Mantidos integralmente: `app/models/personality.py`, demais models, a migration de traits b7e2f9016a43 e toda a cadeia Alembic, `app/seed_activities.py`, activities.json, testes existentes, dependências, configuração de banco/.env e frontend. QuestionCompetency continua definido no schema sem participar da avaliação. Nenhum arquivo de código novo foi necessário; não ficaram wrappers de compatibilidade.

## 12. Pendências

Integrar o frontend para 50 perguntas, cinco traits e seis soft skills, usando as versões oficiais 1/v1/v1 e tratando recomendações vazias. Completar a cobertura do catálogo somente em tarefa posterior, incluindo Comprometimento e revisão pedagógica dos drafts. Atualizar a suíte de testes dos protótipos em tarefa específica.

Para usar a base preparada, selecionar `POSTGRES_DB=softskills_ipip_dev` no terminal que inicia o backend; o .env não foi alterado. Os bancos antigos não foram importados para a nova base nem são necessários para seu funcionamento. Sem merge, commit ou push.
