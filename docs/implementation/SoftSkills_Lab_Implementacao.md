# SoftSkills Lab — primeira versão oficial do backend

## Decisão de produto e estado anterior

**O questionário anterior de 3 competências e 6 questões era um protótipo de desenvolvimento e não possuía respostas reais de usuários. Por isso não foi mantido como uma versão oficial separada.** Esta informação foi fornecida pelo responsável pelo produto; as tabelas não possuem indicador de ambiente/origem que permita inferi-la apenas consultando registros.

Antes desta correção havia dois questionários publicados: versão 1 com seis questões e versão 2 com 27. O scoring escolhia arredondamento inteiro ou duas casas conforme a versão; o serviço de recomendações selecionava entre dois algoritmos; seeds dependiam do bootstrap do protótipo; tentativas vindas de runs v1 usavam percentual manual e runs v2 inicializavam execução estruturada.

Agora há uma única implementação oficial:

```text
Assessment Version 1 → 27 questões → 9 competências
→ scoring_version="v1" → 9 scores → níveis 1..4
→ algorithm_version="v1" → até 3 atividades da mesma competência/nível
→ ActivityAttempt → etapas → progresso → conclusão
→ nova AssessmentSession da mesma Assessment Version 1
```

As 18 páginas de [SoftSkills_Lab_V2_Especificacao_Funcional.pdf](../specifications/SoftSkills_Lab_V2_Especificacao_Funcional.pdf) foram relidas integralmente antes das alterações, assim como a documentação técnica anterior. Conteúdo pedagógico e regras funcionais continuam válidos; a nomenclatura V2 e a coexistência com o protótipo foram superadas pela decisão acima. O PDF não foi alterado.

## Arquitetura e simplificação

Permanece `route → service → repository → model → PostgreSQL`, com FastAPI, SQLAlchemy 2, Psycopg, Pydantic e JWT. Nenhuma dependência nova.

- `SUPPORTED_COMPETENCY_CODES` representa apenas o conjunto oficial de nove competências; removida a constante paralela V2.
- `OFFICIAL_ASSESSMENT_VERSION=1`, `SCORING_VERSION="v1"` e `ALGORITHM_VERSION="v1"` identificam as regras atuais.
- `assessment_definition.py` valida o único questionário oficial. Não existe resolução entre scoring antigo e novo.
- `assessment_scoring.py` soma três respostas e normaliza por nove; removidos arredondamento inteiro do protótipo, ponderação/reverse scoring e perguntas opcionais do cálculo oficial.
- `recommendation_algorithm.py` contém exclusivamente a seleção por competência e nível; o arquivo paralelo foi removido.
- Repositories de atividades/progresso usam o mesmo escopo de nove competências, sem parâmetro de seleção v1/v2.
- Novos starts sempre inicializam execução estruturada; não existe modo legacy/manual no serviço ou schema de execução.
- O endpoint PATCH progress permanece como resposta de domínio 409, após ownership, orientando usar steps; não grava percentual arbitrário.

As verificações de versão recusam instrumentos/resultados não suportados; não encaminham a uma implementação antiga. O seed possui uma opção de conversão pontual de definições de desenvolvimento não utilizadas. Esse reconhecimento de dados antigos fica isolado no seed e não é um algoritmo de produto.

Os endpoints de catálogo ainda permitem preparar versões draft futuras. Só a versão oficial 1 publicada participa do fluxo atual de avaliações. Dados do protótipo que permanecerem no banco não são servidos como avaliação oficial; a API exige o questionário de 27 questões.

## Infraestrutura de versionamento e migrations

Foram mantidos AssessmentVersion, AssessmentResult.scoring_version, RecommendationRun.algorithm_version e Activity.version. Nenhum model ou migration foi alterado nesta correção. Não foi necessária migration nova: a mudança é de regras, organização dos seeds e significado da primeira versão, sem mudança estrutural.

A revisão atual continua `8e42b691c503`, descendente de `4c8e2a901b76`. O nome histórico do arquivo `8e42b691c503_activity_content_and_execution_v2.py` permanece, pois já foi aplicado.

Continuam vigentes:

| Estrutura | Campos/constraints preservados |
|---|---|
| Activity | code, version, level, content JSONB |
| ActivityAttempt | execution_state JSONB; status e progresso |
| Activity | UNIQUE(code,version), level 1..4, version positiva e metadados completos ou todos nulos |
| RecommendationRun | UNIQUE(assessment_result_id,algorithm_version) |
| ActivityAttempt | status oficial e progresso 0..100 |

A nulabilidade de campos de Activity e o default `{}` de execution_state no banco não exigem alteração estrutural. O serviço oficial sempre exige conteúdo pronto e inicializa estado completo; `{}` não se torna uma tentativa manual. Tentativas de desenvolvimento com estado inválido requerem limpeza/revisão, sem ramo de compatibilidade.

No futuro, uma mudança real no instrumento pode criar versão 2, scoring v2 e outro algoritmo. Isso exige implementar regras e estratégia histórica próprias naquele momento; repetir a avaliação atual não é uma mudança de instrumento.

## Seed único e segurança da consolidação

Comando principal: `python -m app.seed`.

`seed.py` coordena `seed_assessment.py` e `seed_activities.py` na mesma transação. Dados ficam em `seed_data/assessment.json` e `seed_data/activities.json`; `seed_common.py` centraliza a conferência de conflitos. Os arquivos de perguntas do protótipo foram removidos; não há bootstrap de seis questões nem comandos v1/v2.

Em banco limpo, cria diretamente:

| Entidade | Quantidade |
|---|---:|
| Competencies | 9 |
| AssessmentInstrument | 1 |
| AssessmentVersion oficial publicada | 1, número 1 |
| Questions | 27 |
| QuestionOptions | 108 |
| QuestionCompetencies | 27 |
| Activities | 36 |
| ActivityCompetencies | 36 |
| Activities ativas | 1 |
| Activities inativas | 35 |

IDs novos são determinísticos com UUID5. Instrumento, competências e atividades reconhecidas existentes são reutilizados; não se exige cadastro prévio das três competências originais. Reexecução confere os valores sem sobrescrever conteúdo publicado. Divergências abortam a transação.

O seed usa advisory lock transacional para serializar a primeira criação do instrumento e row locks nas versões/competências. A operação normal não substitui definições antigas automaticamente. Para consolidar definições reconhecidas sem uso, existe a opção explícita `--consolidate-unused`:

1. Identifica o protótipo Q1..Q6 e a antiga versão 2 com os 27 códigos oficiais, no instrumento esperado.
2. Bloqueia as linhas de versão e confere dependências de sessões/respostas, inclusive antes de executar qualquer remoção.
3. Se houver dependências, aborta com as contagens e orientação para revisão/reset local; não há opção de forçar a remoção.
4. Se não houver dependências e a opção foi informada, reaproveita o ID da versão 1, remove somente as definições substituídas e a antiga versão 2 reconhecida, sem cascade.
5. Publica as 27 questões como versão 1 apenas após validar os dados. A mesma transação inclui o catálogo.

Versões desconhecidas, conteúdo não reconhecido e versões aposentadas são recusados. As foreign keys continuam protegendo dependências. A opção não é executada por migrations e não constitui um reset genérico de produção. Publicações oficiais já existentes com conteúdo diferente geram conflito, não substituição silenciosa.

## Questionário, competências e resultados

Ordem oficial e de desempate:

1. criatividade — Criatividade, Originalidade e Iniciativa;
2. resolucao — Resolução de Problemas Complexos;
3. critico — Pensamento Crítico e Inovação;
4. gestao_tempo — Gestão de Tempo;
5. gestao_estresse — Gestão de Estresse;
6. lideranca — Liderança;
7. comunicacao — Comunicação;
8. motivacao — Motivação;
9. assertividade — Assertividade.

Os códigos são CRI, RES, CRIT, TEM, EST, LID, COM, MOT, ASS, intercalados para sufixo `_01`, depois `_02`, depois `_03`; sort_order 1..27. Os textos, alternativas e valores são os do PDF, mantidos nos dados consolidados. Cada competência tem três questões, cada questão quatro alternativas com valores 0/1/2/3, uma associação, weight=1 e reverse_scored=false. Todas são obrigatórias e ativas. A API continua ocultando os valores internos das alternativas.

A conclusão valida ownership, versão/configuração oficial, quantidade de respostas, vínculo pergunta/opção e existência de exatamente nove competências. Resultado e nove scores são persistidos junto com o encerramento da sessão, sob lock e na mesma transação. Não há aceitação de scores enviados pelo frontend.

```text
SCORING_VERSION = "v1"
raw_score = resposta_1 + resposta_2 + resposta_3        # 0..9
normalized_score = ROUND_HALF_UP(raw_score / 9 * 100, 2 casas)
2 + 2 + 2 → raw 6 → 66,67 → Intermediário / 3
```

| Intervalo | Nível | Nome |
|---|---:|---|
| 0 ≤ score < 25 | 1 | Inicial |
| 25 ≤ score < 50 | 2 | Em desenvolvimento |
| 50 ≤ score < 75 | 3 | Intermediário |
| 75 ≤ score ≤ 100 | 4 | Avançado |

A regra é centralizada em score_level e valida intervalo/valor finito. O resultado expõe scoring_version, nove scores e o foco de menor pontuação. A consulta rejeita resultados de formato incompatível, sem reinterpretar os três scores do protótipo.

## Recomendador oficial

Somente `algorithm_version="v1"`. O backend usa o resultado persistido e exige exatamente um score para cada competência oficial. Não aceita versão/score do cliente.

Remove score 100; ordena percentuais crescentes e usa a ordem fixa das nove competências para desempatar. Converte o score em nível e busca atividade ativa com conteúdo pronto da mesma competência e exatamente do mesmo nível. Se não houver, passa à próxima competência; não sobe nem desce nível. Percorre a lista até três itens ou esgotamento. Pode produzir zero itens; não existe corte em 75%.

Prefere atividades ainda não concluídas dentro do mesmo par competência/nível. Quando todas foram concluídas, permite repetição, explicitada na razão. Peso oficial 1; `recommendation_score=(100-normalized_score)*weight`. Para candidatos da mesma competência/nível, desempata por pontuação, código, versão pedagógica mais recente e ID. Não repete a mesma atividade dentro da run.

Run e itens são gravados atomicamente, com lock no resultado e constraint única. Repetir POST devolve a run existente; GET não regenera. Reavaliação gera novo resultado e pode gerar outra run. Nenhuma atividade concluída aumenta score ou nível.

## Activity e conteúdo

As 36 atividades foram mantidas, incluindo seus códigos, versões, níveis, tipos, metadados e conteúdo. A versão pedagógica atual de cada uma é 1. As três atividades conhecidas conservam seus IDs quando presentes; o mapeamento por ID/título é limitado a correspondências inequívocas. Isso evita duplicar catálogo, sem manter scoring do protótipo.

Somente Desafio: 5 Porquês está ativo, com cinco instruções já existentes convertidas em steps guided_exercise. As 35 restantes têm título, nível, tipo e mecânica, mas faltam situações concretas, etapas, opções/itens, feedbacks ou ramificações aprovadas. Não foi inventado conteúdo para ativá-las. Nenhuma competência tem cobertura ativa dos quatro níveis.

Activity.content mantém schema_version, status draft/ready, introduction, completion_mode, steps e final_reflection. Steps possuem id, type, prompt, required, options, items, requires e feedback. Opções têm id/label/feedback; dependências só referenciam etapas anteriores, sem ciclos, com opção condicional válida. Conteúdo draft não pode ser recomendado ou iniciado.

| Tipo | Resposta dentro de answer | Validação |
|---|---|---|
| guided_exercise | type, text | Texto não vazio |
| multiple_choice | type, option_id | Opção válida do step |
| branching_scenario | type, option_id | Opção e dependências do caminho |
| ordering | type, option_ids | Permutação completa sem duplicatas |
| classification | type, assignments | Cada item mapeado a categoria válida |
| planning | type, allocations | Cada item mapeado a slot válido |

Os schemas seguem estritos, com campos extras proibidos. Não há IA nem correção pedagógica inventada. Feedback é somente o cadastrado no step/opção; ausência retorna lista vazia.

## ActivityAttempt e progresso

Toda nova tentativa oficial recebe execution_state completo, com `schema_version=1`, `mode="structured"`, activity_code, activity_version, content_hash, completed_steps, answers e reflections. O hash protege contra alteração da definição sob uma tentativa existente. Modificação pedagógica significativa exige outra linha Activity/version, preservando a anterior.

O início bloqueia o usuário para evitar duas tentativas abertas concorrentes. Reutiliza uma tentativa aberta da mesma atividade e mantém sua origem. Modificações bloqueiam a tentativa. Estado, progresso e status são gravados na mesma transação.

Submissão exige ownership, tentativa não abandonada, step existente, tipo/opção válidos e dependências satisfeitas. Etapas obrigatórias anteriores aplicáveis precisam estar concluídas. Repetir a mesma resposta/reflexão é idempotente; mudar uma etapa concluída é recusado. As escolhas imutáveis impedem regressão de caminho/progresso.

Progresso = steps obrigatórios aplicáveis concluídos / steps obrigatórios aplicáveis × 100, arredondamento inteiro. Ramos possíveis ainda não resolvidos entram no denominador; ramos impossíveis são excluídos. Enquanto faltar requisito, o percentual é limitado a 99 para não concluir por arredondamento. O progresso nunca diminui. Para os cinco steps ativos atuais, avança 20 pontos por etapa.

Todos os obrigatórios concluídos → progress=100, status=completed, completed_at e last_accessed_at preenchidos. POST complete recusa conclusão antecipada. No modo de conteúdo `completion_mode=explicit`, permitido apenas para guided_exercise com steps opcionais, a conclusão explícita continua disponível. Isso é uma regra do conteúdo estruturado, não o antigo percentual manual.

Tentativas concluídas não voltam a in_progress. Abandonar preserva execution_state e percentual; a tentativa não reabre. Outra prática cria outra tentativa quando não há aberta. Nenhuma rotina de prática grava AssessmentResultScore.

## API e reavaliação

URLs, JWT, política 404 para recurso alheio e configuração CORS foram mantidos. O questionário ativo e novas sessões usam a Assessment Version 1 oficial. Finalização usa a única regra de scoring v1; POST/GET recomendações usam o único algoritmo v1. A versão não é escolhida pelo cliente.

POST `/activity-attempts/{attempt_id}/steps/{step_id}`:

```json
{"answer":{"type":"guided_exercise","text":"Resposta do usuário"},"reflection":"Reflexão opcional"}
```

Retorno: `{"attempt": ActivityAttemptResponse, "step_id": "step_1", "feedback": []}`. História lista estado e metadados; consulta individual inclui também content para retomada. ExecutionState agora exige code/version/hash e só admite mode structured. PATCH progress sempre retorna 409 para tentativa própria, sem atualização; tentativa alheia/inexistente continua 404.

Reavaliação de janeiro e março usa a mesma Assessment Version 1 enquanto o instrumento for o mesmo. Cada POST start cria outra AssessmentSession; a conclusão cria outro AssessmentResult. O número da versão não é um contador de tentativas.

## Banco local e limpeza opcional de desenvolvimento

O banco original `softskills`, configurado no `.env`, foi inspecionado e preservado:

| Registro | Quantidade anterior e preservada |
|---|---:|
| AssessmentVersions | 2: protótipo 1 e anterior 2 |
| Questions / options / vínculos | 33 / 132 / 33 |
| AssessmentSessions | 1, completed, vinculada ao protótipo |
| AssessmentResponses | 6 |
| AssessmentResults | 1, scoring_version v1 do protótipo |
| AssessmentResultScores | 3 |
| RecommendationRuns / items / ActivityAttempts | 0 / 0 / 0 |
| Competencies / Activities | 9 / 36 |

A dependência impede consolidar esse banco automaticamente. `python -m app.seed --consolidate-unused` foi executado e recusou com mensagem de uma sessão/seis respostas. Hashes das linhas antes/depois confirmaram que nenhuma tabela foi alterada. Não se conclui que registros são descartáveis pelo formato: sua natureza de desenvolvimento vem da informação do produto.

Foi criado **softskills_official_dev**, banco separado no PostgreSQL local, para executar migrations e seed do zero. Está pronto para uso, sem usuários ou dados de participação. O `.env` não foi editado. Para usar esse banco já preparado:

```bash
source .venv/bin/activate
export POSTGRES_DB=softskills_official_dev
alembic upgrade head
python -m app.seed
alembic check
uvicorn app.main:app --reload
```

A alternativa abaixo serve **somente para limpar os dados de participação do banco de desenvolvimento original**, depois de revisão/backup e com a API parada. **Não foi executada nesta tarefa.** Preserva usuários, competências e atividades; remove todas as sessões/respostas/resultados/runs/tentativas daquele banco, não apenas a sessão inspecionada. Não utiliza CASCADE. O prompt e a conferência de host/nome evitam executar sem escolha explícita:

```bash
POSTGRES_DB=softskills .venv/bin/python - <<'PY'
from sqlalchemy import text
from app.db.session import engine

if engine.url.host != "localhost" or engine.url.database != "softskills":
    raise SystemExit("Destino inesperado; limpeza cancelada")
# Em heredoc, a confirmação deve vir do terminal, não do stdin do programa.
with open('/dev/tty', 'r+') as terminal:
    terminal.write('Apagar TODOS os dados de participação do banco local de desenvolvimento softskills? Digite LIMPAR DESENVOLVIMENTO: ')
    terminal.flush()
    confirmation = terminal.readline().strip()
if confirmation != "LIMPAR DESENVOLVIMENTO":
    raise SystemExit("Limpeza cancelada")
with engine.begin() as connection:
    connection.execute(text('''TRUNCATE TABLE
        activity_attempts, recommendation_items, recommendation_runs,
        assessment_result_scores, assessment_results,
        assessment_responses, assessment_sessions RESTRICT'''))
print("Dados de participação de desenvolvimento removidos")
PY
POSTGRES_DB=softskills .venv/bin/python -m app.seed --consolidate-unused
```

Depois dessa limpeza opcional, a consolidação reutiliza a versão 1 e remove a definição reconhecida da antiga versão 2. A alternativa recomendada para continuar agora é usar o banco separado já preparado, que dispensa exclusão de dados.

## Validações desta correção

- compileall de app/alembic e imports: concluídos.
- OpenAPI: 37 caminhos; schema de execução e novo contrato de progresso gerados.
- Uvicorn iniciado em 127.0.0.1:8017 com POSTGRES_DB=softskills_official_dev; encerrado após a conferência. GET openapi.json retornou 200; recurso de tentativas sem JWT retornou 401.
- Em banco vazio, `alembic upgrade head` aplicou todas as migrations existentes até 8e42b691c503.
- `alembic check`: **No new upgrade operations detected.**
- Seed criou diretamente uma versão 1 publicada de 27 questões, sem versão 2 ou questionário de seis questões.
- Seed repetido: comparação das linhas, incluindo IDs e timestamps, não encontrou mudanças nas oito tabelas de catálogo.
- Contagens: 9 competências; 1 instrumento; 1 versão; 27 questões; 108 opções; 27 vínculos; 36 atividades e associações. Três questões por competência, quatro opções por questão, pesos 1, reverse_scored=false. Quatro níveis em cada competência. Uma atividade ativa e 35 inativas.
- Cálculo manual em memória com alternativas reais de valor 2: nove scores raw=6, normalized=66.67, Intermediário, scoring v1. Nenhum resultado de demonstração persistido.
- Recomendador v1 com o catálogo real: nível 3 sem cobertura retorna zero; resolução no nível 1 encontra uma atividade; score 100 exclui a competência. Sem fallback para nível diferente.
- Banco original: conversão recusada com contagem clara; hashes confirmaram preservação de suas 14 tabelas inspecionadas.
- Conteúdo das 27 perguntas/alternativas e catálogo comparados com os arquivos anteriores; somente metadados de versão/proveniência foram ajustados.
- PDF, frontend, testes, models, dependências e migrations preexistentes comparados por hashes e preservados. Nenhum commit/push.

Não houve criação, modificação ou execução de testes automatizados, fixtures, mocks ou instalação de dependências de teste. Os testes existentes descrevem parte dos contratos antigos e precisam de revisão separada. A submissão HTTP autenticada completa, concorrência e os seis tipos interativos não foram exercitados em uma suíte nesta tarefa. A conversão destrutiva sem dependências foi revisada, mas não exercitada criando um protótipo artificial; a recusa no banco real e o seed em banco limpo foram conferidos.

## Pendências

- Escolher o banco oficial preparado via POSTGRES_DB ou revisar/limpar explicitamente o banco de desenvolvimento antigo. A API sobre o `.env` anterior rejeita a definição de seis questões; não haverá compatibilidade com o protótipo.
- Completar pedagogicamente as 35 atividades inativas, sem fabricar cenários/alternativas/feedbacks.
- Atualizar a nomenclatura do PDF em tarefa separada; o arquivo permanece intacto e seu nome ainda contém V2.
- Atualizar/validar os testes e integrar frontend em tarefas separadas, conforme escopo solicitado.
- O fluxo está preparado para versionamento futuro real, mas não implementa algoritmos futuros antes de existir uma mudança de produto.

## Catálogo completo

Todos os registros abaixo têm `version=1` e peso 1. Apenas a linha marcada ativa tem conteúdo executável; todas as demais estão inativas pelos motivos descritos acima.

| code | Título | Competência | Nível | Tipo | Estado |
|---|---|---|---:|---|---|
| `criatividade_tres_caminhos` | Três caminhos | criatividade | 1 | guided_exercise | inativa |
| `criatividade_tres_solucoes` | Três Soluções | criatividade | 2 | guided_exercise | inativa |
| `criatividade_mude_uma_regra` | Mude uma regra | criatividade | 3 | branching_scenario | inativa |
| `criatividade_inove_sob_restricoes` | Inove sob restrições | criatividade | 4 | branching_scenario | inativa |
| `resolucao_desafio_5_porques` | Desafio: 5 Porquês | resolucao | 1 | guided_exercise | **ativa** |
| `resolucao_mapa_de_causas` | Mapa de Causas | resolucao | 2 | planning | inativa |
| `resolucao_qual_solucao_escolher` | Qual solução escolher? | resolucao | 3 | multiple_choice | inativa |
| `resolucao_o_plano_parou_de_funcionar` | O plano parou de funcionar | resolucao | 4 | branching_scenario | inativa |
| `critico_fato_opiniao_ou_suposicao` | Fato, opinião ou suposição? | critico | 1 | classification | inativa |
| `critico_que_evidencia_falta` | Que evidência falta? | critico | 2 | classification | inativa |
| `critico_compare_os_argumentos` | Compare os argumentos | critico | 3 | multiple_choice | inativa |
| `critico_decisao_sob_incerteza` | Decisão sob incerteza | critico | 4 | branching_scenario | inativa |
| `gestao_tempo_organize_o_seu_dia` | Organize o seu dia | gestao_tempo | 1 | planning | inativa |
| `gestao_tempo_monte_sua_semana` | Monte sua semana | gestao_tempo | 2 | planning | inativa |
| `gestao_tempo_um_dia_com_prioridades_concorrentes` | Um dia com prioridades concorrentes | gestao_tempo | 3 | planning | inativa |
| `gestao_tempo_replaneje_sem_perder_o_objetivo` | Replaneje sem perder o objetivo | gestao_tempo | 4 | branching_scenario | inativa |
| `gestao_estresse_o_que_esta_me_estressando` | O que está me estressando? | gestao_estresse | 1 | classification | inativa |
| `gestao_estresse_escolha_sua_estrategia` | Escolha sua estratégia | gestao_estresse | 2 | multiple_choice | inativa |
| `gestao_estresse_o_que_voce_pode_mudar` | O que você pode mudar? | gestao_estresse | 3 | multiple_choice | inativa |
| `gestao_estresse_um_imprevisto_varias_decisoes` | Um imprevisto, várias decisões | gestao_estresse | 4 | branching_scenario | inativa |
| `lideranca_o_que_um_bom_lider_faria` | O que um bom líder faria? | lideranca | 1 | multiple_choice | inativa |
| `lideranca_divida_as_responsabilidades` | Divida as responsabilidades | lideranca | 2 | planning | inativa |
| `lideranca_o_grupo_esta_em_desacordo` | O grupo está em desacordo | lideranca | 3 | branching_scenario | inativa |
| `lideranca_lidando_com_uma_crise_no_projeto` | Lidando com uma crise no projeto | lideranca | 4 | branching_scenario | inativa |
| `comunicacao_quem_entendeu_o_que` | Quem entendeu o quê? | comunicacao | 1 | classification | inativa |
| `comunicacao_reescreva_a_mensagem` | Reescreva a mensagem | comunicacao | 2 | ordering | inativa |
| `comunicacao_falar_ouvir_e_confirmar` | Falar, ouvir e confirmar | comunicacao | 3 | branching_scenario | inativa |
| `comunicacao_mesma_mensagem_publicos_diferentes` | Mesma mensagem, públicos diferentes | comunicacao | 4 | branching_scenario | inativa |
| `motivacao_o_que_me_move` | O que me move? | motivacao | 1 | classification | inativa |
| `motivacao_transforme_o_objetivo_em_metas` | Transforme o objetivo em metas | motivacao | 2 | planning | inativa |
| `motivacao_quando_a_motivacao_diminui` | Quando a motivação diminui | motivacao | 3 | multiple_choice | inativa |
| `motivacao_do_plano_a_persistencia` | Do plano à persistência | motivacao | 4 | branching_scenario | inativa |
| `assertividade_passivo_agressivo_ou_assertivo` | Passivo, agressivo ou assertivo? | assertividade | 1 | classification | inativa |
| `assertividade_monte_sua_resposta` | Monte sua resposta | assertividade | 2 | ordering | inativa |
| `assertividade_dizer_o_que_penso_sem_ferir_o_outro` | Dizer o que penso sem ferir o outro | assertividade | 3 | multiple_choice | inativa |
| `assertividade_uma_semana_varios_desafios` | Uma semana, vários desafios | assertividade | 4 | branching_scenario | inativa |


## Arquivos consolidados

Removidos como implementações/dados do protótipo: `app/seed_data/assessment_v1.json`, `app/seed_data/activities_v1.json` e os corpos antigos de `app/seed.py`, `app/seed_activities.py` e `app/services/recommendation_algorithm.py`. Os três últimos caminhos continuam existindo com a implementação oficial.

Movimentos/consolidações:

| Origem | Destino |
|---|---|
| app/seed_assessment_v2.py | app/seed_assessment.py |
| app/seed_activities_v2.py | app/seed_activities.py, consolidado com helpers |
| app/seed_data/assessment_v2.json | app/seed_data/assessment.json |
| app/seed_data/activities_v2.json | app/seed_data/activities.json |
| app/services/assessment_versioning.py | app/services/assessment_definition.py |
| app/services/recommendation_algorithm_v2.py | app/services/recommendation_algorithm.py |
| docs/implementation/SoftSkills_Lab_V2_Implementacao.md | docs/implementation/SoftSkills_Lab_Implementacao.md |

Criado `app/seed_common.py` para conferir conflitos sem dependências circulares entre seeds. Os caminhos antigos acima foram removidos, sem wrappers v1/v2.

Demais arquivos alterados:

- `.gitignore`
- `README.md`
- `app/core/development.py`
- `app/repositories/activity_repository.py`
- `app/repositories/assessment_session_repository.py`
- `app/repositories/progress_repository.py`
- `app/schemas/activity_content.py`
- `app/schemas/progress.py`
- `app/seed.py`
- `app/seed_activities.py`
- `app/services/assessment_scoring.py`
- `app/services/assessment_session_service.py`
- `app/services/progress_service.py`
- `app/services/recommendation_algorithm.py`
- `app/services/recommendation_service.py`

Não houve alteração de routes, models ou migrations nesta correção; os contratos mudam pelos schemas/services. A documentação recente foi substituída por este relatório oficial, e README aponta para ele. Documentos de etapas anteriores permanecem somente como arquivo histórico do desenvolvimento.
