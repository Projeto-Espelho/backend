# SoftSkills Lab — backend de aprendizagem, engajamento e pesquisa

Implementação e validação técnica local: 03/12/2026. Este documento descreve o estado atual; o relatório `SoftSkills_Lab_Implementacao.md` preserva a documentação matemática e a etapa anterior do catálogo.

## 1. Diagnóstico, escopo e decisões

A base existente possuía FastAPI, SQLAlchemy, PostgreSQL, Alembic, Pydantic e JWT; 50 perguntas IPIP/250 alternativas; cinco traços; seis competências; recomendação inicial v1; 24 atividades e execução estruturada com hash, respostas, reflexão, progresso e histórico. Faltavam jornadas, sequência persistida, pré/pós-teste, personalização, incentivos, indicadores, participação científica e recuperação de avaliações por usuário.

O banco local `softskills_ipip_complete_dev` estava na revisão `b7e2f9016a43`, com 24 atividades ativas/prontas (quatro versão 1 de Gestão do Tempo e 20 versão 2), dois usuários, duas avaliações concluídas, uma run inicial/três itens e uma tentativa. Esses registros foram preservados; não houve reset nesta tarefa.

A auditoria examinou modelos, migrations, routers, autenticação, schemas, serviços, repositórios, seeds, contratos consumidos pelo frontend, motor, recomendação e testes. Foram registrados hashes de 160 arquivos versionados antes das alterações, além de uma cópia integral do catálogo. Não havia instrução local de AGENTS.md aplicável.

Decisões centrais:

- Reutilizar Competency, Activity, ActivityCompetency, ActivityAttempt e seus resultados; não criar outro motor de execução.
- Persistir somente definições e decisões que precisam de identidade/histórico. Contagens, desbloqueios, percentuais e conclusão da jornada são derivados das tentativas.
- Persistir uma jornada por usuário/trilha com referência IPIP, posição de entrada e IDs da sequência obrigatória congelados. Nova avaliação não rebaixa o percurso existente.
- Usar a identidade estável do código da atividade ao contar conclusões entre versões. Tentativas continuam vinculadas à versão e hash originais.
- Acrescentar recomendação contínua `learning-v1`, sem modificar a run inicial nem seu algoritmo v1.
- Armazenar instrumentos práticos em JSON versionado de quatro questões; respostas/resultados são separados do IPIP e das atividades.
- Centralizar a política persuasiva em JSON versionado, com perfis persistidos por hash das entradas; não usar IA para decisões ou justificativas.
- Serializar escritas relacionadas a um usuário pelo lock da sua linha. Efeitos de conclusão são executados dentro da transação da tentativa.
- Manter pesquisa e participação social opcionais. Publicação de estudos e exportação científica são operações locais controladas; não há API pública administrativa.

## 2. Arquitetura e entidades

Mantém-se `Router → Service → Repository → Model → PostgreSQL`. Routers validam contratos e delegam; serviços separados tratam progressão, práticas, preferências, personalização, metas, lembretes, conquistas, apoio social, eventos e pesquisa. Repositórios concentram consultas compartilhadas e verificação de propriedade. `learning_support.transactional` aplica lock de usuário, commit e rollback. `learning_effects` coordena os efeitos da execução sem modificar `activity_execution.py`.

As 19 tabelas novas têm UUID, chaves estrangeiras, constraints e índices de consulta. Preferências usam o próprio usuário como PK; outras entidades têm identidade e timestamp. Não foi criada uma tabela por questão prática ou por etapa de atividade.

| Tabela | Justificativa e integridade |
|---|---|
| learning_paths | Metadados/objetivo/posição; competência e código únicos; posição positiva única |
| learning_path_items | Associação ordenada a Activity; posição única por trilha; atividade única; FK preserva referência |
| learning_journeys | Uma jornada por usuário/trilha; FK para resultado de referência; nível/posição válidos; sequência obrigatória congelada |
| practical_forms | Competência, versão e fase únicas; conteúdo e SHA-256; inicial/final com versão positiva |
| practical_sessions | Uma sessão por jornada/fase; respostas tipadas e resultado; FK para instrumento e jornada; limites de pontos |
| persuasion_policies | Configuração imutável por versão positiva única |
| persuasive_profiles | Referência de resultado/política/participação; entradas e configuração; hash único por usuário |
| learning_preferences | Preferências persistidas; limites de frequência/horário; alias único; exposição pública exige consentimento social e alias |
| learning_goals | Período/timezone/objetivo/quantidade; chave idempotente única por usuário; alvo positivo e período válido |
| learning_reminders | Destinatário, disponibilidade, contexto, leitura e dispensa; chave de deduplicação única por usuário |
| achievement_definitions | Catálogo de seis conquistas simbólicas; código estável único |
| user_achievements | Concessão e data; unicidade usuário/conquista |
| learning_challenges | Definição de desafio semanal cooperativo; alvo positivo; competência opcional |
| challenge_participations | Adesão e saída por usuário/desafio/período; unicidade e período válido |
| engagement_events | Eventos mínimos, timestamp, contexto de IDs e chave única por usuário; sem respostas/reflexões nos eventos |
| interaction_sessions | Sessão de sinais; sequência e segundos não negativos; índice parcial garante uma sessão aberta por usuário |
| experience_ratings | Uma avaliação por tentativa; quatro itens 1–5; comentário privado opcional |
| research_studies | Protocolo, consentimento, período e política; ativação exclusiva do operador |
| research_participations | Consentimento, pseudônimo, grupo, atribuição e desistência; unicidade usuário/estudo e grupo restrito |

```mermaid
erDiagram
    User ||--o{ LearningJourney : inicia
    Competency ||--|| LearningPath : define
    LearningPath ||--o{ LearningPathItem : ordena
    Activity ||--o| LearningPathItem : integra
    LearningPath ||--o{ LearningJourney : orienta
    AssessmentResult ||--o{ LearningJourney : referencia
    User ||--o{ ActivityAttempt : executa
    Activity ||--o{ ActivityAttempt : versiona
    LearningJourney ||--o{ PracticalSession : avalia
    PracticalForm ||--o{ PracticalSession : define
    Competency ||--o{ PracticalForm : contextualiza
    User ||--o| LearningPreference : configura
    User ||--o{ LearningGoal : aceita
    User ||--o{ LearningReminder : recebe
    AchievementDefinition ||--o{ UserAchievement : reconhece
    User ||--o{ UserAchievement : conquista
    LearningChallenge ||--o{ ChallengeParticipation : agrega
    User ||--o{ ChallengeParticipation : adere
    User ||--o{ EngagementEvent : interage
    User ||--o{ InteractionSession : sinaliza
    ActivityAttempt ||--o| ExperienceRating : recebe
    PersuasionPolicy ||--o{ PersuasiveProfile : seleciona
    AssessmentResult ||--o{ PersuasiveProfile : referencia
    User ||--o{ PersuasiveProfile : consulta
    ResearchStudy ||--o{ ResearchParticipation : registra
    User ||--o{ ResearchParticipation : consente
    PersuasionPolicy ||--o{ ResearchStudy : orienta
    ResearchParticipation ||--o{ PersuasiveProfile : condiciona
```

A nova migration é `d043d0ce8f7f_learning_journeys_practical_assessment_.py`. Nenhuma migration histórica foi modificada. Não foram adicionadas dependências.

## 3. Acesso, progressão e continuidade

Depois de uma avaliação IPIP concluída, as seis trilhas ficam acessíveis. A entrada usa as faixas existentes: abaixo de 25 → nível 1; abaixo de 50 → nível 2; abaixo de 75 → nível 3; até 100 → nível 4. A jornada fixa o resultado, nível e posição de entrada na primeira operação de início, inclusive quando iniciada por uma recomendação.

As atividades anteriores à entrada são revisão voluntária. A primeira obrigatória incompleta fica disponível; a conclusão técnica permite a próxima posição. Revisões inferiores não saltam a sequência. A tentativa ativa legítima e a atividade já concluída permanecem retomável/repetível. Abandono e respostas incompletas não contam.

```text
progresso_jornada = obrigatórias distintas concluídas / obrigatórias da jornada × 100
cobertura_catalogo = códigos distintos concluídos / atividades atuais da trilha × 100
```

Datas de primeira conclusão usam a menor data de tentativa concluída por código. A data final da jornada usa a última dessas primeiras conclusões obrigatórias. Repetições não mudam essas datas, não duplicam conquistas e não alteram scores. O estado da jornada é `not_started`, `in_progress` ou `completed`; as atividades também distinguem `available`, `locked`, `in_progress`, `completed` e `unavailable`.

Exemplo de entrada no nível 1: a primeira atividade fica disponível; completar 1 libera 2, depois 3 e 4. Ao concluir as quatro, jornada e cobertura chegam a 100%.

Exemplo de entrada no nível 3: níveis 1 e 2 ficam disponíveis para revisão, 3 é recomendado e 4 fica bloqueado. Concluir 1 deixa jornada em 0% e cobertura em 25%. Concluir 3 dá 50% na jornada e libera 4. Concluir 4 encerra a jornada; sem revisões, cobertura é 50%. Não se apresenta nível inferior não executado como concluído.

`POST /recommendation-items/{id}/start` também verifica a jornada. Uma run inicial de outra avaliação pode conter um nível que está bloqueado na jornada já iniciada; o início é recusado com 409. A run permanece imutável. Uma tentativa legitimamente iniciada antes das novas regras pode continuar com seu estado/hash original, mesmo que a referência mais recente sugerisse entrada inferior.

As atividades em andamento de jornadas prioritárias são retomadas nas recomendações contínuas; caso contrário, seleciona-se a próxima obrigatória disponível. Ordena-se por score da referência crescente e posição oficial da competência, com no máximo uma sugestão por trilha e três no total. Jornada concluída cede lugar à próxima prioridade. Revisões não entram como obrigações. Quando todas terminam, a lista fica vazia com `state=completed` e informação sobre revisão disponível.

Exemplo: Gestão do Tempo 20, Comunicação 35, Assertividade 40, Gestão de Estresse 55, Motivação 70 e Comprometimento 85 priorizam as três primeiras jornadas. Após Tempo/1, a sugestão dessa trilha passa a Tempo/2. Ao finalizar Tempo/4, Gestão de Estresse passa a ocupar a terceira posição. Trata-se de exemplo das regras; a validação HTTP utilizou resultados calculados a partir de respostas reais, sem inserir esse vetor sintético no banco.

## 4. Avaliação prática e evolução

Há seis instrumentos, cada um com forma inicial e final, quatro questões situacionais e três alternativas por questão: 12 formas/48 questões. As formas têm enunciados diferentes, as mesmas quatro habilidades por competência e a mesma pontuação. Essa equivalência é uma definição operacional, ainda sem estudo empírico.

| Competência | Quatro habilidades avaliadas |
|---|---|
| Comprometimento | Responsabilidades, impedimentos, acordos e transparência diante de falhas |
| Gestão do Tempo | Planejamento, priorização, organização e imprevistos |
| Gestão de Estresse | Pressão, resposta ponderada, controle/influência e apoio |
| Comunicação | Clareza, escuta, confirmação e adaptação da mensagem |
| Motivação | Objetivo significativo, iniciativa, continuidade e adaptação |
| Assertividade | Opiniões, limites, discordância e conflitos |

A inicial pode começar antes da primeira prática daquela competência, inclusive considerando histórico anterior. Ela não é obrigatória para acessar atividades. Se for iniciada antes, mas concluída após o começo da prática, o resultado permanece registrado com `baseline_valid=false`. O início posterior de um pré-teste novo é recusado. A final exige conclusão da sequência obrigatória.

Sessões são idempotentes por jornada/fase, pertencem ao usuário por meio da jornada, preservam versão/hash e ficam imutáveis após conclusão. A forma final utiliza a versão da inicial quando ela existe. Cada alternativa de referência vale 1; as demais valem 0. O score é pontos/4×100. A evolução é final−inicial em pontos percentuais, podendo ser positiva, zero ou negativa. Sem pré-teste válido e pós-teste concluído da mesma versão, `evolution_pp=null` e `measured=false`.

Exemplo: inicial com 2 acertos → 50; final com 3 → 75; evolução +25 pp. Também foram executados 100→0 e pontuações iguais. Os resultados são desempenho operacional em cenários educativos, não personalidade, saúde mental, domínio comprovado ou mudança comportamental generalizável.

Os schemas públicos omitem referência e justificativa antes da conclusão do pós-teste. Após essa conclusão, o usuário pode consultar os critérios pedagógicos de ambas as formas. A API retorna score agregado do pré-teste concluído, mas não suas respostas corretas. Não há reabertura para tentar respostas alternativas e inferir o gabarito.

## 5. Personalização persuasiva e preferências

A política está em `app/seed_data/persuasion_policy.json`; a versão publicada é 1. As faixas centralizadas são: menor que 40, de 40 até abaixo de 60 e a partir de 60. São hipóteses operacionais, não percentis ou categorias clínicas.

| Traço | Inferior | Intermediária | Superior |
|---|---|---|---|
| Extroversão | Reflexão individual | Participação equilibrada | Colaboração opcional |
| Agradabilidade | Metas individuais/feedback direto respeitoso | Feedback equilibrado | Cooperação |
| Conscienciosidade | Pequenos passos/orientação estruturada | Metas moderadas | Planejamento/automonitoramento |
| Estabilidade Emocional | Feedback acolhedor/desafio gradual | Feedback equilibrado | Incentivo a experimentar desafios |
| Imaginação | Rotina clara | Variedade moderada | Exploração de cenários |

Os cinco traços contribuem conjuntamente. Estratégias são agrupadas por finalidade; conflitos usam prioridade explícita da política, número de contribuições e código estável. Feedback acolhedor e desafio gradual têm precedência operacional sobre incentivo mais intenso. Preferências removem estratégias sociais, recompensas ou metas desativadas. A opção de estímulo reduzido remove desafios; o contexto de jornadas concluídas também evita sugerir desafio como continuidade obrigatória. Nenhum perfil é reduzido ao seu maior traço.

Exemplo de perfil A: conscienciosidade 30, estabilidade 30 e imaginação 30 favorecem pequenos passos, estrutura, feedback acolhedor e rotina clara. Extroversão alta não gera obrigação social quando `social_enabled=false`.

Exemplo de perfil B: conscienciosidade 80, estabilidade 80 e imaginação 80 favorecem planejamento, automonitoramento, exploração e incentivo a desafios; colaboração só aparece com adesão social. Se `reduced_stimulation=true`, desafios são removidos. Uma sugestão de meta pode ser de duas atividades, ajustável pelo usuário.

Sem personalização ou em grupo de controle, usa-se configuração genérica funcional: orientação estruturada, automonitoramento, feedback equilibrado, transparência e metas opcionais. O grupo experimental usa a política baseada nos traços, sempre respeitando preferências. Conteúdo educacional, progressão e instrumentos são iguais nos dois grupos.

O perfil registra referência IPIP, versão da política, participação aplicável, hash das entradas, preferências, estratégias, justificativas e data. Mesmas entradas/configuração/contexto recuperam o mesmo perfil. Uma política futura deve usar nova versão; não se altera silenciosamente uma política publicada. Estudos continuam presos à versão que adotaram.

Preferências persistidas: personalização, lembretes, frequência semanal, timezone IANA, início/fim do silêncio, metas, recompensas, participação social, reconhecimento público, alias e redução de estímulos. Lembretes e apoio social vêm desativados. Desativar mecanismos opcionais não retira acesso às atividades. Desativar apoio social encerra participações em desafios ainda abertas e remove reconhecimento público.

## 6. Metas, lembretes e conquistas

Metas aceitam título, alvo de atividades distintas, competência/trilha opcional, período e timezone explícitos. Criação usa chave idempotente; alvo/título podem ser ajustados antes do cumprimento, e a meta pode ser desativada. Períodos devem ter datas com timezone e no máximo um ano. Não há crédito por conclusão anterior à criação da meta. Conclusões repetidas do mesmo código no período contam uma vez. A data de cumprimento é a da conclusão distinta que alcançou o alvo. Metas concluídas não são reescritas; cria-se outra meta para outro objetivo.

As sugestões usam as trilhas prioritárias e o alvo operacional do perfil, com aceitação explícita. A preferência de metas desativada interrompe sugestões e criação; não altera resultados comportamentais.

Lembretes são internos, gerados sob demanda por `GET /learning-reminders`; não há envio por e-mail/SMS/push. Só são disponibilizados com preferência explícita. Há no máximo um novo lembrete em 24 horas e três em sete dias, além da chave de deduplicação pela data local. O teto móvel impede contornar a frequência alterando timezone. O período de silêncio usa a hora local; início igual a fim significa sem intervalo de silêncio.

Prioridade de contexto: pós-teste disponível, retomada/continuidade da próxima atividade, meta ativa. Leitura e dispensa são idempotentes e registradas como eventos. O retorno pode conter lembretes anteriores ainda não dispensados; o teto limita geração, não o tamanho de uma caixa de entrada acumulada. Preferência desativada ou horário de silêncio retorna lista vazia.

Seis conquistas simbólicas: primeira atividade; primeira jornada; três competências; seis competências; todas as jornadas; meta de até sete dias cumprida. São concedidas automaticamente a partir de registros reais, com unicidade usuário/conquista e data preservada. Desativar recompensas oculta sua apresentação, sem apagar o histórico nem afetar scores.

## 7. Apoio social

O seed disponibiliza um desafio cooperativo semanal com alvo coletivo de dez atividades distintas, sem criar participantes. O período é segunda-feira 00h UTC até a seguinte, definido de forma consistente para todos. A definição permite associação opcional a uma trilha.

A adesão exige preferência social e consentimento específico no desafio. Só contam conclusões posteriores à adesão, dentro do período; repetições de um código por participante não duplicam contribuição. O progresso coletivo deriva das contribuições de participantes ainda ativos e com consentimento. Ao sair, o usuário deixa de aparecer e contribuir para os agregados correntes; a participação histórica continua registrada. Reentrada no mesmo período é recusada, evitando alterar a janela para duplicar crédito; pode aderir no período seguinte.

Informações individuais são limitadas a alias público escolhido e quantidade de contribuições, somente para quem autorizou reconhecimento e perante participantes sociais. Não são expostos e-mail, Big Five, avaliações, respostas ou reflexões. Não há chat, mensagens privadas, feed ou amizades. Sem reconhecimento autorizado, o acompanhamento coletivo é agregado.

## 8. Engajamento e avaliação da experiência

O ledger central registra eventos com usuário, tipo, timestamp, contexto mínimo e chave única. Não recebe uma rota genérica para inventar eventos de conclusão: estes vêm da execução real. Tabelas existentes continuam sendo a fonte dos indicadores deriváveis.

Indicadores: dias ativos/datas/frequência semanal; inícios, conclusões, abandonos e códigos distintos; taxas; jornadas; retomadas; metas; leitura/dispensa; conquistas; desafios; avaliações práticas e evolução; satisfação e utilidade. A taxa de conclusão usa a coorte de tentativas iniciadas no período e finalizadas até seu fim; a contagem de conclusões no período pode incluir tentativas iniciadas antes. Retenção D7/D30 exige janela de observação suficiente, caso contrário retorna null. Na exportação de pesquisa, a origem da retenção é a adesão ao estudo.

Retomada é registrada quando há novo início/retomada depois de intervalo real de pelo menos 30 minutos; chamadas repetidas imediatas não geram retomadas artificiais. Esse critério é operacional e está documentado separadamente da abertura de uma página.

Tempo ativo estimado depende de sinais do frontend futuro: uma sessão aberta por usuário, sequências monotônicas, timestamps do servidor, ambos os sinais ativos e intervalo de no máximo 90 segundos. Intervalos maiores ou sinais inativos acrescentam zero. Duplicatas não contam novamente; mudança de payload de uma sequência é recusada. A duração decorrida é separada do tempo ativo. Sem sinais reais, não se inventa tempo ativo.

Uma avaliação opcional de experiência por tentativa concluída registra utilidade, clareza, satisfação e relevância em 1–5, com comentário privado opcional. Ela não bloqueia conclusão e não é apresentada como escala psicométrica validada.

`POST /strategy-exposures` distingue estratégia selecionada/disponibilizada de sinal de apresentação ou uso. Exige um perfil pertencente ao usuário e estratégia contida nesse perfil. É telemetria declarada pelo cliente, não prova independente de visualização, atenção ou aprendizagem. O frontend atual ainda não envia esses novos sinais.

## 9. Pesquisa e operação controlada

Nenhum estudo é ativado e nenhum usuário é inscrito pelo seed. A criação local requer código, título, protocolo, versão/texto do consentimento, política e período. O comando cria o estudo inativo; a ativação é separada e deve ser autorizada pelos pesquisadores, conforme seu protocolo.

```bash
python -m app.research_admin create --definition /caminho/protocolo.json
python -m app.research_admin activate --study-id UUID
python -m app.research_admin export --study-id UUID > /caminho/protegido/analise.json
python -m app.research_admin deactivate --study-id UUID
```

Exemplo de definição para preenchimento pela equipe responsável, não executada no banco de uso:

```json
{
  "code": "estudo_engajamento_01",
  "title": "Personalização e engajamento",
  "protocol": "Texto do protocolo aprovado pela equipe responsável.",
  "consent_version": "1",
  "consent_text": "Documento de consentimento definido pela equipe responsável.",
  "policy_version": 1,
  "starts_at": "2027-01-01T00:00:00-03:00",
  "ends_at": "2027-02-01T00:00:00-03:00"
}
```

A ferramenta é interna, depende do acesso ao ambiente/credenciais PostgreSQL e recusa host diferente de localhost. Não existe endpoint público de exportação. Arquivos exportados precisam ficar em local protegido pelo operador; pseudonimização não equivale a anonimização.

Após consentimento explícito à versão vigente e dentro do período ativo, o backend atribui grupo de forma aleatória em pares balanceados 1:1: sorteio quando os grupos estão equilibrados, preenchimento do grupo menor na atribuição seguinte. O lock do estudo serializa a distribuição. A pessoa não escolhe o grupo, e desistências não alteram a alocação histórica nem provocam reatribuição. Só há uma participação simultânea ativa; repetir adesão retorna o mesmo registro. Repetir adesão após desistência não remove a desistência.

A exportação pseudonimizada inclui grupo, período, versão de política, indicadores, sinais de exposição, mudanças de preferências e desempenho prático observado no período. Não inclui identificadores de usuários, e-mails, respostas, reflexões, comentários ou scores Big Five. A janela é limitada à adesão, final do estudo e desistência. Não se geram conclusões científicas automaticamente.

## 10. Segurança, compatibilidade e recuperação

Todos os endpoints novos de dados individuais exigem JWT e verificam propriedade. IDs válidos de outro usuário retornam 404. Schemas proíbem campos extras e não aceitam scores, grupos, percentuais, desbloqueios, conquistas ou conclusões arbitrárias. Timestamps dos eventos são do servidor. Exposições e sinais possuem contexto validado e deduplicação.

A auditoria identificou endpoints antigos de criação de catálogo sem identidade administrativa apropriada. Mantiveram-se as rotas e os GETs, mas os POSTs de competências, instrumentos, versões, perguntas, opções e associações agora retornam **403**, restringindo publicação aos seeds/ferramentas locais. Nenhum fluxo consumido pelo frontend utiliza essas criações administrativas. Essa é uma alteração de segurança explícita, não uma API administrativa incompleta ou uma remoção do catálogo.

Os contratos atuais de cadastro/login, questionário, resultado, recomendação inicial, ActivityAttempt, respostas, feedback, reflexão e histórico foram preservados. A mudança de comportamento necessária é a verificação de desbloqueio em novos inícios, incluindo RecommendationItem. Tentativas antigas legitimamente abertas permanecem retomáveis. O motor e seu hash não foram modificados.

`GET /assessments/current` recupera a avaliação inacabada iniciada mais recentemente; UUID decrescente resolve empate. `GET /assessments/latest-result` recupera o último resultado concluído (ordem por conclusão, geração e UUID). Ambos retornam null quando não há registro. `GET /assessments/history` usa limit 1–100 e offset, devolvendo total e referências para retomada. As rotas fixas são registradas antes da rota dinâmica de sessão.

## 11. API e contratos

A OpenAPI local contém 72 caminhos. `/docs` e `/openapi.json` expõem schemas tipados; nenhum gabarito prático faz parte de um schema público de questão. A tabela lista os novos caminhos e operações. Todos exigem Bearer JWT; erros comuns são 401 (autenticação), 404 (inexistente/não pertencente), 400 (regra/valor), 409 (estado/conflito) e 422 (schema). Campos de entrada não mencionados são proibidos.

| Método | Endpoint | Responsabilidade | Autenticação | Entrada | Saída | Erros principais |
|---|---|---|---|---|---|---|
| GET | `/assessments/current` | Most recently started unfinished assessment; UUID descending resolves ties | JWT | — | AssessmentSessionDetail ou null | 401/404/409/422; 400 conforme regra |
| GET | `/assessments/latest-result` | Latest | JWT | — | AssessmentResultResponse ou null | 401/404/409/422; 400 conforme regra |
| GET | `/assessments/history` | History | JWT | limit, offset | AssessmentHistory | 401/404/409/422; 400 conforme regra |
| GET | `/learning-paths` | Six paths with entry, unlocks, journey progress and catalog coverage | JWT | — | lista de PathProgress | 401/404/409/422; 400 conforme regra |
| GET | `/learning-paths/{path_id}/progress` | Path | JWT | path_id | PathProgress | 401/404/409/422; 400 conforme regra |
| GET | `/learning-paths/{path_id}` | Path | JWT | path_id | PathProgress | 401/404/409/422; 400 conforme regra |
| POST | `/learning-paths/{path_id}/start` | Idempotently freeze the reference assessment and required journey | JWT | path_id | PathProgress | 401/404/409/422; 400 conforme regra |
| POST | `/learning-paths/{path_id}/activities/{activity_id}/start` | Activity | JWT | path_id, activity_id | ActivityAttemptResponse | 401/404/409/422; 400 conforme regra |
| GET | `/learning-recommendations` | Up to three unlocked next activities, separate from immutable initial runs | JWT | — | LearningRecommendations | 401/404/409/422; 400 conforme regra |
| GET | `/learning-paths/{path_id}/practical-assessments` | Available | JWT | path_id | PracticalAvailability | 401/404/409/422; 400 conforme regra |
| POST | `/learning-paths/{path_id}/practical-assessments` | Start a paired initial/final practical form; never blocks educational content | JWT | PracticalStart | PracticalSessionResponse | 401/404/409/422; 400 conforme regra |
| GET | `/practical-assessments/{session_id}` | Detail | JWT | session_id | PracticalSessionResponse | 401/404/409/422; 400 conforme regra |
| POST | `/practical-assessments/{session_id}/responses` | Answers | JWT | PracticalAnswers | PracticalSessionResponse | 401/404/409/422; 400 conforme regra |
| POST | `/practical-assessments/{session_id}/complete` | Score 1 per reference option; initial answer keys stay hidden until the final form is complete | JWT | session_id | PracticalSessionResponse | 401/404/409/422; 400 conforme regra |
| GET | `/learning-paths/{path_id}/evolution` | Evolution | JWT | path_id | PracticalEvolution | 401/404/409/422; 400 conforme regra |
| GET | `/learning-preferences` | Preferences | JWT | — | PreferenceResponse | 401/404/409/422; 400 conforme regra |
| PATCH | `/learning-preferences` | Preferences Update | JWT | PreferencePatch | PreferenceResponse | 401/404/409/422; 400 conforme regra |
| GET | `/persuasive-profile` | Deterministic strategy selection; preferences and research control override personality | JWT | — | PersuasiveProfileResponse | 401/404/409/422; 400 conforme regra |
| POST | `/strategy-exposures` | Record a presentation/use signal from the authenticated client, distinct from selection | JWT | StrategyExposure | EventReceipt | 401/404/409/422; 400 conforme regra |
| GET | `/learning-goals` | Goals | JWT | — | lista de GoalResponse | 401/404/409/422; 400 conforme regra |
| POST | `/learning-goals` | Create Goal | JWT | GoalCreate | GoalResponse | 401/404/409/422; 400 conforme regra |
| GET | `/learning-goals/suggestions` | Suggested Goals | JWT | — | lista de GoalSuggestion | 401/404/409/422; 400 conforme regra |
| PATCH | `/learning-goals/{goal_id}` | Edit Goal | JWT | GoalPatch | GoalResponse | 401/404/409/422; 400 conforme regra |
| GET | `/learning-reminders` | Generate on demand under consent, quiet hours and a rolling1/day,3/week ceiling; no external delivery | JWT | — | lista de ReminderResponse | 401/404/409/422; 400 conforme regra |
| PATCH | `/learning-reminders/{reminder_id}` | Reminder Action | JWT | ReminderAction | ReminderResponse | 401/404/409/422; 400 conforme regra |
| GET | `/learning-achievements` | Achievements | JWT | — | lista de AchievementResponse | 401/404/409/422; 400 conforme regra |
| GET | `/learning-challenges` | Challenges | JWT | — | lista de ChallengeResponse | 401/404/409/422; 400 conforme regra |
| GET | `/learning-challenges/{challenge_id}` | Challenge | JWT | challenge_id | ChallengeResponse | 401/404/409/422; 400 conforme regra |
| POST | `/learning-challenges/{challenge_id}/join` | Challenge Join | JWT | SocialConsent | ChallengeResponse | 401/404/409/422; 400 conforme regra |
| POST | `/learning-challenges/{challenge_id}/leave` | Challenge Leave | JWT | challenge_id | ChallengeResponse | 401/404/409/422; 400 conforme regra |
| GET | `/engagement` | Real records and bounded client signals; elapsed time is not active learning time | JWT | days | EngagementMetrics | 401/404/409/422; 400 conforme regra |
| POST | `/interaction-sessions` | Interaction | JWT | InteractionStart | InteractionResponse | 401/404/409/422; 400 conforme regra |
| POST | `/interaction-sessions/{session_id}/signals` | Monotonic sequence; server time; both bounding signals active; gaps above90s excluded | JWT | InteractionSignal | InteractionResponse | 401/404/409/422; 400 conforme regra |
| POST | `/interaction-sessions/{session_id}/close` | Close Interaction | JWT | session_id | InteractionResponse | 401/404/409/422; 400 conforme regra |
| POST | `/activity-attempts/{attempt_id}/experience` | Experience | JWT | ExperienceInput | EventReceipt | 401/404/409/422; 400 conforme regra |
| GET | `/research-studies` | No automatic enrollment; inactive studies are not offered | JWT | — | lista de StudyResponse | 401/404/409/422; 400 conforme regra |
| POST | `/research-studies/{study_id}/enroll` | Versioned explicit consent and persistent randomized1:1 assignment | JWT | ResearchConsent | ParticipationResponse | 401/404/409/422; 400 conforme regra |
| POST | `/research-studies/{study_id}/withdraw` | Withdraw | JWT | study_id | ParticipationResponse | 401/404/409/422; 400 conforme regra |

### Exemplos de integração

Os UUIDs são referências retornadas pela API; o cliente não calcula progresso, nível de entrada ou resultado.

```http
GET /learning-paths
Authorization: Bearer <token>
```

Trecho ilustrativo do contrato para entrada no nível 3:

```json
{
  "entry_level": 3,
  "state": "in_progress",
  "journey_progress": 0,
  "catalog_coverage": 0,
  "assessment_required": false
}
```

```http
POST /learning-paths/{path_id}/start
POST /learning-paths/{path_id}/activities/{activity_id}/start
POST /learning-paths/{path_id}/practical-assessments
Content-Type: application/json

{"phase":"initial"}
```

```http
POST /practical-assessments/{session_id}/responses
Content-Type: application/json

{"answers":{"q1":"b","q2":"a","q3":"c","q4":"b"}}
```

As alternativas acima ilustram o formato, não um gabarito. Após `POST .../complete`, o resultado contém `points`, `maximum_points`, `score`, `baseline_valid` e `completed_at`. A evolução válida pode retornar:

```json
{"initial_score":50,"final_score":75,"evolution_pp":25,"measured":true}
```

```http
PATCH /learning-preferences
Content-Type: application/json

{"personalization_enabled":true,"reminders_enabled":true,"reminders_per_week":2,"timezone":"America/Sao_Paulo","quiet_start":22,"quiet_end":8,"social_enabled":false}
```

```http
POST /learning-goals
Content-Type: application/json

{"request_key":"meta-semana-01","title":"Concluir uma prática","target":1,"starts_at":"2027-01-04T09:00:00-03:00","ends_at":"2027-01-11T09:00:00-03:00","timezone":"America/Sao_Paulo"}
```

```http
POST /interaction-sessions/{session_id}/signals
Content-Type: application/json

{"sequence":1,"active":true}
```

O primeiro sinal conta zero segundos. Outro sinal ativo dentro de 90 segundos permite contabilizar o intervalo medido pelo servidor. `active_seconds` nunca é aceito como entrada.

```http
POST /research-studies/{study_id}/enroll
Content-Type: application/json

{"consent":true,"consent_version":"1"}
```

A resposta inclui `assigned_group`, decidido pelo backend, e a data de atribuição. Grupo enviado no corpo é recusado. `POST .../withdraw` registra a desistência sem impedir o uso regular.

## 12. Migrations, seeds e publicação

```bash
cd backend
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m app.seed
.venv/bin/python -m app.seed
.venv/bin/python -m alembic check
.venv/bin/uvicorn app.main:app --reload --port 8000
```

O seed completo chama avaliação, atividades e `seed_learning`. Cria/confere seis trilhas/24 posições, 12 formas, política 1, seis conquistas e um desafio. Não cria usuários, respostas, tentativas, eventos, metas, inscrições sociais ou estudos. Definições conflitantes na mesma versão são recusadas. Formas pareadas precisam avaliar as mesmas habilidades com cenários diferentes. IDs de itens da trilha são estáveis por código de atividade; nova versão da atividade atualiza a referência do item sem modificar tentativas antigas.

Foram criados dois bancos PostgreSQL locais isolados para verificar publicação vazia e upgrade a partir da revisão anterior. O banco de uso recebeu a nova migration e o seed em uma transação única, com bloqueio breve de escrita e comparação dos hashes de todas as tabelas antigas, exceto o marcador Alembic. Todas as linhas existentes permaneceram idênticas. O segundo seed manteve o estado integralmente; `alembic check` não detectou operações pendentes.

Estado registrado na publicação local:

| Estrutura | Quantidade |
|---|---:|
| Perguntas / alternativas | 50 / 250 |
| Traços / competências | 5 / 6 |
| Atividades totais / ativas / prontas | 24 / 24 / 24 |
| Trilhas / posições | 6 / 24 |
| Formas práticas / questões situacionais | 12 / 48 |
| Políticas / conquistas / desafios | 1 / 6 / 1 |
| Estudos / participantes científicos | 0 / 0 |
| Usuários existentes | 2 |
| Avaliações concluídas / respostas IPIP | 2 / 100 |
| Runs iniciais / itens / tentativas existentes | 1 / 3 / 1 |
| Jornadas, sessões práticas, metas, lembretes, eventos e participações criados pelo seed | 0 |

Nenhuma configuração permanente de ambiente foi alterada. Toda conexão usou localhost; não houve banco remoto. Os bancos isolados permanecem sem registros de validação e não são selecionados pelo `.env`.

## 13. Validação efetivamente executada

Scripts de sessão em `/tmp`, sem testes permanentes novos. TestClient chamou os routers/serviços reais com PostgreSQL local; autenticação, scoring, recomendação, motor e persistência não foram substituídos. Nos testes de janela temporal, o relógio do serviço foi controlado ou timestamps de fixtures locais foram ajustados para exercitar os limites sem esperar dias; as respostas HTTP continuaram sendo reais.

Comandos executados:

```bash
PYTHONPATH=. .venv/bin/python /tmp/softskills_learning_setup.py
PYTHONPATH=. .venv/bin/python /tmp/softskills_paths_validate.py
PYTHONPATH=. .venv/bin/python /tmp/softskills_full_validate.py
PYTHONPATH=. .venv/bin/python /tmp/softskills_concurrency_validate.py
PYTHONPATH=. .venv/bin/python /tmp/softskills_upgrade_validate.py
PYTHONPATH=. .venv/bin/python /tmp/softskills_remaining_validate.py
PYTHONPATH=. .venv/bin/python /tmp/softskills_publish_learning.py
.venv/bin/python -m pytest tests/test_assessments.py -k 'sessions_are_bound or answers_validate or cors' -q
.venv/bin/python -m compileall -q app
```

Os scripts de setup/upgrade invocaram Alembic e os seeds por subprocesso. A publicação final reutilizou a conexão transacional para migration e seed, sem modificar o ambiente Alembic do repositório. Também foram conferidos `/health` e `/openapi.json` da API em execução: 200 e 72 caminhos.

| Cenário | Resultado observado |
|---|---|
| Primeira etapa de trilhas | Seis trilhas, início idempotente, entrada 3, revisão, bloqueio, desbloqueio e recuperação; rollback confirmado |
| Validação integrada principal | 25 conclusões de atividades, 93 etapas; seis jornadas completas; todos os 18 ramos; seis tipos presentes |
| Pré/pós-teste | Todas as 12 formas/48 questões; 0 e 100, evolução positiva/zero/negativa, proteção de gabaritos e imutabilidade |
| Cobertura complementar | Todas as 24 atividades iniciadas por recomendações calculadas a partir de respostas IPIP reais; quatro níveis de entrada; mais uma prática para baseline tardio: 25 conclusões/82 etapas |
| Recomendações contínuas | Retomada/continuidade, prioridades, substituição de jornadas concluídas, ausência de bloqueadas e lista vazia ao concluir todas |
| Revisão/repetição/abandono | Não elevam indevidamente a jornada nem alteram primeira conclusão; atividades inferiores não são marcadas automaticamente |
| Segurança | 404 entre usuários em tentativa, prática, meta, lembrete e sessão de sinais; campos de score/progresso/grupo recusados; POSTs administrativos 403 |
| Preferências/personalização | Determinismo, cinco traços, fronteiras 0/39,99/40/59,99/60/100, privacidade, experiência genérica e estímulo reduzido |
| Metas/lembretes/conquistas | Criação/ajuste/desativação, contagem distinta, seis conquistas, consentimento, duplicatas, teto 1/dia e 3/semana, silêncio e timezone |
| Social | Adesão/saída, contagem sem repetição, agregação, alias opt-in, remoção da exposição após saída |
| Tempo e experiência | Sequência idempotente, intervalo ativo de 20 s, intervalo inativo de 600 s excluído, sessão encerrada, escalas 1–5 e métricas consistentes |
| Pesquisa | Nenhuma inscrição automática; consentimento versionado, controle genérico, experimental personalizado, retirada e exportação sem identificadores privados |
| Concorrência | Oito requisições por operação para início de jornada/prática/run/tentativa, respostas, metas, lembretes e adesão; sem duplicatas |
| Distribuição científica concorrente | Quatro participantes de validação; dois controle e dois experimental; grupo persistente |
| Falha transacional | Trigger PostgreSQL lançou erro real no evento de conclusão; tentativa e efeitos voltaram exatamente ao snapshot anterior; após remover o trigger, conclusão funcionou |
| Upgrade com dados anteriores | Todas as linhas antigas preservadas; tentativa avançada anterior retomada e concluída com hash original mesmo após avaliação mais baixa |
| Seeds/schema | Publicação vazia e upgrade existente, repetição idêntica e Alembic check limpo |
| Suíte existente compatível | 3 passed, 19 deselected; isolamento, relações/atomicidade de respostas e CORS |

As duas validações integradas concluíram **50 tentativas/175 etapas**. Somam-se uma conclusão concorrente e uma conclusão de tentativa anterior no teste de upgrade: **52 conclusões nos lotes principais**, além das verificações intermediárias do módulo de trilhas. As duas suítes integradas concluíram 28 avaliações IPIP reais e verificaram seus resultados. Não foram inseridos scores comportamentais artificiais para substituir o cálculo.

As validações transacionais restauraram hashes de todas as 39 tabelas. A concorrência precisou de commits reais em conexões independentes; o script removeu exclusivamente suas próprias linhas novas no banco isolado e comprovou igualdade integral com o snapshot inicial. O upgrade removeu suas fixtures isoladas após comprovar preservação/retomada. Nenhum usuário ou histórico do banco de uso foi apagado.

### Correções e limites da validação

Foram corrigidos durante a implementação: escapes de uma constraint gerada, caminho do script de seed, resolução do `.env` em script de `/tmp`, posição de argumentos nos decorators de segurança, crédito de conquistas ao iniciar jornada já cumprida no histórico, eventos de metas não semanais e origem da retenção na exportação científica. As falhas de preparação foram corrigidas antes da publicação.

A suíte antiga contém expectativas do questionário anterior e um teste de injeção de falha no commit já identificado como incompatível na etapa anterior. Esses testes não foram alterados nem usados para declarar aprovação; os três compatíveis foram executados. Houve apenas avisos de depreciação TestClient/httpx/AnyIO nas execuções aprovadas.

Não foram realizados nesta tarefa: integração das novas APIs no frontend, teste visual dos novos recursos (não há telas novas), estudo com participantes reais, aferição de tempo real em vários dias, testes de carga prolongados ou implantação em produção. O relógio controlado valida regras de período, não retenção longitudinal observada. O mecanismo administrativo foi exercitado por suas funções reais em banco isolado; nenhum estudo foi ativado no banco de uso. Não se afirma validação científica ou psicométrica.

## 14. Preservação e arquivos

A comparação com o snapshot anterior confirmou intactos: JSON IPIP/alternativas, scoring Big Five, matriz, normalização, níveis, conteúdo integral das 24 atividades e Gestão do Tempo, motor `activity_execution.py`, schemas originais de execução, modelos originais de avaliação/atividade/tentativa, recomendador inicial e serviço de runs, migrations históricas, dependências, testes e todos os arquivos versionados do frontend.

As adaptações no fluxo existente se limitam ao registro das novas rotas/modelos, seed completo, controle de acesso no início, lock uniforme e execução dos efeitos antes do commit da tentativa. As criações administrativas de catálogo foram restringidas por segurança. A forma pública de ActivityAttempt não foi alterada.

Hashes de referência conferidos após a implementação:

| Arquivo protegido | SHA-256 |
|---|---|
| `app/seed_data/assessment.json` | `302bd304072b26259f98ab3b1eaaa682f200ffbdabed0cf41e056590453f8bd1` |
| `app/seed_data/activities.json` | `fa3b68e243c37649e703c457e9d3b9d98abdb5fdffe163f8acce8466509693c6` |
| `app/services/assessment_scoring.py` | `024eb0754b9f0b068388e11d79e24ef7cda5f42292a914e61a2b6eb487d1d9fd` |
| `app/services/assessment_levels.py` | `84d38c3fe03c7dc76a4375c271a92ac3ece8d22c62de76bdef7f28def2a58974` |
| `app/services/activity_execution.py` | `8c44736617d5489e253517b43bf9b152fd7ebaf747cd5f8ec17a44c14eb2525d` |
| `app/services/recommendation_algorithm.py` | `787bf2fcd9463b37a394ca2894b9af2811e0a582707761261d52a8a05946bd3e` |
| `app/services/recommendation_service.py` | `67b8a6c02da95e1f557eb07836cdd338aeba3f865aff149e3258a340a77c2c47` |

### Arquivos modificados

- `.gitignore` — inclui o novo relatório na documentação versionável.
- `README.md`.
- `app/api/routes/assessment_instruments.py`.
- `app/api/routes/assessment_versions.py`.
- `app/api/routes/competencies.py`.
- `app/api/routes/question_competencies.py`.
- `app/api/routes/question_options.py`.
- `app/api/routes/questions.py`.
- `app/main.py`.
- `app/models/__init__.py`.
- `app/repositories/progress_repository.py`.
- `app/seed.py`.
- `app/services/progress_service.py`.
- `docs/implementation/SoftSkills_Lab_Implementacao.md`.

### Arquivos criados

- `docs/implementation/Backend_Completo.md`.
- `alembic/versions/d043d0ce8f7f_learning_journeys_practical_assessment_.py`.
- `app/api/dependencies/catalog.py`.
- `app/api/routes/assessment_recovery.py`.
- `app/api/routes/learning_paths.py`.
- `app/api/routes/learning_support.py`.
- `app/api/routes/practical.py`.
- `app/models/engagement.py`.
- `app/models/learning.py`.
- `app/models/research.py`.
- `app/repositories/assessment_recovery_repository.py`.
- `app/repositories/engagement_repository.py`.
- `app/repositories/learning_repository.py`.
- `app/repositories/practical_repository.py`.
- `app/repositories/research_repository.py`.
- `app/research_admin.py`.
- `app/schemas/engagement.py`.
- `app/schemas/learning.py`.
- `app/schemas/persuasion.py`.
- `app/schemas/practical.py`.
- `app/schemas/social.py`.
- `app/seed_data/persuasion_policy.json`.
- `app/seed_data/practical_assessments.json`.
- `app/seed_learning.py`.
- `app/services/achievement_service.py`.
- `app/services/assessment_recovery_service.py`.
- `app/services/engagement_service.py`.
- `app/services/goal_service.py`.
- `app/services/learning_effects.py`.
- `app/services/learning_service.py`.
- `app/services/learning_support.py`.
- `app/services/persuasion_service.py`.
- `app/services/practical_service.py`.
- `app/services/preference_service.py`.
- `app/services/reminder_service.py`.
- `app/services/research_service.py`.
- `app/services/social_service.py`.

Arquivos removidos: nenhum.

A responsabilidade dos arquivos novos acompanha o domínio: models/migration persistem definições e integridade; schemas e routers definem contratos; repositories recuperam dados/propriedade; services implementam as regras; JSONs e seed publicam instrumentos/política; CLI controla pesquisa; este relatório documenta a integração. Scripts de validação ficaram em `/tmp`, fora do repositório. Não houve commit, push ou merge.

## 15. Situação final

| Funcionalidade | Situação técnica |
|---|---|
| Seis trilhas e associação das 24 atividades | Implementada e validada |
| Acesso, entrada, revisão, desbloqueio e progressão | Implementada e validada |
| Recomendações contínuas e preservação das iniciais | Implementada e validada |
| Avaliações práticas e evolução observada | Implementada e validada |
| Política persuasiva e preferências | Implementada e validada |
| Metas | Implementada e validada |
| Lembretes internos | Implementada e validada |
| Conquistas | Implementada e validada |
| Apoio social voluntário | Implementada e validada |
| Indicadores, sinais de tempo e avaliações de experiência | Implementada e validada |
| Consentimento, grupos, desistência e exportação científica | Implementada e validada em ambiente isolado; nenhum estudo real ativo |
| Recuperação de avaliações/resultados | Implementada e validada |
| Migrations, seeds, concorrência e rollback | Implementada e validada |
| Compatibilidade dos fluxos HTTP anteriores | Validada, com as mudanças explícitas de acesso/publicação documentadas |
| Integração das novas APIs no frontend | Não implementada, conforme restrição expressa |
| Validação pedagógica e equivalência empírica das formas | Não realizada; requer investigação específica |
| Experimento científico com participantes reais | Não realizado; infraestrutura disponível sem ativação automática |

O escopo técnico do backend está implementado e publicado localmente. As pendências concretas são integrar as novas APIs na interface, definir/autorizar o protocolo antes de ativar um estudo e executar a investigação pedagógica/científica. Não se afirma que essas etapas tenham sido realizadas pela validação técnica.
