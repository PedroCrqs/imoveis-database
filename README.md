# imoveis-database

**Sistema de Registro (*System of Record*), Espinha Dorsal PostgreSQL 16 e Orquestrador do Ciclo de Vida Imobiliário do Ecossistema Majesto.**

[🇧🇷 Português](#-português) | [🇺🇸 English](#-english)

---

## 🇧🇷 Português

### Visão Geral

O **imoveis-database** é o núcleo transacional e a fonte única de verdade (*Single Source of Truth*) do ecossistema imobiliário **Majesto**, operando sobre a carteira própria de imóveis no Rio de Janeiro.

Projetado para resolver a fragmentação típica de corretoras — onde fichas de imóveis, fotos em nuvem, descrições comerciais e históricos de preço costumam viver dispersos em planilhas e pastas manuais —, o sistema unifica persistência relacional em **PostgreSQL 16**, auditoria automática em banco via **PL/pgSQL**, gestão padronizada de mídias entre disco local e **Google Drive**, e uma interface de terminal interativa (**Rich TUI**) para operação administrativa.

Além de manter o inventário próprio (`public.imoveis`), o repositório detém o schema canônico e a malha de containers que alimentam diretamente os demais sistemas do ecossistema.

---

### Papel no Ecossistema Majesto

Todos os serviços satélites da plataforma convergem para o banco PostgreSQL mantido pelo `imoveis-database`, garantindo consistência imediata entre operação interna, divulgação ativa, vitrine de parcerias e inteligência de mercado.

```mermaid
flowchart LR
    CLI["imoveis-database CLI (Python + Rich TUI)"] -->|"CRUD + Transações"| PG[("PostgreSQL 16 (imoveis)")]
    CLI -->|"Sincronização Incremental + rclone link"| GD["Google Drive (Opções Diretas & Arquivo)"]
    PG -->|"Imoveis + Dispatched_Today + Dispatch_Cycle"| WPP["wpp-scheduler (3 instâncias WhatsApp)"]
    PG -->|"Leitura public.imoveis + raw_messages + opportunities"| SENT["sentinel_bot (NLP + Neo4j + RabbitMQ)"]
    PG -->|"Leitura live imoveis / bairros / condominios"| SITE["site-de-parcerias (Portal B2B)"]
    GD -->|"LinkPublico / Drive API v3"| SITE
```

| Serviço Integrado | Relação com o `imoveis-database` | Estruturas Compartilhadas |
| :--- | :--- | :--- |
| **`wpp-scheduler`** | Disparo automatizado de anúncios em grupos de WhatsApp com 3 contas simultâneas, orquestradas no mesmo `docker-compose.yml`. | Lê `Imoveis` (`Disponível`); lê/escreve `Dispatched_Today` e `Dispatch_Cycle`. |
| **`sentinel_bot`** | Motor orientado a eventos que cruza demandas de grupos de corretores com o inventário próprio e parceiros. | Lê `public.imoveis` (base própria); escreve/consome `raw_messages` e `opportunities`. |
| **`site-de-parcerias`** | Vitrine web pública para corretores parceiros com galerias de fotos sob demanda. | Lê `imoveis`, `bairros` e `condominios`; consome `LinkPublico` para listar imagens via Google Drive API. |

---

### Arquitetura e Fluxo de Dados

O projeto segue uma arquitetura modular em camadas enxutas, separando apresentação, coordenação assíncrona, acesso a dados e integração de arquivos:

```text
imoveis-database/
├── scripts/
│   └── schema.sql               # DDL completo: 10 tabelas, 3 triggers PL/pgSQL e 7 índices
├── src/
│   ├── main.py                  # Loop assíncrono, dispatch table de operações e orquestração de domínio
│   ├── ui.py                    # Camada Rich TUI (painéis, tabelas, cartões, formatação BRL)
│   ├── repository.py            # Data Access Layer parametrizado, whitelists e resolução de caminhos
│   ├── database.py              # Pool de conexões psycopg3 compartilhado e parâmetros de resiliência
│   ├── backup.py                # Sincronização incremental de mídias, rclone link e patch de preços
│   ├── sync_descricoes.py       # Propagação unidirecional de Descrição.txt em 3 destinos
│   ├── add_ref.py               # Injeção idempotente de _Ref: {id}_ com normalização NFC
│   ├── seed.py                  # Carga idempotente de bairros do Rio de Janeiro
│   └── migrate_sqlite_to_pg.py  # Migrador atômico SQLite -> PostgreSQL em ordem topológica de FKs
├── Dockerfile                   # Imagem enxuta python:3.12-slim
└── docker-compose.yml           # Malha PostgreSQL 16 + CLI + 3 workers do wpp-scheduler
```

#### Modelo Relacional (`scripts/schema.sql`)

O banco organiza-se em quatro blocos lógicos:

1. **Inventário Imobiliário Core (6 tabelas):** `Proprietarios`, `Bairros`, `Condominios`, `Imoveis`, `Fotos` (`ON DELETE CASCADE`) e `Auditoria_Imoveis`. Restrições `CHECK` no próprio SGBD governam zonas geográficas, tipologias (`Apartamento`, `Casa`, `Cobertura`, `Studio`, `Garden`, `Loja`), incidência solar (`Manhã`, `Tarde`, `Passante`) e status (`Disponível`, `Vendido`, `Alugado`, `Retirado de Venda`).
2. **Auditoria Transacional em Banco (3 triggers PL/pgSQL):** `log_imovel_insert`, `log_imovel_update_status` e `log_imovel_update_valor` (protegidos por `IS DISTINCT FROM`) registram automaticamente inserções e variações de preço ou status em `Auditoria_Imoveis`.
3. **Coordenação de Distribuição (2 tabelas):** `Dispatched_Today` (chave composta `(ImovelID, Reserved_At)` para deduplicação diária entre instâncias) e `Dispatch_Cycle` (chave composta `(ImovelID, Instance)` para rotação exaustiva por conta).
4. **Inteligência de Mercado (2 tabelas):** `raw_messages` (buffer de ingestão com `ad_hash UNIQUE` e `normalized_data JSONB`) e `opportunities` (fila de matches com `matched_imovel_id FK`, `match_details JSONB` e deduplicação por par comprador/vendedor).

#### Fluxos de Domínio Imobiliário

- **Ciclo de Cadastro e Padronização de Mídia:** A partir de uma pasta de preparação contendo `Descrição.txt` e fotos (com a imagem de capa padronizada no stem `0`), o sistema publica o imóvel na pasta parceira `Opções Diretas`, persiste o registro em `Imoveis` e `Fotos`, arquiva a cópia local em `data/imoveis/imovel_{id}`, injeta de forma idempotente o marcador `_Ref: {id}_` na 3ª linha da descrição (disco local, Drive e banco), sincroniza o arquivo remoto e gera o `LinkPublico` via `rclone link` com retentativas e backoff linear.
- **Ciclo de Vida Reversível de Disponibilidade:** Quando um imóvel sai de `Disponível` (por venda, locação ou retirada), o sistema preenche `DataVenda` quando aplicável, grava o nome original da pasta parceira em um arquivo oculto `.drive_folder_name.txt` no arquivo local, remove a pasta de `Opções Diretas` e limpa `LinkPublico`. Se o imóvel voltar a ficar disponível, a pasta pública é reconstruída integralmente a partir do arquivo local (filtrando metadados ocultos) e um novo `LinkPublico` é gerado automaticamente via `rclone link`.
- **Atualização Sincronizada de Preços e Descrições:** Alterações de valor de venda, condomínio ou IPTU atualizam as colunas numéricas (`NUMERIC(15,2)`) e aplicam patches via regex na `Descrição.txt` formatada para WhatsApp (padrão monetário `pt-BR`) tanto localmente quanto no Drive. Em sentido complementar, `sync_descricoes.py` trata a `Descrição.txt` em `Opções Diretas` como fonte editorial única e propaga edições em ordem estrita: arquivo do Drive → pasta local → coluna `Imoveis.Descricao` no PostgreSQL.
- **Cobertura Geográfica:** Seed idempotente cobrindo 27 bairros do Rio de Janeiro (18 na Zona Sul, 7 na Zona Sudoeste, além de Tijuca na Zona Norte e Centro na Zona Central) distribuídos nas 5 zonas validadas pelo schema.

---

### Stack Tecnológica

| Camada | Tecnologia | Versão / Detalhe | Papel no Projeto |
| :--- | :--- | :--- | :--- |
| **Linguagem & Runtime** | Python | `3.12-slim` (container) / `3.13` (host) | Lógica de negócio, orquestração assíncrona (`asyncio.to_thread`) e scripts operacionais. |
| **Banco de Dados** | PostgreSQL | `16-alpine` + PL/pgSQL + `JSONB` | Persistência relacional compartilhada, integridade referencial e auditoria por triggers. |
| **Driver & Pool** | `psycopg[binary]` & `psycopg_pool` | `3.2.3` | Driver nativo v3 com `dict_row` e `ConnectionPool` sem dependência de compilação C no container. |
| **Interface Terminal** | `rich` | `15.0.0` | TUI estruturada com painéis, tabelas, cartões de detalhamento e indicadores de progresso. |
| **Armazenamento Cloud** | `rclone` + Google Drive | Mount FUSE + `rclone link` | Sincronização de galerias de fotos e geração de links públicos para parceiros. |
| **Conteinerização** | Docker & Docker Compose | Rede bridge `imoveis-net` | Isolamento do PostgreSQL, persistência em volume `pgdata` e orquestração com `wpp-scheduler`. |

---

### Setup Local (Host)

O projeto fixa a versão **Python 3.13** via [`.python-version`](.python-version) para isolar o ambiente local de atualizações do Python do sistema (ex.: `3.14` no Arch Linux) e evitar erros de *externally-managed-environment* (PEP 668):

```bash
uv venv --python 3.13
source .venv/bin/activate
uv pip install -r requirements.txt
```

> **Nota:** Utilize `uv pip install` dentro do `.venv` criado pelo `uv`, pois o ambiente minimalista não inclui o `pip` padrão por omissão.

---

### Ambiente de Produção e Operação

Em produção, a base roda em uma VPS Linux (**Debian 13**), projetada com foco em isolamento de rede, resiliência de conexões e baixo overhead:

- **Topologia de Containers:** O serviço `db` (`postgres:16-alpine`) opera com política `restart: unless-stopped`, volume persistente `pgdata` e exposição restrita estritamente ao loopback (`127.0.0.1:5432`), sem exposição à internet. Um healthcheck periódico via `pg_isready` (intervalo de 5s) condiciona a subida dos serviços dependentes. Todos os containers de aplicação rodam como usuário não-root (`1000:1000`), e os containers do `wpp-scheduler` na mesma malha recebem `shm_size: 2gb` para estabilidade do Chromium.
- **Resiliência de Rede e Pool (`src/database.py`):** O `ConnectionPool` (`min_size=1`, `max_size=5`, `timeout=15s`) é configurado com `connect_timeout=10`, **TCP keepalives** (`idle=30s`, `interval=10s`, `count=3`) e `statement_timeout=15000ms`. Essa combinação impede travamentos silenciosos em conexões *half-open* sobre túneis SSH ou oscilações de rede entre a estação administrativa e a VPS.
- **I/O Não-Bloqueante:** A interface CLI opera sob demanda (não como daemon) e delega operações bloqueantes — sincronização de pastas de fotos, subprocessos `rclone link` (timeout de 30s com até 5 tentativas em backoff linear) e sincronização de descrições — para *worker threads* via `asyncio.to_thread`, mantendo feedback visual contínuo no terminal.
- **Integração FUSE com Google Drive:** A sincronização de mídia apoia-se em mount FUSE do `rclone` no host. Por restrições de isolamento do FUSE em nível de usuário (sem `allow_other`), a integração de arquivos opera no contexto do host enquanto o banco permanece encapsulado no Docker.

---

### Decisões de Engenharia e Trade-offs

1. **Migração de SQLite + Cópia no Drive para PostgreSQL 16:** O desenho inicial sincronizava um arquivo `.db` inteiro via Google Drive. Com a entrada de múltiplos consumidores concorrentes (CLI, portal web, 3 contas de disparo WhatsApp e motor de inteligência), o modelo de arquivo único tornou-se vulnerável a *race conditions* e travamentos. O PostgreSQL eliminou conflitos de escrita e habilitou transações ACID nativas para todo o ecossistema.
2. **Auditoria no SGBD via Triggers PL/pgSQL:** Centralizar o log de `Auditoria_Imoveis` no banco garante rastreabilidade mesmo quando alterações ocorrem fora da CLI. Na migração histórica (`migrate_sqlite_to_pg.py`), os triggers são temporariamente desabilitados dentro de uma única transação atômica (`DISABLE TRIGGER ALL`), preservando o histórico original e realinhando as sequências `SERIAL` via `setval`.
3. **Sincronização Incremental por Metadados (`stat`) em vez de MD5:** A comparação inicial por hash MD5 completo de cada imagem foi substituída por verificação de `st_size` e `st_mtime`, reduzindo drasticamente CPU e I/O sobre mais de 140 diretórios de fotos.
4. **Escrita *Filesystem-First, DB-Last* com Isolamento de Falhas:** No `sync_descricoes.py`, as atualizações gravam primeiro nos arquivos (Drive e cópia local, com caminho completo do arquivo para falhar explicitamente se o diretório inexistir) e atualizam o banco por último, isolando falhas por imóvel sem abortar o lote.
5. **Normalização Unicode NFC:** O injetor de referências (`add_ref.py`) normaliza nomes de arquivos com `unicodedata.normalize("NFC")` para evitar divergências de acentuação (`Descrição.txt`) entre sistemas de arquivos e mounts FUSE.
6. **Pegada Minimalista sem ORM:** Com apenas 4 dependências diretas, o repositório evita abstrações pesadas, mantendo SQL explícito, parametrizado e fácil de auditar.
7. **Trade-offs Conhecidos e Dívida Técnica Mapeada:** `Fotos.Principal` mantém tipo `SMALLINT` (`0`/`1`) herdado da era SQLite para compatibilidade; o enriquecimento de listagens na CLI ainda resolve nomes de bairro/condomínio por consultas individuais (candidato a `JOIN` único); e o fluxo de ingestão de novas pastas permanece acoplado a um caminho de staging no host local.

---

### Estratégia de Testes e Integridade

O repositório atualmente **não possui uma suíte de testes unitários automatizados versionada**; a confiabilidade operacional apoia-se em controles estruturais e salvaguardas de execução em múltiplas camadas:

- **Invariantes Estritas no Banco de Dados:** Restrições `CHECK`, chaves estrangeiras e chaves únicas (`Fotos.CaminhoArquivo`, `raw_messages.ad_hash`, `opportunities(buyer_message_id, seller_message_id)`) impedem estados inválidos independentemente da camada cliente.
- **Proteção na Camada de Aplicação:** Atualizações dinâmicas em `Imoveis` passam por uma whitelist fechada de colunas (`IMOVEIS_UPDATABLE`) e validação prévia de domínios (`VALID_STATUS`), bloqueando SQL injection e transições inválidas.
- **Pré-visualização *Dry-Run* Obrigatória:** A sincronização de descrições (`sync_descricoes.py`) calcula e exibe o diff completo em modo somente leitura antes de qualquer confirmação de escrita.
- **Idempotência Operacional:** Scripts de manutenção (`seed.py`, `add_ref.py`) são idempotentes e seguros para reexecução.
- **Validação de Contrato Indireta:** O serviço consumidor `sentinel_bot` mantém testes automatizados de contrato (`test_opportunities_contract.py` e `test_inventory_adapter.py`) que validam continuamente a compatibilidade com o schema definido aqui.

---

### Fases de Evolução

| Fase | Versões | Marco Técnico |
| :--- | :--- | :--- |
| **Fase 1 — Núcleo Relacional SQLite** | `v1.0.0` – `v1.2.0` | Modelagem inicial em SQLite, padronização `imovel_{id}`, triggers de auditoria, whitelist de campos e seed de bairros. |
| **Fase 2 — Ciclo de Vida Drive & Bots** | `v1.3.0` – `v1.6.0` | Integração bidirecional com Google Drive (`Opções Diretas`), arquivamento reversível, patch regex de preços, injeção de `_Ref: {id}_`, otimização `stat` e tabelas de coordenação do `wpp-scheduler`. |
| **Fase 3 — PostgreSQL 16 & Ecossistema** | `v2.0.0` – `v2.2.0` | Reescrita para PostgreSQL 16 + `psycopg3`, migrador atômico SQLite→PG, stack Docker Compose unificada, tabelas `raw_messages`/`opportunities` para o `sentinel_bot` e `sync_descricoes.py`. |
| **Fase 4 — Hardening, Expansão RJ & TUI** | `v2.3.0` – `v2.7.0` | Expansão para toda a Zona Sul, Tijuca e Centro (`Zona Central`), novas tipologias (`Garden`, `Loja`), pool com TCP keepalive/`statement_timeout`, redesign completo em Rich TUI e geração automática de `LinkPublico` via `rclone link`. |

---

### Licença

Copyright (c) 2024-2026 Pedro Cerqueira ([PedroCrqs](https://github.com/PedroCrqs)). Todos os direitos reservados (*All Rights Reserved*).

Este repositório é público exclusivamente para fins de portfólio e avaliação técnica. Nenhuma licença é concedida para copiar, modificar, redistribuir ou utilizar este software sem autorização prévia por escrito. Consulte o arquivo [LICENSE](LICENSE) para mais detalhes.

---

## 🇺🇸 English

### Overview

**imoveis-database** is the transactional core and Single Source of Truth for the **Majesto** real estate ecosystem in Rio de Janeiro.

Built to eliminate the operational fragmentation common in real estate brokerages—where property records, cloud photo galleries, commercial descriptions, and price histories drift across manual spreadsheets and folders—the system unifies **PostgreSQL 16** relational storage, database-level **PL/pgSQL** auditing, standardized local/Google Drive media lifecycle management, and an interactive terminal interface (**Rich TUI**).

Beyond managing proprietary inventory (`public.imoveis`), this repository owns the canonical database schema and Docker Compose network consumed by the rest of the Majesto platform.

---

### Role in the Majesto Ecosystem

All sibling platform services converge on the PostgreSQL database maintained by `imoveis-database`, ensuring immediate consistency across internal administration, outbound WhatsApp distribution, the B2B partner portal, and real-time market intelligence.

```mermaid
flowchart LR
    CLI["imoveis-database CLI (Python + Rich TUI)"] -->|"CRUD + Transactions"| PG[("PostgreSQL 16 (imoveis)")]
    CLI -->|"Incremental Sync + rclone link"| GD["Google Drive (Opções Diretas & Archive)"]
    PG -->|"Imoveis + Dispatched_Today + Dispatch_Cycle"| WPP["wpp-scheduler (3 WhatsApp Workers)"]
    PG -->|"Read public.imoveis + raw_messages + opportunities"| SENT["sentinel_bot (NLP + Neo4j + RabbitMQ)"]
    PG -->|"Live Read imoveis / bairros / condominios"| SITE["site-de-parcerias (B2B Portal)"]
    GD -->|"LinkPublico / Drive API v3"| SITE
```

| Integrated Service | Relationship to `imoveis-database` | Shared Data Structures |
| :--- | :--- | :--- |
| **`wpp-scheduler`** | Multi-account automated WhatsApp listing broadcaster (3 workers orchestrated in the same `docker-compose.yml`). | Reads `Imoveis` (`Disponível`); reads/writes `Dispatched_Today` and `Dispatch_Cycle`. |
| **`sentinel_bot`** | Event-driven market intelligence engine matching broker group demands against own inventory and third-party offers. | Reads `public.imoveis` (own inventory ground truth); reads/writes `raw_messages` and `opportunities`. |
| **`site-de-parcerias`** | Public B2B partner showcase web portal with on-demand property galleries. | Reads `imoveis`, `bairros`, and `condominios`; uses `LinkPublico` to resolve images via Google Drive API. |

---

### Architecture & Data Flow

The codebase is organized into lean, decoupled layers separating TUI presentation, async orchestration, parameterized data access, and file/cloud synchronization:

```text
imoveis-database/
├── scripts/
│   └── schema.sql               # Canonical DDL: 10 tables, 3 PL/pgSQL triggers, 7 indexes
├── src/
│   ├── main.py                  # Async event loop, handler dispatch table, domain orchestration
│   ├── ui.py                    # Rich TUI layer (panels, tables, cards, BRL formatting)
│   ├── repository.py            # Parameterized Data Access Layer, whitelists, path resolvers
│   ├── database.py              # Shared psycopg3 ConnectionPool & network resilience settings
│   ├── backup.py                # Stat-based media sync, rclone link generator, regex price updater
│   ├── sync_descricoes.py       # 3-destination unidirectional Descrição.txt propagator
│   ├── add_ref.py               # Idempotent _Ref: {id}_ injector with Unicode NFC normalization
│   ├── seed.py                  # Idempotent Rio de Janeiro neighborhood seeder
│   └── migrate_sqlite_to_pg.py  # Atomic FK-ordered SQLite -> PostgreSQL migrator
├── Dockerfile                   # Minimal python:3.12-slim image
└── docker-compose.yml           # PostgreSQL 16 + CLI + 3 wpp-scheduler containers
```

#### Relational Schema (`scripts/schema.sql`)

The schema spans four logical domains:

1. **Core Real Estate Inventory (6 tables):** `Proprietarios`, `Bairros`, `Condominios`, `Imoveis`, `Fotos` (`ON DELETE CASCADE`), and `Auditoria_Imoveis`. Database-level `CHECK` constraints enforce geographic zones, typologies (`Apartamento`, `Casa`, `Cobertura`, `Studio`, `Garden`, `Loja`), sun orientation (`Manhã`, `Tarde`, `Passante`), and listing statuses (`Disponível`, `Vendido`, `Alugado`, `Retirado de Venda`).
2. **Database-Level Auditing (3 PL/pgSQL triggers):** `log_imovel_insert`, `log_imovel_update_status`, and `log_imovel_update_valor` (guarded by `IS DISTINCT FROM`) automatically log inserts and price/status mutations to `Auditoria_Imoveis`.
3. **Outbound Distribution Coordination (2 tables):** `Dispatched_Today` (composite PK `(ImovelID, Reserved_At)` for cross-instance daily deduplication) and `Dispatch_Cycle` (composite PK `(ImovelID, Instance)` for exhaustive per-account rotation).
4. **Market Intelligence Pipeline (2 tables):** `raw_messages` (ingestion buffer with `ad_hash UNIQUE` and `normalized_data JSONB`) and `opportunities` (match queue with `matched_imovel_id FK`, `match_details JSONB`, and buyer/seller pair deduplication).

#### Real Estate Domain Workflows

- **Property Onboarding & Media Standardization:** Starting from a staging folder containing `Descrição.txt` and images (with stem `0` designated as cover photo), the system publishes the listing to the partner-facing `Opções Diretas` Drive directory, persists `Imoveis` and `Fotos`, stores a standardized local copy under `data/imoveis/imovel_{id}`, idempotently injects `_Ref: {id}_` on line 3 of `Descrição.txt` (local, Drive, and database), uploads the archive, and generates `LinkPublico` via `rclone link` with linear backoff retries.
- **Reversible Availability Lifecycle:** When a listing transitions out of `Disponível` (sold, rented, or withdrawn), `DataVenda` is populated when appropriate, the original partner folder name is recorded in a hidden `.drive_folder_name.txt` inside the local archive, the folder is removed from `Opções Diretas`, and `LinkPublico` is cleared. Re-activating the property restores the partner directory cleanly from the local archive (filtering out hidden dotfiles) and automatically regenerates `LinkPublico` via `rclone link`.
- **Synchronized Pricing & Description Propagation:** Sale price, HOA (`Condomínio`), and property tax (`IPTU`) updates persist to `NUMERIC(15,2)` columns and regex-patch WhatsApp-formatted `Descrição.txt` files across local and Drive storage. Complementarily, `sync_descricoes.py` treats `Opções Diretas/Descrição.txt` as the editorial source of truth and propagates edits in strict order: Drive archive → local folder → PostgreSQL `Imoveis.Descricao`.
- **Geographic Coverage:** Idempotent seed covering 27 Rio de Janeiro neighborhoods (18 in Zona Sul, 7 in Zona Sudoeste, plus Tijuca in Zona Norte and Centro in Zona Central) across 5 schema-enforced zones.

---

### Tech Stack

| Layer | Technology | Version / Detail | Role |
| :--- | :--- | :--- | :--- |
| **Language & Runtime** | Python | `3.12-slim` (container) / `3.13` (host) | Business logic, async I/O offloading (`asyncio.to_thread`), operational tooling. |
| **Database** | PostgreSQL | `16-alpine` + PL/pgSQL + `JSONB` | Shared relational store, referential integrity, trigger-based auditing. |
| **Driver & Pool** | `psycopg[binary]` & `psycopg_pool` | `3.2.3` | Native v3 driver with `dict_row` and `ConnectionPool` without container C build toolchains. |
| **Terminal UI** | `rich` | `15.0.0` | Structured TUI panels, tables, detail cards, and live progress indicators. |
| **Cloud Storage** | `rclone` + Google Drive | FUSE mount + `rclone link` | Photo gallery synchronization and automated partner share URL generation. |
| **Containerization** | Docker & Docker Compose | `imoveis-net` bridge network | PostgreSQL isolation, persistent `pgdata` volume, and `wpp-scheduler` co-orchestration. |

---

### Local Setup (Host)

The repository pins **Python 3.13** via [`.python-version`](.python-version) to isolate the local environment from host Python upgrades (e.g., `3.14` on Arch Linux) and avoid *externally-managed-environment* (PEP 668) errors:

```bash
uv venv --python 3.13
source .venv/bin/activate
uv pip install -r requirements.txt
```

> **Note:** Use `uv pip install` inside the `uv`-managed `.venv`, as `uv venv` creates a minimal virtual environment without bundling `pip` by default.

---

### Production Environment & Operational Design

In production, the database backbone runs on a **Debian 13** Linux VPS engineered for network isolation, connection resilience, and minimal operational footprint:

- **Container Topology:** The `db` service (`postgres:16-alpine`) runs with `restart: unless-stopped`, a persistent `pgdata` Docker volume, and strict loopback binding (`127.0.0.1:5432`) with zero public port exposure. Periodic `pg_isready` healthchecks (5s interval) gate dependent service startup. Application containers run as non-root (`1000:1000`), and co-hosted `wpp-scheduler` workers receive `shm_size: 2gb` for Chromium stability.
- **Connection Pooling & Network Hardening (`src/database.py`):** The shared `ConnectionPool` (`min_size=1`, `max_size=5`, `timeout=15s`) enforces `connect_timeout=10`, **TCP keepalives** (`idle=30s`, `interval=10s`, `count=3`), and PostgreSQL `statement_timeout=15000ms`—preventing indefinite hangs over half-open SSH tunnels or transient network drops.
- **Non-Blocking I/O:** The CLI runs on demand (rather than as a daemon) and offloads blocking filesystem syncs, `rclone link` subprocesses (30s timeout, up to 5 attempts with linear backoff), and description batch syncs to worker threads via `asyncio.to_thread`.
- **Google Drive FUSE Boundary:** Media sync relies on a host-level `rclone` FUSE mount. Because user-space FUSE mounts without `allow_other` restrict root Docker daemon bind mounts, file-sync workflows execute in the host context while PostgreSQL remains encapsulated in Docker.

---

### Engineering Choices & Trade-offs

1. **SQLite + Drive File Copy → Shared PostgreSQL 16:** The original design synced a single `.db` file through Google Drive. Once concurrent consumers joined (CLI, web portal, 3 WhatsApp schedulers, Sentinel Bot), file-copy sync risked locking and stale overwrites. Migrating to PostgreSQL eliminated sync races and unlocked native ACID coordination across the ecosystem.
2. **Database-Level Auditing via PL/pgSQL Triggers:** Embedding audit rules in PostgreSQL triggers guarantees full traceability regardless of which service mutates `Imoveis`. During historical migration (`migrate_sqlite_to_pg.py`), triggers are disabled inside a single atomic transaction (`DISABLE TRIGGER ALL`), preserving historical audit rows verbatim before re-enabling triggers and realigning `SERIAL` sequences via `setval`.
3. **Stat-Based Incremental Sync vs. MD5 Hashing:** Replacing full-file MD5 checksums with `st_size` and `st_mtime` comparisons significantly reduced CPU and I/O across 140+ property image directories.
4. **Filesystem-First, DB-Last Write Ordering:** `sync_descricoes.py` writes to Drive and local files first (using full target file paths so missing directories fail loudly) and updates PostgreSQL last, isolating per-property errors without aborting the batch.
5. **Unicode NFC Normalization:** `add_ref.py` normalizes filenames via `unicodedata.normalize("NFC")` to prevent NFD/NFC diacritic mismatches (`Descrição.txt`) across filesystems and FUSE mounts.
6. **Minimal 4-Package Footprint (No ORM):** Keeping runtime dependencies to four libraries avoids ORM abstraction leaks and keeps SQL queries explicit, parameterized, and easy to inspect.
7. **Transparent Trade-offs & Known Debt:** `Fotos.Principal` remains `SMALLINT` (`0`/`1`) from SQLite origins; CLI listing enrichment still queries neighborhood/condominium names per row (a clear candidate for a single `JOIN`); and new-property ingestion currently reads from a host staging directory.

---

### Testing & Integrity Strategy

This repository does **not currently contain a committed automated test suite**. Operational safety is instead enforced through layered defensive mechanisms:

- **Database-Enforced Invariants:** `CHECK` constraints, foreign keys, and `UNIQUE` indexes (`Fotos.CaminhoArquivo`, `raw_messages.ad_hash`, `opportunities(buyer_message_id, seller_message_id)`) reject malformed states regardless of the calling client.
- **Application-Layer Guards:** Dynamic updates to `Imoveis` are gated by an explicit column whitelist (`IMOVEIS_UPDATABLE`) and domain validation (`VALID_STATUS`), mitigating SQL injection and invalid transitions.
- **Dry-Run-First Batch Mutations:** Description synchronization (`sync_descricoes.py`) computes and displays a full read-only diff table before requesting confirmation to write.
- **Operational Idempotency:** Maintenance utilities (`seed.py`, `add_ref.py`) are safely re-entrant.
- **Downstream Contract Verification:** The consumer repository `sentinel_bot` maintains automated contract tests (`test_opportunities_contract.py`, `test_inventory_adapter.py`) that continuously validate compatibility against this repository's schema.

---

### Project Evolution & Phases

| Phase | Versions | Technical Milestone |
| :--- | :--- | :--- |
| **Phase 1 — Relational SQLite Core** | `v1.0.0` – `v1.2.0` | Initial SQLite schema, `imovel_{id}` standardization, audit triggers, column whitelists, and neighborhood seeding. |
| **Phase 2 — Drive Lifecycle & Bot Integration** | `v1.3.0` – `v1.6.0` | Bidirectional Google Drive sync (`Opções Diretas`), reversible archiving, regex price patching, `_Ref: {id}_` injection, `stat`-based photo sync, and `wpp-scheduler` tables. |
| **Phase 3 — PostgreSQL 16 & Ecosystem Backbone** | `v2.0.0` – `v2.2.0` | Full rewrite to PostgreSQL 16 + `psycopg3`, atomic SQLite→PG migrator, unified Docker Compose stack, `sentinel_bot` tables (`raw_messages`/`opportunities`), and `sync_descricoes.py`. |
| **Phase 4 — Hardening, Rio Expansion & Rich TUI** | `v2.3.0` – `v2.7.0` | Full Zona Sul, Tijuca, and Centro (`Zona Central`) expansion, `Garden`/`Loja` typologies, TCP keepalive/`statement_timeout` hardening, Rich TUI overhaul, and automated `LinkPublico` via `rclone link`. |

---

### License

Copyright (c) 2024-2026 Pedro Cerqueira ([PedroCrqs](https://github.com/PedroCrqs)). All Rights Reserved.

This repository is publicly visible solely for portfolio and technical evaluation purposes. No license is granted to copy, modify, redistribute, or use this software without prior written permission. See [LICENSE](LICENSE) for details.
