# Bundled Wormhole

This directory contains a copy of the [Wormhole](https://github.com/wuxb45/wormhole)
ordered index by Wu, Xingbo, which Diva uses as its predecessor/successor data
structure. It was copied from the upstream repository in August 2024 and
modified for Diva:

- `kv.c`, `kv.h`, `lib.c`, `lib.h`, `wh.c`, `wh.h`, `ctypes.h`, `wh.py`, and
  `wh.strip` are upstream Wormhole files with Diva-specific customizations.
- `wh_int.c` and `wh_int.h` are a Diva-specific variant of `wh.c` and `wh.h`
  that is specialized for fixed-width integer keys.

## License

Upstream Wormhole is dual-licensed under `GPL-3.0-only OR MIT` (see the
upstream [`LICENSE`](https://github.com/wuxb45/wormhole/blob/master/LICENSE)
and [`LICENSE-MIT`](https://github.com/wuxb45/wormhole/blob/master/LICENSE-MIT)).
Diva distributes the code in this directory, including its modifications,
under the **MIT License**, like the rest of Diva. See the [`LICENSE`](LICENSE)
file in this directory for the full terms.

Copyright (c) 2016--2026 Wu, Xingbo <wuxb45@gmail.com>.
Modifications copyright (c) 2024 Navid Eslami.
