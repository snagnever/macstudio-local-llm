# Reach the rig by name: Tailscale and AdGuard on one Mac

Each app uses the rig as `mac-studio` (for example `http://mac-studio:4000/v1`, the
[model router](../tools/scripts/rig-router/README.md)). Tailscale MagicDNS resolves that name. AdGuard for Mac with DNS
protection hides MagicDNS, because it sends every name to its own provider. Two advanced settings of AdGuard correct this
and keep the encryption, the provider and the filters.

## The settings

1. AdGuard → Settings → DNS: **DNS protection** on, and the provider that you want (for example AdGuard DNS).
2. Open **Advanced Settings**: with the settings window in front, menu bar → AdGuard → Advanced → Advanced Settings. The
   gear of the AdGuard icon in the menu bar has the same menu.
3. Change two rows, then click **Apply**:

   | Property | Value |
   | --- | --- |
   | `dns.proxy.fallback.domains` | keep the list, add `ts.net` and `*.ts.net` |
   | `dns.proxy.fallback.ips` | `100.100.100.100` (the MagicDNS address, the same on every tailnet) |

4. Turn the AdGuard protection off and on.

AdGuard then asks Tailscale for the names in the list, and its provider for all other names. AdGuard names this setting as
its solution for DNS per domain ([AdguardForMac#1653](https://github.com/AdguardTeam/AdguardForMac/issues/1653)). Leave
Tailscale as it is: MagicDNS on, and "Use Tailscale DNS settings" on.

## Check

```bash
curl -s -m 6 -o /dev/null -w '%{http_code}\n' http://mac-studio:4000/v1/models
```

`401` is correct: the router answers and asks for the key. `000` means that the name does not resolve or that the router is
off. macOS keeps an old "does not exist" answer for up to 5 minutes, so wait and try again, or clear it:

```bash
sudo dscacheutil -flushcache && sudo killall -HUP mDNSResponder
```

Tested on 2026-12-25 with AdGuard 2.20.6 and Tailscale 1.104.5, provider AdGuard DNS over HTTPS: tailnet names and Internet
names resolve, `doubleclick.net` gives `0.0.0.0`, and the Mac has a connection to AdGuard DNS on port 443. Not tested: a
restart of the Mac, and an update of AdGuard.

## If the settings are lost

Write the name on that Mac. It works for the rig only, and the line must change if the rig joins the tailnet again with
another address:

```bash
echo "$(/Applications/Tailscale.app/Contents/MacOS/Tailscale ip -4 mac-studio) mac-studio" | sudo tee -a /etc/hosts
```

Remove it later with `sudo sed -i '' '/mac-studio/d' /etc/hosts`.

## What not to use

- **Provider "System default".** The names work, but the encryption and the blocking of the provider are lost. Only the
  filters on the Mac stay. AdGuard gives this answer in
  [AdguardForMac#1820](https://github.com/AdguardTeam/AdguardForMac/issues/1820).
- **`network.extension.exclude.domains` with `ts.net`.** It had no effect here, and in two reports.
- **The DNS allowlist.** It only permits a name that a filter blocks.
