# SoftSkills Lab — implementação do backend V2

## Escopo e fonte

Implementação exclusiva do backend, a partir das 18 páginas de [SoftSkills_Lab_V2_Especificac   ao_Funcional.pdf](../specifications/SoftSkills_Lab_V2_Especificacao_Funcional.pdf), lidas integralmente. O PDF não foi alterado. IMPLEMENTACAO.md e RECOMENDACOES_E_PROGRESSO.md permanecem como relatórios históricos V1.

A V2 adiciona seis competências às três existentes, publica AssessmentVersion 2 no mesmo instrumento e fornece infraestrutura de recomendação e execução por etapas. O catálogo tem 36 atividades versionadas: **1 ativa e 35 inativas**. Isso não representa cobertura pedagógica completa: nenhuma competência tem hoje atividades ativas nos quatro níveis. Não foram inventados cenários, alternativas, feedbacks ou reflexões para preencher lacunas.

Frontend, testes, dependências, migrations antigas, dados dos seeds V1 e algoritmo de recomendação V1 foram preservados. Não foram executados testes automatizados nem feitos commit ou push.

## Arquitetura e histórico

Mantém `route → service → repository → model → PostgreSQL`, SQLAlchemy 2, Pydantic, JWT e os handlers existentes de AssessmentError/DevelopmentError. Serviços de scoring, recomendação e execução contêm as regras; repositories fazem leitura, locks e persistência. Os schemas validam o contrato JSON.

O instrumento não foi duplicado. A seleção publicada existente (`published_at DESC`, número da versão, UUID) retorna V2 após sua publicação. V1 permanece publicada, com perguntas, opções, associações, sessões e resultados intactos. Sessões já iniciadas usam o próprio `assessment_version_id`, inclusive na conclusão. Não existe escolha de algoritmo ou score enviada pelo cliente.

Runs são imutáveis e únicas por `(assessment_result_id, algorithm_version)`. Uma nova avaliação cria nova sessão e novo resultado; recomendações posteriores não sobrescrevem runs anteriores. Concluir ou abandonar prática nunca altera AssessmentResultScore. Não há agendamento de reavaliação.

## Banco e migration

Nova migration `alembic/versions/8e42b691c503_activity_content_and_execution_v2.py`:

- `revision = 8e42b691c503`;
- `down_revision = 4c8e2a901b76`;
- Activity: `code VARCHAR(160)`, `version INTEGER`, `level INTEGER`, `content JSONB`, todos nullable para legado;
- ActivityAttempt: `execution_state JSONB NOT NULL DEFAULT '{}'`;
- `uq_activity_code_version`: unicidade de código/versão;
- `ck_activity_level`: nível entre 1 e 4, quando preenchido;
- `ck_activity_version`: versão positiva, quando preenchida;
- `ck_activity_versioned_metadata`: código, versão e nível todos ausentes ou todos presentes;
- `ck_activity_attempt_status`: not_started, in_progress, completed ou abandoned;
- preservada a constraint existente de progresso 0..100.

Não há backfill pedagógico ou inserts na migration. Dados históricos desconhecidos podem continuar sem os campos V2. O seed enriquece somente correspondências conhecidas. Uma situação antiga com status inválido faz a migration abortar, sem reescrever dados; a inspeção local anterior não encontrou esses casos. A migration foi aplicada com sucesso. O downgrade remove as novas colunas; não foi executado, pois descartaria conteúdo V2.

Os models usam JSON com variante JSONB para PostgreSQL, sem remover a compatibilidade de definição dos metadados com SQLite. Nenhum teste SQLite foi executado.

## Avaliação V2 e seeds

`python -m app.seed_assessment_v2` utiliza `app/seed_data/assessment_v2.json`. Requer o instrumento e as três competências V1 existentes. Cria somente as seis competências ausentes. Reutiliza IDs existentes, cria os novos com UUID5, valida conflitos e publica a versão apenas depois de validar o questionário inteiro.

Dados finais do escopo V2:

| Entidade/regra | Resultado |
|---|---:|
| Competências | 9 |
| Instrumentos existentes reutilizados | 1 |
| Nova AssessmentVersion | 2 |
| Questões V2 obrigatórias e ativas | 27 |
| Alternativas V2 | 108 |
| QuestionCompetencies V2 | 27 |
| Questões por competência | 3 |
| Alternativas por questão | 4, valores internos 0/1/2/3 |
| Peso de cada associação | 1 |
| reverse_scored | false |

A ordem é CRI, RES, CRIT, TEM, EST, LID, COM, MOT, ASS para o sufixo `_01`, depois `_02` e `_03`. Textos e alternativas foram transcritos do PDF, normalizando apenas quebras de linha de diagramação. Os nomes de aspecto ficam nos dados do seed como referência editorial. Os valores de alternativas continuam internos.

Ambos os seeds V2 são transacionais e idempotentes: conferem campos existentes, abortam com mensagem de conflito e rollback se houver divergência e não sobrescrevem versões publicadas. O seed da avaliação bloqueia o instrumento; o de atividades bloqueia as nove competências em ordem estável. Seeds simultâneos seguem a mesma ordem de locks.

`python -m app.seed_activities_v2` cadastra os 36 pares competência/nível, todos com `version=1`, uma associação principal e `weight=1`. Valida conteúdo com Pydantic, unicidade e completude para ativação. Reutiliza os IDs de 5 Porquês, Mapa de Causas e Três Soluções. Ambiguidade de título/ID, metadados conflitantes ou vínculos históricos adicionais interrompem a transação; nenhum vínculo é removido.

As descrições, instruções, dificuldades e durações dos três registros conhecidos são preservadas. `difficulty` permanece apresentação, sem governar nível. Mapa de Causas mantém sua estimativa histórica de 15 minutos; as estimativas dos registros novos usam o limite superior da faixa do PDF: 10, 12, 15 e 20 minutos. Mecânicas oficiais ficam em `content.introduction` dos registros incompletos. Os tipos antes nulos de Mapa de Causas e Três Soluções passam a planning e guided_exercise. Por isso o seed congelado `app.seed_activities` rejeita esses registros enriquecidos se reexecutado; após V2, utilize os seeds V2. A API e o histórico V1 continuam utilizáveis.

## Scoring e níveis

`resolve_scoring_version` consulta `AssessmentVersion.version` da sessão: 1 → v1; 2 → v2; versões não suportadas geram 409. O mesmo cálculo genérico de normalização continua em `assessment_scoring.py`; muda apenas a precisão conforme a versão validada.

V1 conserva arredondamento inteiro com ROUND_HALF_UP (equivalente ao Math.round para percentuais não negativos). V2 exige 27 respostas válidas e a configuração oficial de três questões 0..3 por competência, peso 1, sem inversão. Antes de persistir, exige exatamente nove scores com competências distintas.

```text
raw_score = resposta_1 + resposta_2 + resposta_3        # 0..9
normalized_score = ROUND_HALF_UP(raw_score / 9 * 100, 2 casas)
2 + 2 + 2 = 6 → 66,67 → Intermediário, nível 3
```

A regra central `score_level` atende as duas versões:

| Intervalo normalizado | Número | Nome |
|---|---:|---|
| 0 ≤ score < 25 | 1 | Inicial |
| 25 ≤ score < 50 | 2 | Em desenvolvimento |
| 50 ≤ score < 75 | 3 | Intermediário |
| 75 ≤ score ≤ 100 | 4 | Avançado |

Os intervalos contínuos esclarecem as casas decimais entre as faixas inteiras apresentadas no PDF. Score exatamente 100 continua Avançado no resultado, mas não recebe recomendação V2. A regra não usa difficulty textual.

Resultado, nove scores e encerramento da sessão são gravados na transação existente sob lock da sessão. Nenhum score histórico é recalculado.

## Recomendador

O serviço resolve `algorithm_version` exclusivamente pelo `scoring_version` persistido do resultado pertencente ao usuário. v1 chama o arquivo original `recommendation_algorithm.py`, que não foi alterado; v2 chama `recommendation_algorithm_v2.py`. Não há endpoint V2 duplicado.

O V2 verifica exatamente um score para cada uma das nove competências e percentuais finitos em 0..100. Remove score 100; ordena percentuais crescentes, com desempate fixo: criatividade, resolucao, critico, gestao_tempo, gestao_estresse, lideranca, comunicacao, motivacao, assertividade.

Percorre essa ordem até encontrar três itens ou esgotar as competências. Exige atividade ativa, conteúdo estruturado pronto, mesma competência e exatamente o nível calculado. Ausência de atividade nesse nível pula a competência; não busca outro nível. Não há corte em 75. Uma run com zero itens é válida e também fica persistida/imutável.

Dentro do mesmo par competência/nível, prefere atividades ainda não concluídas. Se todas as elegíveis foram concluídas, permite repetição. Abandono não equivale a conclusão. Uma atividade não se repete na mesma run. A pontuação é `(100 - normalized_score) * weight`, com quatro casas decimais. Para múltiplos candidatos da mesma competência e nível, desempata por maior pontuação, código, versão pedagógica mais recente e ID. A regra principal de competências não depende de UUID.

A razão persistida informa competência, percentual e nível, além do motivo de repetição quando aplicável. O usuário não envia scores nem pesos. Criação de run e itens usa a transação existente, lock no resultado e tratamento da constraint única; repetir POST devolve a mesma run. GET não regenera recomendações.

## Contrato de Activity.content

`ActivityContent` usa `extra=forbid`, tipos estritos e `schema_version=1`:

```json
{
  "schema_version": 1,
  "status": "ready",
  "introduction": "Texto aprovado da atividade",
  "completion_mode": "required_steps",
  "steps": [{
    "id": "step_1",
    "type": "guided_exercise",
    "prompt": "Descreva o problema em uma frase.",
    "required": true,
    "options": [],
    "items": [],
    "requires": [],
    "feedback": null
  }],
  "final_reflection": null
}
```

O exemplo mostra a estrutura e uma instrução já existente de 5 Porquês; não é conteúdo adicional do seed. `status=draft` permite steps vazios, mas permanece inativo. `ready` exige etapas executáveis. Os identificadores têm 1..80 caracteres alfanuméricos, `_` ou `-`; texto não vazio tem limite de 10.000 caracteres; há limites de 100 steps e 200 opções/itens por step.

`options` contém `{id,label,feedback?}`; `items`, `{id,label}`. `requires` contém `{step_id,option_id?}` e só pode referenciar etapas anteriores. A condição por opção exige multiple_choice/branching_scenario e opção existente; ciclos são rejeitados. IDs são únicos. A condição define os caminhos possíveis sem inventar acertos, notas ou feedbacks.

Tipos de resposta suportados, dentro de `answer`:

| Tipo | Campos | Validação adicional |
|---|---|---|
| guided_exercise | `type`, `text` | Texto não vazio |
| multiple_choice | `type`, `option_id` | Opção do step |
| branching_scenario | `type`, `option_id` | Opção do step e dependências do caminho |
| ordering | `type`, `option_ids` | Permutação completa, sem duplicatas |
| classification | `type`, `assignments` | Cada item recebe uma categoria válida |
| planning | `type`, `allocations` | Cada item recebe um slot válido |

Em classification/planning, as chaves do mapa são IDs dos itens; os valores são IDs das opções/categorias/slots. Esses contratos validam a forma da interação, sem pontuação pedagógica inventada. `reflection` opcional acompanha a submissão e fica vinculada ao step. Feedback retorna somente o texto pré-definido do step e da opção escolhida quando houver; sem feedback cadastrado, retorna lista vazia. Não há IA.

## ExecutionState, progresso e retomada

O estado persistido é JSONB, atualizado junto com percentual/status na mesma transação:

```json
{
  "schema_version": 1,
  "mode": "structured",
  "activity_code": "resolucao_desafio_5_porques",
  "activity_version": 1,
  "content_hash": "sha256 do conteúdo validado",
  "completed_steps": ["step_1"],
  "answers": {"step_1": {"type": "guided_exercise", "text": "Resposta do usuário"}},
  "reflections": {}
}
```

O hash fixa a definição usada na tentativa. Alteração indevida do conteúdo no mesmo registro impede novas submissões/conclusão estruturada com 409; a orientação é publicar outra versão pedagógica, em outra linha Activity, preservando a antiga. Não existe endpoint de edição de Activity nesta entrega.

Tentativas antigas recebem `{}` na migration e são interpretadas como `mode=legacy`, sem reinterpretação retroativa. Inícios originados de runs V1 usam modo legado mesmo nas atividades mapeadas. Inícios de runs V2 exigem conteúdo pronto e inicializam modo estruturado. Reutilizar uma tentativa aberta mantém seu modo e a recomendação de origem, mesmo quando outro item aponta para a mesma atividade.

Submissão exige ownership, tentativa não abandonada, step existente, resposta coerente, dependências satisfeitas e conclusão de steps obrigatórios anteriores aplicáveis. Respostas concluídas são imutáveis: repetir exatamente resposta/reflexão é idempotente; tentar alterá-las dá 409. Isso evita regressão de caminho/progresso. Nova prática permite novas respostas.

Para conteúdo obrigatório, o percentual é `completed_required_steps / required_steps * 100`, ROUND_HALF_UP para inteiro. Etapas opcionais não aumentam o percentual. Na ramificação, etapas ainda potencialmente alcançáveis entram no denominador até a escolha tornar um caminho impossível; etapas definitivamente fora do caminho são excluídas. Como as escolhas são imutáveis, o denominador não aumenta e o progresso não diminui. Antes de concluir todos os obrigatórios aplicáveis, o percentual é limitado a 99 para evitar conclusão por arredondamento.

Concluir todos os steps obrigatórios aplicáveis fixa status completed, percentual 100, completed_at e last_accessed_at. A última submissão idêntica pode ser repetida sem alterar timestamps. Conteúdo aberto `completion_mode=explicit` só admite steps guided_exercise opcionais; mantém percentual 0 até POST complete. O catálogo ativo atual utiliza cinco etapas obrigatórias e avança 20 pontos por etapa.

PATCH progress só é permitido no modo legado, com inteiros 0..100 e novo percentual maior ou igual ao atual. Estruturadas recebem 409, inclusive para PATCH 100. POST complete exige todos os steps obrigatórios ou modo aberto explicit; uma tentativa já concluída retorna o estado existente. POST abandon mantém respostas, percentual e origem; a tentativa abandonada não reabre. Outro start cria uma nova tentativa quando não existe aberta.

Start bloqueia a linha do usuário para impedir duas tentativas abertas concorrentes; alterações bloqueiam a tentativa com SELECT FOR UPDATE. A atribuição de um novo dict ao JSONB evita perder o reconhecimento de alteração do ORM. Nenhuma dessas rotinas grava AssessmentResultScore.

## Endpoints e payloads

Todos os endpoints de avaliação, recomendação, atividade e tentativa exigem current_user/JWT. Recurso inexistente ou pertencente a outro usuário retorna 404, antes de revelar conteúdo/estado.

| Endpoint | Mudança |
|---|---|
| GET /assessments/active | Retorna questionário V2 publicado; opções continuam sem valores internos |
| POST /assessments/start | Nova sessão usa V2; sem seleção pelo cliente |
| GET /assessments/{session_id} | Retoma a própria versão original |
| POST /assessments/{session_id}/complete | Resolve scoring por versão; V2 exige 27 respostas e nove scores |
| GET /assessments/{session_id}/result | Preserva resultado persistido e expõe versão; nove scores ordenados no V2 |
| POST/GET /assessment-results/{result_id}/recommendations | Resolve algoritmo v1/v2 pelo resultado |
| GET /activities e /activities/{activity_id} | Inclui code, version, level e content; escopo ampliado às nove competências |
| POST /recommendation-items/{item_id}/start | Inicializa execução estruturada V2 ou reutiliza tentativa aberta |
| GET /activity-attempts | Inclui execution_state e metadados; activity.content=null para evitar duplicação |
| GET /activity-attempts/{attempt_id} | Inclui conteúdo completo, estado e origem para retomar, mesmo se atividade desativada |
| **POST /activity-attempts/{attempt_id}/steps/{step_id}** | **Novo**, aceita StepSubmission, devolve StepSubmissionResponse |
| PATCH /activity-attempts/{attempt_id}/progress | Legado monotônico; estruturadas usam steps |
| POST /activity-attempts/{attempt_id}/complete | Guarda de conclusão estruturada, idempotência preservada |
| POST /activity-attempts/{attempt_id}/abandon | Preserva estado e percentual, sem reabrir |

Request do novo endpoint:

```json
{"answer":{"type":"guided_exercise","text":"Resposta do usuário"},"reflection":"Reflexão opcional"}
```

Response: `{"attempt": ActivityAttemptResponse, "step_id": "step_1", "feedback": []}`. ActivityAttemptResponse conserva os campos anteriores, incluindo activity, competency e recommendation_item_id, e acrescenta execution_state. ActivityResponse acrescenta code, version, level, content nullable. O cliente não pode mandar execution_state, percentual ou campos adicionais no request de step: erro 422 do schema. Erros de opção/tipo inválido geram 400; etapa desconhecida 404; dependência/estado/transição/conteúdo conflitante 409.

O histórico também pode ser consultado depois da desativação de uma atividade. Iniciar nova tentativa exige atividade e competência ativas. Recomendação de origem continua em recommendation_item_id, relacionado à run e ao resultado existentes. Os métodos GET/POST/PATCH já estavam autorizados no CORS, portanto sua configuração não foi alterada.

## Comandos

Na raiz de backend, com `.env` existente configurado e PostgreSQL disponível:

```bash
source .venv/bin/activate
alembic upgrade head
python -m app.seed_assessment_v2
python -m app.seed_activities_v2
alembic check
uvicorn app.main:app --reload
```

Em instalação vazia, após a migration e antes dos seeds V2, execute `python -m app.seed` e, se desejar importar previamente o catálogo histórico, `python -m app.seed_activities`. O seed V2 também pode criar os três registros conhecidos com seus IDs determinísticos caso não existam. Não reexecute o seed de atividades V1 após enriquecê-las; seu contrato congelado identifica como conflito os tipos antes nulos.

Verificações permitidas nesta entrega:

```bash
python -m compileall -q app alembic
python -c 'from app.main import app; print(len(app.openapi()["paths"]))'
alembic check
```

## Validações manuais realizadas

- Compilação de app/alembic e imports concluídos; OpenAPI gerado com 37 caminhos, incluindo a submissão de steps.
- Uvicorn iniciou em 127.0.0.1:8017 para conferência temporária; GET /openapi.json retornou 200 e GET /activity-attempts sem JWT retornou 401. Servidor temporário encerrado ao terminar.
- Migration aplicada sobre banco V1 existente, não vazio; revisão final 8e42b691c503. `alembic check`: **No new upgrade operations detected.**
- Seeds executados e repetidos; comparação dos registros antes/depois da segunda execução mostrou **nenhuma tabela alterada**.
- Nove competências, 27 questões, 108 opções e 27 associações V2; três questões por competência, quatro opções 0..3 por questão, pesos unitários e nenhuma inversão. Ordem intercalada conferida.
- Catálogo: 36 registros, quatro por competência, níveis 1/2/3/4, 1 ativo e 35 inativos. IDs dos três registros conhecidos mantidos.
- Hashes da representação JSON das linhas históricas coincidiram com a captura anterior: instrumento, versão V1, questões/opções/vínculos V1, sessões, respostas, resultados, scores, runs, itens e tentativas.
- Cálculo manual usando as questões/opções reais e respostas em memória: V1 com dois valores 2 por competência gera raw 4 e 67%; V2 com três valores 2 gera nove scores raw 6 e 66,67%, todos Intermediário. Nenhum desses resultados de demonstração foi persistido.
- Limites conferidos manualmente: 0/24,99 → 1; 25/49,99 → 2; 50/74,99 → 3; 75/100 → 4.
- Recomendador com nove scores em memória e catálogo real: resolução nível 1 encontra 5 Porquês e pontuação 100 quando score=0; marcação de conclusão anterior permite repetição; resolução nível 2 retorna zero, sem fallback ao nível 1; score 100 não gera item; conjunto com oito scores é rejeitado. Atividades inativas não entraram na seleção.
- Limite de três, desempate fixo, dependências, ownership e atomicidade revisados no código. Com somente uma atividade ativa não foi possível observar três itens reais numa mesma run sem inventar conteúdo; nenhum conteúdo foi criado para simular cobertura.
- Nenhum usuário, resultado, run ou tentativa de demonstração foi persistido. Nenhuma suíte automatizada, fixture ou mock foi criada/executada. O fluxo HTTP autenticado completo de 27 respostas e a execução dos seis tipos permanecem para a validação separada solicitada pelo usuário.
- Hashes dos arquivos protegidos (frontend rastreado, testes, dependências, migrations preexistentes, seeds V1, algoritmo V1 e PDF) foram comparados; nenhuma alteração. `git diff --check` sem problemas.

## Pendências e limitações

As 35 atividades inativas abaixo têm metadados e mecânica oficial, mas não possuem conteúdo suficiente para execução. Faltam situações concretas, etapas, itens/opções e, conforme o tipo, categorias, slots, blocos de ordenação, escolhas, caminhos e feedbacks aprovados. Reflexões previstas na mecânica também precisam de redação aprovada. A infraestrutura suporta esses dados, mas não os fabrica.

Somente 5 Porquês reutiliza cinco instruções completas já existentes no projeto; cada uma se torna um step guided_exercise. Não há feedback pedagógico aprovado para ela, portanto a resposta devolve feedback vazio. A terceira instrução solicita repetir a pergunta mais quatro vezes; a resposta textual dessa etapa registra esse trabalho, sem acrescentar novas perguntas ao conteúdo original.

Novos conteúdos devem ser revisados pedagogicamente, cadastrados em seed versionado e ativados apenas quando completos. Mudanças significativas em conteúdo já utilizado exigem nova Activity.version/linha, preservando tentativas anteriores. O estado armazena hash da definição, não uma cópia integral do conteúdo. Não há painel de edição nem automação para publicar conteúdo novo.

O PDF oficial já era ignorado pelo repositório; permanece local e intacto. `.gitignore` agora permite versionar este relatório, mantendo os demais arquivos de docs sob a regra anterior. Disponibilizar o PDF no repositório remoto é uma decisão separada.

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

## Arquivos criados e alterados

Novos arquivos:

- `alembic/versions/8e42b691c503_activity_content_and_execution_v2.py`
- `app/schemas/activity_content.py`
- `app/seed_activities_v2.py`
- `app/seed_assessment_v2.py`
- `app/seed_data/activities_v2.json`
- `app/seed_data/assessment_v2.json`
- `app/services/activity_execution.py`
- `app/services/assessment_versioning.py`
- `app/services/recommendation_algorithm_v2.py`
- `docs/implementation/SoftSkills_Lab_V2_Implementacao.md`

Arquivos alterados:

- `.gitignore`
- `README.md`
- `app/api/routes/activity_attempts.py`
- `app/core/development.py`
- `app/models/activity.py`
- `app/models/progress.py`
- `app/repositories/activity_repository.py`
- `app/repositories/competency_repository.py`
- `app/repositories/progress_repository.py`
- `app/repositories/recommendation_repository.py`
- `app/schemas/activity.py`
- `app/schemas/progress.py`
- `app/services/activity_service.py`
- `app/services/assessment_scoring.py`
- `app/services/assessment_session_service.py`
- `app/services/progress_service.py`
- `app/services/recommendation_service.py`

Os repositories de atividades/progresso ampliam o escopo para nove competências; o de recomendação expõe a versão da run ao iniciar uma tentativa; o de competências suporta validar associações V2. A rota adicionada é a submissão de step. A enumeração de tipos, schemas estritos e regras de dependências ficam centralizadas em activity_content.py e activity_execution.py. Não foram adicionadas dependências.
