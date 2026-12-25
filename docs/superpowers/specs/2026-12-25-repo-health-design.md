# Proposta: simplificar o repo

> Data: 2026-12-25. Estado: aprovada pelo dono em 2026-12-25. Esta versão curta substitui a proposta de oito etapas, que
> está no histórico do git (`2cc3d89c`).

O dono trabalha sozinho e abre muitos PRs. Cada item é um PR pequeno com uma boa descrição, sem especificação nem plano
separados.

## O que fazer, em ordem

1. **CI.** Feito nos PRs 133 e 135. O workflow `tests` roda as suítes e as checagens das páginas em Linux e não bloqueia
   merges. Só o `gitleaks` é obrigatório na `main`.
2. **Uma só resposta para "qual modelo eu uso?".** `docs/official-drivers.md` é a única fonte.
   - `docs/local-llm-reference.md` ainda indica modelos do LM Studio. Eles passam a "medido, fora de uso". Ficam no
     arquivo um link para os drivers e as instruções de cliente que ainda valem.
   - Em `docs/models/README.md`, só um modelo dos drivers oficiais leva a marca "DAILY DRIVER".
   - `docs/testing-plan.md` recebe um aviso de documento histórico. Ele não muda de lugar.
3. **Remover os submódulos.**
   - Incorporar `tools/local-llm-bench-m4-32gb` com `git subtree add --squash`, no mesmo caminho, com o `LICENSE` dele.
   - Tirar `tools/local-llm-bench`, sem uso novo desde julho. O fork tem um commit próprio (`d3bfbf5`): copiar o
     resultado do `agents-a1-xl` para `bench/agents-a1-xl/results/`. O `README.md` traz o comando que clona o fork.
   - Corrigir no mesmo PR os trechos do `AGENTS.md` e do `README.md` que falam dos submódulos.
   - **Risco:** o `.venv` do avaliador fica dentro do submódulo no rig. Antes do `git pull`, movê-lo para fora e rodar
     `git submodule deinit`. Não fazer durante uma campanha.
   - Não apagar os forks: os commits antigos deste repo apontam para eles.
4. **Limpeza.** O dono aprova a lista exata antes de cada exclusão.
   - Ramos remotos e worktrees que já entraram na `main`. Conferir antes os arquivos ignorados e os worktrees em uso.
   - Worktrees com edições: `heuristic-cori-30580a`, `ngram-q8-learnings` e `splash-primary-driver`.
   - Commits sem merge: `docs/agents-rig-sessions` e `report/flashnext-base-vs-swift-2026-11`.
   - `vendor/web-search-mcp`, depois de conferir a configuração das duas máquinas.
   - `generated_images/`, quatro PNGs não versionados na raiz.
   - Seis campanhas com o status `unknown`, 4 links quebrados em `docs/models/deepseek-v4-flash/` e a licença (MIT).
5. **Portas do rig.** Os scripts `serve-*` escutam em `0.0.0.0`, e o roteador os acessa sem chave. Isso vem da leitura
   dos scripts, sem teste no rig.
   - Verificar, só com leitura, quais portas respondem pela rede local.
   - Mudar o padrão para `127.0.0.1` e publicar a porta com `tailscale serve`. Todo aparelho do Tailscale mantém o
     acesso; a rede local perde.
   - Medir a latência antes e depois. Combinar com o dono o horário para reinstalar e reiniciar os servidores.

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
