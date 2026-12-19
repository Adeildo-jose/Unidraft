# 📋 Unidraft — Seletivas Esportivas da UFRPE

> Sistema para técnicos das equipes da UFRPE organizarem seletivas e para atletas se inscreverem nelas, com notificações por e-mail.

![Python](https://img.shields.io/badge/Python-3.11%2B-blue?logo=python&logoColor=white)
![Testes](https://img.shields.io/badge/testes-pytest-green)
![Lint](https://img.shields.io/badge/lint-ruff-purple)
![Status](https://img.shields.io/badge/Status-v2.1%20(Fase%200)-orange)

---

## 📚 Visão geral

- **Técnicos** criam seletivas (esporte, modalidade, data e limite de vagas), acompanham os inscritos e podem cancelar uma seletiva, avisando todos os inscritos.
- **Atletas** veem as seletivas futuras do seu esporte e modalidade, se inscrevem e cancelam a inscrição, e o técnico é avisado por e-mail.
- Cadastro restrito a e-mails institucionais (`@ufrpe.br`), com senha forte guardada como hash **bcrypt**.

Hoje o projeto roda como aplicação de terminal com dados em JSON. Ele está sendo evoluído para uma aplicação web (veja o [roadmap](#-roadmap)).

---

## 🚀 Como executar

Requisitos: **Python 3.11+**.

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    |    Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m unidraft
```

Os dados ficam em `backend/data/` (criada automaticamente e fora do Git).

### E-mail (opcional)

Sem configuração o sistema funciona normalmente, apenas sem enviar notificações. Para ativar:

1. Copie `backend/.env.example` para `backend/.env`.
2. Preencha `UNIDRAFT_SMTP_USUARIO` e `UNIDRAFT_SMTP_SENHA`. No Gmail, use uma [senha de app](https://myaccount.google.com/apppasswords).

> O arquivo `.env` está no `.gitignore`: **credenciais nunca vão para o repositório.**

### Testes e qualidade

```bash
cd backend
pytest          # 82 testes: regras de negócio, validações, persistência e e-mail
ruff check .    # lint
ruff format .   # formatação
```

---

## 🛠️ Arquitetura

O código é separado em camadas. As **regras de negócio não dependem da interface**: a CLI atual e a API web planejada usam os mesmos serviços.

```
backend/
├── unidraft/
│   ├── modelos.py         # Entidades: Usuario, Seletiva, enums de função/modalidade/status
│   ├── validacao.py       # Validação e normalização de nome, e-mail, senha, data e limite
│   ├── erros.py           # Exceções de domínio (validação, permissão, regra de negócio…)
│   ├── seguranca.py       # Hash de senhas com bcrypt
│   ├── esportes.py        # Catálogo de esportes
│   ├── repositorios.py    # Persistência em JSON com gravação atômica
│   ├── notificacoes.py    # Envio de e-mail via SMTP (ou notificador nulo)
│   ├── mensagens.py       # Textos dos e-mails
│   ├── config.py          # Configuração via variáveis de ambiente / .env
│   ├── aplicacao.py       # Monta os serviços com suas dependências
│   ├── servicos/
│   │   ├── contas.py      # Cadastro, login, perfil, troca de senha, exclusão de conta
│   │   └── seletivas.py   # Criar/cancelar seletivas, inscrever/cancelar inscrição
│   └── cli/               # Interface de terminal (só entrada e saída)
└── tests/                 # pytest com relógio fixo, pastas temporárias e e-mail falso
```

**Decisões de projeto**

- **Injeção de dependências:** os serviços recebem repositórios, notificador, relógio e hasher. Por isso os testes não tocam em arquivos reais nem enviam e-mails, e "o tempo" pode ser avançado.
- **Erros de domínio tipados** (`ErroValidacao`, `ErroPermissao`, `ErroRegraNegocio`…): a CLI mostra a mensagem, e a API vai traduzir cada tipo para um status HTTP.
- **Gravação atômica:** cada arquivo JSON é escrito num temporário e trocado de uma vez, então uma falha nunca corrompe os dados.
- **Seletivas nunca são apagadas**, só canceladas: o histórico se mantém e os IDs nunca se repetem.

### Regras de negócio

| Regra | |
|---|---|
| Só técnicos com esporte marcado criam seletivas, sempre com data futura | ✅ |
| Atleta só vê e só se inscreve em seletivas futuras e abertas do seu esporte e modalidade (ou mistas) | ✅ |
| Sem inscrição duplicada nem acima do limite de vagas | ✅ |
| Só o técnico dono cancela a seletiva, e todos os inscritos são avisados | ✅ |
| E-mails não diferenciam maiúsculas/minúsculas (cadastro e login) | ✅ |
| Login com mensagem genérica e tempo constante (não revela quais e-mails existem) | ✅ |
| Trocar a senha ou excluir a conta exige a senha atual | ✅ |
| Excluir a conta desfaz as inscrições (atleta) ou cancela as seletivas futuras (técnico) | ✅ |

---

## 🗺️ Roadmap

| Fase | Conteúdo | Status |
|---|---|---|
| **0 — Base** | Segurança (hash, `.env`), correções, arquitetura em camadas, testes, lint | ✅ |
| **1 — API** | FastAPI, PostgreSQL + SQLAlchemy + Alembic, autenticação JWT, permissões por papel | ⏳ |
| **2 — Funcionalidades** | Seletiva completa (local, prazo, requisitos), avaliação e resultado, lista de espera, perfil de atleta, admin da coordenação, confirmação de e-mail | ⏳ |
| **3 — Frontend** | React + TypeScript + Tailwind: landing page, painéis de atleta e de técnico | ⏳ |
| **4 — Vitrine** | Docker Compose, CI no GitHub Actions, deploy e demo pública | ⏳ |

---

## 📅 Histórico de versões

- **v2.1 (Fase 0):** reestruturação em camadas; senhas com bcrypt; credenciais via `.env`; datas reais; modalidade na seletiva; correção do envio de e-mail para vários destinatários; e-mails sem diferenciar maiúsculas; exclusão de conta sem dados órfãos; 82 testes automatizados.
- **v2.0:** criação, inscrição e cancelamento de seletivas; notificações por e-mail via SMTP.
- **v1.0:** cadastro de usuários, escolha de esporte e modalidade, persistência em JSON.

---

## 📄 Licença

MIT
