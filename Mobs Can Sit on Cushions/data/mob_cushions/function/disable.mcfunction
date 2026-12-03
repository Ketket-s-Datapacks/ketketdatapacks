$tag @e[type=minecraft:cushion,distance=..0,nbt={UUID:$(cushion)},limit=1] remove mob_cushions.enabled
$execute as @e[type=minecraft:cushion,distance=..0,nbt={UUID:$(cushion)},limit=1] on passengers unless entity @s[type=minecraft:player] run ride @s dismount
tag @s add mob_cushions.wait_for_release
title @s actionbar {"text":"Mob Sit: OFF","color":"red"}
return 1
