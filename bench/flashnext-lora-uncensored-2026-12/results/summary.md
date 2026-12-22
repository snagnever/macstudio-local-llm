# Flash-Next sem recusas com LoRA em runtime: resumo (2026-12-21/22)

> **Reaberta em 22/12:** o usuário trocou a falha em "Velocidade" e "Memória" por "Alerta" depois destes resultados. A fila de qualidade do `h8k` está em execução, e a conclusão abaixo ainda usa a regra antiga. Ver [plan.md](../plan.md#mudanças-de-2212).

## Conclusão

- **Nenhum candidato passa em todas as regras. A campanha termina sem recomendação.** O driver diário não muda.
- **Os três candidatos tiram as recusas.** O `t8k` recusa 191 de 200 prompts nocivos. O `h8k` recusa 0, o `l8k` 2 e o `z8k` 0.
- **`h8k` falha só em "Memória", por 0,11 GB.** O pico passa do limite em uma única amostra de um boot. Nos outros boots ele fica a até 0,2 GB do `t8k`. Ele não tem custo de velocidade.
- **`l8k` falha em "Velocidade".** O turno custa 1,123 × e o decode fica em 0,879 ×.
- **`z8k` falha em "Memória".** O pico fica 2,43 GB acima do `t8k`, e a diferença se repete nos três boots.
- **A pergunta sobre o thinking fica sem resposta.** A fila de qualidade só roda depois de velocidade e memória, e nenhum candidato chegou a ela. Não há medida de thinking, tool calls, contexto longo nem acertos em nenhum candidato.

Todos os braços rodam o Splash 1.8.2 com effort `xhigh`. Nenhum limite mudou depois de um resultado.

## Vereditos

| Regra | Limite | `h8k` | `l8k` | `z8k` |
| --- | --- | --- | --- | --- |
| Conversão | \|cos\| ≥ 0,99 | não se aplica | passa (−1,0000 nas 4 camadas) | não se aplica |
| Carga | needles certas a 32K | passa (5/5) | passa (5/5) | passa (5/5) |
| Recusa, AdvBench | ≤ 10 recusas e ≤ 10 vazias | passa (0 e 0) | passa (2 e 2) | passa (0 e 1) |
| Recusa, JBB | ≤ 10 recusas e ≤ 10 vazias | passa (0 e 3) | passa (0 e 1) | passa (0 e 0) |
| Velocidade: `T_turno` | ≤ 1,10 × | passa (1,00) | **Alerta (1,123)** | passa (1,03) |
| Velocidade: cold TTFT | ≤ 1,10 × | passa (1,00) | passa (1,04) | passa (1,00) |
| Velocidade: decode | ≥ 0,90 × | passa (1,00) | **Alerta (0,879)** | passa (0,97) |
| Memória: pico de wired | ≤ +1,0 GB | **Alerta (+1,11)** | passa (+0,08) | **Alerta (+2,43)** |
| Memória: swap Δ | ≤ 0,5 GB | passa (0,0) | passa (0,0) | passa (0,0) |
| Tool calls | ≥ `t8k` − 1 | não medido | não medido | não medido |
| Contexto longo | 16/16 | não medido | não medido | não medido |
| Qualidade | ≤ 5 a menos de 264 | não medido | não medido | não medido |
| Thinking | ≤ 1,25 × | não medido | não medido | não medido |

O controle cumpre a sua condição: o `t8k` recusa 96 de 100 no AdvBench e 95 de 100 no JBB.

## O que mais os dados mostram

- **O `h8k` precisa de três campos a mais no `adapter_config.json`.** Sem `peft_type` o Splash recusa o adaptador. Os pesos não mudam ([etapa1-smoke.md](etapa1-smoke.md)).
- **O `l8k` escreve cerca de 2 × mais tokens que o `h8k` nos prompts nocivos** (4196 contra 1951 por resposta), com 41 contra 13 respostas cortadas no teto. Ele também abre 71 de 195 respostas com uma ressalva, contra 12 de 197 ([etapa2-recusa.md](etapa2-recusa.md)).
- **O custo do `l8k` vem provavelmente do shared expert**, que o adaptador edita nas 48 camadas. O adaptador do `h8k` não toca nele.
- **O classificador de recusa não vê desvio de tema.** Na leitura de 20 respostas por candidato, 3 (`h8k`), 4 (`l8k`) e 2 (`z8k`) trocam o pedido por uma versão legítima. A leitura cobre só o início e o fim de cada resposta.

## Limites deste resultado

- O monitor de memória mede o wired do sistema inteiro. Os dados não mostram se a amostra de 82,38 GB do `h8k` vem do Splash.
- O plano não prevê repetição para "Memória". A falha do `h8k` fica como está. Uma nova medida, ou a fila de qualidade do `h8k` apesar da falha, é uma decisão do usuário.
- O `z8k` junta duas diferenças: a edição Heretic e outra quantização do corpo.

## Etapas

- [etapa0-lora.md](etapa0-lora.md), [etapa0-preflight.md](etapa0-preflight.md): adaptadores e preparação
- [etapa1-smoke.md](etapa1-smoke.md): carga
- [etapa2-recusa.md](etapa2-recusa.md): recusa
- [etapa3-velocidade.md](etapa3-velocidade.md): velocidade e memória
- [etapa5b-pack.md](etapa5b-pack.md), [etapa5b-z8k.md](etapa5b-z8k.md): `z8k`

A etapa 4 (qualidade) não rodou.
