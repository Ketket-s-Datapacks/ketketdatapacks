tag @a[tag=mob_cushions.wait_for_release,predicate=!mob_cushions:sneaking] remove mob_cushions.wait_for_release

# Resolve existing proxies before creating any, including proxies from newly loaded chunks.
execute as @e[type=minecraft:interaction,tag=mob_cushions.proxy] at @s run function mob_cushions:proxy/tick
execute at @a[gamemode=!spectator,tag=!mob_cushions.wait_for_release,nbt=!{Health:0.0f},predicate=mob_cushions:can_toggle] as @e[type=minecraft:cushion,distance=..6] at @s run function mob_cushions:proxy/ensure with entity @s
