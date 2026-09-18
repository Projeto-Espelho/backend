# SoftSkills Lab Backend

Backend do **SoftSkills Lab**, aplicação voltada ao diagnóstico e ao desenvolvimento de soft skills por meio de avaliações, atividades e recomendações.

## Objetivo

A API deve oferecer suporte ao seguinte fluxo:

```text
Usuário
   ↓
Avaliação
   ↓
Respostas
   ↓
Resultado / Perfil
   ↓
Recomendação de atividades
   ↓
Execução
   ↓
Progresso
```

O backend é independente da tecnologia escolhida para o frontend ou aplicação mobile.

## Stack

- Python
- FastAPI
- PostgreSQL
- SQLAlchemy
- Psycopg
- Alembic
- Pydantic
- Pytest
- Docker
- Docker Compose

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

Documentação complementar:

- `docs/ARCHITECTURE.md`
- `docs/BACKEND_SPEC.md`
- `docs/DECISIONS.md`

## Estrutura

```text
backend/
├── AGENTS.md
├── README.md
├── requirements.txt
├── compose.yaml
├── alembic.ini
├── alembic/
│   └── versions/
├── app/
│   ├── main.py
│   ├── api/
│   │   └── routes/
│   ├── schemas/
│   ├── services/
│   ├── repositories/
│   ├── models/
│   ├── db/
│   │   ├── base.py
│   │   └── session.py
│   └── core/
├── tests/
└── docs/
    ├── ARCHITECTURE.md
    ├── BACKEND_SPEC.md
    └── DECISIONS.md
```

Nem todas as pastas precisam conter implementação desde o primeiro momento. Elas serão utilizadas conforme o projeto evoluir.

## Ambiente — Ubuntu

### 1. Criar e ativar o ambiente virtual

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Instalar as dependências

```bash
pip install -r requirements.txt
```

### 3. Configurar as variáveis de ambiente

Crie um arquivo `.env` na raiz do backend com base no `.env.example`.

Exemplo:

```env
POSTGRES_USER=softskills
POSTGRES_PASSWORD=softskills
POSTGRES_DB=softskills
POSTGRES_PORT=5432
```

O arquivo `.env` contém configurações locais e não deve ser versionado.

O repositório deve conter apenas um `.env.example` sem informações sensíveis.

### 4. Subir o PostgreSQL

O PostgreSQL é executado localmente através do Docker Compose.

```bash
docker compose up -d
```

Caso o Docker exija privilégios de administrador:

```bash
sudo docker compose up -d
```

Para verificar se o banco está rodando:

```bash
docker compose ps
```

ou, se necessário:

```bash
sudo docker compose ps
```

### 5. Executar a API

```bash
uvicorn app.main:app --reload
```

A API ficará disponível em:

```text
http://localhost:8000
```

Documentação Swagger:

```text
http://localhost:8000/docs
```

## Banco de dados

O projeto utiliza PostgreSQL executado localmente com Docker.

A comunicação entre o backend e o banco segue o fluxo:

```text
FastAPI
   ↓
SQLAlchemy
   ↓
Psycopg
   ↓
PostgreSQL
   ↓
Docker
```

O SQLAlchemy é responsável pela camada de acesso ao banco e o Psycopg atua como driver de comunicação com o PostgreSQL.

A configuração atual já possui:

- `engine` do SQLAlchemy;
- fábrica de sessões `SessionLocal`;
- dependência `get_db()`;
- `Base` para os futuros models;
- conexão com PostgreSQL testada com sucesso.

As informações de conexão são obtidas das variáveis presentes no arquivo `.env`.

## Migrations

O projeto utiliza **Alembic** para controlar e versionar alterações na estrutura do banco de dados.

O Alembic já está configurado para utilizar:

```text
SQLAlchemy Models
       ↓
Base.metadata
       ↓
Alembic
       ↓
PostgreSQL
```

As primeiras migrations serão criadas quando os models da aplicação forem definidos a partir da modelagem do banco de dados.

As migrations ficarão armazenadas em:

```text
alembic/versions/
```

Para verificar a revisão atual do banco:

```bash
alembic current
```

Futuramente, novas migrations poderão ser geradas com:

```bash
alembic revision --autogenerate -m "descricao da alteracao"
```

E aplicadas com:

```bash
alembic upgrade head
```

## Rotas

A organização atual não utiliza prefixo global `/api/v1`.

### Implementada

```text
GET /health
```

### Planejadas

```text
POST /auth/register
POST /auth/login
```

Cada grupo de rotas possui seu próprio `APIRouter` e é registrado diretamente no `main.py`.

## Configuração

As configurações locais ficam no arquivo `.env`.

Atualmente são utilizadas:

```env
POSTGRES_USER=
POSTGRES_PASSWORD=
POSTGRES_DB=
POSTGRES_PORT=5432
```

O `compose.yaml` utiliza essas variáveis para configurar o PostgreSQL.

O backend utiliza as mesmas variáveis para criar a conexão com o banco através do SQLAlchemy.

O arquivo `.env` real nunca deve ser versionado.

## Convenções principais

- `routes`: endpoints HTTP;
- `schemas`: validação de entrada e saída;
- `services`: regras de negócio;
- `repositories`: acesso aos dados;
- `models`: representação das entidades persistidas;
- `db`: infraestrutura de conexão com o banco;
- `core`: configurações e recursos compartilhados.

## Estado atual

A infraestrutura inicial do backend está preparada.

Concluído:

- estrutura inicial do FastAPI;
- PostgreSQL configurado com Docker Compose;
- variáveis de ambiente configuradas com `.env`;
- persistência do PostgreSQL através de volume Docker;
- SQLAlchemy configurado;
- Psycopg configurado;
- conexão entre backend e PostgreSQL testada;
- `engine` e sessões do banco configurados;
- `Base` do SQLAlchemy criada;
- Alembic instalado e configurado.

Próximas etapas:

```text
Modelagem do banco / DER
        ↓
Models SQLAlchemy
        ↓
Primeiras migrations
        ↓
Repositories e Services
        ↓
Cadastro e autenticação
        ↓
Avaliações
        ↓
Resultados
        ↓
Recomendações
        ↓
Progresso
```