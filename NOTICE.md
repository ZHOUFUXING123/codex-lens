# Third-party notices

## Codex Ledger

Codex Lens is a modified desktop edition of [ctdaniel/codex-ledger](https://github.com/ctdaniel/codex-ledger/tree/ade6751b3b0fb6354e99222b82e73265e069078f), based on v0.2.1 at commit `ade6751b3b0fb6354e99222b82e73265e069078f`. The dashboard, parser, icon and tests include adapted upstream material. Copyright © 2026 Daniel Chen and contributors. The MIT notice is preserved in [LICENSE](LICENSE).

This edition adds a GTK/WebKit host, incremental and compressed history, supplemental usage channels, request-level attribution, a four-section interface, an offline demo and optional model checks.

## Dubias / lmfpd

The optional installer retrieves [lmfpd](https://www.npmjs.com/package/lmfpd) version `0.0.1798136798414` from npm. The source project is [Ikaleio/dubias](https://github.com/Ikaleio/dubias). Copyright © 2026 xqy2006. See [the MIT notice](fingerprint/LICENSE).

The installer extracts the scoring modules, detector and license. It reduces the model index to the fields used by the local scorer. Downloaded assets stay in the ignored fingerprint/vendor directory. Desktop installers include the verified detector, its reduced index, scoring modules and MIT license. The full model bank and Node.js runtime are excluded.

The manual sampling workflow was inspired by [zhaotingding/Astra Take Me Away](https://github.com/zhaotingding/Astra_Take_me_away). That application is not bundled.
