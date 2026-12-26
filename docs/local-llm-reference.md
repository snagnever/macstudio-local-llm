# Which model to use, and how to connect to it

[official-drivers.md](official-drivers.md) is the only source for the models that this rig uses: the weights, the
quantization, the engine and the launch command of each one. This page tells how to reach them. It repeats no version,
so it does not become stale when a driver changes.

## Which name to ask for

Every app uses one address, the [router](../tools/scripts/rig-router/README.md): `http://mac-studio:4000/v1`.

| You need | Name |
|---|---|
| Daily work: chat, code, agents | `any`: the local model that runs, or ChatGPT when none runs |
| The text must not leave the rig | `local`, or `vision-local` for images |
| Work that the normal weights refuse | `uncensored`: the uncensored model must run on the rig |
| Embeddings | `embed`: the app writes a [prefix](models/embeddinggemma-2.md#use) before each text |

The [router table](../tools/scripts/rig-router/README.md) has the other names and the order of the models behind each
one. The router starts no model. To see or change the model that runs, open the
[model panel](../tools/scripts/rig-panel/README.md), `http://mac-studio:4002/ui/`, or use the launch commands in
[official-drivers.md](official-drivers.md).

The services, the ports, and what to do after a restart of the rig: [rig-operations.md](rig-operations.md).

A benchmark does not use the router. It calls the port of the model, such as `http://mac-studio:8585/v1`.

## Connect an app

The router README has the settings of [OpenCode, Pi and Hermes](../tools/scripts/rig-router/README.md#apps), and of
Claude Code in the paragraph "API formats". For another app that accepts an OpenAI address:

- Address: `http://mac-studio:4000/v1`
- Model: a name of the table above
- Key: the content of `~/.config/llm-router/client.key`. Do not write the key in a repository.

Check the connection:

```bash
curl -s http://mac-studio:4000/v1/models -H "Authorization: Bearer $(cat ~/.config/llm-router/client.key)" | jq '.data[].id'
```

If the name `mac-studio` does not resolve, read [tailnet-dns.md](tailnet-dns.md).

## Models that were measured and are not in use

`qwen3-coder-next`, `qwen3.6-27b`, `qwen3.6-35b-a3b` and the Gemma 4 models ran on LM Studio in 2026. Their results stay
in the [model cards](models/README.md). The old guide, with the memory limits, the client settings and the
problems of LM Studio, is in [lm-studio-reference.md](lm-studio-reference.md).
