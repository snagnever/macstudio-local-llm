# Smoke do Splash 1.9.2 a 32K (2026-12-26, 23:14)

`decide.py smoke`: **PASS**. Flash-Next Swift 1.5 `IQ4_XS`, tabela n-gram `Q8_0`, effort `xhigh`, um start. Este start não entra em nenhuma comparação.

| item | valor |
|---|---|
| tempo até o servidor responder | 33,4 s, no primeiro start da versão |
| pesos carregados | 12,5 s |
| custos de decode | medidos de 1 a 4 lanes, das 23:14:18 às 23:14:34, com a GPU fria |
| cold TTFT | 28,0 s para 27.302 tokens |
| decode quente | 120 a 132 tok/s |
| `identical` | `prompt_tokens` 27.302 e `cached_tokens` 27.296: os campos de `usage` têm o mesmo sentido de antes |
| respostas | 4 de 4 com as chaves certas, sem erro HTTP |
| pico de wired | 74,85 GB |
| swap Δ | 0 GB |

**Conferência com o `macmon`.** O `macmon` não mostra a memória wired, só a memória em uso. No pico, ele mostra 90,2 GB. O
`rig_state.py` dá 90,0 GB em uso (total menos livre) no mesmo momento. A diferença é de 0,2 GB.

**Observações:**

- O sensor da GPU mostra 3,9 °C quando a GPU está desligada em repouso. O valor não é real, mas a GPU passou 10 min com potência de 0 W.
- Outra tarefa, `artifact-server-macos-check` (build e testes de outro projeto), usou a CPU antes do smoke e nos últimos 12 s dele.
  Entre 23:14:18 e 23:14:34 a CPU estava quase ociosa, então a tabela de custos não foi afetada.
- A partir da parte A, `logs/macmon-*.jsonl` grava a potência e o uso da CPU a cada 5 s, para identificar um start com carga externa.
- A 1.9.2 reescreve o registro do pack em `~/Library/Application Support/Splash/models` ("the GGUF metadata adapter changed"). As duas
  versões usam essa pasta. Os arquivos de pesos não mudam.
