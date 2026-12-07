# SoftSkills Lab — Backend

A primeira versão oficial do produto é **Assessment Version 1**, com **50 perguntas IPIP → cinco traços Big Five → transformação matricial → seis soft skills → até três recomendações**. O scoring e o recomendador inicial usam `v1`. O backend também oferece seis trilhas, progressão, recomendações contínuas `learning-v1`, avaliações práticas, personalização persuasiva, incentivos, indicadores e participação científica voluntária.

O [relatório completo do backend](docs/implementation/Backend_Completo.md) documenta as novas APIs, regras, entidades, exemplos e validações. O frontend permanece sem alterações.

FastAPI, SQLAlchemy 2, PostgreSQL/Psycopg, Alembic, Pydantic e JWT. O [relatório técnico](docs/implementation/SoftSkills_Lab_Implementacao.md) contém arquitetura, fórmulas, matriz, contratos e resultados da validação. Os instrumentos anteriores eram protótipos de desenvolvimento e não integram o fluxo oficial; não há dispatch entre implementações antigas e atuais.

## Ambiente local

Na pasta `backend/`, use Python 3.10–3.13 (CrewAI 1.15.50 não suporta Python 3.14), utilize o ambiente virtual e configure as variáveis de PostgreSQL/JWT conforme `.env.example`. Para avaliar respostas abertas, configure `GOOGLE_API_KEY` ou `GEMINI_API_KEY`; `CREWAI_MODEL` é opcional e usa `gemini/gemini-2.5-flash` por padrão. Preserve `.env` existente e não o versione.

```bash
source .venv/bin/activate
export POSTGRES_DB=softskills_ipip_complete_dev
alembic upgrade head
python -m app.seed
python -m app.seed_demo_user  # insere user demo
alembic check
uvicorn app.main:app --reload
```

O banco local configurado é `softskills_ipip_complete_dev`, em `localhost:5432`. Em 03/12/2026, recebeu a migration `d043d0ce8f7f` e os novos seeds com preservação integral dos dados existentes. `.env` não foi alterado nesta entrega e nenhum banco remoto foi acessado.

Para preparar uma conta local de demonstração depois do seed principal, defina `DEMO_USER_PASSWORD` no `.env` local e execute `python -m app.seed_demo_user`. O comando aceita somente uma conexão PostgreSQL local, cria `Teste` (`teste@example.com`) se ainda não existir e conclui uma avaliação de 50 perguntas com respostas sintéticas determinísticas. Reexecutá-lo preserva uma avaliação completa existente; conflitos não são sobrescritos. Essa conta não é criada pelo seed principal.

O seed completo cria/confere avaliação, atividades e definições de aprendizagem em uma transação. Em banco limpo:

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
| Trilhas / posições | 6 / 24 |
| Formas práticas / questões situacionais | 12 / 48 |
| Políticas / conquistas / desafios | 1 / 6 / 1 |
| Estudos / inscrições criados pelo seed | 0 / 0 |

A base fica sem usuários, sessões, respostas, resultados, recomendações ou tentativas de teste. Repetir o seed não duplica nem modifica uma definição idêntica. Divergências na mesma versão são recusadas, sem sobrescrita ou remoção de dados. `python -m app.seed_assessment` publica apenas a avaliação; `python -m app.seed_activities` importa/confere o catálogo quando as seis competências já existem. O seed exige exatamente uma atividade corrente por competência/nível, versão inteira positiva, active/ready e peso 1. Versões anteriores dos mesmos códigos são preservadas inativas; seus conteúdos e referências não são sobrescritos. Falta, duplicidade ou conteúdo inválido no JSON causam falha; dados persistidos conflitantes são recusados sem sobrescrita ou exclusão.

## Arquitetura e cálculo

- `assessment_definition.py`: único validador IPIP, com 50 questões obrigatórias/ativas, cinco alternativas por questão, um trait por questão e dez questões por trait.
- `assessment_scoring.py`: único scorer, com `SCORING_VERSION="v1"` e cálculos em Decimal.
- `assessment_levels.py`: regra compartilhada dos níveis.
- `recommendation_algorithm.py`: recomendador inicial preservado, com `ALGORITHM_VERSION="v1"` e seis competências.
- `learning_service.py`: jornadas, acesso por posição, progresso derivado e recomendação contínua `learning-v1`.
- Serviços próprios separam avaliações práticas, personalização, metas, lembretes, conquistas, apoio social, engajamento e pesquisa.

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
| POST | /activity-attempts/{attempt_id}/steps/{step_id} | Resposta tipada, feedback e `passed` para respostas abertas; progresso calculado pelo backend |

As rotas de avaliação, resultados e prática exigem JWT. O questionário não expõe score, value, trait ou reverse_keyed. O retorno das perguntas mantém id/code/text/sort_order/is_required e options id/text/sort_order. A submissão continua:

```json
{"responses":[{"question_id":"UUID","option_id":"UUID"}]}
```

`trait_scores` contém trait_id/code/name/raw_score/normalized_score/centered_score. `scores` contém competency_id/code/name/raw_score/normalized_score/level/level_number. A conclusão e os scores são gravados na mesma transação, com rollback completo em caso de falha.

O recomendador ordena por normalized_score crescente e desempata por comprometimento, gestao_tempo, gestao_estresse, comunicacao, motivacao e assertividade. Seleciona até três atividades ativas/prontas da mesma competência e exatamente do mesmo nível. Com o catálogo oficial íntegro, um resultado válido recebe três itens, inclusive se todos os scores forem 100 (Comprometimento, Gestão de Tempo e Gestão de Estresse, nível 4). Score 100 é elegível, com recommendation_score zero. Sem cobertura, passa à próxima competência; não há fallback entre níveis. A pontuação permanece `(100 - normalized_score) * weight`.

Runs são imutáveis por `(assessment_result_id, algorithm_version)`. POST repetido recupera a run, inclusive vazia. Prefere atividades inéditas quando disponíveis; com uma atividade por competência/nível, a repetição é permitida em uma nova avaliação no mesmo nível. Uma nova prática após conclusão cria outra tentativa. A prática não altera os scores de competências ou traits da avaliação.

## Catálogo e execução

O catálogo oficial contém exclusivamente Comprometimento, Gestão de Tempo, Gestão de Estresse, Comunicação, Motivação e Assertividade, nessa ordem. Cada competência tem uma atividade nos níveis 1–4. As quatro de Gestão do Tempo mantêm version=1 e conteúdo integralmente preservado; as 20 demais usam version=3 para publicar as instruções de avaliação semântica. As 24 correntes usam is_active=true, content.status=ready e weight=1.0. A [tabela completa](docs/implementation/SoftSkills_Lab_Implementacao.md#9-catálogo-completo) inclui códigos, títulos, níveis, tipos e duração.

| Tipo principal | Atividades |
|---|---:|
| guided_exercise | 3 |
| planning | 4 |
| multiple_choice | 4 |
| classification | 4 |
| ordering | 3 |
| branching_scenario | 6 |

Em uma base vazia, são criadas 24 atividades. Ao atualizar uma base com as versões anteriores, ficam 24 disponíveis e até 40 versões históricas inativas (20 versões 1 e 20 versões 2), preservando IDs, conteúdo, hashes de tentativas e vínculos. Recomendações antigas continuam imutáveis: iniciar uma versão arquivada retorna 409; tentativas já iniciadas podem continuar pelo histórico. Novas avaliações recomendam as versões correntes.

ActivityContent mantém schema_version=1, introduction, steps, final_reflection e completion_mode=required_steps. Níveis 1–3 têm três etapas obrigatórias; nível 4 tem seis definições, das quais quatro são percorridas em cada ramo. As dependências `requires` referenciam etapas anteriores e opções válidas; todos os caminhos têm fechamento.

ActivityAttempt preserva execution_state, content_hash, completed_steps, answers e reflections. O backend calcula o progresso e conclui automaticamente após as etapas obrigatórias alcançáveis: 0→33→67→100 nas sequências de três etapas e 0→17→50→75→100 nos cenários ramificados. Não é possível definir o percentual manualmente. GET /activity-attempts retorna not_started, in_progress, completed, abandoned, resumo e atividades distintas concluídas por competência.

Respostas seguem o tipo da etapa: text, option_id, option_ids, assignments ou allocations. Respostas abertas (`guided_exercise`) são avaliadas por um agente CrewAI selecionado pela competência; o retorno inclui feedback e `passed`. Quando `passed=false`, a etapa não é persistida e o usuário pode tentar novamente. Configure `GOOGLE_API_KEY` ou `GEMINI_API_KEY`; o avaliador usa `GEMINI_MODEL` (por padrão, `gemini/gemini-3.5-flash-lite`) e, em caso de indisponibilidade, tenta `gemini/gemini-4-hydrogen`, `gemini/gemini-3.8-flash` e `gemini/gemini-3.6-flash`, nessa ordem. Falhas de configuração ou avaliação são reportadas, sem aceitar a resposta como aprovada. `CREWAI_TRACING_ENABLED=false` desativa o envio de traces do CrewAI; use `true` para ativá-lo. Respostas estruturadas mantêm feedback predefinido. Classificação/ordenação/planejamento recebem referências para comparação; o backend valida itens, opções e formato, sem corrigir semanticamente o plano ou impor capacidade aos slots. As atividades de Gestão de Estresse tratam de organização cotidiana de pressão. Não incluem diagnóstico ou tratamento.

## Aprendizagem e APIs complementares

`GET /learning-paths` apresenta seis trilhas, entrada recomendada, bloqueios, atividades realizadas e dois percentuais: jornada obrigatória e cobertura do catálogo. O início é idempotente e congela a avaliação de referência. Níveis inferiores são revisão voluntária. A próxima posição é liberada pela conclusão técnica real, sem alterar scores. O início pelo endpoint antigo de recomendações também verifica essas regras; tentativas anteriores legítimas continuam retomáveis.

`GET /learning-recommendations` fornece até três próximas atividades disponíveis. As runs iniciais continuam imutáveis. As avaliações práticas iniciais/finais têm quatro questões por forma; a evolução é a diferença entre scores práticos, separada do Big Five. Sem pré-teste anterior ao treinamento, a evolução não é mensurada.

Há APIs autenticadas de preferências/perfil persuasivo, metas, lembretes internos, conquistas, desafios voluntários, sinais de interação, satisfação e participação científica. Estudos não são ativados nem usuários inscritos pelo seed. Operação e exportação científica ficam em `python -m app.research_admin`, restrito ao PostgreSQL local. POSTs administrativos antigos de catálogo retornam 403; publicação ocorre pelos seeds/ferramentas locais.

`GET /assessments/current`, `/assessments/latest-result` e `/assessments/history` permitem retomada sem depender dos IDs salvos no navegador. Históricos IPIP são paginados. Contratos completos, matriz persuasiva, exemplos e instruções estão no [relatório do backend](docs/implementation/Backend_Completo.md) e na OpenAPI (`/docs`).

## Validações e limites

A validação principal usou PostgreSQL local isolado e serviços reais. Os lotes integrados concluíram 50 tentativas/175 etapas, incluindo as 24 atividades, os 18 caminhos ramificados e todas as 12 formas práticas. Foram validados os quatro níveis de entrada, progressão, revisão, abandono, repetição, evolução positiva/nula/negativa, preferências, incentivos, privacidade e pesquisa. Oito chamadas simultâneas por operação não produziram duplicatas; um erro real de trigger confirmou rollback conjunto da tentativa e dos efeitos.

Passaram publicação em banco vazio, upgrade com dados anteriores, retomada de tentativa antiga, idempotência dos seeds, Alembic check, hashes de preservação e três testes automatizados existentes compatíveis. Os dados de validação foram revertidos ou removidos exclusivamente dos bancos isolados, com conferência do snapshot. A publicação no banco de uso preservou todas as linhas anteriores.

Não houve alteração do frontend, questionário, cálculos, matriz, níveis, catálogo de atividades, motor ou recomendador inicial. As novas telas e sinais do frontend ainda precisam de integração. A validade pedagógica, equivalência empírica dos instrumentos e realização do estudo científico são etapas distintas da validação técnica. Sem commit, push ou merge.
