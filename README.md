# SoftSkills Lab — Backend

FastAPI, SQLAlchemy 2, PostgreSQL/Psycopg, Alembic, Pydantic e JWT.

A avaliação oficial é **Assessment Version 2**: **50 perguntas IPIP → 5 traços Big Five → matriz do projeto → 6 soft skills → recomendações**. A Version 1 de 27 perguntas e nove competências permanece histórica, com scoring e recomendador próprios. Nenhum resultado anterior é recalculado.

O [relatório técnico](docs/implementation/SoftSkills_Lab_Implementacao.md) documenta modelos, fórmulas, matriz, contratos, arquivos alterados, verificações e pendências. A matriz foi conferida na seção 3.1, equação (2), do PDF `especificação dos requisitos do protótipo_1_macro_entrega (1).pdf`, adicionado à raiz do backend. A especificação funcional antiga de 27 perguntas não define a metodologia IPIP atual.

## Instalação

Na pasta `backend/`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env # apenas se ainda não existir
```

Configure POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, POSTGRES_PORT, JWT_SECRET_KEY, JWT_ALGORITHM e ACCESS_TOKEN_EXPIRE_MINUTES. O host é localhost; CORS_ORIGINS mantém o padrão http://localhost:5173. Preserve a configuração existente e não versione `.env`.

```bash
docker compose up -d
alembic upgrade head
python -m app.seed
alembic check
uvicorn app.main:app --reload
```

O seed completo publica V2 e importa/confere o catálogo existente na mesma transação. Em banco limpo: 10 competências (seis V2 mais quatro exclusivas do catálogo histórico), cinco traços, 50 questões, 250 alternativas, 50 QuestionTraits e as 36 atividades existentes. Somente uma atividade permanece ativa; as outras 35 continuam inativas. Nenhuma atividade de Comprometimento foi adicionada.

`python -m app.seed_assessment` publica apenas a avaliação; `python -m app.seed_activities` confere/importa o catálogo quando suas competências já existem. Para instalação completa, use `python -m app.seed`.

## Preservação e banco de validação

O seed não apaga, converte ou consolida a V1. V2 idêntica é reutilizada; V2 incompatível pode ter apenas sua definição reconstruída quando não possui sessões nem respostas. Se houver dependências, o seed aborta com orientação para revisar os dados ou utilizar outro banco. Versões aposentadas não são republicadas. A antiga opção `--consolidate-unused` foi removida.

Em 26/11/2026 foi preparado o banco isolado **softskills_ipip_v2_dev_20261126_d2d804**, com migrations e seed V2 aplicados. Os bancos `softskills` e `softskills_official_dev` foram apenas lidos; a preservação de todas as suas tabelas foi conferida por hashes. `.env` não foi alterado.

Para executar sobre o banco preparado, no terminal atual:

```bash
export POSTGRES_DB=softskills_ipip_v2_dev_20261126_d2d804
uvicorn app.main:app --reload
```

O banco `softskills` ainda contém definições de protótipo com V1/6 questões e V2/27 questões. Elas não foram reinterpretadas como IPIP. O suporte histórico desta arquitetura é ao instrumento V1/27 questões/nove competências; o protótipo anterior de seis questões continua exigindo revisão própria. O banco `softskills_official_dev` contém a V1 de 27 questões, usada como referência na validação de coexistência.

## Cálculo

Os itens negativos já possuem valores 5,4,3,2,1 no JSON. `reverse_keyed` é metadado e não produz uma segunda inversão.

```text
raw_trait = soma dos dez valores escolhidos                  # 10..50
normalized_trait = ((raw_trait - 10) / 40) * 100              # 0..100
centered_trait = (raw_trait - 30) / 20                        # -1..1
p = [centered(imaginacao), centered(conscienciosidade),
     centered(extroversao), centered(agradabilidade),
     -centered(estabilidade_emocional)]
latent = M × p
B = soma dos valores absolutos da linha de M
normalized_soft_skill = clamp(50 + 50 * (latent / B), 0, 100)
```

Imaginação operacionaliza Intellect/Imagination como proxy de O. A inversão ES → N ocorre apenas no vetor; o score de Estabilidade Emocional é preservado. Cálculo em Decimal, ROUND_HALF_UP, percentuais com duas casas e centralização com quatro casas. Na V2, `AssessmentResultScore.raw_score` armazena o valor latente com quatro casas; na V1, continua sendo a soma dos itens da competência.

| Faixa | Nível | Nome |
|---|---:|---|
| 0 ≤ score < 25 | 1 | Inicial |
| 25 ≤ score < 50 | 2 | Em desenvolvimento |
| 50 ≤ score < 75 | 3 | Intermediário |
| 75 ≤ score ≤ 100 | 4 | Avançado |

Os traços vêm do instrumento IPIP utilizado no protótipo. As soft skills são índices inferidos pela matriz do projeto, sujeitos a validação empírica; não constituem diagnóstico psicológico. Os percentuais são normalizações por limites teóricos, não percentis normativos.

## API e recomendações

As rotas de avaliação, resultados, recomendações e prática exigem JWT. Recurso alheio ou inexistente retorna 404.

| Método | Caminho | Comportamento |
|---|---|---|
| GET | /assessments/active | V2 publicada, 50 questões, cinco opções por questão |
| POST | /assessments/start | Nova sessão da V2 oficial; sem body |
| GET | /assessments/{session_id} | Retoma a versão vinculada à sessão |
| POST | /assessments/{session_id}/responses | Valida e salva pares question_id/option_id |
| POST | /assessments/{session_id}/complete | Seleciona scorer pela versão e persiste atomicamente |
| GET | /assessments/{session_id}/result | Lê resultados persistidos, sem recálculo |
| POST/GET | /assessment-results/{result_id}/recommendations | Seleciona algoritmo pelo scoring_version |
| GET | /activities e /activities/{activity_id} | Catálogo ativo |
| POST | /recommendation-items/{item_id}/start | Inicia/retoma prática de recomendação v1 ou v2 |
| GET | /activity-attempts e /activity-attempts/{attempt_id} | Histórico e retomada |
| POST | /activity-attempts/{attempt_id}/steps/{step_id} | Resposta tipada e progresso calculado pelo backend |
| POST | /activity-attempts/{attempt_id}/complete ou /abandon | Conclusão validada ou abandono preservando estado |

O questionário não expõe values, scores, traits ou reverse_keyed. Os campos públicos das perguntas e alternativas permanecem compatíveis, incluindo `is_required`. A submissão mantém o formato:

```json
{"responses":[{"question_id":"UUID","option_id":"UUID"}]}
```

O resultado V2 tem `scoring_version="v2"`, `scores` com seis competências e `trait_scores` com cinco traços (`trait_id`, `code`, `name`, `raw_score`, `normalized_score`, `centered_score`). V1 mantém nove `scores`, `trait_scores=[]` e `scoring_version="v1"`. O foco é o menor score; empates seguem a ordem oficial da respectiva versão.

O algoritmo v2 ordena por score crescente e desempata por comprometimento, gestao_tempo, gestao_estresse, comunicacao, motivacao e assertividade. Busca até três atividades ativas/prontas da mesma competência e exatamente do mesmo nível. Sem atividade compatível, continua para a próxima competência; não faz fallback de nível. Score 100 é elegível, com recommendation_score zero. V1 conserva a exclusão de score 100.

Runs são imutáveis por `(assessment_result_id, algorithm_version)`. Repetir POST recupera a run existente. A fórmula continua `(100 - normalized_score) * weight`; atividades inéditas são preferidas quando disponíveis. Prática não altera scores da avaliação.

**Limitação atual:** a única atividade ativa pertence a `resolucao`, fora das seis competências V2. Portanto, com o catálogo atual, a V2 retorna zero recomendações. O algoritmo suporta 0–3 itens conforme houver cobertura. Completar o catálogo e integrar o frontend são etapas posteriores.

## Verificações

Migrations até `b7e2f9016a43`, `alembic check` limpo, seed repetido idempotente, compileall, import da aplicação, startup real do Uvicorn e OpenAPI com 37 caminhos foram verificados. Scripts temporários exercitaram API, casos neutros/extremos, invariantes, rollback, histórico V1 e recomendação. Os oito testes existentes de fronteiras dos níveis passaram; os demais ainda descrevem o protótipo de seis perguntas e não foram executados nem alterados.

Nenhum teste novo, alteração de frontend, nova definição de atividade, ativação de draft, modificação de migration antiga, commit ou push foi realizado. `IMPLEMENTACAO.md` e `RECOMENDACOES_E_PROGRESSO.md` permanecem como registros históricos.
