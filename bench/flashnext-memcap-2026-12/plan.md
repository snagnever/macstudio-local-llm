# Flash-Next com `--max-memory 64G` em uma sessão de 256K — runbook (2026-12-08)

> **Status (2026-12-08): concluída. O limite de 64G não passa.** Resultado em [results/summary.md](results/summary.md).

**Pergunta:** com o limite de 64 GiB, uma sessão de 256K do driver diário libera memória sem ficar mais lenta?

A tabela n-gram (PLE) já fica no SSD. Com `--max-memory 64G`, o Splash também deixa parte dos experts no SSD. A
[splash161](../splash161-2026-11/results/etapa5-pressao.md) mediu esse limite com 3 sessões a 128K: cerca de 11% dos
experts ficaram no SSD, e o pico de memória wired ficou entre 71,6 e 72,1 GB. Uma sessão de 256K com o limite não foi medida.

## Braços

Os dois braços usam o `k2j`: Swift 1.5 `IQ4_XS` `0142554`, Splash 1.7.7, `--verify-rows auto`, contexto 262144,
effort `xhigh`, temperature 1.0. Só o limite muda.

| tag | braço | flag |
|---|---|---|
| `c<N>` | `k2j` (controle) | — |
| `m<N>` | `k2j64` | `--max-memory 64G` |

A ordem é `c m m c c m`: 6 boots, 1 rep por boot. O primeiro boot de cada braço roda os 5 cenários do `cache_probe`. Os
outros pulam o `middle_mutation`.

## Regra de decisão

O limite passa se todas as condições valem:

- pico de memória wired ≥ 8 GB abaixo do controle;
- `T_turno` ≤ 1,10 × o do controle;
- cold TTFT ≤ 1,10 × o do controle;
- gates do `summarize_driver.py` nos dois braços, com 3 boots por braço.

Se passar, `--max-memory 64G` vira uma opção para usar outro modelo ao lado do driver. A troca do launcher fica com o
usuário. Os pesos não mudam, então a campanha não roda a bateria de qualidade.

Se o servidor não subir com 64G, a fila termina. Um limite de 72G fica perto do uso sem limite e quase não libera memória.

## Execução

Tempo estimado: 1h30. **O driver na porta 8585 fica fora do ar durante a fila.** A fila não começa se houver outro teste
ou um request ativo no driver. Ela religa o driver no fim, também em caso de erro.

1. No MacBook, copiar a campanha para a worktree do rig. Os scripts compartilhados de lá (`d70b1b38`) são iguais aos daqui.

   ```bash
   rsync -a --exclude logs --exclude results bench/flashnext-memcap-2026-12 vitor@mac-studio:LocalProjects/macstudio-local-llm-stackupd/bench/
   ```

2. Iniciar a fila no rig.

   ```bash
   ssh vitor@mac-studio 'cd ~/LocalProjects/macstudio-local-llm-stackupd/bench/flashnext-memcap-2026-12 && mkdir -p logs && PATH=/opt/homebrew/bin:$HOME/.local/bin:$PATH nohup bash scripts/chain-memcap.sh > logs/chain.log 2>&1 < /dev/null &'
   ```

3. Quando o `logs/chain.log` mostrar `CHAIN-memcap: done` e `user server up`, copiar `results/` para o MacBook.
4. Escrever `results/summary.md` com a tabela de `compare.md` e, de `status.json`, a parte dos experts no SSD, a leitura
   do SSD e os gaps de decode. Atualizar o [card do Flash-Next](../../docs/models/qwen3.8-flash-next.md).

## Alternativa já medida em parte

A quantização GSQ-RCO `IQ3_S` usa 69,0 a 69,2 GB a 256K, com `T_turno` de 6,2 a 6,3 s. Os números são dos packs sem
recusa `z2h` e `z3h` na 1.6.1 ([swift-uncensored](../swift-uncensored-2026-11/results/etapa2-um-stream.md)). O pack original
da ukisai (`z0`, 83,7 GB) não está no rig, e a qualidade dele não foi medida.
