$execute if entity @e[type=minecraft:cushion,distance=..0,nbt={UUID:$(cushion)},tag=mob_cushions.enabled,limit=1] run return run function mob_cushions:disable {cushion:$(cushion)}
$tag @e[type=minecraft:cushion,distance=..0,nbt={UUID:$(cushion)},limit=1] add mob_cushions.enabled
tag @s add mob_cushions.wait_for_release
title @s actionbar {"text":"Mob Sit: ON","color":"green"}
advancement grant @s[advancements={mob_cushions:reserved_seating=false}] only mob_cushions:reserved_seating
return 1
