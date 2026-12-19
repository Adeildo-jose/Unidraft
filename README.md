# 📋 Unidraft — Seletivas Esportivas da UFRPE

> Plataforma para técnicos das equipes da UFRPE organizarem seletivas e para atletas se inscreverem nelas, com notificações por e-mail.

![Python](https://img.shields.io/badge/Python-3.11%2B-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API%20REST-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-SQLAlchemy%202-336791?logo=postgresql&logoColor=white)
![Testes](https://img.shields.io/badge/testes-115%20pytest-green)
![Status](https://img.shields.io/badge/Status-v3.0%20(Fase%201)-orange)

---

## 📚 Visão geral

- **Técnicos** criam seletivas (esporte, modalidade, data e limite de vagas), acompanham os inscritos e podem cancelar uma seletiva, avisando todos por e-mail.
- **Atletas** encontram seletivas futuras do seu esporte e modalidade e se inscrevem ou cancelam a inscrição; o técnico é avisado por e-mail.
- **Visitantes** veem a vitrine pública de seletivas abertas, sem login.
- Cadastro restrito a e-mails institucionais (`@ufrpe.br`), senhas com hash **bcrypt** e login por **token JWT**.

O backend é uma **API REST em FastAPI** com PostgreSQL. Um frontend em React está planejado (veja o [roadmap](#️-roadmap)), e a versão original em linha de comando continua disponível.

---

## 🚀 Como executar

Requisitos: **Python 3.11+**. O Docker é opcional (só para o PostgreSQL).

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    |    Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env               # Windows: copy .env.example .env
```

### API

```bash
alembic upgrade head                                     # cria/atualiza as tabelas
uvicorn unidraft.api.app:criar_app --factory --reload
```

Abra **http://localhost:8000/docs**: a documentação interativa (Swagger) permite testar todas as rotas. Cadastre-se em `POST /auth/cadastro`, clique em **Authorize** e entre com e-mail (campo *username*) e senha.

Sem `UNIDRAFT_DATABASE_URL` no `.env`, o banco é um SQLite em `backend/data/`. Para usar **PostgreSQL**:

```bash
docker compose up -d     # na raiz do projeto
```

e no `backend/.env`: `UNIDRAFT_DATABASE_URL=postgresql+psycopg://unidraft:unidraft@localhost:5432/unidraft`.

### Linha de comando (versão original)

```bash
python -m unidraft
```

A CLI usa os mesmos serviços e o mesmo banco da API, e aplica as migrações sozinha.

### E-mail (opcional)

Sem configuração, tudo funciona, só sem notificações. Para ativar, preencha `UNIDRAFT_SMTP_USUARIO` e `UNIDRAFT_SMTP_SENHA` no `.env` (no Gmail, use uma [senha de app](https://myaccount.google.com/apppasswords)). O `.env` está no `.gitignore`: **credenciais nunca vão para o repositório.**

---

## 🔌 Endpoints

| Método | Rota | Acesso | Descrição |
|---|---|---|---|
| `POST` | `/auth/cadastro` | público | Cria uma conta |
| `POST` | `/auth/login` | público | Troca e-mail e senha por um token JWT |
| `GET` | `/seletivas` | público | Seletivas abertas (filtros `esporte` e `modalidade`) |
| `GET` | `/seletivas/{id}` | público | Detalhes de uma seletiva |
| `GET` | `/esportes` · `/saude` | público | Catálogo de esportes · verificação de saúde |
| `GET` `PATCH` | `/me` | logado | Ver e editar o perfil (nome, modalidade, esporte) |
| `PUT` | `/me/senha` | logado | Alterar senha (exige a atual) |
| `POST` | `/me/exclusao` | logado | Excluir a conta (exige a senha) |
| `POST` | `/seletivas` | técnico | Criar seletiva |
| `GET` | `/me/seletivas` | técnico | Minhas seletivas, inclusive encerradas e canceladas |
| `GET` | `/seletivas/{id}/inscritos` | técnico dono | Lista de inscritos |
| `POST` | `/seletivas/{id}/cancelamento` | técnico dono | Cancelar seletiva (avisa os inscritos) |
| `GET` | `/me/seletivas-disponiveis` | atleta | Seletivas do meu esporte e modalidade |
| `GET` | `/me/inscricoes` | atleta | Minhas inscrições |
| `POST` `DELETE` | `/seletivas/{id}/inscricao` | atleta | Inscrever-se · cancelar inscrição |

Erros seguem um padrão: `{"detail": "mensagem"}`, com **401** (não autenticado), **403** (sem permissão), **404** (não encontrado), **409** (regra de negócio, ex.: seletiva lotada) e **422** (dado inválido).

---

## 🛠️ Arquitetura

```
              ┌──────────────┐   ┌──────────────┐
              │  API FastAPI │   │     CLI      │   ← interfaces (só entrada e saída)
              └──────┬───────┘   └──────┬───────┘
                     └────────┬─────────┘
                      ┌───────▼────────┐
                      │    Serviços    │   ← regras de negócio, sem HTTP nem SQL
                      └───────┬────────┘
                      ┌───────▼────────┐
                      │  Repositórios  │   ← convertem entidades ↔ tabelas
                      └───────┬────────┘
                      ┌───────▼────────┐
                      │  SQLAlchemy 2  │   ← PostgreSQL ou SQLite, migrações Alembic
                      └────────────────┘
```

```
backend/
├── unidraft/
│   ├── modelos.py · validacao.py · erros.py · tempo.py · esportes.py   # domínio
│   ├── servicos/          # contas.py, seletivas.py: regras de negócio
│   ├── repositorios.py    # acesso ao banco
│   ├── db/                # tabelas ORM e conexão
│   ├── api/               # app, rotas, esquemas Pydantic, JWT, dependências
│   ├── cli/               # interface de terminal
│   ├── seguranca.py       # bcrypt
│   └── notificacoes.py    # e-mail SMTP
├── alembic/               # migrações do banco
└── tests/                 # 115 testes
```

**Decisões de projeto**

- **Regras de negócio independentes da interface:** API e CLI chamam os mesmos serviços. Os serviços lançam erros de domínio tipados (`ErroPermissao`, `ErroRegraNegocio`…), e a API traduz cada um para um status HTTP num único lugar.
- **Uma transação por requisição:** se qualquer passo falhar, nada é gravado (por exemplo, um `PATCH /me` com um campo inválido não salva os outros).
- **Concorrência:** a inscrição trava a linha da seletiva (`SELECT … FOR UPDATE`), e o banco tem restrição de unicidade em (seletiva, atleta). Duas inscrições simultâneas nunca ocupam a mesma última vaga, e há um teste que prova isso no PostgreSQL.
- **E-mails em segundo plano** (`BackgroundTasks`): a resposta HTTP não espera o servidor SMTP.
- **Datas com fuso horário:** gravadas em UTC e exibidas no horário de Recife.
- **Injeção de dependências:** relógio, notificador, hasher e banco são trocáveis, então os testes controlam "o tempo" e não enviam e-mails.
- **Segurança:** bcrypt, JWT com expiração, login com mensagem e tempo constantes (não revela quais e-mails existem), troca de senha e exclusão de conta exigindo a senha atual, IDs nunca reaproveitados (o token de uma conta excluída não vale para outra) e entrada da API com campos extras recusados.

---

## 🧪 Testes e qualidade

```bash
cd backend
pytest              # 115 testes (SQLite em memória)
ruff check . && ruff format --check .
```

Para rodar no PostgreSQL, inclusive o teste de concorrência:

```bash
UNIDRAFT_TESTE_DATABASE_URL=postgresql+psycopg://unidraft:unidraft@localhost:5432/unidraft pytest
```

Cobertura: regras de negócio, validações, repositórios, migrações (um teste confere que elas geram exatamente o esquema dos modelos), tokens, e-mail e testes de ponta a ponta da API com requisições HTTP.

---

## 🗺️ Roadmap

| Fase | Conteúdo | Status |
|---|---|---|
| **0 — Base** | Segurança (hash, `.env`), correções, arquitetura em camadas, testes, lint | ✅ |
| **1 — API** | FastAPI, PostgreSQL + SQLAlchemy + Alembic, autenticação JWT, permissões por papel | ✅ |
| **2 — Funcionalidades** | Seletiva completa (local, prazo, requisitos), avaliação e resultado, lista de espera, perfil de atleta, admin da coordenação, confirmação de e-mail | ⏳ |
| **3 — Frontend** | React + TypeScript + Tailwind: landing page, painéis de atleta e de técnico | ⏳ |
| **4 — Vitrine** | Docker da aplicação, CI no GitHub Actions, deploy e demo pública | ⏳ |

---

## 📅 Histórico de versões

- **v3.0 (Fase 1):** API REST em FastAPI com 18 rotas e documentação Swagger; PostgreSQL/SQLite com SQLAlchemy 2 e migrações Alembic; login JWT; permissões por papel; vitrine pública; e-mails em segundo plano; datas com fuso horário; proteção contra inscrições simultâneas; 115 testes.
- **v2.1 (Fase 0):** arquitetura em camadas; senhas com bcrypt; credenciais via `.env`; datas reais; modalidade na seletiva; correção do envio de e-mail para vários destinatários; exclusão de conta sem dados órfãos; testes automatizados.
- **v2.0:** criação, inscrição e cancelamento de seletivas; notificações por e-mail via SMTP.
- **v1.0:** cadastro de usuários, escolha de esporte e modalidade, persistência em JSON.

---

## 📄 Licença

MIT
