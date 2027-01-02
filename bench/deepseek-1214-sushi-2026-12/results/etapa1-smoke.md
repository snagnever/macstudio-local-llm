# Smoke (2027-01-01, 21:35 a 21:38)

DeepSeek-V4.1-Flash-1214 com experts exatos (`exact`), effort `high`. `decide.py smoke`: saída 0. É uma partida só, então o ruído não foi medido.

| medida | valor |
|---|---|
| carga, pelo log do Sushi | 53 s |
| memória wired: antes, depois da carga e pico | 2,9, 98,4 e 98,7 GB (limite 118) |
| crescimento na carga | 95,6 GB |
| menor memória livre | 11,7 GB |
| aumento do swap | 0 GB |
| prompt frio de 2.677 tokens | primeiro token em 6,4 s; prefill de 415 tok/s; decode de 43,5 tok/s |
| turno com 2.675 de 3.756 tokens em cache | primeiro token em 3,8 s; decode de 48,6 tok/s |
| sessão de 4 chamadas de ferramentas | certa |
| cache de experts | 256 de 384 experts por camada, 83,8 GB |

## Conferência à mão

- **Sonda:** o TTFT, os tokens e o acerto do cache são iguais aos do log do Sushi (43,0 tok/s no log contra 43,5 na sonda).
- **Sampling:** o log mostra `temp=1.00, top_p=1.00, top_k=0` em cada pedido. Ele não mostra o `min_p`.
- **Effort:** o `high` vale 75 numa escala de 1 a 100, é o padrão do modelo e não tem teto de tokens, pela documentação da 2.0.0. O log
  só mostra `thinking=true`.
- **Pensamento:** vem em `reasoning_content`, separado da resposta.
- **Limite de 300 s do Sushi:** conta só o tempo sem token depois do prefill, pelo código da 2.0.0. Um prefill longo não é cortado.

## Diferenças em relação ao plano

- O Sushi escolheu um bloco de prefill de 4.096 tokens. O plano esperava 2.048. A campanha não passa a flag, então é o padrão.
- O prompt curto tem 2.677 tokens, e não cerca de 4 mil.
- **O Sushi corta loops sozinho.** Ele fecha um pensamento em loop (`[loop-recover]`) ou termina a resposta (`[loop-stop]`). O texto então
  não termina com o loop, e a regra do plano não o vê. O `decide.py` agora lista esses cortes, para leitura à mão. A regra não mudou.
- Na sessão de ferramentas, o cache não teve acerto em nenhum turno. Cada pedido força uma ferramenta, e o começo igual (553 de 569 tokens) ficou
  antes do ponto que o Sushi guarda. O teste de velocidade não força ferramentas, e lá o cache funcionou.
