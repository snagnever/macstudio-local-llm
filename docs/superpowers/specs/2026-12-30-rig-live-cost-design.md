# Custo nas comparações da página ao vivo — desenho

Data: 2026-12-30. Estado: aprovado pelo usuário em 2026-12-30.
Plano: [2026-12-30-rig-live-cost.md](../plans/2026-12-30-rig-live-cost.md).

Protótipo: [2026-12-30-rig-live-cost-mockup.html](2026-12-30-rig-live-cost-mockup.html). Ele tem seis propostas,
e o usuário escolheu as seis. Quando o protótipo e este documento discordam, vale o documento.

## Por quê

A página ao vivo ([rig-live](../../../tools/scripts/rig-live/README.md)) compara os modelos em qualidade, tokens, tempo e
velocidade. Ela não diz quanto cada modelo custa. O usuário quer ver duas medidas de custo ao lado das outras:

1. **Energia:** quanto o Mac Studio gasta para o modelo chegar a 100 respostas certas.
2. **Preço de API:** quanto custariam os mesmos tokens em um provider que vende o modelo.

Ele também quer comparar as duas: quanto custa usar o modelo neste Mac e quanto custa usar o mesmo modelo por uma API. Por isso, todos os
custos da página estão em dólar (US$).

As duas respondem a perguntas diferentes. A energia é uma medida deste computador. O preço de API é uma referência: ele muda por
provider e por data, e não mede nada do rig.

## O que existe hoje

- A fila grava `logs/queue-sensors.jsonl` a cada 5 s, com `gpu_power_w`. A página não mostra esse valor.
- O `macmon` do rig é a versão 0.7.2. O JSON dele tem `sys_power` (o sistema inteiro) e `all_power` (o chip). A fila não grava os dois.
- Cada resposta de um teste de qualidade tem `wall_start`, `wall_end`, `prompt_tokens` e `completion_tokens`.
- A página já mostra "Tokens for each right answer" e "Time for each right answer". `usage()` em `reader.py` dá as médias, as
  respostas certas e a razão entre os modelos com intervalo de 95%. `result.js` calcula o valor de cada modelo.
- O resumo (Quality, Speed, Time) e "A closer look" só aparecem em uma campanha encerrada. O resumo não aparece quando a campanha
  escreve os próprios testes em `result.tests`. A tabela "All the numbers" aparece também durante a campanha.
- Os gráficos de "A closer look" usam `points()`: a primeira rodada de cada modelo, com as questões que todos responderam.
- `tools/reports/stacks.yaml` chega à página por `tools/campaigns/technical.py` e pelo `campaigns.json` publicado.

## O trabalho em paralelo

Estado lido em 2026-12-30, com a `main` em `24f6b71a`. Dois trabalhos não publicados tocam a mesma página. A tela de conexão já está na `main`:

| Trabalho | O que ele muda | Efeito neste desenho |
| --- | --- | --- |
| Quadros de sensores (sessão "Gráfico de memória fora do topo", ainda em protótipos) | "The Mac now" vira uma linha de sensores menores, com potência e frequência da GPU e um menu para escolher os quadros. A memória volta para a linha de cima. Os sensores de cada teste ficam na gravação dele | O desenho do quadro de potência e a guarda dos sensores são desse trabalho. Este desenho só entrega a potência do Mac inteiro |
| Tela de conexão ([PR 250](https://github.com/snagnever/macstudio-local-llm/pull/250), já na `main`) | A primeira tela da página, com nova tentativa | Partir da `main` com ela. A conferência das respostas (PR 248) já está na `main` |
| Página pública (`feat/rig-live-public-page`) | Uma cópia no site, com uma lista fixa de campos permitidos e sem sensores | Os campos de energia e preço entram na lista quando os dois trabalhos estiverem na `main` |

## Objetivos

1. Toda campanha nova com `tools/bench/` grava a energia de cada resposta, sem código próprio.
2. A página mostra o custo em seis lugares: a tabela "All the numbers", o resumo, "This Mac or the API", dois quadros de "A closer
   look" e o medidor do teste que roda.
3. O quadro de potência da página pode mostrar o Mac inteiro, e não só a GPU.
4. Uma campanha antiga mostra o preço de API, porque os tokens dela já estão gravados.
5. Uma pessoa muda a tarifa de energia, em US$/kWh, na própria página, sem editar arquivo e sem reiniciar o serviço.
6. Cada valor diz o que ele é: medido, ou preço de referência com provider e data.

## Não objetivos

- O custo do Mac (compra e depreciação). Ele depende das horas de uso que alguém supõe.
- Estimar a energia de campanhas antigas. Elas não têm a potência gravada.
- Custo nos testes de velocidade e nas páginas de `reports/`. O campo novo dos registros permite isso depois.
- Comparar com modelos fechados, como Claude ou GPT.
- Buscar preços pela rede durante uma campanha.
- Mostrar valores em R$ ou converter moedas. A tarifa já entra em US$/kWh.
- Calcular impostos, bandeira tarifária ou tarifa por horário. A pessoa digita o valor final que quer usar.
- Redesenhar "The Mac now".

## Antiobjetivos

- **Alterar uma medição.** Nenhum processo novo roda durante um teste.
- **Parar uma medição.** Uma falha no cálculo da energia nunca encerra um teste nem perde um registro.
- **Mostrar um número errado com aparência de medido.** Sem dado confiável, a página diz "Not measured".

## Decisões

| Tema | Decisão | De quem |
| --- | --- | --- |
| Duas medidas: energia do rig e preço de um provider | Sim | usuário |
| `qwen3.8-flash` como referência de preço do Swift 1.5 | Sim, com a marca de modelo parecido | usuário aprovou a proposta |
| Provider: o fabricante; sem ele, a mediana do OpenRouter | Sim | proposta minha, aceita com o pedido do desenho |
| Preço com data, que não muda o resultado antigo | Sim | proposta minha, aceita com o pedido do desenho |
| Potência do Mac inteiro, sem descontar o consumo parado | Sim | minha escolha |
| Durante o teste, só o medidor mostra energia. As comparações entre modelos esperam o fim | Sim | usuário escolheu o medidor; o resto é minha escolha |
| Tarifa fácil de configurar, em US$/kWh | Sim | usuário |
| Onde configurar: um campo na página e um valor padrão em `stacks.yaml` | Sim | minha escolha |
| Valor padrão de US$ 0,13/kWh, sem impostos | Sim | R$ 0,74 informado pelo usuário, convertido por mim a R$ 5,68 (PTAX de venda de 2026-12-29) |
| As seis propostas do protótipo | Sim | usuário |
| "What 100 right answers cost" fica em "A closer look" | Sim | minha escolha |
| O medidor soma só o tempo das questões, sem a carga do modelo | Sim | minha escolha |
| Custo de 100 respostas certas, e não de uma | Sim | proposta minha, aceita pelo usuário |
| Todos os custos da página em US$ | Sim | usuário |
| Comparar o custo local com o da API | Sim | usuário pediu; a forma é proposta minha, aceita |
| O campo da tarifa em um só lugar da página, abaixo do quadro "This Mac or the API" | Sim | minha escolha |
| Sem vencedor quando o preço é de um modelo parecido ou é um máximo | Sim | minha escolha |
| Fine-tune com o preço da base: marca `≈`, e a página pode nomear o mais barato | Sim | minha escolha |

## Parte 1: gravar a energia

### Verificar o sensor primeiro

Esta verificação decide se a parte 1 pode seguir. Ela roda com o rig livre, nunca durante uma campanha.

O código do `macmon` 0.7.2 lê `sys_power` da chave `PSTR` do SMC. Quando a chave dá menos que o chip, ele devolve a potência do
chip no lugar dela, sem aviso. As notas de versão registram esse defeito no Mac Studio. A correção está na 0.12.1 e cita o
macOS 27. O rig usa o macOS 26.7.5, e ninguém verificou se o defeito acontece nele.

1. Ler `macmon pipe` por 2 min com o Mac parado e por 2 min com um modelo que escreve.
2. O sensor serve quando `sys_power` fica pelo menos 3 W acima de `all_power` nas duas leituras.
3. Se não servir, atualizar o `macmon` do rig e repetir. A atualização muda uma ferramenta do rig: pedir aprovação ao usuário.
   Conferir também que `gpu_power`, `gpu_usage`, `cpu_usage_pct` e `temp` continuam com o mesmo nome.
4. Se a versão nova também não servir, parar a parte 1 e a linha de energia. O preço de API não depende delas.

Anotar em `tools/bench/README.md` a versão do `macmon`, as leituras e o resultado. A Apple informa 6 W parado e 145 W no máximo,
na tomada, para um Mac Studio M4 Max de 32 núcleos de GPU. O rig tem 40 núcleos: usar os números só como ordem de grandeza.

### Os sensores

`Sensors` em `tools/bench/with_server.py` ganha dois campos em cada linha:

| Campo | Origem | Uso |
| --- | --- | --- |
| `sys_power_w` | `sys_power` | energia e quadro de potência |
| `chip_power_w` | `chip_power`; sem ele, `all_power` | conferir se `sys_power_w` é confiável |

Um campo ausente vira `null` e a linha continua válida.

Hoje, uma fila nova apaga o arquivo da fila anterior. O trabalho dos quadros de sensores vai guardar os sensores de cada teste com a
gravação dele. Este desenho precisa de uma garantia: **as linhas de um teste continuam disponíveis depois de uma fila nova, também
quando o teste é retomado nela.** Sem isso, as respostas da primeira parte perdem a energia.

- Se aquele trabalho chegar antes à `main`, a energia lê os arquivos que ele cria, todas as partes do teste incluídas.
- Se não, a entrega 1 cumpre a garantia do modo mais simples: a fila acrescenta linhas ao arquivo em vez de apagá-lo.
- Só um dos dois trabalhos implementa a guarda. Os dois mudam `Sensors`, então o segundo parte da `main` com o primeiro.

### A energia de uma resposta

Um módulo novo, `tools/bench/energy.py`, tem o cálculo e os testes. Ele usa só a biblioteca padrão e roda no Python 3.9.

- Cada linha dos sensores representa o tempo desde a linha anterior. A energia é a soma de potência × tempo entre `wall_start` e
  `wall_end`, em Wh.
- Um intervalo de mais de 15 s entre duas linhas é um buraco e não conta.
- Depois da última linha, a potência dela vale por até 10 s. O fim do teste não espera uma amostra nova.
- Uma linha é ruim quando `sys_power_w` é nulo, zero, ou não passa de `chip_power_w`. Uma linha ruim é um buraco.
- A resposta tem energia quando as linhas boas cobrem pelo menos 90% do tempo dela. O resultado é ajustado para 100% do tempo.
  Com menos de 90%, o valor é `null`.
- O cálculo também aceita um intervalo que ainda não terminou, para o medidor da página.
- Quando dois registros do mesmo arquivo rodam ao mesmo tempo, nenhum dos dois tem energia. A potência não diz qual pedido gastou.

O valor inclui o consumo do Mac parado e dos outros serviços, porque eles também estão ligados durante a resposta.

### Onde a energia fica

No fim do teste, `with_server.py` já reescreve cada registro com a memória. No mesmo passo ele grava:

- `energy_wh` em cada registro com `wall_start` e `wall_end` de `results/<name>.jsonl`;
- `energy_wh` e `power_mean_w` do teste inteiro em `results/runs.jsonl`, com a carga do modelo.

Assim, a energia entra no git com as respostas, e a página não precisa do arquivo de sensores para mostrar o resultado.

Os sensores vêm do arquivo da fila, do arquivo do teste (`--sensors`) ou dos arquivos que o trabalho dos quadros criar. Sem
sensores, os campos são `null`. Um erro no cálculo escreve uma linha no log, e o registro é gravado sem energia.

## Parte 2: o preço de API

### Os dados

Cada modelo de `catalog.models` em `tools/reports/stacks.yaml` pode ter `api`, uma lista de preços com data. Os valores são em US$
por milhão de tokens.

```yaml
api:
  - {as_of: "2026-12-30", provider: Alibaba, via: OpenRouter, id: qwen/qwen4-35b-a3b, read: 0.06, cached: 0.003, write: 0.36}
```

- **O provider é o fabricante do modelo.** Se ele não vende o modelo, `provider` é "median of N providers", com a mediana de cada
  preço no OpenRouter. A mediana não conta as variantes gratuitas, `batch`, `flex` e `tee`.
- **Um preço novo é uma linha nova.** Não se edita uma linha que já foi publicada.
- **`similar: true`** marca um modelo que não tem os mesmos pesos. `name` diz qual é.
- **Um fine-tune usa o preço do modelo base**, porque o preço está no modelo e não no pack. O provider não vende o fine-tune, então a
  página marca o valor com `≈` e "Price of the base model". A marca vem do `tune` do pack: todo valor diferente de "Base". Um
  fine-tune tem a arquitetura e o tamanho da base, por isso a diferença de preço continua válida como referência.

Os preços lidos em 2026-12-30 para os três drivers:

| Modelo | Provider | Leitura | Cache | Escrita | Marca |
| --- | --- | --- | --- | --- | --- |
| Qwen3.8-Flash-Next | Alibaba, `qwen/qwen3.8-flash` | 0,15 | 0,016 | 0,47 | `similar`, Qwen3.8 Flash |
| Qwen4-35B-A3B | Alibaba, `qwen/qwen4-35b-a3b` | 0,06 | 0,003 | 0,36 | |
| NemoChonk-Nano-95B-A7B-Preview | Mistral, `mistralai/mistral-5-nano` | 0,042 | 0,005 | 0,12 | |

A Mistral tem uma segunda oferta do NemoChonk, sem retenção de dados, a 0,0525 / 0,15. O desenho usa a oferta comum. O repositório
registra o `qwen3.8-flash` como um modelo diferente do Flash-Next local, então a marca vale também para a base.

### A tarifa de energia

A tarifa converte Wh em US$ só na tela: `Wh ÷ 1000 × US$/kWh`. Ela não entra nos registros, no serviço nem na diferença entre os modelos: a razão entre dois
modelos é a mesma com qualquer tarifa. Por isso ela não precisa de data, e mudar o valor atualiza todas as campanhas.

**Na página, para mudar na hora.** Abaixo do quadro "This Mac or the API", que vem logo depois da tabela, há um campo:

```text
Energy price: $ [ 0.13 ] for each kWh, without taxes.   Use the default
```

O protótipo repete o campo abaixo da tabela, porque lá os dois quadros estão longe um do outro. A página tem o campo uma só vez.

- O valor novo vale logo, em toda a página, e o navegador o guarda. "Use the default" volta ao padrão.
- As palavras "without taxes" descrevem o valor padrão. Elas somem quando a pessoa digita outro valor.
- O campo aceita vírgula ou ponto. Um valor vazio, negativo ou que não é número não muda nada, e o campo diz o motivo.
- Zero é válido e mostra $0.
- O valor fica no navegador: não vai para o rig, para a página pública nem para outra pessoa.
- O campo só aparece quando há energia medida, porque o preço de API já está em US$.
- No primeiro teste de uma campanha, o medidor já usa a tarifa, mas o campo ainda não aparece. Vale o valor do navegador ou o padrão.

**No repositório, para mudar o padrão de todos.** Uma linha de `tools/reports/stacks.yaml`:

```yaml
catalog:
  energy: {usd_per_kwh: 0.13, note: "residential, without taxes, December 2026; R$ 0.74 at 5.68 for each US dollar"}
```

O padrão novo chega à página com o próximo merge. Sem a tarifa, no arquivo e no navegador, a página mostra a energia só em Wh.

O valor informado é a tarifa residencial **sem impostos**. O custo na conta é maior: ICMS, PIS/COFINS, bandeira e iluminação pública não
estão nele. Para usar o custo real, a pessoa divide o total da conta pelos kWh, converte o resultado para dólar e o digita.
A página não acompanha o câmbio: quem quer um valor atual muda a tarifa. O repositório é público: não
escrever a distribuidora, a cidade nem o valor com todas as casas, que identifica a distribuidora.

### O caminho até a página

`technical.py` põe `api` em cada slot, e `energy` no bloco `technical` do `campaigns.json`. O serviço já lê esse arquivo. Um modelo
fora dos slots oficiais não tem preço, e a página diz "No price".

O build falha quando uma linha de `api` não tem data, tem um número negativo ou não tem um dos preços. Ele falha também quando
`usd_per_kwh` não é um número igual ou maior que zero.

**A data do preço de API que vale:** a página usa a última linha com data igual ou anterior ao último
passo da campanha. Se todas são mais novas, usa a mais antiga. Assim, um preço novo não muda o resultado de uma campanha encerrada depois do primeiro preço.

### O cálculo

Para cada resposta:

```text
price = ((read − cached) × preço de leitura + cached × preço de cache + written × preço de escrita) / 1.000.000
```

`written` inclui o thinking, porque os providers o cobram como saída. Quando o registro não tem `cached_tokens`, `cached` é zero:

- Em um teste de um pedido por questão, o valor está certo.
- Em um teste de vários pedidos, como o tool-eval-bench, o valor é um máximo. A página escreve "at most".

O peso do cache é grande. As 3 tarefas do DeepSWE em `benchmark-standard-2026-12` custam US$ 1,38 com o preço de cache e cerca de
US$ 10,70 sem ele.

## Parte 3: a página

Todos os textos da página são em inglês.

### As regras comuns

- **O custo é de 100 respostas certas.** O de uma resposta é menor que um centavo e difícil de ler. É uma taxa: vale também em um
  teste com menos de 100 questões.
- **As duas medidas seguem o método do tempo:** só as questões que todos os modelos responderam, com a média das rodadas. O valor é a
  média por questão × questões ÷ respostas certas × 100. As respostas erradas também contam no custo. Sem resposta certa, não há valor.
- **As marcas do preço** são `≈` (modelo parecido ou preço da base) e "at most" (sem `cached_tokens`). Elas acompanham o valor em todos
  os lugares da página.
- **Valores pequenos:** um valor abaixo de US$ 0,10 tem dois algarismos significativos, como $0.068. Os outros têm duas casas.

### "All the numbers" (proposta 1)

As duas linhas ficam depois de "Time for each right answer". Exemplo com o LiveCodeBench hard. A energia e o custo dela são
simulados com 61 W e 68 W, porque ainda não há medida:

```text
                               Flash-Next Swift 1.5       Qwen4-35B-A3B base       Difference
                               effort xhigh               effort high
Energy for 100 right answers   523 Wh                     780 Wh                   33% less
  also counts the wrong        $0.068                     $0.10                    with Flash-Next
API price for 100 right        ≈ $1.46                    $2.25                    Reference price only
  answers                      Qwen3.8 Flash, a similar   Alibaba, 2026-12-30
  also counts the wrong        model, Alibaba, 2026-12-30
```

- **Energia:** o custo em US$ fica abaixo, em letra pequena. A diferença tem o intervalo de 95% das outras medidas.
- **Preço:** cada lado tem o provider e a data. A diferença também tem o intervalo de 95%, que mede só a variação das questões.
- **Preço só de referência:** vale quando um dos lados usa um modelo parecido (`similar`) ou tem um valor "at most". O valor tem `≈` ou
  "at most". A coluna "Difference" diz "Reference price only", a barra não aparece e a medida fica fora do gráfico dos intervalos.
  A razão entre dois máximos pode errar nos dois sentidos, então a página não nomeia o mais barato.
- **Sem energia:** "Not measured" em uma campanha antiga, e "At the end of the test" em um teste que ainda roda.
- **Energia incompleta:** se uma resposta comum aos modelos não tem energia, a linha diz "Not measured" para aquele modelo. É a
  regra que as outras medidas já seguem.

Em um teste do `bench2.py`, a página lê `logs/<name>-answers/`, que não tem `energy_wh`. Quando o teste termina, o serviço junta a
energia de `results/<name>.jsonl` a cada resposta, pela questão e por `wall_end`. As notas corrigidas já usam uma junção parecida.
O tool-eval-bench não tem essa pasta: a página lê `results/<name>.jsonl` direto.

### "This Mac or the API" (proposta 6)

Um quadro logo abaixo da tabela, com um grupo por teste. Cada modelo tem duas barras em US$: a eletricidade deste Mac e o preço de API.
Acima delas fica a razão entre as duas. Exemplo com a tarifa de US$ 0,13 e a mesma energia simulada:

```text
Flash-Next Swift 1.5, effort xhigh          Qwen4-35B-A3B base, effort high
About 22×                                   22×
API price ÷ electricity of this Mac         API price ÷ electricity of this Mac
This Mac, electricity          $0.068       This Mac, electricity          $0.10
                               523 Wh                                      780 Wh
API, price of a similar model  ≈ $1.46      API, at Alibaba                $2.25

This Mac has only the cost of electricity here. The price of the computer is not included.
```

- **A frase sobre o preço do computador aparece sempre**, com o tamanho do texto normal. Sem ela, a razão parece dizer que o Mac
  já se pagou.
- **A escala é a mesma** para todas as barras de um teste. As duas barras têm a cor do modelo, a da API mais clara, e cada uma tem o nome
  escrito.
- **A razão** usa as mesmas questões e as mesmas rodadas dos dois lados. Ela não tem intervalo nem a palavra "faster" ou "less": é uma conta
  com dois preços, não uma diferença entre modelos. Ela tem uma casa decimal abaixo de 10 e nenhuma a partir de 10.
- **Com `≈`, a razão diz "About". Com "at most", ela diz "At most".**
- **Quando a API é mais barata**, a razão se inverte: "electricity of this Mac ÷ API price". Com um preço "at most", ela diz "At least".
- **Sem energia medida**, o lado do Mac diz "Not measured" ou "At the end of the test", e a razão diz "No comparison yet". Sem preço, o lado
  da API diz "No price".
- **Sem tarifa** (nem no navegador, nem em `stacks.yaml`), a energia fica em Wh e a API em US$, sem barras e sem razão.
- **Com tarifa zero**, a razão não existe, e o quadro diz "The electricity has no price".
- O quadro aparece quando pelo menos um modelo tem energia ou preço.

### O resumo (proposta 2)

O resumo ganha um quarto quadro, depois de Time. Ele segue as regras dos outros três: só nomeia um modelo quando a diferença é
provavelmente real.

| Dados do teste | Título | O que o quadro mostra |
| --- | --- | --- |
| Energia em pelo menos dois modelos | "Energy for 100 right answers" | O modelo que gasta menos, "uses 33% less", e as barras em Wh com o custo em US$. Uma linha pequena dá o preço de API: "For reference only" |
| Sem energia, com preço em pelo menos dois | "API price for 100 right answers" | As barras em US$. Ele diz "Reference price only" quando a tabela diz o mesmo; se não, nomeia o mais barato |
| Nenhum dos dois | nenhum | A página não mostra o quadro |

Os quatro quadros ficam em uma linha na tela larga, em duas colunas na tela média e em uma coluna no celular. O resumo só existe em uma
campanha encerrada, então ele não tem o estado "At the end of the test".

### "What 100 right answers cost" (proposta 3)

O primeiro quadro de "A closer look", em toda a largura. Ele mostra quanto do custo foi para respostas erradas. Tem duas metades,
"Electricity on this Mac" e "The same tokens from a provider", com uma barra por modelo:

```text
Electricity on this Mac                       The same tokens from a provider
Flash-Next Swift 1.5         $0.068  523 Wh   Flash-Next Swift 1.5          ≈ $1.46
[ certas ########## | erradas //// ]          [ certas ########## | erradas //// ]
28% went to wrong answers                     27% went to wrong answers
```

- **O total de cada barra é o valor da tabela**, com as mesmas questões e a média das rodadas.
- **Cada resposta conta de um lado só**, pela nota corrigida. Uma resposta cortada ou vazia é uma resposta errada.
- A parte errada tem um padrão listrado, para não depender só da cor. A legenda diz "Right answers" e "Wrong answers". O valor de cada
  parte aparece com o ponteiro ou com o teclado.
- O quadro não nomeia um vencedor e não tem intervalo. A parte errada depende dos acertos, que a tabela já compara.
- **Com um só custo disponível**, o quadro tem uma metade. Um preço "at most" não entra, porque o erro muda de questão para questão.
- O serviço envia, para cada modelo, a soma do custo das respostas certas e a soma do custo das erradas.

### O medidor do teste (proposta 5)

Uma faixa abaixo do título do teste, só enquanto um teste de qualidade roda ao vivo:

```text
$0.03076                          236 Wh    63 W                  about $0.059
of electricity in this test so far  used    the whole Mac now     expected at the end
```

- **A soma** é a energia das questões já respondidas mais a da questão em andamento. Ela inclui as partes anteriores de um teste
  retomado. A carga do modelo não entra. Assim, o último valor do medidor é a soma dos `energy_wh` dos registros.
- **O valor esperado** é a média por questão respondida × o número de questões. Ele aparece depois de 10 questões; antes, a página
  diz "after 10 questions". É uma estimativa, por isso tem "about".
- **Um teste que só grava no fim**, como o tool-eval-bench, conta desde o primeiro pedido e não tem valor esperado.
- **Os números mudam quando chega uma linha dos sensores**, a cada 5 s. A página não inventa valores entre duas linhas. O custo tem quatro
  algarismos significativos, para a mudança ser visível.
- **O medidor mostra o gasto do teste**, e não o de 100 respostas certas. O texto diz "in this test so far".
- **Sem dado confiável**, a faixa diz "Not measured": quando `sys_power_w` é ruim ou as linhas boas cobrem menos de 90% do tempo.
- **Sem sensores na fila** (`--no-sensors`) ou em um teste de velocidade, a faixa não aparece. Sem tarifa, ela mostra só Wh e W.
- **Com a fila em pausa**, a soma para. O consumo entre dois testes não entra.
- O serviço faz a conta com `energy.py`, que o `install.sh` copia como já copia `stats.py`. Ele lê só as linhas novas do arquivo de
  sensores e não inicia outro processo.
- A faixa não aparece em uma gravação nem na página pública, que não tem sensores.

### "Right answers for a budget" (proposta 4)

Um gráfico em "A closer look", ao lado de "Right answers with a time limit". O eixo horizontal é o dinheiro gasto, e o vertical é o
número de respostas certas até ali. Cada modelo tem uma linha em degraus.

- **Os dados** são os dos gráficos vizinhos: a primeira rodada de cada modelo, com as questões que todos responderam. `points()` ganha a
  energia e o preço de cada questão. O texto do gráfico diz "This is round 1" quando há mais rodadas, porque a tabela mostra a média.
- **A soma segue a ordem das questões do teste**, a mesma para todos. A forma da linha depende dessa ordem; o ponto final, não.
- **Dois botões** trocam o custo: "Electricity" e "API price", os dois em US$. O gráfico abre em "Electricity". Com um só custo disponível, os
  botões não aparecem, e o título diz qual é.
- **O orçamento** é uma linha vertical. A pessoa a move com um controle, com o ponteiro ou com o teclado. Ao lado, a página diz quantas
  respostas certas cada modelo tem com aquele valor.
- **Um custo incompleto não entra.** Se falta a energia ou o preço de uma questão em um modelo, aquele custo não tem gráfico.
- **Um preço "at most" não entra no gráfico**, porque o erro muda de questão para questão. Um preço com `≈` entra, com a nota do modelo
  parecido ou da base abaixo do gráfico.

### "Technical Analysis"

- O gráfico dos intervalos ganha as duas medidas.
- A tabela dos totais ganha a energia em kWh e o preço de API, os dois como soma de todas as respostas do modelo. A energia do teste
  inteiro, em `runs.jsonl`, inclui a carga do modelo. Ela é só um registro, e a página não a mostra.
- O método ganha quatro frases: a potência vem dos sensores do Mac e não da tomada; a energia inclui o Mac parado; o preço de API é
  uma referência com provider e data; o custo da eletricidade usa a tarifa do campo.

### O quadro de potência

O trabalho dos quadros de sensores cria o quadro com a potência da GPU, que já é gravada. Quando uma gravação ou um teste tem
`sys_power_w` confiável, o mesmo quadro mostra o Mac inteiro. O título diz qual das duas medidas aparece, e um gráfico nunca mistura
as duas. Uma linha ruim do sensor aparece como falha no traço.

A entrega deste desenho é o campo no caminho do serviço até a página. O tamanho, a cor e o lugar do quadro são do outro trabalho.

### A página pública

O filtro dela só copia campos conhecidos. A energia em Wh, o preço de API, o provider e a data entram nessa lista, porque são números
de resultado e já ficam no git. A tarifa padrão também entra. A série de potência e o medidor continuam fora, como os outros sensores.

## Testes

- `energy.py`: potência constante, resposta mais curta que 5 s, buraco, cobertura de 89% e de 91%, `sys_power_w` igual ao chip, fim
  sem amostra nova, dois registros ao mesmo tempo, arquivo sem linhas.
- `with_server.py`: o registro com energia, o registro sem sensores, um erro do cálculo que não muda o código de saída, um teste
  interrompido e retomado em outra fila.
- Conversão: Wh para US$, e o número de casas de um valor pequeno.
- `technical.py` e build: preço no slot, tarifa, linha inválida, escolha pela data.
- `reader.py`: preço com cache, sem cache, "at most", modelo parecido, fine-tune, modelo sem preço e junção da energia depois do teste.
- Página, nos testes atuais de `tools/tests/`: as duas linhas e os textos de falta de dado; o quarto quadro nos três casos da tabela; o
  gráfico de orçamento e "What 100 right answers cost" com os dois custos, com um, com uma questão sem custo e com "at most".
- "What 100 right answers cost": o total igual ao da tabela, com uma e com duas rodadas, e uma nota corrigida que troca o lado.
- Medidor: soma igual à dos registros no fim, teste retomado, pausa, menos de 10 questões, sensor ruim, sem sensores, sem tarifa, teste
  de velocidade, gravação e leitura só das linhas novas.
- "This Mac or the API": as marcas "About", "At most" e "At least", a API mais barata, sem energia, sem preço, sem tarifa e tarifa zero.
- Tarifa: valor padrão, valor do navegador, vírgula, valor inválido, zero, volta ao padrão, navegador que não guarda nada, e a
  diferença entre os modelos igual com duas tarifas.
- Página pública: os campos novos passam pelo filtro, e o valor digitado no navegador nunca sai dele.
- Conferência com dados reais: `benchmark-standard-2026-12` deve dar cerca de US$ 1,46 para 100 respostas certas do Flash-Next
  Swift 1.5 e US$ 2,25 do Qwen4 no LiveCodeBench hard. Com 523 Wh e 780 Wh e a tarifa de 0,13, a
  energia deve dar US$ 0,068 e US$ 0,10. Uma diferença pequena vem do problema que a campanha trocou.

## Ordem de entrega

1. **Sensores e energia** (parte 1). Vem primeiro porque a potência de uma campanha não pode ser recuperada. Uma campanha que já
   roda não muda: ela usa as ferramentas do seu worktree. Combinar com o trabalho dos quadros quem muda `Sensors` primeiro.
2. **Preço de API**: a parte 2 sem a tarifa, a linha do preço na tabela, o quarto quadro com o preço, e os dois quadros de
   "A closer look" com esse preço. Serve logo às campanhas que já terminaram. Não toca os sensores, então pode andar ao mesmo tempo que a entrega 1.
3. **Energia e comparação na página**: a linha de energia, o quarto quadro com a energia, a eletricidade nos dois
   quadros de "A closer look", "This Mac or the API" e a tarifa. O quadro de potência espera o trabalho dos quadros de sensores.
4. **Medidor do teste.** Depende das entregas 1 e 3. Fica separado porque muda a leitura ao vivo do serviço.

Cada entrega é um pull request. As entregas 2, 3 e 4 pedem `tools/scripts/rig-live/install.sh` no rig, sem campanha em curso.

## Documentos que mudam junto

- `tools/scripts/rig-live/README.md`: as duas linhas, o quarto quadro, os dois quadros de "A closer look",
  "This Mac or the API", o medidor, o campo da tarifa e o método.
- `tools/bench/README.md`: os campos dos sensores, `energy_wh`, a verificação do `macmon` e como as linhas de um teste são guardadas.
- `AGENTS.md`: como adicionar um preço com data, e onde mudar a tarifa padrão.
- Comentário no topo de `tools/reports/stacks.yaml`: `api` e `energy`.

## Limites conhecidos

- Ninguém comparou o sensor com um medidor de tomada. A página diz que o valor vem dos sensores.
- "This Mac or the API" compara a eletricidade com um preço que também paga os computadores e o lucro do provider. A página diz
  que o preço do Mac não está na conta, mas não diz em quanto tempo o Mac se paga.
- O preço de API não garante a mesma qualidade: o provider pode usar outra quantização.
- O custo do `macmon` em um teste de velocidade continua sem medida. Este desenho não adiciona outro processo.
- A potência depende do motor e da versão dele. Uma comparação de energia vale para o par de modelo e motor que rodou.

## O que fica para quem constrói

- Os nomes internos das funções e a forma dos campos entre o serviço e a página.
- O lugar exato do campo da tarifa em telas estreitas.
- As medidas e os espaços dos quadros novos. O protótipo é a referência.
