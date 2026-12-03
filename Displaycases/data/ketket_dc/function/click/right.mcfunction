execute on target unless entity @s[scores={dc.shift=1..}] run return run function ketket_dc:click/modifier/itemchange
execute on target as @s[scores={dc.shift=1..}] if data entity @s SelectedItem run return run function ketket_dc:click/modifier/checkmodifier
execute on target as @s[scores={dc.shift=1..}] align xyz run return run function ketket_dc:click/modifier/togglemode

