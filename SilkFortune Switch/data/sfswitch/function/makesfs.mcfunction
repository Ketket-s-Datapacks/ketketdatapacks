item modify entity @s weapon.mainhand sfswitch:make_switchable
execute unless items entity @s weapon.mainhand *[minecraft:lore=["Switchable Enchantment"],minecraft:consumable] run return fail

item replace entity @s weapon.offhand with air
playsound minecraft:block.enchantment_table.use ambient @s ~ ~ ~ 99 2
