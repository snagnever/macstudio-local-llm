# Longtail-SWE no Docker do Studio — validação com o agente `oracle` (pedido do usuário, 15/12)

Rodada de 15/12, 16:12 a 17:07, no Mac Studio. Só o agente `oracle`, que aplica a solução de referência (`gold.patch`) e roda os testes. Nenhum modelo rodou. O servidor da porta 8585 (Splash 1.7.8 com o Flash-Next) ficou no ar e não recebeu pedidos.

**Resultado: 8 de 10 tarefas passam. As 2 que falham (Elixir e Julia) falham por emulação, nas duas tentativas. O tempo médio de testes é 246 s por tarefa (98 s na mediana). A rodada de 60 tarefas é viável no Studio, se antes passar uma triagem com o `oracle` e se as tarefas de Elixir e Julia ficarem de fora.**

## Configuração

- **Dataset:** `longtail-swe/longtail-swe@latest`, que o registro do harbor resolve para a versão **1.1.0** (revisão 2, hash `ae541b836c71a9140dc904ffa5fb0404698c5d39b703d3f77f62e37b1ec72a41`, publicada em 2026-11-16). São 202 tarefas, release `longtail-swe-202-v1`, split `hard`. A revisão 1 é a 1.0.0. O registro não tem revisão 3. A "v1.2" do README do repositório não está no harbor.
- **Harbor:** 0.8.0. Comando: `harbor run -d longtail-swe/longtail-swe@latest -a oracle -i '*<tarefa>' -n 1 --no-delete -o <pasta>`.
- **Imagens:** cada tarefa usa uma imagem pronta `docker.io/swerebenchv2/<tarefa>@sha256:…`, fixada por digest, para `linux/amd64`. Não há build: o Dockerfile da tarefa só faz `FROM` da imagem e `WORKDIR`.
- **Docker:** Docker Desktop, engine 29.7.2, VM `aarch64` com 16 CPUs.
- **Emulação:** a VM registra o Rosetta e o qemu para x86_64. Um container `amd64` de teste mostrou `/run/rosetta/rosetta` nos mapas de memória, então os containers rodam no **Rosetta**. Não mudei essa opção.
- **Memória da VM:** o valor original era 4096 MiB. Subi para 12288 MiB (11.7 GiB) antes da rodada, sem nenhum container em uso, e voltei para 4096 MiB no fim. O arquivo de configuração voltou aos valores originais.
- **Guarda de memória:** um amostrador gravou a memória livre do Studio (páginas livres + especulativas) e a memória de cada container a cada ~6 s. Ele pararia a rodada abaixo de 8 GB. A memória livre mínima foi **11.84 GB**, e a guarda não disparou. A swap ficou parada em 0.81 GB.
- **Ordem:** primeiro a tarefa de Dart, para validar o comando, e depois as outras 9, uma por vez. Cada tarefa que falhou rodou uma segunda vez.
- Na primeira rodada (Dart), o harbor usou o padrão `--delete` e apagou a imagem da tarefa no fim. As outras 9 rodaram com `--no-delete`, e baixei a imagem do Dart de novo no fim.

## Por tarefa

| linguagem | tarefa | reward | pull da imagem | setup | testes | wall do harbor | pico de memória do container | falha |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Dart | `serverpod__skills-30` | 1.0 | 49 s | 1.4 s | 35.9 s | 50 s | 721 MiB | — |
| Elixir | `phenixdigital__phoenix_storybook-798` | 0.0 / 0.0 | 18 s | 1.5 s | 1.9 s / 2.1 s | 12 s / 12 s | 17 MiB | **emulação** (`Illegal instruction`, exit 132) |
| Erlang | `widgrensit__asobi-259` | 1.0 | 4 s | 1.0 s | 23.6 s | 35 s | 253 MiB | — |
| F# | `neftedollar__fslangmcp-43` | 1.0 | 30 s | 1.4 s | 24.5 s | 37 s | 1373 MiB | — |
| Haskell | `jacquescarette__drasil-5334` | 1.0 | 63 s | 1.6 s | 128.2 s | 141 s | 1203 MiB | — |
| Julia | `trixi-framework__trixi.jl-3023` | 0.0 / 0.0 | 63 s | 1.4 s | 203.1 s / 203.1 s | 215 s / 214 s | 3074 MiB | **emulação** (o cache nativo de pacotes não compila) |
| Kotlin | `openwallet-foundation__multipaz-1582` | 1.0 | 86 s | 1.2 s | 698.3 s | 715 s | 3180 MiB | — |
| OCaml | `jeong-sik__masc-22468` | 1.0 | 53 s | 1.5 s | 1048.0 s | 1061 s | 2521 MiB | — |
| Scala | `johnynek__bosatsu-1699` | 1.0 | 42 s | 1.2 s | 224.8 s | 237 s | 3728 MiB | — |
| Swift | `umputun__agterm-318` | 1.0 | 48 s | 1.3 s | 68.0 s | 81 s | 2414 MiB | — |

- "a / b" mostra a primeira e a segunda tentativa. Na segunda tentativa, a imagem já estava no disco (pull de 1 s).
- O "pull" é o `docker pull` antes do harbor. O "setup" é o `environment_setup` do harbor (subir o container). Os "testes" são a fase `verifier` do harbor. O agente `oracle` leva menos de 1 s.
- O pico de memória vem do `docker stats`, amostrado a cada ~6 s. Um pico curto entre duas amostras pode ficar de fora.
- Nas 8 tarefas que passam, todos os testes esperados passam (`exact_match`): por exemplo, 170 de 170 no OCaml e 50 de 50 no Dart.
- Nenhuma falha foi de pull, rede, memória ou timeout. O maior tempo de testes (OCaml, 1048 s) fica abaixo do limite de 3600 s do verifier.

## As duas falhas

**Elixir (`phoenix_storybook-798`).** O patch de referência e o patch dos testes aplicam limpos. O `mix test` compila a dependência `file_system` e morre com `Illegal instruction` (exit 132). Os 251 testes esperados não rodam. As duas tentativas são iguais. É uma instrução x86 que o Rosetta não executa, no runtime do Erlang/Elixir ou num binário nativo da imagem.

**Julia (`trixi.jl-3023`).** A Julia 1.12.6 compila 8 dependências e falha ao gravar o cache nativo do `REPL` e do `CodeTracking` (`Failed to precompile REPL`). O único teste esperado (`Test Type Stability`) não roda. As duas tentativas são iguais. Conferi fora do harbor, na mesma imagem:
- sob o Rosetta, a Julia vê a CPU como `westmere` (sem AVX);
- `using REPL` funciona com `--compiled-modules=no`;
- `Base.compilecache` do `REPL` falha igual.

A falha está na geração do cache nativo sob emulação. Não é memória (pico de 3.0 GiB em 11.7 GiB) nem timeout (215 s de 3600 s).

## Disco

As 10 imagens novas ficaram no disco, com 68.0 GB a mais no total do Docker (de 11.69 GB para 79.65 GB). A soma das imagens dá mais, porque camadas são compartilhadas: o Erlang e o Elixir dividem a base, e o pull do Erlang levou só 4 s.

| imagem | tamanho |
|---|---:|
| `openwallet-foundation__multipaz-1582` (Kotlin) | 18.1 GB |
| `jacquescarette__drasil-5334` (Haskell) | 14.3 GB |
| `serverpod__skills-30` (Dart) | 9.34 GB |
| `trixi-framework__trixi.jl-3023` (Julia) | 7.99 GB |
| `jeong-sik__masc-22468` (OCaml) | 7.45 GB |
| `umputun__agterm-318` (Swift) | 6.24 GB |
| `johnynek__bosatsu-1699` (Scala) | 6.17 GB |
| `neftedollar__fslangmcp-43` (F#) | 4.24 GB |
| `widgrensit__asobi-259` (Erlang) | 3.52 GB |
| `phenixdigital__phoenix_storybook-798` (Elixir) | 3.37 GB |

Também ficou a imagem `alpine:3` (13 MB, `amd64`), que usei para testar a emulação. Não apaguei nenhuma imagem nem container que já existia. O disco tem 963 GB livres.

## Resumo

| | valor |
|---|---|
| aprovadas | **8 de 10** (Dart, Erlang, F#, Haskell, Kotlin, OCaml, Scala, Swift) |
| falhas | 2 de 10, as duas de emulação no Rosetta (Elixir, Julia), nas duas tentativas |
| tempo médio de testes | 246 s por tarefa nas 10 (281 s nas 8 aprovadas); mediana 98 s |
| maior tempo de testes | 1048 s (OCaml) |
| pull médio | 46 s por imagem; 6 a 18 GB cada |
| pico de memória de um container | 3.7 GiB (Scala) |
| memória livre mínima do Studio | 11.84 GB, com o Flash-Next carregado e a VM em 12 GB |

## A rodada de 60 tarefas é viável?

**Sim, com três condições.**

1. **Triagem com o `oracle` antes.** Neste sorteio, 2 de 10 tarefas falham sem modelo nenhum. Numa rodada com modelos, essas tarefas dariam 0 para os dois braços e diluiriam a comparação. A triagem custa só o pull e os testes: cerca de 5 min por tarefa, ou ~5 h para 60.
2. **Elixir e Julia ficam de fora,** ou passam pela triagem uma a uma. A falha delas vem do runtime sob o Rosetta e não depende da tarefa. Testar com o qemu no lugar do Rosetta exige mudar uma opção do Docker Desktop, e não fiz isso. Clojure, Lua e R não entraram neste sorteio e não foram testadas.
3. **Disco e memória.** 60 imagens devem ocupar algo como 400 GB: estas 10 somaram 68 GB no disco, ou 6.8 GB por imagem já com as camadas compartilhadas. Isso cabe nos 963 GB livres. A VM precisa de 12 GB: com 4 GB, os containers de Kotlin e Scala (picos de 3.2 e 3.7 GiB) ficariam no limite. Com o Flash-Next carregado e a VM em 12 GB, a memória livre ficou acima de 11 GB.

Os testes não são o gargalo. O agente de cada modelo tem até 3600 s por tarefa, e os testes levam 4 min na média. A rodada de 60 com dois braços fica dominada pelo tempo dos modelos.

## Arquivos

- Logs: `logs/longtail/` (fora do git): `run.log`, `mem.jsonl`, os logs de pull e do harbor por tentativa, e as pastas `jobs-<tarefa>-a<N>/` com o `result.json` e a saída do verifier.
- Os scripts da rodada (amostrador e executor) ficaram fora do repositório, no scratchpad desta sessão. O comando do harbor está acima.
