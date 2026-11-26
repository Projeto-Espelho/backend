# SoftSkills Lab — IPIP Big Five e soft skills V2

Relatório de implementação e validação em 26/11/2026, branch `feat/ipip-bigfive-softskills`. Escopo exclusivo do backend; sem commit ou push.

## 1. Fontes e mudança metodológica

Foram lidos os models, schemas, services, repositories, routes, seeds e infraestrutura do backend, o JSON das 50 perguntas de Mickael, as migrations existentes e a documentação anterior. O PDF `especificação dos requisitos do protótipo_1_macro_entrega (1).pdf`, fornecido na raiz do backend durante a implementação, confirma os seis índices e a matriz da seção 3.1, equação (2), página numerada 8. O PDF funcional antigo em `docs/specifications` descreve 27 perguntas e não rege o novo instrumento.

O relatório de requisitos menciona percentis normativos e comparação populacional. Nesta implementação prevalece a especificação operacional explícita da tarefa: limites teóricos fixos, centralização em [-1,1], sem percentis, médias de usuários ou aprendizado de máquina. Textos e ordem dos itens seguem integralmente o JSON de Mickael, inclusive onde a redação/ordem do PDF difere.

Os cinco traços vêm do instrumento IPIP utilizado no protótipo. As seis soft skills são índices inferidos pela matriz do projeto; a relação é uma regra de inferência sujeita a validação empírica. Os índices não constituem diagnóstico psicológico. Essa informação foi registrada na documentação técnica, sem adicionar disclaimers ao contrato dos endpoints.

## 2. Arquitetura anterior e nova

| Contrato | V1 histórica | V2 oficial |
|---|---|---|
| Instrumento | 27 perguntas | 50 perguntas IPIP |
| Alternativas | Quatro, valores 0..3 | Cinco, valores finais 1..5 |
| Associação | QuestionCompetency | QuestionTrait |
| Intermediários | Nenhum | Cinco AssessmentTraitScores |
| Resultado final | Nove competências | Seis soft skills inferidas |
| Scoring | v1, soma dos três itens por competência | v2, soma por traço e transformação matricial |
| Recomendação | v1 | v2 |
| Score 100 elegível | Não | Sim, nível 4 |

O fluxo continua `route → service → repository → model → PostgreSQL`. A mudança separa o instrumento, o scoring, o recomendador e o catálogo de atividades. `OFFICIAL_ASSESSMENT_VERSION=2` governa novos starts. Sessões já existentes mantêm sua versão.

`assessment_definition.py` despacha para validadores V1/V2; `assessment_scoring.py` despacha para scorers separados. `assessment_levels.py` centraliza os quatro níveis. `recommendation_algorithm.py` seleciona políticas V1/V2, enquanto `recommendation_matching.py` compartilha o matching exato de competência/nível, preferência por atividades inéditas e desempate de candidatos.

As constantes agora são `ASSESSMENT_V1_COMPETENCY_CODES`, `ASSESSMENT_V2_TRAIT_CODES`, `ASSESSMENT_V2_COMPETENCY_CODES` e `ACTIVITY_CATALOG_COMPETENCY_CODES`. O escopo de execução/progresso `DEVELOPMENT_COMPETENCY_CODES` é a união das competências históricas e V2, permitindo cobertura futura de Comprometimento sem excluir as atividades antigas. O catálogo de seed continua exigindo suas nove competências e 36 atividades originais.

## 3. Migration e novas tabelas

Migration criada: `alembic/versions/b7e2f9016a43_ipip_personality_traits.py`, revisão `b7e2f9016a43`, descendente de `8e42b691c503`. Adiciona exclusivamente as três tabelas abaixo, respectivas FKs, constraints e índices. Nenhuma migration antiga foi editada; nenhuma tabela histórica foi alterada.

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

A PK apenas em `question_id` impede mais de um traço por questão. A exigência de pelo menos um vínculo é validada na publicação e no scoring. `QuestionCompetency` continua disponível para V1.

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
  "version": 2,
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

O exemplo abrevia arrays; o arquivo real tem cinco traits, seis competencies, 50 questions e 250 options. Foram comparados com o arquivo original todos os textos, códigos, aspectos, ordem das questões, labels, valores e ordem das alternativas: preservados.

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

Todos os coeficientes são construídos de strings para Decimal. A normalização usa o latente antes do arredondamento para armazenamento. O latente persistido em `AssessmentResultScore.raw_score` tem quatro casas; percentuais são arredondados a duas casas. Numeric(10,4) dos scores históricos foi mantido; assim, o banco pode representar 50,00 como 50,0000, com o mesmo valor. A conversão para número JSON ocorre somente na serialização pública, sem float intermediário no cálculo.

Funções puras: `normalize_trait`, `center_trait`, `build_big_five_vector`, `matrix_transform`, `normalize_soft_skill` e `score_level`.

| Faixa | level | level_number |
|---|---|---:|
| 0 ≤ score < 25 | Inicial | 1 |
| 25 ≤ score < 50 | Em desenvolvimento | 2 |
| 50 ≤ score < 75 | Intermediário | 3 |
| 75 ≤ score ≤ 100 | Avançado | 4 |

V1 mantém `raw_score = soma dos três itens`, percent = raw/9×100 com ROUND_HALF_UP, duas casas. Essa semântica não é aplicada aos latentes V2.

## 6. Exemplos numéricos verificados

**Neutro:** os cinco raw scores iguais a 30 geram cinco normalizados 50,00 e cinco centralizados 0,0000. p é zero; os seis latentes são zero; as seis competências são 50,00, Intermediário/3. Foco: Comprometimento, por desempate oficial.

**Estabilidade máxima:** raw ES=50 → ES=+1 → N=-1. Assertividade: -0,537×(-1)=+0,537 → 100,00, Avançado/4.

**Estabilidade mínima:** raw ES=10 → ES=-1 → N=+1. Assertividade: -0,537 → 0,00, Inicial/1.

**Motivação:** raw Extroversão 10/30/50 → E=-1/0/+1 → latent=-0,393/0/+0,393 → score=0/50/100.

Também foram verificadas as 32 combinações dos extremos dos cinco fatores e a obtenção de ±B em cada linha da matriz. Responder todas as questões pelo valor final 1 ou 5 confirmou raw 10/50 em todos os traços, incluindo os itens negativos.

## 7. Validação, conclusão e resposta da API

V2 exige 50 questões distintas com os códigos e ordem oficiais, todas obrigatórias e ativas, pertencentes à versão informada; 250 opções distintas; cinco opções por questão com valores e ordem 1..5; 50 associações, uma por questão, peso 1; cinco traits, dez questões por trait. Não exige QuestionCompetency. O scorer exige as seis competências finais.

Respostas incompletas/excedentes/duplicadas, pergunta de outra versão, opção de outra pergunta, trait faltante/duplicado, distribuição incorreta, peso diferente de 1 e escala inválida são recusados. O resultado precisa conter a quantidade e os códigos corretos para sua versão.

Completion bloqueia a sessão, seleciona o scorer pela AssessmentVersion e grava, na mesma transação, AssessmentResult, cinco AssessmentTraitScores, seis AssessmentResultScores e o status/completed_at da sessão. A serialização é validada antes do commit. Qualquer falha causa rollback. V1 grava apenas os nove scores históricos.

`GET /assessments/active` e `POST /assessments/start` usam V2. Retomada e conclusão de V1 usam seu próprio questionário/scorer. O questionário público continua com id/code/text/sort_order/is_required e options id/text/sort_order; não expõe score, value, trait ou reverse_keyed.

O resultado acrescenta `trait_scores`, com trait_id/code/name/raw_score/normalized_score/centered_score. `scores` mantém competency_id/code/name/raw_score/normalized_score/level/level_number. V1 tem nove scores e trait_scores vazio; V2 tem seis scores e cinco traits. Leituras de resultados não dependem de revalidar/recalcular o questionário e não reescrevem o histórico.

O foco é selecionado com Decimal pelo menor score. Empates V2 seguem comprometimento, gestao_tempo, gestao_estresse, comunicacao, motivacao, assertividade. V1 mantém sua ordem original.

## 8. Recomendação e catálogo preservado

`scoring_version=v1 → algorithm_version=v1`; `scoring_version=v2 → algorithm_version=v2`. Resultados desconhecidos são recusados. O algoritmo V2 exige exatamente os seis códigos, ordena por score crescente e desempata pela ordem oficial; recomenda no máximo três atividades. Score 100 permanece elegível, nível 4, need_score=0 e recommendation_score=0.

Matching: mesma competência, mesmo nível, atividade ativa e conteúdo pronto. Sem cobertura, passa à próxima competência; nunca faz fallback entre níveis. Prefere atividades ainda não concluídas e permite repetição quando todas as compatíveis já foram concluídas. Pontuação: `(100 - normalized_score) * ActivityCompetency.weight`.

Runs e itens continuam imutáveis por resultado/algoritmo. POST repetido recupera a run existente, inclusive vazia. GET não recalcula. Runs V1 não são convertidas para V2. O início da prática aceita ambos os algoritmos e mantém execução estruturada.

O arquivo activities.json permanece byte a byte igual. Não foram criadas definições de atividades, inventado conteúdo pedagógico, ativados drafts ou adicionada atividade para Comprometimento. O seed em banco limpo importou os 36 registros do catálogo já existente: uma atividade ativa (`resolucao_desafio_5_porques`) e 35 inativas. A atividade ativa é de `resolucao`, fora da V2; portanto a recomendação real V2 atualmente retorna zero itens. O algoritmo foi exercitado com 0, 1, 2 e 3 candidatos em memória, sem persistir ou ativar atividades.

A falta de recomendações é uma limitação conhecida do catálogo, não falha do scoring. A conclusão de atividades continua sem modificar scores ou níveis da avaliação.

## 9. Seed e proteção do histórico

O seed seleciona somente a V2 do instrumento oficial, sob advisory lock e lock de linha. V1 e demais versões não são alvos de atualização/remoção. IDs novos usam UUID5.

- V2 ausente: cria e publica após validação.
- V2 idêntica: reutiliza todos os registros, IDs e timestamps.
- V2 incompleta/incompatível sem uso: reconstrói exclusivamente suas questões/opções/vínculos; preserva a linha da versão.
- V2 incompatível com sessões ou respostas: aborta com contagens e orientação de revisão/banco limpo. A checagem inclui respostas referenciando perguntas ou opções da V2.
- V2 aposentada: recusa republicação.
- Conflito de competências/traits globais: recusa sobrescrita silenciosa.

O seed completo executa publicação V2, garantia das competências do catálogo e seed de atividades na mesma transação. A opção antiga de consolidação foi removida. As competências históricas criatividade/resolucao/critico/lideranca continuam no banco; os cinco traits são criados apenas em personality_traits.

## 10. Banco e resultados das verificações

Banco isolado preparado: **softskills_ipip_v2_dev_20261126_d2d804**. `.env` não foi modificado. Comandos executados com POSTGRES_DB apontando para esse banco:

```bash
alembic upgrade head
python -m app.seed
python -m app.seed
alembic check
```

Upgrade aplicou toda a cadeia até b7e2f9016a43. Primeiro seed criou V2 publicada e catálogo existente. Segundo seed completou sem conflito/duplicação; uma repetição posterior comparou todas as linhas por hash e confirmou igualdade de IDs, valores e timestamps. `alembic check` retornou `No new upgrade operations detected.`

Contagens finais, após rollback de todos os dados manuais:

| Tabela/escopo | Contagem |
|---|---:|
| assessment_instruments | 1 |
| assessment_versions | 1, V2 published |
| questions V2 | 50 |
| question_options V2 | 250 |
| personality_traits | 5 |
| question_traits V2 | 50 |
| question_competencies V2 | 0 |
| competencies | 10, incluindo todas as seis V2 |
| activities / activity_competencies | 36 / 36 |
| activities ativas / inativas | 1 / 35 |
| users / sessions / responses | 0 / 0 / 0 |
| results / result_scores / trait_scores | 0 / 0 / 0 |
| recommendation_runs / recommendation_items | 0 / 0 |

Cada completion V2 manual persistiu dentro da transação de validação um resultado, cinco trait scores e seis competency scores, depois descartados pelo rollback externo. O banco preparado fica sem usuários ou resultados fictícios. Não foi criada uma V1 artificial no seed de banco limpo.

Para validar coexistência, a definição V1 de 27 questões do banco `softskills_official_dev` foi lida e copiada somente para a transação temporária no banco isolado. Uma sessão dessa V1 foi retomada/concluída com scoring v1, nove scores e zero traits. Repetir o seed preservou a V1, suas runs e um RecommendationItem real do catálogo, conferidos novamente por GET/POST. A cópia temporária também foi descartada.

Os bancos anteriores `softskills` e `softskills_official_dev` foram preservados, verificados por hashes de todas as tabelas antes/depois. O primeiro ainda possui protótipos de V1/6 questões e V2/27 questões; a arquitetura aqui implementada não os reinterpreta como V1/27 ou V2/IPIP. O protótipo de seis questões/três scores permanece fora do contrato oficial, como já estava no backend anterior. Nenhuma migration/seed foi aplicada sobre esses bancos nesta tarefa.

| Verificação | Resultado |
|---|---|
| python -m compileall app | Passou |
| Import da aplicação | Passou |
| alembic upgrade head | Passou no banco isolado |
| alembic check | Limpo |
| Primeiro e segundo seed | Passaram |
| Idempotência por hash | IDs, dados e timestamps iguais |
| FastAPI TestClient/lifespan | Passou |
| Uvicorn real | Startup/shutdown completos; /health 200 |
| OpenAPI | /openapi.json 200; 37 caminhos; trait_scores presente |
| Completion V2 neutro/extremos | 5 traits, 6 skills, v2; intervalos corretos |
| Falha forçada no INSERT de traits | Rollback completo, sessão in_progress |
| V1 histórica | Retomada/conclusão/GET e algoritmo v1 preservados |
| V2 incompatível sem uso | Reparada |
| V2 incompatível com uso | Recusada sem apagar respostas |
| Invariantes | Respostas, versão, opções, associações, pesos, traits e competências inválidos recusados |
| Recomendador | Ordem oficial, 0–3 itens, score 100 elegível V2, sem fallback; V1 exclui 100 |
| Testes existentes de níveis | 8 passaram; 14 testes de outros contratos não executados |
| Perguntas/alternativas originais | Textos, labels, valores, ordem e chaveamento preservados |
| Catálogo, testes e migrations antigas | Comparação byte a byte com HEAD, sem alterações |

Os 29 grupos de verificações manuais passaram. Os scripts de verificação foram escritos em `/tmp`, fora do repositório. Nenhum arquivo de teste foi criado ou alterado. A suíte completa ainda contém expectativas do protótipo de seis perguntas; não foi adaptada artificialmente. Há avisos de depreciação das dependências atuais do TestClient, sem falha nas validações.

## 11. Arquivos alterados e criados

Alterados:

- `README.md` e `docs/implementation/SoftSkills_Lab_Implementacao.md`: operação, arquitetura, matemática, validação e pendências.
- `app/core/development.py`: versão oficial e escopos separados.
- `app/models/__init__.py`: registro dos novos models.
- `app/repositories/assessment_session_repository.py`: links por versão, leitura/persistência de traits e flush atômico controlado pelo serviço.
- `app/repositories/activity_repository.py` e `app/repositories/progress_repository.py`: escopo de competências independente do instrumento.
- `app/schemas/assessment_flow.py`: trait_scores no resultado.
- `app/seed.py`, `app/seed_assessment.py`, `app/seed_common.py`: publicação V2 sem consolidação, proteção de dependências e bootstrap independente das competências do catálogo.
- `app/seed_activities.py`: somente substituição da constante por ACTIVITY_CATALOG_COMPETENCY_CODES.
- `app/seed_data/assessment.json`: traits, seis competências e metadados sem mudança dos itens.
- `app/services/assessment_definition.py` e `app/services/assessment_scoring.py`: dispatch por versão.
- `app/services/assessment_session_service.py`: histórico, completion atômico e serialização.
- `app/services/recommendation_algorithm.py` e `app/services/recommendation_service.py`: dispatch pelo scoring_version e preservação das runs.
- `app/services/progress_service.py`: aceitação de recomendações v1/v2 e escopo de competências.

Criados:

- `alembic/versions/b7e2f9016a43_ipip_personality_traits.py`.
- `app/models/personality.py`.
- `app/services/assessment_definition_v1.py` e `assessment_definition_v2.py`.
- `app/services/assessment_scoring_v1.py` e `assessment_scoring_v2.py`.
- `app/services/assessment_levels.py`.
- `app/services/recommendation_algorithm_v1.py` e `recommendation_algorithm_v2.py`.
- `app/services/recommendation_matching.py`.

O PDF da macroentrega foi adicionado pelo usuário e permaneceu intacto. Frontend, dependências, configuração `.env`, testes existentes, catálogo pedagógico e migrations anteriores não foram alterados. Sem commit ou push.

## 12. Pendências de integração

O frontend deverá adaptar a quantidade de perguntas para 50 e cinco alternativas, distinguir trait_scores de scores, apresentar as seis competências V2 e preservar a apresentação dos resultados V1. Deve tratar recomendações vazias como estado válido e respeitar scoring_version para distinguir instrumentos; comparar V1 e V2 como se fossem a mesma medida não é apropriado.

O catálogo deverá receber cobertura V2 em tarefa posterior, incluindo Comprometimento e revisão pedagógica das atividades inativas. Nenhum conteúdo novo foi antecipado. A ampliação/revisão dos testes automatizados fica para tarefa própria. Para execução local imediata, selecionar o banco isolado preparado, conforme README; os protótipos do banco antigo precisam de decisão separada, sem conversão automática.
