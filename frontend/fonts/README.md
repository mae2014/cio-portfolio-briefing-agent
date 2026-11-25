# Embedded fonts

Urbanist, Geist and Geist Mono, under the SIL Open Font License 1.1 (`*-OFL.txt`, no reserved font name). They are embedded in `frontend/index.html` by `scripts/build_frontend.py`, so that opening the page contacts nobody.

Source: `google/fonts`, commit `83c62e30d87daa70216dab6b984d00d20d96d585`, upright variable files. Modified: weight axis limited, reduced to Latin, Vietnamese, punctuation, currency and arrow characters, compressed to WOFF2 (fontTools). The fonts are not sold on their own.

| File | Weights | SHA-256 of the source TTF | SHA-256 of this file |
| --- | --- | --- | --- |
| Urbanist.woff2 | 300–600 | `748362d51eb276840e9f0023cd2d98299bf709a95fb3a5ae4ffcb624c638ebb9` | `80d9c284cbd067f3f44cc6187b5fe7307478de17218846f86fc1fb383b2277a1` |
| Geist.woff2 | 400–600 | `73894e0448cae90a92b6c2f8732b7bb9acb7b94c418bff559dad4a18e1de9659` | `70e663505e25f7c84a044b6369b2286814fec8f2e92a5415574ec1e43a74d2a7` |
| GeistMono.woff2 | 400–500 | `d00e590b8eb3a59acc329b2d044fd143ae935090b7da33199ebee27cc7de8196` | `a3be076078e8d1a079deb9da9f8b92d836a1ae9a2528ff271b2bed63f96fb95f` |
