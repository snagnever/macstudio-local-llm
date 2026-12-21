# Do not delete this folder

This folder holds the weights of the official drivers of this rig. A disk cleanup must not remove it, and must not
remove the links to it in the Hugging Face cache.

- The weight files have the user immutable flag. `rm` fails on them until `chflags nouchg <file>` clears the flag.
- Some of these files no longer exist upstream in the same form, and one pack was built on this rig.
- Remove a file only when the user asks for that file by name.

The rule and the list of slots: `docs/official-drivers.md` in the repository `macstudio-local-llm`.
