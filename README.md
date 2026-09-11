# SoftSkills Lab Backend

Backend do **SoftSkills Lab**, aplicação voltada ao diagnóstico e ao desenvolvimento de soft skills por meio de avaliação, atividades e recomendações.

## Objetivo

A API deve oferecer suporte para o seguinte fluxo:

```text
Usuário
→ avaliação
→ respostas
→ resultado/perfil
→ recomendação de atividades
→ execução
→ progresso
```

O backend é independente da tecnologia escolhida para o frontend/mobile.

## Stack

- Python
- FastAPI
- PostgreSQL
- SQLAlchemy
- Alembic
- Pydantic
- Pytest
- Docker

A implementação deve começar simples e evoluir conforme as necessidades reais do projeto.

## Arquitetura

```text
Cliente
   ↓
FastAPI Routes
   ↓
Services
   ↓
Repositories
   ↓
SQLAlchemy Models
   ↓
PostgreSQL
```

Os contratos HTTP são definidos com Pydantic em `schemas/`.

Veja detalhes em:
- `docs/ARCHITECTURE.md`
- `docs/BACKEND_SPEC.md`
- `docs/DECISIONS.md`

## Estrutura

```text
softskills-backend/
├── AGENTS.md
├── README.md
├── app/
│   ├── main.py
│   ├── api/
│   │   └── routes/
│   ├── schemas/
│   ├── services/
│   ├── repositories/
│   ├── models/
│   ├── db/
│   └── core/
├── tests/
└── docs/
    ├── ARCHITECTURE.md
    ├── BACKEND_SPEC.md
    └── DECISIONS.md
```

Nem todas as pastas precisam conter implementação desde o primeiro commit. Elas devem ser utilizadas conforme o projeto evoluir.

## Ambiente — Ubuntu / WSL

Criar ambiente virtual:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Instalar dependências atuais:

```bash
pip install -r requirements.txt
```

Executar a API:

```bash
uvicorn app.main:app --reload
```

Swagger:

```text
http://localhost:8000/docs
```

## Rotas iniciais

A organização atual não utiliza prefixo global `/api/v1`.

```text
GET  /health
POST /auth/register
POST /auth/login
```

Cada grupo de rotas possui seu próprio `APIRouter` e é registrado diretamente no `main.py`.

## Configuração

Segredos e configurações locais devem ficar em `.env`.

Exemplo futuro de `.env.example`:

```env
DATABASE_URL=
SECRET_KEY=
```

O `.env` real nunca deve ser versionado.

## Convenções principais

- routes: HTTP;
- schemas: entrada/saída;
- services: regras de negócio;
- repositories: acesso aos dados;
- models: persistência;
- db: infraestrutura do banco;
- core: configurações e recursos compartilhados.

## Documentação para agentes de código

Antes de realizar mudanças relevantes, consulte `AGENTS.md`.

As decisões técnicas mais recentes ficam em `docs/DECISIONS.md`.
