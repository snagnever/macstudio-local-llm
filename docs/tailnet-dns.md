# Reach the rig by name: Tailscale and AdGuard on one Mac

Each app uses the rig as `mac-studio` (for example `http://mac-studio:4000/v1`, the
[model router](../tools/scripts/rig-router/README.md)). Tailscale MagicDNS resolves that name. On a Mac with AdGuard, one
setting decides if MagicDNS works.

## The setting

AdGuard, **Settings → DNS → Providers → System default DNS**. Keep **DNS protection** on.

With any other provider, AdGuard becomes the only resolver of the Mac and never asks MagicDNS, so `mac-studio` does not
exist. AdGuard says that this is a design limit and that System DNS is the necessary choice
([AdguardForMac#1820](https://github.com/AdguardTeam/AdguardForMac/issues/1820)). The DNS filters of AdGuard still work.

This choice removes one layer of protection and keeps the other:

- **Kept:** the filters of AdGuard → DNS → Filters. They run on the Mac, so they work with every server. Keep at least
  "AdGuard DNS filter" on.
- **Lost:** the blocking and the encryption of the provider that AdGuard used. The Mac now sends plain DNS queries to the
  servers of **System Settings → Wi-Fi → Details → DNS**.

To get blocking on the server too, write the public AdGuard servers there: `94.140.14.14` and `94.140.15.15`. Do not use
`94.140.14.49` and `94.140.14.59` without an account: they belong to the private AdGuard DNS service and filter only for an
IP address that is [linked in its dashboard](https://adguard-dns.io/kb/private-dns/connect-devices/other-options/linked-ip/).

Leave Tailscale as it is: MagicDNS on, and "Use Tailscale DNS settings" on.

Tested on 2026-12-25 with AdGuard 2.20.6 and Tailscale 1.104.5: the names of the tailnet and of the Internet resolve. The
filter on the Mac blocks `doubleclick.net` (`0.0.0.0`). Asked directly, the two public servers block it and the two
private servers do not.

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
