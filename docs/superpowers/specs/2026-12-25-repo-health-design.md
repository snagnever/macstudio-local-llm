# Proposta: simplificar o repo

> Data: 2026-12-25. Estado: aprovada pelo dono em 2026-12-25. Esta versão curta substitui a proposta de oito etapas, que
> está no histórico do git (`2cc3d89c`).

O dono trabalha sozinho e abre muitos PRs. Cada item é um PR pequeno com uma boa descrição, sem especificação nem plano
separados.

## O que fazer, em ordem

1. **CI.** Feito nos PRs 133 e 135. O workflow `tests` roda as suítes e as checagens das páginas em Linux e não bloqueia
   merges. Só o `gitleaks` é obrigatório na `main`.
2. **Uma só resposta para "qual modelo eu uso?".** Feito. `docs/official-drivers.md` é a única fonte, e
   `docs/local-llm-reference.md` explica só como conectar um aplicativo. O guia antigo do LM Studio está em
   `docs/lm-studio-reference.md`, porque os cards citam os números dele.
3. **Remover os submódulos.** Feito no repo. `tools/local-llm-bench-m4-32gb` é um diretório normal, e
   `tools/local-llm-bench` saiu. O `README.md` traz o comando que clona o fork antigo.
   - Falta atualizar o checkout do rig e o do MacBook, com o roteiro que está no PR. Não fazer durante uma campanha.
   - Não apagar os forks: os commits antigos deste repo apontam para eles.
4. **Limpeza.** O dono aprova a lista exata antes de cada exclusão.
   - Ramos remotos e worktrees que já entraram na `main`. Conferir antes os arquivos ignorados e os worktrees em uso.
   - Worktrees com edições: `heuristic-cori-30580a`, `ngram-q8-learnings` e `splash-primary-driver`.
   - Commits sem merge: `docs/agents-rig-sessions` e `report/flashnext-base-vs-swift-2026-11`.
   - `vendor/web-search-mcp`, depois de conferir a configuração das duas máquinas.
   - `generated_images/`, quatro PNGs não versionados na raiz.
   - Feito: as seis campanhas com o status `unknown`, 4 links quebrados em `docs/models/deepseek-v4-flash/` e a licença
     (MIT). Duas campanhas passaram a `superseded` e quatro a `abandoned`; as quatro por inatividade, sem decisão registrada.
5. **Portas do rig.** Encerrado em 2026-12-25. O dono aceita que a rede local use o modelo sem chave, então os scripts
   `serve-*` continuam em `0.0.0.0`. Eles passam a aceitar o endereço `http://mac-studio:8585`, que dava erro 403.
6. **Controle dos pesos do rig.** Pedido do dono em 2026-12-25. O objetivo é saber, para cada peso, se ele foi testado,
   se está no disco e se pode ser apagado.
   - **Primeiro, o padrão.** Feito em 2026-12-25: a seção "Weights on the rig" do `AGENTS.md` e
     `tools/scripts/rig-weights.tsv`. O registro diz onde cada peso fica, com repositório, revisão, quantização, tamanho,
     campanha e estado. Um peso apagado sai do registro: não há o estado "apagado".
   - **Depois, o programa.** Feito em 2026-12-26: `tools/scripts/rig_weights_check.py`. Ele compara o disco com o
     registro e lista três casos: peso no disco sem registro, peso registrado que não está no disco e peso que pode ser
     apagado. Ele não apaga nada. Quem apaga é a skill `rig-disk-cleanup`, só com os códigos que o dono escolhe.
   - A primeira execução no rig, em 2026-12-25, achou 5 pesos sem registro: um modelo de embeddings e quatro LoRAs de
     campanha. Eles agora têm registro. A pasta `~/Downloads` não foi lida, por falta de permissão do macOS.

## O que saiu da proposta

- **Mover os scripts compartilhados para `tools/bench-lib/`.** Exige atalhos, uma checagem nova e um teste no rig. Os
  testes já avisam quando um script quebra outra campanha. Um script compartilhado novo nasce em `tools/`.
- **Criar o diretório `rig/`.** Só muda caminhos.
- **Dividir o `AGENTS.md`.** Cria mais arquivos para manter.
- **Exigir o check `tests`.** Bloqueava merges quando o GitHub não tinha uma máquina livre.
- **Tirar do CI as campanhas encerradas.** O CI inteiro leva cerca de 2 minutos.

## Ações que sempre esperam um "sim"

Exclusões, arquivamento dos forks, contribuição ao projeto original, mudanças nas configurações do GitHub e reinício dos
servidores do rig.
