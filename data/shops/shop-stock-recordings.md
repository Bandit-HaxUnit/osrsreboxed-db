# Recorded shop stock

`shop-stock-recordings.json` holds stock levels a live recording shows where the
Wiki page's `StoreLine` differs. It is keyed by shop page title, then item ID. Each
row gives the recorded `stock`, the Wiki's `wiki_stock` it replaces and the sources:
transcript revision/recording, the line of the item in the `update_inv_full` the
shop sends when it opens, and the inventory gameval. Only normal-world recordings
count, and only while no later Wiki-listed update changes the stock.

`shops_items.process` applies a row only while the page still lists
`wiki_stock` for that item. If the Wiki's figure changes, the dump stops with
"Stale recorded shop stock" so the recording is checked against the new figure
rather than silently overriding it; remove or update the row then.

- Slayer Equipment (shop), Mirror shield (4156): the page lists stock 100; three
  revision 243 recordings on normal members worlds (921204 tick 540, 921793
  tick 2618, 923967 tick 5990) open the shop (`slayershop`, 231) with 50, as
  every other slayer item there.

Regenerate offline from the checked-in raw shops, owners and NPC options:

```sh
python -c "from scripts.shops import shops_properties, shops_items; shops_properties.process(); shops_items.fetch(); shops_items.process()"
```

Run `test/test_shop_stock_recordings.py` and `test/test_shops_database.py`, then
repeat generation and compare output bytes. Never edit the exports.
