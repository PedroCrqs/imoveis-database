# Changelog

---

## 🇧🇷 Português

Todas as mudanças relevantes deste projeto serão documentadas aqui.  
Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/).

---

### [2.8.4] — 2026-12-21

#### Corrigido

- **Ciclo de vida de `LinkPublico` ao atualizar status do imóvel (`src/main.py`)**:
  - Ao alterar o status para fora de `"Disponível"` (`Vendido`, `Alugado`, `Retirado de Venda`), `handle_update_status` agora limpa a coluna `LinkPublico` (`""`) em conjunto com a remoção da pasta em `"Opções Diretas"`.
  - Ao restaurar o imóvel para `"Disponível"`, a pasta é recriada em `"Opções Diretas"` e o `LinkPublico` é gerado automaticamente via `rclone link` (com fallback manual) por meio do helper compartilhado `_assign_public_link`, reutilizado também em `handle_add_property`.
- **Testes automatizados (`tests/test_status_public_link.py`)**:
  - Adicionada suíte unitária cobrindo limpeza de `LinkPublico` na retirada, regeneração automática na restauração para `"Disponível"` e fallback manual em `_assign_public_link`.

---

### [2.8.3] — 2026-12-21

#### Adicionado

- **Padronização de runtime local com `uv` e Python 3.13 (`.python-version` e `README.md`)**:
  - Adicionado `.python-version` fixando `3.13` na raiz do repositório para isolar o `.venv` de atualizações globais do Python no host.
  - Documentado o fluxo de setup local com `uv venv --python 3.13` e `uv pip install -r requirements.txt` nas seções PT/EN do `README.md`.

---

### [2.8.2] — 2026-12-21

#### Alterado

- **Limites de memória e encerramento gracioso das instâncias `wpp-account*` (`docker-compose.yml`)**:
  - Definidos `mem_reservation: 768m` (*soft limit*), `mem_limit: 1536m` (`1.5 GiB` como teto de segurança), `shm_size: '512m'` (reduzido de `'2gb'`) e `stop_grace_period: 30s` para `wpp-account1`, `wpp-account2` e `wpp-account3`, evitando consumo descontrolado de RAM/Swap pelos *renderers* do Chromium sem interromper flush de sessão no `SIGTERM`.

---

### [2.8.1] — 2026-12-15

#### Corrigido

- **Composição de endereço para casas de condomínio (`src/main.py`)**:
  - Atualizadas `_resolve_property_location` e `_build_condo_address` (além da chamada em `handle_add_property`) para considerar a `tipologia` do imóvel no preenchimento automático de endereço de condomínio.
  - Quando a tipologia for `"Casa"`, o fluxo não solicita `Bloco` e pede apenas `Número da casa ou endereço interno (Enter para pular)`.
  - Adicionado o helper `_format_house_complement` com `HOUSE_PREFIXES` para prefixar `"Casa "` em números simples (ex.: `15` → `Casa 15`) e preservar intactos endereços internos de rua/quadra/lote (ex.: `Rua das Acácias, 120` ou `Lote 12`).
- **Testes automatizados (`tests/test_condo_address.py`)**:
  - Adicionada suíte de testes unitários cobrindo composição de endereço para apartamentos e casas de condomínio (números simples, alfanuméricos, prefixos explícitos e ruas internas).

---

### [2.8.0] — 2026-12-14

#### Adicionado

- **Preenchimento automático de bairro e endereço base a partir do condomínio no cadastro de imóveis (`src/repository.py` e `src/main.py`)**:
  - Adicionada a função `get_condo` em `src/repository.py` para consultar os dados completos do condomínio (`Nome`, `Endereco` e `BairroID`) a partir do `CondominioID`.
  - Alterada a ordem do fluxo em `handle_add_property` (`src/main.py`) para solicitar o `ID do Condomínio` logo após a tipologia:
    - Quando informado, o `BairroID` é preenchido automaticamente, o resumo do condomínio é exibido e são solicitados apenas `Bloco` e `Apartamento` (opcionais) para compor o endereço completo a partir do endereço base cadastrado (com fallback para endereço manual caso o condomínio não tenha endereço base).
    - Quando deixado em branco, o fluxo solicita normalmente `ID do Bairro` e `Endereço`.
    - Caso o `ID do Condomínio` informado não exista, um `LookupError` é disparado imediatamente antes dos demais campos.

#### Alterado

- **Licenciamento (`LICENSE` e `README.md`)**:
  - Adotada licença proprietária **All Rights Reserved**, restringindo a visibilidade pública a fins de portfólio e avaliação técnica.

---

### [2.7.1] — 2026-12-14

#### Corrigido

- **Resiliência contra erros transientes de FUSE/rclone (`[Errno 5] Input/output error`) na sincronização com o Drive (`src/backup.py` e `src/main.py`)**:
  - Adicionado o helper `_retry_io` com *backoff* linear em `src/backup.py` para retentar automaticamente operações de sistema de arquivos (`mkdir`, `exists`, `stat`, `copy2`) sujeitas a falhas transientes do FUSE/rclone (ex.: `403 rateLimitExceeded` mapeado para `Errno 5`).
  - Adicionado cache de diretórios já criados (`ensured_dirs`) em `sync_folder` para eliminar chamadas redundantes de `mkdir` no mount FUSE por arquivo.
  - Adicionado o parâmetro opcional `subpath` em `sync_photos` e `run_sync` para sincronizar apenas a pasta do imóvel afetado (`imovel_{id}`) no cadastro (`handle_add_property`) e na atualização de valores (`handle_update_prices`), evitando varrer todas as pastas em `imoveis/` a cada operação.
  - Protegido o `run_sync("upload")` no `handle_add_property` contra `OSError` para que uma eventual falha no upload de `imoveis/` não interrompa a geração e gravação automática do `LinkPublico` via `rclone link`.

---

### [2.7.0] — 2026-12-14

#### Adicionado

- **Integração de `sync_descricoes.py` ao Menu Principal (`[14] Sincronizar descrições`)**:
  - Adicionado o handler `handle_sync_descriptions` em `src/main.py` com prévia segura (*dry-run*), tabela/resumo visual via `render_sync_report` e confirmação interativa (`confirm`) em `src/ui.py` antes de aplicar as alterações.
  - Adicionados os dataclasses `SyncItem` e `SyncReport` em `src/sync_descricoes.py` para retorno estruturado mantendo 100% de compatibilidade com a execução standalone (`--apply`).
  - Atualizado `src/sync_descricoes.py` para copiar `Descrição.txt` (lido de `Opções Diretas` / `CaminhoDrive`) também para a pasta local `data/imoveis/imovel_{id}/`, garantindo sincronização imediata entre Drive (`imoveis`), pasta local e coluna `Imoveis.Descricao` no PostgreSQL.
- **Geração automática de `LinkPublico` no cadastro de imóveis (`src/backup.py` e `src/main.py`)**:
  - Adicionada a função `get_drive_public_link` em `src/backup.py` utilizando `rclone link` (com variável de ambiente configurável `RCLONE_REMOTE`, padrão `majesto-drive`, e retentativas com backoff linear para tolerar latência de flush do VFS/FUSE).
  - Removida a obrigatoriedade de informar o `LinkPublico` antes da cópia da pasta no `handle_add_property`: o link é gerado e salvo automaticamente após a sincronização da pasta em `Opções Diretas`, com fallback interativo para entrada manual caso o `rclone` não consiga obtê-lo.
  - Documentada a variável `RCLONE_REMOTE` em `.env.example` e no `README.md`.

---

### [2.6.0] — 2026-12-14

#### Adicionado

- **Nova interface visual da CLI com `rich` (`src/ui.py` e `src/main.py`)**:
  - Criado o módulo `src/ui.py` com tema customizado, banner inicial, menu principal agrupado em painéis por categoria (`Cadastros`, `Atualizações` e `Consultas`) e seletores indexados com validação de intervalo (`prompt_choice`).
  - Adicionados cartões detalhados em painéis (`render_property_card`, `render_owner_card`), tabelas formatadas para listagens de imóveis (`render_properties_table`), badges coloridos por status (`status_badge`), formatação monetária em Real (`format_brl`) e spinners de progresso durante a sincronização com o Google Drive (`run_sync`).
  - Extraído o helper `_enrich_properties` em `src/main.py` para eliminar duplicação nas consultas por bairro, condomínio e imóveis disponíveis.
  - Adicionada dependência `rich==15.0.0` em `requirements.txt` e atualizada a documentação no `README.md`.

---

### [2.5.0] — 2026-12-14

#### Adicionado

- **Suporte à `Zona Central` e aos bairros `Centro` e `Tijuca`**:
  - Atualizada a constraint `bairros_bairrozona_check` no PostgreSQL em produção e em `scripts/schema.sql` para incluir `'Zona Central'`.
  - Inseridos os bairros `Centro` (`Zona Central`) e `Tijuca` (`Zona Norte`) na tabela `Bairros` em produção e em `src/seed.py`.
  - Atualizadas as constantes `ZONES` e `ZONES_LABEL` em `src/main.py` e a cobertura geográfica no `README.md`.

---

### [2.4.2] — 2026-12-02

#### Corrigido

- **Timeouts e keepalives no pool de conexões PostgreSQL (`src/database.py`)**:
  - Adicionados `timeout=15.0` no `ConnectionPool` e `connect_timeout=10`, `keepalives=1` (`keepalives_idle=30`, `keepalives_interval=10`, `keepalives_count=3`) e `options="-c statement_timeout=15000"` nos argumentos de conexão `psycopg` para evitar que a CLI trave indefinidamente caso o túnel SSH ou a rede fiquem em estado *half-open*.

---

### [2.4.1] — 2026-11-25

#### Corrigido

- **Exclusão de `.venv/` e `.env.save` no `.dockerignore`**:
  - Adicionado `.venv/` (1,3 GB no host remoto) ao `.dockerignore` — anteriormente apenas `venv/` estava listado, fazendo com que o `COPY . .` do `Dockerfile` do `imoveis-cli` enviasse e copiasse todo o virtualenv local para dentro da imagem.
  - Adicionado `.env.save` para evitar envio de backups locais de variáveis de ambiente ao contexto de build Docker.

---

### [2.4.0] — 2026-10-28

#### Alterado

- **Tradução completa da interface CLI e mensagens para Português**:
  - Menu principal, prompts de entrada (`prompt`, `prompt_int`, `prompt_float`, `prompt_optional_float`), mensagens de sucesso (`[OK]`), avisos de erro (`[!]`) e cabeçalhos em `src/main.py` totalmente traduzidos para português.
  - Mensagens de exceções e erros de validação traduzidas para português em `src/repository.py` (`LookupError`, `ValueError`, `FileNotFoundError`, `NotADirectoryError`) e `src/backup.py`.
  - Mensagens de log em `src/seed.py` traduzidas para português.
  - Código-fonte, variáveis, queries e nomes de funções mantidos estritamente em inglês.

---

### [2.3.0] — 2026-10-28

#### Adicionado

- **Suporte completo à Zona Sul do Rio de Janeiro**: inclusão de todos os 18 bairros oficiais da Zona Sul na tabela `Bairros` (`Botafogo`, `Catete`, `Copacabana`, `Cosme Velho`, `Flamengo`, `Gávea`, `Glória`, `Humaitá`, `Ipanema`, `Jardim Botânico`, `Lagoa`, `Laranjeiras`, `Leblon`, `Leme`, `Rocinha`, `São Conrado`, `Urca` e `Vidigal`). Atualização direta aplicada no PostgreSQL em produção no Docker e no script `src/seed.py`.
- **Novas Tipologias de Imóveis (`Garden` e `Loja`)**:
  - Atualização da constraint `imoveis_tipologia_check` no PostgreSQL em produção e no arquivo `scripts/schema.sql` para aceitar `Garden` e `Loja`, mantendo `Apartamento`, `Casa`, `Cobertura` e `Studio`.
  - Atualização das constantes `TIPOLOGIA` e `TIPOLOGIA_LABEL` e do menu interativo em `src/main.py`.
- **Idempotência no `src/seed.py`**: script reformulado para consultar `Bairros` antes de inserir, evitando registros duplicados em execuções repetidas.

#### Alterado

- **Ajuste de volume no `docker-compose.yml`**: documentado e mantido comentado o bind-mount do Google Drive (`/home/pedrocrqs/majesto-drive:...:rshared`) no serviço `imoveis-cli`. Como o rclone é montado como FUSE pelo usuário sem permissão global (`allow_other`), o daemon Docker (executado como root) falhava ao tentar criar/acessar o ponto de montagem, impedindo a subida da stack com `docker compose up -d`. O ajuste foi versionado para garantir estabilidade do compose.
- **Atualização completa do `README.md`**: revisão abrangente da documentação (em português e inglês) refletindo a migração definitiva para PostgreSQL 16 e Docker Compose, detalhamento das 13 opções do menu interativo, convenções de pastas e arquivos, tipologias e bairros atendidos.

---

### [2.2.0] — 2026-10-15

#### Alterado

- **`sync_descricoes.py` agora propaga o `Descrição.txt` para o Drive de armazenamento**: além de atualizar `Imoveis.Descricao` no banco, o script copia o arquivo da pasta de origem (`CaminhoDrive`, "Opções Diretas") para `DRIVE_DIR/imoveis/imovel_{id}/Descrição.txt`, mantendo as duas pastas do Drive em sincronia. A pasta local continua não sendo gravada pelo script — ela deve ser atualizada pelo `sync_photos("download")` ao iniciar a UI
- **Ordem das operações**: arquivo primeiro, banco por último. Se a cópia falhar, o banco não é alterado e a próxima execução refaz o imóvel
- Docstring e texto da flag `--apply` atualizados para refletir que o script agora também grava em arquivo

#### Adicionado

- **Tratamento de erro na escrita** (`--apply`): `FileNotFoundError` (pasta do imóvel ausente em `imoveis`), `OSError` (permissão, disco, rclone) e `psycopg.Error` (banco) são reportados por imóvel e contados em `Erros`, sem interromper o lote. O caminho de destino é o arquivo completo (`.../imovel_{id}/Descrição.txt`), o que impede o `shutil.copy2` de criar silenciosamente um arquivo `imovel_{id}` sem extensão quando a pasta não existe

#### Corrigido

- **`UPDATE` duplicado em `Imoveis.Descricao`**: a v2.1.0 gravava a descrição duas vezes por imóvel (via `update_prices` e via `UPDATE` direto). Mantido apenas o `UPDATE` direto, e a dependência de `update_prices` (que só foi desenhada para preços) foi removida do script
- **Contador `Atualizados` impreciso**: o incremento ocorria antes da escrita, então uma falha contava o imóvel como atualizado e como erro ao mesmo tempo. Agora só conta após o sucesso (no dry-run, conta o que seria atualizado)

#### Conhecido / pendências desta versão

> Itens abaixo **não foram validados em produção** e não devem ser lidos como resolvidos.

- O script foi exercitado com módulos simulados (sucesso, pasta ausente, dry-run e sem alteração), mas a execução real com `--apply` contra o Drive e o Postgres ainda não foi feita
- A atualização da pasta local depende de a UI chamar `sync_photos("download")` ao iniciar; esse ponto não foi conferido no `main.py`
- O critério `unchanged` compara apenas o arquivo de origem com o banco. Se o banco estiver correto mas a cópia em `imoveis` estiver defasada (ex.: banco alterado por outro caminho), o script não repara a cópia

---

### [2.1.1] — 2026-08-28

#### Corrigido

- **`Fotos.Principal` incompatível com Postgres em `add_photos()`**: o insert enviava um `bool` nativo do Python (`photo.stem == "0"`), mas a coluna `Principal` no banco real é `SMALLINT` (herdada da migração do SQLite, que não possui tipo `boolean`) — nunca foi convertida para `boolean` de fato, apesar do `schema.sql` declarar isso desde a v2.0.0. O erro (`column "principal" is of type smallint but expression is of type boolean`) só surgiu no imóvel 102, primeiro cadastro cuja pasta continha um arquivo `0.jpg`/`0.png` (capa = `True`); com `False`, o bug ficava mascarado. Corrigido convertendo o valor para `int` antes do insert (`int(photo.stem == "0")`)
- **`schema.sql` desatualizado em relação ao banco real**: declaração de `Fotos.Principal` corrigida de `BOOLEAN DEFAULT FALSE` para `SMALLINT DEFAULT 0`, refletindo o tipo real da coluna em produção. Sem efeito no banco já existente (`CREATE TABLE IF NOT EXISTS` não altera tabelas criadas) — mudança apenas documental, para impedir a mesma confusão de diagnóstico no futuro

---

### [2.1.0] — 2026-08-24

#### Adicionado

- **`sync_descricoes.py`**: novo script (`scripts/`) que sincroniza a coluna `Descricao` dos imóveis com status `Disponível` a partir do arquivo `Descrição.txt` de cada imóvel. Fonte única de verdade: `Imoveis.CaminhoDrive` (pasta sincronizada via rclone) — a pasta local não é usada de propósito. Roda em modo dry-run por padrão; usa `--apply` para persistir as alterações no banco

#### Corrigido

- **Carregamento de variáveis de ambiente em `database.py`**: `DATABASE_URL` era lido diretamente de `os.environ`, sem chamada a `load_dotenv()`. Como o `.env` nunca era carregado, a conexão sempre caía no valor padrão hardcoded (`postgres:postgres@localhost`), causando falha de autenticação (`password authentication failed for user "postgres"`) mesmo com credenciais corretas no `.env`. Corrigido com `load_dotenv(BASE_DIR / ".env")`, usando caminho absoluto para não depender do diretório de onde o script é executado
- **`CaminhoDrive` duplicado entre imóveis diferentes**: identificado, durante a primeira execução do `sync_descricoes.py`, que os imóveis 74 e 95 apontavam para a mesma pasta no Drive (`.../Prédio Baixo - Gleba B - Rua Demosthenes Madureira de Pinho`), fazendo o imóvel 95 receber a descrição do imóvel 74. Corrigido o valor de `CaminhoDrive` do imóvel 95 no banco para apontar para a pasta correta (`...de Pinho C`)

---

### [2.0.0] — 2026-08-24

#### Adicionado

- **Migração completa de SQLite para PostgreSQL**: `database.py` reescrito com `psycopg` (v3) e `psycopg_pool.ConnectionPool` compartilhado por todo o processo. `repository.py` totalmente adaptado — placeholders `?` → `%s`, `cursor.lastrowid` → `RETURNING`, `row_factory=dict_row` para acesso estruturado por chaves
- **`schema.sql` traduzido para PL/pgSQL**: `AUTOINCREMENT` → `SERIAL`; triggers convertidas para `FUNCTION` + `TRIGGER` (`log_imovel_insert`, `log_imovel_update_status`, `log_imovel_update_valor`)
- **Trigger e índices recuperados**: `log_imovel_update_valor` (perdida em traduções anteriores) restaurada, junto com `idx_auditoria_imovel`, `idx_dispatched_date`, `idx_cycle_instance`
- **`migrate_sqlite_to_pg.py`**: script de migração respeitando a ordem de Chaves Estrangeiras (`Proprietarios → Bairros → Condominios → Imoveis → Fotos → Auditoria_Imoveis → Dispatched_Today → Dispatch_Cycle`), com triggers de auditoria desativadas durante a cópia (`ALTER TABLE ... DISABLE/ENABLE TRIGGER ALL`), transação única com rollback integral em caso de falha, e realinhamento de sequences ao final
- **Dockerização**: `Dockerfile` (`python:3.12-slim` + `psycopg[binary]`) e `docker-compose.yml` orquestrando Postgres 16 (`db`), a CLI (`imoveis-cli`) e as 3 instâncias do robô de disparo (`wpp-account1/2/3`) — todos os serviços rodando como usuário não-root (`user: "1000:1000"`); `shm_size: 2gb` adicionado aos bots para evitar crashes do Chromium/Puppeteer por `/dev/shm` insuficiente
- **`.dockerignore`**: exclui diretórios de dados/runtime (`pgdata/`, `data/`, `drive-mount/`) do contexto de build

#### Removido

- **Sincronização do arquivo `.db` via Drive**: `backup.py` não copia mais o SQLite de/para o Google Drive — o Postgres é acessado diretamente por todos os serviços (CLI, site, robôs). A sincronização de fotos (`sync_photos`, upload/download em lote entre `data/imoveis/` e a pasta do Drive) permanece e foi **testada e confirmada funcionando** após a migração

#### Corrigido

- **Mapeamento de colunas**: `add_condo()` usava a coluna legada com cedilha (`Endereço`) em vez do nome correto no Postgres (`Endereco`); typo histórico em `update_condo_name()` corrigido
- **Tipos incompatíveis com o Postgres**: cast explícito de `Fotos.Principal` (inteiro 0/1 no SQLite) para `bool` antes do `INSERT`
- **Case-folding causando `relation "Proprietarios" does not exist`**: `migrate_sqlite_to_pg.py` envolvia tabelas/colunas em aspas duplas, tornando-as case-sensitive, enquanto o `schema.sql` as cria sem aspas (Postgres dobra para minúsculo automaticamente). Corrigido removendo as aspas no `INSERT`, no `DISABLE/ENABLE TRIGGER`, e com `.lower()` explícito em `pg_get_serial_sequence()` (que recebe os nomes como string literal, sem passar pelo fold de case do parser SQL)
- **Sintaxe YAML inválida em `environment` dos `wpp-account1/2/3`**: mistura de sintaxe de lista com sintaxe de mapa no mesmo bloco, causando falha no `docker compose up -d`. Corrigido padronizando para `- CHAVE=valor`

#### Conhecido / pendências desta versão

> Itens abaixo **não foram validados em produção** e não devem ser lidos como resolvidos — documentados aqui para rastreabilidade.

- **`DESKTOP_PATH` (`/home/pedrocrqs/Desktop`) hardcoded em `main.py`, sem bind-mount correspondente no `docker-compose.yml`**: o fluxo de cadastro de imóvel novo (que depende dessa pasta de staging) ainda não foi testado dentro do container — provável falha até o volume ser adicionado
- **`CaminhoDrive` legado com `~` literal nunca expande**: nenhuma chamada a `.expanduser()` existe no código. Imóveis cadastrados antes da migração, com `CaminhoDrive` salvo como `~/majesto-drive/...`, têm o path tratado literalmente pelo `pathlib` — afeta a gestão da pasta "Opções Diretas" em `handle_update_status()`. Diferente da sincronização em lote de fotos (que usa `DRIVE_DIR` diretamente e já foi testada), esse fluxo por imóvel ainda não foi exercitado
- **Volumes de `wpp-account1/2/3` apontando para o mesmo caminho no host** (`../wpp-scheduler/data`), apesar de comentários no `docker-compose.yml` indicarem isolamento — separação real (subpasta por conta) ainda não aplicada
- **`pgdata` migrado de bind-mount (`./pgdata`) para volume nomeado do Docker**: confirmar que os dados já migrados foram carregados para o volume novo antes de depender dele em produção
- **Acesso ao Drive migrado de sidecar `rclone`+FUSE dentro do Docker para mount no host**: `imoveis-cli` agora recebe `/home/pedrocrqs/majesto-drive` via bind-mount (`DRIVE_DIR` aponta pra lá), assumindo que o `rclone` roda fora do container (ex: via systemd) — mais simples e testado para sync em lote, mas depende da configuração do host permanecer estável

---

### [1.6.0] — 2026-06-25

#### Adicionado

- **Atualização de nome de condomínio**: adicionadas as funções `update_condo_name` no `repository.py` e `handle_update_condo_name` no `main.py`, permitindo alterar o nome de condomínios já cadastrados diretamente pela CLI
- **Nova opção `[13] Update condo name`** adicionada ao menu principal

#### Corrigido

- **Fluxo de backup após alterações**: adicionada a chamada `do_backup("upload", True)` após operações de atualização de imóveis para garantir a sincronização correta entre banco de dados, pasta local e Drive
- Corrigido problema em que alterações realizadas nos imóveis eram persistidas apenas localmente, sem serem enviadas ao backup remoto

---

### [1.5.1] — 2026-06-18

#### Corrigido

- **do_backup(download) adicionado**: antes de cada operação que vá alterar a database ou a pasta de arquivos para evitar conflito com alterações feitas pelo robô.

---

### [1.5.0] — 2026-05-12

#### Adicionado

- **Referência de ID nos anúncios** (`add_ref.py`): novo módulo que injeta `_Ref: {ImovelID}_` na terceira linha do `Descrição.txt`, sincronizando `.db`, pasta local e pasta no Drive. Restrito a imóveis com status `Disponível`. Idempotente via regex — nunca duplica a linha
- **`add_ref_to_all()`**: função de migração que aplica a referência em todos os imóveis disponíveis existentes, tratando o caso em que o `.txt` já foi patchado mas o banco ainda não foi atualizado (usa o `.txt` local como fonte da verdade)
- **Normalização NFC**: `_patch_txt` normaliza o nome do arquivo via `unicodedata.normalize("NFC")` para compatibilidade com filesystems que salvam em NFD

#### Corrigido

- **Ref injetada no cadastro**: ao cadastrar um novo imóvel, `_patch_txt` é chamado nas pastas local e do Drive imediatamente após a criação, e o banco é atualizado com a descrição já contendo a ref

---

### [1.4.2] — 2026-05-11

#### Corrigido

- **Regex de Preços**: Ajustado o padrão de busca em `update_description_prices` para evitar a captura de quebras de linha (`\n`). O uso anterior de `\s` causava espaçamentos duplos indesejados no arquivo `Descrição.txt`.
- **TypeError no Processamento**: Removida a criação acidental de uma tupla na atribuição da variável `text`, que gerava o erro `expected string or bytes-like object, got 'tuple'`.
- **Saneamento de Formatação**: Removida a inserção manual de `\n` nas f-strings de substituição de Condomínio e IPTU para preservar a estrutura original do documento.

---

### [1.4.1] — 2026-05-07

#### Corrigido

- **Performance do `sync_folder`**: removida comparação via hash MD5 de todos os arquivos durante o backup incremental. O sistema agora compara apenas `st_size` e `st_mtime`, reduzindo drasticamente operações de I/O, uso de CPU e tempo de sincronização em diretórios grandes
- **Mapeamento de `CaminhoDrive` e `LinkPublico`**: corrigida inversão dos parâmetros no fluxo de cadastro de imóveis — os campos agora são persistidos corretamente na tabela `Imoveis`

---

### [1.4.0] — 2026-05-05

#### Adicionado

- **Integração com o robô wpp-scheduler**: Agora a database irá alimentar o ciclo de disparos automáticos de mensagens efetuados pelo robô wpp-scheduler. Para tanto, foram criadas duas novas tabelas para o imoveis.db: `Dispatch_Cicle` e `Dispatched_Today`. Sendo esta responsável por impedir que o robô dispare a mesma mensagem no mesmo dia (ainda que em diferentes instâncias) e aquela responsável pelo controle do ciclo de disparos do robô, fazendo com que ele só volte a disparar o mesmo imóvel quando todos os imóveis com status DISPONÍVEL da tabela `Imoveis`forem disparados, reiniciando o ciclo.

#### Corrigido

- Função `do_backup()` causando lentidão desnecessária no sistema efetuanco `sync_folder` desnecessáriamente mesmo quando a mudança é apenas no arquivo .db. A solução foi adicionar um segundo argumento booleano `sync=False` na função principal e adicionar um bloco `if` identado ao `do_backup("upload")` que só executa quando `sync == True`
- A chamada `do_backup("upload", True)` só irá ocorrer em três momentos: 1º: ao adicionar um novo imóvel, 2º: ao trocar o preço de um imóvel, 3º: ao trocar o status do imóvel

---

### [1.3.1] — 2026-05-03

#### Corrigido

- **Fluxo de cadastro de imóvel**: pasta local `imovel_{id}` agora é criada após `add_property` — garantindo que o ID existe antes de ser usado no nome da pasta
- **Origem da pasta**: fluxo parte do Desktop (`~/Desktop/nome_pasta`), copia para "Opções Diretas" no Drive e para `data/imoveis/imovel_{id}`, depois apaga a pasta do Desktop

---

### [1.3.0] — 2026-05-03

#### Adicionado

- **Sistema de backup bidirecional**: `do_backup("upload")` sincroniza banco e pasta `imoveis/` do local para o Drive; `do_backup("download")` faz o inverso. Sync incremental via hash MD5 — só copia arquivos novos ou modificados
- **Sincronização automática de pastas**: `sync_folder` integrado ao `do_backup` — sem chamadas separadas no `main.py`
- **Ciclo de vida do imóvel em "Opções Diretas"**: ao marcar imóvel como vendido/alugado/retirado, a pasta no Drive é removida automaticamente; ao retornar para "Disponível", é restaurada a partir da pasta local
- **Arquivo oculto `.drive_folder_name.txt`**: salvo na pasta local do imóvel para permitir restauração da pasta no Drive com o nome original
- **Colunas `CaminhoDrive` e `LinkPublico`** na tabela `Imoveis`: armazenam o path local da pasta no Drive e o link público para o navegador
- **Atualização automática de `Descrição.txt`**: ao alterar preços via opção [6], os arquivos `Descrição.txt` local e do Drive são atualizados via regex com o padrão de formatação WhatsApp
- **`DRIVE_DIR` centralizado em `database.py`**: elimina import circular entre `repository.py` e `backup.py`
- **Triggers com `IF NOT EXISTS`**: `init_db` agora é idempotente para triggers

#### Corrigido

- Aliases redundantes `IMOVEIS_SRC`/`IMOVEIS_DST` removidos de `backup.py`
- Função `rename_to_id` removida de `main.py` — era definida mas nunca usada
- Condição de restauração de pasta no Drive corrigida — não depende mais de `drive_path` que pode apontar para path inexistente

---

### [1.2.0] — 2026-05-02

#### Adicionado

- Busca de imóveis por condomínio (`[12] Find a property by condominium`)
- `get_neighborhood_name` no repositório — nome do bairro exibido nas consultas

#### Melhorado

- `schema.sql`: remoção da validação de e-mail em `Proprietarios` — campo agora é `NULL`
- Menu principal: exibe nome do bairro além do condomínio nas interações visuais

---

### [1.1.0] — 2026-05-01

#### Adicionado

- Padronização automática de pastas: move e renomeia para `data/imoveis/imovel_{id}` após cadastro
- Auditoria automática via Triggers SQLite para `Valor` e `ImovelStatus`
- Tabela `Auditoria_Imoveis` com log de inserções e atualizações
- Índice `idx_auditoria_imovel` para performance de auditoria

#### Melhorado

- Schema: tipo `REAL` em campos financeiros e de metragem
- `CaminhoArquivo` em `Fotos` com constraint `UNIQUE`
- Tratamento de exceções na CLI para erros de diretório e banco

---

### [1.0.0] — 2026-05-01

#### Adicionado

- Schema SQLite com tabelas `Proprietarios`, `Bairros`, `Condominios`, `Imoveis`, `Fotos`
- Índices em `BairroID` e `ImovelStatus`
- CLI interativa com menu numerado e dispatch table
- Cadastro de bairros, proprietários, condomínios e imóveis
- Upload de fotos via pasta — `0.jpg` como capa automática
- Leitura de descrição a partir de `Descrição.txt`
- Atualização de status com preenchimento automático de `DataVenda`
- Atualização pontual de preços
- Correção de campos via whitelist — proteção contra SQL injection
- Consulta de imóvel por ID com acesso à pasta via `webbrowser`
- Consulta por bairro e listagem de disponíveis
- Consulta de proprietário por ID
- Separação clara entre `main.py` (UI) e `repository.py` (dados)
- `seed.py` com bairros do Rio de Janeiro pré-cadastrados

---

## 🇺🇸 English

All notable changes to this project will be documented here.  
Format based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

### [2.8.4] — 2026-12-21

#### Fixed

- **`LinkPublico` lifecycle on property status transitions (`src/main.py`)**:
  - When transitioning a property out of `"Disponível"` (`Vendido`, `Alugado`, `Retirado de Venda`), `handle_update_status` now clears `LinkPublico` (`""`) alongside removing the folder from `"Opções Diretas"`.
  - When restoring a property to `"Disponível"`, the folder is recreated in `"Opções Diretas"` and `LinkPublico` is automatically regenerated via `rclone link` (with interactive manual fallback) through the shared `_assign_public_link` helper, also reused by `handle_add_property`.
- **Automated tests (`tests/test_status_public_link.py`)**:
  - Added unit tests covering `LinkPublico` clearing on withdrawal, automatic regeneration on restoration to `"Disponível"`, and manual fallback in `_assign_public_link`.

---

### [2.8.3] — 2026-12-21

#### Added

- **Local runtime pinning with `uv` and Python 3.13 (`.python-version` and `README.md`)**:
  - Added `.python-version` pinning `3.13` at the repository root to isolate `.venv` from host Python upgrades.
  - Documented the local setup workflow using `uv venv --python 3.13` and `uv pip install -r requirements.txt` in both PT/EN sections of `README.md`.

---

### [2.8.2] — 2026-12-21

#### Changed

- **Memory limits & graceful shutdown for `wpp-account*` containers (`docker-compose.yml`)**:
  - Configured `mem_reservation: 768m` (soft limit), `mem_limit: 1536m` (`1.5 GiB` safety ceiling), `shm_size: '512m'` (down from `'2gb'`), and `stop_grace_period: 30s` on `wpp-account1`, `wpp-account2`, and `wpp-account3` to prevent unbounded Chromium renderer RAM/Swap growth while preserving clean session flushes on `SIGTERM`.

---

### [2.8.1] — 2026-12-15

#### Fixed

- **Condominium house address composition (`src/main.py`)**:
  - Updated `_resolve_property_location` and `_build_condo_address` (along with the call site in `handle_add_property`) to account for the property `tipologia` during automatic condominium address resolution.
  - When `tipologia` is `"Casa"`, the CLI skips the `Bloco` prompt and requests only `Número da casa ou endereço interno (Enter para pular)`.
  - Added `_format_house_complement` with `HOUSE_PREFIXES` so plain house numbers are prefixed with `"Casa "` (e.g., `15` → `Casa 15`) while internal street, block/lot, or explicit unit addresses (e.g., `Rua das Acácias, 120` or `Lote 12`) are preserved verbatim.
- **Automated tests (`tests/test_condo_address.py`)**:
  - Added unit tests covering address composition for both apartments and condominium houses (plain/alphanumeric numbers, explicit prefixes, and internal street addresses).

---

### [2.8.0] — 2026-12-14

#### Added

- **Automatic neighborhood and base address population from condo during property registration (`src/repository.py` and `src/main.py`)**:
  - Added `get_condo` in `src/repository.py` to fetch full condo metadata (`Nome`, `Endereco`, and `BairroID`) by `CondominioID`.
  - Updated `handle_add_property` (`src/main.py`) to prompt for `ID do Condomínio` right after property type:
    - When provided, `BairroID` is automatically populated, a condo summary is displayed, and only optional `Bloco` and `Apartamento` fields are requested to compose the full address from the condo's base address (falling back to manual address entry if the condo has no base address).
    - When left blank, the flow proceeds normally by prompting for `ID do Bairro` and `Endereço`.
    - When a non-existent condo ID is entered, a `LookupError` is raised immediately before asking for the remaining fields.

#### Changed

- **Licensing (`LICENSE` and `README.md`)**:
  - Adopted a proprietary **All Rights Reserved** license, restricting public visibility to portfolio and technical evaluation.

---

### [2.7.1] — 2026-12-14

#### Fixed

- **Resilience against transient FUSE/rclone I/O errors (`[Errno 5] Input/output error`) during Drive sync (`src/backup.py` and `src/main.py`)**:
  - Added `_retry_io` with linear backoff in `src/backup.py` to automatically retry filesystem operations (`mkdir`, `exists`, `stat`, `copy2`) on transient FUSE/rclone errors (e.g., Google Drive `403 rateLimitExceeded` surfaced as `Errno 5`).
  - Cached ensured parent directories (`ensured_dirs`) in `sync_folder` to eliminate redundant FUSE `mkdir` calls per file.
  - Added an optional `subpath` parameter to `sync_photos` and `run_sync` so property registration (`handle_add_property`) and price updates (`handle_update_prices`) sync only the affected `imovel_{id}` folder instead of scanning every folder under `imoveis/`.
  - Guarded `run_sync("upload")` inside `handle_add_property` against `OSError` so a Drive upload failure in `imoveis/` no longer aborts automatic `LinkPublico` generation and persistence via `rclone link`.

---

### [2.7.0] — 2026-12-14

#### Added

- **Integration of `sync_descricoes.py` into the Main Menu (`[14] Sincronizar descrições`)**:
  - Added `handle_sync_descriptions` in `src/main.py` with a safe dry-run preview, Rich table/summary rendering (`render_sync_report`), and interactive confirmation (`confirm`) in `src/ui.py` before applying updates.
  - Added `SyncItem` and `SyncReport` dataclasses in `src/sync_descricoes.py` for structured reporting while preserving standalone CLI (`--apply`) compatibility.
  - Updated `src/sync_descricoes.py` to also copy `Descrição.txt` (sourced from `Opções Diretas` / `CaminhoDrive`) into the local `data/imoveis/imovel_{id}/` folder, ensuring immediate synchronization across Drive (`imoveis`), local storage, and the `Imoveis.Descricao` PostgreSQL column.
- **Automatic `LinkPublico` generation during property registration (`src/backup.py` and `src/main.py`)**:
  - Added `get_drive_public_link` in `src/backup.py` powered by `rclone link` (with configurable `RCLONE_REMOTE` env var, defaulting to `majesto-drive`, and linear-backoff retries to handle FUSE/VFS flush latency).
  - Removed the manual `LinkPublico` prompt before folder copy in `handle_add_property`: the public link is now fetched and persisted automatically once the folder is copied to `Opções Diretas`, falling back gracefully to an optional manual prompt if `rclone` fails.
  - Documented `RCLONE_REMOTE` in `.env.example` and `README.md`.

---

### [2.6.0] — 2026-12-14

#### Added

- **Rich visual CLI overhaul (`src/ui.py` and `src/main.py`)**:
  - Created `src/ui.py` with a custom theme, startup banner, category-grouped main menu panels (`Cadastros`, `Atualizações`, and `Consultas`), and bounds-validated indexed option selectors (`prompt_choice`).
  - Added detailed property and owner cards (`render_property_card`, `render_owner_card`), formatted property listing tables (`render_properties_table`), color-coded status badges (`status_badge`), Brazilian Real currency formatting (`format_brl`), and live progress spinners during Google Drive synchronization (`run_sync`).
  - Extracted `_enrich_properties` helper in `src/main.py` to eliminate duplication across neighborhood, condominium, and available property queries.
  - Added `rich==15.0.0` to `requirements.txt` and updated `README.md`.

---

### [2.5.0] — 2026-12-14

#### Added

- **Support for `Zona Central` and neighborhoods `Centro` and `Tijuca`**:
  - Updated the `bairros_bairrozona_check` constraint in production PostgreSQL and `scripts/schema.sql` to include `'Zona Central'`.
  - Inserted `Centro` (`Zona Central`) and `Tijuca` (`Zona Norte`) into the `Bairros` table in production and `src/seed.py`.
  - Updated `ZONES` and `ZONES_LABEL` constants in `src/main.py` and geographic coverage in `README.md`.

---

### [2.4.2] — 2026-12-02

#### Fixed

- **Timeouts and keepalives on PostgreSQL connection pool (`src/database.py`)**:
  - Added `timeout=15.0` on `ConnectionPool` along with `connect_timeout=10`, `keepalives=1` (`keepalives_idle=30`, `keepalives_interval=10`, `keepalives_count=3`), and `options="-c statement_timeout=15000"` in `psycopg` connection kwargs to prevent the CLI from hanging indefinitely if the SSH tunnel or network enters a half-open state.

---

### [2.4.1] — 2026-11-25

#### Fixed

- **Exclude `.venv/` and `.env.save` in `.dockerignore`**:
  - Added `.venv/` (1.3 GB on the remote host) to `.dockerignore` — previously only `venv/` was listed, causing `imoveis-cli`'s `Dockerfile` (`COPY . .`) to send and copy the entire host virtualenv into the build context and image.
  - Added `.env.save` to prevent local environment backup files from entering the Docker build context.

---

### [2.4.0] — 2026-10-28

#### Changed

- **Full CLI interface and messages translated to Portuguese**:
  - Main menu, input prompts (`prompt`, `prompt_int`, `prompt_float`, `prompt_optional_float`), success messages (`[OK]`), error logs (`[!]`), and section headers in `src/main.py` translated to Portuguese.
  - Exception messages and runtime validation errors translated to Portuguese in `src/repository.py` (`LookupError`, `ValueError`, `FileNotFoundError`, `NotADirectoryError`) and `src/backup.py`.
  - Log outputs in `src/seed.py` translated to Portuguese.
  - Source code, variable names, database queries, and function identifiers kept strictly in English.

---

### [2.3.0] — 2026-10-28

#### Added

- **Full South Zone (Zona Sul) Rio de Janeiro Coverage**: added all 18 official South Zone neighborhoods to the `Bairros` table (`Botafogo`, `Catete`, `Copacabana`, `Cosme Velho`, `Flamengo`, `Gávea`, `Glória`, `Humaitá`, `Ipanema`, `Jardim Botânico`, `Lagoa`, `Laranjeiras`, `Leblon`, `Leme`, `Rocinha`, `São Conrado`, `Urca`, and `Vidigal`). Applied directly to the production PostgreSQL container and in `src/seed.py`.
- **New Property Typologies (`Garden` and `Loja`)**:
  - Updated `imoveis_tipologia_check` constraint in the production PostgreSQL database and `scripts/schema.sql` to accept `Garden` and `Loja` in addition to `Apartamento`, `Casa`, `Cobertura`, and `Studio`.
  - Updated `TIPOLOGIA` and `TIPOLOGIA_LABEL` constants in `src/main.py`.
- **Idempotency in `src/seed.py`**: refactored the seed script to check existing neighborhood records before insertion, preventing duplicate entries across repeated executions.

#### Changed

- **`docker-compose.yml` Volume Mounting**: commented out and documented the `/home/pedrocrqs/majesto-drive:...:rshared` volume mount under `imoveis-cli`. Because host rclone FUSE mounts without `allow_other` prevent the root Docker daemon from resolving the path, `docker compose up -d` was previously failing to initialize the stack. Versioned this change for runtime stability.
- **Complete `README.md` Modernization**: overhaul of both Portuguese and English documentations reflecting PostgreSQL 16 and Docker Compose architecture, option 13 in the interactive CLI table, current folder conventions, typologies, and neighborhood coverage.

---

### [2.2.0] — 2026-10-15

#### Changed

- **`sync_descricoes.py` now propagates `Descrição.txt` to the storage Drive folder**: besides updating `Imoveis.Descricao` in the database, the script copies the file from the source folder (`CaminhoDrive`, "Opções Diretas") to `DRIVE_DIR/imoveis/imovel_{id}/Descrição.txt`, keeping both Drive folders in sync. The local folder is still not written by the script — it should be refreshed by `sync_photos("download")` when the UI starts
- **Operation order**: file first, database last. If the copy fails, the database is left untouched and the next run redoes the property
- Docstring and `--apply` flag help text updated to reflect that the script now also writes to a file

#### Added

- **Write error handling** (`--apply`): `FileNotFoundError` (property folder missing in `imoveis`), `OSError` (permissions, disk, rclone) and `psycopg.Error` (database) are reported per property and counted under `Erros`, without aborting the batch. The destination is the full file path (`.../imovel_{id}/Descrição.txt`), which prevents `shutil.copy2` from silently creating an extensionless `imovel_{id}` file when the folder does not exist

#### Fixed

- **Duplicate `UPDATE` on `Imoveis.Descricao`**: v2.1.0 wrote the description twice per property (via `update_prices` and via a direct `UPDATE`). Only the direct `UPDATE` is kept, and the script's dependency on `update_prices` (designed for prices only) was removed
- **Inaccurate `Atualizados` counter**: the increment happened before the write, so a failure counted the property as both updated and errored. It now counts only after success (in dry-run, it counts what would be updated)

#### Known / pending items in this version

> Items below **have not been validated in production** and should not be read as resolved.

- The script was exercised with mocked modules (success, missing folder, dry-run and unchanged), but a real `--apply` run against Drive and Postgres has not been done yet
- Refreshing the local folder depends on the UI calling `sync_photos("download")` on startup; this was not checked in `main.py`
- The `unchanged` criterion only compares the source file with the database. If the database is correct but the copy in `imoveis` is stale (e.g. database changed through another path), the script does not repair the copy

---

### [2.1.1] — 2026-08-28

#### Fixed

- **`Fotos.Principal` type mismatch with Postgres in `add_photos()`**: the insert sent a native Python `bool` (`photo.stem == "0"`), but the `Principal` column in the real database is `SMALLINT` (inherited from the SQLite migration, which has no `boolean` type) — it was never actually converted to `boolean`, despite `schema.sql` declaring it as such since v2.0.0. The error (`column "principal" is of type smallint but expression is of type boolean`) only surfaced on property 102, the first registration whose folder contained a `0.jpg`/`0.png` file (cover = `True`); with `False`, the bug stayed masked. Fixed by converting the value to `int` before the insert (`int(photo.stem == "0")`)
- **`schema.sql` out of sync with the real database**: `Fotos.Principal` declaration corrected from `BOOLEAN DEFAULT FALSE` to `SMALLINT DEFAULT 0`, reflecting the column's actual type in production. No effect on the existing database (`CREATE TABLE IF NOT EXISTS` doesn't alter already-created tables) — documentation-only change, to prevent the same diagnostic confusion in the future

---

### [2.1.0] — 2026-08-24

#### Added

- **`sync_descricoes.py`**: new script (`scripts/`) that syncs the `Descricao` column for properties with status `Disponível` from each property's `Descrição.txt` file. Single source of truth: `Imoveis.CaminhoDrive` (folder synced via rclone) — the local folder is intentionally not used. Runs in dry-run mode by default; use `--apply` to persist changes to the database

#### Fixed

- **Environment variable loading in `database.py`**: `DATABASE_URL` was being read directly from `os.environ`, with no `load_dotenv()` call. Since the `.env` file was never loaded, the connection always fell back to the hardcoded default (`postgres:postgres@localhost`), causing authentication failures (`password authentication failed for user "postgres"`) even with correct credentials in `.env`. Fixed with `load_dotenv(BASE_DIR / ".env")`, using an absolute path so it doesn't depend on the directory the script is run from
- **Duplicate `CaminhoDrive` across different properties**: identified, during the first run of `sync_descricoes.py`, that properties 74 and 95 pointed to the same Drive folder (`.../Prédio Baixo - Gleba B - Rua Demosthenes Madureira de Pinho`), causing property 95 to receive property 74's description. Fixed property 95's `CaminhoDrive` value in the database to point to the correct folder (`...de Pinho C`)

---

### [2.0.0] — 2026-08-24

#### Added

- **Complete migration from SQLite to PostgreSQL**: `database.py` rewritten using `psycopg` (v3) with a `psycopg_pool.ConnectionPool` shared across the whole process. `repository.py` fully adapted — `?` placeholders → `%s`, `cursor.lastrowid` → `RETURNING`, `row_factory=dict_row` for structured key-based access
- **`schema.sql` translated to PL/pgSQL**: `AUTOINCREMENT` → `SERIAL`; triggers converted to `FUNCTION` + `TRIGGER` (`log_imovel_insert`, `log_imovel_update_status`, `log_imovel_update_valor`)
- **Recovered trigger and indexes**: `log_imovel_update_valor` (lost in earlier translations) restored, along with `idx_auditoria_imovel`, `idx_dispatched_date`, `idx_cycle_instance`
- **`migrate_sqlite_to_pg.py`**: migration script respecting Foreign Key order (`Proprietarios → Bairros → Condominios → Imoveis → Fotos → Auditoria_Imoveis → Dispatched_Today → Dispatch_Cycle`), with audit triggers disabled during the copy (`ALTER TABLE ... DISABLE/ENABLE TRIGGER ALL`), a single transaction with full rollback on failure, and sequence realignment at the end
- **Dockerization**: `Dockerfile` (`python:3.12-slim` + `psycopg[binary]`) and `docker-compose.yml` orchestrating Postgres 16 (`db`), the CLI (`imoveis-cli`), and the 3 dispatch bot instances (`wpp-account1/2/3`) — all services running as a non-root user (`user: "1000:1000"`); `shm_size: 2gb` added to the bots to prevent Chromium/Puppeteer crashes from insufficient `/dev/shm`
- **`.dockerignore`**: excludes data/runtime directories (`pgdata/`, `data/`, `drive-mount/`) from the build context

#### Removed

- **`.db` file sync via Drive**: `backup.py` no longer copies the SQLite file to/from Google Drive — Postgres is accessed directly by all services (CLI, site, bots). Photo sync (`sync_photos`, bulk upload/download between `data/imoveis/` and the Drive folder) remains and has been **tested and confirmed working** after the migration

#### Fixed

- **Column mapping**: `add_condo()` used the legacy column with a cedilla (`Endereço`) instead of the correct Postgres name (`Endereco`); a long-standing typo in `update_condo_name()` fixed
- **Types incompatible with Postgres**: explicit cast of `Fotos.Principal` (0/1 integer in SQLite) to `bool` before `INSERT`
- **Case-folding causing `relation "Proprietarios" does not exist`**: `migrate_sqlite_to_pg.py` wrapped tables/columns in double quotes, making them case-sensitive, while `schema.sql` creates them unquoted (Postgres auto-folds to lowercase). Fixed by removing the quotes in the `INSERT`, in `DISABLE/ENABLE TRIGGER`, and with an explicit `.lower()` in `pg_get_serial_sequence()` (which takes names as string literals, bypassing the SQL parser's case-folding)
- **Invalid YAML syntax in `wpp-account1/2/3`'s `environment`**: list syntax mixed with map syntax in the same block, causing `docker compose up -d` to fail. Fixed by standardizing to `- KEY=value`

#### Known / pending in this version

> The items below have **not been validated in production** and should not be read as resolved — documented here for traceability.

- **`DESKTOP_PATH` (`/home/pedrocrqs/Desktop`) hardcoded in `main.py`, with no matching bind mount in `docker-compose.yml`**: the new-property registration flow (which depends on this staging folder) has not yet been tested inside the container — likely to fail until the volume is added
- **Legacy `CaminhoDrive` values with a literal `~` never expand**: no `.expanduser()` call exists anywhere in the codebase. Properties registered before the migration, with `CaminhoDrive` stored as `~/majesto-drive/...`, have the path treated literally by `pathlib` — affects "Opções Diretas" folder management in `handle_update_status()`. Unlike the bulk photo sync (which uses `DRIVE_DIR` directly and has been tested), this per-property flow has not yet been exercised
- **`wpp-account1/2/3` volumes pointing at the same host path** (`../wpp-scheduler/data`), despite inline comments in `docker-compose.yml` suggesting isolation — real separation (a distinct subfolder per account) is still pending
- **`pgdata` moved from a bind mount (`./pgdata`) to a Docker-managed named volume**: confirm previously migrated data was carried over into the new volume before relying on this in production
- **Drive access moved from an in-Docker `rclone`+FUSE sidecar to a host-level mount**: `imoveis-cli` now receives `/home/pedrocrqs/majesto-drive` via bind mount (`DRIVE_DIR` points there), assuming `rclone` runs outside the container (e.g. via systemd) — simpler, and tested for bulk sync, but depends on the host configuration remaining stable

---

### [1.6.0] — 2026-06-25

#### Added

- **Condo name update support**: added `update_condo_name` in `repository.py` and `handle_update_condo_name` in `main.py`, allowing existing condominium names to be updated directly from the CLI
- **New `[13] Update condo name`** option added to the main menu

#### Fixed

- **Backup flow after updates**: added `do_backup("upload", True)` after property update operations to ensure proper synchronization between database, local folders and Drive
- Fixed an issue where property changes were being saved locally but were not propagated to the remote backup

---

### [1.5.1] — 2026-06-18

#### Fixed

- **do_backup(download) added**: before each operation that will modify the database or file folder to avoid conflicts with changes made by the robot.

---

### [1.5.0] — 2026-05-12

#### Added

- **Property ID reference in listings** (`add_ref.py`): new module that injects `_Ref: {ImovelID}_` on the third line of `Descrição.txt`, syncing `.db`, local folder, and Drive folder. Restricted to properties with status `Disponível`. Idempotent via regex — never duplicates the line
- **`add_ref_to_all()`**: migration function that applies the reference to all existing available properties, handling the case where the `.txt` was already patched but the database was not yet updated (uses local `.txt` as source of truth)
- **NFC normalization**: `_patch_txt` normalizes filenames via `unicodedata.normalize("NFC")` for compatibility with filesystems that store in NFD

#### Fixed

- **Ref injected on registration**: when registering a new property, `_patch_txt` is called on both local and Drive folders immediately after creation, and the database is updated with the description already containing the ref

---

### [1.4.2] — 2026-05-11

#### Fixed

- **Price Regex**: Adjusted the search pattern in `update_description_prices` to prevent capturing newlines (`\n`). The previous use of `\s` was causing unwanted double spacing in `Descrição.txt`.
- **Processing TypeError**: Fixed an accidental tuple assignment to the `text` variable that caused the `expected string or bytes-like object, got 'tuple'` error.
- **Formatting Cleanup**: Removed manual `\n` insertion in replacement f-strings for Condo and Tax fees to preserve the original document structure.

---

### [1.4.1] — 2026-05-07

#### Fixed

- **`sync_folder` performance**: removed MD5 hash comparison for all files during incremental backup. The system now compares only `st_size` and `st_mtime`, drastically reducing I/O operations, CPU usage, and synchronization time on large directories
- **`CaminhoDrive` and `LinkPublico` mapping**: fixed inverted parameter order during property creation flow — fields are now correctly persisted in the `Imoveis` table

---

### [1.4.0] — 2026-05-05

#### Added

- **Integration with the wpp-scheduler bot**: Now the database will feed the cycle of automatic occasional message dispatches by the wpp-scheduler robot. To this end, two new tables were created for imoveis.db: `Dispatch_Cicle` and `Dispatched_Today`. The latter is responsible for preventing the robot from dispatching the same message on the same day (even in different instances), and the former is responsible for controlling the robot's dispatch cycle, ensuring that it only dispatches the same property again when all properties with the AVAILABLE status in the `Imóveis` table have been dispatched, restarting the cycle.

#### Fixed

- The `do_backup()` function causes unnecessary system slowdown by occasionally performing `sync_folder` even when the change is only in the .db file. The solution was to add a second boolean argument `sync=False` to the main function and add an `if` block identified with `do_backup("upload")` that is only executed when `sync == True`
- The call `do_backup("upload", True)` will only occur in three moments: 1st: when adding a new property, 2nd: when changing the price of a property, 3rd: when changing the status of the property

---

### [1.3.1] — 2026-05-03

#### Fixed

- **Property registration flow**: local folder `imovel_{id}` is now created after `add_property` — ensuring the ID exists before being used in the folder name
- **Folder origin**: flow starts from Desktop (`~/Desktop/folder_name`), copies to "Opções Diretas" on Drive and to `data/imoveis/imovel_{id}`, then deletes the Desktop folder

---

### [1.3.0] — 2026-05-03

#### Added

- **Bidirectional backup system**: `do_backup("upload")` syncs database and `imoveis/` folder from local to Drive; `do_backup("download")` does the reverse. Incremental sync via MD5 hash — only copies new or modified files
- **Automatic folder sync**: `sync_folder` integrated into `do_backup` — no separate calls needed in `main.py`
- **Property lifecycle in "Opções Diretas"**: when marked as sold/rented/withdrawn, Drive folder is automatically removed; when restored to "Disponível", it is recreated from local folder
- **Hidden file `.drive_folder_name.txt`**: saved in local property folder to enable Drive folder restoration with original name
- **Columns `CaminhoDrive` and `LinkPublico`** in `Imoveis` table: store the local Drive path and public browser link
- **Automatic `Descrição.txt` update**: when prices are updated via option [6], both local and Drive `Descrição.txt` files are updated via regex matching WhatsApp formatting
- **`DRIVE_DIR` centralized in `database.py`**: eliminates circular import between `repository.py` and `backup.py`
- **Triggers with `IF NOT EXISTS`**: `init_db` is now idempotent for triggers

#### Fixed

- Redundant `IMOVEIS_SRC`/`IMOVEIS_DST` aliases removed from `backup.py`
- Unused `rename_to_id` function removed from `main.py`
- Drive folder restoration condition fixed — no longer depends on `drive_path` that may point to a deleted path

---

### [1.2.0] — 2026-05-02

#### Added

- Property search by condominium (`[12] Find a property by condominium`)
- `get_neighborhood_name` in repository — neighborhood name displayed in queries

#### Improved

- `schema.sql`: removed email validation in `Proprietarios` — field is now `NULL`
- Main menu: neighborhood name shown alongside condo name in visual interactions

---

### [1.1.0] — 2026-05-01

#### Added

- Automated folder standardization: moves and renames to `data/imoveis/imovel_{id}` after registration
- Automatic auditing via SQLite Triggers for `Valor` and `ImovelStatus`
- `Auditoria_Imoveis` table for insertion and update logs
- `idx_auditoria_imovel` index for audit query performance

#### Improved

- Schema: `REAL` type for financial and area fields
- `UNIQUE` constraint on `CaminhoArquivo` in `Fotos`
- Better exception handling in CLI for directory and database errors

---

### [1.0.0] — 2026-05-01

#### Added

- SQLite schema with tables `Proprietarios`, `Bairros`, `Condominios`, `Imoveis`, `Fotos`
- Indexes on `BairroID` and `ImovelStatus`
- Interactive CLI with numbered menu and dispatch table
- Registration of neighborhoods, owners, condos, and properties
- Photo upload via folder — `0.jpg` automatically set as cover
- Description loaded from `Descrição.txt`
- Status updates with automatic `DataVenda` fill
- Targeted price updates
- Field correction via whitelist — SQL injection protection
- Property lookup by ID with folder access via `webbrowser`
- Lookup by neighborhood and available listings view
- Owner lookup by ID
- Clear separation between `main.py` (UI) and `repository.py` (data)
- `seed.py` with pre-loaded Rio de Janeiro neighborhoods
