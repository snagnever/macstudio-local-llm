# Etapa M — LoRA de idioma na Splash 1.8.1 e Terminal-Bench 2.1 (pedido do usuário, 13/12)

Fila iniciada em 13/12, às 13:13. **Status: o LoRA terminou; o Terminal-Bench está rodando.**

## LoRA de idioma (LPFchan Multilingual-Fix v3.2)

**Configuração.**
- **Modelo e runtime:** Qwen4 Q6 (Qwen4-35B-A3B, Unsloth UD-Q6_K_XL, esforço `high`, sampling do fabricante) na Splash 1.8.1, instalada com o SHA-256 do release.
- **Adaptador:** a pasta `peft/` do repositório do LPFchan (revisão `b34eb577`): rank 37, só o `lm_head`. A Splash aplica o adaptador em tempo de execução com `--lora`.
- **Sonda:** os mesmos 30 prompts em pt-BR da Etapa B, 3 vezes com o adaptador e 3 sem, em ordem ABBA. As duas condições rodam na mesma Splash e com o mesmo peso.

**O adaptador entrou.** O log da Splash não cita o LoRA. Mas a pasta que a Splash monta para servir o modelo tem um `lora/` com o `adapter_config.json` e o `adapter_model.safetensors` nas rodadas com LoRA, e não tem nas rodadas sem ele.

| condição | rodada 1 | rodada 2 | rodada 3 | total | escritas |
|---|---:|---:|---:|---:|---|
| sem LoRA | 4/30 | 0/30 | 1/30 | **5/90 (0.056)** | Han 5 |
| com LoRA | 0/30 | 0/30 | 1/30 | **1/90 (0.011)** | Cirílico 1 |

- **Os vazamentos sem LoRA:** "dor em**关节**/articulação", "(**如** \`٣\`)", "**或** Barra", "generalizado e**持续**", "e**核心**/abdômen".
- **O vazamento com LoRA:** "o **тра**áfego dos ônibus". O LoRA foi treinado contra Hanzi e inglês, e este caso é Cirílico.
- **O LoRA tirou todo vazamento em Han** (5 → 0). A diferença total, 5 contra 1 em 90, não tem significância estatística (Fisher bilateral, p = 0.21). A direção bate com o que a comunidade relata.
- **Custo:** nenhum que eu tenha medido. A mediana de tokens de saída (1000 contra 995), a de thinking (227 contra 225) e o tamanho da resposta ficam iguais. Nenhuma resposta foi cortada, e nenhuma requisição deu erro.
- **Sem LoRA na Splash 1.8.1:** 5/90 (0.056). Na Splash 1.7.8, a Etapa B mediu 1/30 (0.033) no mesmo peso. As duas taxas são compatíveis.

**Guarda de idioma com o LoRA:** taxa ≤ a do Flash-Next + 0.01. O Flash-Next fez 0/30 na Etapa B, então o limite é 0.010. Com o LoRA, o total dá 0.011 (1/90): **passa por pouco ou falha por pouco**, conforme a leitura. Duas das três rodadas de 30 dão 0, abaixo do limite, e uma dá 0.033, acima. O Flash-Next só foi medido em 30 prompts. A guarda não separa 0.011 de 0.010 com essa amostra. Leitura que proponho: com o LoRA, o Qwen4 Q6 fica no nível do Flash-Next dentro do que esta sonda resolve. A decisão fica com o usuário.

## Terminal-Bench 2.1

Rodando. Esta seção recebe os resultados quando a fila terminar:
- os smokes de 5 tarefas do Qwen4 Q6 e do LeanQwen;
- as 89 tarefas do Qwen4 Q6;
- a comparação com os 57/89 do Flash-Next de 10/2026;
- a memória do rig com o Docker no Studio.

### LeanQwen: adiado (decisão do usuário, 14/12)

O usuário pediu para pular as 89 tarefas do LeanQwen por ora. O smoke do LeanQwen passou 5/5. A execução completa fica para o futuro.

Como foi pulado: o marcador `logs/done/m-tb-lqh` foi criado à mão com o texto `skipped-by-user-2026-12-14`. A fila trata a linha como feita e segue para `docker-quit`.

Para rodar no futuro (o rig precisa estar livre):

```bash
rm logs/done/m-tb-lqh logs/stage-m.done
CAMPAIGN_STAGES=m nohup caffeinate -i bash scripts/campaign.sh >> logs/campaign.log 2>&1 &
```

A fila só roda as linhas sem marcador: a linha `tb-lqh` e depois `docker-quit`. O smoke não roda de novo. Leva cerca de 25 h.
