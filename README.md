# 📋 Unidraft — Seletivas Esportivas da UFRPE

> Plataforma para as equipes esportivas da UFRPE organizarem seletivas de ponta a ponta: divulgação, inscrições com lista de espera, avaliação dos atletas por critério e publicação do resultado.

![Python](https://img.shields.io/badge/Python-3.11%2B-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API%20REST-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-SQLAlchemy%202-336791?logo=postgresql&logoColor=white)
![Testes](https://img.shields.io/badge/testes-179%20pytest-green)
![Status](https://img.shields.io/badge/Status-v4.0%20(Fase%202)-orange)

---

## 📚 Visão geral

O ciclo completo de uma seletiva:

1. **Coordenação de esportes** aprova os técnicos que se cadastram e acompanha um painel com indicadores.
2. **Técnico** publica a seletiva com título, local, data, prazo de inscrição, requisitos, número de vagas e critérios de avaliação (ex.: técnica, tática, condicionamento).
3. **Atleta** monta seu perfil (curso, período, posição, altura, experiência) e se inscreve. Se as vagas acabaram, entra na **lista de espera** e é promovido sozinho quando alguém desiste.
4. Na véspera, os confirmados recebem um **lembrete por e-mail**.
5. No dia, o técnico registra presença e dá **notas de 0 a 10 por critério**, vê o **ranking** e exporta tudo para **planilha (CSV)**.
6. O técnico **publica o resultado** (aprovado, suplente, não aprovado ou ausente) e cada atleta recebe as próprias notas por e-mail.

Também tem:

- **Vitrine pública** de seletivas abertas, com busca e filtros, sem login.
- Cadastro só com e-mail institucional (`@ufrpe.br`), **confirmação de e-mail** e **recuperação de senha** por link.

O backend é uma **API REST em FastAPI** com PostgreSQL. O frontend em React é a próxima fase (veja o [roadmap](#️-roadmap)).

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

```bash
python -m unidraft migrar                                # cria/atualiza as tabelas
python -m unidraft criar-coordenacao --nome "Seu Nome" --email voce@ufrpe.br
uvicorn unidraft.api.app:criar_app --factory --reload
```

Abra **http://localhost:8000/docs**: a documentação interativa (Swagger) permite testar todas as rotas. Clique em **Authorize** e entre com e-mail (campo *username*) e senha.

Sem `UNIDRAFT_DATABASE_URL` no `.env`, o banco é um SQLite em `backend/data/`. Para usar **PostgreSQL**:

```bash
docker compose up -d     # na raiz do projeto
```

e no `backend/.env`: `UNIDRAFT_DATABASE_URL=postgresql+psycopg://unidraft:unidraft@localhost:5432/unidraft`.

### Comandos de administração

| Comando | Para quê |
|---|---|
| `python -m unidraft migrar` | Aplica as migrações do banco (o mesmo que `alembic upgrade head`) |
| `python -m unidraft criar-coordenacao --nome … --email …` | Cria uma conta da coordenação (a senha é pedida no terminal ou lida de `UNIDRAFT_SENHA_COORDENACAO`) |
| `python -m unidraft enviar-lembretes` | Envia o lembrete das seletivas das próximas 24 h. Cada seletiva recebe um só; agende de hora em hora (cron) |

### E-mail (opcional)

Sem configuração, tudo funciona, só sem notificações. Para ativar, preencha `UNIDRAFT_SMTP_USUARIO` e `UNIDRAFT_SMTP_SENHA` no `.env` (no Gmail, use uma [senha de app](https://myaccount.google.com/apppasswords)). Com o e-mail ativo, a confirmação de cadastro passa a ser exigida (ajustável em `UNIDRAFT_EXIGIR_CONFIRMACAO_EMAIL`), e os links apontam para `UNIDRAFT_URL_FRONTEND`. O `.env` está no `.gitignore`: **credenciais nunca vão para o repositório.**

---

## 🔌 Endpoints

**Públicos e autenticação**

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/seletivas` | Seletivas abertas: filtros `esporte`, `modalidade`, `de`, `ate` e `busca` |
| `GET` | `/seletivas/{id}` | Detalhes de uma seletiva |
| `GET` | `/esportes` · `/saude` | Catálogo de esportes · verificação de saúde |
| `POST` | `/auth/cadastro` | Cria uma conta de atleta ou de técnico |
| `POST` | `/auth/login` | Troca e-mail e senha por um token JWT |
| `POST` | `/auth/confirmar-email` · `/auth/reenviar-confirmacao` | Confirmação de e-mail |
| `POST` | `/auth/recuperar-senha` · `/auth/redefinir-senha` | Esqueci minha senha (link de uso único, válido por 30 min) |

**Minha conta** (qualquer usuário logado)

| Método | Rota | Descrição |
|---|---|---|
| `GET` `PATCH` | `/me` | Ver e editar o perfil |
| `PUT` | `/me/senha` | Alterar senha (exige a atual e encerra as outras sessões) |
| `POST` | `/me/exclusao` | Excluir a conta (exige a senha) |

**Atleta**

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/me/seletivas-disponiveis` | Seletivas do meu esporte e modalidade |
| `GET` | `/me/inscricoes` | Minhas inscrições, posição na espera e resultado publicado |
| `POST` `DELETE` | `/seletivas/{id}/inscricao` | Inscrever-se (ou entrar na espera) · cancelar |

**Técnico** (só nas próprias seletivas)

| Método | Rota | Descrição |
|---|---|---|
| `POST` | `/seletivas` | Criar seletiva (exige conta aprovada) |
| `PATCH` | `/seletivas/{id}` | Editar (aumentar vagas promove a espera; mudar data ou local avisa os inscritos) |
| `POST` | `/seletivas/{id}/cancelamento` | Cancelar (avisa os inscritos) |
| `GET` | `/me/seletivas` | Minhas seletivas, inclusive finalizadas e canceladas |
| `GET` | `/seletivas/{id}/inscricoes` | Inscrições com o perfil de cada atleta |
| `GET` | `/seletivas/{id}/inscricoes.csv` | Planilha para o Excel |
| `PUT` | `/seletivas/{id}/inscricoes/{id}/avaliacao` | Presença, notas por critério e resultado |
| `GET` | `/seletivas/{id}/ranking` | Confirmados ordenados pela média |
| `POST` | `/seletivas/{id}/resultado` | Publicar o resultado (finaliza e envia e-mails) |

**Coordenação**

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/coordenacao/tecnicos?status=pendente` | Técnicos (filtro por status) |
| `POST` | `/coordenacao/tecnicos/{id}/aprovacao` · `/recusa` | Aprovar ou recusar um técnico |
| `GET` | `/coordenacao/painel` | Indicadores: usuários, seletivas, inscrições, taxa de aprovação e de presença, ranking de esportes |

Erros seguem um padrão: `{"detail": "mensagem"}`, com **401** (não autenticado), **403** (sem permissão), **404** (não encontrado), **409** (regra de negócio, ex.: prazo encerrado) e **422** (dado inválido).

### Situação de uma seletiva

```
aberta ──(vagas acabam)──► lotada ──(prazo)──► inscricoes_encerradas ──(horário)──► em_avaliacao ──(publicar)──► finalizada
   └───────────────────────────── cancelada (a qualquer momento antes do horário) ─────────────────────────────┘
```

O atleta só vê notas e resultado depois da publicação.

---

## 🛠️ Arquitetura

```
                      ┌────────────────────┐
                      │    API FastAPI     │   ← só entrada e saída (HTTP, esquemas Pydantic)
                      └─────────┬──────────┘
                      ┌─────────▼──────────┐
                      │      Serviços      │   ← regras de negócio, sem HTTP nem SQL
                      └─────────┬──────────┘
                      ┌─────────▼──────────┐
                      │    Repositórios    │   ← convertem entidades ↔ tabelas
                      └─────────┬──────────┘
                      ┌─────────▼──────────┐
                      │    SQLAlchemy 2    │   ← PostgreSQL ou SQLite, migrações Alembic
                      └────────────────────┘
```

```
backend/
├── unidraft/
│   ├── modelos.py · validacao.py · erros.py · tempo.py · esportes.py   # domínio
│   ├── servicos/          # contas, seletivas, coordenação: regras de negócio
│   ├── repositorios.py    # acesso ao banco
│   ├── db/                # tabelas ORM e conexão
│   ├── api/               # app, rotas, esquemas, dependências
│   ├── tokens.py          # JWT (sessão, confirmação de e-mail, redefinição de senha)
│   ├── mensagens.py       # textos dos e-mails
│   ├── seguranca.py       # bcrypt
│   ├── notificacoes.py    # e-mail SMTP
│   └── __main__.py        # comandos de administração
├── alembic/               # migrações do banco
└── tests/                 # 179 testes
```

**Decisões de projeto**

- **Regras de negócio independentes da interface:** os serviços lançam erros de domínio tipados (`ErroPermissao`, `ErroRegraNegocio`…), e a API traduz cada um para um status HTTP num único lugar.
- **Uma transação por requisição:** se qualquer passo falhar, nada é gravado.
- **Concorrência:** a inscrição trava a linha da seletiva (`SELECT … FOR UPDATE`), e o banco tem restrição de unicidade em (seletiva, atleta). Duas inscrições simultâneas nunca ocupam a mesma última vaga: a segunda vai para a lista de espera. Há um teste que prova isso no PostgreSQL.
- **Tokens com finalidade e "impressão digital" da senha:** um link de redefinição não serve como sessão (e vice-versa). Trocar a senha invalida as sessões abertas e torna o link de redefinição de uso único, sem precisar de tabela de tokens.
- **Migrações seguras para dados existentes:** a migração da Fase 2 preenche os campos novos das seletivas antigas antes de torná-los obrigatórios. Um teste sobe um banco da v3.0 com dados, migra, confere que nada se perdeu e desfaz.
- **E-mails em segundo plano** (`BackgroundTasks`): a resposta HTTP não espera o servidor SMTP.
- **Datas com fuso horário:** gravadas em UTC e exibidas no horário de Recife.
- **Injeção de dependências:** relógio, notificador, hasher e banco são trocáveis, então os testes controlam "o tempo" (prazo, véspera, expiração de links) e não enviam e-mails.
- **Segurança:** bcrypt, login com mensagem e tempo constantes, rotas de recuperação que não revelam quais e-mails existem, IDs nunca reaproveitados e entrada da API com campos extras recusados.

---

## 🧪 Testes e qualidade

```bash
cd backend
pytest              # 179 testes (SQLite em memória)
ruff check . && ruff format --check .
```

Para rodar no PostgreSQL, inclusive o teste de concorrência:

```bash
UNIDRAFT_TESTE_DATABASE_URL=postgresql+psycopg://unidraft:unidraft@localhost:5432/unidraft pytest
```

Cobertura:

- regras de negócio: lista de espera, prazos, edição, avaliação, ranking, lembretes e aprovação de técnicos;
- validações e repositórios;
- migrações: geram exatamente o esquema dos modelos e preservam os dados antigos;
- tokens e e-mail;
- comandos de administração;
- testes de ponta a ponta da API, com requisições HTTP.

---

## 🗺️ Roadmap

| Fase | Conteúdo | Status |
|---|---|---|
| **0 — Base** | Segurança (hash, `.env`), correções, arquitetura em camadas, testes, lint | ✅ |
| **1 — API** | FastAPI, PostgreSQL + SQLAlchemy + Alembic, autenticação JWT, permissões por papel | ✅ |
| **2 — Funcionalidades** | Seletiva completa (local, prazo, requisitos, critérios), lista de espera, avaliação e resultado, ranking, CSV, lembretes, perfil de atleta, coordenação, confirmação de e-mail e recuperação de senha | ✅ |
| **3 — Frontend** | React + TypeScript + Tailwind: landing page, painéis de atleta, técnico e coordenação | ⏳ |
| **4 — Vitrine** | Docker da aplicação, CI no GitHub Actions, deploy e demo pública | ⏳ |

---

## 📅 Histórico de versões

- **v4.0 (Fase 2):** ciclo completo da seletiva (prazo, lista de espera com promoção automática, avaliação por critérios, ranking, publicação do resultado); exportação CSV; lembretes de véspera; perfil esportivo do atleta; coordenação com aprovação de técnicos e painel de indicadores; confirmação de e-mail e recuperação de senha; comandos de administração. A CLI interativa foi aposentada (continua no histórico, na v3.0).
- **v3.0 (Fase 1):** API REST em FastAPI com documentação Swagger; PostgreSQL/SQLite com SQLAlchemy 2 e migrações Alembic; login JWT; permissões por papel; vitrine pública; e-mails em segundo plano; datas com fuso horário; proteção contra inscrições simultâneas.
- **v2.1 (Fase 0):** arquitetura em camadas; senhas com bcrypt; credenciais via `.env`; datas reais; modalidade na seletiva; correção do envio de e-mail para vários destinatários; exclusão de conta sem dados órfãos; testes automatizados.
- **v2.0:** criação, inscrição e cancelamento de seletivas; notificações por e-mail via SMTP.
- **v1.0:** cadastro de usuários, escolha de esporte e modalidade, persistência em JSON.

---

## 📄 Licença

MIT
