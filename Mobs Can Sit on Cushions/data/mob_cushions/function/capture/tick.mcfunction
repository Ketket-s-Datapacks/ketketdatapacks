execute as @e[type=minecraft:cushion,tag=mob_cushions.enabled,predicate=!mob_cushions:has_passenger] at @s run function mob_cushions:capture/nearby with entity @s
schedule function mob_cushions:capture/tick 5t replace
