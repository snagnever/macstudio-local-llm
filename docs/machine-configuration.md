# 🖥️ Machine Configuration Report

## Operating System
| Property | Value |
|---|---|
| **OS** | macOS 26.3 (Sequoia) |
| **Kernel** | Darwin 25.3.0 (RELEASE_ARM64_T6041) |
| **Shell** | /bin/zsh |

## Hardware
| Property | Value |
|---|---|
| **Architecture** | ARM64 (Apple Silicon) |
| **CPU Cores** | 16 logical cores |
| **Total Memory** | ~128 GB |
| **Free Memory** | ~77 GB available |
| **Disk (Root)** | 1.8 TB total, ~1.6 TB free |
| **Uptime** | 5 hours 38 minutes |
| **Load Average** | 1.89 / 2.17 / 2.30 |

## User
| Property | Value |
|---|---|
| **UID/GID** | 501 / 20 (staff) |
| **Groups** | admin, staff, developer, etc. |

## Installed Software
| Tool | Version |
|---|---|
| **Node.js** | v25.5.0 |
| **Python** | 3.9.6 |
| **Git** | 2.50.1 (Apple Git-155) |
| **Homebrew** | Installed (/usr/local/bin) |

## Notable Applications
- Cursor (AI Code Editor)
- Claude (Anthropic app)
- ChatGPT
- LM Studio (Local LLM runner)
- Google Chrome
- Google Workspace (Docs, Sheets, Slides, Drive)
- Apple Native Apps (GarageBand, Keynote, Numbers, Pages, iMovie, Safari)
- BetterDisplay (Display management)

## Protected model files

`~/rig-drivers/` (281 GB on 2026-12-21) holds the weights and launchers of the official drivers, outside the
Hugging Face cache. Do not remove it in a disk cleanup. The weight files have the user immutable flag
(`chflags uchg`). The Hugging Face cache keeps symbolic links to them. Rule and file list:
[official-drivers.md](official-drivers.md).

## Key Takeaways
- Apple Silicon Mac Studio (T6041 chip) with 16 cores and 128 GB RAM
- Running the latest macOS 26.3 with ARM64 architecture
- Configured for AI/development work (Cursor, Claude, LM Studio, Node.js, Python, Git)
- Admin privileges enabled
