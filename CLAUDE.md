# Trombadário

Registro de acontecimentos do dia a dia como pai. App Android
(Kotlin/Jetpack Compose) + backend próprio (FastAPI + SQLite) rodando no
servidor ZimaOS de casa, na rede local.

Dois perfis: **pai (`admin`)**, que cadastra os acontecimentos, e **filho
(`child`)**, que **só visualiza** — não cria, não edita, não comenta, não
apaga.

O nome é trocadilho de trombadinha + diário.

## Regra que vale pra sempre

**Toda funcionalidade da conta pai nasce nos dois lugares**: app Android **e**
painel web. Não existe recurso do pai que só um dos dois tenha. Ao implementar
qualquer coisa nova pro pai, os dois são parte do mesmo trabalho, não uma
sequência de "depois eu faço no outro".

O filho é o contrário: **só o app**. Ver a seção do painel web abaixo pro
porquê.

## Princípios gerais

- **Nada de gambiarra.** Toda escolha de ferramenta, biblioteca ou padrão
  arquitetural segue recomendação oficial (documentação do Android/Google,
  docs oficiais da lib) ou um padrão já consolidado de mercado — não uma
  solução improvisada só porque "funciona agora". Na dúvida entre o jeito
  oficial e um atalho mais rápido, o oficial vence, mesmo que dê mais
  trabalho. Mesmo princípio do projeto Casshole, de onde este repo herda
  boa parte das convenções.
- **O filho tem o APK na mão.** Nenhuma regra de permissão pode existir só
  na UI. Esconder botão é UX; a checagem de verdade é sempre no backend.

## Stack

### Backend (`backend/`)

- **FastAPI + Uvicorn**, SQLAlchemy 2.0, **Alembic** pras migrations.
- **SQLite** em volume (`data/trombadario.db`).
- **Auth**: fluxo OAuth2 password + JWT, o do tutorial oficial de segurança
  do FastAPI. Senhas com `passlib[bcrypt]`. O papel (`admin`/`child`) vai no
  token.
- **Migrations nunca destrutivas** — o banco guarda dado real; toda mudança
  de schema é uma `Migration` explícita do Alembic.

### App (`android/`)

- **UI**: Jetpack Compose + Material3, tema claro/escuro/sistema.
- **Rede**: Retrofit + OkHttp + kotlinx.serialization. A API é o ponto
  central do app (diferente do Casshole, que é offline-first).
- **Token**: `EncryptedSharedPreferences` (`androidx.security:security-crypto`)
  — é credencial de conta real.
- **URL do servidor**: DataStore (dado não sensível).
- **SDK**: `compileSdk`/`targetSdk` 34, `minSdk` 26, JVM target 17, Kotlin
  1.9.24, AGP 8.5.2, compose-bom `2024.06.00`, compiler extension 1.5.14.

## Identidade visual: placar

Até 09/12/2026 era um caderno de papel (pauta, margem vermelha, Caveat Brush).
Saiu inteiro, no app e no painel, pra uma **superfície lisa sobre fundo neutro,
uma fonte só e números grandes** — o app passou a responder "quanto de tela
sobrou", e isso pede placar, não diário.

- **Cada cor tem um papel fixo**, igual nos dois lugares (`ui/theme/Color.kt` e
  o `:root` do `app.css`, mesmos hex): vermelho é a marca e o desconto, teal é
  coisa boa (prêmio, celular), índigo é videogame, âmbar é bônus e pendente.
  Quem lê uma cor já sabe do que se trata antes de ler o texto.
- **Todo par que carrega texto passa de 5:1 nos dois temas**, e isso é medido,
  não olhado: `ContrastTest` no Android e `tests/test_contraste.py` na web. Par
  novo que vá pra tela entra na tabela deles; o que não entrar, ninguém mede.
- **Figtree vendorizada** (variável em `res/font/`, subset latino em
  `web/static/fonts/`, OFL com a licença junto), nunca CDN — o ZimaOS pode estar
  sem internet.
- **`ExtraColors` por `CompositionLocal`**: as cores de trabalho que o
  `ColorScheme` não tem nome pra dizer (teal, índigo, âmbar) seguem o tema
  escolhido em Ajustes, não só o do sistema.
- **O Hoje é uma barra** com o dia inteiro de tela: um número grande, e embaixo
  cada trecho é uma fonte (videogame, celular, bônus) e o cinza é o que foi
  descontado. Até 09/12/2026 era um anel centralizado, que gastava meia tela pra
  dizer um número ("muito vertical"). No painel as larguras saem do Jinja em
  `flex-grow`, sem JavaScript.
- **Menos vertical, de propósito.** Prêmios a caminho em grade de dois, prêmios
  ganhos recolhidos nos três últimos (o que falta entregar sempre aparece), e as
  anotações agrupadas por dia, uma linha cada, com o custo na própria linha
  (`penalty_minutes` na resposta da lista). A hora do "visto" mora no detalhe; a
  lista só avisa "ainda não viu".
- **`secondaryContainer` precisa estar definido** no tema do Android. Sem ele o
  Material entrega o lilás padrão em chip selecionado e no indicador da nav bar.

**Trocar de tela é fade, nos dois lugares.** No Android, `fadeIn`/`fadeOut` de
220ms declarado uma vez nos parâmetros do `NavHost`; na web, o fade padrão do
`@view-transition`. A virada de página em 3D que existiu no Android foi removida
em 03/08/2026 porque nunca tinha sido vista de verdade (a `MainActivity` é
`FLAG_SECURE`, então só um teste instrumentado capturando quadro a quadro
conseguia conferir) — não reintroduzir animação que não dá pra olhar.

## Decisões de arquitetura (não reverter sem motivo)

### O app só funciona em casa — e a prova é o backend responder

Requisito explícito do usuário: fora de casa o app não exibe dado nenhum,
só uma tela dizendo que precisa estar em casa.

A detecção é **alcançabilidade do backend**, não GPS. `GET /api/health` com
timeout curto (~3s); respondeu **e** se identificou como Trombadário
(`app == "trombadario"`) → está em casa. Qualquer outra coisa (timeout,
connection refused, resposta que não é do Trombadário) → bloqueado.

**A checagem é sem estado, de propósito.** A primeira versão comparava o
`server_id` contra o valor gravado no pareamento. Foi removido em 02/08/2026
porque o custo era real e o ganho não:

- **Custo**: o `server_id` mora no banco, então zerar ou restaurar o banco muda
  ele e **todo app pareado passa a dizer "você não está em casa"** até refazer o
  pareamento. Isso aconteceu de verdade, ao limpar os dados de teste.
- **Ganho**: só distinguiria "outro Trombadário respondendo nesse endereço" —
  exigiria alguém rodando esta mesma app, na mesma faixa de IP, na mesma porta,
  em outra rede.
- **E não protegia de nada**: um filho decidido não precisa burlar o
  `server_id`; é só ir em Configurações → Trocar de servidor e apontar pra outro
  lugar. A comparação só atrapalhava quem estava sendo honesto.

O campo `server_id` continua no `/api/health` como informação de diagnóstico —
nada no app depende dele.

Por que não GPS (foi considerado e descartado pelo usuário): exigiria
`ACCESS_FINE_LOCATION`, Play Services, tratamento de fix indoor ruim e de
app de mock location. A alcançabilidade é honesta por construção — o
backend vive num IP privado, que não é roteável de fora, então se ele
responde o aparelho está na rede de casa. O `server_id` (UUID gerado uma vez
e guardado no banco) fecha o caso da rede alheia que por acaso tenha algo na
mesma porta.

`HomeNetworkGate` é um singleton com `StateFlow<HomeState>`
(`Checking`/`AtHome`/`AwayFromHome`), reavaliado no start, ao voltar do
background (`Lifecycle.Event.ON_START`) e a cada mudança de rede
(`ConnectivityManager.registerDefaultNetworkCallback`). **Fecha por
padrão**: só `AtHome` libera. Enquanto não for `AtHome`, o `NavHost` inteiro
é substituído por `AwayFromHomeScreen` — troca de raiz, não diálogo por
cima, então não existe tela com dado renderizada por baixo. O gate vem
**antes do login**: fora de casa nem a tela de senha aparece.

### Escopo: só os Combinados (besteira, desconto, prêmio)

Desde 09/12/2026 o app é **só** o acompanhador dos Combinados. Pedido literal:
"deixar bem restrito as novas diretrizes de merda e recompensa". Saíram, do app
**e** do painel: **Tarefas, Pedidos (e propostas de conquista), Assuntos pra
conversar, Conquistas e os Castigos em dias**. Ficaram: anotar besteira, os
Combinados, o Hoje (saldo, descontos, prêmios), Contas, Aniversário, Frases de
abertura, Relatório e as notificações de besteira, desconto e prêmio.

- **Os dados continuam no banco, sem migration destrutiva.** As tabelas e
  colunas das funções que saíram (`tasks`, `task_completions`, `pedidos`,
  `assuntos`, `punishments`, `Trombadice.kind`/`conquista_category`/`task_id`,
  `User.can_request`/`can_discuss`) ficam como estão, sem rota nem tela. Voltar
  com alguma delas é código, não recuperação de dado.
- **Conquista antiga some de toda leitura**: `_escopo` em
  `routers/trombadices.py` filtra `kind == trombadice`, então lista, datas,
  relatório e o `GET` por id (404) nunca devolvem uma. Criar sempre grava
  trombadice, e `category_id` é obrigatório.
- **`/api/unseen`** só tem `trombadices_novas`, `descontos_novos` e
  `premios_novos` (todos do filho; o pai recebe zeros). O app apaga os canais de
  notificação antigos (`pedido_v1`, `conquista_v1`, `castigo_v1`, `decisao_v1`,
  `assunto_v1`) pra não ficarem órfãos nas configurações do sistema.
- **A rota das funções que saíram responde 404**, e há teste disso
  (`test_rotas_das_funcoes_que_sairam_nao_existem`): APK antigo que ainda chame
  `/api/tasks` recebe erro honesto em vez de dado parcial.

`ondelete` importa e não é acidente: `child_id` é CASCADE, `author_id` é
RESTRICT (a história sobrevive à conta de quem escreveu), e `category_id` é
RESTRICT (ver abaixo).

> **A armadilha do modo batch continua valendo, agora sem rota que a use.**
> `punishments` ainda existe e `punishment_trombadices` tem CASCADE: uma
> migration em `batch_alter_table("punishments")` recria a tabela, e o `DROP
> TABLE` do meio, com `PRAGMA foreign_keys=ON` (que `app/database.py` liga),
> apaga todos os vínculos de causa dos castigos antigos. Por isso
> `origin_trombadice_id` não tem FK. O mesmo vale pra `trombadices`, que
> levaria os descontos junto (ver "Desconto de tela").

### Frases de abertura: o sorteio é do servidor

O pai cadastra N frases; ao abrir o app, a conta de filho vê uma delas como tela
de carregamento. Cada frase é **de um filho específico ou de todos** (`child_id`
nulo = todos) — a decisão é por frase, não uma configuração global.

- **O sorteio acontece no backend** (`GET /api/splash-messages/random`), não no
  app. Assim o aparelho não influencia a escolha e **nunca recebe frase escrita
  pra um irmão** — mandar a lista pro cliente filtrar entregaria o texto alheio
  junto. A rota de listagem é só do admin.
- **A duração é fixa (`SPLASH_DURATION_MS`, 2,5s)**, não "enquanto carrega". Na
  LAN os dados chegam em ~200ms, então uma barra honesta piscaria e sumiria
  antes de dar pra ler — e a frase existe pra ser lida.
- **Sem frase que se aplique, a tela é pulada** em vez de aparecer vazia
  (`text` nulo na resposta).
- **Só o filho vê.** É o pai falando com ele; o pai reencontrar a própria
  mensagem a cada abertura seria só ruído.

### Aniversário: no dia dele não existe Trombadário

`User.birth_date`, cadastrado pelo pai — **no app e no painel**, como toda coisa
do pai. No dia, a conta de filho abre e o app inteiro é **substituído** por uma
tela de festa: sem nav bar, sem anotação, sem desconto, e sem botão pra
sair. Foi o pedido literal ("no dia de aniversário não existe Trombadário, o dia
é especial"), e meia medida — uma faixa no topo do feed — seria justamente o
Trombadário aparecendo assim mesmo.

- **Quem decide se é hoje é o servidor** (`GET /api/birthday`), não o relógio do
  aparelho. Mesma razão do saldo do dia e do sorteio da frase de
  abertura: pelo relógio do celular, bastaria adiantar a data em Configurações
  pra ter festa numa terça-feira qualquer.
- **`Date`, não `UtcDateTime`** como todo o resto do schema. Aniversário é dia,
  não instante — ninguém faz anos às 03:00Z. Guardado com hora, o dia mudaria
  conforme o fuso de quem lesse.
- **29 de fevereiro cai no dia 1º de março** nos anos que não têm 29
  (`e_aniversario`, em `app/periodo.py`). A alternativa é a criança não fazer
  aniversário em três de cada quatro anos.
- **Falha de rede não liga nem desliga a festa.** Sem resposta, o app abre
  normal; com resposta, ela vale até a próxima. Quem trata servidor fora do ar é
  o `HomeNetworkGate`, que vem antes.
- **Reconfere no `ON_RESUME`**, e serve pros dois sentidos: o dia virou com o app
  aberto, ou o pai digitou a data errada e o filho não pode ficar trancado numa
  festa que não é dele até amanhã. Corrigir a data no painel destrava na próxima
  volta pro app.
- **O poller de notificação sai calado no dia** (`NovidadesWorker`), e **sem
  gravar baseline**: avisar "trombadice nova" seria o Trombadário aparecendo no
  dia em que ele não existe, e gravar faria aquele item nunca mais notificar —
  o mesmo bug da v1.1.0 por outro caminho. O que aconteceu hoje é avisado amanhã.
- **Só o filho.** A coluna é de pessoa e vale pra qualquer papel, mas a tomada de
  tela é decisão do app: pro pai o Trombadário é ferramenta de trabalho, e travar
  o dele um dia inteiro não faria a festa de ninguém. Por isso o campo só aparece
  na conta de filho, nos dois lugares.
- **Nulo apaga.** No `PATCH`, omitir o campo é "não mexe" e mandar nulo é
  "apaga" — e apagar precisa existir, senão uma data digitada errada faria festa
  no dia errado pra sempre. No Android isso obrigou o `birth_date` do
  `UserUpdateDto` a ser o único campo com `@EncodeDefault(ALWAYS)`, porque a
  kotlinx omite valor default do corpo.

**A festa é desenhada, não é imagem nem GIF** — mesma decisão da barra do
Hoje: fogos, confete e balões acompanham qualquer tela sem esticar
nem cortar, e o APK não engorda. Um `rememberInfiniteTransition` só, compartilhado
por tudo, e cada partícula tira a posição da fase dela dentro do ciclo. **Toda
conta é periódica no ciclo** (velocidade e voltas inteiras, fogo que termina antes
do fim), senão a festa piscaria a cada volta.

> O preço, assumido: no dia, o filho não alcança nem Configurações. É o que "não
> abrir o app" quer dizer. Quem conserta uma data errada é o pai, do lado dele.

### O tipo da trombadice é lista do pai

`models.TrombadiceCategory` (tabela `trombadice_categories`): o pai cadastra os
tipos, e a tela de anotação vira **escolher um deles + detalhes opcionais**. Era
um enum fechado de oito valores; virou tabela porque cada casa repete as mesmas
coisas e quem sabe quais são é quem convive — a lista útil não é a que o app
imaginou. Cadastro em **Combinados** no painel e em Configurações → Combinados
no app, como toda coisa do pai.

- **Ninguém apaga tipo em uso.** A FK é `RESTRICT` e a rota devolve 409; o
  caminho é `is_active = false`, que tira da hora de registrar e continua
  nomeando o que já foi registrado. As duas
  telas escondem o botão de excluir do que está em uso — `em_uso` vem na
  resposta justamente para isso, senão o botão só entregaria erro.
- **Nome único**, sem diferenciar maiúscula: dois "Mentira" partiriam o
  relatório ao meio sem ninguém perceber.
- **Renomear conserta o histórico inteiro**, porque o registro aponta a linha e
  não uma cópia do nome.
- **A ordem é do pai** (`position`, com o nome desempatando). Era a ordem do
  enum, do mais comum ao menos.
- **E é o tipo que diz quanto custa e o que premia** — ver "Combinados", abaixo.
  Foi o que transformou a lista de "o que aconteceu" em "o que aconteceu e o que
  isso vale".
- **A lista inicial é a antiga**, com os mesmos oito nomes: a migration
  transforma os valores gravados nas oito primeiras linhas, e uma instalação
  nova recebe as mesmas na criação da conta do pai (`app/categorias.py`).
  Semeada **uma vez**, no setup, e não a cada subida — senão reapareceria o que
  ele apagou de propósito.

**Ninguém digita título.** `Trombadice.display_title` é derivado **na leitura**:
o texto livre quando existe (é o que está gravado no que foi cadastrado antes
desta mudança), senão o nome da tarefa atrelada (registro antigo), senão o
nome do tipo. Gravado,
ele continuaria dizendo "Mentira" depois de o pai corrigir o tipo para "Birra".
Daí caem duas coisas: a busca por palavra também procura no **nome do tipo**
(senão procurar "mentira" não acharia as anotações de tipo "Mentira"), e a
etiqueta do tipo no cartão só aparece **quando difere do título** — repetir
"Mentira" embaixo de "Mentira" é ruído.

> **`Enum(..., native_enum=False)` guarda o NOME do membro, não o valor.**
> `Role` grava `"ADMIN"`, `Periodicity` grava `"DAILY"`,
> `ConquistaCategory` grava `"AJUDOU"`. Um `server_default` de migration escrito
> como `"ajudou"` passa em toda a suíte e estoura `LookupError` na primeira
> leitura em produção — porque os testes montam o schema com `create_all` e
> nunca passam pelas migrations. É o que `tests/test_migrations.py` existe para
> pegar: ele roda a migration de verdade contra um banco com linha dentro e lê
> de volta pelo ORM. **Migration nova que mexa em coluna de enum precisa de um
> caso lá.** A pegadinha vale pelo avesso também: ao tirar os oito valores de
> trombadice do enum, o perigo passou a ser o valor que **sobrou** na coluna, e
> por isso a cópia para `category_id` e a limpeza da coluna antiga são a mesma
> migration.

### Combinados: a folha da parede mora aqui

Pedido do usuário (09/12/2026): as regras da casa — "os Combinados", que até
então viviam num HTML solto (`~/Documents/Combinados da Casa/combinados.html`)
só pra imprimir — passam a morar no Trombadário, que vira o acompanhador delas.
Castigo deixa de ser em **dias** e passa a ser **minutos de tela**; ficar sem a
besteira dá prêmio.

**Onde cada regra mora** (cadastro em `/combinados` no painel e em
Configurações → Combinados no app, como toda coisa do pai):

- **No tipo** (`TrombadiceCategory`): a escada — `first_minutes` na 1ª vez,
  `+step_minutes` por repetição até o degrau `steps`, nunca acima de
  `cap_minutes`, e a contagem zera depois de `reset_days` sem repetir — e o
  prêmio por `reward_weeks` semanas sem ela (`reward_minutes` e/ou
  `reward_text`). Zero continua sendo o desligado.
- **No filho** (`ScreenRules`, uma linha por filho): quanto ele tem por dia
  (videogame + celular), de onde o desconto sai primeiro, se o que não coube
  passa pro dia seguinte (e por quantos dias), o teto do bônus no fim de semana
  e desde quando tudo vale.
- **Na casa** (`GeneralReward`): prêmio por semanas sem **nenhuma** besteira.

A conta da escada é `app/combinados.py` (`minutos_da_vez`, `escada`), e a API
manda a escada pronta no `ladder` do tipo: nenhum cliente refaz a conta.

- **A folha impressa sai do painel** (`/combinados/folha`), montada do que está
  cadastrado, inclusive o "Como funciona" (`como_funciona`: a regra de repetição
  da maioria vira a frase principal, quem difere vira exceção agrupada). Assim o
  papel e o app nunca discordam. O app não imprime — impressora é coisa de
  computador.
- **A entrada da folha antiga foi um import, não migration**
  (`python -m app.importar_combinados arquivo.json`, rodado à mão por
  `docker exec`). Migration que decide as regras de uma casa decidiria pela casa
  dos outros. Rodar de novo é seguro: atualiza por nome, troca os prêmios gerais
  e **desativa** (nunca apaga) os tipos que não estão no arquivo — anotação velha
  continua nomeada pelo tipo dela.
- **O saldo de tela é calculado, não medido.** Não existe integração com tempo de
  uso do celular nem do videogame: o Trombadário diz quanto ele **deveria** ter,
  a partir das regras e do que foi registrado.
- **Os dias de castigo continuam no banco**: castigo antigo foi dado com eles, e
  o que já foi dado não se recalcula. Saíram da API e das telas.

### Desconto de tela: a besteira custa minutos, e o saldo é calculado

`models.ScreenPenalty`, `app/desconto.py`. Registrar a anotação grava o desconto
(`criar_desconto_automatico`), no mesmo commit, pela API e pelo painel —
exatamente onde antes nascia o castigo em dias, que **não nasce mais**.

- **A vez** (`vez_da_besteira`) caminha as anotações daquele filho e tipo: sobe a
  cada repetição e volta pra 1 depois de `reset_days` dias limpos no meio (sete
  dias limpos zeram, seis não). Não conta anotação futura, nem de antes do
  `since` da regra de tela, nem a própria (`ignorando=`, o mesmo cuidado de
  antes). Os minutos saem de `minutos_da_vez`.
- **Os minutos e a vez são gravados**, não recalculados: mudar a escada só vale
  daqui pra frente. Quem conserta é Corrigir.
- **O desconto cai no dia em que é registrado** (ou no da besteira, se for
  futura). Se valesse no dia da besteira, a mentira de ontem anotada hoje não
  custaria nada — ontem já passou. Mesma lógica do castigo em dias, que começava
  agora.
- **Perdoar, corrigir, excluir**: as três de sempre, nos dois lugares. Perdoar é
  `forgiven_at` (com Desfazer), corrigir mexe em minutos e dia, excluir apaga.
- **O saldo** (`saldo_do_dia`) é calculado na leitura: base do dia (videogame +
  celular) menos os descontos do dia e o que veio de ontem, tirando primeiro de
  onde a regra manda, depois do outro, e do bônus por último. O que não coube
  passa pro dia seguinte até `carry_max_days` dias seguidos zerados; o resto cai.
  Por isso a conta caminha desde o primeiro desconto, e não olha só o dia.
- **O filho só vê o de hoje**, cortado no servidor: `/api/hoje`
  ignora `dia` e `child_id` vindos dele, e `/api/screen-penalties` devolve só os
  de hoje que valem. Os dois carimbam `seen_at`, como toda leitura do filho.
  `/api/unseen` conta `descontos_novos` (só de hoje), com canal próprio
  `desconto_v1`.
- **`trombadice_id` é CASCADE**, numa tabela nova — sem a armadilha do modo batch.
  Mas a armadilha passa a valer **pela `trombadices`**: uma migration em modo
  batch nela apagaria todos os descontos.
- **Castigo em dias saiu de vez** (ver "Escopo"): sem rota, sem tela. No painel
  `/` é o Hoje e "Descontos" ocupa o lugar de "Castigos".

### Prêmios: o progresso é calculado, o prêmio ganho é gravado

`app/premios.py`, `models.EarnedReward`. Cada tipo com prêmio (e cada prêmio
geral) conta dias limpos desde o `since` da regra de tela; a cada bloco de
`reward_weeks` semanas sem aquilo, ele ganha.

- **Todo trecho limpo vale, não só o último.** Os blocos que fecharam entre uma
  besteira e outra contam, mesmo que ninguém tenha aberto o app no dia (ou o
  servidor estivesse fora — que foi o caso, sete semanas parado).
- **O progresso é calculado; o prêmio atingido é gravado** na primeira leitura
  que o vê (`registrar_premios`, chamado por `/api/premios`, `/api/hoje` e o Hoje
  do painel). É escrita dentro de leitura, como o `visto`, e idempotente pela
  `UniqueConstraint(child_id, origin, reached_on)`. Gravado com minutos, texto e
  nome daquele momento: besteira anotada depois com data antiga **não tira de
  volta** o prêmio, e mudar o prêmio do tipo só vale pro próximo.
- **Anular, não apagar.** Apagado, a próxima leitura gravaria de novo — a conta
  continuaria dizendo que foi ganho. `canceled_at` (com Desfazer) tira do bônus e
  da lista de "a entregar".
- **Entregue** (`delivered_at`, com Desfazer) é só pro prêmio que não é tela
  (o iFood): o de minutos entra sozinho no saldo. Os não entregues aparecem
  sempre pro pai, por mais velhos que sejam.
- **O bônus de tela começa a valer no 1º fim de semana depois de ganho**
  (`bonus_do_dia`): até `weekend_bonus_cap` por dia, sábado primeiro, o que não
  coube no sábado vai pro domingo e **nada se perde**: o que não coube no fim de
  semana vai pro seguinte, até acabar (pedido de 09/12/2026). Ganho no domingo começa no
  domingo. No saldo ele é o último a ser comido pelo desconto.
- **Tipo pausado não corre prêmio** (férias: "Aprontar na escola" não faz
  sentido). Pausar é o `is_active` de sempre — some da hora de anotar e da lista
  de prêmios. Retomar grava `active_since` = hoje, e o prêmio daquele tipo conta
  dali: sem isso, a volta das férias despejaria de uma vez os prêmios das semanas
  em que a besteira nem valia. O que já foi ganho continua ganho.
- **`since` em branco vira hoje** (API, painel e import): sem começo, a conta
  partiria da criação da conta e despejaria meses de prêmio.
- **`premios_novos` só conta o que já foi gravado**: o poller não grava nada,
  então o aviso (`premio_v1`, som próprio) sai na passada seguinte a alguém abrir
  o Hoje. Abrir a lista carimba visto em **todos** os não vistos, não só nos que
  couberam nela — senão um prêmio velho ficaria "novo" pra sempre.

### Editar o que já foi cadastrado

Só o pai, e isso não é botão escondido: todo `PATCH` da API exige `AdminUser` e
o painel inteiro é `AdminWeb`. No painel, editar **reaproveita o formulário de
cima** (`?editar={id}`) em vez de abrir página nova — formulário separado seria
um segundo lugar para lembrar de mexer.

Duas coisas que não se editam, de propósito:
- **`author_id`** — quem cadastrou continua sendo quem cadastrou. Corrigir um
  "machou" que era "machucou" não é assumir o registro do outro.
- **`User.username`** — é o login. Trocar trancaria a criança para fora sem
  aviso nenhum. O nome de exibição, esse sim.

### "Visto pelo filho" acontece sozinho, na leitura

`Trombadice.seen_at`, `ScreenPenalty.seen_at` e `EarnedReward.seen_at`, nulo =
ainda não viu. Requisito do
usuário, literal: **"tem que ser automático, sem o filho precisar dizer que
viu"**. Não existe botão, e nem chamada extra que o app precise lembrar de
fazer — quem carimba é `app/visto.py`, chamado pelas próprias leituras do filho.

- **Instante e não booleano**: "viu" sem "quando" não responde a pergunta que o
  pai faz de verdade, que é se ele viu antes ou depois de alguma coisa.
- **Idempotente, primeira vez é que vale.** Abrir o app de novo não reescreve o
  carimbo — senão "visto às 20h" viraria a hora da última olhada.
- **Só conta de filho marca, e só o que é dele.** O pai conferindo a lista não
  marca nada; se marcasse, o campo deixaria de responder o que ele pergunta.
- **O carimbo e a tela têm que concordar sobre o que foi mostrado.** `/api/hoje`
  carimba só os descontos de hoje, que é o que a tela dele mostra; carimbar o
  que não apareceu faria o campo responder outra coisa.

> **É escrita dentro de um GET**, o que normalmente é errado. Vale aqui porque
> não há cache nem prefetch entre app e servidor (a leitura só acontece com a
> tela aberta), a escrita é idempotente, e a alternativa — o app avisar depois
> de mostrar — depende de cada tela nova lembrar de avisar, e a que esquecer
> vira uma mentira silenciosa para o pai. **Se algum desses três deixar de
> valer, revisar.**

### Notificação é local, só em casa, e cada tipo tem canal e som próprios

Sem FCM e sem relay auto-hospedado: o escopo pedido foi **só quando o celular
está na rede de casa**, o que dispensa qualquer infraestrutura externa. Um
`PeriodicWorkRequest` do WorkManager (15 min, o piso oficial) pergunta ao
servidor o que mudou e o Android notifica localmente.

**`GET /api/unseen` é a única leitura do sistema que não marca nada como visto.**
Todas as outras marcam de propósito (ver acima), e é exatamente por isso que o
poller não pode usá-las: ele consumiria o "não visto" antes da pessoa abrir a
tela de verdade, e o carimbo mentiria pro pai.

**O som é propriedade do `NotificationChannel`, não da notificação** — então
"um som por tipo" é obrigatoriamente "um canal por tipo". Daí caem duas coisas:

- **`/api/unseen` tem um campo por canal** (besteira, desconto, prêmio). Somados,
  não daria pra saber em qual canal avisar.
- **Cada categoria vira uma notificação própria, com id próprio.** Juntar tudo
  numa linha só (como era na v1.1.0) tocaria um som só.

> **Canal criado não se edita.** O Android trata som e importância como imutáveis
> depois que o canal existe e **ignora em silêncio** qualquer tentativa de
> mudá-los — só quem usa consegue, nas configurações do sistema. Por isso o id
> carrega sufixo de versão (`desconto_v1`): **trocar o som exige id novo**, senão
> quem já tem o app instalado continua ouvindo o antigo pra sempre. A v1.1.0
> deixou um canal `novidades` sem som próprio, que hoje é apagado no lugar, junto
> com os canais das funções que saíram em 09/12/2026.

**Os sons são sintetizados, não baixados** (`tools/gerar_sons_de_notificacao.py`)
— mesma escolha da barra do Hoje ser desenhada em vez de imagem importada. Nenhuma
licença de áudio pra rastrear, arquivos de ~20 KB, e o timbre fica ajustável num
script legível em vez de num binário sem procedência. O script é determinístico:
rodar de novo não suja o diff.

**O baseline só avança quando a notificação de fato saiu.** Guardar a contagem
nova mesmo sem ter avisado (por permissão negada, por exemplo) faria aquele item
**nunca mais** notificar: a contagem pararia de "subir" em relação ao guardado.
Foi um bug real da v1.1.0.

> **A entrega não é instantânea, e isso é do mecanismo.** Com o piso de 15 min
> mais Doze e a gestão de bateria dos fabricantes, o aviso pode demorar bem mais
> com o celular ocioso. Celular que marque o app como "restrito" na bateria
> simplesmente não recebe.

### Relatório conta em Python, sobre dia local

`routers/reports.py`. Nada de `GROUP BY date(occurred_at)`: o banco guarda UTC e
o agrupamento que interessa é por dia **local** — no Brasil, tudo que acontece
depois das 21h cairia no dia seguinte. `app/periodo.py` faz essa tradução num
lugar só, pro fuso não voltar a ser decidido em cinco lugares.

O volume é o de uma casa, algumas centenas de linhas por ano. Se um dia virar
dezenas de milhares, é aqui que se mexe.

Duas escolhas de leitura que não são acidente: a série diária **inclui os dias
zerados** (sem eles a sequência limpa, que é a notícia boa, some do gráfico), e a
média é sobre **os dias que tiveram alguma coisa** — dividir por 30 num mês com
duas trombadices dá 0,07 e não diz nada.

### O painel web é só do pai — e isso é segurança

`app/web/`, Jinja2 + HTMX servidos pelo mesmo FastAPI. Zero Node, zero build
step, mesma imagem.

**Conta de filho não entra**, nem com token válido forjado no cookie: toda rota
web passa por `require_admin_web`. O motivo é concreto — navegador tira print à
vontade e não existe `FLAG_SECURE` na web. Deixar o filho entrar por aqui
anularia o bloqueio de captura do app. Ele recebe uma página explicando que o
acesso dele é pelo celular.

**Autenticação por cookie, não Bearer**: navegador não manda `Authorization` em
navegação normal. O mesmo JWT vai num cookie `HttpOnly` + `SameSite=Strict`
(`Secure=False` porque é HTTP na LAN). A API continua Bearer pro Android — mesmo
token, dois transportes.

> **CSRF**: a defesa é `SameSite=Strict`, sem token de double-submit. O serviço
> não é roteável de fora e `SameSite=Strict` impede qualquer site externo de
> disparar um POST autenticado. **Se um dia isso sair da LAN, revisar.**

Nada de CDN: CSS próprio e HTMX vendorizado em `app/web/static/`. O ZimaOS pode
estar sem internet e a página tem que abrir do mesmo jeito.

**O calendário só deixa clicar em dia que tem coisa**, e respeitando os outros
filtros: com "agressão" ligado, só acende dia que teve agressão — acender um dia
vazio levaria a uma lista vazia, e acender um dia sem agressão seria mentira.
Dia sem registro é `<span>`, não link, e a cor diz isso antes do clique.

Os filtros de anotação e de desconto são o **mesmo bloco** (`_filtros.html`):
as duas telas fazem as mesmas perguntas. Ele vive dentro do `<div>` que o
HTMX troca e herda de lá o `hx-target`; quem inclui passa o `url()`. Montar
endereço no template vira sopa de `if` com um `&` esquecido em algum ramo, então
isso é feito em Python (`_construtor_de_url`).

**Filtro troca só a lista, nunca a página inteira.** Os `<a>` de filtro têm
`href` **e** `hx-get`: sem JavaScript o link funciona como sempre, com ele só o
`#lista-*` é trocado. Não é enfeite — como navegação normal, o filtro recarregava
a página e apagava o que já estava digitado no formulário acima (era um bug
relatado). O cabeçalho não entra na troca, então quem depende do endereço atual
precisa vir junto por `hx-select-oob` (é o caso do `#tema-next`).

**Claro e escuro com `light-dark()`, uma cor em um lugar só.** Cada variável é
declarada duas vezes: o valor claro puro e depois o `light-dark(claro, escuro)`.
Navegador que não conhece a função descarta a segunda linha e fica no claro — a
página não quebra, só não escurece. Um bloco `@media` separado obrigaria a manter
duas listas de cores em sincronia na mão. O alternador do topo só muda
`color-scheme`; sem escolha feita, quem manda é o sistema.

> **Cor que carrega texto ou delimita campo precisa dos dois valores, e
> `tests/test_contraste.py` cobra isso.** Acento de tema único parece inofensivo
> porque passa no tema em que foi olhado — o teal das conquistas entrou com o tom
> cru do mockup (`#40a4a1`), dava 8,3:1 no escuro e **2,9:1 no claro**, como
> texto e como borda do cartão. Ninguém viu porque quem cadastrou a primeira
> conquista estava no escuro, e o app Android já tinha o par certo
> (`ConquistaTeal`/`ConquistaTealDark`) — a web é que herdou errado. O teste lê o
> `:root`, resolve os `light-dark()` e refaz a conta nos **dois** temas. Par novo
> que vá para a tela entra na tabela dele; o que não entrar, ninguém mede.

Duas armadilhas de contraste que não são cor da paleta e por isso escapam de
qualquer revisão de variável:

- **`opacity` para esmaecer texto.** O dia sem registro no calendário era
  `--ink-soft` a 55%, o que dá 2,4:1 no claro e 3,0:1 no escuro — e o calendário
  é quase todo feito desses dias. Quem separa o dia que tem coisa já é a pílula
  (fundo, borda e negrito), então o esmaecimento só custava legibilidade.
- **`::placeholder` não segue o tema sozinho.** O Chrome pinta um cinza fixo
  (`#757575`), que dá 3,2:1 sobre o card escuro. Tem regra própria no CSS, com
  `opacity: 1` por causa do Firefox, que aplica 0.54 por cima.

> **`TZ` no compose não é enfeite.** O `<input type="datetime-local">` manda a
> hora que a pessoa digitou **sem fuso nenhum**, e o servidor cola o dele. Em UTC
> — o padrão do container — o campo "Quando" abre 3h à frente e o que é cadastrado
> pela web é **gravado 3h errado**. A imagem já tem `tzdata`; basta a variável.

### A configuração começa no backend, pelo navegador

Enquanto não existe **admin ativo**, o servidor está em modo setup e toda rota
web redireciona pra `/setup`, que cria a conta do pai. Criada, `/setup` some.

- A condição é derivada do banco (`app/setup_state.py`), **não** de uma flag em
  disco — flag dessincroniza e ou tranca o dono pra fora, ou reabre o assistente
  num app já em uso.
- **Não existe seed por `.env`.** Ele só fazia sentido enquanto um humano
  escrevia o arquivo por SSH; instalado pela loja do CasaOS ninguém vê um `.env`.
- **`SECRET_KEY` é gerada e guardada no banco** na primeira subida
  (`app/server_identity.py`), pelo mesmo motivo. Env sobrescreve se você quiser.
  Um default fixo faria toda instalação do mundo assinar token com a mesma chave.
- `GET /api/health` expõe `setup_required` pro app não oferecer um login que
  ninguém consegue passar.

### Sem cache local — isso é segurança, não simplicidade

O app não grava evento nenhum em disco. Não tem Room, não tem cache de
resposta. Busca da API e mostra loading/erro.

Isso começou como "evitar abstração prematura", mas virou requisito: é o que
garante que, quando o gate bloqueia, não existe dado no aparelho pra vazar.
**Não adicionar cache offline sem revisitar a regra de "só em casa" acima.**

### Atualização automática pelo GitHub Releases

Pedido do usuário (09/12/2026), no mesmo desenho do Casshole: o app é side-load,
nenhuma loja atualiza ele. `update/AppUpdateCoordinator`, chamado pela
`MainActivity` **toda vez que o app vem pra frente** (`STARTED`), descobre a última release,
compara com o `BuildConfig.VERSION_NAME` e, se for mais nova, **baixa o APK
sozinho** em `cacheDir/updates/`. Antes de oferecer, confere o pacote e se o
`versionCode` é maior. **Instalar é um toque** (aviso no topo do Hoje e das
Anotações, ou Configurações → Sobre), porque instalar update do próprio app mata o processo, e
fazer isso sem aviso fecharia o app no meio do uso.

- **Não é no `Application.onCreate()`**, como foi até a v1.9.0. O WorkManager
  acorda o processo em segundo plano a cada 15 min, então o "cold start" quase
  nunca era alguém abrindo o app: a procura tinha horas, ou falhou sem rede e
  nunca era refeita, e o aviso morava nas Anotações, que não é onde o app abre.
  Em dia, só pergunta de novo depois de 1h; falhou, pergunta na próxima abertura. A instalação é pelo
`PackageInstaller`, e com `UPDATE_PACKAGES_WITHOUT_USER_ACTION` o Android 12+ não
pede confirmação depois que o usuário liberou "instalar apps desconhecidos" pro
Trombadário, uma vez, pelo diálogo do próprio sistema.

- **É a única saída do app pra internet, e não passa pelo gate de casa — de
  propósito.** O gate protege os dados da família; o GitHub não recebe dado
  nenhum (pergunta qual é a versão e baixa um APK público), e o cliente HTTP é
  outro, sem o token e sem o endereço do servidor.
- **Não usa `api.github.com`.** A API libera 60 requisições por hora **por IP**
  sem login, e a casa inteira sai por um IP só, junto com todo app que consulta
  o GitHub — o limite já estava estourado no dia em que isto foi testado. Em vez
  disso lê o redirect documentado de `github.com/.../releases/latest` (302 para
  `.../releases/tag/vX.Y.Z`, sem rascunho nem pré-release) e baixa de
  `.../releases/download/vX.Y.Z/trombadario-vX.Y.Z.apk`, o nome que o
  `release.yml` dá. Mudar o nome do APK lá quebra a atualização.
- **Build local não procura nada**: sem tag, a versão é `0.0.0-dev`, que não é
  SemVer. E o Android recusa APK assinado com outra chave, então build debug
  nunca "atualiza" pra release (a tela explica e manda desinstalar). O caminho
  completo de instalação só se prova com uma release assinada instalada — a
  keystore só existe no CI. O resto (descobrir, baixar, validar, aviso, diálogo
  do sistema) foi testado no emulador com um debug carimbado de versão antiga
  (`./gradlew assembleDebug -PversionName=0.0.1`).
- **A primeira versão com isto tem que ser instalada na mão** nos celulares; dali
  em diante elas chegam sozinhas.

### Screenshot bloqueado

`window.setFlags(FLAG_SECURE, FLAG_SECURE)` no `onCreate` da `MainActivity`
— API oficial do `WindowManager`, vale pro app inteiro. Bloqueia captura de
tela, gravação de tela, `adb shell screencap`, e apaga o thumbnail do app na
lista de recentes.

- **Ligado em todos os build types, inclusive debug.** Sem escape hatch: o
  requisito é "impossibilitar", e o APK debug é justamente o que vai pro
  celular.
- **Consequência prática, pra não estranhar depois**: screenshot do emulador
  sai **preta**. Isso não é bug. A evidência de teste manual no PR passa a
  ser descrição do fluxo + trecho de `./dev.sh logs`, não print.
- **Limite honesto**: não impede alguém fotografar a tela com outro celular.
  Não existe defesa Android pra isso.

### `child_id` no evento desde o v1

Mesmo com um filho só. Sem ele, um segundo filho depois vira migration de
dados chata. O filho só enxerga eventos com o `child_id` dele — checado no
backend, não na query do cliente.

### Navegação: `NavigationBar` padrão, não a barra flutuante do Casshole

O Casshole tem uma `FloatingNavigationBar` própria no slot
`floatingActionButton` do `Scaffold`. Aqui usamos o `NavigationBar` do
Material3 no slot `bottomBar` — é o componente oficial e não havia pedido de
visual específico. A barra só aparece nos destinos de aba; telas filhas
(detalhe, formulário) usam a altura toda e a seta de voltar.

Transições do `NavHost`: slide + fade de 220ms configurado **uma vez** nos
parâmetros do `NavHost` (vale pra todas as rotas, não repetir por
`composable()`). Tocar numa aba sempre leva pra raiz dela, sem
`saveState`/`restoreState` — restaurar reabriria uma tela filha que o usuário
já tinha deixado.

### Injeção de dependência manual (`AppContainer`)

Sem Hilt. O grafo é pequeno (3 stores + repositório + gate) e a orientação
oficial do Android é começar assim. `viewModelFactory { }`
(`ui/ViewModelFactory.kt`) é a ponte pro `viewModel()`, que exige uma factory.

### O feed recarrega no `ON_RESUME`, não no `init` do ViewModel

`LifecycleEventEffect(Lifecycle.Event.ON_RESUME)` em `FeedScreen`. O ViewModel
sobrevive à navegação pro formulário e pro detalhe, então carregar só na
construção deixava o feed desatualizado depois de cadastrar, editar ou excluir
— bug observado ao vivo (o evento entrava no servidor e a lista continuava
"Nada registrado ainda").

### Nav bar: três abas; o resto mora em Configurações

**Hoje · Anotações · Ajustes**, iguais pros dois papéis — o que muda é o
conteúdo, não a estrutura. O Hoje vem primeiro e é onde o app abre: é a pergunta
que o app existe pra responder. O resto do pai mora em Configurações: Contas,
Frases, **Combinados** (as besteiras com o que custam e premiam) e Relatório.

A aba **Hoje** responde uma coisa só, e responde grande: quanto de tela sobrou
hoje, e de onde (videogame, celular, bônus, o que veio de ontem). Embaixo, os
descontos do dia. O número vem pronto de `/api/hoje` — o app não soma nada. O
filho vê sem botão nenhum; o pai escolhe o filho, perdoa, corrige e exclui.

### i18n: só português

Diferente do Casshole (PT/EN/ES). É um app familiar de uso privado; três
idiomas seriam trabalho sem uso. Strings continuam **nunca hardcoded** —
sempre `res/values/strings.xml` via `stringResource`, pra não custar caro
adicionar idioma depois.

## Convenções de código

- **Código em inglês** — identificadores (classes, funções, variáveis, nomes
  de arquivo, pacotes) e comentários. Texto de UI é em português e vive em
  `strings.xml`.
- **Comentários só quando explicam um "porquê" não óbvio** — uma invariante
  escondida, um workaround, um comportamento que surpreenderia quem lê. Não
  comentar o óbvio.
- **Sem abstração prematura.** Duplicação pequena (2-3 linhas) é aceitável;
  extrair componente compartilhado só quando o mesmo bloco não-trivial
  aparece em 2+ lugares de verdade.
- **Composables repetidos em 2+ telas vão pra `ui/components/`.**

## Fluxo de trabalho (git) — GitFlow

Mesmo fluxo do Casshole. Duas branches de longa duração:

- **`develop`** — branch de integração, **default branch no GitHub**. Todo
  trabalho do dia a dia (`feature/*`, `fix/*`) nasce daqui e volta via PR.
- **`main`** — reflete o que foi de fato buildado/instalado no celular. Só
  recebe merge via `release/*` ou `hotfix/*`, **sempre squash**.

### Mensagens de commit e PR: Gitmoji + Conventional Commits

```
<tipo>: <emoji> <descrição>
```

Ex: `feat: ✨ gate de rede de casa`, `fix: 🐛 token expirado não deslogava`.

**O tipo vem antes do emoji, não depois**: `mathieudutour/github-tag-action`
calcula o bump com regex ancorada no início da string (`^feat:`, `^fix:`) —
um emoji na frente quebra a detecção.

| Tipo        | Emoji | Quando usar                                      |
|-------------|-------|--------------------------------------------------|
| `feat:`     | ✨    | funcionalidade nova                               |
| `fix:`      | 🐛    | correção de bug                                   |
| `docs:`     | 📝    | só documentação                                   |
| `refactor:` | ♻️    | reestrutura sem mudar comportamento               |
| `test:`     | ✅    | adiciona/corrige teste                            |
| `chore:`    | 🔧    | config, CI, tooling, dependências                 |
| `style:`    | 💄    | mudança visual/UI sem lógica nova                 |
| `perf:`     | ⚡️    | performance                                       |
| `security:` | 🔒️    | correção de segurança                             |
| `revert:`   | ⏪️    | reverte um commit/PR anterior                     |

**Cuidado**: a string literal `BREAKING CHANGE` em qualquer lugar do corpo
do commit/PR é lida pela action como bump major de verdade, mesmo quando só
está sendo *mencionada*. Nunca escrever à toa.

**O título do PR `develop -> main` É o commit que a action vê** (squash
colapsa tudo num commit só) — precisa começar com `feat:`/`fix:`, nunca com
`release:` ou outro prefixo genérico, senão cai no `default_bump: patch`.

> **Duas armadilhas, as duas já pegaram, as duas dão o mesmo sintoma:** a tag
> sai `v0.0.1` (o `default_bump: patch`) em vez do bump que o título pedia.
>
> 1. **Merge commit em vez de squash.** Com `--merge` a mensagem que fica em
>    `main` é `Merge pull request #N from ...` e o título do PR se perde.
> 2. **Squash de um branch com um commit só.** O GitHub usa a mensagem *daquele
>    commit*, não o título do PR — então um branch de release com um `docs:`
>    dentro vira bump de patch, por mais que o PR se chame `feat:`.
>
> Blindagem contra as duas: `gh pr merge --squash --subject "feat: ..."`,
> passando o assunto na mão. **Conferir a tag depois** (`gh release list`) faz
> parte do release, não é opcional.

Passos, sem pedir confirmação a cada um:

1. `git checkout -b feature/nome-descritivo` a partir de `develop` atualizado.
2. Implementar, buildar (`./dev.sh build`), testar ao vivo no emulador.
   A suíte automatizada roda **só no CI**, nunca localmente.
3. `git add` arquivos específicos (nunca `-A` sem checar o `git status`).
4. `git push -u origin <branch>`.
5. `gh pr create --base develop` com corpo descrevendo a mudança + evidência
   do teste manual (descrição do fluxo + logcat — **não print**, ver
   `FLAG_SECURE` acima).
6. `gh pr checks <número> --watch`, depois `gh pr merge --squash --delete-branch`.
7. `git fetch origin --prune && git checkout develop && git pull`.

**Nunca fazer `git merge main` dentro de `develop`** — `develop` já contém
tudo que foi squash-mergeado pra `main`. A divergência que aparece no GitHub
é cosmética (squash quebra ancestralidade), não falta nada. Se o PR
`develop -> main` aparecer como não-mergeável, resolver num branch
descartável a partir de `develop`, mantendo o conteúdo de `develop` nos
conflitos, e squash-mergear esse branch.

## CI (GitHub Actions)

`.github/workflows/ci.yml` roda em todo PR e em push em `main`/`develop`.
`dorny/paths-filter` decide o que executa:

- **`backend-tests`** — `ruff check` + `pytest` (só se `backend/**` mudou).
- **`unit-tests`** — `./gradlew testDebugUnitTest` (sempre; custo baixo).
- **`instrumented-tests`** — emulador API 30, só se `android/**` mudou. Quando
  pulado, o GitHub reporta "skipped", que **conta como passou** pros required
  status checks (comportamento oficial de job condicional, não gambiarra).
  **Sem cache de snapshot do AVD** — mesma decisão do Casshole, onde a dança de
  dois boots bateu num bug real e o emulador nunca saía de "device offline".

Os testes instrumentados existem porque `EncryptedSharedPreferences` passa pelo
keystore do Android e o DataStore grava por `Context` — nenhum dos dois tem
caminho só-JVM que valha a pena fingir.

## Release automática

`.github/workflows/release.yml` roda em todo push em `main`:
`mathieudutour/github-tag-action` calcula o SemVer pelos Conventional Commits →
`assembleRelease` assinado e minificado (R8) → `softprops/action-gh-release`
publica `trombadario-vX.Y.Z.apk`.

**A versão do APK vem da tag**: o workflow passa `-PversionName=X.Y.Z` pro
Gradle, e o `versionCode` sai dela (`major×10000 + minor×100 + patch`, a mesma
conta do Casshole). Antes eram números escritos no `build.gradle.kts` e
"sincronizados" num commit depois de cada release — o APK publicado dizia ser a
versão anterior, o que tornaria a atualização automática impossível (ela compara
a versão instalada com a tag). Esses commits de sincronização não existem mais.
Build local sai `0.0.0-dev`.

### Keystore

`trombadario-release.jks` (PKCS12, alias `trombadario-release`, validade até
2053). **Nunca vai pro repo** (`*.jks` no `.gitignore`); vive como backup do
usuário fora do repo e como o secret `RELEASE_KEYSTORE_BASE64`, decodificado
num arquivo temporário só durante o job e apagado com `if: always()`.

Quatro secrets, criados manualmente pelo usuário (o assistente não pode criar
secrets): `RELEASE_KEYSTORE_BASE64`, `RELEASE_STORE_PASSWORD`,
`RELEASE_KEY_ALIAS`, `RELEASE_KEY_PASSWORD`.

**Perder a keystore = nunca mais publicar update assinado com a mesma
identidade** — só reinstalando do zero nos celulares.

`app/proguard-rules.pro` foi validado buildando `assembleRelease` de verdade e
rodando o APK no emulador: pareamento, login e o feed inteiro funcionam sob R8.
As regras que importam são as de kotlinx.serialization (a `.serializer()` do
companion é achada por reflexão — sem o keep, os DTOs falham **só em release**)
e as de Retrofit/Tink.

## Deploy (ZimaOS)

Servidor em `192.168.31.172` (DHCP — por isso a URL é configurável no app em vez
de compilada no APK), **porta 8090** no host. SSH com o usuário **`zimaos`**;
`sudo` lá pede senha, então nada que dependa de root sai de uma sessão nossa.

**Quem gerencia o container é o CasaOS, não um `docker compose` na mão.** Isso
mudou em 20/08/2026 e inverte o que dava certo antes:

- O compose que vale é `/var/lib/casaos/apps/trombadario/docker-compose.yml`, e
  ele é `-rw------- root` — ninguém além do root lê o arquivo em disco.
- O antigo `/DATA/AppData/trombadario/docker-compose.yml` foi **renomeado de
  propósito** pra `docker-compose.yml.NAO-USE-casaos-gerencia-agora`, com um
  `LEIA-ME.txt` ao lado. Rodar `docker compose up -d` naquele diretório **sobe um
  segundo container conflitante** na mesma porta.
- Continua valendo: **nunca `docker run` manual** — o CasaOS marca como
  "Legacy App".

Atualizar para uma imagem nova são quatro comandos:

```bash
export DOCKER_CONFIG=/tmp/dockercfg
docker pull ghcr.io/guimartins/trombadario:latest
curl -s -H "Accept: application/yaml" \
  http://localhost:80/v2/app_management/compose/trombadario \
  > /tmp/trombadario-compose.yml
casaos-cli app-management apply trombadario -f /tmp/trombadario-compose.yml
```

Cada desvio tem motivo, e quase todos foram descobertos batendo a cabeça:

- **`export DOCKER_CONFIG=/tmp/dockercfg` antes de tudo**, como sempre:
  `HOME=/DATA` não é legível e a descoberta de plugins do Docker CLI morre com
  "unknown command: docker compose".
- **`casaos-cli app-management update app` não serve.** Com a tag `latest` ele
  responde `app is up to date` mesmo havendo digest novo no registry — o check
  dele é contra a loja, não contra a imagem. Com `-f` estoura
  `500 - not found in app store`, porque este app foi instalado por compose
  próprio e não veio de loja nenhuma.
- **O compose se lê pela API do CasaOS**, que roda como root, já que o arquivo
  não é legível e `sudo` pede senha. O que a API devolve é o mesmo arquivo.
- **Reaplicar é verbatim, nunca reconstruído na mão.** O bloco `x-casaos`
  (ícone, `port_map`, `id`, descrições) não é enfeite: o que não for copiado
  igual some do app, e um app sem esses labels é exatamente o "Legacy App" que a
  regra acima manda evitar. Vale conferir com `--dry-run` antes.

O `./data` é bind mount de `/DATA/AppData/trombadario/data` e é **banco com dado
real** — sobrevive à recriação do container. Nada de `down -v` nem prune. Que o
banco continua o mesmo depois de atualizar se confere pelo `server_id` do
`GET /api/health`: ele mora no banco, então mudou = o banco foi trocado.

## Dev loop / testes

- `android/dev.sh <comando>`: `emulator`, `build`, `install`, `start`, `run`
  (build+install+start), `logs`.
- Reusa o AVD `money_hole_test` do Casshole — o nome é só do dispositivo do
  emulador, recriar não traz ganho.
- **Testes automatizados rodam só no CI.** Localmente a verificação é teste
  manual ao vivo no emulador. Ao implementar lógica de negócio, escrever o
  teste junto do código mesmo assim — ele roda depois, no PR.
- Backend local: `cd backend && python -m pytest`.
