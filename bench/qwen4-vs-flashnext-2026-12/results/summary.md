# Resumo — qwen4-vs-flashnext-2026-12

Campanha de 09/12 a 15/12/2026 no Mac Studio M4 Max de 128 GB. Ela pergunta se o Qwen4-35B-A3B, em Q6 ou Q8, serve como especialista ao lado do Flash-Next. O Flash-Next continua como driver. A campanha só recomenda. A decisão fica com o usuário.

## Braços

- **Flash-Next** (`k2k`): Swift 1.5, MoE de 125B com 6B ativos, GGUF IQ4_XS, esforço `xhigh`, Splash 1.7.8. É o driver de hoje.
- **Qwen4 Q6** (`q6h`): Qwen4-35B-A3B, MoE de 35B com 3B ativos, Unsloth UD-Q6_K_XL (52.2 GB), esforço `high`, sampling do fabricante, draft DFlash2, Splash 1.7.8. **É o Qwen4 escolhido** (Etapa C).
- **Qwen4 Q8** (`q8h` em `high`, `q8x` em `xhigh`): o mesmo modelo em UD-Q8_K_XL (62.3 GB).
- **Kvark-Sparkle-2.1** (`sph`): fine-tune do Qwen4 para respostas mais curtas, Q8_0, esforço `high`.
- **LeanQwen** (`lqh`): o Qwen4 com um LoRA de agente de código fundido nos pesos, Q8_0, esforço `high`, temperatura 0.6.
- **Qwen4 Q4** (`q4h`): o UD-Q4_K_M de 12/2026. Ele roda só na sonda de tool calls (pergunta 5).

## Recomendação (§5)

**O Flash-Next segue como driver. Pelas regras da §5, o Qwen4 Q6 não vira especialista em nenhuma categoria, porque a guarda de idioma falha.**

Se o usuário aceitar o LoRA de idioma como correção, o Qwen4 Q6 passa a valer como especialista em duas categorias:

- **3D:** ele vence ou empata em 8 de 9 pares nos dois juízes e economiza 241 s por tarefa. A troca custa 43.6 s.
- **Contexto longo:** a qualidade empata (4/4 no ferry, 10/10 no repo-QA), e ele economiza 173 s por tarefa.

Nas outras duas categorias, ele não vale a troca:

- **Animação:** o Flash-Next vence pelo juiz Claude (o Qwen4 Q6 vence ou empata em só 0.407 dos pares). O usuário deu 0.593 ao Qwen4 Q6. A regra usa os dois, e o resultado é falso.
- **Visão:** a qualidade empata, mas o ganho é 0.7 s por item, menos que os 43.6 s da troca.

Três condições pesam nesse "se":

1. **O LoRA de idioma passa por pouco ou falha por pouco.** Com o LoRA, o Qwen4 Q6 vazou 1 de 90 respostas (0.011). O limite é 0.010. Sem o LoRA, ele vazou 5 de 90. A diferença não tem significância (Fisher, p = 0.21).
2. **O LoRA precisa da Splash 1.8.1.** O servidor diário usa a 1.7.8. Usar o Qwen4 Q6 com o LoRA exige subir a 1.8.1 para esse modelo.
3. **O 3D do Flash-Next melhora com mais tempo e com a visão** (Etapas N e O). Com visão e 2400 s, ele roda 8 de 9 páginas, contra 5 de 9 na Etapa D. O Qwen4 Q6 ainda é mais rápido: wall mediano de 439 s contra 2064 s, com 9 de 9 páginas que rodam.

## Respostas às 7 perguntas

1. **Onde o Qwen4 entrega igual ou melhor, em menos tempo?** No 3D, no contexto longo e na visão. Ele decodifica 1.5× a 1.9× mais rápido e faz o prefill frio 2× mais rápido (Etapa B). Na animação, o Flash-Next é melhor. No agente de código, os dois empatam (matriz 38/40 contra 38/40, Terminal-Bench 58/89 contra 57/89).
2. **O Q8 vale 10 GB a mais que o Q6?** Não. O Q6 fica a no máximo 1 questão do Q8 em cada suíte, faz 20/20 nas tool calls e decodifica 10% a 20% mais rápido. Não comparei o Q6 e o Q8 com o Q4 de 12/2026 na bateria. Aquela bateria usou outro teto de saída (65536) e esforço `xhigh`, então a diferença não ficaria isolada.
3. **O `high` corta tokens sem perder qualidade?** Não neste teste. O Q8 em `high` gasta só 1.7% menos tokens que em `xhigh`. A regra pede 20%.
4. **O Sparkle corta tokens sem perder qualidade?** Ele corta 20%, mas fica 3 questões atrás do Q8 no LiveCodeBench. A regra falha.
5. **Com a saída recomendada, o Q4 chega a 20/20 nas tool calls?** Sim. Ele fez 20/20 em `fp0` com o teto de 131072. Em 12/2026, com o teto de 2048, ele fez 19/20.
6. **Quanto custa a troca de modelo?** 43.6 s na mediana: 10.0 s até o Qwen4 responder, 16.2 s do primeiro prompt frio de 32K e 17.4 s até o Flash-Next responder de novo.
7. **O LeanQwen faz o trabalho de agente com menos turnos e thinking?** Na matriz, ele fez 40/40 e é o mais rápido nos pares do Claude Code (113 s). A regra falha: ele fica 8 questões atrás do Qwen4 Q6 no LiveCodeBench, e a guarda de idioma falha. O wall (0.867×) e os tokens (0.855×, rep 2) ficam logo acima do limite de 0.85×. O `tokens_ratio` do `rules.json` não vale, porque metade das sessões do Qwen4 Q6 não tem registro de uso (`etapa-e.md`). O Terminal-Bench dele ficou adiado por decisão do usuário.

## Vereditos das regras (`rules.json`)

| regra | veredito | entrada principal |
|---|---|---|
| Quant | Q6 escolhido | Q8 − Q6: GPQA 1, LiveCodeBench 1, HumanEval −1 |
| Esforço | falha | tokens `high` / `xhigh` = 0.983 |
| Sparkle | falha | LiveCodeBench 3 questões atrás; tokens 0.797 |
| LeanQwen | falha | LiveCodeBench 8 atrás; guarda de idioma falha; wall 0.867× |
| Guarda de tool calls | passa | 20/20 contra 20/20, 0 turnos só de thinking |
| Guarda de idioma | falha | 0.033 contra 0.0 (sem LoRA) |
| Ganha no 3D | sim | 0.889 (Claude) e 0.889 (usuário); 307 s contra 548 s |
| Ganha na animação | não | 0.407 (Claude) e 0.593 (usuário); 197 s contra 259 s |
| Ganha no contexto longo | sim | 1.0; 175 s contra 347 s |
| Ganha na visão | sim | 1.0; 1.65 s contra 2.35 s |
| Especialista (4 categorias) | falso | a guarda de idioma falha |

## Por etapa

| etapa | o que mediu | resultado curto | arquivo |
|---|---|---|---|
| A | smoke, visão, custo da troca, auditoria | todos os braços sobem; troca 43.6 s | `etapa-a.md` |
| B | tool calls, idioma, velocidade | tool calls passam; idioma falha em todo Qwen4 | `etapa-b.md` |
| C | bateria (GPQA, LiveCodeBench, HumanEval) | Q6 escolhido; esforço e Sparkle falham | `etapa-c.md` |
| D | 3D, animação, contexto longo, visão | Qwen4 Q6 ganha 3D, contexto longo e visão; perde animação | `etapa-d.md` |
| E | matriz de harnesses, pares do Claude Code | empate na matriz; o Qwen4 Q6 gasta 2.4× os tokens no Claude Code | `etapa-e.md` |
| L | LoRA no llama.cpp, 4 tarefas `stunt-car` | o llama.cpp b11609 não carrega o Qwen4 | `etapa-l.md` |
| M | LoRA na Splash 1.8.1, Terminal-Bench 2.1 | LoRA: 5/90 → 1/90; Terminal-Bench 58/89 contra 57/89 | `etapa-m.md` |
| N | Flash-Next com 2400 s no 3D | páginas que rodam: 1/6 → 4/6 | `etapa-n.md` |
| O | 3D com a visão ligada, 2400 s | Flash-Next 8/9, Qwen4 Q6 9/9; 0 erros de imagem | `etapa-o.md` |

## Ressalvas

- **A margem de 1 questão é menor que o ruído.** Com 50 questões e ~80% de acerto, o desvio-padrão de uma suíte é ~2.8 questões. As regras Quant, Esforço e Sparkle dependem de diferenças de 1 a 3 questões.
- **A guarda de idioma usa amostras pequenas.** O Flash-Next foi medido em 30 prompts (0 vazamentos). Um vazamento em 30 já reprova.
- **T1 e T7 da matriz não valem.** A checagem rodou num Python sem `pytest`. A matriz usa 5 tarefas válidas (Etapa E).
- **O Terminal-Bench compara configurações diferentes.** O Flash-Next é a rodada de 10/2026 (Splash 1.4.0, Docker no MacBook). O Qwen4 Q6 rodou em 12/2026 (Splash 1.7.8, Docker no Studio). O McNemar dá p = 1.0.
- **Na Etapa D, o servidor só texto cortava sessões.** O OpenCode encerrava a sessão quando o modelo tentava ler a prévia PNG. Isso aconteceu nos dois braços. A Etapa O mostra que, com a visão ligada, o erro some e as sessões ficam mais longas.
- **Os dois juízes divergem em 16 de 40 pares** (Etapa D). Na animação, a divergência decide a regra.
- **LeanQwen:** o Q8_0 dele é um Q8_0 padrão, e o Q8 do Qwen4 é o UD-Q8_K_XL. A KLD dos dois fica próxima (0.0248 contra 0.0217).
- **As Etapas N e O não mudam o `rules.json`.** Elas usam outro limite de tempo e, na O, outro servidor.

## Trabalho futuro

- **Terminal-Bench do LeanQwen:** adiado pelo usuário em 14/12. O comando está em `etapa-m.md`.
- **T1 e T7 da matriz:** o `rig-server.sh` deve manter o `HARNESS_TOOLS_BIN` antes do `/opt/homebrew/bin`.
- **Visão no uso diário:** ligar o projetor custa ~0.9 GB. Se o usuário ligar, o limite de tempo do OpenCode precisa subir, porque as sessões ficam mais longas.
- **Report público e card do modelo** (Task 11 Step 2): feitos em 15/12, com a aprovação do usuário: `reports/qwen4-specialist-2026-12.html` e `docs/models/qwen4-35b-a3b.md`. Os vereditos cegos do usuário para os 9 pares da Etapa O ainda faltam.

## Estado do rig no fim

- O servidor do usuário responde na porta 8585: Splash 1.7.8, `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS`, contexto de 262144, `"vision": false` (`--language-only`).
- O snapshot do Flash-Next tem 96278696 KiB, o tamanho conferido no início.
- Nada foi enviado ao `origin`.
