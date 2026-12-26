> Current status: see [campaign.yaml](campaign.yaml).

> **Substituída em 26/12, antes de qualquer run.** As perguntas, os braços e as regras estão na parte B da [splash192-quick-2026-12](../splash192-quick-2026-12/plan.md).

# Velocidade do Qwen4 Q8 no Splash 1.8.2 e 1.9.2 — runbook da campanha (2026-12-23)

**Perguntas:**

1. Qual é a velocidade do slot 1 oficial do Qwen4 a 32K, 128K e 256K?
2. O Splash 1.9.2 reduz o cold TTFT desse slot sem perder velocidade de decode?

**Origem:** pedido do usuário de 23/12. A campanha espera a aprovação do usuário. Em 26/12, antes de qualquer run, o candidato mudou de 1.9.1 para 1.9.2.

## O que já se sabe

`T_turno` é a mediana do TTFT do `tool_turn` mais 512 tokens divididos pela mediana do decode quente.

| modelo e pack | effort | Splash | `T_turno` 32K | `T_turno` 128K | `T_turno` 256K | decode quente a 128K | cold TTFT a 128K |
|---|---|---|---:|---:|---:|---:|---:|
| Qwen4 base `UD-Q8_K_XL` | `high` | 1.7.8 | 3,8 s | 3,9 s | sem medida | 163 tok/s | 79 s |
| Qwen4 base `UD-Q6_K_XL` | `high` | 1.7.8 | 3,3 s | 3,4 s | sem medida | 199 tok/s | 80 s |
| Qwen4 base `UD-Q4_K_M` | `xhigh` | 1.7.7 | 3,4 s | 3,2 s | 3,5 s | 217 tok/s | 80 s |
| Flash-Next Swift 1.5 `IQ4_XS`, tabela Q8_0 (`t8k`, driver) | `xhigh` | 1.8.2 | sem medida | 5,8 s | 5,9 s | 119 tok/s | 158 s |

- **O que falta no Q8:** a faixa de 256K, o pico de wired e qualquer medida no Splash 1.8.2, que é a versão do slot oficial.
- **Q8 contra Q6 já tem resposta.** Os dois rodaram no mesmo Splash 1.7.8 e no mesmo effort. O Q8 é 13% mais lento no `T_turno` a 32K e 17% a 128K. Esta campanha não repete essa comparação.
- **Splash 1.9.0 (20/12) e 1.9.1 (21/12).** As notas da versão prometem prefill mais rápido no Qwen4. O exemplo delas é o Q8_0 com 131K tokens em um M3 Ultra, de 47,9 s para 44,2 s.
- **Risco no decode.** O relato incoai/splash#1371 mede, em um M4 Pro, prefill 5 a 9% mais rápido de 2K a 32K na 1.9.0 e aceitação menor do draft DFlash2. Outro usuário mede no mesmo relato decode 3,6% mais rápido com o `UD-Q5_K_XL`. Nenhum dos dois usa o Q8 nem um M4 Max.
- **Splash 1.9.2 (25/12).** O fabricante mede prefill 43% mais rápido no Qwen4 a 128K, mas num M5 Max e com o INT8 que só o M5 usa. A versão corrige uma regressão de decode no M3 e no M4 com `Q6_K`, `Q3_K` e `NVFP4`; o Q8 não está na lista. O `/status` passa à v9, e `timings.prompt_n` deixa de contar os tokens em cache ([release](https://github.com/incoai/splash/releases/tag/1.9.2)).
- **A 1.9.0 mudou as frequências RoPE** dos modelos e dos drafts. A saída pode mudar. Um resultado bom de velocidade não basta para trocar a versão do slot.

## Braços

| braço | Splash | papel |
|---|---|---|
| `q8a` | 1.8.2 | o slot 1 oficial, como `~/rig-drivers/serve-qwen4-35b.sh base` o serve |
| `q8b` | 1.9.2 | candidato; só a versão do Splash muda |

Os dois usam o pack `unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL` em `3260a77`, o draft `RadixArk/Qwen4-35B-A3B-Dflash2` em `cb9d9b2`, effort `high`, `--verify-rows auto`, uma requisição por vez e o sampling da Qwen (`temperature 1.0`, `top_p 0.95`, `top_k 20`, `min_p 0`, penalidades neutras).

**Fora do escopo:** Q6 e Q4 (já medidos), os slots 2 e 3, requisições simultâneas, `--persistent-cache`, `--state-format`, qualidade e Terminal-Bench.

## Medida

- **Sonda:** a `cache_probe` das campanhas anteriores, com os cenários `cold`, `identical`, `append` e `tool_turn`. O primeiro boot de cada braço em cada faixa roda também `middle_mutation`.
- **Boots:** 3 por braço e por faixa, na ordem `a b b a a b`. São 18 boots com uma repetição cada. O servidor novo a cada boot inclui a variação entre boots no resultado.
- **Intervalos:** 2 min entre boots e o `idle-gate.sh` de 10 min antes de cada faixa.
- **Registro por boot:** TTFT, decode, aceitação do draft, acerto do cache, needles, wired, swap e temperatura da GPU.

| etapa | conteúdo | tempo estimado |
|---|---|---:|
| 0 | instalar o Splash 1.9.2 ao lado do 1.8.2 (127 MB), se a [splash192-quick-2026-12](../splash192-quick-2026-12/plan.md) ainda não o instalou, scripts, testes e `--print` | o driver continua no ar |
| 1 | smoke do `q8b` a 32K | 5 min |
| 2 | 32K, 6 boots | 20 min |
| 3 | 128K, 6 boots | 30 min |
| 4 | 256K, 6 boots | 40 min |
| | três esperas de 10 min | 30 min |

O driver da porta 8585 fica fora do ar por cerca de 2 h nas etapas 1 a 4. A estimativa usa os tempos do Q8 a 32K e a 128K, os do Q4 a 256K e o intervalo entre os boots do `t8k`.

## Regras de decisão (fixadas antes do run)

As razões comparam a mediana dos 3 boots do `q8b` com a do `q8a`, em cada faixa.

| regra | passa se |
|---|---|
| **Validade** | zero erros HTTP, needles corretas e acerto do cache ≥ 0,90 nos cenários quentes, nos dois braços |
| **Memória** | pico de wired ≤ 110 GB e swap Δ ≤ 0,5 GB, nos dois braços |
| **Turno** | `T_turno` ≤ 1,05 × nas três faixas |
| **Decode** | decode quente ≥ 0,95 × nas três faixas |
| **Prefill** | cold TTFT ≤ 0,95 × a 128K e a 256K |

- **A pergunta 1 não tem limite.** Os números do `q8a` viram a referência de velocidade do slot 1.
- **O `q8b` passa em todas:** propor ao usuário uma campanha de qualidade do 1.9.2 (os benchmarks escolhidos na [benchmark-standard-2026-12](../benchmark-standard-2026-12/plan.md)) antes de trocar a versão do slot.
- **O `q8b` falha em "Turno" ou "Decode":** o slot continua no 1.8.2. Registrar a aceitação do draft para explicar a causa.
- **O `q8b` falha só em "Prefill":** o slot continua no 1.8.2, porque não há ganho que pague a troca.

**Limite do teste.** Três boots por faixa detectam diferenças perto de 5%, não de 1 a 2%. Se os boots de um mesmo braço variarem mais que 5% entre si, a regra dessa faixa fica inconclusiva.

## Execução

- **Rig:** Mac Studio M4 Max 128 GB.
- **Instalação:** `SPLASH_TAG=1.9.2 bash bench/flashnext-next-steps-2026-10/scripts/install-runtime.sh splash`, que grava em `~/.local/opt/qwen38/splash-v1.9.2/`. Conferir o SHA-256 da release (`1fd96f5e…`). O 1.8.2 não muda.
- **Driver do usuário:** a fila recusa o início se a porta 8585 tiver requisição ativa. Ela para o servidor e o religa em toda saída. Nunca alterar `~/rig-drivers/`.
- **Parar e esperar o usuário se:** o smoke falhar, o swap crescer mais de 2 GB, o wired passar de 118 GB ou o driver não voltar.

## Tasks

- [ ] **1. Scripts.** Aceitar `QF_SPLASH_TAG=1.9.2` no `run-candidate.sh`. Criar `scripts/run-arm.sh` (`q8a`, `q8b`) e `scripts/chain.sh`, com o amostrador de `/status` da flashnext-ngram-q8, adaptado à v9. Criar `scripts/decide.py` com as regras acima. Escrever testes para cada regra e para dados parciais.
- [ ] **2. Pré-voo.** Instalar o 1.9.2. Conferir com `--print` que os comandos dos dois braços só diferem no binário, e que o do `q8a` é igual ao do slot 1. Conferir disco, swap, porta 8585 e Docker. Gravar `results/etapa0-preflight.md`.
- [ ] **3. Fila.** Etapas 1 a 4, com commit dos resultados por etapa.
- [ ] **4. Resumo.** Escrever `results/summary.md`. Atualizar o card do Qwen4, `docs/official-drivers.md`, a página NemoChonk contra os drivers e `tools/reports/stacks.yaml`. Fechar o `campaign.yaml` e rodar `build.py`.
