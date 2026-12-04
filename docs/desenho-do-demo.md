# Desenho do demo agent-steer-demo

O demo do artigo "Comando ou fluxo: como falar com um agente que está trabalhando"
mostra o padrão SSE + POST com um agente real (OpenAI `gpt-5-mini`, Responses API) e um
laço escrito à mão. O agente investiga um repositório fictício em memória atrás de uma
configuração de timeout. Depois que o modelo pede uma ferramenta, o laço espera ~2 s antes
de executá-la (a janela de decisão). Uma correção enviada por `POST /runs/{id}/messages`
entra em um de três pontos de injeção:

- antes da ferramenta: o laço pula a execução e o modelo decide de novo;
- depois da ferramenta: a correção vai junto com o resultado;
- no fim do turno: a run não termina, e o modelo recebe a correção (`end_of_turn`).

Cada evento desce pelo SSE com `id`, e `user.message.injected` traz o tempo de espera
medido. Interrupt, fila para depois do turno, persistência, várias réplicas e WebSocket
ficam fora da v1. O diagrama de sequência está em
[`desenho-do-demo-visual.html`](desenho-do-demo-visual.html).

## Termos

- **run**: uma execução do agente criada por `POST /runs`. No demo, uma run é um turno, do
  pedido inicial até a resposta final do modelo.
  *Evitar:* sessão, job, conversa.
- **correção**: mensagem que o usuário envia por `POST /runs/{id}/messages` enquanto a run
  está ativa.
  *Evitar:* prompt novo, mensagem em tempo real.
- **steer**: entrada da correção no turno em andamento, sem esperar o fim do turno.
  *Evitar:* interrupção, fila.
- **ponto de injeção**: lugar do laço em que as correções pendentes são drenadas, sob o
  lock da run, e anexadas ao input da próxima chamada ao modelo. São três:
  `before_tool`, `after_tool` e `end_of_turn`.
  *Evitar:* hook, callback.
- **janela de decisão**: espera forçada (~2 s, configurável) entre o modelo pedir uma
  ferramenta e o laço executá-la. Uma correção que chega nela faz o laço pular a execução.
  *Evitar:* sleep, delay da ferramenta.
- **tempo da ferramenta**: espera (~1 s, configurável) antes de executar a ferramenta.
  Uma correção que chega nela entra depois do resultado real (`after_tool`).
  *Evitar:* janela de decisão.
- **chamada pulada**: `function_call` que o laço não executou porque havia correção
  pendente antes da execução.
  *Evitar:* chamada cancelada, interrupt.

## Por quê

O reflexo comum é dizer que a conversa com o agente vai e volta e, por isso, precisa de
WebSocket. O que o usuário envia, porém, são comandos (correções), que cabem num POST; o
que desce é um fluxo, que cabe em SSE. O demo prova esse padrão com um agente real e um
laço escrito à mão, para que o ponto de injeção fique visível no código.

O Patrick quis ir além do steer documentado. Nas palavras dele (Q3): testar "a mensagem
do usuario entrar na próxima etapa, sem necessariamente executar a ferramenta", para ver
"se ele vai querer usar a mesma ferramenta e se muda os parametros", o que "evita executar
uma ferramenta sem necessidade".

## Já decidido no plano do artigo (não reaberto aqui)

Fonte: `plan.md` do artigo, seções "Demo" e "Estrutura".

- Stack: Python 3.14, FastAPI, `uv`; Ruff, mypy e pytest. O laço do agente é escrito à mão
  com o SDK do provedor, e os testes usam um modelo falso, sem rede.
- Rotas:
  - `POST /runs` devolve `run_id`, e o laço roda em segundo plano;
  - `GET /runs/{id}/events` é o SSE, com `id` em cada evento e retomada por
    `Last-Event-ID`;
  - `POST /runs/{id}/messages` recebe `{id, text}`, com o `id` gerado pelo cliente, e
    devolve 202 ou 409.
- Um lock por run, para não perder a correção que chega no fim do turno.
- Eventos do plano: `run.started`, `model.message`, `tool.called`, `tool.result`,
  `user.message.accepted`, `user.message.injected` e `run.completed`.
- Frontend: um único `index.html`, sem build, com `EventSource` e `fetch`.
- Sem WebSocket.

## Decisões travadas

### Q2. Tarefa: investigar um repositório fictício em memória

O agente recebe o pedido "onde o timeout HTTP é configurado? proponha mudar para 30 s" e
usa duas ferramentas, `list_files(dir)` e `read_file(path)`. O repositório tem uns oito
arquivos e dois lugares plausíveis para o timeout, `legacy/` e `services/`. A correção
típica é "o timeout que nos afeta é o dos jobs noturnos: olhe `legacy/`", e a troca de
rota aparece no argumento do próximo `tool.called`. Tudo fica em memória, sem disco e
sem rede, para o repositório público ser seguro de rodar. Com a Q5, os 2 s deixam de ser
o tempo da ferramenta e passam para a janela de decisão (ver Q3).

**Validado em 04/12 com 11 runs reais do `gpt-5-mini`:**

- Sem correção (6 runs), o modelo foi sempre para `services/` e nunca abriu `legacy/`.
  Por isso a correção típica mudou de "ignore `legacy/`" para a inversa: o usuário traz
  um contexto que o agente não tem.
- Com a correção para `legacy/` (5 runs), a rota mudou em todas, nos três pontos:
  - `before_tool` em 3 runs, com `waited_ms` de ~1.500 a 1.778;
  - `after_tool` em 2 runs, com ~500;
  - `end_of_turn` em 1 run, com 3.365, e a run continuou depois da primeira resposta.
- Nas runs com ferramenta pulada, o modelo não repetiu a chamada: seguiu a correção.

| Opção | Clareza para o leitor | Correção técnica | Risco | Custo por execução |
|---|---|---|---|---|
| **A. Repositório fictício (`list_files`, `read_file`)** | **good** | **good** | **mixed** | **mixed** |
| B. Planejar viagem (`search_flights`, `search_hotels`) | good | good | good | good |
| C. Saúde de serviços (`check_service`) | mixed | good | good | good |

- **B perdeu** por um critério que os eixos não medem. Nos quatro eixos ela empata ou
  vence A. Mas o artigo abre com a cena de um agente de código (Codex, Claude Code), o
  público já usou um, e A repete essa cena. B afastaria o demo do artigo.
- **C perdeu** em clareza: "pule o billing" muda menos a rota, e a diferença no SSE é
  pequena.
- **Ponto fraco aceito em A:**
  - risco: se o repositório for óbvio demais, o modelo acha a resposta em um passo e
    não sobra janela para a correção;
  - custo: mais passos significam mais tokens.

### Q3. A correção entra como mensagem do usuário e pode pular a ferramenta

O modelo pede uma ferramenta e o laço espera a janela de decisão. Se houver correção
pendente, o laço não executa a ferramenta e manda histórico + correção para o modelo
decidir de novo: a mesma ferramenta com outros parâmetros, ou outra. A correção entra
como item `{role: "user", content: ...}` no `input`, depois do resultado (real ou
sintético, ver Q4) da última chamada.

| Opção | Clareza para o leitor | Correção técnica | Risco | Custo por execução |
|---|---|---|---|---|
| A. `function_call_output` + mensagem do usuário no mesmo `input` | good | mixed | mixed | good |
| B. Correção dentro do `output` da ferramenta | poor | mixed | poor | good |
| C. Duas chamadas: resultado primeiro, correção depois | mixed | good | good | poor |
| **Resposta escolhida (texto): mensagem do usuário, podendo pular a ferramenta (A + ponto antes da execução)** | – | – | – | – |

- A resposta não foi uma das opções. Ela mantém de A a forma (mensagem do usuário no
  mesmo `input`) e acrescenta um ponto de injeção antes da execução. A resposta não foi
  avaliada nos eixos.
- **B foi descartada:** põe a voz do usuário dentro do resultado de uma ferramenta, a
  mesma mistura que abre espaço para prompt injection, e ensina o padrão errado.
- **C foi descartada:** atrasa a correção em uma chamada inteira, justamente o que o
  steer evita.
- **Ponto fraco aceito:** a documentação não confirma que a API aceita uma mensagem do
  usuário logo depois de um `function_call_output`. Resolvido em 04/12: chamadas reais
  confirmaram que a API aceita essa ordem (ver Fatos verificados), e o plano B não foi
  necessário.
- **Consequência para o artigo:** pular a ferramenta é desenho deste demo. Nenhuma fonte
  diz que o Codex ou o Claude Code façam assim. O comportamento documentado (Agent SDK) é
  a mensagem chegar quando as ferramentas terminam. Ver Threads em aberto.

### Q4. A chamada pulada recebe um `function_call_output` sintético

O `function_call` fica no histórico, seguido de um `function_call_output` com o mesmo
`call_id` e um texto como "não executada: o usuário enviou uma mensagem antes da
execução", e depois da mensagem do usuário.

| Opção | Clareza para o leitor | Correção técnica | Risco | Custo por execução |
|---|---|---|---|---|
| **A. Manter o `function_call` + saída sintética + mensagem do usuário** | **good** | **good** | **good** | **good** |
| B. Tirar o `function_call` e os itens de raciocínio do histórico | mixed | mixed | poor | good |
| C. Manter o `function_call` sem resultado | good | poor | poor | good |

- **A** é a melhor nos quatro eixos. Todo `call_id` tem resultado, o que não depende de
  a API tolerar uma chamada órfã. O modelo também fica sabendo por que a ferramenta não
  rodou.
- **B perdeu:** apaga do histórico algo que aconteceu e pode deixar itens de raciocínio
  soltos.
- **C perdeu:** provavelmente é recusada pela API. Isso não foi verificado (ver Fatos
  verificados).
- **Dúvida que fica:** se o texto sintético induz o modelo a repetir a mesma chamada. A
  captura de tela vai mostrar.

### Q5. Dois pontos de injeção: antes e depois da ferramenta

- **`before_tool`**: depois da janela de decisão, o laço drena o inbox sob o lock. Se
  houver correção, pula a ferramenta (Q4).
- **`after_tool`**: depois de executar a ferramenta, o laço drena o inbox de novo. As
  correções que chegaram durante a execução entram depois do `function_call_output` real,
  como mensagens do usuário.
- Os dois pontos usam o mesmo lock e a mesma função de dreno.
- A janela de decisão tem ~2 s e o tempo da ferramenta, ~1 s, os dois configuráveis.
  Sem o tempo da ferramenta, o `after_tool` nunca apareceria ao vivo: a ferramenta roda
  sem `await` entre os dois drenos, e num event loop só nenhum POST entra nesse
  intervalo. O ponto só seria exercitado nos testes. (Decidido na implementação, 04/12.)

| Opção | Clareza para o leitor | Correção técnica | Risco | Custo por execução |
|---|---|---|---|---|
| **A. Dois pontos (antes e depois)** | **good** | **good** | **good** | **good** |
| B. Só antes da execução | good | mixed | mixed | good |
| C. Ferramenta lenta e cancelável pela correção | mixed | mixed | mixed | good |

- **A** é a melhor nos quatro eixos. O artigo mostra lado a lado o steer documentado
  (junto com o resultado) e a variante de pular a ferramenta, cada um com um evento
  próprio.
- **B perdeu:** deixa a correção esperando sem motivo. Se o modelo responder direto
  depois da ferramenta, só o lock do fim do turno salva a correção.
- **C perdeu:** já é interrupt de ferramenta, que está fora da v1 (Q8).

### Q8. Interrupt fica fora da v1

O README e este documento registram onde o interrupt entraria. A seção 2 do artigo usa
`turn/interrupt` do Codex e `interrupt()` do Agent SDK como evidência.

| Opção | Clareza para o leitor | Correção técnica | Risco | Custo por execução |
|---|---|---|---|---|
| **A. Fora da v1** | **mixed** | **good** | **good** | **good** |
| B. Interrupt cooperativo (flag, para no próximo ponto) | mixed | poor | good | good |
| C. Interrupt real (cancela a task `asyncio` em curso) | good | mixed | mixed | good |

- **B perdeu:** mostraria um "interrupt" que não corta nada em andamento, o oposto da
  definição do artigo ("corta o que está em andamento"), e confundiria a distinção que o
  leitor deve aprender.
- **C perdeu:** traz cancelamento no meio de uma requisição HTTP e a questão do estado do
  histórico depois dele, o que pede outro capítulo.
- **Ponto fraco aceito em A:** clareza. O leitor não vê o interrupt rodando.
- **Como entraria depois:** C, como `POST /runs/{id}/interrupt`, sem mudar as rotas atuais.

### Q10. Estado da conversa: lista local reenviada a cada chamada

O laço mantém `input: list` e reenvia a lista inteira a cada chamada. Depois de cada
resposta, anexa nesta ordem:

1. o `response.output` inteiro, com os itens de raciocínio;
2. os `function_call_output`;
3. as correções.

Não usa `previous_response_id`. O parâmetro `store` fica no padrão (`true`).

| Opção | Clareza para o leitor | Correção técnica | Risco | Custo por execução |
|---|---|---|---|---|
| **A. Lista local** | **good** | **good** | **good** | **mixed** |
| B. `previous_response_id` | mixed | good | mixed | mixed |

- **B perdeu:** esconde o histórico no servidor da OpenAI, e um teste só pode conferir o
  pedaço novo do input.
- Com A, o modelo falso dos testes recebe exatamente a mesma lista, o que permite
  verificar a ordem sem rede.
- **Ponto fraco aceito em A:** custo. Reenviar tudo aumenta o tráfego, mas pelo guia
  oficial os tokens anteriores são cobrados como entrada nos dois caminhos.

## Escolhas de rotina

- **Q1. Modelo:** `gpt-5-mini` por padrão, na variável `OPENAI_MODEL` do `.env`, ao lado
  de `OPENAI_API_KEY`. É o modelo citado nos exemplos oficiais de tool calling junto com a
  regra dos itens de raciocínio. `gpt-6-luna` pode ser testado trocando a variável.
- **Q6. Teto de custo, três limites juntos:**
  - `max_output_tokens` por chamada, configurável (ex.: 2000);
  - no máximo 12 chamadas ao modelo por run, configurável; ao estourar, a run encerra
    com `run.completed` e motivo `max_steps`;
  - limite de orçamento no projeto da OpenAI (ex.: US$ 5), configurado pelo Patrick no
    painel e citado no README.
  - Sem contador de tokens no processo.
  - Estimativa, não medição: uns US$ 0,02 por run (~10 chamadas, ~30 mil tokens de
    entrada acumulados, ~5 mil de saída com raciocínio).
- **Q7. Medição:** `user.message.injected` traz:
  - `waited_ms`, de `accepted` até `injected`, medido com o relógio monotônico do
    servidor;
  - `point`, que vale `before_tool`, `after_tool` ou `end_of_turn`.

  Os dois aparecem no SSE e na tela. Não há estatística nem script de N runs.
- **Q9. Nome do repositório:** `agent-steer-demo`, o mesmo da pasta.
- **Q11. Chamadas em paralelo:** `parallel_tool_calls: false`, no máximo uma chamada de
  ferramenta por resposta. A janela, o pulo e a injeção valem para essa chamada.

## Decorrências (derivadas das decisões acima e do plano; conferir na implementação)

Estes pontos não foram perguntados. Saem do plano e das respostas acima.

### O laço, passo a passo

1. Chama o modelo com a lista local.
2. Anexa `response.output` à lista.
3. Se a resposta não tiver `function_call`, vai para o fim do turno (passo 9).
4. Emite `tool.called`.
5. Espera a janela de decisão.
6. **Ponto `before_tool`.** Drena o inbox sob o lock. Se houver correção:
   - emite `tool.skipped`;
   - anexa o `function_call_output` sintético;
   - anexa cada correção como mensagem do usuário e emite `user.message.injected`
     (`point: before_tool`);
   - volta ao passo 1.
7. Senão, espera o tempo da ferramenta, executa a ferramenta, emite `tool.result` e
   anexa o `function_call_output` real.
8. **Ponto `after_tool`.** Drena o inbox sob o lock e anexa as correções, emitindo
   `user.message.injected` (`point: after_tool`). Volta ao passo 1.
9. **Fim do turno.** Emite `model.message` e, sob o lock:
   - se houver correção, anexa, emite `user.message.injected` (`point: end_of_turn`) e
     volta ao passo 1;
   - se não houver, marca a run como encerrada e emite `run.completed`.
10. Cada chamada ao modelo conta para o limite de 12.

### Inbox e lock

- Várias correções pendentes entram todas, na ordem de chegada, uma mensagem do usuário
  cada.
- `POST /runs/{id}/messages` toma o mesmo lock:
  - run ativa: guarda a correção, emite `user.message.accepted` e devolve 202;
  - run encerrada: devolve 409.
- **Idempotência (confirmada pelo Patrick em 04/12):** um `id` de correção já aceito
  devolve 202 de novo, sem duplicar, mesmo que a run já tenha encerrado. Um `id` novo
  numa run encerrada recebe 409. Motivo: a correção que chega no fim do turno pode ser
  aceita e usada, e a 202 se perder; um 409 no reenvio diria ao cliente que ela foi
  recusada.

### Eventos

- **Novo em relação ao plano:** `tool.skipped {call_id}`.
- **Campos novos:**
  - `run.started {task, window_ms, tool_ms}`: a página desenha as barras com esses tempos;
  - `user.message.injected {id, point, waited_ms}`;
  - `run.completed {status: completed | max_steps | failed}`, com `error` quando o laço
    levanta uma exceção, para os leitores do SSE não esperarem para sempre.
- O `id` do SSE é um inteiro crescente por run. Os eventos ficam numa lista em memória,
  e um `GET` com `Last-Event-ID` reenvia os que vieram depois desse id. Um
  `Last-Event-ID` inválido (não numérico ou negativo) recebe 422.
- Cada fluxo começa com `retry: 1000` (o campo `retry` da especificação): o navegador
  espera 1 s antes de reconectar, em vez de um tempo escolhido por ele.
- **Só para demonstração:** `POST /runs/{id}/drop-streams` (204) encerra os fluxos SSE
  abertos da run sem encerrar a run. O `EventSource` reconecta sozinho com
  `Last-Event-ID`, e o servidor reenvia só o que veio depois. Conferido em 04/12 com o
  modelo real: queda depois do evento 2, reconexão com `Last-Event-ID: 2`, eventos 3 a
  13 recebidos sem buraco nem repetição.

### Página

- Um único `index.html`, sem build, no branding do blog (Space Grotesk, monocromático),
  servido em `GET /`.
- Um listener por tipo de evento: eventos SSE com nome não chegam a `onmessage`.
- A página fecha o `EventSource` ao receber `run.completed`; sem isso, o navegador
  reconectaria a uma run encerrada. A especificação também permite o servidor responder
  204 para parar a reconexão; fica como nota para a seção de limites do artigo.
- `server.py` tem a `fake_app`, com um modelo roteirizado, para ver a página sem chave.
- O `run_id` vai para a URL (`/?run=<id>`). Um reload reabre a run com um `EventSource`
  novo, que não manda `Last-Event-ID`: o servidor reenvia todos os eventos desde o
  primeiro, e a página se refaz a partir deles. Os eventos vivem na memória do processo;
  se o servidor reiniciar, a página mostra "run not found".
- `user.message.accepted` traz `{id, text}`, para a página refazer os cartões de
  correção depois de um reload (e mostrar, numa segunda aba, a correção mandada pela
  primeira).

### Testes

O modelo falso recebe a lista de input e devolve respostas roteirizadas. Os testes
conferem:

- a ordem dos itens no input;
- o pulo da ferramenta;
- o 409 depois do fim;
- a correção que chega no fim do turno.

## Fatos verificados

Fontes: páginas oficiais da OpenAI em developers.openai.com, lidas em 04/12/2026 por um
subagente de leitura. A página de function calling veio parcialmente resumida depois de
~40 mil caracteres, e a referência de `responses.create` foi lida só até ~180 mil de
~561 mil caracteres.

- **Itens de chamada e resultado:**
  - a chamada de ferramenta é `{type: "function_call", call_id, name, arguments}`
    (`arguments` é string JSON);
  - o resultado é `{type: "function_call_output", call_id, output}`, com `output` string
    ou lista de partes.
- **Itens de raciocínio:** para modelos de raciocínio, "any reasoning items returned in
  model responses with tool calls must also be passed back with tool call outputs"
  (guia de function calling).
- **GPT-6 e Responses API:** o guia diz que GPT-6 Astra e GPT-6.1 Sol exigem a Responses
  API para tool calling.
- **Parâmetros:**
  - `parallel_tool_calls` tem padrão `true`;
  - `store` tem padrão `true`, e as respostas ficam guardadas por 30 dias;
  - `max_output_tokens` tem mínimo 16 e conta saída visível + raciocínio.
- **Cobrança com `previous_response_id`:** "all previous input tokens for responses in
  the chain are billed as input tokens" (guia de estado da conversa). As instruções de uma
  resposta anterior não passam para a próxima.
- **Preços padrão por 1M de tokens (entrada/saída):**
  - `gpt-5-mini`: 0,25/2,00;
  - `gpt-6-luna`: 0,10/0,50;
  - `gpt-4.1-mini`: 0,40/1,60;
  - `gpt-5-nano`: 0,05/0,40.
- **Verificado em 04/12 com chamadas reais ao `gpt-5-mini`** (a documentação não
  cobria estes pontos):
  - uma mensagem `role: user` logo depois de `function_call_output` no mesmo `input` é
    aceita, tanto com resultado real quanto com resultado sintético, e o modelo muda a
    chamada seguinte (nos dois casos, de `legacy/` para `services/`);
  - um `function_call` sem resultado é recusado com 400, "No tool output found for
    function call";
  - a saída de uma chamada de ferramenta traz um item `reasoning` antes do
    `function_call`.
- **Codex e Claude Agent SDK** (do plano do artigo):
  - `turn/steer` do Codex acrescenta input ao turno ativo;
  - no Agent SDK, uma mensagem enviada durante as ferramentas chega ao modelo quando elas
    terminam.

## Riscos

- **O comportamento do modelo pode mudar com outra versão.** A cena depende de o modelo ir
  primeiro para `services/` e seguir a correção para `legacy/`, como nas 11 runs de 04/12
  (ver Q2). Os dois riscos anteriores, o texto sintético levar o modelo a repetir a
  chamada e o repositório ser óbvio demais, não se confirmaram nessas runs.
- **A janela de decisão e o tempo da ferramenta somam ~3 s por chamada de ferramenta,**
  então uma run de 6 ferramentas leva uns 18 s a mais. É proposital para o demo, mas o
  artigo deve dizer que é artificial.
- **Com `store` no padrão,** as respostas ficam 30 dias na OpenAI. Os dados são fictícios,
  mas o README deve dizer isso.
- **O lock vale para um processo só.** Com várias réplicas, o inbox precisa ser
  compartilhado; isso está fora do escopo e vai para os limites do artigo.
- **A estimativa de custo por run não foi medida.**

## Adiado

Nenhuma pergunta foi adiada. O interrupt foi decidido fora da v1 (Q8). Ele volta se o
artigo precisar mostrar o interrupt rodando, e então entra como cancelamento real (Q8-C).

## Threads em aberto

Nenhuma. O plano do artigo foi ajustado em 04/12 para incluir:

- a variante antes da ferramenta, como escolha do demo;
- os eventos novos;
- a lacuna da documentação da OpenAI.

A idempotência depois do fim da run foi confirmada (ver Decorrências).
