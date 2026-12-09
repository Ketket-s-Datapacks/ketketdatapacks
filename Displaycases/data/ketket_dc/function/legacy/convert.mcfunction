scoreboard players set @s dc.convert 0
execute if predicate ketket_dc:legacy/held_item run return run function ketket_dc:legacy/convert_held
tellraw @s {"text":"Hold a legacy Display Case in your main hand.","color":"yellow"}
