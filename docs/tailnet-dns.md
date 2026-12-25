# Reach the rig by name: Tailscale and AdGuard on one Mac

Each app uses the rig as `mac-studio` (for example `http://mac-studio:4000/v1`, the
[model router](../tools/scripts/rig-router/README.md)). Tailscale MagicDNS resolves that name. On a Mac with AdGuard, one
setting decides if MagicDNS works.

## The setting

AdGuard, **Settings → DNS → Providers → System default DNS**. Keep **DNS protection** on.

With any other provider, AdGuard becomes the only resolver of the Mac and never asks MagicDNS, so `mac-studio` does not
exist. AdGuard says that this is a design limit and that System DNS is the necessary choice
([AdguardForMac#1820](https://github.com/AdguardTeam/AdguardForMac/issues/1820)). The DNS filters of AdGuard still work.

The provider in AdGuard then has no effect. The Mac uses the DNS servers of **System Settings → Wi-Fi → Details → DNS**.
To keep AdGuard DNS as the server, write its addresses there. These queries are not encrypted.

Leave Tailscale as it is: MagicDNS on, and "Use Tailscale DNS settings" on.

Tested on 2026-12-25 with AdGuard 2.20.6 and Tailscale 1.104.5: the names of the tailnet and of the Internet resolve, and
the DNS filter still blocks an ad domain (`doubleclick.net` gives `0.0.0.0`).

## Check

```bash
dig +short "$(/Applications/Tailscale.app/Contents/MacOS/Tailscale status --json | python3 -c 'import json,sys; print(next(p["DNSName"] for p in json.load(sys.stdin)["Peer"].values() if p["DNSName"].startswith("mac-studio.")))')" @100.100.100.100
curl -s -m 6 -o /dev/null -w '%{http_code}\n' http://mac-studio:4000/v1/models
```

The first command prints the `100.x.y.z` address of the rig. The second prints `401`: the router answers and asks for the
key. `000` means that the name does not resolve or that the router is off.

## Without MagicDNS

If the setting cannot change, write the name on that Mac. It works for the rig only, and the line must change if the rig
joins the tailnet again with another address:

```bash
echo "$(/Applications/Tailscale.app/Contents/MacOS/Tailscale ip -4 mac-studio) mac-studio" | sudo tee -a /etc/hosts
```

Remove it when MagicDNS works again: `sudo sed -i '' '/mac-studio/d' /etc/hosts`.

## What did not work

AdGuard 2.20.6, 2026-12-25: `ts.net` in `network.extension.exclude.domains` (Advanced Settings). Reports for 2.20 say the
same, and also for the Tailscale addresses in `network.extension.route.exclude`. The DNS allowlist does not help: it only
permits a name that a filter blocks.

Names that end in `.local` do not use MagicDNS. macOS finds them on the local network.
