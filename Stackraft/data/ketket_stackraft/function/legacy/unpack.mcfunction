$execute store result score @s return_count if items entity @s $(slot) minecraft:player_head[minecraft:custom_data~{stackraft:1b}|minecraft:custom_data~{stackraft:1}]
execute unless score @s return_count matches 1.. run return 0
scoreboard players operation @s return_count *= #per_head return_count
$execute store result score #spawned return_count run loot spawn ~ ~ ~ loot ketket_stackraft:$(loot)
$execute if score #spawned return_count matches 1.. run item replace entity @s $(slot) with minecraft:air
scoreboard players reset @s return_count
