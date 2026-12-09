# Expanded Villager Trades

Expanded Villager Trades adds profession-specific offers to existing villager pools. Villagers use Minecraft's normal offer selection and per-level limits.

## Supported version

Version 1.0.0 targets Minecraft Java Edition 26.3 (data pack format 121.0). Offers for 13 professions are listed in the [Master Trade Catalog](TRADE_CATALOG.md).

## Installation

Place the pack folder or ZIP in the world's `datapacks` folder. Keep `pack.mcmeta` at the pack root, alongside `data/` once trades are present. Start or reopen the world to load new or changed trade definitions. Existing offers persist. New villagers and levels that have yet to generate offers use the loaded pools.

The pack targets the default vanilla trade pools. Packs that add to the same tag can change the odds. Packs that replace the tag or its trade set can change which offers are available.

## Trade files

| Resource | Path |
| --- | --- |
| Trade definition | `data/expanded_villager_trades/villager_trade/<profession>/<level>/<slug>.json` |
| Additive vanilla tag | `data/minecraft/tags/villager_trade/<profession>/level_<level>.json` |
| Catalog ID | `expanded_villager_trades:<profession>/<level>/<slug>` |

Use Minecraft's profession ID path, such as `butcher` or `leatherworker`. Use levels 1 (Novice), 2 (Apprentice), 3 (Journeyman), 4 (Expert), and 5 (Master). Create directories and tag files as the first approved trade needs them.

Use lowercase snake_case slugs. `buy_<item>` means the villager buys that item for emeralds. `sell_<item>` means the villager sells that item for emeralds. Use `barter_<input>_for_<output>` for other exchanges and append a short descriptive suffix when variants need distinct IDs. Keep an approved ID stable across price, stock, and XP adjustments.

Add the full trade ID once to the matching profession and level tag's `values` with `replace: false`. Add multiple offers for the same level to that one file. Link a profession's trades directly to its own tag. Preserve the vanilla `trade_set` resources and shared tags such as `common_smith`.

## Adding an approved trade

1. Record the approved terms under the profession in [TRADE_CATALOG.md](TRADE_CATALOG.md). Use the full ID and numeric level. Match `Player Pays` to `wants` and, when applicable, `additional_wants`. Match `Player Receives` to the result of `gives` and any output modifier. Record quantities and full item IDs, along with stock, villager XP, reputation discount, and the condition. Use `—` when the offer has no condition.
2. Add the trade definition and the additive tag entry in the same change as the catalog row. Supply the agreed `max_uses`, `xp`, and `reputation_discount` explicitly. In 26.3, use `given_item_modifier` for an inline output modifier and `merchant_predicate` when applicability depends on the villager.
3. Compare the definition with the 26.3 JAR's `villager_trade` data. Verify the item IDs against the 26.3 item registry, check input counts against stack limits, and load an isolated 26.3 test world to validate the game codec and tag references. Check its startup log for registry and tag errors. The test world should use the default vanilla pools.
4. Match each catalog row to exactly one definition and one entry in the correct profession and level tag. Check for duplicate IDs, unlinked definitions, and references to missing trades. Compare both input slots, the final output, stock, XP, discount, and condition with the approved catalog row.
5. Read the vanilla `trade_set` and expand its tag references before counting candidates. For a set that draws `k` offers without replacement from `N` equally eligible, successful candidates, a given candidate has a `min(k, N) / N` chance. Record the before and after odds for affected vanilla offers and identify any lost guarantees. Recompute per villager variant where conditions apply. If output generation can fail, account for the game's retries from the remaining candidates.
6. Check a newly generated villager at the affected level and a villager reaching that level after installation. Compare both cases with an existing villager whose offers have already been generated. Exercise conditions and confirm that other levels still use their original offer limits.

## Packaging

Follow the workspace release convention for future releases. Use the existing ZIP procedure in `upload/updateplan.md` with forward slashes in archive entries. Use `expanded-villager-trades-v<version>.zip` as the archive name and place the finished release artifact and notes under `upload/26.3/`. Check that the archive opens with `pack.mcmeta` and the implemented `data/` files at its root. Run the existing release helper's dry run once distribution targets are configured.

## License

MIT. See [LICENSE](LICENSE).
